"""Fail-closed reference and candidate design checks; never imply physical acceptance."""
import argparse
import csv
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTERPOSER = Path("hardware/interposer")
VALIDATION = INTERPOSER / "validation"
PROJECT = INTERPOSER / "kicad/mt32-teensy8x8-interposer"
EAGLE = Path("external/joyned_mt32-evk/xmos_avb_brd_V4.sch")
PADS = Path("external/Teensy8x8AudioBoard/Board Files/Main Board - Rev M/tlv320aic3104 audio rev M twist.asc")
CSV = INTERPOSER / "pinmap/mt32-to-teensy8x8-pinmap.csv"


from pcb_registry import ValidationError, require


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def contract(root):
    c = read_json(root / VALIDATION / "contract.json")
    require(c["schema_version"] == 1, "Unsupported contract schema")
    require(len(c["reference"]["mt32_nets_by_pad"]) == 30, "All 30 reference pads required")
    signals = c["reference"]["signals"]
    require(len(signals) == 8 and len({s["ffc"] for s in signals}) == 8
            and len({s["socket"] for s in signals}) == 8, "Eight unique signal mappings required")
    require(all(1 <= s["ffc"] <= 30 for s in signals), "FFC signal pad out of range")
    return c


def eagle_nets(path):
    doc = ET.parse(path).getroot()
    part = doc.find(".//parts/part[@name='X3']")
    require(part is not None, "MT32 connector X3 missing")
    ds = doc.find(f".//library[@name='{part.attrib['library']}']/devicesets/deviceset[@name='{part.attrib['deviceset']}']")
    require(ds is not None, "MT32 connector deviceset missing")
    devices = [d for d in ds.findall("./devices/device") if d.get("name") == part.get("device")]
    require(len(devices) == 1, "MT32 connector device ambiguous")
    gate_to_pad = {(p.get("gate"), p.get("pin")): int(p.attrib["pad"])
                   for p in devices[0].findall("./connects/connect")}
    require(len(gate_to_pad) == 30 and set(gate_to_pad.values()) == set(range(1, 31)),
            "MT32 connector gate/pad mapping incomplete")
    result = {}
    for net in doc.findall(".//sheets/sheet/nets/net"):
        for pin in net.findall(".//pinref[@part='X3']"):
            pad = gate_to_pad[(pin.get("gate"), pin.get("pin"))]
            require(pad not in result, f"X3 pad {pad} has multiple net references")
            result[pad] = net.attrib["name"]
    return result


def pads_nets(path):
    nets = {}
    for block in path.read_text(encoding="utf-8").split("*SIGNAL*")[1:]:
        name, _, body = block.strip().partition("\n")
        for p in body.split():
            if p.startswith("*"):
                break
            require(p not in nets, f"PADS endpoint appears twice: {p}")
            nets[p] = name.strip()
    require(nets, "No reference PADS nets parsed")
    return nets


def check_references(root, c):
    ref = c["reference"]
    expected = dict(enumerate(ref["mt32_nets_by_pad"], 1))
    require(eagle_nets(root / EAGLE) == expected, "MT32 X3 pinout differs from reviewed candidate")
    pads = pads_nets(root / PADS)
    with (root / CSV).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    signal_rows = [r for r in rows if r["mt32_ffc_pin"] != "TBD"]
    by_pad = {int(r["mt32_ffc_pin"]): r for r in signal_rows}
    require(len(signal_rows) == len(by_pad) == len(ref["signals"]), "CSV signal pin coverage/uniqueness")
    for s in ref["signals"]:
        row = by_pad.get(s["ffc"])
        require(row is not None and row["mt32_signal"] == s["csv_signal"]
                and row["teensy_mcu_pin_equiv"] == s["csv_equivalent"],
                f"{s['id']}: candidate CSV differs from reference contract")
        require(pads.get(s["pads_pin"]) == s["pads_net"], f"{s['id']}: Rev M endpoint net differs")
        via = s["via"]
        require(pads.get(via[0]) == s["pads_net"], f"{s['id']}: Rev M first path endpoint differs")
        if len(via) == 3:
            require(pads.get(via[1]) == via[2], f"{s['id']}: Rev M second path endpoint differs")
    for net, members in ref["required_net_members"].items():
        require(all(pads.get(pin) == net for pin in members), f"Rev M codec path changed: {net}")
    for pin in ref["socket_ground_pins"]:
        require(pads.get(pin) == "DGND", f"Rev M ground mismatch: {pin}")
    for pin, net in ref["socket_power_pins"].items():
        require(pads.get(pin) == net, f"Rev M supply mismatch: {pin}")
    supplies = {r["mt32_signal"] for r in rows if r["mt32_ffc_pin"] == "TBD"}
    require(supplies == {"5V", "3V3", "GND"} and len(rows) == len(signal_rows) + 3,
            "CSV power/ground entries missing or duplicated")


def endpoint(value):
    require(isinstance(value, list) and len(value) == 2 and
            all(isinstance(v, str) and v for v in value), f"Invalid endpoint: {value!r}")
    return tuple(value)


def bindings(root, c):
    b = read_json(root / VALIDATION / "design-binding.json")
    require(b["schema_version"] == 1 and b["status"] == "DESIGN_BOUND",
            "BLOCKED: actual schematic/footprint bindings have not been defined")
    require(isinstance(b["ffc_ref"], str) and b["ffc_ref"] and
            isinstance(b["ffc_footprint"], str) and b["ffc_footprint"],
            "FFC reference and footprint required")
    mapping = {k: endpoint(v) for k, v in b["socket_pads"].items()}
    keys = {s["socket"] for s in c["reference"]["signals"]} | set(c["reference"]["grounds"]) | {"VIN", "3.3V"}
    require(set(mapping) == keys and len(set(mapping.values())) == len(keys), "Incomplete/duplicate socket bindings")
    rows = [[endpoint(v) for v in row] for row in b["socket_rows"]]
    n = c["candidate_geometry_mm"]["socket_pins_per_row"]
    require(len(rows) == 2 and all(len(r) == n for r in rows), "Two full ordered socket rows required")
    flat = [p for row in rows for p in row]
    require(len(set(flat)) == 2*n and set(mapping.values()) <= set(flat), "Socket row membership/uniqueness")
    require(all(p[0] != b["ffc_ref"] for p in flat), "FFC and socket endpoints overlap")
    logical_rows = c["candidate_geometry_mm"]["socket_logical_rows"]
    require(all(mapping[name] == rows[i][j] for i, row in enumerate(logical_rows)
                for j, name in enumerate(row) if name in mapping),
            "TC-MECH-004: socket binding does not match nominal Teensy 4.0 top-view pin order")
    return b, mapping, rows


def net_groups(path):
    doc = ET.parse(path).getroot()
    require(doc.tag == "export" and doc.find("nets") is not None and doc.find("components") is not None,
            "Invalid KiCad XML netlist")
    libparts = {(p.attrib["lib"], p.attrib["part"]): {pin.attrib["num"] for pin in p.findall("./pins/pin")}
                for p in doc.findall("./libparts/libpart")}
    components = {}
    for comp in doc.findall("./components/comp"):
        ref = comp.attrib["ref"]
        source = comp.find("libsource")
        require(ref not in components and source is not None, f"Invalid component: {ref}")
        key = (source.attrib["lib"], source.attrib["part"])
        require(key in libparts, f"Missing library pin inventory: {ref}")
        components[ref] = libparts[key]
    mapping = {}
    for net in doc.findall("./nets/net"):
        pins = [(node.attrib["ref"], node.attrib["pin"]) for node in net.findall("node")]
        require(len(set(pins)) == len(pins), "Duplicate net endpoints")
        group = frozenset(pins)
        for p in pins:
            require(p not in mapping, f"Endpoint in multiple nets: {p}")
            require(p[0] in components and p[1] in components[p[0]], f"Unknown component/pin in net: {p}")
            mapping[p] = group
    require(mapping, "Empty KiCad XML netlist")
    return components, mapping


def check_connectivity(c, b, mapping, rows, path):
    components, groups = net_groups(path)
    ffc = lambda p: (b["ffc_ref"], str(p))
    socket = set(p for row in rows for p in row)
    mounts = {(b["ffc_ref"], p) for p in b.get("ffc_mounting_pads", [])}
    interface = socket | {ffc(i) for i in range(1, 31)}
    require(all(p[0] in components and p[1] in components[p[0]] for p in interface),
            "Missing schematic interface component or pin")
    for ref in {p[0] for p in interface}:
        require(components[ref] - {p[1] for p in mounts if p[0] == ref} == {p[1] for p in interface if p[0] == ref},
                f"Unexpected schematic interface pin inventory: {ref}")
    # The PCB inventory check below proves all pad IDs exist, including deliberately open pads.
    # A missing or singleton net can represent a no-connect; ERC remains mandatory.
    def group(p):
        return groups.get(p, frozenset({p}))

    def exact(p, wanted, test_id):
        actual = group(p)
        extras = actual - wanted
        # A single-pin test point may be added without changing interface topology.
        require(wanted <= actual and all(x[0].startswith("TP") and
                len(components[x[0]]) == 1 for x in extras),
                f"{test_id}: {p} expected {sorted(wanted)}, found {sorted(actual)}")

    used = set()
    for s in c["reference"]["signals"]:
        a, z = ffc(s["ffc"]), mapping[s["socket"]]
        exact(a, {a, z}, s["id"])
        used.update((a, z))
    ground = {ffc(i) for i, net in enumerate(c["reference"]["mt32_nets_by_pad"], 1) if net == "GND"}
    ground |= {mapping[g] for g in c["reference"]["grounds"]}
    exact(next(iter(ground)), ground, "TC-GND-001")
    used |= ground
    for p in (interface | mounts) - used:
        require(group(p) == {p}, f"TC-PWR/NC: unused or supply pad must be isolated: {p}; found {sorted(group(p))}")


def parse_sexpr(path):
    # KiCad native board text: quoted strings, atoms and nested lists, no eval.
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', path.read_text(encoding="utf-8"))
    stack = []
    root = None
    for token in tokens:
        if token == "(":
            node = []
            if stack:
                stack[-1].append(node)
            else:
                require(root is None, "Multiple PCB roots")
                root = node
            stack.append(node)
        elif token == ")":
            require(stack, "Unbalanced PCB list")
            stack.pop()
        else:
            require(stack, "PCB atom outside root")
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    require(not stack and root and root[0] == "kicad_pcb", "Invalid KiCad PCB")
    return root


def children(node, name):
    return [x for x in node if isinstance(x, list) and x and x[0] == name]


def one(node, name):
    items = children(node, name)
    require(len(items) == 1, f"Expected exactly one {name}")
    return items[0]


def check_layer_limit(c, path):
    maximum = c["max_copper_layers"]
    require(type(maximum) is int and maximum >= 1, "Invalid copper layer limit")
    definitions = one(parse_sexpr(path), "layers")[1:]
    layers = [entry[1] for entry in definitions if isinstance(entry, list) and len(entry) >= 3
              and re.fullmatch(r"(?:F|B|In[1-9][0-9]*)\.Cu", entry[1])]
    require(len(layers) == len(set(layers)) and "F.Cu" in layers,
            "TC-LAYER-001: missing or invalid copper layer inventory")
    require(len(layers) <= maximum,
            f"TC-LAYER-001: board has {len(layers)} copper layers; maximum is {maximum}")
    return layers


def board_inventory(path):
    footprints = {}
    for fp in children(parse_sexpr(path), "footprint"):
        ref = [x[2] for x in children(fp, "property") if x[1] == "Reference"]
        if not ref:
            ref = [x[2] for x in children(fp, "fp_text") if x[1] == "reference"]
        require(len(ref) == 1 and ref[0] not in footprints, "Missing/duplicate PCB reference")
        at = one(fp, "at")
        x, y = float(at[1]), float(at[2])
        angle = math.radians(float(at[3]) if len(at) > 3 else 0)
        layer = one(fp, "layer")[1]
        pads = {}
        duplicates = set()
        for pad in children(fp, "pad"):
            if not pad[1]:
                continue  # non-electrical mounting pad
            a = one(pad, "at")
            px, py = float(a[1]), float(a[2])
            if pad[1] in pads:
                duplicates.add(pad[1])
            pads[pad[1]] = (x + px*math.cos(angle) + py*math.sin(angle),
                            y - px*math.sin(angle) + py*math.cos(angle))
        footprints[ref[0]] = (fp[1], layer, pads, duplicates)
    require(footprints, "No PCB footprints")
    return footprints


def check_geometry(c, b, rows, path):
    f = board_inventory(path)
    geom = c["candidate_geometry_mm"]
    tolerance = geom["coordinate_tolerance"]
    ffc = f.get(b["ffc_ref"])
    require(ffc is not None and ffc[0] == b["ffc_footprint"] and ffc[1] == "F.Cu",
            "TC-MECH-003: FFC footprint identity/side mismatch")
    mounts = set(b.get("ffc_mounting_pads", []))
    electrical = {str(i) for i in range(1, 31)}
    require(not mounts & electrical and set(ffc[2]) == electrical | mounts and not ffc[3] & electrical,
            "TC-MECH-003: FFC pad inventory mismatch")
    flat = [p for row in rows for p in row]
    for ref in {p[0] for p in flat}:
        require(ref in f and f[ref][1] == "F.Cu", f"Missing or flipped socket footprint: {ref}")
        require(not f[ref][3] and set(f[ref][2]) == {p[1] for p in flat if p[0] == ref}, "Socket pad inventory mismatch")
    def points(row):
        return [f[ref][2][pin] for ref, pin in row]
    def vector(a, z):
        return (z[0]-a[0], z[1]-a[1])
    def norm(v):
        return math.hypot(*v)
    def line(pts, pitch, test_id):
        d = vector(pts[0], pts[1])
        require(abs(norm(d)-pitch) <= tolerance, f"{test_id}: incorrect pad pitch")
        for i, p in enumerate(pts):
            target = (pts[0][0]+i*d[0], pts[0][1]+i*d[1])
            require(math.dist(p, target) <= tolerance and
                    abs(math.dist(pts[0], p)-i*pitch) <= tolerance,
                    f"{test_id}: pad position mismatch at index {i}")
        return d
    line([ffc[2][str(i)] for i in range(1, 31)], geom["ffc_pitch"], "TC-MECH-003")
    a, z = map(points, rows)
    d = line(a, geom["socket_pitch"], "TC-MECH-001")
    line(z, geom["socket_pitch"], "TC-MECH-001")
    # Rows are ordered in the same physical direction, not by arbitrary pin numbering.
    for p, q in zip(a, z):
        across = vector(p, q)
        require(d[0]*across[1]-d[1]*across[0] < 0, "TC-MECH-004: mirrored socket rows (top view)")
        require(abs(norm(across)-geom["socket_row_spacing"]) <= tolerance and
                abs((across[0]*d[0]+across[1]*d[1])/norm(d)) <= tolerance,
                "TC-MECH-002: socket row spacing or alignment mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["reference", "design"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--netlist", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    require(args.mode != "design" or args.netlist is not None, "--netlist required")
    result = {"mode": args.mode, "physical_acceptance": False, "status": "FAIL"}
    try:
        c = contract(args.root)
        if args.mode == "reference":
            check_references(args.root, c)
            result.update(status="PASS", evidence_scope="REFERENCE_CANDIDATE")
        else:
            b, mapping, rows = bindings(args.root, c)
            check_connectivity(c, b, mapping, rows, args.netlist)
            board = args.root / args.project.with_suffix(".kicad_pcb")
            check_geometry(c, b, rows, board)
            layers = check_layer_limit(c, board)
            result.update(status="PASS", evidence_scope="DIGITAL_CANDIDATE_ASSERTIONS",
                          copper_layers=layers, max_copper_layers=c["max_copper_layers"])
    except (OSError, ValueError, KeyError, TypeError, IndexError, ET.ParseError) as e:
        result["error"] = str(e)
        if str(e).startswith("BLOCKED:"):
            result["status"] = "BLOCKED"
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

"""Compare the candidate socket and outline with the pinned Rev M native CAD.

This checks planar geometry, not connector fit, vertical clearance, or actual
hardware revision. It uses only Python's standard library in the generic CI.
"""
import argparse
import json
import math
from pathlib import Path
import tempfile
import zipfile

from pcb_registry import ROOT, require
from validate_interposer import bindings, board_inventory, children, contract, one, parse_sexpr

REFERENCE_ARCHIVE = Path("external/Teensy8x8AudioBoard/Board Files/Main Board - Rev M/"
                         "tlv320aic3104 audio rev M twist.zip")
REFERENCE_MEMBER = "tlv320aic3104 audio rev M twist.kicad_pcb"


def logical_pad(name):
    if name == "GND@1":
        return "GND"
    if name == "3.3V@1":
        return "3.3V"
    return name.split("/")[0]


def reference_rows(root, logical_rows):
    # Read the single expected archive member; never extract arbitrary paths.
    with zipfile.ZipFile(root / REFERENCE_ARCHIVE) as archive, tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / REFERENCE_MEMBER
        path.write_bytes(archive.read(REFERENCE_MEMBER))
        inventory = board_inventory(path)
    require("MC1" in inventory, "TC-CAD-001: Rev M MC1 missing")
    _, layer, pads, duplicates = inventory["MC1"]
    require(layer == "F.Cu" and not duplicates, "TC-CAD-001: ambiguous MC1 footprint")
    indexed = {logical_pad(name): point for name, point in pads.items()}
    require(len(indexed) == len(pads) == 28 and set(indexed) == {n for row in logical_rows for n in row},
            "TC-CAD-001: reference MC1 pin inventory differs")
    return [[indexed[n] for n in row] for row in logical_rows]


def frame(rows):
    a, z = rows
    ox, oy = a[0]
    dx, dy = a[-1][0] - ox, a[-1][1] - oy
    length = math.hypot(dx, dy)
    require(length > 0, "TC-CAD-001: coincident row endpoints")
    ux, uy = dx / length, dy / length
    # The second row is on the left of the first row direction in top view
    # with KiCad's downwards-positive y axis. No reflection is allowed.
    def local(point):
        x, y = point[0] - ox, point[1] - oy
        return (ux * x + uy * y, uy * x - ux * y)
    require(local(z[0])[1] > 0, "TC-CAD-001: mirrored socket orientation")
    return local


def compare_rows(reference, candidate, tolerance):
    require(len(reference) == len(candidate) == 2 and
            all(len(row) == 14 for row in reference + candidate), "TC-CAD-001: incomplete rows")
    r, c = frame(reference), frame(candidate)
    deviations = [math.dist(r(rp), c(cp)) for rr, cr in zip(reference, candidate) for rp, cp in zip(rr, cr)]
    maximum = max(deviations)
    require(maximum <= tolerance, f"TC-CAD-001: socket coordinate error {maximum:.4f} mm")
    return maximum


def check_outline(board, candidate, tolerance):
    # Rev A candidate is intentionally constrained to the nominal Teensy
    # outline: 1.27 mm beyond the outermost header pad centers on every side.
    local = frame(candidate)
    points = [local(p) for row in candidate for p in row]
    x0, x1 = min(p[0] for p in points) - 1.27, max(p[0] for p in points) + 1.27
    y0, y1 = min(p[1] for p in points) - 1.27, max(p[1] for p in points) + 1.27
    expected = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    edges = [n for n in board if isinstance(n, list) and n and
             any(l[1] == "Edge.Cuts" for l in children(n, "layer"))]
    require(len(edges) == 4 and all(e[0] == "gr_line" for e in edges),
            "TC-CAD-002: expected four straight outline edges")
    found = set()
    for edge in edges:
        ids = []
        for field in ("start", "end"):
            point = local(tuple(float(v) for v in one(edge, field)[1:3]))
            candidate_ids = [i for i, p in enumerate(expected) if math.dist(p, point) <= tolerance]
            require(len(candidate_ids) == 1, "TC-CAD-002: outline corner deviates from nominal envelope")
            ids.append(candidate_ids[0])
        require((ids[1] - ids[0]) % 4 in (1, 3), "TC-CAD-002: non-adjacent outline corners")
        found.add(tuple(sorted(ids)))
    require(found == {(0, 1), (1, 2), (2, 3), (0, 3)}, "TC-CAD-002: incomplete or duplicate outline edges")
    return [round(x1 - x0, 4), round(y1 - y0, 4)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--netlist", type=Path, required=True)  # common runner interface
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = {"status": "FAIL", "physical_acceptance": False,
              "evidence_scope": "PINNED_REFERENCE_PLANAR_CAD",
              "reference": str(REFERENCE_ARCHIVE)}
    try:
        c = contract(args.root)
        _, _, rows = bindings(args.root, c)
        board_path = args.root / args.project.with_suffix(".kicad_pcb")
        inventory = board_inventory(board_path)
        actual = [[inventory[ref][2][pin] for ref, pin in row] for row in rows]
        reference = reference_rows(args.root, c["candidate_geometry_mm"]["socket_logical_rows"])
        tolerance = c["candidate_geometry_mm"]["coordinate_tolerance"]
        error = compare_rows(reference, actual, tolerance)
        outline = check_outline(parse_sexpr(board_path), actual, tolerance)
        report.update(status="PASS", compared_pads=28, max_coordinate_error_mm=round(error, 6),
                      outline_mm=outline, tolerance_mm=tolerance)
    except (OSError, ValueError, TypeError, KeyError, IndexError, zipfile.BadZipFile) as exc:
        report["error"] = str(exc)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

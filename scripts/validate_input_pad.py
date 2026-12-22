"""Validate the exact four-channel passive input pad netlist (not hardware acceptance)."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def validate(path):
    """Raise on missing/extra components, nets, wrong values, pin mapping or DNP status."""
    tree = ET.parse(path)
    components = {c.attrib["ref"]: c for c in tree.findall("./components/comp")}
    expected = {}
    nets = {"AGND": set()}

    def component(ref, val, pins, dnp=False):
        expected[ref] = (val, dnp)
        for pin, net in enumerate(pins, 1):
            nets.setdefault(net, set()).add((ref, str(pin)))

    for channel in range(1, 5):
        n = f"CH{channel}_"
        component(f"J{channel}", "WING", [n+"RAW_P", n+"RAW_N", n+"OUT_P", n+"OUT_N", "AGND"])
        mode_pins = []
        for tap in ("RAW", "T12", "T20"):
            mode_pins.extend([n+"OUT_P", n+"OUT_N", n+tap+"_P", n+tap+"_N"])
        component(f"J{channel+4}", "MODE", mode_pins)
        for leg_idx, leg in enumerate(("P", "N")):
            indices = (channel-1)*6 + leg_idx*3
            ladder = [n+"RAW_"+leg, n+"T12_"+leg, n+"T20_"+leg, "AGND"]
            for i, val in enumerate(("8.25k", "1.69k", "1.13k")):
                component(f"R{indices+i+1}", val, ladder[i:i+2])
            component(f"C{(channel-1)*2+leg_idx+1}", "100p DNP", [n+"OUT_"+leg, "AGND"], True)

    if set(components) != set(expected):
        raise ValueError(f"Component set differs: {set(components)^set(expected)}")
    for ref, (value, dnp) in expected.items():
        comp = components[ref]
        actual = (comp.findtext("value"), any(p.get("name") == "dnp" for p in comp.findall("property")))
        if actual != (value, dnp):
            raise ValueError(f"{ref}: expected {(value, dnp)}, got {actual}")
    actual_nets = {
        n.attrib["name"].removeprefix("/"): {(p.attrib["ref"], p.attrib["pin"]) for p in n.findall("node")}
        for n in tree.findall("./nets/net")
    }
    if nets != actual_nets:
        keys = set(nets) | set(actual_nets)
        raise ValueError("Netlist differs: " + ", ".join(sorted(k for k in keys if nets.get(k) != actual_nets.get(k))))
    return {"channels": 4, "components": len(components), "nets": len(nets), "physical_acceptance": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--netlist", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = validate(args.netlist)
        result["status"] = "PASS"
    except (OSError, ET.ParseError, KeyError, ValueError) as exc:
        result = {"status": "FAIL", "reason": str(exc), "physical_acceptance": False}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2)+"\n")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

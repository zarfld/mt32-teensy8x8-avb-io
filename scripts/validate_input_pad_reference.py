"""Check Mk IV TRS pad/net mapping in both pinned Gerber copper layers."""
import argparse
import json
from pathlib import Path
import re


def expected_pads():
    expected = {}
    for ch in range(1, 5):
        for leg_idx, leg in enumerate(("+", "-")):
            bleed = f"R{(ch-1)*2+leg_idx+1}"
            series = f"R{(ch-1)*2+leg_idx+9}"
            raw = f"/X{ch}{leg}"
            selected = f"/XH{ch}{leg}"
            expected[(bleed, "1")] = selected
            expected[(bleed, "2")] = "AGND"
            # R9 is uniquely reversed in the verified Mk IV copper.
            expected[(series, "1")] = raw if series == "R9" else selected
            expected[(series, "2")] = selected if series == "R9" else raw
    return expected


def validate_layer(path):
    expected = expected_pads()
    actual = {}
    # X2 pad/net object attributes immediately precede pad flash.
    for ref, pin, net in re.findall(r"%TO\.P,(R\d+),(\d+)\*%\s*%TO\.N,([^*]+)\*%", path.read_text()):
        key = (ref, pin)
        if key in expected:
            if key in actual and actual[key] != net:
                raise ValueError(f"{path.name}: inconsistent mapping for {key}")
            actual[key] = net
    if actual != expected:
        diffs = [(k, expected[k], actual.get(k)) for k in expected if expected[k] != actual.get(k)]
        raise ValueError(f"{path.name}: pad/net mapping differs: {diffs}")
    return len(actual)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    directory = args.root / "external/Teensy8x8AudioBoard/Board Files/TRS Wing/gerber"
    try:
        counts = {layer: validate_layer(directory / f"Wing Board 4 TRS Mk IV-Cu{layer}.gbr")
                  for layer in ("Top", "Bottom")}
        report = {"status": "PASS", "pad_counts": counts, "physical_acceptance": False}
    except (OSError, ValueError) as exc:
        report = {"status": "FAIL", "reason": str(exc), "physical_acceptance": False}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2)+"\n")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

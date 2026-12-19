"""Generate real KiCad board previews for each registry entry, independent of validation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from pcb_registry import ROOT, load_registry, require
from run_kicad_checks import IMAGE, VERSION

COPPER = re.compile(r'\(\s*\d+\s+"(F\.Cu|B\.Cu|In[1-9][0-9]*\.Cu)"\s+'
                    r'(?:signal|power|mixed|jumper|user)(?:\s+"(?:[^"\\]|\\.)*")?\s*\)')
SHA = re.compile(r"[0-9a-f]{40}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copper_layers(board):
    layers = COPPER.findall(board.read_text(encoding="utf-8"))
    require(len(layers) == len(set(layers)) and "F.Cu" in layers and "B.Cu" in layers,
            "Missing or ambiguous PCB copper layer inventory")
    return layers


def zone_free_source(text):
    """Remove only complete top-level zone forms from a visualization copy.

    All track, pad, via and outline objects (including nested footprint
    forms) retain their original serialized geometry. Quoted strings and
    escaped quotes cannot be mistaken for S-expression boundaries.
    """
    require(re.match(r"\s*\(kicad_pcb(?=\s|\))", text), "Invalid PCB root")
    depth = 0
    start = None
    quoted = escaped = False
    spans = []
    for i, char in enumerate(text):
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char == "(":
            if depth == 1:
                start = i
            depth += 1
        elif char == ")":
            depth -= 1
            require(depth >= 0, "Invalid PCB parentheses")
            if depth == 1 and start is not None:
                if re.match(r"\(\s*zone(?=\s|\))", text[start:i+1]):
                    spans.append((start, i+1))
                start = None
    require(depth == 0 and not quoted, "Unbalanced PCB source")
    for start, stop in reversed(spans):
        text = text[:start] + text[stop:]
    return text, len(spans)


def preview_commands(board, destination, layers, routing_board=None):
    commands = {}
    for side in ("top", "bottom"):
        name = f"{side}.png"
        commands[name] = ["pcb", "render", "--side", side, "--width", "1400",
                          "--height", "800", "--background", "opaque", "--zoom", "1.3",
                          "-o", str(destination / name), str(board)]
    for layer in layers:
        name = "copper-" + layer.lower().replace(".", "-") + ".svg"
        plot = [layer, "Edge.Cuts"]
        if layer in {"F.Cu", "B.Cu"}:
            plot.insert(1, layer[0] + ".SilkS")
        commands[name] = ["pcb", "export", "svg", "--mode-single", "--page-size-mode", "2",
                          "--exclude-drawing-sheet", "--check-zones", "--layers", ",".join(plot)]
        if layer == "B.Cu":
            commands[name].append("--mirror")
        commands[name] += ["-o", str(destination / name), str(board)]
    # Same top-view coordinate frame for all copper layers (no mirror).
    # Ground/other plane fills are omitted only from this visualization.
    # Per-layer plots above continue to show the actual refilled zones.
    commands["routing.svg"] = ["pcb", "export", "svg", "--mode-single", "--page-size-mode", "2",
                               "--exclude-drawing-sheet", "--layers",
                               ",".join([*layers, "F.SilkS", "Edge.Cuts"]),
                               "-o", str(destination / "routing.svg"),
                               str(routing_board if routing_board is not None else board)]
    return commands


def inspect_image(path):
    data = path.read_bytes()
    if path.suffix == ".png":
        require(len(data) > 45 and data.startswith(b"\x89PNG\r\n\x1a\n") and
                data[12:16] == b"IHDR" and data.endswith(b"IEND\xaeB`\x82"),
                f"Invalid or incomplete PNG: {path.name}")
        width, height = struct.unpack(">II", data[16:24])
        require(width > 0 and height > 0, f"Empty PNG: {path.name}")
    elif path.suffix == ".svg":
        doc = ET.fromstring(data)
        require(doc.tag == "{http://www.w3.org/2000/svg}svg" and
                any(node.tag.rsplit("}", 1)[-1] in {"path", "line", "circle", "polygon", "polyline", "rect"}
                    for node in doc.iter()), f"Invalid or empty SVG: {path.name}")
    else:
        raise ValueError(f"Unexpected preview extension: {path}")
    return {"name": path.name, "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--docker", action="store_true")
    parser.add_argument("--source-commit", default=os.environ.get("GITHUB_SHA"))
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        entries = load_registry(root)
        require(args.project_id in entries, "Unknown registered PCB")
        require(isinstance(args.source_commit, str) and SHA.fullmatch(args.source_commit),
                "A full source Git commit SHA is required")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Preview configuration error: {exc}", file=sys.stderr)
        return 1
    board = Path(entries[args.project_id]["project"]).with_suffix(".kicad_pcb")
    out_rel = Path("output/pcb-previews") / args.project_id
    out = root / out_rel
    out.mkdir(parents=True, exist_ok=True)
    # Never report or publish a stale image from an earlier execution.
    for file in out.iterdir():
        if file.is_file() and (file.suffix in {".png", ".svg", ".log"} or file.name == "manifest.json"):
            file.unlink()
    manifest = {"status": "FAIL", "project_id": args.project_id,
                "project": str(board), "source_commit": args.source_commit,
                "kicad_version": VERSION, "physical_acceptance": False, "files": []}
    cli = ["kicad-cli"]
    if args.docker:
        cli = ["docker", "run", "--rm", "--pull", "never", "--network", "none",
               "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp", "-v",
               f"{root}:/workspace", "-w", "/workspace", "--entrypoint", "kicad-cli", IMAGE]

    def run(name, command):
        proc = subprocess.run(command, cwd=root, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=300)
        (out / (name + ".log")).write_text(proc.stdout, encoding="utf-8")
        print(f"{name}: exit {proc.returncode}\n{proc.stdout}", flush=True)
        require(proc.returncode == 0, f"{name}: KiCad command failed")
        return proc.stdout.strip()

    try:
        require((root / board).is_file(), f"BLOCKED: PCB artifact missing: {board}")
        layers = copper_layers(root / board)
        manifest["board_sha256"] = digest(root / board)
        manifest["copper_layers"] = layers
        if args.docker:
            run("image", ["docker", "pull", IMAGE])
        require(run("version", cli + ["version"]) == VERSION, "Wrong KiCad version")
        with tempfile.TemporaryDirectory(prefix="routing-", dir=out) as scratch:
            overlay_board = Path(scratch) / board.name
            reduced, omitted = zone_free_source((root / board).read_text(encoding="utf-8"))
            overlay_board.write_text(reduced, encoding="utf-8")
            manifest["routing_view"] = {"orientation": "top", "layers": layers,
                                        "top_level_zones_omitted": omitted}
            for file, command in preview_commands(board, out_rel, layers,
                                                  overlay_board.relative_to(root)).items():
                run(file, cli + command)
                manifest["files"].append(inspect_image(out / file))
        # Plot commands must not modify the source PCB.
        require(digest(root / board) == manifest["board_sha256"], "Source PCB changed during preview generation")
        manifest["status"] = "PASS"
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired, ET.ParseError) as exc:
        manifest["reason"] = str(exc)
        if str(exc).startswith("BLOCKED:"):
            manifest["status"] = "BLOCKED"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

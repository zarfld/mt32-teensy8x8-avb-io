"""Fail closed when preparing published previews from one validated CI source commit."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

from pcb_registry import ROOT, load_registry, require
from render_pcb_previews import SHA, VERSION, copper_layers, digest, inspect_image, preview_commands, zone_free_source


def stage(root, artifacts, output, source_commit, run_id=None):
    require(isinstance(source_commit, str) and SHA.fullmatch(source_commit), "Expected full source SHA")
    entries = load_registry(root)
    expected_dirs = {f"preview-{project_id}" for project_id in entries}
    require({p.name for p in artifacts.iterdir()} == expected_dirs, "Missing or unexpected preview artifacts")
    require(not output.exists() or (output.is_dir() and not any(output.iterdir())),
            "Publication output must be a new or empty directory")
    validated = {}
    for pid, entry in entries.items():
        src = artifacts / f"preview-{pid}"
        require(src.is_dir() and not src.is_symlink(), f"Invalid artifact directory: {pid}")
        mf = src / "manifest.json"
        require(mf.is_file() and not mf.is_symlink(), f"Missing preview manifest: {pid}")
        report = json.loads(mf.read_text(encoding="utf-8"))
        board = Path(entry["project"]).with_suffix(".kicad_pcb")
        layers = copper_layers(root / board)
        require(report["status"] == "PASS" and report["project_id"] == pid and
                report["source_commit"] == source_commit and report["kicad_version"] == VERSION and
                report["physical_acceptance"] is False and report["project"] == board.as_posix() and
                report["board_sha256"] == digest(root / board) and report["copper_layers"] == layers,
                f"Preview source identity/status mismatch: {pid}")
        _, omitted = zone_free_source((root / board).read_text(encoding="utf-8"))
        require(report.get("routing_view") == {"orientation": "top", "layers": layers,
                                               "top_level_zones_omitted": omitted},
                f"Invalid routing view metadata: {pid}")
        expected = set(preview_commands(board, Path("."), layers))
        files = report["files"]
        require(isinstance(files, list) and len(files) == len(expected) and
                {f["name"] for f in files} == expected, f"Incomplete/invalid preview file list: {pid}")
        for f in files:
            path = src / f["name"]
            require(path.is_file() and not path.is_symlink() and inspect_image(path) == f,
                    f"Corrupted or substituted preview file: {pid}/{f['name']}")
        validated[pid] = (src, report, expected)
    # Copy only whitelisted image files and source manifests; never publish logs or CI scripts.
    output.mkdir(parents=True, exist_ok=True)
    index = {"schema_version": 1, "source_commit": source_commit, "workflow_run_id": run_id,
             "kicad_version": VERSION, "physical_acceptance": False, "projects": {}}
    for pid, (src, report, expected) in validated.items():
        dest = output / pid
        dest.mkdir()
        for name in sorted(expected | {"manifest.json"}):
            shutil.copyfile(src / name, dest / name)
        index["projects"][pid] = {"project": report["project"], "board_sha256": report["board_sha256"],
                                  "files": sorted(expected)}
    (output / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    (output / "README.md").write_text(
        "# Generated PCB previews\n\n"
        "This branch contains generated images, not PCB design sources. "
        "Only successful main-branch PCB validation runs publish subsequent updates.\n\n"
        f"Source commit: `{source_commit}`\n\n"
        + (f"GitHub Actions run: {run_id}\n\n" if run_id else "Initial bootstrap from the verified main commit.\n\n")
        + "See `index.json` and per-board manifests for source identity. "
          "These images are not manufacturing or physical acceptance evidence.\n", encoding="utf-8")
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    try:
        index = stage(args.root.resolve(), args.artifacts.resolve(), args.output.resolve(),
                      args.source_commit, os.environ.get("GITHUB_RUN_ID"))
        print(json.dumps(index, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Preview publication refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

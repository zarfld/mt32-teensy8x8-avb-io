"""PCB validation registry and GitHub Actions matrix generation."""
import argparse
import configparser
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = Path("hardware/pcb-projects.json")
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class ValidationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def relative_path(root, value, prefix):
    require(isinstance(value, str) and value, "Registry path must be a nonempty string")
    path = PurePosixPath(value)
    require(not path.is_absolute() and "\\" not in value and ".." not in path.parts
            and path.as_posix() == value and len(path.parts) >= 2 and path.parts[0] == prefix,
            f"Invalid {prefix} path: {value}")
    require((root / value).resolve().is_relative_to(root.resolve()), f"Path escapes repository: {value}")
    return Path(value)


def check_id(value):
    require(isinstance(value, str) and ID.fullmatch(value), f"Invalid registry ID: {value!r}")


def load_registry(root=ROOT):
    root = root.resolve()
    data = json.loads((root / REGISTRY).read_text(encoding="utf-8"))
    require(data["schema_version"] == 1, "Unsupported PCB registry schema")
    entries = data["projects"]
    require(isinstance(entries, list) and entries, "Registry must contain at least one PCB project")
    modules = configparser.ConfigParser(interpolation=None)
    modules.read(root / ".gitmodules", encoding="utf-8")
    module_paths = {modules.get(s, "path") for s in modules.sections() if s.startswith('submodule "')}
    result = {}
    stems = set()
    directories = set()
    for entry in entries:
        require(set(entry) == {"id", "project", "submodules", "reference_checks", "design_checks"},
                "PCB registry entry has missing or unknown fields")
        pid = entry["id"]
        check_id(pid)
        require(pid not in result, f"Duplicate project ID: {pid}")
        stem = relative_path(root, entry["project"], "hardware")
        require(not stem.suffix and len(stem.parts) >= 3, f"Project must be a file stem in its own hardware directory: {stem}")
        require(stem not in stems, f"Duplicate PCB project stem: {stem}")
        require(all(stem.parent != d and not stem.parent.is_relative_to(d) and not d.is_relative_to(stem.parent)
                    for d in directories), f"Each PCB must have a distinct, non-nested project directory: {stem}")
        stems.add(stem)
        directories.add(stem.parent)
        subs = entry["submodules"]
        require(isinstance(subs, list) and len(set(subs)) == len(subs), f"{pid}: duplicate or invalid submodule list")
        for sub in subs:
            relative_path(root, sub, "external")
            require(sub in module_paths, f"{pid}: submodule not declared in .gitmodules: {sub}")
        for phase in ("reference_checks", "design_checks"):
            checks = entry[phase]
            require(isinstance(checks, list), f"{pid}: {phase} must be a list")
            if phase == "design_checks":
                require(checks, f"{pid}: at least one project-specific design check must be registered")
            ids = set()
            for check in checks:
                require(set(check) == {"id", "script", "args"}, f"{pid}: invalid check definition")
                cid = check["id"]
                check_id(cid)
                require(cid not in ids, f"{pid}: duplicate {phase} check ID: {cid}")
                ids.add(cid)
                script = relative_path(root, check["script"], "scripts")
                require(script.suffix == ".py" and (root/script).is_file(),
                        f"{pid}: missing Python check module: {script}")
                args = check["args"]
                require(isinstance(args, list) and all(isinstance(a, str) and a != "--" and
                            a.split("=", 1)[0] not in {"--root", "--project", "--report", "--netlist"}
                            for a in args), f"{pid}: invalid check arguments")
        result[pid] = entry
    # Extra child sheets are allowed inside a registered design directory.
    # An additional standalone project file or PCB must always be registered.
    for path in (root/"hardware").rglob("*"):
        if not path.is_file() or path.suffix not in {".kicad_pro", ".kicad_pcb", ".kicad_sch"}:
            continue
        rel = path.relative_to(root)
        if rel.with_suffix("") in stems:
            continue
        if rel.suffix == ".kicad_sch" and any(rel.parent.is_relative_to(d) for d in directories):
            continue
        raise ValidationError(f"Unregistered KiCad artifact: {rel}")
    return result


def matrix(entries):
    return {"include": [{"project_id": pid} for pid in entries]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--github-output", action="store_true")
    args = parser.parse_args()
    try:
        entries = load_registry(args.root)
        value = json.dumps(matrix(entries), separators=(",", ":"))
        print(value)
        if args.github_output:
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as f:
                f.write("matrix=" + value + "\n")
        return 0
    except (OSError, ValueError, TypeError, KeyError) as e:
        print(f"PCB registry invalid: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

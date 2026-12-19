"""Run registered PCB reference and native design checks; fail closed."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from pcb_registry import ROOT, load_registry, require

VERSION = "10.0.8"
IMAGE = "kicad/kicad:" + VERSION
# Default ignored rules observed with KiCad 10.0.8. No additional exclusions
# or ignored rules may be introduced without a reviewed policy change.
DEFAULT_IGNORED = {
    "erc": {"single_global_label", "four_way_junction", "footprint_filter"},
    "drc": {"missing_courtyard", "track_not_centered_on_via", "tuning_profile_track_geometries",
            "footprint_filters_mismatch", "pth_inside_courtyard", "npth_inside_courtyard"},
}


def check_report(path, kind):
    data = json.loads(path.read_text(encoding="utf-8"))
    require(data["kicad_version"] == VERSION, f"{kind}: KiCad version mismatch")
    require(set(data["included_severities"]) == {"error", "warning", "exclusion"},
            f"{kind}: report omits severities")
    ignored = {entry["key"] for entry in data["ignored_checks"]}
    require(ignored <= DEFAULT_IGNORED[kind], f"{kind}: unexpected ignored rules: {ignored - DEFAULT_IGNORED[kind]}")
    if kind == "erc":
        require(isinstance(data["sheets"], list) and data["sheets"], "ERC: missing sheet reports")
        groups = [sheet["violations"] for sheet in data["sheets"]]
    else:
        groups = [data[key] for key in ("violations", "unconnected_items", "schematic_parity")]
    require(all(isinstance(g, list) for g in groups), f"{kind}: invalid report collections")
    require(not any(groups), f"{kind}: reported violations, unconnected items or schematic parity issues")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--phase", choices=["reference", "native"], required=True)
    parser.add_argument("--docker", action="store_true", help="Use pinned official Linux image instead of local CLI")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        entries = load_registry(root)
        require(args.project_id in entries, f"Unknown PCB project: {args.project_id}")
        entry = entries[args.project_id]
    except (OSError, ValueError, TypeError, KeyError) as e:
        print(f"PCB registry failure: {e}", file=sys.stderr)
        return 1
    project = Path(entry["project"])
    out = (root / "output/pcb-validation" / args.project_id / args.phase).resolve()
    # Docker uses a mounted repository; even local runs use the same relative-path contract.
    out_rel = out.relative_to(root)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("erc.json", "drc.json", "schematic.xml", "erc.log", "drc.log", "netlist.log",
                 "version.log", "image.log", "summary.json", "submodule-update.log", "submodules.log"):
        (out / name).unlink(missing_ok=True)
    summary = {"project_id": args.project_id, "project": entry["project"], "phase": args.phase,
               "physical_acceptance": False, "required_version": VERSION, "checks": {}}
    checks = summary["checks"]
    cli = ["kicad-cli"]
    if args.docker:
        cli = ["docker", "run", "--rm", "--pull", "never", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
               "-e", "HOME=/tmp", "-v", f"{root}:/workspace", "-w", "/workspace",
               "--entrypoint", "kicad-cli", IMAGE]

    def run(name, cmd):
        try:
            proc = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, timeout=300)
            (out / (name + ".log")).write_text(proc.stdout, encoding="utf-8")
            print(f"{name}: exit {proc.returncode}\n{proc.stdout}", flush=True)
            return proc
        except (OSError, subprocess.TimeoutExpired) as e:
            (out / (name + ".log")).write_text(str(e), encoding="utf-8")
            checks[name] = {"status": "FAIL", "reason": str(e)}
            return None

    def blocked(name, reason):
        checks[name] = {"status": "BLOCKED", "reason": reason}

    def assess(name, proc, verify):
        if proc is None:
            return False
        try:
            require(proc.returncode == 0, f"exit code {proc.returncode}; inspect report/log")
            verify()
            checks[name] = {"status": "PASS"}
            return True
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as e:
            checks[name] = {"status": "FAIL", "reason": str(e)}
            return False

    def submodules():
        subs = entry["submodules"]
        if not subs:
            checks["submodules"] = {"status": "NOT_APPLICABLE", "reason": "No submodules declared"}
            return True
        update = run("submodule-update", ["git", "submodule", "update", "--init", "--", *subs])
        if not assess("submodule-update", update, lambda: None):
            return False
        status = run("submodules", ["git", "submodule", "status", "--", *subs])

        def verify():
            lines = status.stdout.splitlines()
            require(len(lines) == len(subs) and all(line.startswith(" ") for line in lines),
                    "Reference submodules missing or different from recorded Gitlinks")

        return assess("submodules", status, verify)

    def plugins(phase, ready, reason=""):
        registered = entry[phase + "_checks"]
        if not registered:
            checks[phase + "-plugins"] = {"status": "NOT_APPLICABLE", "reason": "No reference checks declared"}
        for check in registered:
            name = phase + "-" + check["id"]
            report = out / (name + ".json")
            report.unlink(missing_ok=True)
            (out / (name + ".log")).unlink(missing_ok=True)
            if not ready:
                blocked(name, reason)
                continue
            command = [sys.executable, str(root / check["script"]), *check["args"],
                       "--root", str(root), "--project", project.as_posix(),
                       "--report", str(report)]
            if phase == "design":
                command += ["--netlist", str(out / "schematic.xml")]
            proc = run(name, command)

            def verify():
                data = json.loads(report.read_text(encoding="utf-8"))
                require(data["status"] == "PASS" and data["physical_acceptance"] is False,
                        "Plugin report must attest only a successful digital/reference check")
            assess(name, proc, verify)
            if proc is not None and proc.returncode != 0 and report.is_file():
                try:
                    if json.loads(report.read_text(encoding="utf-8")).get("status") == "BLOCKED":
                        blocked(name, "Check prerequisites unresolved; inspect plugin report")
                except (OSError, ValueError, TypeError):
                    pass

    if args.phase == "reference":
        plugins("reference", submodules(), "Reference submodules unavailable")
    else:
        pro, sch, pcb = [project.with_suffix(s) for s in (".kicad_pro", ".kicad_sch", ".kicad_pcb")]
        missing = [str(p) for p in (pro, sch, pcb) if not (root/p).is_file()]
        checks["design_artifacts"] = {"status": "BLOCKED", "reason": "Missing: " + ", ".join(missing)} if missing else {"status": "PASS"}
        # If no design exists, avoid downloading a large tool image merely to report missing artifacts.
        if not (root/sch).is_file() and not (root/pcb).is_file():
            for name in ("version", "erc", "drc", "netlist"):
                blocked(name, "No schematic or PCB yet")
            plugins("design", False, "No schematic or PCB yet")
        else:
            image_ready = submodules()
            if args.docker and image_ready:
                image = run("image", ["docker", "pull", IMAGE])
                image_ready = assess("image", image, lambda: None)
            if image_ready:
                version = run("version", cli + ["version"])
                ready = assess("version", version, lambda: require(version.stdout.strip() == VERSION, "Wrong KiCad version"))
            else:
                ready = False
                blocked("version", "Pinned image unavailable")
            if ready and (root/sch).is_file():
                erc = run("erc", cli + ["sch", "erc", "--severity-all", "--exit-code-violations",
                                         "--format", "json", "-o", str(out_rel/"erc.json"), str(sch)])
                assess("erc", erc, lambda: check_report(out/"erc.json", "erc"))
                net = run("netlist", cli + ["sch", "export", "netlist", "--format", "kicadxml",
                                           "-o", str(out_rel/"schematic.xml"), str(sch)])
                net_ready = assess("netlist", net, lambda: require(ET.parse(out/"schematic.xml").getroot().tag == "export", "Invalid netlist"))
            else:
                net_ready = False
                blocked("erc", "Schematic or pinned KiCad unavailable")
                blocked("netlist", "Schematic or pinned KiCad unavailable")
            if ready and (root/pcb).is_file() and (root/sch).is_file():
                drc = run("drc", cli + ["pcb", "drc", "--refill-zones", "--schematic-parity",
                                         "--severity-all", "--exit-code-violations", "--format", "json",
                                         "-o", str(out_rel/"drc.json"), str(pcb)])
                assess("drc", drc, lambda: check_report(out/"drc.json", "drc"))
            else:
                blocked("drc", "Both schematic and PCB plus pinned KiCad required for parity")
            plugins("design", net_ready and not missing, "Native netlist and all project artifacts required")
    success = all(v["status"] in {"PASS", "NOT_APPLICABLE"} for v in checks.values())
    summary["status"] = "PASS" if success else ("FAIL" if any(v["status"] == "FAIL" for v in checks.values()) else "BLOCKED")
    (out/"summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

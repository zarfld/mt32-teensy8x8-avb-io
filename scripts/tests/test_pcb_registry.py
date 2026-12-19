"""Registry and orchestrator integration tests with two distinct synthetic projects."""
import copy
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pcb_registry as registry
import run_kicad_checks as native


PLUGIN = """import argparse, json, pathlib, sys
p=argparse.ArgumentParser()
p.add_argument('mode')
p.add_argument('--root',required=True)
p.add_argument('--project',required=True)
p.add_argument('--report',required=True)
p.add_argument('--netlist')
a=p.parse_args()
if a.netlist and not pathlib.Path(a.netlist).is_file():
    sys.exit(2)
if a.mode == 'missing':
    sys.exit(0)
if a.mode == 'bad':
    pathlib.Path(a.report).write_text(json.dumps({'status':'FAIL','physical_acceptance':False}))
    sys.exit(1)
pathlib.Path(a.report).write_text(json.dumps({'status':'PASS','physical_acceptance':False,'project':a.project}))
"""


class MultiProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/"hardware").mkdir()
        (self.root/"scripts").mkdir()
        (self.root/"scripts/check.py").write_text(PLUGIN)
        self.entries = [self.project("board-a"), self.project("board-b")]
        self.save()

    def project(self, name):
        return {"id":name, "project":f"hardware/{name}/kicad/{name}", "submodules":[],
                "reference_checks":[{"id":"ref", "script":"scripts/check.py", "args":["pass"]}],
                "design_checks":[{"id":"connections", "script":"scripts/check.py", "args":["pass"]}]}

    def save(self):
        (self.root/registry.REGISTRY).write_text(json.dumps({"schema_version":1,"projects":self.entries}))

    def run_phase(self, name, phase):
        # Exercise the real CLI against a disposable repository, not a mock runner.
        result = subprocess.run([sys.executable, str(registry.ROOT/"scripts/run_kicad_checks.py"),
                                 "--root", str(self.root), "--project-id", name, "--phase", phase],
                                capture_output=True,text=True)
        summary = self.root/"output/pcb-validation"/name/phase/"summary.json"
        return result, json.loads(summary.read_text()) if summary.exists() else None

    def test_two_projects_in_matrix(self):
        self.assertEqual(registry.matrix(registry.load_registry(self.root)),
                         {"include":[{"project_id":"board-a"},{"project_id":"board-b"}]})

    def test_missing_projects_remain_blocked(self):
        for name in ("board-a","board-b"):
            run, summary = self.run_phase(name,"native")
            self.assertNotEqual(run.returncode,0)
            self.assertEqual(summary["status"],"BLOCKED")
            self.assertEqual(summary["project_id"],name)
            self.assertEqual(summary["checks"]["design-connections"]["status"],"BLOCKED")

    def test_same_runner_executes_both_project_plugins(self):
        for name in ("board-a","board-b"):
            run, summary = self.run_phase(name,"reference")
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            report = self.root/"output/pcb-validation"/name/"reference/reference-ref.json"
            self.assertEqual(json.loads(report.read_text())["project"], f"hardware/{name}/kicad/{name}")
            self.assertEqual(summary["checks"]["reference-ref"]["status"],"PASS")

    def test_failure_does_not_affect_other_project(self):
        self.entries[1]["reference_checks"][0]["args"]=["bad"]
        self.save()
        self.assertEqual(self.run_phase("board-a","reference")[0].returncode,0)
        run, summary = self.run_phase("board-b","reference")
        self.assertNotEqual(run.returncode,0)
        self.assertEqual(summary["checks"]["reference-ref"]["status"],"FAIL")

    def test_multiple_plugins_all_execute_even_after_failure(self):
        failing = copy.deepcopy(self.entries[0]["reference_checks"][0])
        failing["id"]="bad"
        failing["args"]=["bad"]
        self.entries[0]["reference_checks"].insert(0,failing)
        self.save()
        run, summary = self.run_phase("board-a","reference")
        self.assertNotEqual(run.returncode,0)
        self.assertEqual(summary["checks"]["reference-bad"]["status"],"FAIL")
        self.assertEqual(summary["checks"]["reference-ref"]["status"],"PASS")

    def test_zero_exit_missing_report_cannot_pass_even_after_prior_pass(self):
        self.assertEqual(self.run_phase("board-a","reference")[0].returncode,0)
        self.entries[0]["reference_checks"][0]["args"]=["missing"]
        self.save()
        run, summary = self.run_phase("board-a","reference")
        self.assertNotEqual(run.returncode,0)
        self.assertEqual(summary["checks"]["reference-ref"]["status"],"FAIL")

    def test_native_dispatch_uses_each_registered_project_and_plugin(self):
        # Mock only the KiCad process at the boundary, to verify orchestration,
        # exact arguments, project isolation, and real Python plugin execution.
        # This is NOT a native KiCad design verification.
        for entry in self.entries:
            stem = self.root/entry["project"]
            stem.parent.mkdir(parents=True)
            for ext in (".kicad_pro", ".kicad_sch", ".kicad_pcb"):
                stem.with_suffix(ext).touch()
        actual_run = subprocess.run
        calls = []

        def fake_cli(cmd, **kwargs):
            if cmd[0] != "kicad-cli":
                return actual_run(cmd, **kwargs)
            calls.append(cmd)
            if cmd[1:] == ["version"]:
                return subprocess.CompletedProcess(cmd, 0, stdout=native.VERSION+"\n")
            report = self.root/cmd[cmd.index("-o")+1]
            if cmd[1:3] == ["sch","export"]:
                report.write_text("<export/>")
            else:
                data = {"kicad_version":native.VERSION,"included_severities":["error","warning","exclusion"],"ignored_checks":[]}
                if cmd[1:3] == ["sch","erc"]:
                    data["sheets"] = [{"violations":[]}]
                elif cmd[1:3] == ["pcb","drc"]:
                    self.assertIn("--schematic-parity",cmd)
                    self.assertIn("--refill-zones",cmd)
                    data.update(violations=[],unconnected_items=[],schematic_parity=[])
                    if "board-b" in cmd[-1]:
                        data["unconnected_items"]=[{"type":"unconnected_items"}]
                else:
                    self.fail(f"Unexpected native invocation {cmd}")
                report.write_text(json.dumps(data))
            return subprocess.CompletedProcess(cmd,0,stdout="synthetic CLI")

        for name, expected in (("board-a",0),("board-b",1)):
            with patch.object(sys,"argv",["run_kicad_checks.py","--root",str(self.root),
                                          "--project-id",name,"--phase","native"]):
                with patch.object(native.subprocess,"run",side_effect=fake_cli):
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(native.main(),expected)
            report = self.root/"output/pcb-validation"/name/"native/design-connections.json"
            self.assertEqual(json.loads(report.read_text())["project"],f"hardware/{name}/kicad/{name}")
        for name in ("board-a","board-b"):
            self.assertTrue(any(c[-1] == f"hardware/{name}/kicad/{name}.kicad_pcb" for c in calls))

    def test_unregistered_board_fails_discovery(self):
        p = self.root/"hardware/other/kicad/other.kicad_pcb"
        p.parent.mkdir(parents=True)
        p.touch()
        with self.assertRaisesRegex(registry.ValidationError,"Unregistered"):
            registry.load_registry(self.root)

    def test_unregistered_schematic_fails_discovery(self):
        p = self.root/"hardware/other/kicad/other.kicad_sch"
        p.parent.mkdir(parents=True)
        p.touch()
        with self.assertRaisesRegex(registry.ValidationError,"Unregistered"):
            registry.load_registry(self.root)

    def test_hierarchical_sheet_allowed(self):
        p = self.root/"hardware/board-a/kicad/child.kicad_sch"
        p.parent.mkdir(parents=True)
        p.touch()
        self.assertEqual(len(registry.load_registry(self.root)),2)

    def test_duplicate_project_rejected(self):
        self.entries.append(copy.deepcopy(self.entries[0]))
        self.save()
        with self.assertRaisesRegex(registry.ValidationError,"Duplicate project"):
            registry.load_registry(self.root)

    def test_missing_plugin_rejected(self):
        self.entries[0]["design_checks"][0]["script"]="scripts/nonexistent.py"
        self.save()
        with self.assertRaisesRegex(registry.ValidationError,"missing Python"):
            registry.load_registry(self.root)

    def test_empty_design_tests_rejected(self):
        self.entries[0]["design_checks"]=[]
        self.save()
        with self.assertRaisesRegex(registry.ValidationError,"at least one"):
            registry.load_registry(self.root)

    def test_path_escape_rejected(self):
        self.entries[0]["project"]="hardware/../../other"
        self.save()
        with self.assertRaisesRegex(registry.ValidationError,"Invalid hardware path"):
            registry.load_registry(self.root)

    def test_override_report_rejected(self):
        self.entries[0]["design_checks"][0]["args"]=["--report=other"]
        self.save()
        with self.assertRaisesRegex(registry.ValidationError,"invalid check arguments"):
            registry.load_registry(self.root)


if __name__ == "__main__":
    unittest.main()

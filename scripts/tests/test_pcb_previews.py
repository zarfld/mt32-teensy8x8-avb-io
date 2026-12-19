"""Regression tests for generic preview generation and publication identity."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_pcb_previews as render
from stage_pcb_previews import stage
from pcb_registry import ValidationError

SHA = "a" * 40
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aYZQAAAAASUVORK5CYII=")
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><rect width="1" height="1"/></svg>'


class PreviewStaging(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.artifacts = self.root / "artifacts"
        self.artifacts.mkdir()
        (self.root / "scripts").mkdir()
        (self.root / "scripts/check.py").write_text("")
        entries = []
        for pid, layers in (("primary", ["F.Cu", "B.Cu"]),
                            ("secondary", ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"])):
            project = Path("hardware") / pid / "pcb"
            board = self.root / project.with_suffix(".kicad_pcb")
            board.parent.mkdir(parents=True)
            board.write_text('(kicad_pcb (layers ' + ' '.join(
                f'({i} "{layer}" signal)' for i, layer in enumerate(layers)) + '))')
            entry = {"id": pid, "project": str(project), "submodules": [], "reference_checks": [],
                     "design_checks": [{"id": "test", "script": "scripts/check.py", "args": []}]}
            entries.append(entry)
            manifest_dir = self.artifacts / f"preview-{pid}"
            manifest_dir.mkdir()
            files = []
            for name in render.preview_commands(project.with_suffix(".kicad_pcb"), Path("."), layers):
                path = manifest_dir / name
                path.write_bytes(PNG if path.suffix == ".png" else SVG.encode())
                files.append(render.inspect_image(path))
            (manifest_dir / "manifest.json").write_text(json.dumps({
                "status": "PASS", "project_id": pid, "project": str(project.with_suffix(".kicad_pcb")),
                "source_commit": SHA, "kicad_version": render.VERSION, "physical_acceptance": False,
                "files": files, "board_sha256": render.digest(board), "copper_layers": layers}))
            (manifest_dir / "render.log").write_text("Not a public asset")
        (self.root / "hardware/pcb-projects.json").write_text(json.dumps({
            "schema_version": 1, "projects": entries}))
        self.dest = self.root / "publish"

    def run_stage(self):
        return stage(self.root, self.artifacts, self.dest, SHA, "101")

    def test_generic_two_board_publication(self):
        index = self.run_stage()
        self.assertEqual(set(index["projects"]), {"primary", "secondary"})
        self.assertTrue((self.dest / "secondary/copper-in2-cu.svg").exists())
        self.assertFalse((self.dest / "primary/copper-in2-cu.svg").exists())
        self.assertFalse((self.dest / "primary/render.log").exists())

    def test_missing_board_artifact(self):
        (self.artifacts / "preview-secondary").rename(self.root / "missing")
        with self.assertRaisesRegex(ValidationError, "Missing or unexpected"):
            self.run_stage()

    def test_wrong_source_commit(self):
        mf = self.artifacts / "preview-primary/manifest.json"
        data = json.loads(mf.read_text())
        data["source_commit"] = "b" * 40
        mf.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValidationError, "identity/status"):
            self.run_stage()

    def test_changed_board(self):
        board = self.root / "hardware/primary/pcb.kicad_pcb"
        board.write_text(board.read_text() + "\n")
        with self.assertRaisesRegex(ValidationError, "identity/status"):
            self.run_stage()

    def test_invalid_image(self):
        (self.artifacts / "preview-primary/top.png").write_bytes(b"bad")
        with self.assertRaisesRegex(ValidationError, "PNG"):
            self.run_stage()

    def test_missing_layer(self):
        mf = self.artifacts / "preview-secondary/manifest.json"
        data = json.loads(mf.read_text())
        data["files"].pop()
        mf.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValidationError, "file list"):
            self.run_stage()

    def test_no_stale_output(self):
        self.dest.mkdir()
        (self.dest / "old").write_text("old")
        with self.assertRaisesRegex(ValidationError, "new or empty"):
            self.run_stage()

    def test_mirrored_bottom_plot(self):
        commands = render.preview_commands(Path("pcb.kicad_pcb"), Path("out"), ["F.Cu", "B.Cu"])
        self.assertIn("--mirror", commands["copper-b-cu.svg"])
        self.assertNotIn("--mirror", commands["copper-f-cu.svg"])
        self.assertIn("--check-zones", commands["copper-f-cu.svg"])


class GitPublisher(unittest.TestCase):
    def test_push_isolated_and_stale_commit_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local = root / "local"
            remote = root / "remote.git"
            script = Path(__file__).resolve().parents[1] / "publish_pcb_previews.sh"

            def git(*args, cwd=local):
                return subprocess.run(["git", *args], cwd=cwd, check=True, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()

            git("init", "--bare", str(remote), cwd=root)
            git("init", "-b", "main", str(local), cwd=root)
            git("config", "user.name", "test")
            git("config", "user.email", "test@example.invalid")
            git("remote", "add", "origin", str(remote))
            (local / "README.md").write_text("Design")
            git("add", ".")
            git("commit", "-m", "source")
            source = git("rev-parse", "HEAD")
            git("push", "origin", "main")
            git("switch", "--orphan", "pcb-previews")
            (local / "index.json").write_text(json.dumps({"schema_version": 1, "projects": {},
                                                            "source_commit": source}))
            (local / "old.png").write_bytes(PNG)
            git("add", ".")
            git("commit", "-m", "seed")
            git("push", "origin", "pcb-previews")
            seed = git("rev-parse", "HEAD")
            git("switch", "main")
            staged = root / "stage"
            staged.mkdir()
            (staged / "index.json").write_text(json.dumps({"schema_version": 1, "projects": {"board": {}},
                                                           "source_commit": source}))
            (staged / "top.png").write_bytes(PNG)
            def publish(sha):
                return subprocess.run(["bash", str(script), sha, str(staged), str(root / "assets")],
                                      cwd=local, check=True, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            publish(source)
            old = git("rev-parse", "refs/remotes/origin/pcb-previews")
            self.assertNotEqual(old, seed)
            self.assertEqual(git("ls-remote", "origin", "refs/heads/main").split()[0], source)
            self.assertEqual(git("ls-tree", "--name-only", old).splitlines(), ["index.json", "top.png"])
            (local / "README.md").write_text("New main")
            git("add", ".")
            git("commit", "-m", "new source")
            git("push", "origin", "main")
            self.assertIn("Publication skipped", publish(source).stdout)
            self.assertEqual(git("ls-remote", "origin", "refs/heads/pcb-previews").split()[0], old)


if __name__ == "__main__":
    unittest.main()

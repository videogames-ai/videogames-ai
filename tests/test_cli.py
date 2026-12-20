import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import videogames_ai as vg

FIXTURE = Path(__file__).parent / "fixtures" / "duel"


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.game = self.base / "game checkout"
        shutil.copytree(FIXTURE, self.game)
        self.project = self.base / "my bot"
        home = patch.dict(os.environ, VGSAI_HOME=str(self.base / "config"))
        home.start()
        self.addCleanup(home.stop)

    def invoke(self, *args, cwd=None, status=0):
        cmd = [sys.executable, "-m", "videogames_ai.cli", *args, "--json"]
        result = subprocess.run(
            cmd, cwd=cwd or self.base, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_link_persists_without_running_game(self):
        self.assertEqual(vg.games(), [])
        with self.assertRaisesRegex(ValueError, "link"):
            vg.describe("unknown")
        (self.game / "run.py").write_text("raise AssertionError()", encoding="utf-8")
        result = self.invoke("link", "game checkout", "--python", sys.executable)
        self.assertEqual(result["path"], str(self.game.resolve()))
        self.assertEqual(vg.games(), ["duel"])
        self.assertEqual(self.invoke("describe", "duel")["buttons"], ["GO"])
        self.assertEqual(self.invoke("games")["games"], [vg.describe("duel")])
        self.assertEqual(vg.link(self.game, python=sys.executable), result)
        with self.assertRaisesRegex(ValueError, "already linked"):
            vg.link(FIXTURE)
        self.invoke("unlink", "duel")
        self.assertTrue(self.game.exists())
        self.assertEqual(vg.games(), [])

    def test_alternate_python_gets_only_sdk_sources(self):
        from videogames_ai.registry import linked

        vg.link(self.game, python=sys.executable)
        temp = self.base / "bridge"
        with patch.dict(os.environ, {"PYTHONPATH": ""}):
            env = linked("duel").environment(temp)
        self.assertEqual(env["PYTHONPATH"].split(os.pathsep), [str(self.game.resolve()), str(temp)])
        self.assertTrue((temp / "videogames_ai" / "agent.py").is_file())
        self.assertEqual([f.name for f in temp.iterdir()], ["videogames_ai"])
        self.invoke("init", "duel", self.project)
        self.assertTrue(self.invoke("test", cwd=self.project)["passed"])

    def test_moved_checkout_and_changed_id(self):
        vg.link(self.game)
        manifest = self.game / "vgsai-game.toml"
        manifest.write_text(manifest.read_text().replace('id = "duel"', 'id = "other"'))
        with self.assertRaisesRegex(ValueError, "ID changed"):
            vg.describe("duel")
        self.game.rename(self.base / "moved")
        self.assertIn("error", self.invoke("games")["games"][0])
        vg.unlink("duel")
        self.assertEqual(vg.games(), [])

    def test_reject_bad_manifests_and_escaping_paths(self):
        manifest = self.game / "vgsai-game.toml"
        original = manifest.read_text()
        for key, replacement in (
            ('id = "duel"', 'id = "../unsafe"'),
            ("protocol = 1", "protocol = 2"),
            ('["python", "run.py"]', '"python run.py"'),
            ('default = "starter"', 'default = ".."'),
            ("files = ", "unlisted = "),
            ('"vgsai.toml", ', ""),
            ('"policy.py"', '"../run.py"'),
            ('"policy.py"', '"tests"'),
            ('"policy.py"', '"missing.py"'),
            ('"policy.py"', json.dumps(str(self.game / "run.py"))),
            ("play = true", 'play = "yes"'),
        ):
            manifest.write_text(original.replace(key, replacement))
            with self.subTest(key=key), self.assertRaises(ValueError):
                vg.link(self.game)
        with self.assertRaises(ValueError):
            vg.unlink("../other")
        self.assertEqual(vg.games(), [])

    def test_generate_and_run_an_independent_game(self):
        vg.link(self.game)
        result = self.invoke("init", "duel", self.project)
        self.assertEqual(result["agent"], "policy:Bot")
        self.assertTrue(self.invoke("test", cwd=self.project)["passed"])
        report = self.invoke(
            "benchmark", "--pairs", "2", "--seed", "0", "--output", "result.json", cwd=self.project
        )
        self.assertEqual(json.loads((self.project / "result.json").read_text()), report)
        self.assertEqual(report["settings"]["last_seed"], 1)
        self.assertEqual(report["settings"]["agent"], "policy:Bot")
        self.assertEqual(report["summary"]["wins"], 4)
        self.assertEqual(report["verification"], "local")
        self.assertEqual(report["format"], "vgai-benchmark-v1")
        self.assertTrue(report["complete"])
        match = self.invoke("play", "--human-side", "blue", cwd=self.project)
        self.assertTrue(match["completed"])
        self.assertEqual(match["human_side"], "blue")
        self.assertEqual(match["seed"], 100)

    def test_init_copies_only_declared_files(self):
        vg.link(self.game)
        starter = self.game / "starter"
        for name in (".env.local", "private-checkpoint.pt", "tests/debug.log"):
            (starter / name).write_text("private")
        self.invoke("init", "duel", self.project)
        files = self.project.rglob("*")
        self.assertEqual(
            {p.relative_to(self.project).as_posix() for p in files if p.is_file()},
            {"vgsai.toml", "policy.py", "tests/test_policy.py"},
        )

    def test_reject_symlink_in_declared_file_path(self):
        vg.link(self.game)
        folder = self.game / "starter" / "tests"
        folder.rename(self.base / "outside")
        folder.symlink_to(self.base / "outside", target_is_directory=True)
        self.invoke("init", "duel", self.project, status=1)
        self.assertFalse(self.project.exists())

    def test_project_discovery_requires_tests_and_finds_nested_packages(self):
        vg.link(self.game)
        self.invoke("init", "duel", self.project)
        tests = self.project / "tests"
        module = tests / "test_policy.py"
        source = module.read_text()
        module.write_text("# no tests yet\n")
        self.assertFalse(self.invoke("test", cwd=self.project, status=1)["passed"])
        module.unlink()
        nested = tests / "unit"
        nested.mkdir()
        (nested / "__init__.py").touch()
        (nested / module.name).write_text(source)
        self.assertTrue(self.invoke("test", cwd=self.project)["passed"])

    def test_output_path_checked_before_running_and_created_for_save(self):
        vg.link(self.game)
        self.invoke("init", "duel", self.project)
        target = self.project / "reports" / "trial" / "result.json"
        report = self.invoke("benchmark", "--output", target, cwd=self.project)
        self.assertEqual(json.loads(target.read_text()), report)
        (self.game / "run.py").write_text('open("started", "w").close()\n')
        for bad_path in (target.parent, target / "result.json"):
            error = self.invoke("benchmark", "--output", bad_path, cwd=self.project, status=1)
            self.assertIn("report", error["error"])
            self.assertFalse((self.game / "started").exists())

    def test_output_inside_new_recording_directory(self):
        manifest = self.game / "vgsai-game.toml"
        manifest.write_text(manifest.read_text().replace("play = true", "replay = true"))
        runner = self.game / "run.py"
        runner.write_text(
            runner.read_text() + '\nPath(request["record_dir"]).mkdir(parents=True)\n'
        )
        vg.link(self.game)
        self.invoke("init", "duel", self.project)
        runs = self.project / "runs"
        recording = runs / "first"
        args = ("benchmark", "--record-dir", recording, "--output")
        for bad_path in (runs, recording):
            self.invoke(*args, bad_path, cwd=self.project, status=1)
            self.assertFalse(runs.exists())
        target = recording / "report.json"
        report = self.invoke(*args, target, cwd=self.project)
        self.assertEqual(json.loads(target.read_text()), report)

    def test_nonfinite_metrics_return_json_errors(self):
        vg.link(self.game)
        self.invoke("init", "duel", self.project)
        report = self.invoke("benchmark", cwd=self.project)
        report["matches"][0]["metrics"] = {"loss": "INVALID"}
        response = json.dumps(
            {"protocol": 1, "game": "duel", "operation": "benchmark", "result": report}
        )
        for value in ("NaN", "Infinity", "-Infinity", "1e999"):
            with self.subTest(value=value):
                payload = response.replace('"INVALID"', value)
                (self.game / "run.py").write_text(
                    f"import sys\nfrom pathlib import Path\nPath(sys.argv[-1]).write_text({payload!r})"
                )
                error = self.invoke("benchmark", cwd=self.project, status=1)
                self.assertIn("non-finite", error["error"])

    def test_protect_project_and_reject_symlink_in_template(self):
        vg.link(self.game)
        self.invoke("init", "duel", self.project)
        bot = self.project / "policy.py"
        bot.write_text("# preserve this\n")
        self.invoke("init", "duel", self.project, status=1)
        self.assertEqual(bot.read_text(), "# preserve this\n")
        self.assertFalse(self.invoke("test", cwd=self.project, status=1)["passed"])
        (self.project / "vgsai.toml").write_text('pairs = "2"\n')
        self.assertIn("pairs", self.invoke("benchmark", cwd=self.project, status=1)["error"])
        (self.game / "starter" / "escaping").symlink_to(bot)
        self.invoke("init", "duel", "unsafe", status=1)
        self.assertFalse((self.base / "unsafe").exists())

    def test_json_errors(self):
        self.assertIn("error", self.invoke("benchmark", "--seed", "bad", status=2))
        self.assertIn("error", self.invoke("describe", status=2))
        self.assertIn("error", self.invoke("play", status=1))
        self.assertIn("error", self.invoke("test", status=1))
        self.assertIn("error", self.invoke("init", "bad", "demo", status=1))
        self.assertFalse((self.base / "demo").exists())

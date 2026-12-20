import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import videogames_ai as vg
from videogames_ai.registry import Game


def row(side, score=(3, 1), done=True, seed=42):
    return {
        "agent_side": side,
        "seed": seed,
        "score_for": score[0],
        "score_against": score[1],
        "completed": done,
    }


class BenchmarkTests(unittest.TestCase):
    def report(self, matches, missing=None, **options):
        data = {"settings": {}, "matches": matches, "missing": missing or []}
        with patch("videogames_ai.runner._run", return_value=data):
            return vg.benchmark("duel", agent="policy:Bot", **options)

    def test_score_summary(self):
        result = self.report(
            [row("a"), row("b", (1, 3)), row("a", (2, 2), seed=43), row("b", (4, 0), seed=43)],
            pairs=2,
        )
        self.assertTrue(result.complete)
        self.assertEqual(
            result.summary,
            {
                "wins": 2,
                "losses": 1,
                "draws": 1,
                "completed": 4,
                "incomplete": 0,
                "missing": 0,
                "score_for": 10,
                "score_against": 6,
            },
        )

    def test_partial_matches(self):
        result = self.report([row("a", done=False)], [{"agent_side": "b", "seed": 42}])
        self.assertFalse(result.complete)
        self.assertEqual(result.summary["wins"], 0)
        self.assertEqual(result.summary["incomplete"], 1)
        self.assertEqual(result.summary["missing"], 1)

    def test_malformed_matches(self):
        for rows in (
            [],
            [row("a")],
            [row("a"), row("a")],
            [row("a"), row("b", seed=47)],
            [row("a"), row("b", done=1)],
            [row("a"), row("b", (None, 1))],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.report(rows)

    def test_invalid_requests_and_capabilities(self):
        game = Game(Path.cwd(), {"capabilities": {"benchmark": True}})
        with (
            patch("videogames_ai.runner.linked", return_value=game),
            patch("videogames_ai.runner.subprocess.run") as run,
        ):
            for options in (
                {"pairs": 0},
                {"pairs": True},
                {"seed": -1},
                {"seconds": 0},
                {"record_dir": "runs"},
            ):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    vg.benchmark("duel", agent="policy:Bot", **options)
            with self.assertRaises(ValueError):
                vg.play("duel", agent="policy:Bot")
            run.assert_not_called()

    def test_runner_failures(self):
        game = Game(
            Path.cwd(), {"runner": {"command": ["fake"]}, "capabilities": {"benchmark": True}}
        )

        def launch(command, **kwargs):
            if response is not None:
                Path(command[-1]).write_text(json.dumps(response))
            return SimpleNamespace(returncode=1)

        with (
            patch("videogames_ai.runner.linked", return_value=game),
            patch("videogames_ai.runner.subprocess.run", side_effect=launch),
        ):
            for response, error in (
                (None, "no response"),
                ({"protocol": 2}, "protocol"),
                (
                    {"protocol": 1, "game": "duel", "operation": "benchmark", "error": "bad bot"},
                    "bad bot",
                ),
                (
                    {"protocol": 1, "game": "duel", "operation": "benchmark", "result": {}},
                    "exit code",
                ),
            ):
                with (
                    self.subTest(response=response),
                    self.assertRaisesRegex((ValueError, RuntimeError), error),
                ):
                    vg.benchmark("duel", agent="policy:Bot")

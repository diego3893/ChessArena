"""自评脚本应按被测方的实际尝试次数计算非法率。"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assignments import grade
from chessarena.builtin.random_agent import RandomAgent


class RetryAgent(RandomAgent):
    def choose_move(self, state):
        self.game.submit("a1b3")  # a1 的车不能这样走
        return super().choose_move(state)


class TestGrade(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)

    def grade_match(self, student, opponent):
        players = {"retry": RetryAgent, "legal": RandomAgent}
        argv = ["grade.py", student, "--games", "2", "--max-plies", "3"]
        with (
            patch.object(grade, "BASELINES", (opponent,)),
            patch.object(sys, "argv", argv),
            patch("chessarena.core.arena.resolve_player",
                  side_effect=lambda spec, **kwargs: players[spec]()),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(grade.main(), 0)
        return json.loads(Path(f"runs/grade-{student}.json").read_text(encoding="utf-8"))

    def test_student_retries_every_move(self):
        report = self.grade_match("retry", "legal")
        self.assertEqual(report["summary"]["legal"]["illegal_rate"], 50.0)
        games = report["games"]
        self.assertEqual([g["plies"] for g in games], [3, 3])
        self.assertEqual([g["rejected"] for g in games], [2, 1])
        self.assertEqual([g["agent_plies"] for g in games], [2, 1])
        self.assertEqual([g["agent_rejected"] for g in games], [2, 1])

    def test_only_opponent_retries(self):
        report = self.grade_match("legal", "retry")
        self.assertEqual(report["summary"]["retry"]["illegal_rate"], 0.0)
        self.assertEqual([g["rejected"] for g in report["games"]], [1, 2])
        self.assertEqual([g["agent_rejected"] for g in report["games"]], [0, 0])

"""The loophole check: an implementation that handles only the instruction's examples must fail
a feature test."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from taskproof import validate
from taskproof.candidate import Candidate
from taskproof.executor import GradeResult
from taskproof.generate import has_examples
from taskproof.pipeline import strength_problems
from taskproof.report import _loophole_text

PREFIX = "tests/test_tp_demo.py::"
F2P = [PREFIX + n for n in ("test_r1_a", "test_r1_b", "test_r2_a")]


def candidate() -> Candidate:
    c = Candidate(slug="demo", area="types.py", axis="value-parsing", idea="")
    c.spec = {"title": "Demo", "requirements": [{"id": "R1", "text": "a"}, {"id": "R2", "text": "b"}]}
    c.tests, c.test_name = "def test_r1_a():\n    pass\n", "test_tp_demo.py"
    return c


def graded(outcomes: dict, reward: float):
    f = SimpleNamespace(target=SimpleNamespace(test_dir="tests"), stage_dir=Path("unused"),
                        executor=SimpleNamespace(grade=lambda *a, **k: GradeResult(reward, "feature", None, outcomes)))
    with mock.patch.object(validate, "write_tests_dir", return_value=Path("unused")):
        return validate.run_loophole(f, candidate(), F2P, "+++ b/src/click/types.py\n+x = 1\n")


class LoopholeTests(unittest.TestCase):
    def test_a_failing_feature_test_detects_it(self):
        got = graded({F2P[0]: "passed", F2P[1]: "failed", F2P[2]: "failed"}, 1 / 3)
        self.assertEqual(got["status"], "detected")
        self.assertEqual((got["failed"], got["tests"]), (2, 3))
        self.assertEqual(got["failed_by_requirement"], {"R1": 1, "R2": 1})

    def test_passing_every_feature_test_is_undetected(self):
        got = graded({n: "passed" for n in F2P}, 1.0)
        self.assertEqual(got["status"], "undetected")

    def test_quality_gate(self):
        cfg = {"min_mutation_score": 0.8, "loophole_check": True}
        strong = {"score": 1.0}
        undetected = {"status": "undetected", "reward": 1.0}
        self.assertEqual(len(strength_problems(cfg, strong, [], {}, undetected)), 1)
        self.assertEqual(strength_problems(cfg, strong, [], {"loophole": {"class": "equivalent"}}, undetected), [])
        self.assertEqual(strength_problems(cfg, strong, [], {}, {"status": "detected", "reward": 0.4}), [])
        self.assertEqual(strength_problems(cfg, strong, [], {}, {"status": "no-variant"}), [])
        self.assertEqual(strength_problems({**cfg, "loophole_check": False}, strong, [], {}, undetected), [])

    def test_examples_are_needed(self):
        self.assertFalse(has_examples({"requirements": [{"id": "R1", "text": "a", "example": ""}]}))
        self.assertTrue(has_examples({"requirements": [{"id": "R1", "text": "a", "example": "f(1) == 2"}]}))
        self.assertTrue(has_examples({"example": "import click", "requirements": []}))

    def test_report_text(self):
        self.assertIn("2 of 3 feature tests fail", _loophole_text({"status": "detected", "reward": 0.33,
                                                                   "failed": 2, "tests": 3}))
        self.assertIn("NOT detected", _loophole_text({"status": "undetected", "reward": 1.0}))


if __name__ == "__main__":
    unittest.main()

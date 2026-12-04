import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from taskproof.util import package_file


def load_grader(tests_dir: Path, mode: str = "full"):
    spec = importlib.util.spec_from_file_location("tp_grade_under_test", package_file("grader", "grade.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.TESTS = tests_dir
    module.MODE = mode
    module.APP = Path("/work/app")
    return module


class ScoringTests(unittest.TestCase):
    """The participant guide's rule: 0.0 if any regression test fails, otherwise the
    share of feature tests that pass."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.f2p = ["t::a", "t::b", "t::c", "t::d"]
        self.p2p = ["old::x", "old::y"]
        (self.dir / "fail_to_pass.json").write_text(json.dumps(self.f2p))
        (self.dir / "pass_to_pass.json").write_text(json.dumps(self.p2p))

    def tearDown(self):
        self.tmp.cleanup()

    def outcomes(self, failing=(), p2p=None):
        out = {n: ("failed" if n in failing else "passed") for n in self.f2p}
        out.update(p2p or {"old::x": "passed", "old::y": "passed"})
        return out

    def test_all_pass(self):
        self.assertEqual(load_grader(self.dir).score(self.outcomes())["reward"], 1.0)

    def test_partial_credit(self):
        self.assertEqual(load_grader(self.dir).score(self.outcomes(failing={"t::a"}))["reward"], 0.75)

    def test_regression_failure_scores_zero(self):
        result = load_grader(self.dir).score(self.outcomes(p2p={"old::x": "failed", "old::y": "passed"}))
        self.assertEqual(result["reward"], 0.0)
        self.assertEqual(result["pass_to_pass"]["failing"], ["old::x"])

    def test_missing_regression_test_counts_as_failure(self):
        self.assertEqual(load_grader(self.dir).score(self.outcomes(p2p={"old::x": "passed"}))["reward"], 0.0)

    def test_skipped_regression_test_is_not_a_failure(self):
        result = load_grader(self.dir).score(self.outcomes(p2p={"old::x": "passed", "old::y": "skipped"}))
        self.assertEqual(result["reward"], 1.0)

    def test_missing_feature_test_counts_as_failure(self):
        outcomes = self.outcomes()
        del outcomes["t::d"]
        self.assertEqual(load_grader(self.dir).score(outcomes)["reward"], 0.75)

    def test_feature_mode_ignores_regression_tests(self):
        result = load_grader(self.dir, mode="feature").score(self.outcomes(p2p={"old::x": "failed"}))
        self.assertEqual(result["reward"], 1.0)

    def test_no_feature_tests_scores_zero(self):
        (self.dir / "fail_to_pass.json").write_text("[]")
        self.assertEqual(load_grader(self.dir).score({"old::x": "passed", "old::y": "passed"})["reward"], 0.0)

    def test_failure_text_is_normalized(self):
        grader = load_grader(self.dir)
        text = "/work/app/src/m.py:3 <Obj at 0x7f3a2b1c9d40> /tmp/pytest-of-root/pytest-12/test_a0/f"
        self.assertEqual(grader.normalize(text), "/app/src/m.py:3 <Obj at 0x?> /tmp/pytest-of-user/pytest-N/test_a0/f")
        windows = r"tests\test_tp_x.py:35: in test_r2_a" + "\n" + r"src\click\types.py:777: in convert"
        self.assertEqual(grader.normalize(windows), "tests/test_tp_x.py:35: in test_r2_a\nsrc/click/types.py:777: in convert")
        self.assertEqual(grader.normalize("'a\\nb' != 'c'"), "'a\\nb' != 'c'")


if __name__ == "__main__":
    unittest.main()

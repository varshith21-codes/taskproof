"""Rescue paths for candidates that would otherwise be rejected, and the helpers they use."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from taskproof import pipeline, validate
from taskproof.candidate import Candidate
from taskproof.executor import GradeResult
from taskproof.llm import LLMError, ReplayMiss
from taskproof.pipeline import Factory, Rejected, added_code_lines, scored_mutation, strength_problems

TEST_FILE = "test_tp_demo.py"
PREFIX = f"tests/{TEST_FILE}::"
TESTS = '''import click


def test_r1_a():
    assert True


def test_r1_b():
    assert True


def test_r2_a():
    assert True


def test_r2_b():
    assert True
'''


def candidate() -> Candidate:
    c = Candidate(slug="demo", area="types.py", axis="value-parsing", idea="")
    c.spec = {"title": "Demo", "requirements": [{"id": "R1", "text": "a"}, {"id": "R2", "text": "b"}]}
    c.tests, c.test_name, c.patch = TESTS, TEST_FILE, "+++ b/src/click/types.py\n+x = 1\n"
    return c


def failing_check(failing: list[str]) -> validate.Check:
    names = ["test_r1_a", "test_r1_b", "test_r2_a", "test_r2_b"]
    return validate.Check(kind="diagnose", problems=[f"{len(failing)} hidden tests fail with the reference implementation"],
                          base={PREFIX + n: "failed" for n in names},
                          oracle={PREFIX + n: "failed" if n in failing else "passed" for n in names},
                          failures={PREFIX + n: "AssertionError" for n in failing})


def factory() -> SimpleNamespace:
    return SimpleNamespace(events=lambda *a, **k: None)


def verdict(kind: str) -> dict:
    return {"verdict": kind, "explanation": "why", "fix": "how", "model": "judge-model"}


class DropUnfixableTests(unittest.TestCase):
    def rescue(self, chk, judged="tests", recheck=None, error=None):
        cand = candidate()
        diagnose = mock.Mock(return_value=verdict(judged), side_effect=error)
        check = mock.Mock(return_value=recheck or validate.Check(ok=True, f2p=[PREFIX + "test_r1_a"]))
        with mock.patch.object(pipeline.generate, "diagnose", diagnose), \
                mock.patch.object(pipeline.validate, "check", check):
            result = Factory._drop_unfixable(factory(), cand, chk)
        return cand, result, diagnose, check

    def test_minority_blamed_on_tests_is_removed_and_checked_again(self):
        cand, result, diagnose, check = self.rescue(failing_check(["test_r1_b"]))
        self.assertIsNotNone(result)
        self.assertNotIn("def test_r1_b", cand.tests)
        self.assertIn("def test_r1_a", cand.tests)
        self.assertEqual(check.call_count, 1)
        self.assertEqual(cand.f2p, [PREFIX + "test_r1_a"])
        self.assertIn("tests-dropped", [h["stage"] for h in cand.history])

    def test_majority_failing_is_not_rescued(self):
        cand, result, diagnose, _ = self.rescue(failing_check(["test_r1_a", "test_r1_b", "test_r2_a"]))
        self.assertIsNone(result)
        diagnose.assert_not_called()
        self.assertEqual(cand.tests, TESTS)

    def test_blamed_on_solution_or_spec_is_not_rescued(self):
        for judged in ("solution", "spec"):
            cand, result, _, check = self.rescue(failing_check(["test_r1_b"]), judged=judged)
            self.assertIsNone(result)
            check.assert_not_called()
            self.assertEqual(cand.tests, TESTS)

    def test_failing_recheck_restores_the_tests(self):
        recheck = validate.Check(kind="coverage", problems=["no test of R1 fails on the base commit"])
        cand, result, _, _ = self.rescue(failing_check(["test_r1_b"]), recheck=recheck)
        self.assertIsNone(result)
        self.assertEqual(cand.tests, TESTS)

    def test_judge_errors(self):
        _, result, _, _ = self.rescue(failing_check(["test_r1_b"]), error=LLMError("no model answered"))
        self.assertIsNone(result)
        with self.assertRaises(ReplayMiss):
            self.rescue(failing_check(["test_r1_b"]), error=ReplayMiss("no cached reply"))


class NothingRanTests(unittest.TestCase):
    def test_pytest_output_reaches_the_repair_prompt(self):
        """pytest exiting before any test ran (a broken conftest import) used to give empty failure text."""
        log = ("ImportError while loading conftest '/app/tests/conftest.py'.\n"
               "tests/conftest.py:3: in <module>\n    from click.exceptions import augment_usage_errors\n"
               "E   ImportError: cannot import name 'augment_usage_errors' from 'click.exceptions' "
               "(/app/src/click/exceptions.py) <module at 0x7f3a2b1c9d40>\n1 error in 0.52s\n")

        def grade(_dir, *, mode, patches=(), label=""):
            if mode == "collect-hidden":
                return GradeResult(0.0, mode, None, {PREFIX + "test_r1_a": "failed", PREFIX + "test_r2_a": "failed"})
            return GradeResult(0.0, mode, None, {}, {}, {"pytest_exit": 4}, log)

        f = SimpleNamespace(target=SimpleNamespace(test_dir="tests"), stage_dir=Path("unused"),
                            executor=SimpleNamespace(grade=grade), baseline={"flaky": [], "stable_pass": ["t::x"]})
        with mock.patch.object(validate, "write_tests_dir", return_value=Path("unused")):
            chk = validate.check(f, candidate())
        self.assertFalse(chk.ok)
        self.assertEqual(chk.kind, "solution")
        self.assertIn("pytest exit code 4", chk.problems[0])
        self.assertIn("cannot import name 'augment_usage_errors'", chk.problems[0])
        self.assertIn("1 error in N s", chk.problems[0])
        self.assertIn("0x?", chk.problems[0])
        self.assertEqual(chk.regressions, [])


class RepairMemoryTests(unittest.TestCase):
    def test_earlier_regressions_that_pass_now_are_remembered(self):
        from taskproof.pipeline import remembered_regressions
        seen = ["tests/test_imports.py::test_light_imports", "tests/test_info_dict.py::test_context"]
        self.assertEqual(remembered_regressions(seen, ["tests/test_info_dict.py::test_context"]),
                         ["tests/test_imports.py::test_light_imports"])
        self.assertEqual(remembered_regressions([], ["t::x"]), [])

    def test_click_guidance_reaches_the_solution_prompts(self):
        from taskproof import generate
        from taskproof.target import Target
        from taskproof.util import render
        target = Target.load("click", Path(__file__).resolve().parents[1] / "targets")
        self.assertIn("test_light_imports", target.code_guidance)
        for name in ("solve", "fix_solution", "spec"):
            text = render(generate.prompt(name), code_guidance=generate.code_guidance(target),
                          **{k: "x" for k in ("repo", "instruction", "files", "extra", "package_init", "source_root",
                                              "problems", "proposal", "source", "feedback", "workdir", "package")})
            self.assertIn("test_light_imports", text, name)


class SizeAndStrengthTests(unittest.TestCase):
    def test_added_code_lines_skips_blanks_comments_and_headers(self):
        patch = ("--- a/src/m.py\n+++ b/src/m.py\n@@ -1 +1,5 @@\n a = 1\n+\n+# note\n"
                 "+    # indented note\n+b = 2\n+def f():\n-c = 3\n")
        self.assertEqual(added_code_lines(patch), 2)

    def test_size_floor(self):
        f = SimpleNamespace(run_cfg={"min_patch_lines": 3})
        cand = candidate()
        cand.patch = "+++ b/src/m.py\n+a = 1\n+b = 2\n"
        with self.assertRaises(Rejected):
            Factory._require_size(f, cand)
        cand.patch += "+c = 3\n"
        Factory._require_size(f, cand)

    def test_scored_mutation_excludes_only_judged_survivors(self):
        mutants = [{"id": "m1", "killed": True}, {"id": "m2", "killed": False},
                   {"id": "m3", "killed": False}, {"id": "m4", "killed": False}]
        classes = {"m2": {"class": "equivalent", "reason": "same output"}, "m3": {"class": "gap"}}
        got = scored_mutation(mutants, classes)
        self.assertEqual((got["killed"], got["equivalent_or_unspecified"], got["score"]), (1, 1, 0.333))
        self.assertEqual([m["class"] for m in got["mutants"]], ["killed", "equivalent", "gap", "unclassified"])

    def test_strength_problems(self):
        cfg = {"min_mutation_score": 0.8, "require_ablation_detection": True}
        weak = {"score": 0.5, "mutants": [{"id": "m3", "killed": False, "class": "gap"}]}
        ablation = [{"requirement": "R1", "status": "undetected"}, {"requirement": "R2", "status": "detected"}]
        self.assertEqual(len(strength_problems(cfg, weak, ablation, {})), 2)
        self.assertEqual(len(strength_problems(cfg, weak, ablation, {"ablation-R1": {"class": "equivalent"}})), 1)
        self.assertEqual(strength_problems(cfg, {"score": 0.9}, ablation[1:], {}), [])


if __name__ == "__main__":
    unittest.main()

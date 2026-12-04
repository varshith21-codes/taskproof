import tomllib
import unittest
from types import SimpleNamespace

from taskproof import diversity, package
from taskproof.candidate import Candidate
from taskproof.context import changed_lines, file_block

DIFF = """diff --git a/src/m.py b/src/m.py
--- a/src/m.py
+++ b/src/m.py
@@ -1,3 +1,4 @@
 a = 1
+b = 2
 c = 3
@@ -10,2 +11,3 @@
 x = 1
+y = 2
"""


class ContextTests(unittest.TestCase):
    def test_changed_lines(self):
        self.assertEqual(changed_lines(DIFF), {"src/m.py": [2, 12]})

    def test_file_block_complete_or_excerpt(self):
        text = "import os\n\n\n" + "".join(f"def f{i}():\n    return {i}\n\n\n" for i in range(200))
        self.assertIn("(complete)", file_block("m.py", text, [], 100000))
        excerpt = file_block("m.py", text, [(4, 5)], 60)
        self.assertIn("excerpts only", excerpt)
        self.assertIn("def f0():", excerpt)
        self.assertNotIn("def f150():", excerpt)


def candidate(slug, axis, title, reqs):
    c = Candidate(slug=slug, area="types.py", axis=axis, idea="")
    c.spec = {"title": title, "summary": title, "requirements": [{"id": f"R{i}", "text": r} for i, r in enumerate(reqs, 1)]}
    return c


class DiversityTests(unittest.TestCase):
    def test_reworded_task_is_similar_and_a_different_one_is_not(self):
        a = diversity.fingerprint(candidate("a", "value-parsing", "Duration parameter type",
                                            ["parse 1h30m into a timedelta", "reject unknown units"]), ["types.py:Duration"])
        b = diversity.fingerprint(candidate("b", "value-parsing", "Duration type for parameters",
                                            ["parse 1h30m into timedelta", "reject an unknown unit"]), ["types.py:Duration"])
        c = diversity.fingerprint(candidate("c", "lookup-dispatch", "Command aliases for groups",
                                            ["resolve alias names to commands", "list aliases in help"]), ["core.py:Group"])
        self.assertGreater(diversity.most_similar(b, [a])[1], 0.7)
        self.assertLess(diversity.most_similar(c, [a])[1], 0.2)


class QualityGateTests(unittest.TestCase):
    CFG = {"min_mutation_score": 0.8, "require_ablation_detection": True, "second_solution_credible_reward": 0.75}

    def gate(self, evidence):
        from taskproof.pipeline import Factory
        c = candidate("t", "value-parsing", "T", ["a", "b"])
        c.evidence = evidence
        return Factory.quality_gate(SimpleNamespace(run_cfg=self.CFG, _credible_reward=lambda: 0.75), c)

    def test_strong_task_passes(self):
        ev = {"mutation": {"score": 0.9, "mutants": []},
              "ablation": [{"requirement": "R1", "status": "detected"}, {"requirement": "R2", "status": "no-variant"}],
              "second_solution": {"status": "passed", "reward": 1.0}}
        self.assertEqual(self.gate(ev), [])

    def test_weak_mutation_score_fails(self):
        ev = {"mutation": {"score": 0.5, "mutants": [{"id": "m1", "killed": False, "class": "gap"}]}, "ablation": []}
        problems = self.gate(ev)
        self.assertEqual(len(problems), 1)
        self.assertIn("m1", problems[0])

    def test_undetected_requirement_fails_unless_judged_equivalent(self):
        ev = {"mutation": {"score": 1.0}, "ablation": [{"requirement": "R1", "status": "undetected"},
                                                      {"requirement": "R2", "status": "undetected"}],
              "hardening_classes": {"ablation-R2": {"class": "equivalent"}}}
        problems = self.gate(ev)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].endswith("R1"))

    def test_disputed_second_solution(self):
        base = {"mutation": {"score": 1.0}, "ablation": []}
        disputed = {**base, "second_solution": {"status": "failed", "reward": 0.9, "failing": ["t::test_r1_a"],
                                                "diagnosis": {"verdict": "tests"}}}
        self.assertEqual(len(self.gate(disputed)), 1)
        wrong = {**base, "second_solution": {"status": "failed", "reward": 0.9, "failing": ["t::test_r1_a"],
                                             "diagnosis": {"verdict": "solution"}}}
        self.assertEqual(self.gate(wrong), [])
        weak = {**base, "second_solution": {"status": "failed", "reward": 0.4, "diagnosis": {"verdict": "tests"}}}
        self.assertEqual(self.gate(weak), [])


class ExampleCheckTests(unittest.TestCase):
    def test_which_examples_are_code(self):
        from taskproof.validate import _code_example
        self.assertIsNone(_code_example('click.Regex("x").convert("abc") raises BadParameter', require_call=True))
        self.assertIsNone(_code_example("IntRange(0, 10, step=2) accepts 4 and rejects 5", require_call=True))
        self.assertIsNone(_code_example("x = 1", require_call=True))
        self.assertEqual(_code_example("assert f(1) == 2", require_call=True), "assert f(1) == 2\n")
        self.assertEqual(_code_example("```python\nimport click\n```", require_call=False), "import click\n")

    def test_generated_example_test_compiles(self):
        from taskproof.validate import EXAMPLE_TEST
        code = EXAMPLE_TEST.format(snippets={"R1": ("assert {'a': 1} == {'a': 1}\n", "raises ValueError"),
                                             "example": ("print('hi')\n", "")}, package="click")
        compile(code, "test_tp_examples.py", "exec")
        self.assertIn("'R1'", code)


class PackageTests(unittest.TestCase):
    def test_task_toml_is_valid_and_records_the_commit(self):
        target = SimpleNamespace(name="click", base_commit="c" * 40, repo_url="https://github.com/pallets/click",
                                 repo_slug="pallets/click", release="8.5.1", license="BSD-3-Clause",
                                 language="python", test_runner="pytest")
        f = SimpleNamespace(target=target, run_cfg={"task_org": "org"})
        c = candidate("step", "value-parsing", 'Add "step" to IntRange', ["a", "b", "c"])
        c.patch = "+++ b/src/click/types.py\n+x = 1\n"
        c.f2p = ["t::test_r1_a"]
        c.models = {"solver": "gemini:gemini-3.6-flash"}
        data = tomllib.loads(package.task_toml(f, c, 2351))
        self.assertEqual(data["task"]["name"], "org/click-step")
        self.assertEqual(data["metadata"]["base_commit"], "c" * 40)
        self.assertEqual(data["metadata"]["models"]["solver"], "gemini:gemini-3.6-flash")
        self.assertEqual(data["metadata"]["harbor"]["lint"]["ignore"], ["shared-verifier"])
        self.assertNotIn("environment_mode", data["verifier"])


if __name__ == "__main__":
    unittest.main()

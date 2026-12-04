import unittest

from taskproof import testfile

EXISTING = {("click", "IntRange"), ("click", "command")}


def exists(module, name):
    return name is None or (module, name) in EXISTING


GOOD = '''import pytest
import click


def test_r1_accepts(runner):
    from click import Duration
    assert Duration


def test_r2_rejects():
    from click import Duration
    with pytest.raises(ValueError):
        Duration(min=-1)
'''


class LintTests(unittest.TestCase):
    def lint(self, code, reqs=("R1", "R2")):
        return testfile.lint(code, list(reqs), "click", exists)

    def test_good_file(self):
        self.assertEqual(self.lint(GOOD), [])

    def test_module_level_import_of_a_new_name(self):
        problems = self.lint("from click import Duration\n\ndef test_r1_a():\n    pass\n\ndef test_r2_b():\n    pass\n")
        self.assertTrue(any("module-level import of click.Duration" in p for p in problems))

    def test_names_must_carry_a_requirement(self):
        problems = self.lint(GOOD.replace("test_r2_rejects", "test_rejects"))
        self.assertTrue(any("test_rejects" in p for p in problems))
        self.assertTrue(any("R2 has 0 tests" in p for p in problems))

    def test_unknown_requirement(self):
        self.assertTrue(any("no requirement R7" in p for p in self.lint(GOOD.replace("test_r2_", "test_r7_"))))

    def test_nondeterministic_calls(self):
        code = GOOD + "\n\ndef test_r1_sleeps():\n    import time\n    time.sleep(1)\n"
        self.assertTrue(any("time.sleep" in p for p in self.lint(code)))

    def test_syntax_error(self):
        self.assertTrue(self.lint("def test_r1_x(:\n")[0].startswith("SyntaxError"))


class EditingTests(unittest.TestCase):
    def test_merge_renames_clashes_and_adds_imports(self):
        extra = "import re\n\n\ndef test_r1_accepts():\n    assert re\n\n\ndef test_r2_more():\n    pass\n"
        merged, added = testfile.merge_tests(GOOD, extra)
        self.assertEqual(added, ["test_r1_accepts_2", "test_r2_more"])
        self.assertIn("import re", merged)
        compile(merged, "t.py", "exec")

    def test_offending_tests(self):
        code = GOOD + "\n\ndef test_exported():\n    pass\n\n\ndef test_r9_unknown():\n    pass\n\n\n" \
                      "def test_r1_sleepy():\n    import time\n    time.sleep(1)\n"
        self.assertEqual(testfile.offending_tests(code, ["R1", "R2"]), {"test_exported", "test_r9_unknown", "test_r1_sleepy"})
        cleaned = testfile.drop_tests(code, testfile.offending_tests(code, ["R1", "R2"]))
        self.assertEqual(testfile.lint(cleaned, ["R1", "R2"], "click", exists), [])

    def test_drop_tests(self):
        dropped = testfile.drop_tests(GOOD, {"tests/t.py::test_r2_rejects[case]"})
        self.assertNotIn("test_r2_rejects", dropped)
        self.assertIn("test_r1_accepts", dropped)

    def test_salvage_truncated_reply(self):
        truncated = GOOD + "\n\ndef test_r2_cut_off():\n    assert Duration(min=\n"
        salvaged = testfile.salvage(truncated)
        compile(salvaged, "t.py", "exec")
        self.assertIn("test_r2_rejects", salvaged)
        self.assertNotIn("test_r2_cut_off", salvaged)

    def test_literals_by_requirement(self):
        literals = testfile.literals_by_requirement(GOOD)
        self.assertIn("-1", literals["R2"])


if __name__ == "__main__":
    unittest.main()

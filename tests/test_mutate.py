import unittest

from taskproof import mutate

SOURCE = '''def check(value: int, limit: int = 3) -> int:
    """Docstrings are never mutated: x > 1."""
    if value > limit and limit != 0:
        raise ValueError("too big")
    total = value + 1
    log(total)
    return total
'''


class MutateTests(unittest.TestCase):
    def setUp(self):
        added = list(range(1, SOURCE.count("\n") + 1))
        self.mutants = mutate.generate({"src/m.py": (SOURCE, added)}, limit=100)

    def test_every_mutant_compiles_and_differs(self):
        self.assertTrue(self.mutants)
        for m in self.mutants:
            self.assertNotEqual(m.text, SOURCE)
            compile(m.text, "m.py", "exec")

    def test_expected_kinds_are_present(self):
        kinds = {m.kind for m in self.mutants}
        for kind in ("remove-raise", "compare", "negate-condition", "boolop", "return-none", "constant",
                     "remove-call", "binop"):
            self.assertIn(kind, kinds)

    def test_docstrings_and_annotations_are_left_alone(self):
        for m in self.mutants:
            self.assertIn('"""Docstrings are never mutated: x > 1."""', m.text)
            self.assertIn("def check(value: int, limit: int = ", m.text)

    def test_only_added_lines_are_mutated(self):
        only_line_3 = mutate.generate({"src/m.py": (SOURCE, [3])}, limit=100)
        self.assertTrue(only_line_3)
        self.assertTrue(all(m.line == 3 for m in only_line_3))

    def test_limit_and_unique_ids(self):
        limited = mutate.generate({"src/m.py": (SOURCE, list(range(1, 8)))}, limit=4)
        self.assertEqual([m.id for m in limited], ["m1", "m2", "m3", "m4"])
        self.assertEqual(len({m.kind for m in limited}), 4)  # round-robin across kinds

    def test_diff_shows_the_change(self):
        m = next(m for m in self.mutants if m.kind == "remove-raise")
        self.assertIn('-        raise ValueError("too big")', m.diff(SOURCE))


if __name__ == "__main__":
    unittest.main()

import unittest

from taskproof.edits import apply_edits, parse_edits

ORIGINAL = "def f(x):\n    if x > 1:\n        return 1\n    return 0\n"


def block(path, search, replace):
    return f"FILE: {path}\n<<<<<<< SEARCH\n{search}=======\n{replace}>>>>>>> REPLACE\n"


class EditTests(unittest.TestCase):
    def apply(self, reply, files=None, allowed=lambda p: True):
        store = dict(files if files is not None else {"src/m.py": ORIGINAL})
        errors = apply_edits(parse_edits(reply), store.get, store.__setitem__, allowed)
        return store, errors

    def test_exact_replacement(self):
        store, errors = self.apply(block("src/m.py", "    if x > 1:\n", "    if x >= 1:\n"))
        self.assertEqual(errors, [])
        self.assertIn("if x >= 1:", store["src/m.py"])

    def test_trailing_whitespace_is_tolerated(self):
        store, errors = self.apply(block("src/m.py", "    if x > 1:   \n        return 1\n", "    if x > 2:\n        return 2\n"))
        self.assertEqual(errors, [])
        self.assertEqual(store["src/m.py"], "def f(x):\n    if x > 2:\n        return 2\n    return 0\n")

    def test_ambiguous_search_is_rejected(self):
        files = {"src/m.py": "a = 1\na = 1\n"}
        store, errors = self.apply(block("src/m.py", "a = 1\n", "a = 2\n"), files)
        self.assertIn("matches 2 places", errors[0])
        self.assertEqual(store["src/m.py"], files["src/m.py"])

    def test_missing_search_reports_closest_line(self):
        _, errors = self.apply(block("src/m.py", "    if x > 10:\n", "    pass\n"))
        self.assertIn("not found", errors[0])
        self.assertIn("if x > 1:", errors[0])

    def test_empty_search_creates_a_file(self):
        store, errors = self.apply(block("src/new.py", "", "VALUE = 1\n"))
        self.assertEqual(errors, [])
        self.assertEqual(store["src/new.py"], "VALUE = 1\n")

    def test_empty_search_on_existing_file_is_an_error(self):
        _, errors = self.apply(block("src/m.py", "", "x = 1\n"))
        self.assertIn("file exists", errors[0])

    def test_disallowed_path(self):
        _, errors = self.apply(block("tests/test_m.py", "", "x\n"), allowed=lambda p: p.startswith("src/"))
        self.assertIn("may not be edited", errors[0])

    def test_reply_without_blocks(self):
        _, errors = self.apply("I would change the comparison.")
        self.assertEqual(errors, ["the reply contained no SEARCH/REPLACE blocks"])

    def test_several_blocks_in_order(self):
        reply = block("src/m.py", "    if x > 1:\n", "    if x > 5:\n") + block("src/m.py", "    return 0\n", "    return -1\n")
        store, errors = self.apply(reply)
        self.assertEqual(errors, [])
        self.assertIn("x > 5", store["src/m.py"])
        self.assertIn("return -1", store["src/m.py"])


if __name__ == "__main__":
    unittest.main()

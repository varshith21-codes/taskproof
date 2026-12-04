import tempfile
import unittest
from pathlib import Path
from unittest import mock

from taskproof.llm import LLM, ReplayMiss, extract_code, extract_json


class ExtractTests(unittest.TestCase):
    def test_fenced_json(self):
        self.assertEqual(extract_json('Sure:\n```json\n{"a": {"b": [1, 2]}}\n```\nDone.'), {"a": {"b": [1, 2]}})

    def test_bare_json_after_prose(self):
        self.assertEqual(extract_json('The answer is {"exists": false, "reason": "a {b} c"} as requested.'),
                         {"exists": False, "reason": "a {b} c"})

    def test_no_json(self):
        with self.assertRaises(ValueError):
            extract_json("no json here")

    def test_largest_code_block(self):
        reply = "```python\nx = 1\n```\ntext\n```python\ndef f():\n    return 2\n```\n"
        self.assertEqual(extract_code(reply), "def f():\n    return 2\n")

    def test_unclosed_block_after_a_closed_one(self):
        reply = "```python\nx = 1\n```\n```python\ndef test_a():\n    assert True\n\ndef test_b():\n    assert ("
        self.assertTrue(extract_code(reply).startswith("def test_a():"))

    def test_reply_without_fences(self):
        self.assertEqual(extract_code("def f():\n    pass"), "def f():\n    pass\n")


CONFIG = {"roles": {"default": ["groq:model-a", "github:model-b"]},
          "provider_defaults": {"github": {"max_input_tokens": 300}}, "context_budget_tokens": 4000}


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reply_is_cached_and_replayed(self):
        llm = LLM(CONFIG, self.cache, mode="auto")
        with mock.patch.object(llm, "_call_chain", return_value=("hello", "groq:model-a", {}, "p")) as call:
            first = llm.complete("default", "p")
            second = llm.complete("default", "p")
        self.assertEqual(call.call_count, 1)
        self.assertFalse(first.cached)
        self.assertTrue(second.cached)
        replay = LLM(CONFIG, self.cache, mode="replay").complete("default", "p")
        self.assertEqual((replay.text, replay.cached), ("hello", True))

    def test_replay_miss(self):
        with self.assertRaises(ReplayMiss):
            LLM(CONFIG, self.cache, mode="replay").complete("default", "never asked")

    def test_cache_key_ignores_the_shrunk_prompt(self):
        llm = LLM(CONFIG, self.cache, mode="auto")
        build = lambda budget: "x" * (budget * 3)
        with mock.patch.object(llm, "_call_chain", return_value=("ok", "github:model-b", {}, "short")):
            llm.complete("default", build)
        self.assertTrue(LLM(CONFIG, self.cache, mode="replay").complete("default", build).cached)

    def test_prompt_is_rebuilt_for_a_small_input_limit(self):
        llm = LLM(CONFIG, self.cache, mode="auto")
        build = lambda budget: "word " * budget        # about 1.4 tokens per budget unit
        fitted = llm._fit(None, build(4000), build, 3000)
        self.assertIsNotNone(fitted)
        self.assertLess(len(fitted), len(build(4000)))
        self.assertIsNone(llm._fit(None, "y" * 20000, None, 3000))   # fixed text cannot shrink
        self.assertIsNone(llm._fit(None, build(4000), build, 300))     # would leave under 1,200 tokens of context


class DiscoveryTests(unittest.TestCase):
    def test_unlisted_models_are_dropped_and_github_is_filled(self):
        config = {"roles": {"solver": ["groq:gone", "groq:here"], "judge": ["groq:here"]}}
        llm = LLM(config, Path(tempfile.gettempdir()), mode="auto")
        catalogs = {"groq": [{"id": "here"}],
                    "github": [{"id": "openai/a", "tier": "low"}, {"id": "openai/b", "tier": "high"},
                               {"id": "openai/embed-1", "tier": "embeddings"}]}
        llm.roles["solver"].append("github:missing")
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k", "GITHUB_TOKEN": "t"}), \
                mock.patch.object(llm, "catalog", side_effect=lambda p: catalogs[p]):
            result = llm.discover(fill_github=2)
            self.assertIn("groq:gone", result["removed"])
            self.assertEqual(llm.roles["solver"], ["groq:here", "github:openai/b", "github:openai/a"])
            self.assertEqual(llm.roles["judge"], ["groq:here", "github:openai/b", "github:openai/a"])


if __name__ == "__main__":
    unittest.main()

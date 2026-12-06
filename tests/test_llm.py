import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from taskproof import llm as llm_module
from taskproof.llm import LLM, ReplayMiss, extract_code, extract_json, strip_reasoning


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

    def test_reasoning_is_removed(self):
        reply = "<think>Maybe ```python\ndraft = 1\n``` first.</think>\n```python\nfinal = 2\n```"
        self.assertEqual(extract_code(strip_reasoning(reply)), "final = 2\n")
        self.assertEqual(strip_reasoning("<think>still thinking when the output limit hit"), "")


class FamilyTests(unittest.TestCase):
    def test_families(self):
        f = llm_module.family
        self.assertEqual(f("gemini:gemini-3.6-flash"), "gemini")
        self.assertEqual(f("nvidia:nvidia/nemotron-3-ultra-550b-a55b"), "nvidia")
        self.assertEqual(f("openrouter:nvidia/nemotron-3-ultra-550b-a55b:free"), "nvidia")
        self.assertEqual(f("nvidia:moonshotai/kimi-k3.1-pro"), "moonshotai")
        self.assertEqual(f("bedrock:us.anthropic.claude-sonnet-4-6"), "anthropic")
        self.assertEqual(f("bedrock:openai.gpt-oss-120b-1:0"), "openai")
        # Bedrock IDs with dots in the model name, inference-profile prefixes, and one
        # developer name across providers.
        self.assertEqual(f("bedrock:in.moonshotai.kimi-k3.1"), "moonshotai")
        self.assertEqual(f("bedrock:moonshot.kimi-k2-thinking"), "moonshotai")
        self.assertEqual(f("bedrock:global.zai.glm-5.4"), "zai")
        self.assertEqual(f("bedrock:zai.glm-4.7-flash"), "zai")
        self.assertEqual(f("bedrock:deepseek.v3.2"), "deepseek")
        self.assertEqual(f("bedrock:qwen.qwen3-coder-480b-a35b-v1:0"), "qwen")
        self.assertEqual(f("bedrock:minimax.minimax-m2.5"), f("nvidia:minimaxai/minimax-m3.1-flash"))

    def test_avoided_family_goes_last(self):
        llm = LLM({"roles": {"test_writer": ["nvidia:nvidia/a", "nvidia:moonshotai/b", "gemini:c"]}},
                  Path(tempfile.gettempdir()), mode="live")
        with mock.patch.dict("os.environ", {"NVIDIA_API_KEY": "k", "GEMINI_API_KEY": "g"}):
            self.assertEqual(llm.chain("test_writer", avoid={"nvidia"}),
                             ["nvidia:moonshotai/b", "gemini:c", "nvidia:nvidia/a"])


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.llm = LLM({"roles": {}}, Path(tempfile.gettempdir()), mode="live")

    def test_stream_is_assembled(self):
        lines = [b'data: {"choices":[{"delta":{"content":"hel"}}]}\n', b"\n",
                 b'data: {"choices":[{"delta":{"reasoning_content":"thinking"}}]}\n',
                 b'data: {"choices":[{"delta":{"content":"lo"},"finish_reason":"stop"}]}\n',
                 b'data: {"choices":[],"usage":{"prompt_tokens":5,"completion_tokens":2}}\n', b"data: [DONE]\n"]
        text, usage = self.llm._read_stream(iter(lines))
        self.assertEqual(text, "hello")
        self.assertEqual(usage, {"prompt_tokens": 5, "completion_tokens": 2, "finish_reason": "stop"})

    def test_error_inside_the_stream(self):
        with self.assertRaises(llm_module._RateLimited):
            self.llm._read_stream(iter([b'data: {"error":{"code":429,"message":"rate limit reached"}}\n']))
        with self.assertRaises(llm_module._Transient):
            self.llm._read_stream(iter([b'data: {"error":{"code":500,"message":"upstream failed"}}\n']))

    def test_stream_over_the_time_limit(self):
        self.llm.timeout = -1
        with self.assertRaises(llm_module._Transient):
            self.llm._read_stream(iter([b'data: {"choices":[{"delta":{"content":"x"}}]}\n']))


class CooldownTests(unittest.TestCase):
    def test_an_overloaded_model_moves_to_the_back(self):
        llm = LLM({"roles": {"solver": ["groq:a", "groq:b"]}}, Path(tempfile.gettempdir()), mode="live")
        calls = []

        def post(spec, *args):
            calls.append(spec)
            if spec == "groq:a":
                raise llm_module._Transient("HTTP 503: high demand")
            return "ok", {}
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}), mock.patch.object(llm, "_post", side_effect=post), \
                mock.patch("taskproof.llm.time.sleep"):
            self.assertEqual(llm._call_chain("solver", None, "p", None, 0.2, 100)[1], "groq:b")
            self.assertEqual(llm.chain("solver"), ["groq:b", "groq:a"])
            calls.clear()
            llm._call_chain("solver", None, "p", None, 0.2, 100)
            self.assertEqual(calls, ["groq:b"])

    def test_throttled_bedrock_model_cools_down_instead_of_being_dropped(self):
        llm = LLM({"roles": {"solver": ["bedrock:a.x", "bedrock:b.y"]}}, Path(tempfile.gettempdir()), mode="live")

        def post(spec, *args):
            if spec == "bedrock:a.x":
                raise llm_module._RateLimited(None, "ThrottlingException: Too many requests, please wait")
            return "ok", {}
        with mock.patch.dict("os.environ", {"AWS_BEARER_TOKEN_BEDROCK": "k"}), \
                mock.patch.object(llm, "_post", side_effect=post), mock.patch("taskproof.llm.time.sleep"):
            self.assertEqual(llm._call_chain("solver", None, "p", None, 0.2, 100)[1], "bedrock:b.y")
        self.assertNotIn("bedrock:a.x", llm.dead)
        self.assertIn("bedrock:a.x", llm.cooldown)

    def test_zero_free_quota_drops_the_model(self):
        llm = LLM({"roles": {"solver": ["groq:a", "groq:b"]}}, Path(tempfile.gettempdir()), mode="live")

        def post(spec, *args):
            if spec == "groq:a":
                raise llm_module._RateLimited(10, "You exceeded your current quota, please check your plan")
            return "ok", {}
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}), mock.patch.object(llm, "_post", side_effect=post):
            llm._call_chain("solver", None, "p", None, 0.2, 100)
        self.assertIn("groq:a", llm.dead)


CONFIG = {"roles": {"default": ["groq:model-a", "openrouter:model-b"]},
          "provider_defaults": {"openrouter": {"max_input_tokens": 300}}, "context_budget_tokens": 4000}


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

    def test_cut_off_reply_is_requested_again_in_auto_mode(self):
        llm = LLM(CONFIG, self.cache, mode="auto")
        with mock.patch.object(llm, "_call_chain", return_value=("half", "groq:model-a", {"finish_reason": "length"}, "p")):
            llm.complete("default", "p")
        self.assertEqual(LLM(CONFIG, self.cache, mode="replay").complete("default", "p").text, "half")
        again = LLM(CONFIG, self.cache, mode="auto")
        with mock.patch.object(again, "_call_chain", return_value=("whole", "groq:model-a", {"finish_reason": "stop"}, "p")):
            self.assertEqual(again.complete("default", "p").text, "whole")
        self.assertEqual(LLM(CONFIG, self.cache, mode="replay").complete("default", "p").text, "whole")

    def test_replay_miss(self):
        with self.assertRaises(ReplayMiss):
            LLM(CONFIG, self.cache, mode="replay").complete("default", "never asked")

    def test_cache_key_ignores_the_shrunk_prompt(self):
        llm = LLM(CONFIG, self.cache, mode="auto")
        build = lambda budget: "x" * (budget * 3)
        with mock.patch.object(llm, "_call_chain", return_value=("ok", "openrouter:model-b", {}, "short")):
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


class BedrockTests(unittest.TestCase):
    def test_converse_request_and_reply(self):
        llm = LLM({"roles": {}}, Path(tempfile.gettempdir()), mode="live")
        reply = {"output": {"message": {"role": "assistant", "content": [{"text": "hel"}, {"text": "lo"}]}},
                 "stopReason": "max_tokens", "usage": {"inputTokens": 12, "outputTokens": 3}}
        with mock.patch.dict("os.environ", {"AWS_BEARER_TOKEN_BEDROCK": "k", "AWS_REGION": "eu-west-1"}), \
                mock.patch.object(llm, "_bedrock_request", return_value=reply) as request:
            text, usage = llm._post("bedrock:us.anthropic.claude-sonnet-4-6", "sys", "hi", 0.2, 1000, {})
        method, url, body = request.call_args.args
        self.assertEqual(method, "POST")
        self.assertEqual(url, "https://bedrock-runtime.eu-west-1.amazonaws.com/model/us.anthropic.claude-sonnet-4-6/converse")
        self.assertEqual(body["system"], [{"text": "sys"}])
        self.assertEqual(body["messages"], [{"role": "user", "content": [{"text": "hi"}]}])
        self.assertEqual(body["inferenceConfig"], {"maxTokens": 1000, "temperature": 0.2})
        self.assertEqual(text, "hello")
        self.assertEqual(usage, {"prompt_tokens": 12, "completion_tokens": 3, "finish_reason": "length"})

    def test_model_ids_with_colons_are_quoted(self):
        llm = LLM({"roles": {}}, Path(tempfile.gettempdir()), mode="live")
        reply = {"output": {"message": {"content": [{"text": "ok"}]}}}
        with mock.patch.dict("os.environ", {"AWS_BEARER_TOKEN_BEDROCK": "k", "AWS_REGION": "us-east-1"}), \
                mock.patch.object(llm, "_bedrock_request", return_value=reply) as request:
            llm._post("bedrock:openai.gpt-oss-120b-1:0", None, "hi", 0.0, 10, {})
        self.assertTrue(request.call_args.args[1].endswith("/model/openai.gpt-oss-120b-1%3A0/converse"))

    def test_inline_reasoning_is_removed(self):
        llm = LLM({"roles": {}}, Path(tempfile.gettempdir()), mode="live")
        reply = {"output": {"message": {"content": [
            {"reasoningContent": {"reasoningText": {"text": "hidden"}}},
            {"text": "<think>draft: FILE: a.py\n<<<<<<< SEARCH\nx\n=======\ny\n>>>>>>> REPLACE</think>\nfinal answer"}]}},
            "stopReason": "end_turn"}
        with mock.patch.dict("os.environ", {"AWS_BEARER_TOKEN_BEDROCK": "k"}), \
                mock.patch.object(llm, "_bedrock_request", return_value=reply):
            text, _ = llm._post("bedrock:minimax.minimax-m2.5", None, "hi", 0.2, 1000, {})
        self.assertEqual(text.strip(), "final answer")

    def test_reasoning_that_fills_the_output_limit_moves_to_another_model(self):
        llm = LLM({"roles": {}}, Path(tempfile.gettempdir()), mode="live")
        reply = {"output": {"message": {"content": [{"text": "<think>long thoughts</think>ok"}]}},
                 "stopReason": "max_tokens"}
        with mock.patch.dict("os.environ", {"AWS_BEARER_TOKEN_BEDROCK": "k"}), \
                mock.patch.object(llm, "_bedrock_request", return_value=reply):
            with self.assertRaises(llm_module._TooLarge):
                llm._post("bedrock:zai.glm-5", None, "hi", 0.2, 1000, {})

    def test_temperature_is_dropped_when_the_model_rejects_it(self):
        llm = LLM({"roles": {}}, Path(tempfile.gettempdir()), mode="live")
        bodies = []

        def fake(method, url, body=None):
            bodies.append(json.loads(json.dumps(body)))
            if len(bodies) == 1:
                raise urllib.error.HTTPError(url, 400, "Bad Request", {}, io.BytesIO(
                    b'{"message":"This model doesn\'t support the temperature field. Remove temperature and try again."}'))
            return {"output": {"message": {"content": [{"text": "ok"}]}}}
        with mock.patch.dict("os.environ", {"AWS_BEARER_TOKEN_BEDROCK": "k", "AWS_REGION": "ap-south-1"}), \
                mock.patch.object(llm, "_bedrock_request", side_effect=fake):
            text, _ = llm._post("bedrock:in.moonshotai.kimi-k3.1", None, "hi", 0.2, 100, {})
            llm._post("bedrock:in.moonshotai.kimi-k3.1", None, "again", 0.2, 100, {})
        self.assertEqual(text, "ok")
        self.assertIn("temperature", bodies[0]["inferenceConfig"])
        self.assertNotIn("temperature", bodies[1]["inferenceConfig"])
        self.assertEqual(len(bodies), 3)                  # the next request leaves it out at once
        self.assertNotIn("temperature", bodies[2]["inferenceConfig"])


class DiscoveryTests(unittest.TestCase):
    def test_unlisted_models_are_dropped_and_gemini_is_filled(self):
        config = {"roles": {"solver": ["groq:gone", "groq:here", "gemini:gemini-9-flash"], "judge": ["groq:here"]}}
        llm = LLM(config, Path(tempfile.gettempdir()), mode="auto")
        catalogs = {"groq": [{"id": "here"}],
                    "gemini": [{"id": "gemini-3.5-flash-lite"}, {"id": "gemini-3.6-flash"}, {"id": "gemini-3.6-flash-lite"},
                               {"id": "gemini-3.6-flash-image"}, {"id": "gemini-embedding-2"}, {"id": "gemini-3.1-pro"}]}
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k", "GEMINI_API_KEY": "g"}), \
                mock.patch.object(llm, "catalog", side_effect=lambda p: catalogs[p]):
            result = llm.discover(fill=2)
            self.assertEqual(sorted(result["removed"]), ["gemini:gemini-9-flash", "groq:gone"])
            self.assertEqual(llm.roles["solver"], ["groq:here", "gemini:gemini-3.6-flash", "gemini:gemini-3.6-flash-lite"])
            # A role configured without Gemini models does not get any.
            self.assertEqual(llm.roles["judge"], ["groq:here"])

    def test_a_provider_that_cannot_be_listed_keeps_its_models(self):
        llm = LLM({"roles": {"solver": ["groq:a"]}}, Path(tempfile.gettempdir()), mode="auto")
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}), \
                mock.patch.object(llm, "catalog", side_effect=OSError("offline")):
            llm.discover()
        self.assertEqual(llm.roles["solver"], ["groq:a"])


if __name__ == "__main__":
    unittest.main()

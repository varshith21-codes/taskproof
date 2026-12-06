"""Replaying a recorded run: failed requests replay as failures, and a replay that runs out
of recordings stops cleanly where the recorded run stopped."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from taskproof import pipeline
from taskproof.candidate import Candidate
from taskproof.llm import LLM, LLMError, ReplayMiss
from taskproof.pipeline import Factory

CONFIG = {"roles": {"default": ["groq:model-a"]}}


class RecordedFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def fail_once(self, message="no model answered for role 'default' in time"):
        llm = LLM(CONFIG, self.cache, mode="auto")
        with mock.patch.object(llm, "_call_chain", side_effect=LLMError(message)):
            with self.assertRaises(LLMError):
                llm.complete("default", "p")

    def test_replay_fails_the_same_way(self):
        self.fail_once()
        with self.assertRaises(LLMError) as ctx:
            LLM(CONFIG, self.cache, mode="replay").complete("default", "p")
        self.assertNotIsInstance(ctx.exception, ReplayMiss)
        self.assertIn("no model answered", str(ctx.exception))

    def test_auto_mode_asks_again_and_the_reply_replaces_the_failure(self):
        self.fail_once()
        again = LLM(CONFIG, self.cache, mode="auto")
        with mock.patch.object(again, "_call_chain", return_value=("ok", "groq:model-a", {}, "p")) as call:
            self.assertEqual(again.complete("default", "p").text, "ok")
        self.assertEqual(call.call_count, 1)
        self.assertEqual(LLM(CONFIG, self.cache, mode="replay").complete("default", "p").text, "ok")

    def test_recorded_failure_contains_no_key(self):
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "test-key-value-12345"}):
            self.fail_once("HTTP 401: key test-key-value-12345 is not valid")
        recorded = "".join(p.read_text(encoding="utf-8") for p in self.cache.rglob("*.json"))
        self.assertNotIn("test-key-value-12345", recorded)
        self.assertIn("[redacted]", recorded)

    def test_replay_miss_names_the_role(self):
        with self.assertRaises(ReplayMiss) as ctx:
            LLM(CONFIG, self.cache, mode="replay").complete("proposer", "never asked")
        self.assertEqual(ctx.exception.role, "proposer")


class ReplayStopTests(unittest.TestCase):
    def factory(self, outcomes):
        f = SimpleNamespace(run_cfg={"tasks": 5, "max_candidates": 24, "plan_size": 10},
                            events=lambda *a, **k: None, replay_status={}, setup=lambda: None)
        f._replay_stopped = lambda exc: Factory._replay_stopped(f, exc)
        queue = iter(outcomes)

        def process(item, processed, prints):
            nxt = next(queue)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
        f.process = process
        f.finish = lambda accepted, rejected, prints, seconds, want: {"accepted": accepted, "rejected": rejected}
        return f

    def test_planning_rounds_are_limited(self):
        f = self.factory([self.accepted(f"c{i}") for i in range(10)])
        f.run_cfg["max_plan_rounds"] = 2
        calls = []

        def plan(*args):
            calls.append(1)
            return [{"area": f"a{len(calls)}", "axis": "x", "idea": ""}]
        with mock.patch.object(pipeline.generate, "plan", side_effect=plan):
            out = Factory.run(f, 5)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(out["accepted"]), 2)

    def run_with(self, outcomes):
        f = self.factory(outcomes)
        items = [{"area": f"a{i}", "axis": "x", "idea": ""} for i in range(4)]
        with mock.patch.object(pipeline.generate, "plan", return_value=items):
            return f, Factory.run(f, 5)

    def accepted(self, slug):
        c = Candidate(slug=slug, area="a", axis="x", idea="")
        c.status = "accepted"
        return c

    def test_recording_that_ends_at_a_new_proposal(self):
        f, out = self.run_with([self.accepted("one"), ReplayMiss("no cached reply", role="proposer")])
        self.assertEqual([c.slug for c in out["accepted"]], ["one"])
        self.assertEqual(f.replay_status["result"], "recording-ended")

    def test_miss_inside_a_candidate_is_a_divergence(self):
        f, out = self.run_with([self.accepted("one"), ReplayMiss("no cached reply", role="judge")])
        self.assertEqual(f.replay_status["result"], "diverged")
        self.assertEqual(f.replay_status["role"], "judge")

    def test_planner_miss_ends_the_recording(self):
        f = self.factory([])
        with mock.patch.object(pipeline.generate, "plan", side_effect=ReplayMiss("no cached reply", role="planner")):
            out = Factory.run(f, 5)
        self.assertEqual(out["accepted"], [])
        self.assertEqual(f.replay_status["result"], "recording-ended")


if __name__ == "__main__":
    unittest.main()

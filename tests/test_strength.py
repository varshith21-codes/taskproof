"""Judging what the tests miss: the strength judge's prompt and fields, and the second look at
gap verdicts that targeted tests could not confirm."""

import json
import unittest
from types import SimpleNamespace
from unittest import mock

from taskproof import generate, pipeline
from taskproof.candidate import Candidate
from taskproof.pipeline import Factory, gap_text, strength_problems, undetected_items

CFG = {"harden_rounds": 2, "extra_harden_rounds": 2, "min_mutation_score": 0.8, "require_ablation_detection": True,
       "loophole_check": True, "recheck_gaps": True}


def candidate() -> Candidate:
    c = Candidate(slug="demo", area="types.py", axis="value-parsing", idea="")
    c.spec = {"title": "Demo", "requirements": [{"id": "R1", "text": "a"}, {"id": "R2", "text": "b"}]}
    c.instruction = "# Demo\n\n- **R1.** a\n- **R2.** b\n"
    c.patch = "--- a/src/click/types.py\n+++ b/src/click/types.py\n@@ -1 +1,2 @@\n x = 1\n+y = json.dumps(v, ensure_ascii=True)\n"
    return c


class HelperTests(unittest.TestCase):
    def test_undetected_items(self):
        mutants = [{"id": "m1", "killed": True, "description": "d1", "diff": "x"},
                   {"id": "m2", "killed": False, "description": "d2", "diff": "y"}]
        ablations = [{"requirement": "R1", "status": "undetected", "diff": "z"}, {"requirement": "R2", "status": "detected"}]
        items = undetected_items(mutants, ablations, {"status": "undetected", "diff": "w"}, {"R1": "a", "R2": "b"})
        self.assertEqual([it["id"] for it in items], ["m2", "ablation-R1", "loophole"])
        self.assertIn("leaves out R1: a", items[1]["description"])

    def test_gap_text_includes_both_results(self):
        text = gap_text({"description": "variant that leaves out R1: a"},
                        {"reason": "why", "input": "f(1)", "reference_result": "2", "variant_result": "3"})
        self.assertIn("Input that shows it: f(1)", text)
        self.assertIn("Correct result (the reference): 2; wrong result (the variant): 3", text)
        self.assertNotIn("Correct result", gap_text({"description": "d"}, {"reason": "r", "input": "i"}))


class JudgeCallTests(unittest.TestCase):
    def test_prompt_renders_and_new_fields_are_read(self):
        seen = {}

        def complete(role, prompt, system=None, tag=""):
            seen["role"], seen["text"] = role, prompt(16000) if callable(prompt) else prompt
            reply = {"mutants": [{"id": "ablation-R1", "class": "gap", "reason": "r", "input": "f(1)",
                                  "reference_result": "2", "variant_result": "3"}]}
            return SimpleNamespace(text=json.dumps(reply), model="bedrock:global.moonshotai.kimi-k3.1")
        f = SimpleNamespace(llm=SimpleNamespace(complete=complete))
        items = [{"id": "ablation-R1", "description": "variant that leaves out R1: a", "diff": "-y = 1\n+y = 2\n"}]
        out = generate.classify_survivors(f, candidate(), items, evidence="- [ablation-R1] tests: test_r1_x")
        self.assertEqual(seen["role"], "strength_judge")
        self.assertIn("ensure_ascii=True", seen["text"])            # the reference patch is shown
        self.assertIn("test_r1_x", seen["text"])                    # and the evidence
        self.assertNotIn("{{", seen["text"])
        self.assertEqual(out["ablation-R1"]["reference_result"], "2")
        self.assertEqual(out["ablation-R1"]["variant_result"], "3")


class RecheckTests(unittest.TestCase):
    def factory(self, verdicts):
        """A Factory stand-in whose variant for R1 is never detected; the judge answers `verdicts` in order."""
        fake = SimpleNamespace(run_cfg=dict(CFG), events=lambda *a, **k: None)
        fake.hardened = []
        fake._variants = lambda cand: {}
        fake.measure = lambda cand, variants: ([], [{"requirement": "R1", "status": "undetected", "diff": "-x\n+y\n"},
                                                   {"requirement": "R2", "status": "detected"}], None)

        def harden(cand, gaps):
            fake.hardened.append(gaps)
            return [f"test_r1_new{len(fake.hardened)}"]
        fake._harden = harden
        fake._second_solution = lambda cand: None
        fake._recheck_gaps = lambda *a, **k: Factory._recheck_gaps(fake, *a, **k)
        fake._record_strength = lambda *a, **k: Factory._record_strength(fake, *a, **k)
        answers = iter(verdicts)
        fake.judge = mock.Mock(side_effect=lambda f, cand, items, evidence="": next(answers))
        return fake

    def run_strengthen(self, verdicts):
        fake, cand = self.factory(verdicts), candidate()
        with mock.patch.object(pipeline.generate, "classify_survivors", fake.judge):
            Factory.strengthen(fake, cand)
        return fake, cand

    def test_refuted_gap_stops_hardening_and_passes_the_gate(self):
        gap = {"ablation-R1": {"class": "gap", "reason": "r", "input": "i"}}
        equivalent = {"ablation-R1": {"class": "equivalent", "reason": "no observable difference"}}
        fake, cand = self.run_strengthen([gap, equivalent])
        self.assertEqual(len(fake.hardened), 2)                          # the two regular rounds only
        self.assertEqual(fake.judge.call_count, 2)
        evidence = fake.judge.call_args_list[1].kwargs["evidence"]
        self.assertIn("test_r1_new1", evidence)
        self.assertIn("test_r1_new2", evidence)
        verdict = cand.evidence["hardening_classes"]["ablation-R1"]
        self.assertEqual(verdict["class"], "equivalent")
        self.assertTrue(verdict["rechecked"])
        self.assertEqual(verdict["first_verdict"]["class"], "gap")
        self.assertEqual(strength_problems(CFG, cand.evidence["mutation"], cand.evidence["ablation"],
                                           cand.evidence["hardening_classes"]), [])

    def test_confirmed_gap_keeps_hardening_and_fails_the_gate(self):
        gap = {"ablation-R1": {"class": "gap", "reason": "r", "input": "i"}}
        fake, cand = self.run_strengthen([gap, gap])
        self.assertEqual(len(fake.hardened), 4)                          # regular and extra rounds
        self.assertEqual(fake.judge.call_count, 2)
        self.assertEqual(len(strength_problems(CFG, cand.evidence["mutation"], cand.evidence["ablation"],
                                               cand.evidence["hardening_classes"])), 1)

    def test_recheck_can_be_turned_off(self):
        gap = {"ablation-R1": {"class": "gap", "reason": "r", "input": "i"}}
        fake, cand = self.factory([gap]), candidate()
        fake.run_cfg["recheck_gaps"] = False
        with mock.patch.object(pipeline.generate, "classify_survivors", fake.judge):
            Factory.strengthen(fake, cand)
        self.assertEqual(fake.judge.call_count, 1)


if __name__ == "__main__":
    unittest.main()

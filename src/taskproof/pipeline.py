"""The factory: plan, propose, check novelty, specify, solve, test, validate, strengthen, package."""

from __future__ import annotations

import re
import shutil
import time
import tomllib
import traceback
from collections import Counter
from pathlib import Path

from taskproof import diversity, generate, package, report, testfile, validate
from taskproof.candidate import Candidate
from taskproof.codemap import CodeMap
from taskproof.context import changed_lines, symbol_index, upstream_summary
from taskproof.executor import make_executor
from taskproof.llm import LLM, LLMError, ReplayMiss
from taskproof.repo import PatchError, Repo, Workspace
from taskproof.target import Target
from taskproof.util import EventLog, read_json, read_text, slugify, work_dir, write_json, write_text

RECOVERABLE = (generate.GenerationError, LLMError, PatchError, ValueError, KeyError)


class Rejected(Exception):
    pass


def _clip(text: str, n: int = 700) -> str:
    return text if len(text) <= n else text[:200] + "\n...\n" + text[-(n - 200):]


def remembered_regressions(seen: list[str], current: list[str]) -> list[str]:
    """Existing tests that an earlier version of a change broke and the current version does not."""
    now = set(current)
    return [n for n in seen if n not in now]


def added_code_lines(patch: str) -> int:
    """Lines a patch adds that are neither blank nor comments."""
    return sum(1 for line in patch.splitlines()
               if line.startswith("+") and not line.startswith("+++")
               and line[1:].strip() and not line[1:].strip().startswith("#"))


def scored_mutation(mutants: list[dict], classes: dict) -> dict:
    """Mutation evidence: survivors a judge found equivalent or unspecified are not scored."""
    rows = [{**m, "class": "killed" if m["killed"] else classes.get(m["id"], {}).get("class", "unclassified"),
             "reason": "" if m["killed"] else classes.get(m["id"], {}).get("reason", "")} for m in mutants]
    excluded = sum(1 for m in rows if m["class"] in ("equivalent", "unspecified"))
    killed = sum(1 for m in rows if m["killed"])
    scored = len(rows) - excluded
    return {"total": len(rows), "killed": killed, "equivalent_or_unspecified": excluded,
            "score": round(killed / scored, 3) if scored else None,
            "raw_score": round(killed / len(rows), 3) if rows else None,
            "mutants": [{k: v for k, v in m.items() if k != "diff"} for m in rows]}


def undetected_items(mutants: list[dict], ablations: list[dict], loophole: dict | None, texts: dict) -> list[dict]:
    """What the feature tests miss: surviving mutants, undetected left-out-requirement variants
    and an undetected examples-only implementation, each with its diff from the reference."""
    items = [{"id": m["id"], "description": m["description"], "diff": m["diff"]} for m in mutants if not m["killed"]]
    items += [{"id": f"ablation-{a['requirement']}", "diff": a["diff"],
               "description": f"variant that leaves out {a['requirement']}: {texts[a['requirement']]}"}
              for a in ablations if a.get("status") == "undetected"]
    if (loophole or {}).get("status") == "undetected":
        items.append({"id": "loophole", "diff": loophole["diff"],
                      "description": "variant that handles only the instruction's examples (it hard-codes "
                                     "their results) and does not apply the rule to any other input"})
    return items


def gap_text(item: dict, verdict: dict) -> str:
    """A gap as the hardening prompt describes it: what differs and an input that shows it."""
    text = f"{item['description']}. {verdict.get('reason', '')} Input that shows it: {verdict.get('input', '')}"
    if verdict.get("reference_result") or verdict.get("variant_result"):
        text += (f" Correct result (the reference): {verdict.get('reference_result', '')}; "
                 f"wrong result (the variant): {verdict.get('variant_result', '')}")
    return text


def strength_problems(run_cfg: dict, mutation: dict, ablation: list[dict], classes: dict,
                      loophole: dict | None = None) -> list[str]:
    """The test-strength part of the quality gate: mutation score, left-out requirements and
    the implementation that handles only the instruction's examples."""
    problems = []
    minimum = float(run_cfg.get("min_mutation_score", 0.8))
    if mutation.get("score") is not None and mutation["score"] < minimum:
        gaps = [m["id"] for m in mutation.get("mutants", []) if not m.get("killed") and m.get("class") == "gap"]
        problems.append(f"mutation score {mutation['score']:.2f} is below {minimum:.2f}"
                        + (f"; test gaps remain for {', '.join(gaps[:8])}" if gaps else ""))
    if run_cfg.get("require_ablation_detection", True):
        missed = [a["requirement"] for a in ablation
                  if a.get("status") == "undetected"
                  and classes.get(f"ablation-{a['requirement']}", {}).get("class") not in ("equivalent", "unspecified")]
        if missed:
            problems.append("no feature test fails when these requirements are left out: " + ", ".join(missed))
    if run_cfg.get("loophole_check", True) and (loophole or {}).get("status") == "undetected" \
            and classes.get("loophole", {}).get("class") not in ("equivalent", "unspecified"):
        problems.append("an implementation that handles only the instruction's examples passes every feature test")
    return problems


class Factory:
    def __init__(self, root: Path, target: str = "click", *, model_mode: str = "auto", executor: str = "auto",
                 fixture: Path | None = None, publish: bool | None = None,
                 run_name: str | None = None, quiet: bool = False):
        self.root = Path(root).resolve()
        self.cfg = tomllib.loads(read_text(self.root / "taskproof.toml"))
        self.run_cfg, self.axes = self.cfg["run"], self.cfg["axes"]
        self.target = Target.load(target, self.root / "targets")
        self.work_dir = work_dir(self.root)
        self.repo = Repo(self.target, self.work_dir)
        self.run_dir = self.root / "runs" / f"{self.target.name}-{run_name or time.strftime('%Y%m%d-%H%M%S')}"
        self.stage_dir = self.run_dir / "stage"
        self.fixture = Path(fixture) if fixture else None
        # Each run writes its own tasks and evidence; a complete run is then published
        # to tasks/<target> and evidence/<target>. Dry runs are never published.
        self.out_dir = self.run_dir / "tasks"
        self.evidence_dir = self.run_dir / "evidence"
        self.publish = (not self.fixture) if publish is None else (publish and not self.fixture)
        self.published_tasks = self.root / "tasks" / self.target.name
        self.published_evidence = self.root / "evidence" / self.target.name
        self.events = EventLog(self.run_dir / "events.jsonl", quiet=quiet)
        self.cache_dir = self.root / "cache" / self.target.name
        self.llm = LLM(self.cfg["llm"], self.cache_dir, mode=model_mode, events=self.events, scripted_dir=fixture)
        self.budget = int(self.cfg["llm"].get("context_budget_tokens", 16000))
        self.per_req = int(self.run_cfg["tests_per_requirement"])
        self.executor_kind = executor
        self.model_mode = model_mode
        self._ws: dict[str, Workspace] = {}
        self._regression_kills: dict[str, dict] = {}
        self.slugs: set[str] = set()
        self.replay_status: dict = {}     # set when a replay runs out of recorded replies

    def workspace(self, name: str) -> Workspace:
        if name not in self._ws:
            self._ws[name] = Workspace(self.repo, name)
        return self._ws[name]

    # -- setup ----------------------------------------------------------------
    def setup(self) -> None:
        t = self.target
        self.events("setup", target=t.name, commit=t.base_commit, models=self.model_mode, executor=self.executor_kind)
        write_json(self.run_dir / "models.json", self.llm.discover())
        self.repo.ensure()
        t.upstream_ref = self._pin_upstream()
        self.codemap = CodeMap(self.repo, t).build()
        write_json(self.run_dir / "codemap.json", self.codemap.to_json())
        self.upstream = upstream_summary(self.repo, t)
        self.executor = make_executor(self.executor_kind, self.repo, t, package.dockerfile(t, "taskproof-executor"))
        self.executor.prepare()
        self.baseline = validate.baseline(self)
        flaky = set(self.baseline["flaky"])
        self.p2p = [n for n in self.baseline["stable_pass"] if n not in flaky]
        write_json(self.run_dir / "baseline.json", {k: v for k, v in self.baseline.items() if k != "stable_pass"}
                   | {"stable_pass_count": len(self.p2p)})
        self.events("baseline-ready", passing=len(self.p2p), flaky=len(flaky),
                    preexisting_failures=len(self.baseline["preexisting_failures"]))

    def _pin_upstream(self) -> str:
        """Resolve the upstream ref to a commit once and reuse it, so replays see the same history."""
        manifest_path = self.cache_dir / "manifest.json"
        manifest = read_json(manifest_path, default={}) or {}
        pinned = manifest.get("upstream_commit")
        if pinned and self.repo.has_ref(f"{pinned}^{{commit}}"):
            return pinned
        ref = self.target.upstream_ref
        if not self.repo.has_ref(ref):
            return self.target.base_commit
        sha = self.repo.git("rev-parse", ref).stdout.strip()
        if not self.fixture:
            write_json(manifest_path, {**manifest, "upstream_ref": ref, "upstream_commit": sha,
                                       "base_commit": self.target.base_commit})
        return sha

    # -- main loop --------------------------------------------------------------
    def run(self, tasks: int | None = None, max_minutes: float | None = None) -> dict:
        """Generate until `tasks` are accepted. With `max_minutes`, no new candidate starts
        after that time, so a time-limited job still writes its results."""
        started = time.time()
        self.setup()
        want = int(tasks or self.run_cfg["tasks"])
        max_candidates = int(self.run_cfg["max_candidates"])
        accepted, rejected, prints, tried, queue = [], [], [], [], []
        processed: list[Candidate] = []   # every candidate in the order it was processed
        plan_round = 0
        while len(accepted) < want and len(accepted) + len(rejected) < max_candidates:
            if max_minutes and (time.time() - started) / 60 > max_minutes:
                self.events("time-limit", minutes=round((time.time() - started) / 60), accepted=len(accepted))
                break
            if not queue:
                if plan_round >= int(self.run_cfg.get("max_plan_rounds", 3)):
                    break
                plan_round += 1
                try:
                    queue = generate.plan(self, int(self.run_cfg["plan_size"]), tried)
                except ReplayMiss as exc:
                    self._replay_stopped(exc)
                    break
                except Exception as exc:
                    self.events("plan-failed", error=f"{type(exc).__name__}: {str(exc)[:300]}")
                    break
                self.events("plan", round=plan_round, items=len(queue))
            item = queue.pop(0)
            tried.append((item["area"], item["axis"]))
            try:
                cand = self.process(item, processed, prints)
            except ReplayMiss as exc:
                self._replay_stopped(exc)
                break
            processed.append(cand)
            (accepted if cand.status == "accepted" else rejected).append(cand)
        return self.finish(accepted, rejected, prints, time.time() - started, want)

    def _replay_stopped(self, exc: ReplayMiss) -> None:
        """A replay ran out of recorded replies. At a new plan round or a new candidate's proposal,
        the recorded run stopped there (it had enough tasks or reached its time limit). Anywhere
        else the replay took a different path from the recorded run."""
        ended = exc.role in ("planner", "proposer")
        self.replay_status = {"result": "recording-ended" if ended else "diverged", "role": exc.role,
                              "detail": str(exc)}
        self.events("replay-end" if ended else "replay-diverged", role=exc.role, detail=str(exc)[:200])

    def _unique_slug(self, slug: str) -> str:
        base, n = slugify(slug, 40), 2
        slug = base
        while slug in self.slugs:
            slug, n = f"{base}-{n}", n + 1
        self.slugs.add(slug)
        return slug

    def process(self, item: dict, processed: list, prints: list) -> Candidate:
        cand = Candidate(slug=slugify(f"plan-{item['area']}-{item['axis']}", 60), area=item["area"],
                         axis=item["axis"], idea=item["idea"])
        started = time.time()
        try:
            # Earlier proposals in processing order, whatever their outcome, so a changed
            # result for one candidate does not change the prompts (and recorded replies) of the next.
            taken = [c.proposal.get("title", "") for c in processed if c.proposal]
            cand = generate.propose(self, item, taken)
            cand.slug = self._unique_slug(cand.slug)
            self.events("candidate", slug=cand.slug, area=cand.area, axis=cand.axis, title=cand.proposal["title"])
            other, score = diversity.most_similar(diversity.fingerprint(cand, []), prints)
            if score > float(self.run_cfg["similarity_threshold"]):
                raise Rejected(f"proposal is too similar to accepted task {other} (similarity {score:.2f})")
            ok, why = generate.novelty(self, cand)
            cand.note("novelty", ok=ok, reason=why)
            if not ok:
                raise Rejected(why)
            generate.write_spec(self, cand)
            cand.stage = "spec"
            self.build(cand)
            cand.stage = "validated"
            self.strengthen(cand)
            self.accept(cand, prints)
        except Rejected as exc:
            cand.reject(str(exc))
        except ReplayMiss:
            raise
        except RECOVERABLE as exc:
            cand.reject(f"{type(exc).__name__}: {str(exc)[:500]}")
        except Exception as exc:  # a bug or an unexpected reply must not end the whole run
            cand.reject(f"internal error: {type(exc).__name__}: {str(exc)[:300]}")
            cand.evidence["traceback"] = traceback.format_exc()[-4000:]
            self.events("candidate-error", slug=cand.slug, error=f"{type(exc).__name__}: {str(exc)[:200]}")
        finally:
            cand.evidence["seconds"] = round(time.time() - started, 1)
            cand.save(self.run_dir / "candidates" / cand.slug)
        self.events("result", slug=cand.slug, status=cand.status, reason=(cand.reasons or [""])[-1][:200])
        return cand

    # -- solution, tests and the repair loop -------------------------------------
    def _drop_offenders(self, cand: Candidate) -> list[str]:
        """Remove tests that break a per-test rule; returns the remaining lint problems."""
        bad = testfile.offending_tests(cand.tests, cand.requirement_ids)
        if bad:
            cand.tests = testfile.drop_tests(cand.tests, bad)
            cand.note("tests-dropped", tests=", ".join(sorted(bad)), reason="broke a test-writing rule")
        return generate.lint_tests(self, cand)

    def _tests_with_lint(self, cand: Candidate, feedback: str = "") -> None:
        generate.write_tests(self, cand, feedback)
        problems = generate.lint_tests(self, cand)
        if problems:
            cand.note("tests-lint", problems=problems[:10])
            generate.write_tests(self, cand, "\n".join(f"- {p}" for p in problems))
            problems = generate.lint_tests(self, cand)
            if problems:
                problems = self._drop_offenders(cand)
            if problems:
                raise Rejected("hidden tests break the test-writing rules: " + "; ".join(problems[:4]))

    def _fix_tests(self, cand: Candidate, problems: list[str], round_no: int) -> None:
        generate.fix_tests(self, cand, problems, round_no)
        lint = generate.lint_tests(self, cand)
        if lint:
            generate.fix_tests(self, cand, lint, round_no + 100)
            lint = generate.lint_tests(self, cand)
            if lint:
                lint = self._drop_offenders(cand)
            if lint:
                raise Rejected("repaired tests break the test-writing rules: " + "; ".join(lint[:4]))

    def _require_size(self, cand: Candidate) -> None:
        """A feature task needs a change of some substance; a few lines (an alias for existing
        data, a renamed flag) make a weak task however well it is tested."""
        minimum = int(self.run_cfg.get("min_patch_lines", 0))
        size = added_code_lines(cand.patch)
        if size < minimum:
            raise Rejected(f"the reference change adds only {size} lines of code (at least {minimum} are "
                           "required), too small for a feature-development task")

    def build(self, cand: Candidate) -> validate.Check:
        ws = self.workspace("solve")
        cand.patch = generate.solve(self, cand, ws)
        cand.note("solution", model=cand.models.get("solver"), patch_lines=cand.patch.count("\n"))
        self._require_size(cand)
        self._tests_with_lint(cand)
        rounds = int(self.run_cfg["repair_rounds"])
        spec_rewrites = 0
        chk = None
        broken_before: list[str] = []     # existing tests that any earlier version broke
        for round_no in range(rounds + 1):
            chk = validate.check(self, cand)
            cand.note("check", round=round_no, **chk.summary())
            self.events("check", slug=cand.slug, round=round_no, ok=chk.ok, kind=chk.kind)
            if chk.ok:
                self._require_size(cand)
                cand.f2p = chk.f2p
                cand.evidence["check"] = chk.summary()
                return chk
            if round_no == rounds:
                break
            details = chk.problems + [f"{n}:\n{_clip(txt)}" for n, txt in list(chk.failures.items())[:8]]
            broken_before += [n for n in chk.regressions if n not in broken_before]
            kind = chk.kind
            if kind == "diagnose":
                verdict = generate.diagnose(self, cand, chk.failures, cand.patch)
                cand.note("diagnosis", round=round_no, **verdict)
                details += [f"Diagnosis: {verdict['explanation']}", f"Suggested fix: {verdict['fix']}"]
                kind = verdict["verdict"]
                if kind == "spec" and spec_rewrites >= 1:
                    kind = "tests"
            if kind in ("solution", "patch"):
                # A repair sees only the latest problems, so it can bring back an earlier one;
                # the existing tests that earlier versions broke are listed to prevent that.
                again = remembered_regressions(broken_before, chk.regressions)
                if again:
                    details = details + ["Earlier versions of this change broke these existing tests, which pass "
                                         "now; keep them passing: " + ", ".join(again[:8])]
                cand.patch = generate.repair_solution(self, cand, ws, details, round_no)
            elif kind in ("tests", "coverage"):
                self._fix_tests(cand, details, round_no)
            elif kind == "spec":
                spec_rewrites += 1
                generate.write_spec(self, cand, feedback="\n".join(details[-2:]))
                cand.patch = generate.solve(self, cand, ws, note="- The specification was revised; implement it as written.")
                self._tests_with_lint(cand)
        if chk.kind == "diagnose" and chk.oracle and not chk.regressions:
            rescued = self._drop_unfixable(cand, chk)
            if rescued is not None:
                self._require_size(cand)
                return rescued
        raise Rejected(f"validation still failing after {rounds} repair rounds: " + "; ".join(chk.problems[:2]))

    def _drop_unfixable(self, cand: Candidate, chk: validate.Check) -> validate.Check | None:
        """After the last repair round, hidden tests that still fail with the reference are removed
        when they are a minority and a judge attributes them to the tests. The remaining suite must
        pass every check again (each requirement keeps a test that fails on the base commit), and
        the quality gate later decides whether it is strong enough. A failure blamed on the
        specification is not rescued: removing tests would leave the faulty instruction in place."""
        failing = sorted(n for n in set(chk.base) | set(chk.oracle) if chk.oracle.get(n) != "passed")
        if not failing or 2 * len(failing) > len(chk.base):
            return None
        try:
            verdict = generate.diagnose(self, cand, chk.failures, cand.patch)
        except RECOVERABLE as exc:
            if isinstance(exc, ReplayMiss):
                raise
            self.events("rescue-failed", slug=cand.slug, error=f"{type(exc).__name__}: {str(exc)[:200]}")
            return None
        cand.note("diagnosis", round="final", **verdict)
        if verdict["verdict"] != "tests":
            return None
        names = {n.split("::")[-1].split("[")[0] for n in failing}
        backup = (cand.tests, list(cand.f2p))
        cand.tests = testfile.drop_tests(cand.tests, names)
        again = validate.check(self, cand)
        self.events("check", slug=cand.slug, round="final", ok=again.ok, kind=again.kind)
        if not again.ok:
            cand.tests, cand.f2p = backup
            cand.note("check", round="final", **again.summary())
            return None
        cand.note("tests-dropped", tests=", ".join(sorted(names)),
                  reason="still failing with the reference after the repair rounds; the judge blamed the tests")
        cand.note("check", round="final", **again.summary())
        cand.f2p = again.f2p
        cand.evidence["check"] = again.summary()
        return again

    # -- test strength: ablation, mutation, hardening, a second solution ------------
    def _variants(self, cand: Candidate) -> dict[str, tuple[str, str]]:
        variants = {}
        cdir = self.run_dir / "candidates" / cand.slug
        for req in cand.spec["requirements"]:
            try:
                got = generate.ablate(self, cand, self.workspace("ablate"), req)
            except RECOVERABLE as exc:
                if isinstance(exc, ReplayMiss):
                    raise
                self.events("ablation-failed", slug=cand.slug, requirement=req["id"], error=str(exc)[:200])
                got = None
            if got:
                variants[req["id"]] = got
                write_text(cdir / f"ablation-{req['id']}.patch", got[0])
        if self._loophole_enabled(cand):
            try:
                got = generate.loophole(self, cand, self.workspace("ablate"))
            except RECOVERABLE as exc:
                if isinstance(exc, ReplayMiss):
                    raise
                self.events("loophole-failed", slug=cand.slug, error=str(exc)[:200])
                got = None
            if got:
                variants["loophole"] = got
                write_text(cdir / "loophole.patch", got[0])
        return variants

    def _loophole_enabled(self, cand: Candidate) -> bool:
        return bool(self.run_cfg.get("loophole_check", True)) and generate.has_examples(cand.spec)

    def measure(self, cand: Candidate, variants: dict) -> tuple[list[dict], list[dict], dict | None]:
        kills = self._regression_kills.setdefault(cand.slug, {})
        mutants = validate.run_mutants(self, cand, cand.f2p, self.p2p, kills)
        ablations = []
        for req in cand.spec["requirements"]:
            rid = req["id"]
            if rid not in variants:
                ablations.append({"requirement": rid, "status": "no-variant"})
                continue
            entry = validate.run_ablation(self, cand, cand.f2p, variants[rid][0], rid)
            entry["diff"] = variants[rid][1]
            ablations.append(entry)
        loophole = None
        if "loophole" in variants:
            loophole = validate.run_loophole(self, cand, cand.f2p, variants["loophole"][0])
            loophole["diff"] = variants["loophole"][1]
        elif self._loophole_enabled(cand):
            loophole = {"status": "no-variant"}
        self.events("measured", slug=cand.slug, mutants=len(mutants), killed=sum(m["killed"] for m in mutants),
                    ablations_detected=sum(a.get("status") == "detected" for a in ablations),
                    examples_only=(loophole or {}).get("status", "skipped"))
        return mutants, ablations, loophole

    def strengthen(self, cand: Candidate) -> None:
        """Measure the tests (mutants, left-out requirements), let a judge sort what they miss,
        add tests for real gaps (`harden_rounds` times, then up to `extra_harden_rounds` more while
        the tests would still fail the quality gate) and try a second solution.

        Before the extra rounds, every gap verdict that the regular rounds could not confirm is
        examined again: the judge sees the tests written for it and that the variant still
        passes all of them."""
        variants = self._variants(cand)
        mutants, ablations, loophole = self.measure(cand, variants)
        texts = {r["id"]: r["text"] for r in cand.spec["requirements"]}
        classes: dict = {}
        targeted: dict[str, list[str]] = {}     # gap id -> tests added while it was judged a gap
        rounds = int(self.run_cfg.get("harden_rounds", 2))
        # Extra rounds run only while the tests would still fail the quality gate's strength checks.
        extra = int(self.run_cfg.get("extra_harden_rounds", 0))
        rechecked = False

        def weak() -> list[str]:
            return strength_problems(self.run_cfg, scored_mutation(mutants, classes), ablations, classes, loophole)
        for round_no in range(rounds + extra):
            if round_no >= rounds and not weak():
                break
            items = undetected_items(mutants, ablations, loophole, texts)
            # Ask the judge only about survivors it has not classified yet.
            new = [it for it in items if it["id"] not in classes]
            if new:
                classes.update(generate.classify_survivors(self, cand, new))
            if round_no == rounds:
                rechecked = True
                if self._recheck_gaps(cand, items, classes, targeted) and not weak():
                    break
            gap_items = [it for it in items if classes.get(it["id"], {}).get("class") == "gap"]
            gaps = [gap_text(it, classes[it["id"]]) for it in gap_items]
            kept = self._harden(cand, gaps) if gaps else []
            if not kept:
                break
            for it in gap_items:
                targeted.setdefault(it["id"], []).extend(kept)
            if round_no >= rounds:
                cand.note("extra-hardening", round=round_no + 1, gaps=len(gaps))
            mutants, ablations, loophole = self.measure(cand, variants)
        if not rechecked and weak():
            self._recheck_gaps(cand, undetected_items(mutants, ablations, loophole, texts), classes, targeted)
        cand.evidence["hardening_classes"] = classes
        self._second_solution(cand)
        if cand.evidence.get("tests_changed_after_measure"):
            mutants, ablations, loophole = self.measure(cand, variants)
        self._record_strength(cand, mutants, ablations, classes, loophole)

    def _recheck_gaps(self, cand: Candidate, items: list[dict], classes: dict, targeted: dict) -> bool:
        """Examine again the gap verdicts that targeted tests could not confirm. Returns True
        when any verdict changed. The first verdict is kept in the record."""
        stubborn = [it for it in items if classes.get(it["id"], {}).get("class") == "gap" and targeted.get(it["id"])]
        if not stubborn or not self.run_cfg.get("recheck_gaps", True):
            return False
        evidence = "\n".join(
            f"- [{it['id']}] judged a gap earlier. Tests written for it in the hardening rounds, all of which pass "
            f"with the reference: {', '.join(sorted(set(targeted[it['id']]))[:12])}. It still passes every "
            "feature test." for it in stubborn)
        try:
            second = generate.classify_survivors(self, cand, stubborn, evidence=evidence)
        except RECOVERABLE as exc:
            if isinstance(exc, ReplayMiss):
                raise
            self.events("recheck-failed", slug=cand.slug, error=str(exc)[:200])
            return False
        changed = []
        for it in stubborn:
            verdict = second.get(it["id"])
            if verdict and verdict.get("class") in ("equivalent", "unspecified", "gap"):
                if verdict["class"] != "gap":
                    changed.append(it["id"])
                classes[it["id"]] = {**verdict, "rechecked": True, "first_verdict": classes[it["id"]]}
        cand.note("gaps-rechecked", items=", ".join(it["id"] for it in stubborn), changed=", ".join(changed))
        return bool(changed)

    def quality_gate(self, cand: Candidate) -> list[str]:
        """Reasons the measured test strength is not good enough (empty when it is)."""
        problems = strength_problems(self.run_cfg, cand.evidence.get("mutation", {}),
                                     cand.evidence.get("ablation", []), cand.evidence.get("hardening_classes", {}),
                                     cand.evidence.get("loophole"))
        second = cand.evidence.get("second_solution", {})
        verdict = (second.get("diagnosis") or {}).get("verdict")
        if second.get("status") == "failed" and verdict in ("tests", "spec") \
                and float(second.get("reward") or 0) >= self._credible_reward():
            problems.append(f"an independent implementation fails {len(second.get('failing', []))} feature tests "
                            f"that a judge attributed to the {verdict}, and they could not be rewritten or removed: "
                            + ", ".join(n.split("::")[-1] for n in second.get("failing", [])[:6]))
        return problems

    def _harden(self, cand: Candidate, gaps: list[str]) -> list[str]:
        """Add tests for the gaps; returns the names of the new tests that were kept (empty when none)."""
        backup = (cand.tests, list(cand.f2p))
        added = generate.harden(self, cand, gaps)
        if not added or generate.lint_tests(self, cand):
            cand.tests, cand.f2p = backup
            cand.note("harden", gaps=len(gaps), tests_added="", reason="no usable tests were added")
            return []
        chk = validate.check(self, cand)
        if not chk.ok:
            bad = {n.split("::")[-1].split("[")[0] for n, o in chk.oracle.items() if o != "passed"}
            if bad and bad <= set(added):
                cand.tests = testfile.drop_tests(cand.tests, bad)
                chk = validate.check(self, cand)
        if not chk.ok:
            cand.tests, cand.f2p = backup
            cand.note("harden", added=added, reason="reverted: " + "; ".join(chk.problems[:2]))
            return []
        cand.f2p = chk.f2p
        cand.evidence["check"] = chk.summary()
        kept = [n for n in cand.f2p if n.split("::")[-1].split("[")[0] in set(added)]
        cand.note("harden", gaps=len(gaps), tests_added=", ".join(added), kept=len(kept))
        return sorted({n.split("::")[-1].split("[")[0] for n in kept})

    def _second_solution(self, cand: Candidate) -> None:
        """An independent implementation from another model. If it fails only feature tests, a
        judge decides whether the tests check more than the specification asks for."""
        note = "- Write your own implementation; do not assume any particular design beyond the specification."
        try:
            patch2 = generate.solve(self, cand, self.workspace("solve2"), role="solver_alt", note=note)
        except RECOVERABLE as exc:
            if isinstance(exc, ReplayMiss):
                raise
            self._record_second(cand, {"status": "not-generated", "error": str(exc)[:300]})
            return
        result = validate.grade_solution(self, cand, patch2, cand.f2p, self.p2p, "sol2")
        result["status"] = "passed" if result["reward"] == 1.0 else "failed"
        if result["status"] == "failed" and result["failing"] and not result["p2p_failed"]:
            try:
                verdict = generate.diagnose(self, cand, result["failures"], patch2)
            except RECOVERABLE as exc:
                if isinstance(exc, ReplayMiss):
                    raise
                verdict = {"verdict": "unknown", "explanation": f"diagnosis failed: {str(exc)[:200]}", "fix": ""}
            result["diagnosis"] = verdict
            # "solution": the second implementation is wrong, so the tests stay as they are.
            # "tests" or "spec": the tests demand something the instruction does not pin down.
            if verdict["verdict"] in ("tests", "spec"):
                self._revise_for_second(cand, patch2, result, verdict)
                if result["status"] == "failed" and not result.get("p2p_failed") \
                        and result["reward"] >= self._credible_reward():
                    self._drop_disputed(cand, patch2, result)
        if result["status"] == "passed":
            cand.patch2 = patch2
        self._record_second(cand, result)

    def _credible_reward(self) -> float:
        """A second implementation that breaks no existing test and passes at least this share
        of the feature tests is treated as a serious, independent reading of the instruction."""
        return float(self.run_cfg.get("second_solution_credible_reward", 0.75))

    def _drop_disputed(self, cand: Candidate, patch2: str, result: dict) -> None:
        """Remove the feature tests that a credible independent implementation fails.

        When two implementations from different model families disagree on a test, the
        behaviour it checks is usually not pinned down by the instruction, and keeping it
        would fail correct agents. The suite that remains is checked and measured again,
        and the quality gate decides whether it is still strong enough."""
        disputed = sorted({n.split("::")[-1].split("[")[0] for n in result["failing"]})
        backup = (cand.tests, list(cand.f2p))
        cand.tests = testfile.drop_tests(cand.tests, set(disputed))
        try:
            chk = validate.check(self, cand)
        except (Rejected, *RECOVERABLE) as exc:
            if isinstance(exc, ReplayMiss):
                raise
            chk = validate.Check(problems=[f"{type(exc).__name__}: {str(exc)[:200]}"])
        if not chk.ok:
            cand.tests, cand.f2p = backup
            result["disputed_tests"] = disputed
            result["drop_failed"] = chk.problems[:3]
            cand.note("disputed-tests-kept", tests=", ".join(disputed), reason="; ".join(chk.problems[:2])[:200])
            return
        cand.f2p = chk.f2p
        cand.evidence["check"] = chk.summary()
        cand.evidence["tests_changed_after_measure"] = True
        again = validate.grade_solution(self, cand, patch2, cand.f2p, self.p2p, "sol2c")
        first_reward = result["reward"]
        result.update(again, status="passed" if again["reward"] == 1.0 else "failed",
                      disputed_tests_removed=disputed, reward_before_removal=first_reward)
        cand.note("disputed-tests-removed", tests=", ".join(disputed), second_solution_reward=again["reward"])

    def _revise_for_second(self, cand: Candidate, patch2: str, result: dict, verdict: dict) -> None:
        backup = (cand.tests, list(cand.f2p))
        problems = [f"These tests fail on a second, independent implementation: {', '.join(result['failing'][:8])}",
                    f"Diagnosis: {verdict['explanation']}", f"Suggested fix: {verdict['fix']}"]
        try:
            self._fix_tests(cand, problems, 50)
            chk = validate.check(self, cand)
        except (Rejected, *RECOVERABLE) as exc:
            if isinstance(exc, ReplayMiss):
                raise
            cand.tests, cand.f2p = backup
            result["revision_error"] = str(exc)[:200]
            return
        if not chk.ok:
            cand.tests, cand.f2p = backup
            return
        cand.f2p = chk.f2p
        cand.evidence["check"] = chk.summary()
        cand.evidence["tests_changed_after_measure"] = True
        again = validate.grade_solution(self, cand, patch2, cand.f2p, self.p2p, "sol2b")
        result.update(again, status="passed" if again["reward"] == 1.0 else "failed", tests_revised=True)

    def _record_second(self, cand: Candidate, result: dict) -> None:
        result.pop("failures", None)
        result["model"] = cand.models.get("solver_alt")
        cand.evidence["second_solution"] = result
        cand.note("second-solution", status=result["status"], reward=result.get("reward"),
                  failing=len(result.get("failing", [])), verdict=(result.get("diagnosis") or {}).get("verdict", ""))

    def _record_strength(self, cand: Candidate, mutants: list, ablations: list, classes: dict,
                         loophole: dict | None = None) -> None:
        cand.evidence["mutation"] = scored_mutation(mutants, classes)
        cand.evidence["ablation"] = [{k: v for k, v in a.items() if k != "diff"} for a in ablations]
        if loophole is not None:
            judged = classes.get("loophole", {})
            cand.evidence["loophole"] = {**{k: v for k, v in loophole.items() if k != "diff"},
                                         "diff": loophole.get("diff", "")[:4000],
                                         "class": judged.get("class"), "reason": judged.get("reason", "")}

    # -- acceptance ----------------------------------------------------------------
    def touched(self, cand: Candidate) -> list[str]:
        """'path:Qualname' of the innermost function or class around every changed line."""
        ws = self.workspace("inspect").reset()
        ws.apply(cand.patch, label=f"{cand.slug}-ref")
        out = set()
        for path, lines in changed_lines(cand.patch).items():
            index = symbol_index(ws.read(path)) if path.endswith(".py") and ws.exists(path) else {}
            for line in lines:
                around = [(q, s) for q, s in index.items() if s[0] <= line <= s[1]]
                out.add(f"{path}:{min(around, key=lambda x: x[1][1] - x[1][0])[0]}" if around else f"{path}:<module>")
        return sorted(out)

    @staticmethod
    def leaks(instruction: str, patch: str) -> list[str]:
        """Solution code that appears in the instruction."""
        added = [l[1:].strip() for l in patch.splitlines() if l.startswith("+") and not l.startswith("+++")]
        code = [l for l in added if len(l) >= 40 and re.search(r"[=(:]", l) and not l.startswith(("#", '"', "'"))]
        found = [l for l in code if l in instruction]
        private = {m for l in added for m in re.findall(r"\bdef (_[a-z]\w+)", l)}
        found += [f"private helper {name}" for name in private if re.search(rf"\b{re.escape(name)}\b", instruction)]
        return found

    def accept(self, cand: Candidate, prints: list) -> None:
        weak = self.quality_gate(cand)
        cand.evidence["quality_gate"] = {"passed": not weak, "problems": weak,
                                         "min_mutation_score": float(self.run_cfg.get("min_mutation_score", 0.8))}
        if weak:
            raise Rejected("tests are too weak: " + "; ".join(weak))
        self._check_examples(cand)
        symbols = self.touched(cand)
        fp = diversity.fingerprint(cand, symbols)
        other, score = diversity.most_similar(fp, prints)
        cand.evidence["similarity"] = {"closest": other, "score": score, "symbols": symbols}
        if score > float(self.run_cfg["similarity_threshold"]):
            raise Rejected(f"too similar to accepted task {other} (similarity {score:.2f})")
        leaks = self.leaks(cand.instruction, cand.patch)
        if len(leaks) >= 3:
            raise Rejected(f"the instruction reveals the solution: {leaks[:3]}")
        literals = testfile.literals_by_requirement(cand.tests)
        cand.evidence["hardcoding_check"] = {
            rid: sorted(v for v in literals.get(rid, set()) if v not in cand.instruction)[:12]
            for rid in cand.requirement_ids}
        cand.evidence["leaks"] = leaks
        tdir = package.write_package(self, cand, self.p2p, self.out_dir)
        repeats = int(self.run_cfg["oracle_repeats"])
        pv = validate.validate_package(self.executor, tdir, repeats)
        if not pv["ok"]:
            flaky = self._flaky_hidden(cand, tdir)
            if flaky and set(cand.f2p) - flaky:
                cand.f2p = [n for n in cand.f2p if n not in flaky]
                cand.note("flaky-tests-removed", tests=sorted(flaky))
                tdir = package.write_package(self, cand, self.p2p, self.out_dir)
                pv = validate.validate_package(self.executor, tdir, repeats)
        cand.evidence["package_validation"] = pv
        if not pv["ok"]:
            shutil.rmtree(tdir, ignore_errors=True)
            raise Rejected(f"package validation failed: nop={pv['nop']['reward']}, "
                           f"oracle={[r['reward'] for r in pv['oracle']]}")
        uncovered = [r for r in cand.requirement_ids if not any(cand.requirement_of(n) == r for n in cand.f2p)]
        if uncovered:
            shutil.rmtree(tdir, ignore_errors=True)
            raise Rejected(f"requirements without feature tests: {uncovered}")
        cand.status, cand.stage = "accepted", "accepted"
        cand.evidence["task_dir"] = str(tdir)
        prints.append(fp)
        report.write_task_evidence(self, cand, tdir)

    def _check_examples(self, cand: Candidate) -> None:
        """Run the instruction's code examples against the reference and remove those that fail,
        so the agent is never shown an example that contradicts the graded behaviour."""
        result = validate.check_examples(self, cand)
        removed = result.get("failed", {})
        if removed:
            for req in cand.spec.get("requirements", []):
                if req["id"] in removed:
                    req["example"] = ""
            if "example" in removed:
                cand.spec["example"] = ""
            cand.instruction = generate.render_instruction(self, cand.spec)
            cand.note("examples-removed", examples=", ".join(sorted(removed)))
        cand.evidence["examples"] = {"checked": result.get("checked", []), "error": result.get("error"),
                                     "removed": {k: v[-400:] for k, v in sorted(removed.items())}}

    def _flaky_hidden(self, cand: Candidate, tdir: Path) -> set[str]:
        failing: set[str] = set()
        for i in range(3):
            res = self.executor.grade(tdir / "tests", mode="feature", solution_dir=tdir / "solution",
                                      label=f"{cand.slug}-flaky{i}")
            failing |= {n for n in cand.f2p if res.outcomes.get(n) != "passed"}
        return failing

    def finish(self, accepted: list, rejected: list, prints: list, seconds: float, want: int) -> dict:
        summary = report.write_summary(self, accepted, rejected, prints, seconds)
        report.write_rejected(self, rejected)
        published = False
        if self.publish and accepted and self.replay_status.get("result") != "diverged":
            existing = self.published_tasks.exists() and any(self.published_tasks.glob("*/task.toml"))
            # A short run never replaces a complete published set.
            if len(accepted) >= want or not existing:
                for src, dest in ((self.out_dir, self.published_tasks), (self.evidence_dir, self.published_evidence)):
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.copytree(src, dest)
                published = True
        summary["published"] = published
        self.events("done", accepted=len(accepted), rejected=len(rejected), seconds=round(seconds), published=published)
        return summary

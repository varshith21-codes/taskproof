"""Evidence files: one validation record and report per task, and a run summary."""

from __future__ import annotations

import shutil
import time
from collections import Counter, defaultdict
from pathlib import Path

from taskproof import diversity, package
from taskproof.util import read_json, write_json, write_text


def _fmt(value) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}" if value not in (0.0, 1.0) else f"{value:.1f}"
    return str(value)


def _copy_logs(pv: dict, dest: Path) -> None:
    runs = [("nop", pv.get("nop"))] + [(f"oracle-{i + 1}", r) for i, r in enumerate(pv.get("oracle", []))]
    if pv.get("oracle_solution_2"):
        runs.append(("oracle-solution-2", pv["oracle_solution_2"]))
    for name, run in runs:
        src = Path(run.get("logs_dir") or "") if run else None
        if src and src.exists():
            for file in ("grading.json", "pytest.log"):
                if (src / file).exists():
                    (dest / name).mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src / file, dest / name / file)


def _ablation_text(a: dict) -> str:
    status = a.get("status")
    if status == "no-variant" or not a:
        return "no usable variant was generated"
    rid = a.get("requirement", "")
    if status == "detected":
        text = f"reward {_fmt(a.get('reward'))}: {a.get('failed_own', 0)} of {a.get('tests', 0)} {rid} tests fail"
    else:
        text = f"NOT detected (reward {_fmt(a.get('reward'))})"
    other = a.get("failed_other") or {}
    if other:
        listed = ", ".join(f"{n} {r} test{'s' if n != 1 else ''}" for r, n in other.items())
        text += f"; {listed} also fail{'s' if sum(other.values()) == 1 else ''}, so the requirements overlap"
    return text


def _loophole_text(loop: dict) -> str:
    """Outcome of the implementation that handles only the instruction's examples."""
    status = loop.get("status")
    if status == "no-variant":
        return "no usable variant was generated"
    if status == "detected":
        return f"reward {_fmt(loop.get('reward'))}: {loop.get('failed', 0)} of {loop.get('tests', 0)} feature tests fail"
    judged = f"; judged {loop['class']}: {loop.get('reason', '')[:160]}" if loop.get("class") else ""
    return f"NOT detected (reward {_fmt(loop.get('reward'))}){judged}"


def _literal(value: str) -> str:
    return "`" + value.replace("\n", "\\n").replace("`", "'").replace("|", "/") + "`"


def tests_by_requirement(cand) -> dict[str, list[str]]:
    out = defaultdict(list)
    for nodeid in cand.f2p:
        out[cand.requirement_of(nodeid) or "?"].append(nodeid.split("::")[-1])
    return out


def write_task_evidence(f, cand, tdir: Path) -> Path:
    tid = tdir.name
    dest = f.evidence_dir / tid
    if dest.exists():
        shutil.rmtree(dest)
    pv = cand.evidence.get("package_validation", {})
    _copy_logs(pv, dest / "logs")
    for run in [pv.get("nop", {})] + pv.get("oracle", []) + [pv.get("oracle_solution_2") or {}]:
        run.pop("logs_dir", None)
    label, why = package.difficulty(cand, len(cand.f2p))
    record = {
        "task_id": tid, "title": cand.spec.get("title"), "base_commit": f.target.base_commit,
        "repository": f.target.repo_url, "release": f.target.release, "axis": cand.axis, "area": cand.area,
        "difficulty": label, "difficulty_explanation": why, "models": cand.models,
        "requirements": cand.spec.get("requirements", []), "tests_by_requirement": tests_by_requirement(cand),
        "fail_to_pass": len(cand.f2p), "pass_to_pass": len(f.p2p),
        **{k: v for k, v in cand.evidence.items() if k != "task_dir"}, "history": cand.history,
    }
    write_json(dest / "validation.json", record)
    write_text(dest / "report.md", task_report(f, cand, record))
    return dest


def task_report(f, cand, rec: dict) -> str:
    pv = rec.get("package_validation", {})
    sol2 = rec.get("second_solution", {})
    mut = rec.get("mutation", {})
    abl = {a["requirement"]: a for a in rec.get("ablation", [])}
    t = f.target
    out = [f"# {rec['title']}", "",
           f"Task `{rec['task_id']}` for {t.repo_slug} {t.release} (base commit `{t.base_commit}`). "
           f"Axis: `{cand.axis}`. Area: `{cand.area}`. Difficulty: {rec['difficulty']} ({rec['difficulty_explanation']}).", "",
           "## Validation matrix", "", "| Implementation | Expected reward | Reward |", "|---|---|---|",
           f"| Base commit, unchanged (nop) | 0.0 | {_fmt(pv.get('nop', {}).get('reward'))} |"]
    for i, run in enumerate(pv.get("oracle", []), 1):
        scope = "full suite" if run.get("mode") == "full" else "feature tests"
        out.append(f"| Reference solution (oracle), run {i}, {scope} | 1.0 | {_fmt(run.get('reward'))} |")
    if pv.get("oracle_solution_2"):
        out.append(f"| Second, independent solution (`SOLUTION=2`) | 1.0 | {_fmt(pv['oracle_solution_2'].get('reward'))} |")
    else:
        verdict = (sol2.get("diagnosis") or {}).get("verdict")
        why = {"solution": "a judge found the second solution wrong", "tests": "a judge blamed the tests",
               "spec": "a judge found the instruction ambiguous"}.get(verdict, "")
        out.append(f"| Second, independent solution | 1.0 | not shipped ({sol2.get('status', 'n/a')}"
                   f"{', reward ' + _fmt(sol2.get('reward')) if sol2.get('reward') is not None else ''}"
                   f"{'; ' + why if why else ''}) |")
    for rid, a in abl.items():
        out.append(f"| Reference with {rid} left out | < 1.0 | {_ablation_text(a)} |")
    loop = rec.get("loophole")
    if loop:
        out.append(f"| Implementation that handles only the instruction's examples | < 1.0 | {_loophole_text(loop)} |")
    if mut:
        out.append(f"| {mut.get('total', 0)} mutants of the reference solution | < 1.0 | "
                   f"{mut.get('killed', 0)} killed; score {_fmt(mut.get('score'))} |")
    if sol2.get("disputed_tests_removed"):
        removed = sol2["disputed_tests_removed"]
        out += ["", f"The second solution first scored {_fmt(sol2.get('reward_before_removal'))}. A judge attributed its "
                f"failures to the tests rather than to the implementation, so these {len(removed)} feature tests were "
                "removed and the task was checked and measured again: " + ", ".join(f"`{n}`" for n in removed) + "."]
    examples = rec.get("examples") or {}
    if examples.get("checked"):
        removed = examples.get("removed") or {}
        out += ["", f"Instruction examples run against the reference: {', '.join(examples['checked'])}."
                + (f" Removed because they failed: {', '.join(sorted(removed))}." if removed else " All ran.")]
        for name, failure in sorted(removed.items()):
            last = [l for l in failure.strip().splitlines() if l.strip()][-1:] or [""]
            out.append(f"- {name}: `{last[0].strip()[:160].replace('`', chr(39))}`")
    gate = rec.get("quality_gate", {})
    if gate:
        out += ["", "## Quality gate", "",
                f"Passed. Acceptance requires a mutation score of at least {_fmt(gate.get('min_mutation_score'))}, "
                "a failing feature test for every requirement that is left out (unless a judge found the variant "
                "equivalent), a failing feature test for an implementation that handles only the instruction's "
                "examples, and no credible independent implementation that fails tests a judge attributed to the "
                "tests or the instruction."]
    out += ["", "## Requirements and tests", "", "| ID | Requirement | Feature tests | Left-out check |", "|---|---|---|---|"]
    by_req = rec.get("tests_by_requirement", {})
    for req in rec["requirements"]:
        a = abl.get(req["id"], {})
        tests = ", ".join(f"`{n}`" for n in by_req.get(req["id"], []))
        out.append(f"| {req['id']} | {req['text'].replace('|', '/')} | {tests} | {_ablation_text(a)} |")
    suites = Counter(m.get("killed_by_suite") for m in mut.get("mutants", []) if m.get("killed"))
    by_suite = ", ".join(f"{n} by the {s}" for s, n in suites.most_common())
    out += ["", "## Mutation testing", "",
            "Each mutant changes one operator, condition, constant or statement on a line the reference "
            "solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, "
            "or an existing test fails (which scores 0).", "",
            f"{mut.get('killed', 0)} of {mut.get('total', 0)} mutants killed{' (' + by_suite + ')' if by_suite else ''}. "
            f"{mut.get('equivalent_or_unspecified', 0)} survivors were judged equivalent or outside the specification "
            f"and are excluded from the score ({_fmt(mut.get('score'))}; raw {_fmt(mut.get('raw_score'))})."]
    survivors = [m for m in mut.get("mutants", []) if not m.get("killed")]
    if survivors:
        out += ["", "| Mutant | Change | Judged |", "|---|---|---|"]
        out += [f"| {m['id']} | {m['description'].replace('|', '/')[:150]} | {m.get('class')}: {m.get('reason', '')[:120]} |"
                for m in survivors]
    chk = rec.get("check", {})
    out += ["", "## Test lists", "",
            f"- fail_to_pass: {rec['fail_to_pass']} hidden feature tests, all failing on the base commit and passing with the reference.",
            f"- pass_to_pass: {rec['pass_to_pass']} existing tests that passed in every baseline run.",
            f"- Hidden tests excluded because they already pass on the base commit: {len(chk.get('passing_on_base', []))}."]
    hard = rec.get("hardcoding_check", {})
    if loop or hard:
        out += ["", "## Hard-coding check"]
    if loop:
        out += ["", "A model rewrote the reference so that it gives the documented result only for the inputs in the "
                "instruction's examples and does not apply the rule to any other input. The feature tests must "
                f"score it below 1.0. Result: {_loophole_text(loop)}."]
        if loop.get("diff"):
            out += ["", "Change from the reference:", "", "```diff", loop["diff"].rstrip(), "```"]
    if hard:
        out += ["", "Inputs used by each requirement's tests that the instruction does not mention:", ""]
        out += [f"- {rid}: {', '.join(_literal(v) for v in vals) or 'none: these tests only use values from the instruction'}"
                for rid, vals in hard.items()]
    out += ["", "## Generation history", ""]
    for h in rec.get("history", []):
        detail = ", ".join(f"{k}={str(v)[:80]}" for k, v in h.items() if k != "stage" and not isinstance(v, (list, dict)))
        out.append(f"- {h['stage']}: {detail}")
    out += ["", "## Models", ""] + [f"- {role}: `{model}`" for role, model in sorted(rec.get("models", {}).items())]
    return "\n".join(out) + "\n"


def _usage(f) -> dict:
    table = defaultdict(lambda: {"calls": 0, "cached": 0, "prompt_tokens": 0, "completion_tokens": 0})
    for u in f.llm.usage:
        row = table[f"{u['role']} / {u.get('model')}"]
        row["calls"] += 1
        row["cached"] += 1 if u.get("cached") else 0
        row["prompt_tokens"] += int(u.get("prompt_tokens") or 0)
        row["completion_tokens"] += int(u.get("completion_tokens") or 0)
    return dict(sorted(table.items()))


def write_summary(f, accepted: list, rejected: list, prints: list, seconds: float) -> dict:
    t = f.target
    ids = [package.task_id(t, c) for c in accepted]
    sim = diversity.matrix(prints) if prints else []
    harbor = read_json(f.evidence_dir / "harbor.json", default={}) or {}
    rows = []
    for c in accepted:
        pv, mut = c.evidence.get("package_validation", {}), c.evidence.get("mutation", {})
        abl = c.evidence.get("ablation", [])
        rows.append({"task_id": package.task_id(t, c), "title": c.spec.get("title"), "axis": c.axis, "area": c.area,
                     "requirements": len(c.requirement_ids), "fail_to_pass": len(c.f2p),
                     "nop": pv.get("nop", {}).get("reward"), "oracle": [r.get("reward") for r in pv.get("oracle", [])],
                     "second_solution": c.evidence.get("second_solution", {}).get("status"),
                     "mutation_score": mut.get("score"), "mutants": f"{mut.get('killed', 0)}/{mut.get('total', 0)}",
                     "ablations_detected": f"{sum(a.get('status') == 'detected' for a in abl)}/{len(abl)}",
                     "examples_only_reward": (c.evidence.get("loophole") or {}).get("reward"),
                     "difficulty": package.difficulty(c, len(c.f2p))[0], "seconds": c.evidence.get("seconds")})
    summary = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "target": t.repo_slug, "release": t.release,
               "base_commit": t.base_commit, "upstream_commit": t.upstream_ref, "executor": f.executor.name,
               "model_mode": f"scripted ({f.fixture.as_posix()})" if f.fixture else f.model_mode,
               "seconds": round(seconds),
               "baseline": {k: v for k, v in f.baseline.items() if k not in ("stable_pass",)},
               "acceptance": {k: f.run_cfg.get(k) for k in ("min_mutation_score", "require_ablation_detection",
                                                            "loophole_check", "second_solution_credible_reward",
                                                            "similarity_threshold", "min_patch_lines")},
               "accepted": rows, "similarity": {"tasks": ids, "matrix": sim},
               "rejected": [{"slug": c.slug, "title": c.proposal.get("title"), "stage": c.stage,
                             "area": c.area, "axis": c.axis, "reasons": c.reasons} for c in rejected],
               "model_usage": _usage(f), "harbor": harbor}
    if getattr(f, "replay_status", None):
        summary["replay"] = f.replay_status
    write_json(f.evidence_dir / "summary.json", summary)
    write_json(f.run_dir / "summary.json", summary)
    write_text(f.evidence_dir / "summary.md", summary_markdown(summary))
    return summary


def add_harbor_results(evidence_dir: Path, results: dict) -> None:
    """Merge official Harbor results into summary.json and re-render summary.md."""
    path = Path(evidence_dir) / "summary.json"
    summary = read_json(path)
    if not summary:
        return
    summary["harbor"] = {**summary.get("harbor", {}), **results}
    write_json(path, summary)
    write_text(Path(evidence_dir) / "summary.md", summary_markdown(summary))


def write_rejected(f, rejected: list) -> None:
    """Keep every rejected candidate's record: what it proposed and why it failed."""
    dest = f.evidence_dir / "rejected"
    for c in rejected:
        src = f.run_dir / "candidates" / c.slug / "candidate.json"
        if src.exists():
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest / f"{c.slug}.json")


def summary_markdown(s: dict) -> str:
    b = s["baseline"]
    out = [f"# taskproof run: {s['target']} {s['release']}", "",
           f"Generated {s['generated']} from base commit `{s['base_commit']}` with the `{s['executor']}` executor "
           f"and model mode `{s['model_mode']}`, in {s['seconds'] // 60} min.", ""]
    if s.get("replay"):
        out += [f"Replay: {s['replay']['result']} ({s['replay']['detail']}).", ""]
    out += [
           f"Baseline: {b.get('repeats')} runs of the existing suite; outcome counts {b.get('counts')}; "
           f"{len(b.get('flaky', []))} flaky and {len(b.get('preexisting_failures', []))} pre-existing failures excluded.", "",
           f"## Accepted tasks ({len(s['accepted'])})", ""]
    acc = s.get("acceptance") or {}
    if acc.get("min_mutation_score") is not None:
        loop = (" a failing feature test for an implementation that handles only the instruction's examples,"
                if acc.get("loophole_check") else "")
        out += [f"Every accepted task passed nop 0.0 and oracle 1.0 three times from its packaged files, a mutation "
                f"score of at least {_fmt(acc['min_mutation_score'])}, a failing feature test for each left-out "
                f"requirement,{loop} and a similarity of at most {_fmt(acc.get('similarity_threshold'))} to the "
                "other tasks.", ""]
    out += [
           "| Task | Axis | Area | Reqs | F2P | nop | oracle | 2nd solution | Mutants killed | Score "
           "| Left-out reqs detected | Examples-only impl. | Difficulty |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in s["accepted"]:
        oracle = " ".join(_fmt(x) for x in r["oracle"])
        out.append(f"| `{r['task_id']}` | {r['axis']} | {r['area']} | {r['requirements']} | {r['fail_to_pass']} | "
                   f"{_fmt(r['nop'])} | {oracle} | {r['second_solution']} | {r['mutants']} | {_fmt(r['mutation_score'])} | "
                   f"{r['ablations_detected']} | {_fmt(r.get('examples_only_reward'))} | {r['difficulty']} |")
    ids, matrix = s["similarity"]["tasks"], s["similarity"]["matrix"]
    if ids:
        out += ["", "## Similarity between accepted tasks", "",
                "0.5 × text cosine + 0.3 × overlap of changed functions + 0.2 × same axis. Candidates above the threshold are rejected.", "",
                "| | " + " | ".join(f"T{i + 1}" for i in range(len(ids))) + " |", "|---" * (len(ids) + 1) + "|"]
        for i, row in enumerate(matrix):
            out.append(f"| T{i + 1} `{ids[i]}` | " + " | ".join(_fmt(v) for v in row) + " |")
    if s.get("harbor"):
        out += ["", "## Official Harbor checks", "", "| Task | nop | oracle | oracle, solution 2 |", "|---|---|---|---|"]
        for tid, r in sorted(s["harbor"].items()):
            out.append(f"| `{tid}` | {_fmt(r.get('nop'))} | {_fmt(r.get('oracle'))} | {_fmt(r.get('oracle_solution_2'))} |")
    out += ["", f"## Rejected candidates ({len(s['rejected'])})", ""]
    out += [f"- `{r['slug']}` ({r['area']}, {r['axis']}), at stage {r['stage']}: {'; '.join(r['reasons'])[:300]}"
            for r in s["rejected"]] or ["- none"]
    out += ["", "## Model usage", "", "| Role / model | Calls | From cache | Prompt tokens | Completion tokens |", "|---|---|---|---|---|"]
    out += [f"| {k} | {v['calls']} | {v['cached']} | {v['prompt_tokens']} | {v['completion_tokens']} |"
            for k, v in s["model_usage"].items()]
    return "\n".join(out) + "\n"

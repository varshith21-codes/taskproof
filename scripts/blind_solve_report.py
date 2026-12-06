#!/usr/bin/env python3
"""Summarize a Harbor job in which a real coding agent attempted the published tasks.

Reads every trial under the job directory: the task it ran, the reward its verifier wrote
(the task's own grader: 0.0 when an existing test breaks, otherwise the share of feature
tests that pass) and any error. Writes JSON and Markdown.

Usage: python scripts/blind_solve_report.py JOBS_DIR OUT_JSON OUT_MD --agent NAME --model NAME
"""

import argparse
import json
import re
from pathlib import Path


def trial_dirs(root: Path) -> list[Path]:
    """Directories that hold one trial: they contain a verifier/ or agent/ folder or result.json."""
    found = set()
    for path in root.rglob("*"):
        if path.is_dir() and path.name in ("verifier", "agent"):
            found.add(path.parent)
        elif path.is_file() and path.name == "result.json" and (path.parent / "verifier").exists():
            found.add(path.parent)
    return sorted(found)


def first(data: dict, *keys):
    for key in keys:
        cur = data
        for part in key.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur not in (None, ""):
            return cur
    return None


def read_trial(d: Path, task_names: list[str], root: Path | None = None) -> dict:
    result = {}
    if (d / "result.json").exists():
        try:
            result = json.loads((d / "result.json").read_text(encoding="utf-8"))
        except ValueError:
            result = {}
    reward = None
    rewards = sorted((d / "verifier").rglob("reward.txt")) if (d / "verifier").exists() else []
    if rewards:
        try:
            reward = float(rewards[-1].read_text(encoding="utf-8").strip())
        except ValueError:
            reward = None
    # The workflow writes each task's job to JOBS_DIR/<task name>/.
    top = d.relative_to(root).parts[0] if root is not None and d != root else ""
    task = top if top in task_names else first(result, "task_name", "task_id", "task.name", "config.task.path")
    if task:
        task = Path(str(task)).name
    else:
        task = next((t for t in task_names if d.name.startswith(t[:40])), d.name.split("__")[0])
    grading = {}
    for g in (d / "verifier").rglob("grading.json") if (d / "verifier").exists() else []:
        try:
            grading = json.loads(g.read_text(encoding="utf-8"))
        except ValueError:
            pass
    error = first(result, "exception_info.exception_message", "exception_info.exception_type", "error")
    return {"task": task, "trial": d.name, "reward": reward,
            "feature_tests": grading.get("fail_to_pass", {}), "existing_tests_failed":
            (grading.get("pass_to_pass") or {}).get("failed"),
            "error": str(error)[:300] if error else None,
            "agent_seconds": first(result, "agent_execution.duration_sec", "agent_result.duration_sec")}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("jobs")
    p.add_argument("out_json")
    p.add_argument("out_md")
    p.add_argument("--agent", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--tasks", default="tasks/click")
    args = p.parse_args()
    task_names = sorted(t.name for t in Path(args.tasks).iterdir() if (t / "task.toml").exists())
    root = Path(args.jobs)
    trials = [read_trial(d, task_names, root) for d in trial_dirs(root)] if root.exists() else []
    solved = [t for t in trials if t["reward"] == 1.0]
    summary = {"agent": args.agent, "model": args.model, "tasks": task_names, "trials": trials,
               "solved": len(solved), "attempted": len(trials),
               "mean_reward": round(sum(t["reward"] or 0 for t in trials) / len(trials), 3) if trials else None}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    lines = [f"# Blind solve: {args.agent} with {args.model}", "",
             "A real coding agent attempted each published task through Harbor, seeing only `instruction.md` "
             "and the repository, never the reference solution or the hidden tests. The reward comes from "
             "the task's own grader: 0.0 if any existing test breaks, otherwise the share of feature tests "
             "that pass.", "",
             f"Solved {len(solved)} of {len(trials)} tasks; mean reward {summary['mean_reward']}.", "",
             "| Task | Reward | Feature tests passed | Existing tests failed | Note |", "|---|---|---|---|---|"]
    for t in sorted(trials, key=lambda t: t["task"]):
        f2p = t["feature_tests"] or {}
        passed = f"{f2p.get('passed')}/{f2p.get('total')}" if f2p else "n/a"
        note = re.sub(r"\s+", " ", t["error"] or "")[:120].replace("|", "/")
        lines.append(f"| `{t['task']}` | {t['reward'] if t['reward'] is not None else 'none'} | {passed} | "
                     f"{t['existing_tests_failed'] if t['existing_tests_failed'] is not None else 'n/a'} | {note} |")
    Path(args.out_md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

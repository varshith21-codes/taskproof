"""Run the official Harbor checks (needs Docker and `harbor` 0.25.x on PATH).

These are the participant guide's commands, run unchanged:
    harbor run -p <task_dir> -a nop    -k 1 -o <out_dir> --no-delete -y   (expected reward 0.0)
    harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y   (expected reward 1.0)
plus `--ae SOLUTION=2` for the second reference solution, and `harbor lint`.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from taskproof.util import read_json, run, write_json, write_text

KEEP = ("reward.txt", "reward.json", "test-stdout.txt", "test-stderr.txt", "grading.json", "grade.log", "result.json")


def find_reward(job_dir: Path) -> float | None:
    """Reward of the single trial under a job output directory; None means no reward (a crash)."""
    files = [p for p in sorted(Path(job_dir).rglob("reward.txt")) if p.parent.name == "verifier"]
    files = files or sorted(Path(job_dir).rglob("reward.txt"))
    if not files:
        return None
    try:
        return float(files[-1].read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def _keep_logs(job_dir: Path, dest: Path) -> None:
    for path in Path(job_dir).rglob("*"):
        if path.is_file() and path.name in KEEP and path.stat().st_size < 2_000_000:
            target = dest / path.relative_to(job_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)


def check_task(task_dir: Path, jobs_root: Path, harbor: str = "harbor", logs_dest: Path | None = None) -> dict:
    task_dir = Path(task_dir).resolve()
    jobs = Path(jobs_root).resolve() / task_dir.name
    result: dict = {}
    lint = run([harbor, "lint", "--json", str(task_dir)], check=False, timeout=600)
    result["lint_exit"] = lint.returncode
    write_text(jobs / "lint.json", lint.stdout or lint.stderr)
    runs = [("nop", ["-a", "nop"]), ("oracle", ["-a", "oracle"])]
    if (task_dir / "solution" / "solution_2.patch").exists():
        runs.append(("oracle_solution_2", ["-a", "oracle", "--ae", "SOLUTION=2"]))
    for label, agent in runs:
        job_dir = jobs / label
        shutil.rmtree(job_dir, ignore_errors=True)
        cmd = [harbor, "run", "-p", str(task_dir), *agent, "-k", "1", "-o", str(job_dir), "--no-delete", "-y"]
        proc = run(cmd, check=False, timeout=3600)
        write_text(jobs / f"{label}.log", (proc.stdout or "") + "\n" + (proc.stderr or ""))
        result[label] = find_reward(job_dir)
        result[f"{label}_exit"] = proc.returncode
        if logs_dest:
            (logs_dest / task_dir.name).mkdir(parents=True, exist_ok=True)
            _keep_logs(job_dir, logs_dest / task_dir.name / label)
            shutil.copyfile(jobs / f"{label}.log", logs_dest / task_dir.name / f"{label}.log")
    if logs_dest:
        (logs_dest / task_dir.name).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(jobs / "lint.json", logs_dest / task_dir.name / "lint.json")
    expected = {"nop": 0.0, "oracle": 1.0, "oracle_solution_2": 1.0}
    result["ok"] = all(result.get(k) == v for k, v in expected.items() if k in result)
    return result


def check_all(task_dirs: list[Path], jobs_root: Path, evidence: Path | None, harbor: str = "harbor") -> dict:
    logs = Path(evidence).parent / "harbor" if evidence else None
    results = {Path(d).name: check_task(Path(d), Path(jobs_root), harbor, logs) for d in task_dirs}
    if evidence:
        merged = read_json(evidence, default={}) or {}
        merged.update(results)
        write_json(evidence, merged)
    return results

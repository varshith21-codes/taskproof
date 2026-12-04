"""Executors run a task's real grader (tests/grader/grade.py) against a patched repository.

* DockerExecutor builds the task's environment/Dockerfile (the same image Harbor
  builds) and grades in a container with no network. Use it wherever Docker runs.
* LocalExecutor grades in a git worktree with a virtualenv, for machines without
  Docker. It does not isolate generated code, so it strips secrets from the
  environment; treat it as a development mode.
"""

from __future__ import annotations

import itertools
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from taskproof.repo import PatchError, Repo, Workspace
from taskproof.target import Target
from taskproof.util import read_json, read_text, run, write_text

SECRET_RE = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.I)
_counter = itertools.count(1)


@dataclass
class GradeResult:
    reward: float
    mode: str
    error: str | None
    outcomes: dict[str, str] = field(default_factory=dict)
    failures: dict[str, str] = field(default_factory=dict)
    data: dict = field(default_factory=dict)
    log: str = ""
    logs_dir: str = ""

    @classmethod
    def load(cls, logs: Path) -> "GradeResult":
        data = read_json(logs / "grading.json", default=None)
        log = read_text(logs / "pytest.log") if (logs / "pytest.log").exists() else ""
        if data is None:
            return cls(0.0, "?", "grader produced no grading.json", log=log, logs_dir=str(logs))
        return cls(float(data.get("reward", 0.0)), data.get("mode", "?"), data.get("error"),
                   data.get("outcomes", {}), data.get("failures", {}), data, log, str(logs))

    def passed(self, nodeid: str) -> bool:
        return self.outcomes.get(nodeid) == "passed"


def _fresh_logs(repo: Repo, label: str) -> Path:
    """A new, uniquely named directory per grading run (the process id keeps separate
    commands apart; files a container wrote as root are never reused)."""
    while True:
        path = repo.root / "logs" / f"{os.getpid()}-{next(_counter):04d}-{label or 'run'}"
        if not path.exists():
            path.mkdir(parents=True)
            return path


class LocalExecutor:
    name = "local"

    def __init__(self, repo: Repo, target: Target):
        self.repo = repo
        self.target = target
        self.venv = repo.root / "venv"
        self.python = self.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.ws = Workspace(repo, "exec")

    def prepare(self) -> None:
        if not self.python.exists():
            run([sys.executable, "-m", "venv", self.venv], timeout=600)
        probe = run([self.python, "-c", "import pytest, sys; print(pytest.__version__)"], check=False)
        if probe.returncode != 0 or probe.stdout.strip() != self.target.pytest_version:
            run([self.python, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                 f"pytest=={self.target.pytest_version}", "-e", self.repo.path], timeout=1200)

    def grade(self, tests_dir: Path, *, patches: list[str] = (), overlays: dict[str, str] | None = None,
              mode: str = "full", solution_dir: Path | None = None, solution: str = "1",
              label: str = "") -> GradeResult:
        ws = self.ws.reset()
        for i, patch in enumerate(patches):
            ws.apply(patch, label=f"{label or 'patch'}-{i}")
        if solution_dir is not None:
            name = "solution.patch" if solution == "1" else f"solution_{solution}.patch"
            ws.apply(read_text(Path(solution_dir) / name), label=f"{label}-solution")
        for rel, text in (overlays or {}).items():
            ws.write(rel, text)
        logs = _fresh_logs(self.repo, label)
        env = {k: v for k, v in os.environ.items() if not SECRET_RE.search(k)}
        src_parent = (ws.path / self.target.source_root).parent
        env.update(TP_APP_DIR=str(ws.path), TP_TESTS_DIR=str(Path(tests_dir).resolve()), TP_LOGS_DIR=str(logs),
                   TP_PYTHON=str(self.python), TP_MODE=mode, TP_EXTRA_PYTHONPATH=str(src_parent),
                   PYTHONDONTWRITEBYTECODE="1")
        run([self.python, Path(tests_dir) / "grader" / "grade.py"], env=env, timeout=1800, check=False)
        return GradeResult.load(logs)


class DockerExecutor:
    """Grades inside the task image, mirroring Harbor: solve.sh (oracle) then tests/test.sh."""

    name = "docker"

    def __init__(self, repo: Repo, target: Target, dockerfile_text: str):
        self.repo = repo
        self.target = target
        self.dockerfile_text = dockerfile_text
        self.image = f"taskproof-{target.name}:{target.base_commit[:12]}"

    def prepare(self) -> None:
        context = self.repo.root / "docker-context"
        write_text(context / "Dockerfile", self.dockerfile_text)
        run(["docker", "build", "-q", "-t", self.image, context], timeout=1800)

    def grade(self, tests_dir: Path, *, patches: list[str] = (), overlays: dict[str, str] | None = None,
              mode: str = "full", solution_dir: Path | None = None, solution: str = "1",
              label: str = "") -> GradeResult:
        stage = _fresh_logs(self.repo, f"{label}-stage")
        for i, patch in enumerate(patches):
            write_text(stage / f"{i:02d}.patch", patch)
        for rel, text in (overlays or {}).items():
            write_text(stage / "overlay" / rel, text)
        logs = _fresh_logs(self.repo, label)
        script = ('cd /app; for p in /stage/*.patch; do [ -e "$p" ] || continue; '
                  'git apply --whitespace=nowarn "$p" || { echo "patch $p does not apply" >&2; exit 97; }; done; '
                  'if [ -d /stage/overlay ]; then cp -a /stage/overlay/. /app/; fi; ')
        cmd = ["docker", "run", "--rm", "--network", "none",
               "-v", f"{stage.resolve()}:/stage:ro",
               "-v", f"{Path(tests_dir).resolve()}:/tests:ro",
               "-v", f"{logs.resolve()}:/logs/verifier",
               "-e", f"TP_MODE={mode}", "-e", f"SOLUTION={solution}"]
        if solution_dir is not None:
            cmd += ["-v", f"{Path(solution_dir).resolve()}:/solution:ro"]
            script += "bash /solution/solve.sh || exit 97; "
        script += "bash /tests/test.sh"
        proc = run(cmd + [self.image, "bash", "-c", script], timeout=1800, check=False)
        if proc.returncode == 97:
            raise PatchError(f"{label}: {(proc.stderr or proc.stdout).strip()[-1500:]}")
        result = GradeResult.load(logs)
        if result.data == {} and proc.returncode != 0:
            result.error = f"container failed ({proc.returncode}): {(proc.stderr or proc.stdout)[-800:]}"
        return result


def make_executor(kind: str, repo: Repo, target: Target, dockerfile_text: str):
    if kind == "auto":
        kind = "docker" if shutil.which("docker") else "local"
    if kind == "docker":
        return DockerExecutor(repo, target, dockerfile_text)
    if kind == "local":
        return LocalExecutor(repo, target)
    raise ValueError(f"unknown executor {kind}")

"""Git access: the pristine clone at the base commit, upstream search and scratch worktrees.

The pristine clone is never modified. All changes happen in worktrees that are
reset to the base commit before every use.
"""

from __future__ import annotations

from pathlib import Path

from taskproof.target import Target
from taskproof.util import read_text, run, sha256, write_text


class PatchError(RuntimeError):
    pass


class Repo:
    def __init__(self, target: Target, work_dir: Path):
        self.target = target
        self.root = Path(work_dir).resolve() / target.name
        self.path = self.root / "repo"

    def git(self, *args, check: bool = True, input: str | None = None):
        return run(["git", "-C", self.path, *args], check=check, input=input, timeout=900)

    def ensure(self) -> str:
        """Clone if needed, fetch upstream, and check out the base commit (detached)."""
        if not (self.path / ".git").exists():
            self.root.mkdir(parents=True, exist_ok=True)
            run(["git", "clone", "-q", "-c", "core.autocrlf=false", self.target.repo_url, self.path], timeout=1800)
        else:
            self.git("fetch", "-q", "origin", check=False)
        self.git("config", "core.autocrlf", "false")
        self.git("-c", "advice.detachedHead=false", "checkout", "-q", "--detach", self.target.base_commit)
        head = self.git("rev-parse", "HEAD").stdout.strip()
        if head != self.target.base_commit:
            raise RuntimeError(f"expected {self.target.base_commit}, got {head}")
        if self.git("status", "--porcelain").stdout.strip():
            raise RuntimeError(f"the pristine clone at {self.path} has local changes")
        return head

    def has_ref(self, ref: str) -> bool:
        return self.git("rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0

    def show(self, rev: str, relpath: str) -> str | None:
        proc = self.git("show", f"{rev}:{relpath}", check=False)
        return proc.stdout if proc.returncode == 0 else None

    def ls_files(self, rev: str, prefix: str = "") -> list[str]:
        args = ["ls-tree", "-r", "--name-only", rev] + (["--", prefix] if prefix else [])
        return [line for line in self.git(*args).stdout.splitlines() if line]

    def grep(self, rev: str, needle: str, paths: list[str] | None = None) -> list[str]:
        """Case-insensitive fixed-string search in a revision; returns 'path:line:text' hits."""
        args = ["grep", "-n", "-I", "-F", "-i", "-e", needle, rev]
        if paths:
            args += ["--", *paths]
        proc = self.git(*args, check=False)
        prefix = f"{rev}:"
        return [line[len(prefix):] if line.startswith(prefix) else line for line in proc.stdout.splitlines()]

    def commit_subjects(self, rev_range: str) -> list[str]:
        proc = self.git("log", "--format=%h %s", rev_range, check=False)
        return [line for line in proc.stdout.splitlines() if line]

    def read_base(self, relpath: str) -> str:
        return read_text(self.path / relpath)


class Workspace:
    """A git worktree of the base commit that is reset before each use."""

    def __init__(self, repo: Repo, name: str):
        self.repo = repo
        self.path = repo.root / "ws" / name

    def git(self, *args, check: bool = True):
        return run(["git", "-C", self.path, *args], check=check, timeout=900)

    def reset(self) -> "Workspace":
        base = self.repo.target.base_commit
        if not (self.path / ".git").exists():
            self.repo.git("worktree", "prune")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.repo.git("worktree", "add", "-q", "--detach", str(self.path), base)
        else:
            self.git("reset", "-q", "--hard", base)
            self.git("clean", "-qfdx")
        return self

    def apply(self, patch: str, label: str = "patch") -> None:
        if not patch.strip():
            return
        tmp = write_text(self.repo.root / "tmp" / f"{label}-{sha256(patch)[:12]}.patch", patch)
        proc = self.git("apply", "--whitespace=nowarn", str(tmp), check=False)
        if proc.returncode != 0:
            raise PatchError(f"{label} does not apply: {proc.stderr.strip()[:1500]}")

    def read(self, relpath: str) -> str:
        return read_text(self.path / relpath)

    def write(self, relpath: str, text: str) -> None:
        write_text(self.path / relpath, text)

    def exists(self, relpath: str) -> bool:
        return (self.path / relpath).exists()

    def diff(self, exclude: tuple[str, ...] = ()) -> str:
        """Diff of the worktree against the base commit, including new files."""
        pathspec = ["."] + [f":(exclude){item}" for item in exclude]
        self.git("add", "-A", "--", *pathspec)
        out = self.git("diff", "--cached", "--no-color", "--no-ext-diff", "--binary").stdout
        self.git("reset", "-q")
        return out

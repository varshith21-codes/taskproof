"""Helpers shared by the pipeline: subprocesses, files, hashing and the event log."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


class CommandError(RuntimeError):
    def __init__(self, cmd: list[str], proc: subprocess.CompletedProcess):
        self.proc = proc
        tail = (proc.stderr or proc.stdout or "")[-3000:]
        super().__init__(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{tail}")


def run(cmd, cwd=None, env=None, timeout=None, check=True, input=None) -> subprocess.CompletedProcess:
    """Run a command without a shell and capture text output."""
    args = [str(c) for c in cmd]
    proc = subprocess.run(
        args, cwd=cwd, env=env, timeout=timeout, input=input,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if check and proc.returncode != 0:
        raise CommandError(args, proc)
    return proc


def read_text(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_text(path: Path, text: str) -> Path:
    """Write a file atomically (temporary file, then rename), so an interrupted run never
    leaves a half-written cache entry or report behind."""
    import os
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, path)
    return path


def read_json(path: Path, default: Any = None) -> Any:
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(read_text(path))


def write_json(path: Path, data: Any) -> Path:
    return write_text(path, json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slugify(text: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].rstrip("-") or "task"


def estimate_tokens(text: str) -> int:
    """Rough token estimate (about 3.6 characters per token for code and English)."""
    return int(len(text) / 3.6) + 1


class EventLog:
    """Append-only JSON-lines log of everything the pipeline decides, plus a console line."""

    def __init__(self, path: Path | None, quiet: bool = False):
        self.path = Path(path) if path else None
        self.quiet = quiet
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, event: str, **fields: Any) -> None:
        record = {"t": round(time.time(), 3), "event": event, **fields}
        if self.path:
            with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        if not self.quiet:
            short = ", ".join(f"{k}={v}" for k, v in fields.items() if isinstance(v, (str, int, float, bool)))
            print(f"[taskproof] {event}" + (f": {short[:220]}" if short else ""), file=sys.stderr, flush=True)


def render(template: str, **values: Any) -> str:
    """Fill {{name}} placeholders; unknown placeholders are an error."""

    def repl(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"missing template value: {key}")
        return str(values[key])

    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", repl, template)


def work_dir(root: Path) -> Path:
    """Clones, worktrees, the virtualenv and grading logs. Set TASKPROOF_WORK_DIR to keep
    them out of synced folders such as OneDrive."""
    import os
    return Path(os.environ.get("TASKPROOF_WORK_DIR") or Path(root) / ".work")


def package_file(*parts: str) -> Path:
    """Path of a file shipped inside the taskproof package."""
    return Path(__file__).resolve().parent.joinpath(*parts)

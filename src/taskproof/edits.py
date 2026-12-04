"""SEARCH/REPLACE edit blocks: the format models use to change source files.

    FILE: src/click/types.py
    <<<<<<< SEARCH
    exact lines copied from the file
    =======
    replacement lines
    >>>>>>> REPLACE

An empty SEARCH section creates a new file. Edits are applied to text and the
pipeline turns the result into a git patch, so models never write diffs.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Callable

FILE_RE = re.compile(r"^\s*(?:FILE:|File:|###\s*FILE:?)\s*`?([\w./-]+)`?\s*$")
BARE_PATH_RE = re.compile(r"^\s*`?([\w-]+(?:/[\w.-]+)+\.\w+)`?\s*$")


@dataclass
class Edit:
    path: str
    search: str
    replace: str


def parse_edits(text: str) -> list[Edit]:
    edits: list[Edit] = []
    path = None
    state = None
    search: list[str] = []
    replace: list[str] = []
    for line in text.splitlines():
        if state is None:
            match = FILE_RE.match(line) or BARE_PATH_RE.match(line)
            if match:
                path = match.group(1)
            elif line.strip().startswith("<<<<<<<") and "SEARCH" in line:
                state, search, replace = "search", [], []
        elif state == "search":
            if line.strip() == "=======":
                state = "replace"
            else:
                search.append(line)
        elif state == "replace":
            if line.strip().startswith(">>>>>>>") and "REPLACE" in line:
                if path:
                    edits.append(Edit(path, _join(search), _join(replace)))
                state = None
            else:
                replace.append(line)
    return edits


def _join(lines: list[str]) -> str:
    return "\n".join(lines) + "\n" if lines else ""


def _fuzzy_span(content: str, search: str) -> tuple[int, int] | None:
    """Unique line range matching `search` when trailing whitespace and blank edges are ignored."""
    lines = content.splitlines(keepends=True)
    want = [l.rstrip() for l in search.splitlines()]
    while want and not want[0]:
        want.pop(0)
    while want and not want[-1]:
        want.pop()
    if not want:
        return None
    hits = []
    for i in range(len(lines) - len(want) + 1):
        if all(lines[i + j].rstrip() == want[j] for j in range(len(want))):
            hits.append(i)
    if len(hits) != 1:
        return None
    start = sum(len(l) for l in lines[:hits[0]])
    end = start + sum(len(l) for l in lines[hits[0]:hits[0] + len(want)])
    return start, end


def _hint(content: str, search: str) -> str:
    first = next((l for l in search.splitlines() if l.strip()), "")
    close = difflib.get_close_matches(first, content.splitlines(), n=1, cutoff=0.6)
    return f" Closest line in the file: {close[0].strip()!r}." if close else ""


def apply_edits(edits: list[Edit], read: Callable[[str], str | None], write: Callable[[str, str], None],
                allowed: Callable[[str], bool]) -> list[str]:
    """Apply edits through read/write callbacks. Returns error messages (empty when all applied)."""
    errors: list[str] = []
    if not edits:
        return ["the reply contained no SEARCH/REPLACE blocks"]
    for number, edit in enumerate(edits, 1):
        label = f"block {number} ({edit.path})"
        if not allowed(edit.path):
            errors.append(f"{label}: this path may not be edited")
            continue
        content = read(edit.path)
        if not edit.search.strip():
            if content is None:
                write(edit.path, edit.replace)
            else:
                errors.append(f"{label}: SEARCH is empty but the file exists; quote the lines to replace")
            continue
        if content is None:
            errors.append(f"{label}: the file does not exist")
            continue
        count = content.count(edit.search)
        if count == 1:
            write(edit.path, content.replace(edit.search, edit.replace, 1))
        elif count > 1:
            errors.append(f"{label}: SEARCH matches {count} places; include more surrounding lines")
        else:
            span = _fuzzy_span(content, edit.search)
            if span is None:
                errors.append(f"{label}: SEARCH text was not found exactly.{_hint(content, edit.search)}")
                continue
            replacement = edit.replace if edit.replace.endswith("\n") or not edit.replace else edit.replace + "\n"
            write(edit.path, content[:span[0]] + replacement + content[span[1]:])
    return errors

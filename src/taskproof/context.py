"""Prompt context: exact source excerpts within a token budget, and the upstream summary."""

from __future__ import annotations

import ast
import re

from taskproof.codemap import CodeMap, Symbol
from taskproof.repo import Repo
from taskproof.target import Target
from taskproof.util import estimate_tokens


def focal_symbols(codemap: CodeMap, area_id: str, names: list[str]) -> list[Symbol]:
    """Symbols named in a proposal, falling back to the area's own class."""
    found: list[Symbol] = []
    for name in names or []:
        if not isinstance(name, str):
            continue
        matches = codemap.find(name)
        if not matches and "." in name:
            matches = codemap.find(name.split("(")[0].rsplit(".", 1)[0])  # Class.method -> Class
        for sym in matches:
            if sym not in found:
                found.append(sym)
    area = codemap.areas.get(area_id)
    if area and area.cls:
        cls = codemap.get(area.module, area.cls)
        if cls and cls not in found:
            found.append(cls)
    if not found and area:
        found = [s for s in (codemap.get(area.module, q) for q in area.symbols[:3]) if s]
    return found


def _span(node: ast.AST) -> tuple[int, int]:
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return start, node.end_lineno or node.lineno


def _parse(text: str) -> ast.Module | None:
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


def symbol_index(text: str) -> dict[str, tuple[int, int]]:
    """qualname -> (first line, last line) for top-level functions, classes and methods."""
    index: dict[str, tuple[int, int]] = {}
    tree = _parse(text)
    for node in tree.body if tree else []:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            index[node.name] = _span(node)
        elif isinstance(node, ast.ClassDef):
            index[node.name] = _span(node)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    index[f"{node.name}.{item.name}"] = _span(item)
    return index


def spans_for(text: str, qualnames: list[str], changed_lines: list[int] = ()) -> list[tuple[int, int]]:
    """Line spans of the named symbols plus the innermost symbol around each changed line."""
    index = symbol_index(text)
    spans = [index[q] for q in qualnames if q in index]
    for line in changed_lines:
        around = [s for s in index.values() if s[0] <= line <= s[1]]
        spans.append(min(around, key=lambda s: s[1] - s[0]) if around else (max(1, line - 3), line + 3))
    return spans


def _header_end(text: str) -> int:
    """Last line of the import block (before the first top-level def or class)."""
    tree = _parse(text)
    for node in tree.body if tree else []:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return _span(node)[0] - 1
    return len(text.splitlines())


def _merge(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[list[int]] = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 3:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(a, b) for a, b in merged]


def file_block(path: str, text: str, spans: list[tuple[int, int]], budget: int) -> str:
    """One file for a prompt: complete if it fits the budget, otherwise exact excerpts."""
    if estimate_tokens(text) <= budget:
        return f"--- FILE: {path} (complete) ---\n{text}--- END FILE ---\n"
    lines = text.splitlines(keepends=True)
    header = min(_header_end(text), 80)
    chosen = [(1, header)] if header else []
    used = estimate_tokens("".join(lines[:header]))
    for start, end in spans:
        cost = estimate_tokens("".join(lines[start - 1:end]))
        if used + cost > budget:
            end = min(end, start + 40)  # too big: keep the first lines (a class header, say)
            cost = estimate_tokens("".join(lines[start - 1:end]))
            if used + cost > budget:
                continue
        chosen.append((start, end))
        used += cost
    parts = [f"--- FILE: {path} (excerpts only; omitted lines are unchanged) ---\n"]
    for start, end in _merge(chosen):
        parts.append(f"# ... lines {start}-{end} ...\n" + "".join(lines[start - 1:end]))
    parts.append("--- END FILE ---\n")
    return "".join(parts)


def source_context(codemap: CodeMap, target: Target, symbols: list[Symbol], budget: int,
                   texts: dict[str, str] | None = None, changed: dict[str, list[int]] | None = None,
                   include_init: bool = True) -> str:
    """Files for the solver, ablator and judges.

    `texts` overrides module text (a patched workspace); `changed` maps a module to
    changed line numbers in that text, so new code is always shown.
    """
    texts, changed = texts or {}, changed or {}
    modules: list[str] = []
    for module in [s.module for s in symbols] + list(changed):
        if module not in modules and module != "__init__.py":
            modules.append(module)
    blocks = []
    if include_init:
        init_text = texts.get("__init__.py")
        if init_text is None and (codemap.root / "__init__.py").exists():
            init_text = codemap.module_text("__init__.py")
        if init_text:
            blocks.append(f"--- FILE: {target.source_root}/__init__.py (complete) ---\n{init_text}--- END FILE ---\n")
            budget -= estimate_tokens(init_text)
    for i, module in enumerate(modules):
        text = texts.get(module) or codemap.module_text(module)
        names = [s.qualname for s in symbols if s.module == module]
        spans = spans_for(text, names, changed.get(module, []))
        share = budget // max(1, len(modules) - i)
        block = file_block(codemap.module_path(module), text, spans, share)
        budget -= estimate_tokens(block)
        blocks.append(block)
    return "\n".join(blocks)


def upstream_summary(repo: Repo, target: Target, limit: int = 40) -> str:
    """What already exists after the base commit: commit subjects and unreleased changelog notes."""
    lines = []
    ref = target.upstream_ref
    if repo.has_ref(ref):
        for subject in repo.commit_subjects(f"{target.base_commit}..{ref}")[:limit]:
            text = subject.split(" ", 1)[-1]
            if not text.startswith("Merge"):
                lines.append(f"- commit: {text}")
        if target.changelog:
            log = repo.show(ref, target.changelog) or ""
            section = re.split(rf"\n#+ Version {re.escape(target.release)}\b", log, maxsplit=1)[0]
            notes = [l.strip() for l in section.splitlines() if l.strip().startswith(("-", "*"))]
            lines += [f"- changelog: {n.lstrip('-* ')[:200]}" for n in notes[:limit]]
    return "\n".join(lines) or "- (no upstream changes found)"


def changed_lines(patch: str) -> dict[str, list[int]]:
    """New-side line numbers of added lines, per file path, from a unified diff."""
    result: dict[str, list[int]] = {}
    path, line = None, 0
    for raw in patch.splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else None
        elif raw.startswith("@@"):
            match = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", raw)
            line = int(match.group(1)) if match else 0
        elif path and raw.startswith("+"):
            result.setdefault(path, []).append(line)
            line += 1
        elif path and raw.startswith(" "):
            line += 1
    return result


def file_texts_from_workspace(ws, target: Target, modules: list[str]) -> dict[str, str]:
    """Current text of modules in a workspace (used after a patch has been applied)."""
    out = {}
    for module in list(modules) + ["__init__.py"]:
        rel = f"{target.source_root}/{module}"
        if ws.exists(rel):
            out[module] = ws.read(rel)
    return out

"""Static checks and AST edits for generated hidden test files."""

from __future__ import annotations

import ast
import re
from collections import Counter

BANNED_CALLS = {"time.sleep", "socket.socket", "urllib.request.urlopen", "requests.get", "requests.post",
                "random.random", "random.randint", "random.choice", "subprocess.run", "os.system"}


def test_functions(tree: ast.Module) -> list[ast.FunctionDef]:
    found = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            found.append(node)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            found += [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                      and n.name.startswith("test")]
    return found


def requirement_of(name: str) -> str | None:
    match = re.match(r"test_r(\d+)_", name.split("::")[-1].split("[")[0], re.I)
    return f"R{int(match.group(1))}" if match else None


def _call_name(node: ast.Call) -> str:
    try:
        return ast.unparse(node.func)
    except Exception:
        return ""


def lint(code: str, requirement_ids: list[str], package: str, exists_at_base, min_per_req: int = 1) -> list[str]:
    """Problems that make a hidden test file unusable. `exists_at_base(module, name)` checks imports."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [f"SyntaxError on line {exc.lineno}: {exc.msg}"]
    problems: list[str] = []
    tests = test_functions(tree)
    if not tests:
        return ["the file contains no test functions"]
    counts: Counter = Counter()
    for fn in tests:
        rid = requirement_of(fn.name)
        if rid is None:
            problems.append(f"{fn.name}: test names must start with test_r<N>_ for the requirement they check")
        elif rid not in requirement_ids:
            problems.append(f"{fn.name}: the specification has no requirement {rid}")
        else:
            counts[rid] += 1
    for rid in requirement_ids:
        if counts[rid] < min_per_req:
            problems.append(f"{rid} has {counts[rid]} tests; write at least {min_per_req}")
    names = Counter(fn.name for fn in tests)
    problems += [f"{name} is defined {n} times" for name, n in names.items() if n > 1]
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == package:
            for alias in node.names:
                if not exists_at_base(node.module, alias.name):
                    problems.append(f"line {node.lineno}: module-level import of {node.module}.{alias.name}, which "
                                    "does not exist on the base commit; import it inside each test")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == package and not exists_at_base(alias.name, None):
                    problems.append(f"line {node.lineno}: module-level import of {alias.name}, which does not exist yet")
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == package \
                and any(part.startswith("_") for part in node.module.split(".")):
            problems.append(f"line {node.lineno}: imports the private module {node.module}; use the public API")
        elif isinstance(node, ast.Call) and _call_name(node) in BANNED_CALLS:
            problems.append(f"line {node.lineno}: calls {_call_name(node)}; tests must be deterministic and offline")
    return problems


def offending_tests(code: str, requirement_ids: list[str]) -> set[str]:
    """Top-level tests that break a per-test rule: no requirement in the name, an unknown
    requirement, or a nondeterministic call. Dropping them is a mechanical repair."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set()
    bad = set()
    for fn in tree.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.name.startswith("test"):
            continue
        rid = requirement_of(fn.name)
        calls = {_call_name(n) for n in ast.walk(fn) if isinstance(n, ast.Call)}
        if rid is None or rid not in requirement_ids or calls & BANNED_CALLS:
            bad.add(fn.name)
    return bad


def _span(node: ast.AST) -> tuple[int, int]:
    return min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])]), node.end_lineno


def drop_tests(code: str, names: set[str]) -> str:
    """Remove top-level test functions by name (parametrized ids map to their function)."""
    names = {n.split("::")[-1].split("[")[0] for n in names}
    tree = ast.parse(code)
    lines = code.splitlines(keepends=True)
    spans = [_span(n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    for start, end in sorted(spans, reverse=True):
        del lines[start - 1:end]
    return re.sub(r"\n{4,}", "\n\n\n", "".join(lines))


def merge_tests(code: str, extra: str) -> tuple[str, list[str]]:
    """Append new tests (renaming name clashes) and any new imports. Returns (code, new test names)."""
    tree, new = ast.parse(code), ast.parse(extra)
    taken = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    have_imports = {ast.unparse(n) for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))}
    extra_lines = extra.splitlines(keepends=True)
    imports, blocks, added = [], [], []
    for node in new.body:
        start, end = _span(node)
        segment = "".join(extra_lines[start - 1:end]).rstrip()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if ast.unparse(node) not in have_imports:
                imports.append(segment)
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name, i = node.name, 2
            while name in taken:
                name, i = f"{node.name}_{i}", i + 1
            if name != node.name:
                segment = re.sub(rf"\b(def|class) {re.escape(node.name)}\b", rf"\1 {name}", segment, count=1)
            taken.add(name)
            if name.startswith("test"):
                added.append(name)
        blocks.append(segment)
    if not blocks:
        return code, []
    out = code.rstrip() + "\n"
    if imports:
        out += "\n" + "\n".join(imports) + "\n"
    return out + "\n\n" + "\n\n\n".join(blocks) + "\n", added


def salvage(code: str) -> str:
    """Drop an incomplete tail (a reply cut off by the output limit) until the file parses."""
    try:
        ast.parse(code)
        return code
    except SyntaxError:
        pass
    lines = code.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if re.match(r"(def |async def |class |@)", line)]
    for cut in reversed(starts):
        candidate = "".join(lines[:cut]).rstrip() + "\n"
        try:
            tree = ast.parse(candidate)
        except SyntaxError:
            continue
        if test_functions(tree):
            return candidate
    return code


def literals_by_requirement(code: str) -> dict[str, set[str]]:
    """String and number literals used in each requirement's tests (for the hard-coding check)."""
    out: dict[str, set[str]] = {}
    for fn in test_functions(ast.parse(code)):
        rid = requirement_of(fn.name)
        if not rid:
            continue
        values = out.setdefault(rid, set())
        negated = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant) \
                    and type(node.operand.value) in (int, float):
                values.add(str(-node.operand.value))
                negated.add(id(node.operand))
        for node in ast.walk(fn):
            if id(node) in negated:
                continue
            if isinstance(node, ast.Constant) and not isinstance(node.value, bool) and node.value is not None:
                if isinstance(node.value, (int, float)) or (isinstance(node.value, str) and 0 < len(node.value) <= 80):
                    values.add(str(node.value))
    return out

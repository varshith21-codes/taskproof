"""Mutation testing of the reference solution: small changes to the lines the patch adds.

Each mutant replaces one source segment (an operator, a condition, a constant or a
statement) on an added line. Replacements are made in the text, so the rest of the
file keeps its formatting. A mutant is killed when the hidden tests score below 1.0.
"""

from __future__ import annotations

import ast
import difflib
from dataclasses import dataclass

COMPARE_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
                ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
BINOP_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.Div: ast.Mult,
              ast.FloorDiv: ast.Mult, ast.Mod: ast.FloorDiv}
KIND_ORDER = ["remove-raise", "compare", "negate-condition", "boolop", "return-none",
              "constant", "remove-call", "binop", "augassign"]


@dataclass
class Mutant:
    id: str
    path: str
    line: int
    kind: str
    before: str
    after: str
    text: str

    def describe(self) -> str:
        return f"{self.path}:{self.line} {self.kind}: `{self.before.strip()[:90]}` -> `{self.after.strip()[:90]}`"

    def diff(self, original: str) -> str:
        return "".join(difflib.unified_diff(original.splitlines(keepends=True), self.text.splitlines(keepends=True),
                                            fromfile=f"a/{self.path}", tofile=f"b/{self.path}", n=1))


class _Text:
    """Converts AST (line, byte column) positions to string offsets."""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.splitlines(keepends=True)
        self.starts = [0]
        for line in self.lines:
            self.starts.append(self.starts[-1] + len(line))

    def offset(self, lineno: int, col: int) -> int:
        line = self.lines[lineno - 1]
        return self.starts[lineno - 1] + len(line.encode("utf-8")[:col].decode("utf-8", errors="ignore"))

    def span(self, node: ast.AST) -> tuple[int, int]:
        return self.offset(node.lineno, node.col_offset), self.offset(node.end_lineno, node.end_col_offset)

    def segment(self, node: ast.AST) -> str:
        start, end = self.span(node)
        return self.text[start:end]


def _annotation_nodes(tree: ast.AST) -> set[int]:
    """ids of nodes inside type annotations, which have no runtime effect."""
    skip: set[int] = set()
    for node in ast.walk(tree):
        roots = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args
            roots += [a.annotation for a in args.args + args.posonlyargs + args.kwonlyargs if a.annotation]
            roots += [a.annotation for a in (args.vararg, args.kwarg) if a and a.annotation]
            roots += [node.returns] if node.returns else []
        elif isinstance(node, ast.AnnAssign):
            roots.append(node.annotation)
        for root in roots:
            skip |= {id(n) for n in ast.walk(root)}
    return skip


def _docstring_nodes(tree: ast.AST) -> set[int]:
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                skip.add(id(first))
                skip.add(id(first.value))
        if isinstance(node, ast.JoinedStr):  # positions inside f-strings are unreliable before 3.12
            skip |= {id(n) for n in ast.walk(node)}
    return skip


def _candidates(tree: ast.AST, src: _Text, added: set[int]):
    """(kind, node, replacement text) for mutation points on added lines."""
    skip = _annotation_nodes(tree) | _docstring_nodes(tree)
    nodes = [n for n in ast.walk(tree) if hasattr(n, "lineno") and n.lineno in added and id(n) not in skip]
    nodes.sort(key=lambda n: (n.lineno, n.col_offset))
    for node in nodes:
        if isinstance(node, ast.Raise):
            yield "remove-raise", node, "pass"
        elif isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                swap = COMPARE_SWAP.get(type(op))
                if swap:
                    ops = list(node.ops)
                    ops[i] = swap()
                    yield "compare", node, "(" + ast.unparse(ast.Compare(left=node.left, ops=ops, comparators=node.comparators)) + ")"
        elif isinstance(node, (ast.If, ast.While, ast.IfExp)):
            yield "negate-condition", node.test, "(not (" + src.segment(node.test) + "))"
        elif isinstance(node, ast.BoolOp):
            other = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            yield "boolop", node, "(" + ast.unparse(ast.BoolOp(op=other, values=node.values)) + ")"
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield "negate-condition", node, "(" + src.segment(node.operand) + ")"
        elif isinstance(node, ast.Return) and node.value is not None and \
                not (isinstance(node.value, ast.Constant) and node.value.value is None):
            yield "return-none", node, "return None"
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            yield "constant", node, repr(not node.value)
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            yield "constant", node, repr(node.value + 1)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            yield "remove-call", node, "pass"
        elif isinstance(node, ast.BinOp) and type(node.op) in BINOP_SWAP:
            yield "binop", node, "(" + ast.unparse(ast.BinOp(left=node.left, op=BINOP_SWAP[type(node.op)](), right=node.right)) + ")"
        elif isinstance(node, ast.AugAssign) and type(node.op) in BINOP_SWAP:
            yield "augassign", node, ast.unparse(ast.AugAssign(target=node.target, op=BINOP_SWAP[type(node.op)](), value=node.value))


def _mutants_for_file(path: str, text: str, added_lines) -> dict[str, list[Mutant]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    src, seen, buckets = _Text(text), {text}, {}
    for kind, node, replacement in _candidates(tree, src, set(added_lines)):
        start, end = src.span(node)
        before = text[start:end]
        mutated = text[:start] + replacement + text[end:]
        if replacement == before or mutated in seen:
            continue
        try:
            compile(mutated, path, "exec")
        except SyntaxError:
            continue
        seen.add(mutated)
        buckets.setdefault(kind, []).append(Mutant("", path, node.lineno, kind, before, replacement, mutated))
    return buckets


def generate(files: dict[str, tuple[str, list[int]]], limit: int) -> list[Mutant]:
    """Mutants for {path: (patched text, added line numbers)}, round-robin across kinds and files."""
    per_file = {path: _mutants_for_file(path, *files[path]) for path in sorted(files)}
    queues = [list(per_file[path].get(kind, [])) for kind in KIND_ORDER for path in sorted(files)]
    ordered: list[Mutant] = []
    while len(ordered) < limit and any(queues):
        for queue in queues:
            if queue and len(ordered) < limit:
                ordered.append(queue.pop(0))
    for number, mutant in enumerate(ordered, 1):
        mutant.id = f"m{number}"
    return ordered

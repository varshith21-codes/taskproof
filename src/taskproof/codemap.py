"""Static code map built with ast: symbols, exports and work areas.

Proposals are grounded in this map rather than in a model's summary of the
repository: every area, signature and line range comes from parsing the source
at the base commit.
"""

from __future__ import annotations

import ast
import re
from dataclasses import asdict, dataclass, field

from taskproof.repo import Repo
from taskproof.target import Target
from taskproof.util import read_text


@dataclass
class Symbol:
    qualname: str
    kind: str          # class | function | method
    module: str        # file name relative to the source root, e.g. "types.py"
    signature: str
    doc: str
    start: int         # first line, including decorators (1-based)
    end: int
    public: bool


@dataclass
class Area:
    id: str            # "types.py" or "core.py:Option"
    module: str
    cls: str | None
    description: str
    lines: int
    symbols: list[str] = field(default_factory=list)
    test_files: int = 0


def _first_line(doc: str | None) -> str:
    return (doc or "").strip().splitlines()[0].strip() if (doc or "").strip() else ""


def _signature(node: ast.AST) -> str:
    sig = f"({ast.unparse(node.args)})"
    if getattr(node, "returns", None) is not None:
        sig += f" -> {ast.unparse(node.returns)}"
    return sig if len(sig) <= 320 else sig[:317] + "..."


def _span(node: ast.AST) -> tuple[int, int]:
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return start, node.end_lineno or node.lineno


def _is_public(name: str) -> bool:
    return not name.startswith("_") or name == "__init__"


class CodeMap:
    def __init__(self, repo: Repo, target: Target):
        self.repo = repo
        self.target = target
        self.root = repo.path / target.source_root
        self.symbols: dict[str, Symbol] = {}      # key: "module::qualname"
        self.module_docs: dict[str, str] = {}
        self.module_lines: dict[str, int] = {}
        self.module_bytes: dict[str, int] = {}
        self.exports: list[str] = []
        self.areas: dict[str, Area] = {}

    # -- building -------------------------------------------------------
    def build(self) -> "CodeMap":
        for path in sorted(self.root.glob("*.py")):
            text = read_text(path)
            if path.name == "__init__.py":
                self.exports = self._exports(ast.parse(text))
            if path.name in self.target.exclude_modules:
                continue
            self._index_module(path.name, text)
        self._make_areas()
        self._count_tests()
        return self

    def _exports(self, tree: ast.Module) -> list[str]:
        names = []
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                names += [alias.asname or alias.name for alias in node.names]
        return sorted(set(names))

    def _index_module(self, module: str, text: str) -> None:
        tree = ast.parse(text)
        self.module_docs[module] = _first_line(ast.get_docstring(tree))
        self.module_lines[module] = text.count("\n") + 1
        self.module_bytes[module] = len(text.encode("utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._add(module, node.name, "function", node)
            elif isinstance(node, ast.ClassDef):
                bases = ", ".join(ast.unparse(b) for b in node.bases)
                start, end = _span(node)
                self.symbols[f"{module}::{node.name}"] = Symbol(
                    node.name, "class", module, f"({bases})", _first_line(ast.get_docstring(node)),
                    start, end, _is_public(node.name))
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        self._add(module, f"{node.name}.{item.name}", "method", item)

    def _add(self, module: str, qualname: str, kind: str, node: ast.AST) -> None:
        start, end = _span(node)
        name = qualname.rsplit(".", 1)[-1]
        self.symbols[f"{module}::{qualname}"] = Symbol(
            qualname, kind, module, _signature(node), _first_line(ast.get_docstring(node)),
            start, end, _is_public(name))


    def _make_areas(self) -> None:
        for module in sorted(self.module_lines):
            mod_symbols = [s for s in self.symbols.values() if s.module == module]
            big = self.module_bytes[module] > self.target.split_module_bytes
            classes = [s for s in mod_symbols if s.kind == "class" and s.public and s.end - s.start >= 40]
            if big and classes:
                for cls in classes:
                    members = [s.qualname for s in mod_symbols
                               if s.qualname == cls.qualname or s.qualname.startswith(cls.qualname + ".")]
                    self.areas[f"{module}:{cls.qualname}"] = Area(
                        f"{module}:{cls.qualname}", module, cls.qualname, cls.doc,
                        cls.end - cls.start + 1, members)
                taken = {q for a in self.areas.values() if a.module == module for q in a.symbols}
                rest = [s.qualname for s in mod_symbols if s.qualname not in taken]
                if rest:
                    self.areas[f"{module}:other"] = Area(
                        f"{module}:other", module, None, self.module_docs[module],
                        sum(s.end - s.start + 1 for s in mod_symbols if s.qualname in rest and "." not in s.qualname),
                        rest)
            else:
                self.areas[module] = Area(module, module, None, self.module_docs[module],
                                          self.module_lines[module], [s.qualname for s in mod_symbols])

    def _count_tests(self) -> None:
        test_root = self.repo.path / self.target.test_dir
        texts = [read_text(p) for p in test_root.rglob("*.py")]
        for area in self.areas.values():
            names = {q.rsplit(".", 1)[-1] for q in area.symbols}
            names = {n for n in names if _is_public(n) and n != "__init__" and len(n) > 3}
            if not names:
                continue
            pattern = re.compile(r"\b(" + "|".join(re.escape(n) for n in sorted(names)) + r")\b")
            area.test_files = sum(1 for text in texts if pattern.search(text))

    # -- queries --------------------------------------------------------
    def module_text(self, module: str) -> str:
        return read_text(self.root / module)

    def module_path(self, module: str) -> str:
        return f"{self.target.source_root}/{module}"

    def get(self, module: str, qualname: str) -> Symbol | None:
        return self.symbols.get(f"{module}::{qualname}")

    def find(self, name: str) -> list[Symbol]:
        """Symbols whose qualified name equals or ends with `name` (e.g. 'Option.__init__')."""
        name = name.split("(")[0].strip().removeprefix(f"{self.target.package}.")
        return [s for s in self.symbols.values()
                if s.qualname == name or s.qualname.endswith("." + name) or f"{s.module[:-3]}.{s.qualname}" == name]

    def source(self, sym: Symbol) -> str:
        lines = self.module_text(sym.module).splitlines(keepends=True)
        return "".join(lines[sym.start - 1:sym.end])


    def outline(self, area_id: str) -> str:
        """Signatures and one-line docs for an area, for prompts."""
        area = self.areas[area_id]
        out = [f"# {self.module_path(area.module)}: {self.module_docs.get(area.module, '')}"]
        for qualname in area.symbols:
            sym = self.get(area.module, qualname)
            if sym is None:
                continue
            name = qualname.rsplit(".", 1)[-1]
            if sym.kind == "method" and name.startswith("__") and name != "__init__":
                continue
            indent = "    " if sym.kind == "method" else ""
            head = "class " if sym.kind == "class" else "def "
            label = name if sym.kind == "method" else qualname
            doc = f"  # {sym.doc[:110]}" if sym.doc else ""
            out.append(f"{indent}{head}{label}{sym.signature}{doc}")
        return "\n".join(out)

    def area_summary(self) -> str:
        rows = []
        for area in self.areas.values():
            public = sum(1 for q in area.symbols if _is_public(q.rsplit(".", 1)[-1]))
            rows.append(f"- {area.id}: {area.description[:100] or 'no docstring'} "
                        f"({area.lines} lines, {public} public symbols, used in {area.test_files} test files)")
        return "\n".join(rows)

    def exists_at_base(self, module: str, name: str | None) -> bool:
        """Whether `from module import name` (or `import module` when name is None) works at the base commit."""
        package = self.target.package
        parts = module.split(".")
        if parts[0] != package:
            return True
        sub = "/".join(parts[1:])
        if name is None:
            return not sub or (self.root / f"{sub}.py").exists() or (self.root / sub / "__init__.py").exists()
        if not sub:
            return name in self.exports or (self.root / f"{name}.py").exists()
        path = self.root / f"{sub}.py"
        if not path.exists():
            return False
        return name in self._module_names(path)

    def _module_names(self, path) -> set[str]:
        names: set[str] = set()
        for node in ast.parse(read_text(path)).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names |= {t.id for t in targets if isinstance(t, ast.Name)}
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names |= {(a.asname or a.name).split(".")[0] for a in node.names}
        return names

    def to_json(self) -> dict:
        return {
            "source_root": self.target.source_root,
            "exports": self.exports,
            "modules": {m: {"lines": self.module_lines[m], "doc": self.module_docs[m]} for m in self.module_lines},
            "areas": {k: asdict(v) for k, v in self.areas.items()},
            "symbols": [asdict(s) for s in self.symbols.values()],
        }

    def enclosing(self, module: str, line: int) -> str | None:
        """Innermost function, method or class that contains a line."""
        best = None
        for sym in self.symbols.values():
            if sym.module == module and sym.start <= line <= sym.end:
                if best is None or (sym.end - sym.start) < (best.end - best.start):
                    best = sym
        return best.qualname if best else None


def relpath_module(target: Target, path: str) -> str | None:
    """'src/click/types.py' -> 'types.py' (None when outside the source root)."""
    prefix = target.source_root.rstrip("/") + "/"
    return path[len(prefix):] if path.startswith(prefix) and "/" not in path[len(prefix):] else None

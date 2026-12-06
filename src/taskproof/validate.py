"""Execution-based checks. Every claim about a task comes from running its own grader."""

from __future__ import annotations

import os
import re
import shutil
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from taskproof import mutate
from taskproof.context import changed_lines
from taskproof.repo import PatchError
from taskproof.util import package_file, read_json, read_text, sha256, write_json, write_text

GRADER_FILES = ("grade.py", "tp_pytest_report.py")


def _copy_lf(src: Path, dest: Path) -> None:
    write_text(dest, read_text(src).replace("\r\n", "\n"))


def write_tests_dir(directory: Path, target, test_name: str, tests_code: str, f2p=(), p2p=(),
                    timeout: int = 900) -> Path:
    """A complete tests/ directory: test.sh, the grader, config, hidden tests and both test lists."""
    d = Path(directory)
    if d.exists():
        shutil.rmtree(d)
    for name in GRADER_FILES:
        _copy_lf(package_file("grader", name), d / "grader" / name)
    _copy_lf(package_file("grader", "test.sh"), d / "test.sh")
    os.chmod(d / "test.sh", 0o755)
    write_json(d / "config.json", {
        "base_commit": target.base_commit, "restore_paths": target.restore_paths, "test_dir": target.test_dir,
        "hidden_test_dir": target.test_dir, "hidden_tests": [test_name] if test_name else [],
        "pytest_config": target.pytest_config, "timeout_sec": timeout})
    if test_name:
        write_text(d / test_name, tests_code)
    write_json(d / "fail_to_pass.json", list(f2p))
    write_json(d / "pass_to_pass.json", list(p2p))
    return d


def baseline(f) -> dict:
    """Run the repository's suite on the base commit several times; record stable, flaky and failing tests."""
    t, repeats = f.target, int(f.run_cfg["baseline_repeats"])
    path = f.repo.root / f"baseline-{f.executor.name}.json"
    data = read_json(path)
    if data and data.get("base_commit") == t.base_commit and data.get("repeats", 0) >= repeats:
        return data
    d = write_tests_dir(f.repo.root / "stage" / "baseline", t, "", "")
    runs = []
    for i in range(repeats):
        res = f.executor.grade(d, mode="collect", label=f"baseline-{i + 1}")
        if res.error or not res.outcomes:
            raise RuntimeError(f"baseline run {i + 1} failed: {res.error or 'no tests ran'}\n{res.log[-1500:]}")
        runs.append(res)
        f.events("baseline", run=i + 1, tests=len(res.outcomes), seconds=res.data.get("seconds"))
    ids = sorted(set().union(*(r.outcomes for r in runs)))
    flaky = [n for n in ids if len({r.outcomes.get(n) for r in runs}) > 1]
    data = {"base_commit": t.base_commit, "executor": f.executor.name, "repeats": repeats,
            "counts": dict(Counter(runs[0].outcomes.values())),
            "stable_pass": [n for n in ids if all(r.outcomes.get(n) == "passed" for r in runs)],
            "flaky": flaky,
            "preexisting_failures": [n for n in ids if n not in flaky and runs[0].outcomes.get(n) in ("failed", "error")],
            "seconds": [r.data.get("seconds") for r in runs]}
    write_json(path, data)
    return data


@dataclass
class Check:
    ok: bool = False
    kind: str = ""                  # tests | patch | solution | diagnose | coverage
    problems: list = field(default_factory=list)
    failures: dict = field(default_factory=dict)
    base: dict = field(default_factory=dict)        # hidden test outcomes on the base commit
    oracle: dict = field(default_factory=dict)      # hidden test outcomes with the reference patch
    regressions: list = field(default_factory=list)
    passing_on_base: list = field(default_factory=list)
    f2p: list = field(default_factory=list)

    def summary(self) -> dict:
        return {"ok": self.ok, "kind": self.kind, "problems": self.problems[:10], "hidden_tests": len(self.base),
                "fail_to_pass": len(self.f2p), "passing_on_base": self.passing_on_base,
                "failing_with_patch": [n for n, o in self.oracle.items() if o != "passed"],
                "regressions": self.regressions[:20]}


def _hidden(outcomes: dict, prefix: str) -> dict:
    return {n: o for n, o in outcomes.items() if n.startswith(prefix)}


def _collection_errors(res) -> dict:
    return {n: res.failures.get(n, "") for n, o in res.outcomes.items() if o == "collection-error"}


def pytest_tail(log: str, limit: int = 1500) -> str:
    """The end of a pytest log with run times and object addresses removed, so the same
    failure gives the same repair prompt (and recorded reply) on every run."""
    text = re.sub(r"\bin \d+(?:\.\d+)?s\b", "in N s", log.strip())
    text = re.sub(r"0x[0-9a-fA-F]{6,}", "0x?", text)
    return text[-limit:]


def check(f, cand) -> Check:
    """Hidden tests on the base commit, then the full suite with the reference patch."""
    t = f.target
    prefix = f"{t.test_dir}/{cand.test_name}::"
    d = write_tests_dir(f.stage_dir / cand.slug, t, cand.test_name, cand.tests)
    base = f.executor.grade(d, mode="collect-hidden", label=f"{cand.slug}-base")
    hidden_base = _hidden(base.outcomes, prefix)
    errors = _collection_errors(base)
    if base.error or errors or not hidden_base:
        detail = base.error or "; ".join(f"{n}: {txt[-300:]}" for n, txt in errors.items()) or base.log[-600:]
        return Check(kind="tests", problems=[f"the hidden tests could not be collected on the base commit: {detail}"],
                     failures=errors)
    result = Check(base=hidden_base, passing_on_base=sorted(n for n, o in hidden_base.items() if o == "passed"))
    try:
        oracle = f.executor.grade(d, mode="collect", patches=[cand.patch], label=f"{cand.slug}-oracle")
    except PatchError as exc:
        result.kind, result.problems = "patch", [str(exc)]
        return result
    if oracle.error:
        result.kind, result.problems = "solution", [f"grading failed with the reference patch: {oracle.error}"]
        return result
    if not oracle.outcomes:
        # pytest stopped before running a single test (for example an ImportError while it
        # loaded conftest.py), so there is no per-test failure text; its output says why.
        result.kind = "solution"
        result.problems = [f"no test ran with the reference patch (pytest exit code {oracle.data.get('pytest_exit')}); "
                           f"the pytest output ends with:\n{pytest_tail(oracle.log)}"]
        return result
    result.oracle = _hidden(oracle.outcomes, prefix)
    missing = [n for n in hidden_base if n not in result.oracle]
    failing = sorted(n for n, o in result.oracle.items() if o != "passed") + missing
    flaky = set(f.baseline["flaky"])
    result.regressions = sorted(n for n in f.baseline["stable_pass"]
                                if n not in flaky and oracle.outcomes.get(n) != "passed")
    errors = _collection_errors(oracle)
    result.failures = {n: oracle.failures.get(n, "") for n in failing + result.regressions} | errors
    result.f2p = sorted(n for n, o in result.oracle.items() if o == "passed" and hidden_base.get(n) != "passed")
    if errors and not result.oracle:
        result.kind = "diagnose"
        result.problems = ["the hidden tests cannot be imported with the reference implementation"]
    elif result.regressions:
        result.kind = "solution"
        result.problems = [f"the change breaks {len(result.regressions)} existing tests: "
                           + ", ".join(result.regressions[:8])]
    elif failing:
        result.kind = "diagnose"
        result.problems = [f"{len(failing)} hidden tests fail with the reference implementation"]
    else:
        covered = Counter(cand.requirement_of(n) for n in result.f2p)
        uncovered = [r for r in cand.requirement_ids if covered[r] == 0]
        if uncovered:
            result.kind = "coverage"
            result.problems = [f"no test of {r} fails on the base commit and passes with the feature" for r in uncovered]
            if result.passing_on_base:
                result.problems.append("these tests already pass on the base commit, so they cannot detect the "
                                       "missing feature: " + ", ".join(n.split("::")[-1] for n in result.passing_on_base))
        else:
            result.ok = True
    return result


def run_mutants(f, cand, f2p: list[str], p2p: list[str] = (), regression_kills: dict | None = None) -> list[dict]:
    """Mutants of the added lines. Each runs against the hidden tests; a survivor then runs
    against the full suite, because the grader also scores 0 when an existing test breaks.
    `regression_kills` remembers mutants the existing tests already caught (they stay caught)."""
    t = f.target
    regression_kills = {} if regression_kills is None else regression_kills
    ws = f.workspace("mutate").reset()
    ws.apply(cand.patch, label=f"{cand.slug}-ref")
    files = {path: (ws.read(path), lines) for path, lines in changed_lines(cand.patch).items()
             if path.endswith(".py") and path.startswith(t.source_root.rstrip("/") + "/") and ws.exists(path)}
    mutants = mutate.generate(files, int(f.run_cfg["max_mutants"]))
    d = write_tests_dir(f.stage_dir / f"{cand.slug}-mut", t, cand.test_name, cand.tests, f2p, timeout=120)
    d_full = write_tests_dir(f.stage_dir / f"{cand.slug}-mut-full", t, cand.test_name, cand.tests, f2p, p2p, timeout=600)
    results = []
    for m in mutants:
        key = sha256(m.text)[:16]
        res = f.executor.grade(d, mode="feature", patches=[cand.patch], overlays={m.path: m.text},
                               label=f"{cand.slug}-{m.id}")
        killers = [n for n in f2p if res.outcomes.get(n) != "passed"]
        killed, suite = res.reward < 1.0, "feature tests"
        if not killed and p2p:
            if key not in regression_kills:
                full = f.executor.grade(d_full, mode="full", patches=[cand.patch], overlays={m.path: m.text},
                                        label=f"{cand.slug}-{m.id}-full")
                failing = full.data.get("pass_to_pass", {}).get("failing", [])[:5]
                regression_kills[key] = (failing or [f"reward {full.reward} ({full.error or 'feature tests'})"]) \
                    if full.reward < 1.0 else None
            if regression_kills[key]:
                killed, suite, killers = True, "existing tests", regression_kills[key]
        results.append({"id": m.id, "kind": m.kind, "where": f"{m.path}:{m.line}", "description": m.describe(),
                        "killed": killed, "killed_by_suite": suite if killed else None, "killed_by": killers[:5],
                        "error": res.error, "diff": m.diff(files[m.path][0])})
    return results


def run_ablation(f, cand, f2p: list[str], variant: str, rid: str) -> dict:
    """Grade a variant of the reference that leaves out one requirement.

    The variant must score below 1.0 through a failing test of that requirement.
    Tests of other requirements that also fail show where requirements overlap."""
    d = write_tests_dir(f.stage_dir / f"{cand.slug}-abl", f.target, cand.test_name, cand.tests, f2p, timeout=300)
    own = sum(1 for n in f2p if cand.requirement_of(n) == rid)
    try:
        res = f.executor.grade(d, mode="feature", patches=[variant], label=f"{cand.slug}-abl-{rid}")
    except PatchError as exc:
        return {"requirement": rid, "status": "no-variant", "error": str(exc)[:300]}
    failed = [n for n in f2p if res.outcomes.get(n) != "passed"]
    by_req = Counter(cand.requirement_of(n) for n in failed)
    detected = by_req[rid] > 0 and res.reward < 1.0
    return {"requirement": rid, "tests": own, "failed_own": by_req[rid],
            "failed_other": {r: c for r, c in sorted(by_req.items()) if r != rid},
            "reward": res.reward, "isolated": set(by_req) <= {rid},
            "status": "detected" if detected else "undetected", "error": res.error}


def run_loophole(f, cand, f2p: list[str], variant: str) -> dict:
    """Grade a variant that handles only the instruction's examples. At least one feature
    test must fail on it, or the tests can be passed by hard-coding the examples."""
    d = write_tests_dir(f.stage_dir / f"{cand.slug}-loop", f.target, cand.test_name, cand.tests, f2p, timeout=300)
    try:
        res = f.executor.grade(d, mode="feature", patches=[variant], label=f"{cand.slug}-loophole")
    except PatchError as exc:
        return {"status": "no-variant", "error": str(exc)[:300]}
    failed = [n for n in f2p if res.outcomes.get(n) != "passed"]
    by_req = Counter(cand.requirement_of(n) for n in failed)
    return {"status": "detected" if res.reward < 1.0 else "undetected", "reward": res.reward,
            "failed": len(failed), "tests": len(f2p), "failed_by_requirement": dict(sorted(by_req.items())),
            "error": res.error}


EXAMPLE_TEST = '''"""Runs the code examples of a task instruction against the reference implementation."""
import importlib
import io
import sys

import pytest

SNIPPETS = {snippets!r}
PACKAGE = {package!r}
IGNORED = {{"Exception", "BaseException", "object"}}


@pytest.mark.parametrize("name", sorted(SNIPPETS))
def test_example(name, tmp_path, monkeypatch):
    code, context = SNIPPETS[name]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["example"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    # Requirement examples are one-liners that assume the package is imported.
    namespace = {{"__name__": "__example__", PACKAGE: importlib.import_module(PACKAGE)}}
    try:
        exec(compile(code, "<" + name + ">", "exec"), namespace)
    except SystemExit:
        pass  # an example that runs a command ends with its exit code
    except NameError as exc:
        # A requirement example that uses a name defined in the usage example is not a contradiction.
        missing = getattr(exc, "name", None) or ""
        if name == "example" or not missing or missing not in SNIPPETS.get("example", ("", ""))[0]:
            raise
        pytest.skip("refers to names from the usage example")
    except Exception as exc:
        # An example that stops because no interactive input is available cannot be judged.
        cause, seen = exc, set()
        while cause is not None and id(cause) not in seen:
            if isinstance(cause, EOFError):
                pytest.skip("needs interactive input")
            seen.add(id(cause))
            cause = cause.__context__
        # An error the example or its requirement names (``raises ValueError``) is expected.
        names = {{cls.__name__ for cls in type(exc).__mro__}} - IGNORED
        if not any(n in code or n in context for n in names):
            raise
'''


def _code_example(text: str, require_call: bool) -> str | None:
    """The example as Python code, or None when it is prose."""
    import ast
    import re as _re
    code = _re.sub(r"^```\w*\n|\n?```$", "", (text or "").strip()).strip()
    if not code:
        return None
    try:
        ast.parse(code)
    except SyntaxError:
        return None if require_call else code   # a python block that does not parse is broken
    if require_call and "(" not in code:
        return None
    return code + "\n"


def check_examples(f, cand) -> dict:
    """Run the instruction's code examples with the reference applied (no model calls).

    The usage example must run; requirement examples are run when they are Python code.
    Returns {"checked": [...], "failed": {name: failure}, "error": ...}."""
    snippets = {}
    main = _code_example(cand.spec.get("example", ""), require_call=False)
    if main:
        snippets["example"] = (main, cand.spec.get("summary", ""))
    for req in cand.spec.get("requirements", []):
        code = _code_example(req.get("example", ""), require_call=True)
        if code:
            snippets[req["id"]] = (code, req.get("text", ""))
    if not snippets:
        return {"checked": [], "failed": {}}
    name = "test_tp_examples.py"
    d = write_tests_dir(f.stage_dir / f"{cand.slug}-examples", f.target, name,
                        EXAMPLE_TEST.format(snippets=snippets, package=f.target.package), timeout=180)
    try:
        res = f.executor.grade(d, mode="collect-hidden", patches=[cand.patch], label=f"{cand.slug}-examples")
    except PatchError as exc:
        return {"checked": sorted(snippets), "failed": {}, "error": str(exc)[:300]}
    if res.error:
        return {"checked": sorted(snippets), "failed": {}, "error": res.error}
    prefix = f"{f.target.test_dir}/{name}::test_example["
    failed, skipped = {}, []
    for snippet in sorted(snippets):
        nodeid = f"{prefix}{snippet}]"
        outcome = res.outcomes.get(nodeid)
        if outcome == "skipped":
            skipped.append(snippet)
        elif outcome != "passed":
            failed[snippet] = (res.failures.get(nodeid) or outcome or "did not run")[-600:]
    return {"checked": [s for s in sorted(snippets) if s not in skipped], "failed": failed, "skipped": skipped}


def grade_solution(f, cand, patch: str, f2p: list[str], p2p: list[str], label: str) -> dict:
    d = write_tests_dir(f.stage_dir / f"{cand.slug}-{label}", f.target, cand.test_name, cand.tests, f2p, p2p)
    try:
        res = f.executor.grade(d, mode="full", patches=[patch], label=f"{cand.slug}-{label}")
    except PatchError as exc:
        return {"reward": 0.0, "error": str(exc), "failing": [], "p2p_failed": [], "failures": {}}
    failing = [n for n in f2p if res.outcomes.get(n) != "passed"]
    return {"reward": res.reward, "error": res.error, "failing": failing,
            "p2p_failed": res.data.get("pass_to_pass", {}).get("failing", []),
            "failures": {n: res.failures.get(n, "") for n in failing}}


def validate_package(executor, task_dir: Path, oracle_repeats: int = 3, label: str = "") -> dict:
    """The official validation matrix, replayed from the packaged files only."""
    task_dir = Path(task_dir)
    tests, solution = task_dir / "tests", task_dir / "solution"
    label = label or task_dir.name

    def summary(res, mode):
        data = res.data
        return {"mode": mode, "reward": res.reward, "error": res.error, "logs_dir": res.logs_dir,
                "fail_to_pass_passed": data.get("fail_to_pass", {}).get("passed"),
                "fail_to_pass_total": data.get("fail_to_pass", {}).get("total"),
                "pass_to_pass_failed": data.get("pass_to_pass", {}).get("failed"),
                "pass_to_pass_total": data.get("pass_to_pass", {}).get("total"),
                "seconds": data.get("seconds")}
    out = {"nop": summary(executor.grade(tests, mode="full", label=f"{label}-nop"), "full"), "oracle": []}
    for i in range(oracle_repeats):
        mode = "full" if i == 0 else "feature"
        res = executor.grade(tests, mode=mode, solution_dir=solution, label=f"{label}-oracle{i + 1}")
        out["oracle"].append(summary(res, mode))
    ok = out["nop"]["reward"] == 0.0 and all(r["reward"] == 1.0 for r in out["oracle"])
    if (solution / "solution_2.patch").exists():
        res = executor.grade(tests, mode="full", solution_dir=solution, solution="2", label=f"{label}-oracle-s2")
        out["oracle_solution_2"] = summary(res, "full")
        ok = ok and res.reward == 1.0
    out["ok"] = ok
    return out

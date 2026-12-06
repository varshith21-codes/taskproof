"""Model-driven stages: plan, propose, novelty gate, specification, solution and tests.

Separation of concerns: the spec writer sees the proposal and the base code; the
solver sees the specification and the base code; the test writer sees the
specification and the public API, never the solution.
"""

from __future__ import annotations

import json
import re
from collections import Counter

from taskproof import testfile
from taskproof.candidate import Candidate
from taskproof.codemap import relpath_module
from taskproof.context import changed_lines, file_texts_from_workspace, focal_symbols, source_context
from taskproof.edits import apply_edits, parse_edits
from taskproof.llm import extract_code, extract_json, family
from taskproof.util import estimate_tokens, package_file, read_text, render, sha256, slugify

SYSTEM = ("You are a senior software engineer who writes benchmark tasks for evaluating AI coding agents. "
          "Be precise and concrete, and follow the requested output format exactly.")


class GenerationError(RuntimeError):
    pass


def prompt(name: str) -> str:
    return read_text(package_file("prompts", f"{name}.md"))


def ask_json(f, role: str, text: str, tag: str = ""):
    last = None
    for attempt in range(2):
        reply = f.llm.complete(role, text, system=SYSTEM, tag=tag + (f"#json{attempt}" if attempt else ""))
        try:
            return extract_json(reply.text), reply
        except ValueError as exc:
            last = exc
    raise GenerationError(f"{role}: the reply was not valid JSON ({last})")


def _common(f) -> dict:
    t = f.target
    return dict(repo=t.repo_slug, language=t.language, release=t.release, base_commit=t.base_commit,
                exports=", ".join(f.codemap.exports), upstream=f.upstream, guidance=t.guidance.strip(),
                code_guidance=code_guidance(t), package=t.package, source_root=t.source_root, workdir=t.workdir)


def code_guidance(t) -> str:
    return t.code_guidance.strip() or "- none recorded"


def plan(f, count: int, taken: list[tuple[str, str]] = ()) -> list[dict]:
    axes = "\n".join(f"- {a['id']}: {a['description']}" for a in f.axes)
    listed = "; ".join(f"({a}, {x})" for a, x in taken) or "none"
    text = render(prompt("plan"), areas=f.codemap.area_summary(), axes=axes, count=count, taken=listed, **_common(f))
    data, _ = ask_json(f, "planner", text)
    items = data.get("plan", []) if isinstance(data, dict) else data
    axis_ids = {a["id"] for a in f.axes}
    used = {a for a, _ in taken}
    per_axis, chosen = Counter(), []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        area, axis = item.get("area"), item.get("axis")
        if area not in f.codemap.areas or axis not in axis_ids or area in used or per_axis[axis] >= 2:
            f.events("plan-skip", area=str(area), axis=str(axis))
            continue
        used.add(area)
        per_axis[axis] += 1
        chosen.append({"area": area, "axis": axis, "idea": str(item.get("idea", ""))})
    if not chosen:
        raise GenerationError("the planner returned no usable (area, axis) pairs")
    return chosen


def propose(f, item: dict, taken: list[str]) -> Candidate:
    axis = next(a for a in f.axes if a["id"] == item["axis"])
    outline = f.codemap.outline(item["area"])

    def build(budget):
        return render(prompt("propose"), area=item["area"], axis=f"{axis['id']}: {axis['description']}",
                      idea=item["idea"], outline=_clip(outline, budget // 2),
                      taken="; ".join(taken) or "none", **_common(f))
    data, reply = ask_json(f, "proposer", build)
    if not isinstance(data, dict) or not data.get("title") or not isinstance(data.get("requirements"), list):
        raise GenerationError("the proposal is missing a title or requirements")
    cand = Candidate(slug=slugify(data.get("slug") or data["title"]), area=item["area"],
                     axis=item["axis"], idea=item["idea"], proposal=data)
    cand.models["proposer"] = reply.model
    return cand


def novelty(f, cand: Candidate) -> tuple[bool, str]:
    """Search probe strings in the base commit and upstream, then ask a judge."""
    t = f.target
    probes = [p.strip() for p in cand.proposal.get("novelty_probes", []) if isinstance(p, str) and len(p.strip()) >= 4]
    hits, lines = {}, []
    for probe in probes[:8]:
        for label, rev in (("base", t.base_commit), ("upstream", t.upstream_ref)):
            if label == "upstream" and not f.repo.has_ref(rev):
                continue
            found = f.repo.grep(rev, probe, [t.source_root, t.docs_dir])
            if found:
                hits[f"{probe}@{label}"] = len(found)
                lines += [f"- [{label}] {probe!r}: {h[:160]}" for h in found[:2]]
    cand.evidence["novelty_hits"] = hits
    syms = focal_symbols(f.codemap, cand.area, cand.proposal.get("touched_symbols", []))
    hit_text = "\n".join(lines) or "- no hits"

    def build(budget):
        return render(prompt("novelty"), proposal=json.dumps(cand.proposal, indent=2),
                      source=source_context(f.codemap, t, syms, budget // 3, include_init=False),
                      hits=_clip(hit_text, budget // 6), upstream_ref=t.upstream_ref, **_common(f))
    data, reply = ask_json(f, "judge", build, tag=f"{cand.slug}:novelty")
    if not isinstance(data, dict):
        raise GenerationError("the novelty judge did not return a JSON object")
    cand.models["novelty_judge"] = reply.model
    cand.evidence["novelty_verdict"] = data
    if data.get("exists"):
        return False, f"already exists: {data.get('reason', '')}"
    if data.get("bug_fix"):
        return False, f"bug fix, out of scope: {data.get('reason', '')}"
    return True, str(data.get("reason", ""))


def write_spec(f, cand: Candidate, feedback: str = "") -> None:
    syms = focal_symbols(f.codemap, cand.area, cand.proposal.get("touched_symbols", []))
    fb = f"\nAn earlier version of this specification had problems. Fix them:\n{feedback}\n" if feedback else ""

    def build(budget):
        return render(prompt("spec"), proposal=json.dumps(cand.proposal, indent=2),
                      source=source_context(f.codemap, f.target, syms, budget // 2, include_init=False),
                      feedback=_clip(fb, budget // 6), **_common(f))
    data, reply = ask_json(f, "spec_writer", build, tag=f"{cand.slug}:spec:{sha256(fb)[:8]}")
    if not isinstance(data, dict):
        raise GenerationError("the specification is not a JSON object")
    reqs = [r for r in data.get("requirements", []) if isinstance(r, dict) and str(r.get("text", "")).strip()]
    if not 3 <= len(reqs) <= 6:
        raise GenerationError(f"the specification has {len(reqs)} requirements; 3 to 6 are needed")
    data["requirements"] = [{"id": f"R{i}", "text": str(r["text"]).strip(), "example": str(r.get("example") or "").strip()}
                            for i, r in enumerate(reqs, 1)]
    cand.spec = data
    cand.instruction = render_instruction(f, data)
    cand.models["spec_writer"] = reply.model


def _items(value) -> list[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [str(v).strip() for v in value or [] if str(v).strip()]


def render_instruction(f, spec: dict) -> str:
    out = [f"# {spec.get('title', 'Feature')}", "", str(spec.get("background", "")).strip(), "",
           "## What to build", "", str(spec.get("summary", "")).strip(), "", "## Interface", ""]
    out += [f"- {item}" for item in _items(spec.get("interface"))]
    out += ["", "## Requirements", ""]
    for req in spec["requirements"]:
        out.append(f"- **{req['id']}.** {req['text']}")
        if req.get("example"):
            out.append(f"  - Example: {req['example']}")
    messages = _items(spec.get("messages"))
    if messages:
        out += ["", "## Messages", "", "Use these user-visible messages exactly:", ""]
        out += [f"- `{m}`" if "`" not in m else f"- {m}" for m in messages]
    out += ["", "## Constraints", ""] + [f"- {c}" for c in _items(spec.get("constraints"))]
    out += [f"- The repository is checked out at `{f.target.workdir}`. Change library code only; "
            "the existing tests must keep passing.", "- Do not add dependencies."]
    example = str(spec.get("example") or "").strip()
    if example:
        example = re.sub(r"^```\w*\n|\n?```$", "", example)
        out += ["", "## Example", "", "```python", example, "```"]
    return "\n".join(out).strip() + "\n"


# -- reference solutions --------------------------------------------------

def _clip(text: str, tokens: int) -> str:
    """Keep the head and tail of a long text within roughly `tokens` tokens."""
    limit = max(400, int(tokens * 3.6))
    if len(text) <= limit:
        return text
    head = int(limit * 0.7)
    return text[:head] + "\n... [clipped] ...\n" + text[-(limit - head):]


def patch_files(patch: str) -> list[str]:
    return re.findall(r"^\+\+\+ b/(\S+)", patch, re.M)


def modules_changed(f, patch: str) -> dict[str, list[int]]:
    out = {}
    for path, lines in changed_lines(patch).items():
        module = relpath_module(f.target, path)
        if module:
            out[module] = lines
    return out


def files_builder(f, cand, ws=None, patch: str = ""):
    """A function of a token budget that returns the source files to show a model.

    With a patch, the patched text is shown and the changed lines are always included."""
    syms = focal_symbols(f.codemap, cand.area, cand.proposal.get("touched_symbols", []))
    changed = modules_changed(f, patch) if patch else {}
    texts = file_texts_from_workspace(ws, f.target, list(changed)) if (ws is not None and patch) else {}
    return lambda budget: source_context(f.codemap, f.target, syms, budget, texts=texts, changed=changed)


def _allowed(f):
    root = f.target.source_root.rstrip("/") + "/"
    return lambda path: path.startswith(root) and path.endswith(".py") and ".." not in path.split("/")


TRUNCATED = ("Your reply was cut off by the output limit before the edits were complete. "
             "Reply again with only the edit blocks, no explanations, and keep each block small.")


def apply_reply(f, ws, reply, originals: dict | None = None) -> list[str]:
    """Apply a reply's edit blocks to a workspace. `originals` collects each file's text before editing.

    A reply cut off by the output limit is reported as a problem even when its complete
    blocks applied, because the last edits are missing."""
    text = reply if isinstance(reply, str) else reply.text
    truncated = not isinstance(reply, str) and reply.usage.get("finish_reason") == "length"

    def read(path):
        content = ws.read(path) if ws.exists(path) else None
        if originals is not None and path not in originals:
            originals[path] = content
        return content
    problems = apply_edits(parse_edits(text), read, ws.write, _allowed(f))
    return problems + [TRUNCATED] if truncated else problems


def edit_diff(ws, originals: dict) -> str:
    """Unified diff of the edits made since `originals` were recorded."""
    import difflib
    out = []
    for path, before in sorted(originals.items()):
        after = ws.read(path) if ws.exists(path) else ""
        if (before or "") != after:
            out += difflib.unified_diff((before or "").splitlines(keepends=True), after.splitlines(keepends=True),
                                        fromfile=f"a/{path}", tofile=f"b/{path}", n=2)
    return "".join(out)


def syntax_problems(ws, patch: str) -> list[str]:
    problems = []
    for rel in patch_files(patch):
        if rel.endswith(".py") and ws.exists(rel):
            try:
                compile(ws.read(rel), rel, "exec")
            except SyntaxError as exc:
                problems.append(f"{rel}, line {exc.lineno}: SyntaxError: {exc.msg}")
    return problems


def revise(f, cand, ws, role: str, problems: list[str], tag: str) -> list[str]:
    """One repair round on the workspace's current state; returns problems applying the reply."""
    files = files_builder(f, cand, ws, ws.diff())
    listing = "\n".join(f"- {p}" for p in problems)

    def build(budget):
        return render(prompt("fix_solution"), instruction=cand.instruction, code_guidance=code_guidance(f.target),
                      problems=_clip(listing, budget // 4), files=files(budget - min(budget // 4, estimate_tokens(listing))))
    reply = f.llm.complete(role, build, system=SYSTEM, tag=tag, avoid=_avoid(cand) if role != "solver" else None)
    return apply_reply(f, ws, reply)


def solve(f, cand, ws, role: str = "solver", note: str = "") -> str:
    """Generate an implementation in a fresh workspace and return it as a patch."""
    t = f.target
    ws.reset()
    files = files_builder(f, cand)

    def build(budget):
        return render(prompt("solve"), instruction=cand.instruction, files=files(budget), extra=note,
                      package_init=f"{t.source_root}/__init__.py", **_common(f))
    reply = f.llm.complete(role, build, system=SYSTEM, tag=f"{cand.slug}:{role}",
                           avoid=_avoid(cand) if role != "solver" else None)
    cand.models[role] = reply.model
    problems = apply_reply(f, ws, reply)
    for attempt in range(3):
        patch = ws.diff()
        problems = problems + syntax_problems(ws, patch)
        if not patch.strip() and not problems:
            problems = ["the edits did not change any file"]
        if not problems:
            return patch
        if attempt == 2:
            break
        f.events("solve-repair", slug=cand.slug, role=role, problems=len(problems), first=problems[0][:160])
        problems = revise(f, cand, ws, role, problems, tag=f"{cand.slug}:{role}:apply{attempt}")
    raise GenerationError(f"{role}: no applicable patch after repairs: {'; '.join(problems)[:400]}")


def repair_solution(f, cand, ws, problems: list[str], round_no: int) -> str:
    """Fix the reference patch from validation feedback (failing tests, regressions)."""
    ws.reset()
    ws.apply(cand.patch, label=f"{cand.slug}-ref")
    remaining = revise(f, cand, ws, "solver", problems, tag=f"{cand.slug}:solver:repair{round_no}")
    patch = ws.diff()
    remaining += syntax_problems(ws, patch)
    if remaining:
        remaining = revise(f, cand, ws, "solver", remaining, tag=f"{cand.slug}:solver:repair{round_no}b")
        patch = ws.diff()
        if remaining or syntax_problems(ws, patch):
            raise GenerationError(f"solution repair failed: {'; '.join(remaining)[:300]}")
    return patch


# -- hidden tests ----------------------------------------------------------

def _avoid(cand) -> set[str]:
    """Model families to keep away from: the family that wrote the reference solution."""
    return {family(cand.models["solver"])} if cand.models.get("solver") else set()


def test_file_name(cand) -> str:
    return "test_tp_" + cand.slug.replace("-", "_")[:40] + ".py"


def _style_excerpt(f) -> str:
    if not f.target.style_test:
        return ""
    return "\n".join(f.repo.read_base(f.target.style_test).splitlines()[:45])


def _api_outline(f, cand) -> str:
    areas = [cand.area]
    for sym in focal_symbols(f.codemap, cand.area, cand.proposal.get("touched_symbols", [])):
        for area in f.codemap.areas.values():
            if area.module == sym.module and area.id not in areas and \
                    (area.cls is None or area.cls == sym.qualname.split(".")[0]):
                areas.append(area.id)
    return "\n\n".join(f.codemap.outline(a) for a in areas[:2] if a in f.codemap.areas)


def write_tests(f, cand, feedback: str = "") -> None:
    t = f.target
    cand.test_name = cand.test_name or test_file_name(cand)
    fb = f"\nA previous version of these tests had problems. Avoid them:\n{feedback}\n" if feedback else ""
    outline = _api_outline(f, cand)

    def build(budget):
        return render(prompt("tests"), instruction=cand.instruction, outline=_clip(outline, budget // 2),
                      style=_style_excerpt(f), test_path=f"{t.test_dir}/{cand.test_name}",
                      runner_hint=t.test_hint, per_req=f.per_req, feedback=fb)
    reply = f.llm.complete("test_writer", build, system=SYSTEM, avoid=_avoid(cand), tag=f"{cand.slug}:tests:{sha256(fb)[:8]}")
    cand.models["test_writer"] = reply.model
    cand.tests = testfile.salvage(extract_code(reply.text))


def lint_tests(f, cand) -> list[str]:
    return testfile.lint(cand.tests, cand.requirement_ids, f.target.package, f.codemap.exists_at_base)


def fix_tests(f, cand, problems: list[str], round_no: int) -> None:
    listing = "\n".join(f"- {p}" for p in problems)

    def build(budget):
        return render(prompt("fix_tests"), instruction=cand.instruction, problems=_clip(listing, budget // 3),
                      tests=_clip(cand.tests, budget // 2), per_req=f.per_req, runner_hint=f.target.test_hint)
    reply = f.llm.complete("test_writer", build, system=SYSTEM, avoid=_avoid(cand), tag=f"{cand.slug}:tests:fix{round_no}")
    cand.tests = testfile.salvage(extract_code(reply.text))


def harden(f, cand, gaps: list[str]) -> list[str]:
    """Ask for extra tests that cover the gaps; returns the names of the tests added."""
    listing = "\n".join(f"- {g}" for g in gaps)

    def build(budget):
        return render(prompt("harden"), instruction=cand.instruction, tests=_clip(cand.tests, budget // 2),
                      gaps=_clip(listing, budget // 4))
    reply = f.llm.complete("test_writer", build, system=SYSTEM, avoid=_avoid(cand), tag=f"{cand.slug}:harden:{sha256(listing)[:10]}")
    try:
        merged, added = testfile.merge_tests(cand.tests, testfile.salvage(extract_code(reply.text)))
    except SyntaxError as exc:
        f.events("harden-unparsable", slug=cand.slug, error=str(exc))
        return []
    cand.tests = merged
    return added


# -- judges ------------------------------------------------------------------

def diagnose(f, cand, failures: dict[str, str], patch: str) -> dict:
    listing = "\n".join(f"- {name}:\n{_clip(text, 250)}" for name, text in list(failures.items())[:12])

    def build(budget):
        return render(prompt("diagnose"), instruction=cand.instruction, patch=_clip(patch, budget // 3),
                      tests=_clip(cand.tests, budget // 3), failures=_clip(listing, budget // 5))
    data, reply = ask_json(f, "judge", build, tag=f"{cand.slug}:diagnose:{sha256(listing + patch)[:10]}")
    verdict = data.get("verdict") if isinstance(data, dict) else None
    return {"verdict": verdict if verdict in ("solution", "tests", "spec") else "solution",
            "explanation": str(data.get("explanation", "")) if isinstance(data, dict) else "",
            "fix": str(data.get("fix", "")) if isinstance(data, dict) else "", "model": reply.model}


def classify_survivors(f, cand, items: list[dict], evidence: str = "") -> dict[str, dict]:
    """A judge sorts what the tests miss into equivalent, unspecified and gap. It sees the
    specification, the reference patch and each variant's diff; `evidence` (for a second look)
    lists the tests written for earlier gap verdicts that the variant still passes."""
    listing = "\n\n".join(f"[{it['id']}] {it['description']}\n```diff\n{_clip(it['diff'], 350)}\n```" for it in items)
    extra = ("\nEvidence from the earlier hardening rounds. Tests were written for these gap verdicts, "
             f"and the variant still passes all of them:\n{evidence}\n" if evidence else "")

    def build(budget):
        return render(prompt("equivalence"), instruction=_clip(cand.instruction, budget // 4),
                      reference=_clip(cand.patch, budget // 3), mutants=_clip(listing, budget // 3), evidence=extra)
    tag = f"{cand.slug}:survivors:{sha256(listing + extra)[:10]}"
    data, reply = ask_json(f, "strength_judge", build, tag=tag)
    out = {}
    for item in (data.get("mutants", []) if isinstance(data, dict) else []):
        if isinstance(item, dict) and item.get("id") is not None:
            label = item.get("class") if item.get("class") in ("equivalent", "unspecified", "gap") else "unclassified"
            out[str(item["id"])] = {"class": label, "reason": str(item.get("reason", "")),
                                    "input": str(item.get("input", "")),
                                    "reference_result": str(item.get("reference_result", "") or ""),
                                    "variant_result": str(item.get("variant_result", "") or ""), "model": reply.model}
    return out


def has_examples(spec: dict) -> bool:
    return bool(str(spec.get("example") or "").strip()
                or any(str(r.get("example") or "").strip() for r in spec.get("requirements", [])))


def loophole(f, cand, ws) -> tuple[str, str] | None:
    """A variant of the reference that handles only the instruction's examples (it hard-codes
    their results) and leaves every other input alone. A feature test must fail on it.

    Returns (full variant patch against the base commit, diff from the reference), or None."""
    ws.reset()
    ws.apply(cand.patch, label=f"{cand.slug}-ref")
    files = files_builder(f, cand, ws, cand.patch)

    def build(budget):
        return render(prompt("loophole"), instruction=cand.instruction, files=files(budget))
    reply = f.llm.complete("ablator", build, system=SYSTEM, tag=f"{cand.slug}:loophole")
    cand.models["ablator"] = reply.model
    originals: dict = {}
    problems = apply_reply(f, ws, reply, originals)
    patch = ws.diff()
    if problems or syntax_problems(ws, patch) or patch == cand.patch:
        return None
    return patch, edit_diff(ws, originals)


def ablate(f, cand, ws, req: dict) -> tuple[str, str] | None:
    """A variant of the reference solution that leaves out one requirement.

    Returns (full variant patch against the base commit, diff from the reference), or None."""
    ws.reset()
    ws.apply(cand.patch, label=f"{cand.slug}-ref")
    files = files_builder(f, cand, ws, cand.patch)

    def build(budget):
        return render(prompt("ablate"), instruction=cand.instruction, files=files(budget),
                      rid=req["id"], rtext=req["text"])
    reply = f.llm.complete("ablator", build, system=SYSTEM, tag=f"{cand.slug}:ablate:{req['id']}")
    cand.models["ablator"] = reply.model
    originals: dict = {}
    problems = apply_reply(f, ws, reply, originals)
    patch = ws.diff()
    if problems or syntax_problems(ws, patch) or patch == cand.patch:
        return None
    return patch, edit_diff(ws, originals)

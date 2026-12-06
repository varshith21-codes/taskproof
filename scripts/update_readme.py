#!/usr/bin/env python3
"""Rewrite the results section of README.md from evidence/<target>/summary.json.

The section sits between the markers `<!-- results:start -->` and `<!-- results:end -->`.
Usage: python scripts/update_readme.py [evidence/click/summary.json] [README.md]
"""

import json
import re
import sys
from pathlib import Path

START, END = "<!-- results:start -->", "<!-- results:end -->"


def fmt(value):
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}" if value not in (0.0, 1.0) else f"{value:.1f}"
    return str(value)


def section(s: dict) -> str:
    harbor = s.get("harbor") or {}
    rows = s.get("accepted", [])
    lines = [START, "",
             f"Latest published run: {s.get('generated', '?')} UTC, {len(rows)} accepted and "
             f"{len(s.get('rejected', []))} rejected candidates, model mode `{s.get('model_mode')}`, "
             f"`{s.get('executor')}` executor, {int(s.get('seconds', 0)) // 60} minutes. "
             "Full details: [evidence/click/summary.md](evidence/click/summary.md).", "",
             "| Task | Behaviour axis | Requirements | Feature tests | Mutants killed (score) "
             "| Left-out requirements detected | Examples-only implementation | Second solution "
             "| Harbor nop | Harbor oracle |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        h = harbor.get(r["task_id"], {})
        loop = r.get("examples_only_reward")
        lines.append(f"| `{r['task_id']}` | {r['axis']} | {r['requirements']} | {r['fail_to_pass']} | "
                     f"{r['mutants']} ({fmt(r.get('mutation_score'))}) | {r['ablations_detected']} | "
                     f"{'n/a' if loop is None else 'reward ' + fmt(loop)} | "
                     f"{r.get('second_solution')} | {fmt(h.get('nop'))} | {fmt(h.get('oracle'))} |")
    if not harbor:
        lines += ["", "The official Harbor checks have not been run on this set yet."]
    rejected = s.get("rejected", [])
    if rejected:
        lines += ["", "Rejected candidates:", ""]
        for r in rejected:
            reason = "; ".join(r.get("reasons") or [])
            lines.append(f"- `{r['slug']}`: {reason[:220]}{'...' if len(reason) > 220 else ''}")
    lines += ["", END]
    return "\n".join(lines)


def main(argv):
    summary_path = Path(argv[1] if len(argv) > 1 else "evidence/click/summary.json")
    readme_path = Path(argv[2] if len(argv) > 2 else "README.md")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    text = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        raise SystemExit(f"{readme_path} has no {START} ... {END} section")
    new = pattern.sub(lambda m: section(summary), text, count=1)
    if new != text:
        with open(readme_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)
        print(f"updated the results section of {readme_path}")
    else:
        print("results section already up to date")


if __name__ == "__main__":
    main(sys.argv)

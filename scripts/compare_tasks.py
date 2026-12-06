#!/usr/bin/env python3
"""Compare two directories of task packages file by file.

Used after a replay: the packages a replayed run writes must be identical to the published
ones in tasks/<target>. Task packages contain no timestamps, so any difference means the
replay took a different path. Exit code 0 when identical, 1 otherwise.

Usage: python scripts/compare_tasks.py runs/click-replay/tasks tasks/click
"""

import difflib
import sys
from pathlib import Path


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def compare(left: Path, right: Path) -> list[str]:
    a, b = files(left), files(right)
    problems = [f"only in {left}: {name}" for name in sorted(set(a) - set(b))]
    problems += [f"only in {right}: {name}" for name in sorted(set(b) - set(a))]
    for name in sorted(set(a) & set(b)):
        if a[name] == b[name]:
            continue
        problems.append(f"differs: {name}")
        try:
            diff = difflib.unified_diff(b[name].decode("utf-8").splitlines(), a[name].decode("utf-8").splitlines(),
                                        f"{right.name}/{name}", f"{left.name}/{name}", lineterm="", n=1)
            problems += ["    " + line for line in list(diff)[:20]]
        except UnicodeDecodeError:
            pass
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip())
        return 2
    left, right = Path(argv[1]), Path(argv[2])
    for d in (left, right):
        if not d.is_dir():
            print(f"not a directory: {d}")
            return 1
    tasks = sorted(p.name for p in right.iterdir() if (p / "task.toml").exists())
    problems = compare(left, right)
    if problems:
        print(f"{len([p for p in problems if not p.startswith('    ')])} differences between {left} and {right}:")
        print("\n".join(problems))
        return 1
    print(f"identical: {len(tasks)} task packages ({', '.join(tasks)}), {len(files(right))} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

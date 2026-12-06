"""taskproof command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
from pathlib import Path

from taskproof.util import read_text, write_json


def project_root(given: str | None) -> Path:
    if given:
        return Path(given).resolve()
    here = Path.cwd().resolve()
    for path in [here, *here.parents]:
        if (path / "taskproof.toml").exists():
            return path
    raise SystemExit("taskproof.toml not found; run inside the project or pass --root")


def task_dirs(paths: list[str]) -> list[Path]:
    out = []
    for p in map(Path, paths):
        if (p / "task.toml").exists():
            out.append(p)
        else:
            out += sorted(d for d in p.iterdir() if (d / "task.toml").exists())
    return out


def cmd_run(args) -> int:
    from taskproof.pipeline import Factory
    factory = Factory(project_root(args.root), args.target, model_mode=args.models, executor=args.executor,
                      fixture=args.fixture, publish=not args.no_publish, run_name=args.run_name, quiet=args.quiet)
    summary = factory.run(args.tasks, max_minutes=args.max_minutes)
    print(f"\naccepted {len(summary['accepted'])} task(s), rejected {len(summary['rejected'])}")
    for row in summary["accepted"]:
        print(f"  {row['task_id']}: nop {row['nop']}, oracle {row['oracle']}, mutants killed {row['mutants']}, "
              f"left-out requirements detected {row['ablations_detected']}")
    print(f"run directory: {factory.run_dir}")
    if summary.get("published"):
        print(f"published: {factory.published_tasks} and {factory.published_evidence}")
    replay = summary.get("replay")
    if replay:
        print(f"replay: {replay['result']} ({replay['detail']})")
        if replay["result"] == "diverged":
            return 1
    wanted = args.tasks or int(factory.run_cfg["tasks"])
    return 0 if len(summary["accepted"]) >= wanted else 1


def cmd_baseline(args) -> int:
    from taskproof.pipeline import Factory
    factory = Factory(project_root(args.root), args.target, executor=args.executor, quiet=args.quiet,
                      run_name="baseline")
    factory.setup()
    b = factory.baseline
    print(f"{b['repeats']} runs, counts {b['counts']}, flaky {len(b['flaky'])}, "
          f"pre-existing failures {len(b['preexisting_failures'])}, seconds {b['seconds']}")
    return 0


def cmd_validate(args) -> int:
    from taskproof import package
    from taskproof.executor import make_executor
    from taskproof.repo import Repo
    from taskproof.target import Target
    from taskproof.validate import validate_package
    from taskproof.util import work_dir
    root = project_root(args.root)
    target = Target.load(args.target, root / "targets")
    repo = Repo(target, work_dir(root))
    repo.ensure()
    executor = make_executor(args.executor, repo, target, package.dockerfile(target, "taskproof-executor"))
    executor.prepare()
    results, failed = {}, 0
    for d in task_dirs(args.paths):
        res = validate_package(executor, d, args.repeats)
        results[d.name] = res
        failed += 0 if res["ok"] else 1
        print(f"{d.name}: nop {res['nop']['reward']}, oracle {[r['reward'] for r in res['oracle']]}"
              f"{', solution 2 ' + str(res['oracle_solution_2']['reward']) if res.get('oracle_solution_2') else ''}"
              f" -> {'OK' if res['ok'] else 'FAILED'}")
    if args.json:
        write_json(Path(args.json), results)
    return 1 if failed or not results else 0


def cmd_harbor(args) -> int:
    from taskproof.harbor import check_all
    from taskproof.report import add_harbor_results
    dirs = task_dirs(args.paths)
    evidence = Path(args.evidence) if args.evidence else None
    results = check_all(dirs, Path(args.jobs), evidence, args.harbor)
    if evidence:
        add_harbor_results(evidence.parent, results)
    for name, r in results.items():
        print(f"{name}: nop {r.get('nop')}, oracle {r.get('oracle')}, solution 2 {r.get('oracle_solution_2', '-')}, "
              f"lint exit {r.get('lint_exit')} -> {'OK' if r['ok'] else 'FAILED'}")
    return 0 if results and all(r["ok"] for r in results.values()) else 1


def cmd_models(args) -> int:
    from taskproof.llm import LLM, PROVIDERS
    root = project_root(args.root)
    cfg = tomllib.loads(read_text(root / "taskproof.toml"))
    llm = LLM(cfg["llm"], root / "cache" / args.target, mode="live")
    keys = [k for _, k in PROVIDERS.values() if k and os.environ.get(k)]
    print("API keys found:", ", ".join(keys) or "none (dry runs and --models replay still work)")
    if keys:
        found = llm.discover()
        print("models listed per provider:", found["listed"])
        if found["removed"]:
            print("not available to these keys, skipped:", ", ".join(found["removed"]))
        for role, picks in found["added"].items():
            print(f"added from Gemini's model list for {role}: {', '.join(picks)}")
    for role, chain in llm.describe().items():
        print(f"  {role:12s} {' -> '.join(chain) or '(no model with a key)'}")
    if args.provider:
        key_env = PROVIDERS.get(args.provider, (None, None))[1]
        if key_env and not os.environ.get(key_env):
            print(f"{args.provider}: {key_env} is not set, so its catalog cannot be listed")
        else:
            try:
                for item in llm.catalog(args.provider):
                    print(f"  {args.provider}:{item['id']}  ({item.get('tier') or 'no tier'})")
            except Exception as exc:  # listing is informational
                print(f"{args.provider}: could not list models: {type(exc).__name__}: {str(exc)[:200]}")
    if args.ping:
        seen = set()
        for chain in llm.describe().values():
            for spec in chain:
                if spec in seen:
                    continue
                seen.add(spec)
                try:
                    # Reasoning models spend output tokens before answering, so allow a few thousand.
                    text, usage = llm._post(spec, None, "Reply with the single word: ok", 0.0, 4096,
                                            llm.limits(spec).get("extra", {}))
                    print(f"  {spec}: {text.strip()[:40]!r}")
                except Exception as exc:  # report every failure and keep going
                    print(f"  {spec}: FAILED {type(exc).__name__}: {str(exc)[:160]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="taskproof", description="Generate validated Harbor feature tasks from a repository.")
    parser.add_argument("--root", help="project directory (default: the nearest directory with taskproof.toml)")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, executor=True):
        p.add_argument("--target", default="click", help="target adapter in targets/ (default: click)")
        if executor:
            p.add_argument("--executor", default="auto", choices=["auto", "docker", "local"],
                           help="where tests run: docker (isolated, as Harbor does) or local (git worktree + venv)")
        p.add_argument("--quiet", action="store_true")

    p = sub.add_parser("run", help="generate, validate and package tasks")
    common(p)
    p.add_argument("--tasks", type=int, help="accepted tasks to produce (default from taskproof.toml)")
    p.add_argument("--models", default="auto", choices=["auto", "replay", "live"],
                   help="auto: cached replies first, then live calls; replay: cache only (no API keys); live: no cache reads")
    p.add_argument("--fixture", type=Path, help="serve scripted model replies from this directory (dry run)")
    p.add_argument("--no-publish", action="store_true",
                   help="keep results in runs/ only; by default a complete run replaces tasks/<target> and evidence/<target>")
    p.add_argument("--run-name", help="name for runs/<target>-<name> (default: a timestamp)")
    p.add_argument("--max-minutes", type=float, help="start no new candidate after this many minutes")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("baseline", help="clone the target and run its test suite on the base commit")
    common(p)
    p.set_defaults(func=cmd_baseline)

    p = sub.add_parser("validate", help="replay nop and oracle checks on packaged tasks without Harbor")
    common(p)
    p.add_argument("paths", nargs="+", help="task directories, or directories that contain tasks")
    p.add_argument("--repeats", type=int, default=3, help="oracle runs per task")
    p.add_argument("--json", help="write results to this file")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("harbor", help="run the official Harbor nop/oracle checks (needs Docker and harbor 0.25.x)")
    p.add_argument("paths", nargs="+")
    p.add_argument("--jobs", default="jobs", help="Harbor output directory")
    p.add_argument("--evidence", help="merge results into this JSON file, e.g. evidence/click/harbor.json")
    p.add_argument("--harbor", default="harbor", help="harbor executable")
    p.set_defaults(func=cmd_harbor)

    p = sub.add_parser("models", help="show configured models and which API keys are set")
    common(p, executor=False)
    p.add_argument("--provider", help="list the models a provider offers (needs its key)")
    p.add_argument("--ping", action="store_true", help="send a one-word request to every configured model")
    p.set_defaults(func=cmd_models)

    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())

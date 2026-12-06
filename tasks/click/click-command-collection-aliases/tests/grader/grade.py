#!/usr/bin/env python3
"""Hidden-test grader shipped inside every taskproof task. Standard library only.

1. Reset the repository's own tests and pytest configuration to the base commit
   and delete untracked pytest configuration files, so an agent cannot weaken them.
2. Copy the hidden feature tests into the repository.
3. Run pytest; a small plugin records every test outcome by node id.
4. Score: 0.0 if any pass_to_pass test did not pass, otherwise the share of
   fail_to_pass tests that passed. The reward goes to reward.txt.

Environment (defaults are Harbor's paths):
  TP_APP_DIR=/app  TP_TESTS_DIR=/tests  TP_LOGS_DIR=/logs/verifier
  TP_PYTHON            interpreter that runs pytest (default: this one)
  TP_MODE              full (default) | feature (hidden tests only)
                       | collect / collect-hidden (record outcomes, no score)
  TP_EXTRA_PYTHONPATH  prepended to PYTHONPATH (used by Docker-free validation)
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

APP = Path(os.environ.get("TP_APP_DIR", "/app"))
TESTS = Path(os.environ.get("TP_TESTS_DIR", "/tests"))
LOGS = Path(os.environ.get("TP_LOGS_DIR", "/logs/verifier"))
PYTHON = os.environ.get("TP_PYTHON") or sys.executable
MODE = os.environ.get("TP_MODE", "full")
GRADER_DIR = Path(__file__).resolve().parent
STRAY = {"conftest.py", "pytest.ini", "tox.ini", "setup.cfg", "sitecustomize.py", "usercustomize.py"}


class GradeError(RuntimeError):
    pass


def log(message):
    print(f"[grade] {message}", flush=True)


def git(*args):
    return subprocess.run(["git", "-C", str(APP), *args], capture_output=True, text=True)


def restore(cfg):
    base = cfg["base_commit"]
    if git("cat-file", "-e", base + "^{commit}").returncode != 0:
        raise GradeError("the base commit is missing from the repository")
    conftests = [p for p in git("ls-files", "--", "*conftest.py").stdout.splitlines() if p]
    for path in list(cfg["restore_paths"]) + conftests:
        proc = git("checkout", base, "--", path)
        if proc.returncode != 0:
            raise GradeError(f"cannot restore {path}: {proc.stderr.strip()}")
    for path in cfg["restore_paths"]:
        git("clean", "-fdqx", "--", path)
    for rel in git("ls-files", "--others", "-z").stdout.split("\0"):
        if rel and rel.rsplit("/", 1)[-1] in STRAY:
            (APP / rel).unlink()
            log(f"removed untracked {rel}")


def install_hidden(cfg):
    dest = APP / cfg["hidden_test_dir"]
    dest.mkdir(parents=True, exist_ok=True)
    for name in cfg["hidden_tests"]:
        shutil.copyfile(TESTS / name, dest / name)


def run_pytest(cfg):
    report = LOGS / "outcomes.json"
    if report.exists():
        report.unlink()
    env = dict(os.environ)
    env.pop("PYTEST_ADDOPTS", None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    # A fixed hash seed makes set ordering, and so failure messages, the same on every run.
    env["PYTHONHASHSEED"] = "0"
    env["TP_REPORT_PATH"] = str(report)
    extra = [p for p in os.environ.get("TP_EXTRA_PYTHONPATH", "").split(os.pathsep) if p]
    env["PYTHONPATH"] = os.pathsep.join(extra + [str(GRADER_DIR)])
    if MODE in ("feature", "collect-hidden"):
        targets = [f"{cfg['hidden_test_dir']}/{name}" for name in cfg["hidden_tests"]]
    else:
        targets = [cfg["test_dir"]]
    cmd = [PYTHON, "-m", "pytest", "-c", str(APP / cfg["pytest_config"]), "--rootdir", str(APP),
           "-p", "tp_pytest_report", "-p", "no:cacheprovider", "-q", "--tb=short", *targets]
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(APP), env=env, capture_output=True, text=True,
                              timeout=cfg.get("timeout_sec", 900))
        output, code = proc.stdout + proc.stderr, proc.returncode
    except subprocess.TimeoutExpired:
        output, code = f"pytest timed out after {cfg.get('timeout_sec', 900)}s", -1
    (LOGS / "pytest.log").write_text(output, encoding="utf-8")
    data = {"outcomes": {}, "failures": {}}
    if report.exists():
        data = json.loads(report.read_text(encoding="utf-8"))
    data["failures"] = {n: normalize(t) for n, t in data.get("failures", {}).items()}
    return data, code, round(time.time() - started, 2)


def normalize(text):
    """Make failure text the same across runs and machines: repository path, object
    addresses and pytest's numbered temporary directories."""
    for path in {str(APP), str(APP).replace("\\", "/")}:
        text = text.replace(path, "/app")
    # Windows tracebacks write repository paths with backslashes.
    text = re.sub(r"\b((?:src|tests)(?:\\[\w.-]+)+)", lambda m: m.group(1).replace("\\", "/"), text)
    text = re.sub(r"/app\\[\w.\\-]+", lambda m: m.group(0).replace("\\", "/"), text)
    text = re.sub(r"0x[0-9a-fA-F]{6,}", "0x?", text)
    return re.sub(r"pytest-of-[^/\\\s]+[/\\]pytest-\d+", "pytest-of-user/pytest-N", text)


def load_list(name):
    path = TESTS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def score(outcomes):
    f2p = load_list("fail_to_pass.json")
    p2p = load_list("pass_to_pass.json") if MODE == "full" else []
    # A regression test that is skipped (a platform-specific skip) is not a failure;
    # one that fails, errors or is missing from the run is.
    p2p_failed = [n for n in p2p if outcomes.get(n, "missing") not in ("passed", "skipped")]
    f2p_passed = [n for n in f2p if outcomes.get(n) == "passed"]
    if p2p_failed or not f2p:
        reward = 0.0
    else:
        reward = len(f2p_passed) / len(f2p)
    return {
        "reward": round(reward, 4),
        "fail_to_pass": {"total": len(f2p), "passed": len(f2p_passed),
                         "failing": [n for n in f2p if n not in set(f2p_passed)]},
        "pass_to_pass": {"total": len(p2p), "failed": len(p2p_failed), "failing": p2p_failed[:200]},
    }


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    result = {"mode": MODE, "reward": 0.0, "error": None}
    try:
        cfg = json.loads((TESTS / "config.json").read_text(encoding="utf-8"))
        restore(cfg)
        install_hidden(cfg)
        data, code, seconds = run_pytest(cfg)
        result.update(pytest_exit=code, seconds=seconds)
        outcomes = data.get("outcomes", {})
        if MODE.startswith("collect"):
            result.update(outcomes=outcomes, failures=data.get("failures", {}))
        else:
            result.update(score(outcomes))
            listed = set(result["fail_to_pass"]["failing"]) | set(result["pass_to_pass"]["failing"])
            result["failures"] = {n: t for n, t in data.get("failures", {}).items() if n in listed}
            result["outcomes"] = {n: outcomes.get(n, "missing") for n in load_list("fail_to_pass.json")}
    except Exception as exc:  # anything that stops grading scores 0, with the reason recorded
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["reward"] = 0.0
    (LOGS / "grading.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (LOGS / "reward.txt").write_text(f"{result['reward']}\n", encoding="utf-8")
    if not MODE.startswith("collect"):
        f2p, p2p = result.get("fail_to_pass", {}), result.get("pass_to_pass", {})
        log(f"fail_to_pass {f2p.get('passed', 0)}/{f2p.get('total', 0)} passed; "
            f"pass_to_pass {p2p.get('failed', 0)} failed of {p2p.get('total', 0)}")
    if result["error"]:
        log(f"error: {result['error']}")
    log(f"reward {result['reward']}")


if __name__ == "__main__":
    main()

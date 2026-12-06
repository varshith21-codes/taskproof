"""pytest plugin that records each test's outcome by node id. grade.py loads it with -p."""

import json
import os

_outcomes = {}
_failures = {}


def _record(nodeid, outcome, report=None):
    _outcomes[nodeid] = outcome
    if report is not None and outcome in ("failed", "error", "collection-error"):
        text = getattr(report, "longreprtext", "") or str(report.longrepr)
        _failures[nodeid] = text[-4000:]


def pytest_runtest_logreport(report):
    if report.when == "call":
        if hasattr(report, "wasxfail"):
            _record(report.nodeid, "xfailed" if report.skipped else "xpassed")
        else:
            _record(report.nodeid, report.outcome, report)
    elif report.failed:
        _record(report.nodeid, "error", report)
    elif report.skipped and report.nodeid not in _outcomes:
        _record(report.nodeid, "skipped")


def pytest_collectreport(report):
    if report.failed:
        _record(report.nodeid or "<session>", "collection-error", report)


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("TP_REPORT_PATH")
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"exitstatus": int(exitstatus), "outcomes": _outcomes, "failures": _failures}, fh)

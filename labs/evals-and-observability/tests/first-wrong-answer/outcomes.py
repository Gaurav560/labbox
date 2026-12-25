"""A small pytest plugin: writes what every test of the learner did into the file that OUTCOMES names, one row each:
[test, what stands in the brackets behind its name, "passed", "failed" or "skipped", the first line of the error]."""
import json
import os

ROWS = []


def pytest_runtest_logreport(report):
    if report.when != "call" and report.outcome == "passed":
        return
    outcome, crash = report.outcome, getattr(report.longrepr, "reprcrash", None)
    if hasattr(report, "wasxfail"):  # a known failure, marked as such: it was caught when its assertion failed
        outcome = "failed" if report.outcome == "skipped" else "passed"
    elif "[XPASS(strict)]" in str(report.longrepr):
        outcome = "passed"
    test, _, case = report.nodeid.rsplit("::", 1)[-1].partition("[") if "[" not in report.nodeid else _split(report.nodeid)
    ROWS.append([test, case.rstrip("]"), outcome, (crash.message if crash else str(report.longrepr or "")).split("\n")[0][:200]])


def _split(nodeid):
    """The name of the test and its case. The case may hold any text, also "::" and "["."""
    before, _, case = nodeid.partition("[")
    return before.rsplit("::", 1)[-1], "[", case


def pytest_sessionfinish():
    with open(os.environ["OUTCOMES"], "w") as f:
        json.dump(ROWS, f)

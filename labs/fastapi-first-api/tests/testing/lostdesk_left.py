"""A small pytest plugin for the checks of chapter 15: after the last test, it notes how many overrides are still in the app."""
import json
import os
import sys


def pytest_sessionfinish(session, exitstatus):
    app = getattr(sys.modules.get("main"), "app", None)
    with open(os.environ["LOSTDESK_LEFT"], "w") as f:
        json.dump(len(getattr(app, "dependency_overrides", {})), f)

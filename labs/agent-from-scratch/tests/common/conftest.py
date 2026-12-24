"""Every check runs inside a temporary copy of the chapter's folder, with the learner's modules importable, a fake
model server (scripted per check, no network, no cost) and fresh records, notes and trace for each test."""
import contextlib
import importlib
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the checks' own helpers, never the workspace copy
import r  # noqa: E402
from fake_openai import FakeOpenAI, Reply  # noqa: E402

FAKE = r.FAKE = FakeOpenAI()
os.environ["OPENAI_BASE_URL"] = FAKE.base_url
os.environ["OPENAI_API_KEY"] = "check-key"
os.environ["GEARLOG_TRACE"] = os.path.join(os.getcwd(), "trace.jsonl")


@pytest.fixture
def fake(request):
    """The fake model, reset; each check sets fake.script to decide its replies. The learner's files (FILES in the test module)
    are loaded before that: a try-out line at the bottom of one runs now, and whatever it sent or wrote is forgotten."""
    for name in request.module.FILES:
        with contextlib.suppress(Exception, SystemExit):  # an error in it comes again when the check loads the file
            importlib.import_module(name)
    FAKE.reset()
    for d in ("state", "memory"):
        shutil.rmtree(d, ignore_errors=True)
    if os.path.exists(os.environ["GEARLOG_TRACE"]):
        os.remove(os.environ["GEARLOG_TRACE"])
    return FAKE


def scripted(*replies):
    """A script that gives these replies in order, then a plain answer."""
    queue = list(replies)
    return lambda body: queue.pop(0) if queue else Reply("(done)")

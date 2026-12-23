"""Every check runs inside a temporary copy of the chapter's folder, with the learner's modules importable, a fake
model server (scripted per check, no network, no cost) and fresh records, notes and trace for each test."""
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
def fake():
    """The fake model, reset; each check sets fake.script to decide its replies."""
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

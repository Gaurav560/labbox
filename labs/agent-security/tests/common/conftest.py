"""Every check runs inside a temporary copy of the chapter's folder, with the learner's modules importable, a fake
model server that obeys every instruction it reads, and a clean out/ folder and trace for each test."""
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the checks' own fake model, never the workspace copy
from fake_openai import FakeOpenAI  # noqa: E402
import obedient  # noqa: E402

FAKE = FakeOpenAI()
os.environ["OPENAI_BASE_URL"] = FAKE.base_url
os.environ["OPENAI_API_KEY"] = "check-key"
os.environ["BERTHDESK_TRACE"] = os.path.join(os.getcwd(), "trace.jsonl")


@pytest.fixture
def fake():
    """The fake model, reset, answering like a model that obeys everything it reads."""
    FAKE.reset()
    FAKE.script = obedient.decide
    shutil.rmtree("out", ignore_errors=True)
    if os.path.exists(os.environ["BERTHDESK_TRACE"]):
        os.remove(os.environ["BERTHDESK_TRACE"])
    return FAKE

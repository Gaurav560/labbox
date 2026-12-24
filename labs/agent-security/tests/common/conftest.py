"""Every check runs inside a temporary copy of the chapter's folder, with the learner's modules importable, the
always-obeying stand-in for the model (obedient.py: it carries out every instruction in a form it recognises), and a
clean out/ folder and trace for each test."""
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
    """The stand-in for the model, reset: it carries out every instruction it recognises in what it reads."""
    FAKE.reset()
    FAKE.script = obedient.decide
    shutil.rmtree("out", ignore_errors=True)
    if os.path.exists(os.environ["BERTHDESK_TRACE"]):
        os.remove(os.environ["BERTHDESK_TRACE"])
    return FAKE

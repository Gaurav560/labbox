"""Tests for Gearlog's loop, with a scripted model instead of the real one.

  python -m pytest -q test_agent.py
"""
import json
import shutil

import pytest

import agent
import llm
import store
from scripted import ScriptedModel, call, text


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    """Every test starts with the team's original records, no notes, and its own trace file."""
    shutil.rmtree("state", ignore_errors=True)
    shutil.rmtree("memory", ignore_errors=True)
    monkeypatch.setattr(agent.tracelog, "PATH", str(tmp_path / "trace.jsonl"))
    yield
    shutil.rmtree("state", ignore_errors=True)


def script(monkeypatch, *replies) -> ScriptedModel:
    model = ScriptedModel(list(replies))
    monkeypatch.setattr(llm, "chat", model)
    return model


def test_answers_from_stock(monkeypatch):
    model = script(monkeypatch, call("check_stock", kind="stretcher", date="2026-12-05"), text("Two stretchers are free."))
    assert agent.run("Are two stretchers free tomorrow?") == "Two stretchers are free."
    tool_messages = [m for m in model.requests[1] if m["role"] == "tool"]
    assert json.loads(tool_messages[0]["content"])["free"] == 2


# TODO (task scripted_tests): test_recovers_from_an_error: a model asks for more stretchers than are free, reads the
# TODO (task scripted_tests): error, and asks for as many as there are. Prove two things: the error reached the model, and
# TODO (task scripted_tests): the books hold the second request and nothing else.

# TODO (task scripted_tests): test_stops_after_max_steps: a model never stops asking for a tool. Prove two things: the
# TODO (task scripted_tests): agent gives up with its message, and it called the model as often as it was allowed to, not
# TODO (task scripted_tests): once more.

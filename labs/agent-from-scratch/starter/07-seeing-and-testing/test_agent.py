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


# TODO (task scripted_tests): test_recovers_from_an_error: the script asks reserve_gear for 5 stretchers on 2026-12-05
# TODO (task scripted_tests): (only 2 are free), then for 2, then answers. Run with confirm=lambda name, args: True.
# TODO (task scripted_tests): Assert the first reserve's result reached the model as an error, and that the books now
# TODO (task scripted_tests): hold exactly 2 new stretcher reservations on 2026-12-05 (store.reservations()).

# TODO (task scripted_tests): test_stops_after_max_steps: a script that only ever calls check_stock (ten times); run
# TODO (task scripted_tests): with max_steps=3. Assert the answer starts with "Stopped after 3 steps" and the model was
# TODO (task scripted_tests): called exactly 3 times (len(model.requests)).

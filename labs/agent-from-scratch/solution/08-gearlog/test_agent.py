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


def test_recovers_from_an_error(monkeypatch):
    before = len(store.reservations())
    model = script(monkeypatch,
                   call("reserve_gear", kind="stretcher", count=5, date="2026-12-05", mission="Hampta sweep"),
                   call("reserve_gear", kind="stretcher", count=2, date="2026-12-05", mission="Hampta sweep"),
                   text("Reserved the two free stretchers."))
    agent.run("Reserve 5 stretchers for tomorrow's Hampta sweep.", confirm=lambda name, args: True)
    first_result = [m for m in model.requests[1] if m["role"] == "tool"][0]["content"]
    assert "error" in json.loads(first_result)
    new = store.reservations()[before:]
    assert [r["date"] for r in new] == ["2026-12-05", "2026-12-05"]
    assert all(r["gear_id"].startswith("STR-") for r in new)


def test_stops_after_max_steps(monkeypatch):
    model = script(monkeypatch, *[call("check_stock", kind="rope", date="2026-12-05")] * 10)
    answer = agent.run("Count the ropes, forever.", max_steps=3)
    assert answer.startswith("Stopped after 3 steps")
    assert len(model.requests) == 3

"""Tests for the desk graph. Run them with:  python -m pytest -v"""
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from desk import build_graph


def fake_llm():
    """A chat model that answers from a list, with no network and no cost."""
    return GenericFakeChatModel(messages=iter([AIMessage("We have your complaint and will reply soon.")] * 5))


def test_small_repair_is_scheduled():  # a worked example
    state = build_graph(fake_llm()).invoke({"text": "Pipe leaking near the gate", "estimate": 1200})
    assert state["team"] == "repair crew"
    assert state["reply"] == "We have your complaint and will reply soon."


def test_dirty_water_goes_to_health():
    # TODO (task test_routes): run the whole desk on a complaint about dirty water, with the fake model. Then assert what
    #   must be true at the end, so that this test fails when any other team gets the complaint.
    pass


def test_big_repair_waits_for_engineer():
    # TODO (task test_interrupts): hand in a repair of Rs 65,000 and refuse it with the note "no budget". Assert that the
    #   run stopped with a question that shows the estimate, that the status then holds her reason, and that the
    #   citizen got no reply. A run that pauses needs two things more than the test above: the example in the lesson
    #   has them.
    pass

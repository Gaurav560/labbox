"""The tanker desk: the first tanker for a house leaves at once, every further one only with the engineer's yes."""
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt


class Chat(TypedDict, total=False):
    text: str
    house: str  # stays in the state of this chat, so the next message need not name it
    reply: str


def tankers_so_far(store, house: str) -> int:
    """How many tankers this house has had, whichever chat asked for them."""
    item = store.get(("tankers",), house)
    return item.value["sent"] if item else 0


def read_message(state: Chat, runtime: Runtime) -> Command[Literal["send", "ask_engineer", "__end__"]]:
    house = state.get("house")
    if not house:
        return Command(goto=END, update={"reply": "Which house is it for?"})
    if tankers_so_far(runtime.store, house) == 0:
        return Command(goto="send")
    # This reply is saved before the next node stops the run, so the citizen reads it while the engineer thinks.
    return Command(goto="ask_engineer", update={"reply": f"I am asking the engineer about {house}."})


def ask_engineer(state: Chat, runtime: Runtime) -> Command[Literal["send", "__end__"]]:
    house = state["house"]
    answer = interrupt({"house": house, "tankers": tankers_so_far(runtime.store, house)})
    if answer["approve"]:
        return Command(goto="send")
    return Command(goto=END, update={"reply": f"No further tanker for {house}."})


def send(state: Chat, runtime: Runtime) -> dict:
    house = state["house"]
    # Counted anew: another chat may have got its yes while this question was waiting.
    runtime.store.put(("tankers",), house, {"sent": tankers_so_far(runtime.store, house) + 1})
    return {"reply": f"A tanker is on its way to {house}."}


def build_graph(checkpointer, store):
    graph = StateGraph(Chat)
    graph.add_node("read_message", read_message)
    graph.add_node("ask_engineer", ask_engineer)
    graph.add_node("send", send)
    graph.add_edge(START, "read_message")
    graph.add_edge("send", END)
    return graph.compile(checkpointer=checkpointer, store=store)

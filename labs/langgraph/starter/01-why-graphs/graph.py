"""Harsh's first graph: a complaint goes in, is classified, and gets a first reply."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from rules import HOURS, SEVERITY, kind_of


class Ticket(TypedDict, total=False):
    text: str
    kind: str
    reply: str


def classify(state: Ticket) -> dict:
    return {"kind": kind_of(state["text"])}


def write_reply(state: Ticket) -> dict:
    hours = HOURS[SEVERITY[state["kind"]]]
    return {"reply": f"Complaint received ({state['kind'].replace('_', ' ')}). We will respond within {hours} hours."}


def build_graph():
    graph = StateGraph(Ticket)
    # TODO (task first_graph): a complaint should pass through classify, then write_reply, and stop. Give the graph
    #   these two nodes and the path through them, and return a graph that can run.
    return graph


def steps(text: str) -> list[str]:
    """The names of the nodes that ran, in order, read from the graph's stream of updates."""
    # TODO (task trace_steps): watch build_graph() work on this text, and return the names of its nodes in the order
    #   they ran. Read the names from the run, do not write them here.
    return []

"""Big repairs wait for the executive engineer: the graph pauses, and resumes with her decision."""
import sqlite3
from typing import TypedDict

from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

APPROVAL_OVER = 50_000
BRIEF = ("Write a brief for the executive engineer of the Ujjwal Nagar Water Board, who must approve or refuse a "
         "repair. Two sentences: what the work is and where, and why it is needed now. Plain words, no greeting.")


class Repair(TypedDict, total=False):
    job: str
    work: str
    street: str
    estimate: int
    brief: str
    approved: bool
    note: str
    status: str


def model():
    """The chat model, built when a node runs (so the checks can point it at their fake server)."""
    return init_chat_model("openai:ai-chat", temperature=0)


def needs_approval(state: Repair) -> str:
    return "write_brief" if state["estimate"] > APPROVAL_OVER else "schedule"


def write_brief(state: Repair) -> dict:
    facts = f"Work: {state['work']}\nStreet: {state['street']}\nEstimate: Rs {state['estimate']:,}"
    return {"brief": model().invoke([SystemMessage(BRIEF), HumanMessage(facts)]).content}


def approval(state: Repair) -> dict:
    print("  (the approval node starts)", flush=True)
    decision = interrupt({"job": state["job"], "estimate": state["estimate"], "brief": state["brief"],
                          "question": "Approve this repair?"})
    return {"approved": decision["approve"], "note": decision.get("note", "")}


def after_approval(state: Repair) -> str:
    return "schedule" if state["approved"] else "refuse"


def schedule(state: Repair) -> dict:
    return {"status": "scheduled" + (f" ({state['note']})" if state.get("note") else "")}


def refuse(state: Repair) -> dict:
    return {"status": f"refused: {state['note']}"}


def build_graph(checkpointer):
    graph = StateGraph(Repair)
    for name, node in [("write_brief", write_brief), ("approval", approval), ("schedule", schedule), ("refuse", refuse)]:
        graph.add_node(name, node)
    graph.add_conditional_edges(START, needs_approval, ["write_brief", "schedule"])
    graph.add_edge("write_brief", "approval")
    graph.add_conditional_edges("approval", after_approval, ["schedule", "refuse"])
    graph.add_edge("schedule", END)
    graph.add_edge("refuse", END)
    return graph.compile(checkpointer=checkpointer)


def decide(app, job: str, approve: bool, note: str = "") -> dict:
    """The engineer's answer: resume the paused job with it."""
    return app.invoke(Command(resume={"approve": approve, "note": note}), {"configurable": {"thread_id": job}})


def open_saver(path: str = "repairs.db") -> SqliteSaver:
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))

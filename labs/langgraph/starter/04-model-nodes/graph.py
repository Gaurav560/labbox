"""A model in a node: the complaint is read by a model, and the first reply written by one."""
from typing import Literal, TypedDict

from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

SEVERITY = {"dirty_water": "urgent", "no_water": "high", "leak": "high", "billing": "normal", "other": "normal"}
HOURS = {"urgent": 4, "high": 24, "normal": 72}  # promised response time
TRIAGE = ("You triage complaints for the Ujjwal Nagar Water Board: say what a complaint is about, and where. "
          "dirty_water means any problem with the colour, the smell or the taste of the water.")
REPLY = ("You are Harsh, the complaint desk of the Ujjwal Nagar Water Board. Write a short, kind first reply to the "
         "citizen: two sentences at most. Promise only the response time you are given, nothing else.")


class Triage(BaseModel):
    """What the complaint is about, and where."""
    kind: Literal["dirty_water", "no_water", "leak", "billing", "other"]
    street: str = Field(description="the street or area named in the complaint, or an empty string")


class Ticket(TypedDict, total=False):
    text: str
    kind: str
    severity: str
    street: str
    reply: str


def model():
    return init_chat_model("openai:ai-chat", temperature=0)


def triage(state: Ticket) -> dict:
    # TODO (task triage_node): let the model read the complaint, with TRIAGE as its instruction and Triage as the shape
    #   of its answer. Return the kind and the street it found, and the severity that the board's table has for this kind.
    return {"kind": "other", "severity": "normal", "street": ""}


def draft_reply(state: Ticket) -> dict:
    facts = (f"Complaint: {state['text']}\nKind: {state['kind']}\nStreet: {state['street'] or 'not given'}\n"
             f"Response time: within {HOURS[state['severity']]} hours")
    # TODO (task reply_node): let the model write the reply from these facts, with REPLY as its instruction, and return
    #   its text as "reply".
    return {"reply": ""}


def build_graph():
    graph = StateGraph(Ticket)
    graph.add_node("triage", triage)
    graph.add_node("draft_reply", draft_reply)
    graph.add_edge(START, "triage")
    graph.add_edge("triage", "draft_reply")
    graph.add_edge("draft_reply", END)
    return graph.compile()

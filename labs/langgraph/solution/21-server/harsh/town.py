"""A greeting desk for several towns: one graph, and every town brings its own settings."""
from typing import TypedDict

from langchain.chat_models import init_chat_model
from langchain.messages import SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.runtime import Runtime

RULES = """You greet citizens who write to the water board of {name}.
Answer in {language}, in one short sentence without dashes. Ask for their street. Promise nothing."""


class Town(TypedDict):
    name: str
    language: str


def greet(state: MessagesState, runtime: Runtime[Town]) -> dict:
    model = init_chat_model("openai:ai-chat", temperature=0)
    return {"messages": [model.invoke([SystemMessage(RULES.format(**runtime.context))] + state["messages"])]}


builder = StateGraph(MessagesState, context_schema=Town)
builder.add_node("greet", greet)
builder.add_edge(START, "greet")
builder.add_edge("greet", END)
graph = builder.compile()

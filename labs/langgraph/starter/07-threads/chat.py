"""Harsh on WhatsApp: one thread per phone number, remembered by a checkpointer."""
import sqlite3

from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, MessagesState, StateGraph

SYSTEM = ("You are Harsh, the complaint desk of the Ujjwal Nagar Water Board, answering on WhatsApp. Reply in at most "
          "two short sentences. Use what the citizen told you earlier in this chat. Never promise a time: say a crew "
          "will be assigned and an SMS will follow. Write plain text without dashes.")


def model():
    """The chat model, built when a node runs (so the checks can point it at their fake server)."""
    return init_chat_model("openai:ai-chat", temperature=0)


def respond(state: MessagesState) -> dict:
    return {"messages": [model().invoke([SystemMessage(SYSTEM)] + state["messages"])]}


def build_graph(checkpointer=None):
    graph = StateGraph(MessagesState)
    graph.add_node("respond", respond)
    graph.add_edge(START, "respond")
    graph.add_edge("respond", END)
    # TODO (task thread_memory): the graph gets a checkpointer here, but nothing uses it yet. Compile the graph with it.
    return graph.compile()


def ask(app, phone: str, text: str) -> str:
    """Send one WhatsApp message from this phone number, and return Harsh's answer."""
    # TODO (task thread_memory): say which thread this message belongs to, so that every phone number has its own
    #   remembered conversation. The phone number is the id of the thread.
    result = app.invoke({"messages": [HumanMessage(text)]})
    return result["messages"][-1].content


def open_saver(path: str) -> SqliteSaver:
    """A checkpointer that keeps every thread in a SQLite file, so chats survive a restart."""
    # TODO (task sqlite_saver): return a saver that keeps its checkpoints in the file at this path and stays open.
    return None

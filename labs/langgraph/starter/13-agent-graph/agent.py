"""Harsh as an agent: a model that may call the ticket tools, in a loop you build yourself."""
from langchain.chat_models import init_chat_model
from langchain.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from tickets import TOOLS

SYSTEM = ("You are Harsh, the complaint desk of the Ujjwal Nagar Water Board, answering on WhatsApp. Answer questions "
          "about complaints only from the ticket tools; never guess a status or a time. If you need the citizen's phone "
          "number, ask for it. Reply in at most three short sentences, in plain text, with commas instead of long dashes.")


def model():
    """The chat model, built when a node runs (so the checks can point it at their fake server)."""
    return init_chat_model("openai:ai-chat", temperature=0)


def agent(state: MessagesState) -> dict:
    """One model call: it answers, or asks for tools."""
    # TODO (task agent_node): the model does not know that the ticket tools exist. Tell it about them in every
    #   call, so that it can ask for find_tickets and ticket_status.
    response = model().invoke([SystemMessage(SYSTEM)] + state["messages"])
    return {"messages": [response]}


def should_continue(state: MessagesState) -> str:
    """After the model: run the tools it asked for, or stop if it answered."""
    # TODO (task tool_loop): first part. The last message is either a request for tools or an answer: return
    #   "tools" or END.
    return END


def build_graph():
    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "agent")
    # TODO (task tool_loop): second part. Replace this edge. After "agent", should_continue chooses the way. The
    #   results of "tools" go back to "agent".
    graph.add_edge("agent", END)
    return graph.compile(checkpointer=InMemorySaver())

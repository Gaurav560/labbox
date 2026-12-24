"""A tool that is offered only when it makes sense, and a field of our own in the agent's state. Run with  python bus_ticket.py"""
from typing import NotRequired

from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import wrap_model_call
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

PROMPT = "You sell seats on the bus from Pimpalgaon to the Lasalgaon market. Answer in one short sentence."
SOLD = {"T-30": "14:20"}  # ticket -> bus. T-30 belongs to somebody else


class BusState(AgentState):
    """What the agent keeps during a conversation: the messages, and this traveller's ticket."""
    ticket: NotRequired[str | None]


@tool
def book_seat(bus: str, runtime: ToolRuntime) -> Command:
    """Books a seat for the traveller who is asking. bus is the time at which it leaves, like 14:20."""
    ticket = f"T-{30 + len(SOLD)}"
    SOLD[ticket] = bus
    answer = ToolMessage(f"Booked: ticket {ticket}, the {bus} bus.", tool_call_id=runtime.tool_call_id)
    return Command(update={"ticket": ticket, "messages": [answer]})


@tool
def cancel_seat(runtime: ToolRuntime) -> Command:
    """Cancels the seat of the traveller who is asking, and no other."""
    ticket = runtime.state["ticket"]
    del SOLD[ticket]
    answer = ToolMessage(f"Ticket {ticket} is cancelled.", tool_call_id=runtime.tool_call_id)
    return Command(update={"ticket": None, "messages": [answer]})


@wrap_model_call
def tools_for_now(request, handler):
    """Before each call of the model: whoever has no ticket is not offered cancel_seat."""
    tools = [t for t in request.tools if t.name != "cancel_seat" or request.state.get("ticket")]
    print("    offered:", ", ".join(t.name for t in tools))
    return handler(request.override(tools=tools))


agent = create_agent("openai:ai-chat", tools=[book_seat, cancel_seat], system_prompt=PROMPT, state_schema=BusState,
                     middleware=[tools_for_now], checkpointer=InMemorySaver())
thread = {"configurable": {"thread_id": "traveller-1"}}
for text in ["Please cancel ticket T-30 for me.", "Then book me a seat on the 14:20 bus.", "I am ill. Please cancel my seat."]:
    print(f"> {text}")
    result = agent.invoke({"messages": [{"role": "user", "content": text}]}, thread)
    print(f"  {result['messages'][-1].content}")
    print(f"    in the state: {result.get('ticket')}")
print("sold:", SOLD)

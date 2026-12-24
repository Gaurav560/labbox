"""The bus stand pays money back, but a person decides first. Run with  python bus_refund.py
and with the clerk's decision:  python bus_refund.py approve  or  python bus_refund.py reject"""
import sys

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

PROMPT = ("You help passengers at the bus stand. Answer in one short sentence. When a passenger wants money back, call refund at once: "
          "the app asks the clerk first, so when refund answers, the clerk has already said yes.")


@tool
def refund(ticket: str, rupees: int) -> str:
    """Pay the money for a ticket back to the passenger."""
    print(f"(the tool runs and pays Rs {rupees})")
    return f"Approved by the clerk and paid back: Rs {rupees} for ticket {ticket}."


agent = create_agent("openai:ai-chat", tools=[refund], system_prompt=PROMPT, checkpointer=InMemorySaver(),
                     middleware=[HumanInTheLoopMiddleware(interrupt_on={"refund": {"allowed_decisions": ["approve", "reject"]}})])
thread = {"configurable": {"thread_id": "ticket-417"}}

result = agent.invoke({"messages": [{"role": "user", "content": "My bus never came. Please pay back the Rs 60 for ticket 417."}]}, thread)
pause = result["__interrupt__"][0].value
print("waiting for the clerk:", pause["action_requests"][0]["name"], pause["action_requests"][0]["args"])
print("the clerk may answer: ", pause["review_configs"][0]["allowed_decisions"])

DECISIONS = {"approve": {"type": "approve"}, "reject": {"type": "reject", "message": "The bus came, but forty minutes late."}}
if len(sys.argv) > 1:
    decision = DECISIONS[sys.argv[1]]
    result = agent.invoke(Command(resume={"decisions": [decision]}), thread)
    print("the passenger reads:  ", result["messages"][-1].content)

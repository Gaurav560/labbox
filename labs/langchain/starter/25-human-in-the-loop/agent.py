"""A person approves before Navin books cold storage: the agent pauses, saves its state, and waits."""
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from booking import book_storage
from coop_tools import mandi_price, storage_cost

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words. Use your tools for rates and charges; never calculate or guess them yourself. When a member tells you to book storage, and has said the crates, the days and the crop, call book_storage directly: the app asks the manager before the booking is made, so when book_storage answers, the manager has already said yes. If one of the three was never said, ask for it. A member who only asks whether something can be stored, or what it costs, has not booked: answer the question."


def booking_agent():
    return create_agent(
        "openai:ai-chat",
        tools=[mandi_price, storage_cost, book_storage],
        system_prompt=SYSTEM,
        checkpointer=InMemorySaver(),
        # TODO (task approval_middleware): let every booking wait until the manager has approved, edited or rejected it.
    )


def manager_decides(agent, thread_id: str, decision: dict):
    """Resumes a paused run with the manager's decision: approve, edit or reject."""
    # TODO (task resume_decision): let the paused run of this thread go on with the decision, and give back its result.
    return None

"""Watching an agent work: its steps as they finish, and its answer as it is written."""
from langchain.agents import create_agent

from coop_tools import mandi_price, storage_cost

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words. Use your tools for rates and charges; never calculate or guess them yourself."


def navin_agent():
    return create_agent("openai:ai-chat", tools=[mandi_price, storage_cost], system_prompt=SYSTEM)


def steps(agent, question: str, on_line=print) -> list[str]:
    """One line per message of the run, given to on_line the moment its step has finished."""
    lines = []
    # TODO (task stream_steps): follow the run step by step, make a line for each tool call and each other message, and
    #   report every line at once.
    return lines


def answer_text(agent, question: str, on_piece) -> str:
    """The final answer, piece by piece, like chapter 8, but from an agent."""
    pieces = []
    # TODO (task stream_answer_text): follow the run piece by piece, and pass on only the words of the answer.
    return "".join(pieces)

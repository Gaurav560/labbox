"""The same loop, built by LangChain: create_agent."""
from langchain.agents import create_agent

from coop_tools import mandi_price, storage_cost

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words. Use your tools for rates and charges; never calculate or guess them yourself."


def navin_agent():
    # TODO (task first_agent): build Navin as an agent and return it: the model ai-chat from the provider openai, both
    #   tools of the co-op, and SYSTEM as its instructions.
    return None


def tools_used(result: dict) -> list[str]:
    """The names of the tools the agent called, in order, from the messages of a finished run."""
    # TODO (task tools_used): go through the messages of the run and collect the name of every tool the model asked for,
    #   in order. One message can hold several calls, and most messages hold none.
    return []

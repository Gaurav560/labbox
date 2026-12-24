"""Navin with built-in middleware: tool errors the model can read, a ceiling on model calls, and summaries."""
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, SummarizationMiddleware, ToolErrorMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from coop_tools import mandi_price, storage_cost

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words. Use your tools for rates and charges; never calculate or guess them yourself."


def on_tool_error(error: Exception, request) -> str | None:
    """Decides which tool errors the model may see. Everything else stops the run."""
    # TODO (task tool_errors): let the model read about a member's mistake, a ValueError, and about no other error.
    return None


def navin_agent():
    return create_agent(
        "openai:ai-chat",
        tools=[mandi_price, storage_cost],
        system_prompt=SYSTEM,
        checkpointer=InMemorySaver(),
        # TODO (task limits_and_summaries): add middleware for tool errors, for at most 5 model calls, and for summaries.
    )

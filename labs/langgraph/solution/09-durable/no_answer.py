"""Chapter 9: an SMS gateway that takes the call and never answers. No error comes, so there is nothing to retry.

    timeout 8 python no_answer.py wait     no limit: it waits, until somebody stops it from outside
    python no_answer.py limit              two seconds for each attempt, and then another way
"""
import asyncio
import sys

from langgraph.errors import NodeError, NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from job import Job


async def notify_citizen(state: Job) -> dict:
    print("  calling the SMS gateway ...", flush=True)
    await asyncio.sleep(3600)  # the gateway took the call, and never answers
    return {"log": [f"{state['job']}: SMS sent to the citizen"]}


def phone_instead(state: Job, error: NodeError) -> dict:
    """Runs when notify_citizen has failed for good."""
    print(f"  {error.node} gave up: {error.error}")
    return {"log": [f"{state['job']}: no SMS, the front desk phones the citizen"]}


def build_graph(limit: bool):
    graph = StateGraph(Job)
    if limit:
        graph.add_node("notify_citizen", notify_citizen, timeout=2,
                       retry_policy=RetryPolicy(max_attempts=2, initial_interval=0.5, retry_on=NodeTimeoutError),
                       error_handler=phone_instead)
    else:
        graph.add_node("notify_citizen", notify_citizen)
    graph.add_edge(START, "notify_citizen")
    graph.add_edge("notify_citizen", END)
    return graph.compile()


app = build_graph(limit=sys.argv[1] == "limit")
state = asyncio.run(app.ainvoke({"job": "J-104"}))
print("done:", *state["log"], sep="\n  ")

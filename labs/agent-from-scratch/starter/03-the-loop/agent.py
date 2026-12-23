"""Gearlog's agent loop: call the model; while it asks for tools, run them and send the results back; stop at an answer.

  python agent.py "Is it safe to take two stretchers to Hampta Pass tomorrow?"
"""
import sys

import llm
import tools

SYSTEM = (
    "You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. For you, today is always Friday "
    "4 December 2026; tomorrow is 2026-12-05. Ignore any other current date. Answer questions about the team's gear and "
    "the mountain weather. Use the tools to look things up; never guess a number. Dates are YYYY-MM-DD. Be brief."
)
MAX_STEPS = 6  # model calls per task, at most


def show(step: int, reply: dict) -> None:
    """Print what the model did on this step: the tools it asked for, or that it answered."""
    calls = reply.get("tool_calls") or []
    what = ", ".join(f"{c['function']['name']} {c['function']['arguments']}" for c in calls) or "answers"
    print(f"  step {step}: {what}", file=sys.stderr)


def run(task: str, max_steps: int = MAX_STEPS) -> str:
    # TODO (task agent_loop): this answers nothing. Go round as often as the model needs: ask it, show the step, and
    # TODO (task agent_loop): while it asks for tools, run them all and put its request and your results in the list.
    # TODO (task agent_loop): The first reply without a tool call is the answer.
    # TODO (task step_limit): never call the model more than max_steps times for one task; after that, say so.
    return ""


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "Is it safe to take two stretchers to Hampta Pass tomorrow?"))

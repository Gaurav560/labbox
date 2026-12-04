"""Gearlog's agent loop: call the model; while it asks for tools, run them and send the results back; stop at an answer.

  python agent.py "Is it safe to take two stretchers to Hampta Pass tomorrow?"
"""
import sys

import llm
import tools

SYSTEM = (
    "You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. Today is Friday 4 December 2026. "
    "Answer questions about the team's gear and the mountain weather. Use the tools to look things up; never guess a "
    "number. Dates are YYYY-MM-DD. Be brief."
)
MAX_STEPS = 6  # model calls per task, at most


def show(step: int, reply: dict) -> None:
    """Print what the model did on this step: the tools it asked for, or that it answered."""
    calls = reply.get("tool_calls") or []
    what = ", ".join(f"{c['function']['name']} {c['function']['arguments']}" for c in calls) or "answers"
    print(f"  step {step}: {what}", file=sys.stderr)


def run(task: str, max_steps: int = MAX_STEPS) -> str:
    # TODO (task agent_loop): messages = the system message and the task. Repeat: reply = llm.chat(messages,
    # TODO (task agent_loop): tools.SCHEMAS); show(step, reply); no tool calls: return its content; otherwise append the
    # TODO (task agent_loop): assistant message and one "tool" message per call (as in once.py), and go round again.
    # TODO (task step_limit): repeat at most max_steps times; then return "Stopped after N steps without an answer."
    return ""


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "Is it safe to take two stretchers to Hampta Pass tomorrow?"))

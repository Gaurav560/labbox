"""Gearlog's agent loop: call the model; while it asks for tools, run them and send the results back; stop at an answer.

  python agent.py "Is it safe to take two stretchers to Hampta Pass tomorrow?"
"""
import sys

import context
import guard
import llm
import notes
import tools

SYSTEM = (
    "You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. For you, today is always Friday "
    "4 December 2026; tomorrow is 2026-12-05. Ignore any other current date. Answer questions about the team's gear and "
    "the mountain weather. Use the tools to look things up; never guess a number. Dates are YYYY-MM-DD. Be brief."
)
MAX_STEPS = 6  # model calls per task, at most
BUDGET = 3000  # tokens of conversation sent per model call, at most


def show(step: int, reply: dict) -> None:
    """Print what the model did on this step: the tools it asked for, or that it answered."""
    calls = reply.get("tool_calls") or []
    what = ", ".join(f"{c['function']['name']} {c['function']['arguments']}" for c in calls) or "answers"
    print(f"  step {step}: {what}", file=sys.stderr)


def ask(name: str, args) -> bool:
    """Ask the person at the keyboard before a tool writes anything."""
    try:
        return input(f"Gearlog wants to {name} {args}. Allow? [y/N] ").strip().lower() == "y"
    except EOFError:  # no one at the keyboard: that is a no
        return False


def run(task: str, max_steps: int = MAX_STEPS, confirm=None, dry_run: bool = False) -> str:
    messages = [{"role": "system", "content": notes.system_prompt(SYSTEM)}, {"role": "user", "content": task}]
    for step in range(1, max_steps + 1):
        sent = context.trim(messages, BUDGET)
        if len(sent) < len(messages):
            print(f"  ({len(messages) - len(sent)} of {len(messages)} messages left out)", file=sys.stderr)
        reply = llm.chat(sent, tools.schemas())
        show(step, reply)
        if not reply.get("tool_calls"):
            return reply["content"]
        messages.append({"role": "assistant", "content": reply.get("content"), "tool_calls": reply["tool_calls"]})
        for call in reply["tool_calls"]:
            name, arguments = call["function"]["name"], call["function"]["arguments"]
            result = guard.gate(name, arguments, confirm, dry_run) or tools.run_tool(name, arguments)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return f"Stopped after {max_steps} steps without an answer."


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "Is it safe to take two stretchers to Hampta Pass tomorrow?", confirm=ask))

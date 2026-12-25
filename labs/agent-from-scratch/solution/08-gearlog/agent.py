"""Gearlog's agent loop: call the model; while it asks for tools, run them (writes only once a person confirms) and
send the results back; stop at an answer. Every step goes to trace.jsonl.

  python agent.py "Reserve two ropes for the Solang drill on 2026-12-07."
"""
import sys
import time

import context
import guard
import llm
import notes
import tools
import tracelog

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


def run(task: str, max_steps: int = MAX_STEPS, confirm=None, dry_run: bool = False, messages: list[dict] | None = None) -> str:
    """Answers one question. Whoever hands in a list of messages gets a conversation: the list keeps everything that was said, and the next
    question goes on from there (chat.py). Without one, every question begins with an empty memory."""
    tracelog.start(task)
    messages = [] if messages is None else messages
    if not messages:
        messages.append({"role": "system", "content": notes.system_prompt(SYSTEM)})
    messages.append({"role": "user", "content": task})
    for step in range(1, max_steps + 1):
        sent = context.trim(messages, BUDGET)
        if len(sent) < len(messages):
            print(f"  ({len(messages) - len(sent)} of {len(messages)} messages left out)", file=sys.stderr)
        used, t0 = llm.USAGE["prompt_tokens"] + llm.USAGE["completion_tokens"], time.perf_counter()
        reply = llm.chat(sent, tools.schemas())
        calls = reply.get("tool_calls") or []
        tracelog.record({"kind": "model", "step": step, "tool_calls": [c["function"]["name"] for c in calls],
                      "answer": reply.get("content"), "ms": round((time.perf_counter() - t0) * 1000, 1),
                      "tokens": llm.USAGE["prompt_tokens"] + llm.USAGE["completion_tokens"] - used})
        show(step, reply)
        if not calls:
            messages.append({"role": "assistant", "content": reply["content"]})
            return reply["content"]
        messages.append({"role": "assistant", "content": reply.get("content"), "tool_calls": calls})
        for call in calls:
            name, arguments, t0 = call["function"]["name"], call["function"]["arguments"], time.perf_counter()
            result = guard.gate(name, arguments, confirm, dry_run) or tools.run_tool(name, arguments)
            tracelog.record({"kind": "tool", "name": name, "arguments": arguments, "result": result,
                          "ms": round((time.perf_counter() - t0) * 1000, 1)})
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    stopped = f"Stopped after {max_steps} steps without an answer."
    messages.append({"role": "assistant", "content": stopped})  # in a conversation, Gearlog must know that it said this
    return stopped


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "Reserve two ropes for the Solang drill on 2026-12-07.", confirm=ask))

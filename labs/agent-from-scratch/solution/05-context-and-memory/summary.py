"""Two ways to make a conversation shorter: leave the old messages out, or put a summary of them in their place.

  python summary.py                  (both ways on the example of context.py, and what the model does next)
  python summary.py "a question"     (Gearlog answers it with a budget of only 250 tokens, and with summaries)
"""
import json
import sys

import agent
import context
import llm
import tools
from context import trim

ORDER = ("You shorten the older part of an agent's work, so that the agent can go on without it. Write down every result in it, one "
         "short line for each, like 'weather Solang 2026-12-20: clear, danger 1'. Keep all dates, numbers and ids. Draw no "
         "conclusions, and add nothing.")
HEADING = "Results of my tool calls so far, so I need not repeat them:\n"


def as_text(messages: list[dict]) -> str:
    """The messages as plain lines: what was asked for, and what came back."""
    return "\n".join(m["content"] or ", ".join(json.dumps(c["function"]) for c in m["tool_calls"]) for m in messages)


def compact(messages: list[dict], budget: int) -> list[dict]:
    """Like trim(), but what trim() leaves out comes back as one short message, right after the question."""
    sent = trim(messages, budget)
    left_out = [m for m in messages if m not in sent]
    if not left_out:
        return sent
    reply = llm.chat([{"role": "system", "content": ORDER}, {"role": "user", "content": as_text(left_out)}])
    after = max(i for i, m in enumerate(sent) if m["role"] == "user") + 1  # the place right after the question
    return sent[:after] + [{"role": "assistant", "content": HEADING + reply["content"]}] + sent[after:]


def size(messages: list[dict]) -> str:
    return f"{len(messages)} messages, {sum(map(context.tokens, messages))} tokens"


def compare(talk: list[dict], budget: int) -> None:
    print("all of it: ", size(talk))
    summed = compact(talk, budget)
    price = dict(llm.USAGE)  # writing the summary is the only call so far
    for name, sent in (("left out", trim(talk, budget)), ("summarised", summed)):
        reply = llm.chat(sent, tools.schemas())
        calls = [c["function"]["name"] + " " + c["function"]["arguments"] for c in reply.get("tool_calls") or []]
        print(f"\n{name}:", size(sent))
        if sent is summed:
            print(summed[2]["content"])
            print(f"(written once, for {price['prompt_tokens']} + {price['completion_tokens']} tokens)")
        print("the model's next step:", ", ".join(calls) or reply["content"])


if __name__ == "__main__":
    if sys.argv[1:]:
        agent.BUDGET, context.trim = 250, compact  # in this program only: agent.run() now calls compact()
        agent.SYSTEM += " Ask for one tool at a time."  # with both results in one unit, there would be nothing to leave out
        print(agent.run(" ".join(sys.argv[1:])))
    else:
        compare(context.example(), 300)

"""Keep the conversation inside a budget. Every model call sends the whole list, so a long session costs more on every
step and, past the model's limit, fails. trim() keeps the system message, the question, and the newest messages that fit.

  python context.py      (shows what trim() sends of a made-up conversation)
"""
import json


def tokens(message: dict) -> int:
    """A rough count: about four characters a token, plus a few for the message's own wrapping."""
    return len(json.dumps({k: message.get(k) for k in ("content", "tool_calls")})) // 4 + 4


def units(messages: list[dict]) -> list[list[dict]]:
    """Group messages that must stay together: an assistant message with tool calls and the tool results after it."""
    out: list[list[dict]] = []
    for m in messages:
        if m["role"] == "tool" and out:
            out[-1].append(m)
        else:
            out.append([m])
    return out


def trim(messages: list[dict], budget: int) -> list[dict]:
    # TODO (task trim_context): this sends everything, however long the conversation is. Send the system message, the
    # TODO (task trim_context): question (the last message from the user), and as many of the newest units as the budget
    # TODO (task trim_context): still allows, all in their old order. Stop at the first unit that does not fit, never split
    # TODO (task trim_context): a unit, and send the newest one even when it is too big. Build a new list: the agent still
    # TODO (task trim_context): needs the full one.
    return messages


def example() -> list[dict]:
    """Gearlog in the middle of a task: the question, then six stock checks, each with its result."""
    talk = [{"role": "system", "content": "You are Gearlog, the equipment desk of a rescue team."},
            {"role": "user", "content": "Which day from 5 to 10 December has the most free ropes?"}]
    for day, free in (("05", 8), ("06", 7), ("07", 10), ("08", 9), ("09", 6), ("10", 8)):
        ask = {"name": "check_stock", "arguments": json.dumps({"kind": "rope", "date": f"2026-12-{day}"})}
        talk.append({"role": "assistant", "content": None, "tool_calls": [{"id": f"call_{day}", "type": "function", "function": ask}]})
        talk.append({"role": "tool", "tool_call_id": f"call_{day}", "content": json.dumps({"date": f"2026-12-{day}", "free": free})})
    return talk


if __name__ == "__main__":
    talk = example()
    sent = trim(talk, 300)
    for m in talk:
        what = m["content"] or "check_stock " + m["tool_calls"][0]["function"]["arguments"]
        print("sent    " if m in sent else "left out", f"{tokens(m):4} tokens  {m['role']:9} {what}")
    print(len(talk), "messages,", sum(map(tokens, talk)), "tokens ->", len(sent), "messages,", sum(map(tokens, sent)), "tokens")

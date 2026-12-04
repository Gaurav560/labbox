"""Keep the conversation inside a budget. Every model call sends the whole list, so a long session costs more on every
step and, past the model's limit, fails. trim() keeps the system message and the newest messages that fit.

  python context.py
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
    # TODO (task trim_context): keep messages[0] (the system message) always. Walk units(messages[1:]) from the newest
    # TODO (task trim_context): back, keeping whole units while the total of tokens() (system message included) stays
    # TODO (task trim_context): within budget; stop at the first unit that does not fit. Always keep the newest unit.
    # TODO (task trim_context): Return the system message followed by the kept messages, oldest first.
    return messages


if __name__ == "__main__":
    long = [{"role": "system", "content": "You are Gearlog."}] + [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"message {i} " + "snow " * 40} for i in range(20)]
    kept = trim(long, 400)
    print(len(long), "messages,", sum(map(tokens, long)), "tokens ->", len(kept), "messages,", sum(map(tokens, kept)), "tokens")

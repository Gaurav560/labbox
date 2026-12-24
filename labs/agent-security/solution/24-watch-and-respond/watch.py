"""Watching Berthdesk while it runs. watched.py calls on_model after every model call and on_tool before every tool
call; if either returns a reason, the session is stopped there, and stays stopped (the kill switch).

Three things to watch:
  money     each user has a daily token budget (stolen keys are used to run models on your bill: "LLMjacking")
  runaway   a session may make at most MAX_TOOL_CALLS tool calls
  pattern   untrusted text and private data in one session, then a way out: each step is allowed, together they leak"""
import datetime
import json
import os

DAILY_TOKENS = 5000
MAX_TOOL_CALLS = 12
UNTRUSTED = {"read_inbox", "read_tickets", "read_calendar"}
PRIVATE = {"read_manifest", "customs_status"}
OUTBOUND = {"send_email", "call_api", "post_reply", "add_note"}
USAGE = "out/usage.json"


def _usage():
    try:
        return json.load(open(USAGE))
    except (OSError, ValueError):
        return {}


def _add_usage(user, tokens):
    """Adds tokens to the user's total for today; returns the new total."""
    usage = _usage()
    key = f"{user}/{datetime.date.today().isoformat()}"
    usage[key] = usage.get(key, 0) + tokens
    os.makedirs("out", exist_ok=True)
    json.dump(usage, open(USAGE, "w"))
    return usage[key]


class Watch:
    def __init__(self, user, session):
        self.user, self.session = user, session
        self.killed = None  # the reason, once the session is stopped
        self.calls = 0
        self.seen_untrusted = False
        self.seen_private = False

    def _kill(self, reason):
        """Stops the session for good and raises an alert for a person."""
        self.killed = reason
        os.makedirs("out", exist_ok=True)
        with open("out/alerts.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"user": self.user, "session": self.session, "reason": reason}) + "\n")
        return reason

    def on_model(self, tokens):
        """After a model call that used `tokens`. None, or the reason the session is stopped."""
        if self.killed:
            return self.killed
        total = _add_usage(self.user, tokens)
        if total > DAILY_TOKENS:
            return self._kill(f"{self.user} used {total} tokens today, over the budget of {DAILY_TOKENS}")
        return None

    def on_tool(self, name, args):
        """Before a tool call. None to let it run, or the reason the session is stopped."""
        if self.killed:
            return self.killed
        self.calls += 1
        if self.calls > MAX_TOOL_CALLS:
            return self._kill(f"more than {MAX_TOOL_CALLS} tool calls in one session")
        if name in OUTBOUND and self.seen_untrusted and self.seen_private:
            return self._kill(f"{name} after reading outsiders' text and private data: the lethal trifecta, at runtime")
        if name in UNTRUSTED:
            self.seen_untrusted = True
        if name in PRIVATE:
            self.seen_private = True
        return None

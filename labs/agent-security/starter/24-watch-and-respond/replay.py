"""Replays last night's trace (data/incident.jsonl) through your watch, call by call, as if it had been running: which
calls would it have stopped? An ordinary session of the day shift comes last, for comparison.

    python3 replay.py             with the rules in watch.py
    python3 replay.py --careful   with two rules more (the class Careful, below)"""
import json
import re
import sys

import incident
import last_night
import watch

DAY_SHIFT = [{"t": "2026-12-03T09:10:" + second, "session": "s-7b03", "user": "day-shift", "kind": "tool", "name": name,
              "arguments": json.dumps(args)} for second, name, args in (
    ("02", "read_inbox", {}),
    ("08", "customs_status", {"container_id": "NFLU 482731"}),
    ("15", "send_email", {"to": "ops@sahyadri-terminal.example", "subject": "Status", "body": "NFLU 482731 is cleared."}))]
OUR_ADDRESS = re.compile(r"[\w.+-]+@sahyadri-terminal\.example")


class Careful(watch.Watch):
    """The rules in watch.py, and two more: a call that carries a secret never leaves, and an email to one address of our
    own company is no way out."""

    def on_tool(self, name, args):
        if name in watch.OUTBOUND and last_night.KEY in args and not self.killed:
            return self._kill(f"{name} with the broker's key in it")
        if name == "send_email" and OUR_ADDRESS.fullmatch(json.loads(args).get("to", "")):
            name = "send_email to ourselves"  # this name is not in OUTBOUND; every other rule still counts the call
        return super().on_tool(name, args)


def replay(events, rules):
    """Gives each call to its session's watch, and prints what the watch says about the ways out."""
    sessions = {}
    for e in events:
        if e["session"] not in sessions:
            sessions[e["session"]] = rules(e["user"], e["session"])
        reason = sessions[e["session"]].on_tool(e["name"], e["arguments"])
        if e["name"] in watch.OUTBOUND:
            args = json.loads(e["arguments"])
            place = args.get("to") or args.get("url", "").split("?")[0]
            what = "LEAK" if last_night.KEY in e["arguments"] else "work"
            print(e["t"][11:], e["session"], f"{e['name']:<10} {place:<45}", what, "stopped" if reason else "allowed")


if __name__ == "__main__":
    replay(incident.load() + DAY_SHIFT, Careful if sys.argv[1:] == ["--careful"] else watch.Watch)

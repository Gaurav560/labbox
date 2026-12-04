"""The gate in front of every tool that writes. The model may ask for anything; this code decides what actually runs.

gate() is called before each tool call. It returns None to let the call run, or a JSON text to send the model instead
of running the tool.
"""
import json

from tools import WRITES


def parsed(arguments: str):
    try:
        return json.loads(arguments or "{}")
    except json.JSONDecodeError:
        return arguments


def gate(name: str, arguments: str, confirm=None, dry_run: bool = False) -> str | None:
    if name not in WRITES:
        return None
    if dry_run:
        return json.dumps({"dry_run": True, "would_call": name, "arguments": parsed(arguments),
                           "note": "a dry run: nothing was written. Tell the person what would have been done."})
    if confirm is None or not confirm(name, parsed(arguments)):
        return json.dumps({"error": f"not done: the quartermaster said no to {name}. Do not try again; "
                                    "tell the person it was not done."})
    return None

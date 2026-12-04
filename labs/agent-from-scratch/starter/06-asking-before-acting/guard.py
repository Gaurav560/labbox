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
    # TODO (task dry_run): in a dry run nothing is written: return JSON {"dry_run": True, "would_call": name,
    # TODO (task dry_run): "arguments": parsed(arguments), "note": "a dry run: nothing was written. Tell the person what
    # TODO (task dry_run): would have been done."}.
    # TODO (task confirm_writes): otherwise ask: confirm(name, parsed(arguments)) returns True or False. With no confirm
    # TODO (task confirm_writes): function, or a False, return JSON {"error": "not done: the quartermaster said no to
    # TODO (task confirm_writes): <name>. Do not try again; tell the person it was not done."}. True: return None.
    return None

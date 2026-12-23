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
    # TODO (task dry_run): a dry run still writes. When dry_run is on, let nothing run and ask nobody: return the four
    # TODO (task dry_run): fields from the lesson's table, as JSON text.
    # TODO (task confirm_writes): this lets every write run. Let a person decide first: without a yes, or with nobody to
    # TODO (task confirm_writes): ask, return the error from the lesson's table, as JSON text.
    return None

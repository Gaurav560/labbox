"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import json
import os
import traceback

FAKE = None  # the fake model server (conftest sets it): it remembers why it refused a request


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def failed(task: str, message: str, expected=None, actual=None) -> None:
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
    print("@@RESULT " + json.dumps(result), flush=True)


def where(e: BaseException) -> str:
    """The learner's own line that an error came from: " (once.py, line 18)", or nothing."""
    mine = [f for f in traceback.extract_tb(e.__traceback__)
            if f.filename.startswith(os.getcwd() + os.sep) and "/_checks/" not in f.filename]
    return f" ({os.path.basename(mine[-1].filename)}, line {mine[-1].lineno})" if mine else ""


def explain(e: BaseException) -> str:
    """What went wrong, for the learner: a request that the server refused (that is the cause), or else the error."""
    if FAKE is not None and FAKE.refused:
        return f"the model's server refused a request{where(e)}: {FAKE.refused[-1]}"
    if isinstance(e, SyntaxError):
        return f"Python cannot read {os.path.basename(e.filename or 'your file')}, line {e.lineno}: {e.msg}."
    first = str(e).splitlines()[0] if str(e) else ""
    if not where(e):
        return f"the check stopped with {type(e).__name__}: {first}"
    if isinstance(e, KeyError) and e.args == ("tool_calls",):
        return (f"your code stopped with KeyError: 'tool_calls'{where(e)}. A reply in plain words has no \"tool_calls\" key at "
                "all: reply.get(\"tool_calls\") gives None there, reply[\"tool_calls\"] stops the program.")
    return f"your code stopped with {type(e).__name__}: {first}{where(e)}"


def attempt(fn, *args, **kwargs):
    """Runs the learner's code: (what it returned, None), or (None, what went wrong)."""
    try:
        return fn(*args, **kwargs), None
    except Exception as e:  # noqa: BLE001
        return None, explain(e)


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except Exception as e:  # noqa: BLE001
        failed(name, explain(e))

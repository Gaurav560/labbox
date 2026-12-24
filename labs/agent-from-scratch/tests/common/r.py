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


def mine(e: BaseException) -> list:
    """The steps of an error that are in the learner's own files."""
    return [f for f in traceback.extract_tb(e.__traceback__)
            if f.filename.startswith(os.getcwd() + os.sep) and "/_checks/" not in f.filename]


def where(e: BaseException) -> str:
    """The learner's own line that an error came from: " (once.py, line 18)", or nothing."""
    steps = mine(e)
    return f" ({os.path.basename(steps[-1].filename)}, line {steps[-1].lineno})" if steps else ""


def loading(e: BaseException) -> str:
    """One sentence more when the error came from a line outside any function, like a try-out line at the bottom of a file."""
    top = [f for f in mine(e) if f.name == "<module>"]
    if not top:
        return ""
    return (f" It began in {os.path.basename(top[-1].filename)}, line {top[-1].lineno}, a line outside any function: such a line runs as "
            "soon as the file is loaded. If it is a try-out line, take it out again.")


def sentence(text: str) -> str:
    """The text, with a full stop when it does not end like a sentence."""
    return text if text.endswith((".", ".)", "?", "!")) else text + "."


def explain(e: BaseException) -> str:
    """What went wrong, for the learner, in whole sentences: a request that the server refused (that is the cause), or else the error."""
    if FAKE is not None and FAKE.refused:
        return sentence(f"the model's server refused a request{where(e)}: {FAKE.refused[-1]}") + loading(e)
    if isinstance(e, SyntaxError):
        return f"Python cannot read {os.path.basename(e.filename or 'your file')}, line {e.lineno}: {e.msg}."
    first = str(e).splitlines()[0] if str(e) else ""
    if not where(e):
        return sentence(f"the check stopped with {type(e).__name__}: {first}")
    if isinstance(e, KeyError) and e.args == ("tool_calls",):
        return (f"your code stopped{where(e)} with KeyError: 'tool_calls'. A reply in plain words has no \"tool_calls\" key at "
                "all: reply.get(\"tool_calls\") gives None there, reply[\"tool_calls\"] stops the program.")
    return sentence(f"your code stopped{where(e)} with {type(e).__name__}: {first}") + loading(e)


def attempt(fn, *args, **kwargs):
    """Runs the learner's code: (what it returned, None), or (None, what went wrong)."""
    try:
        return fn(*args, **kwargs), None
    except (Exception, SystemExit) as e:  # noqa: BLE001
        return None, explain(e)


def opening(messages: list, system: str, question: str):
    """What is wrong with the start of a conversation: the system message comes first, then the question. None when it is right."""
    roles = [m.get("role") for m in messages[:2]]
    if not messages or roles[0] not in ("system", "developer") or system not in str(messages[0].get("content")):
        return ("The conversation begins with the system message, whose text is in SYSTEM. Without it the model does not know who it is, "
                "which day it is, and that it must look things up.")
    if roles[1:] != ["user"] or question not in str(messages[1].get("content")):
        return "Right after the system message comes what the person asked, with the role user."
    return None


def data(text):
    """A text as data: (the data, None), or (None, what is wrong with it)."""
    if not isinstance(text, str):
        return None, f"it is a {type(text).__name__}, and a message carries text: json.dumps(...) makes text of it"
    try:
        return json.loads(text), None
    except ValueError:
        return None, "it is text, but not JSON"


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        failed(name, explain(e))

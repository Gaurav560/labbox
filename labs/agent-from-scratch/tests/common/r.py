"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import json
import os
import traceback

FAKE = None  # the fake model server (conftest sets it): it remembers why it refused a request
JSON_WORDS = {"false": "False", "true": "True", "null": "None"}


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
    if (top[-1].line or "").startswith("@"):
        return (f" It happened while the file was loaded: at {top[-1].line} in line {top[-1].lineno} of {os.path.basename(top[-1].filename)}, Python "
                "hands the function below it to your decorator, right there.")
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
        return sentence(f"Python cannot read {os.path.basename(e.filename or 'your file')}, line {e.lineno}: {e.msg}")
    first = str(e).splitlines()[0] if str(e) else ""
    if not where(e):
        return sentence(f"the check stopped with {type(e).__name__}: {first}")
    if isinstance(e, KeyError) and e.args == ("tool_calls",):
        return (f"your code stopped{where(e)} with KeyError: 'tool_calls'. A reply in plain words has no \"tool_calls\" key at "
                "all: reply.get(\"tool_calls\") gives None there, reply[\"tool_calls\"] stops the program.")
    if isinstance(e, AttributeError) and "'NoneType' object has no attribute 'append'" in first:
        return (f"your code stopped{where(e)}, because the list is None there. append() changes the list itself and gives back None. So write "
                "messages.append(...) on a line of its own, never messages = messages.append(...).")
    if isinstance(e, KeyError) and e.args and isinstance(e.args[0], type):
        return sentence(f"your code stopped{where(e)}, because JSON_TYPES has no name for {e.args[0].__name__}. Is it the type of a parameter? The hints of a "
                        "function also hold the type of what it gives back, under the name return") + loading(e)
    if isinstance(e, NameError) and e.name in JSON_WORDS:
        return f"your code stopped{where(e)}, because Python does not know the word {e.name}. That is JSON's word; in Python it is {JSON_WORDS[e.name]}."
    return sentence(f"your code stopped{where(e)} with {type(e).__name__}: {first}") + loading(e)


def attempt(fn, *args, **kwargs):
    """Runs the learner's code: (what it returned, None), or (None, what went wrong)."""
    try:
        return fn(*args, **kwargs), None
    except (Exception, SystemExit) as e:  # noqa: BLE001
        return None, explain(e)


def opening(messages: list, system: str, question: str):
    """What is wrong with the start of a conversation: the system message comes first, then the question. None when it is right, else
    (what is wrong, what should stand there, what stands there)."""
    first, second = (list(messages) + [{}, {}])[:2]
    roles = ", ".join(str(m.get("role")) for m in messages) or "no message"
    if first.get("role") not in ("system", "developer"):
        return ("The conversation begins with the system message, whose text is in SYSTEM. Without it the model does not know who it is, "
                "which day it is, and that it must look things up.", "system, user", roles)
    if system not in str(first.get("content")):
        return "The system message is there, but its text is not the one that SYSTEM holds.", f"{system[:70]}...", str(first.get("content"))[:80]
    if second.get("role") != "user":
        return "Right after the system message comes what the person asked, with the role user.", "system, user", roles
    if question not in str(second.get("content")):
        return "The message from the user does not hold what the person asked.", question, str(second.get("content"))[:80]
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

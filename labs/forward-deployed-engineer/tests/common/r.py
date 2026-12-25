"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import json
import os
import re
import signal
import traceback

SECONDS = 30  # no check needs more: a loop without an end in the learner's code stops here
model = None  # the pretend model, set by conftest.py; it keeps every request it got
_wrong = set()  # the tasks that failed in this run
_after = None  # (first task, what it wrote) while the check of a task that uses the first task's code is running


class TooLong(BaseException):
    """Not an Exception, so that an `except Exception` in the learner's code does not swallow it. Its text, when it has one, says what never ended."""


class Told(Exception):
    """An error whose text is already the whole message for the learner."""


def _ring(signum, frame):
    raise TooLong


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def failed(task: str, message: str, expected=None, actual=None) -> None:
    _wrong.add(task)
    if _after and _after[0] in _wrong:  # the reason may lie in the first task, so do not blame this one's code
        message, expected = (f"this task uses your {_after[1]}, from the first task, and something is not right there yet. Finish the first task, "
                             "then press Check again."), None
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
        if str(expected) == str(actual) and type(expected) is not type(actual):
            result["message"] += f" Yours looks the same, and it is {KINDS.get(type(actual), 'something else')}, not {KINDS.get(type(expected), 'that')}."
    print("@@RESULT " + json.dumps(result), flush=True)


KINDS = {str: "a text", int: "a whole number", float: "a decimal number", bool: "True or False", list: "a list", tuple: "a tuple", dict: "a dict",
         type(None): "None, which means nothing"}


def plain(value):
    """Tuples and lists become lists, inside each other too: (1, [2]) and [1, (2,)] are the same answer."""
    return [plain(v) for v in value] if isinstance(value, (tuple, list)) else value


def same(got, want) -> bool:
    """The same values. A list where the text says a tuple is as right."""
    return plain(got) == plain(want)


def not_bool(*answers) -> str:
    """What to add to a pass when a yes or no is another value that only counts as one, such as [] or None."""
    odd = [a for a in answers if not isinstance(a, bool)]
    return f" (One of your answers is {odd[0]!r:.60}. It counts as {bool(odd[0])} in Python, and bool(...) around it makes it a real {bool(odd[0])}.)" if odd else ""


def _said(e: BaseException) -> str:
    """The error in its own words."""
    lines = [line for line in str(e).splitlines() if "For further information visit" not in line] or [""]
    text = " ".join(line.strip() for line in lines[:3]) if type(e).__name__ == "ValidationError" else lines[0]
    return f"{type(e).__name__}: {text}" if text else type(e).__name__


# What a beginner can do about some errors that Python describes in its own terms.
HINTS = [
    (r"not supported between instances of '(?:str' and '(?:int|float)|(?:int|float)' and 'str)'", "One of the two is a text. int(...) makes a number out of it."),
    (r"'NoneType' object is not subscriptable|'NoneType' object has no attribute|argument of type 'NoneType'", "Here is nothing (None) where your code expects a value. Ask for that case first."),
    (r"'list' object has no attribute", "It is a list. Take one thing out of it first, with [0] or in a loop."),
    (r"'dict' object has no attribute", "It is a dict. Its values are read with square brackets and the key in quotes."),
    (r"'(?!NoneType|int|float|function|method|type|set|generator|builtin)[\w.]+' object is not subscriptable", "It is an object. Its parts are read with a dot, like thing.name."),
    (r"string indices must be integers", "It is a text here, and not a dict. json.loads makes a dict out of a JSON text; and a loop over a dict hands out its keys."),
    (r"BaseModel\.__init__\(\) takes 1 positional argument", "A class of pydantic takes its values by name. Two stars in front of a dict hand each value over under its key: (**row)."),
    (r"Decorators defined with incorrect fields", "The name in @field_validator(...) has to be one of the fields of this class."),
]


def hint(said: str) -> str:
    """One more sentence for an error that a beginner cannot act on, or nothing."""
    return next((" " + text for pattern, text in HINTS if re.search(pattern, said)), "")


def explain(e: BaseException) -> str:
    """What went wrong, for the learner: the error's own words, and the line of their own file that has to change."""
    if isinstance(e, Told):
        return str(e)
    here, said = os.getcwd() + os.sep, _said(e)
    slow = (str(e) or f"was still running after {SECONDS} seconds, so it may never end") if isinstance(e, TooLong) else ""
    if isinstance(e, SyntaxError) and str(e.filename).startswith(here):
        return (f"Python cannot read {e.filename[len(here):]}. {type(e).__name__} in line {e.lineno}: {e.msg}: `{(e.text or '').strip()}`. Look at this "
                "line and at the one above it. Nothing in the file runs until that is repaired.")
    own = [f for f in traceback.extract_tb(e.__traceback__) if f.filename.startswith(here) and "/_checks/" not in f.filename]
    top = [f for f in own if f.name == "<module>"]
    if top:  # a line of the file itself fails while the file is read, so no function in it can be tried
        f, last = top[-1], own[-1]
        inside = "" if last is f else f" (it happens in {last.filename[len(here):]}, line {last.lineno}: `{(last.line or '').strip()}`)"
        asked = (" During Check a pretend model answers, and it only says \"Hello from the fake model.\", so a line that asks the model can fail here "
                 "although it works in your terminal.") if model and model.chat_requests else ""
        plus = " In a pattern, + repeats what stands before it. A real plus sign is written \\+." if "nothing to repeat" in said and "+" in (f.line or "") else ""
        return (f"line {f.lineno} of {f.filename[len(here):]} stops the file, so nothing in it can be checked: `{(f.line or '').strip()}`. "
                f"It {slow or 'gives ' + said}{inside}.{hint(said)}{plus}{asked} Fix this line. If it only tries your code, remove it, or move it under "
                "`if __name__ == \"__main__\":` at the end.")
    if own:
        f = own[-1]
        return f"your code {slow or 'stopped with ' + said} ({f.filename[len(here):]}, line {f.lineno}: `{(f.line or '').strip()}`).{hint(said)}"
    if m := re.search(r"cannot import name '(\w+)' from '(\w+)'|module '(\w+)' has no attribute '(\w+)'", str(e)):
        name, module = (m[1], m[2]) if m[1] else (m[4], m[3])
        return f"{module}.py has no {name}. Keep the names that the file had at the start of the chapter."
    if isinstance(e, ModuleNotFoundError):
        return f"the file {e.name}.py is missing from this chapter's folder."
    if "unpack" in str(e):
        n = {"2": "two", "3": "three", "4": "four"}.get((re.search(r"expected (\d)", str(e)) or [0, "2"])[1], "several")
        return f"a function must give back {n} things together, as the task says (like `return first, second`), and yours gave back something else."
    if isinstance(e, TypeError) and re.search(r"positional argument|keyword argument|required argument", str(e)):
        return f"a function takes other values than at the start of the chapter: {str(e).splitlines()[0]}. Keep its parameters."
    return f"the check could not use what your code gave back ({said}). Compare its form with the task: a number, a text, a list, a dict?"


def task(name: str, check, after=None) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only. `after` is for a task that uses the code of the
    chapter's first task: (that task, what it wrote). While the first task is wrong, a failure here names it."""
    global _after
    _after = after
    signal.signal(signal.SIGALRM, _ring)
    signal.alarm(SECONDS)
    try:
        check()
    except (Exception, SystemExit, TooLong) as e:  # noqa: BLE001
        why = explain(e)
        if why.startswith(("line ", "Python cannot read ", "the file ")):  # the whole file is the problem, for both tasks
            _after = None
        failed(name, why)
    finally:
        signal.alarm(0)
        _after = None

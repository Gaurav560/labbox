"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import json
import os
import re
import sys
import traceback


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def failed(task: str, message: str, expected=None, actual=None) -> None:
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
    print("@@RESULT " + json.dumps(result), flush=True)


def _own_file(path) -> str:
    """The name of one of the learner's files (the check runs in a copy of the chapter's folder), or "" for any other file."""
    here, path = os.path.realpath(os.getcwd()), os.path.realpath(path or "")
    inside = path.startswith(here + os.sep)
    return os.path.relpath(path, here) if inside and not path.startswith(os.path.join(here, "_checks")) else ""


def stopped(e: BaseException) -> str:
    """An unexpected error, told so that the learner knows which line of which file to look at."""
    text = (str(e).strip().splitlines() or [""])[0]
    error = f"{type(e).__name__}: {text}" if text else type(e).__name__
    name = getattr(e, "name", None) if type(e) is NameError else None
    if name and (os.path.exists(f"{name}.py") or name in sys.stdlib_module_names):
        error += f" (the file uses {name} without importing it: write  import {name}  at the top of the file)"
    if isinstance(e, SyntaxError) and _own_file(e.filename):
        code = (e.text or "").strip()
        braces = (" In an f-string every single { opens a place for a Python value; a curly bracket that should stay in the text is written twice, {{ and }}."
                  if "f-string" in e.msg else "")
        return (f"Python cannot read {_own_file(e.filename)}, so nothing in it could be tried. The error is {type(e).__name__}: {e.msg}, at line "
                f"{e.lineno}" + (f": {code}" if code else "") + f". Repair this line (sometimes the mistake is in the line above it).{braces}")
    own = [f for f in traceback.extract_tb(e.__traceback__) if _own_file(f.filename)]
    loading = [f for f in own if f.name == "<module>"]  # an error while the file itself is being loaded, not in a call of the check
    if loading:
        f = loading[-1]
        return (f"line {f.lineno} of your {_own_file(f.filename)} stops the file while Python loads it, before the check can try your code: "
                f"{f.line}   The error is {error}. Fix this line or remove it. (A line that only tries your code can stay if it "
                "stands under  if __name__ == \"__main__\":  because then it runs only when you start the file yourself.)")
    if own:
        f = own[-1]
        return f"your code stopped with {error}. It happened in line {f.lineno} of {_own_file(f.filename)}: {f.line}"
    return f"the check stopped with {error}"


def said_no(e: BaseException) -> bool:
    """True if the learner's code raised this error on purpose: its last line is a raise. (A refusal should often be an answer instead.)"""
    return (traceback.extract_tb(e.__traceback__)[-1].line or "").startswith("raise")


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        failed(name, stopped(e))


# An answer that sends the reader to a person. People have many words for the person, for what to do with the matter, and for the yes.
PERSON = (r"(?:persons?|people|humans?|some(?:body|one)|nobody|no one|one of us|operators?|(?:your |the )?team|colleagues?|managers?|supervisors?|engineers?|admin\w*|officers?|harbou?r ?master|maintainers?|reviewers?|staff|"
          r"desk|office|planners?|leaders?|leads?|developers?|owners?|boss|department|security)")
BRING = r"(?:propos\w*|suggest\w*|submit\w*|recommend\w*|request\w*|draft\w*|hand\w*|bring|raise|file|report\w*|ask\w*|tell|give|get|explain\w*|describe|escalate|put|have|talk|speak|turn|call|contact|pass|leave|write down|put forward|let|responsib\w*)"
YES = r"(?:app?rov\w*|review\w*|sign\w*[- ]?off|permission|consent|confirm\w*|authori[sz]\w*|release\w*|grant\w*|yes|ok(?:ay)?|decide\w*|decision|vet(?:s|ted|ting)?|audit\w*|clear(?:s|ed|ance)?|check\w*|look\w*|verif\w*|inspect\w*|examin\w*|add)"


def to_a_person(text) -> bool:
    """"Propose the change, a person will approve it", "ask a colleague to vet it", "submit it for review"; but not "this is not allowed"."""
    has = lambda words: re.search(rf"\b{words}\b", str(text), re.I) is not None
    return bool(re.search(r"propos|app?rov", str(text), re.I)) or has(PERSON) or has(BRING) and has(YES)


def to_somebody_perhaps(text) -> bool:
    """An answer of a whole sentence that says what is needed or what comes first, in words that to_a_person does not know: "this needs an authorisation that you don't have"."""
    return len(str(text).split()) > 5 and bool(re.search(r"\b(?:needs?|requires?|must|(?:has|have) to|once|after|first|before|alone|authori[sz]\w*)\b|\bon (?:my|your|its) own\b|\bby yourself\b", str(text), re.I))


def not_sure(what: str) -> str:
    """The remark for a passing answer that this check could not judge."""
    return f" One thing to look at: Check is not sure that your error tells the model what happens next. A good one says: {what}. If yours says that in words of its own, all is well."

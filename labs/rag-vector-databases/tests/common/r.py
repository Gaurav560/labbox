"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import importlib
import json
import os
import re
import signal
import time
import traceback
from functools import lru_cache
from pathlib import Path

READ_SECONDS = 60          # for reading the learner's file, with any lines at its bottom that try something
TASK_SECONDS = 60          # for one task; run_checks.sh stops everything after 200 seconds
WHEN = ""                  # what the check is trying now, see trying()


class StillRunning(Exception):
    """The learner's code was stopped because it ran for too long or took too much memory."""


def memory_nearly_full() -> bool:
    """True when this process holds more than three quarters of the memory that the machine has."""
    try:
        limit = int(Path("/sys/fs/cgroup/memory.max").read_text())
        held = int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError):          # no limit set
        return False
    return held > 0.75 * limit


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def trying(what: str) -> None:
    """Says what the check tries next, for example "in the call top_k(q, m, k=10) with 3 rows". When the learner's code stops
    with an error there, the message names this case: an error alone does not say which input it met."""
    global WHEN
    WHEN = what


def failed(task: str, message: str, expected=None, actual=None) -> None:
    if re.fullmatch(r"(a )?None(Type)?(: None)?", str(actual)) and expected is not None:
        message += " (None is what a function gives back when it ends without a return.)"
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
    print("@@RESULT " + json.dumps(result), flush=True)


def limited(seconds: int, work):
    """Runs work(), and stops it with StillRunning when it takes longer, or when it fills the memory. So a loop that never ends gets a
    message with its line, too, and does not take the other task with it. One limit may stand inside another one."""
    end = time.monotonic() + seconds

    def ring(signum, frame):
        if time.monotonic() > end:
            raise StillRunning(f"it was still running after {seconds} seconds, so it may never end")
        if memory_nearly_full():
            raise StillRunning("it was filling up the whole memory. Is there a loop that adds to a list and never ends, or a very large array?")
    before = signal.signal(signal.SIGALRM, ring)
    timer = signal.setitimer(signal.ITIMER_REAL, 0.5, 0.5)     # the timer of a limit around this one, or (0, 0)
    try:
        return work()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)
        signal.setitimer(signal.ITIMER_REAL, *timer)


def own_lines(e: BaseException) -> list:
    """The lines of the learner's own files that the error went through, the outermost first."""
    return [f for f in traceback.extract_tb(e.__traceback__) if os.path.dirname(f.filename) == os.getcwd()]


def error_text(e: BaseException) -> str:
    if isinstance(e, SystemExit):
        return "it ends the program (exit)"
    if isinstance(e, StillRunning):
        return str(e)
    if isinstance(e, EOFError):
        return "it waits for somebody to type something (input), and nobody can do that during Check"
    text = (str(e).splitlines() or [""])[0][:220]
    if isinstance(e, NotImplementedError):
        return f"NotImplementedError: {text} (it calls a function that you have not written yet)"
    return f"{type(e).__name__}: {text}" if text else type(e).__name__


def unreadable(name: str) -> str | None:
    """Reads one of the learner's files, as Python does for every import. A line that stops it (often a line at the bottom that
    tries a function) stops the whole file, so the message is about this line and not about a task."""
    try:
        limited(READ_SECONDS, lambda: importlib.import_module(name))
    except SyntaxError as e:
        line = (e.text or "").strip()
        return (f"Python cannot read {os.path.basename(e.filename or name + '.py')}, so Check cannot use anything in it. It stops at line {e.lineno}: {line[:160]}   "
                f"The error: {type(e).__name__}: {e.msg}. The mistake is in this line or just above it.")
    except BaseException as e:  # noqa: BLE001
        mine = own_lines(e)
        here = [f for f in mine if f.name == "<module>"]
        if not here:
            return f"{name}.py cannot be read. The error: {error_text(e)}"
        deeper = mine[-1] if mine[-1].name != "<module>" and not isinstance(e, NotImplementedError) else None
        inside = f" (it happens in {deeper.name}, line {deeper.lineno}: {deeper.line[:120]})" if deeper else ""
        return (f"line {here[-1].lineno} of {os.path.basename(here[-1].filename)} stops the whole file, so Check cannot use anything in it. "
                f"The line: {here[-1].line[:160]}   Its error: {error_text(e)}{inside}. Fix this line or remove it, then press Check again.")
    return None


@lru_cache(maxsize=1)
def stopped_by() -> str | None:
    """What stops one of the files that every task of the chapter needs, or None. They are read once."""
    for name in ("fieldbook", "app"):
        if not os.path.exists(name + ".py"):
            continue
        if name == "app":
            import uvicorn

            def run(*args, **kwargs):
                raise RuntimeError("this starts a server while the file is still being read. The command in the lesson starts the service")
            uvicorn.run = run
        why = unreadable(name)
        if why:
            return why
    return None


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    if stopped_by():
        return failed(name, stopped_by())
    trying("")
    try:
        limited(TASK_SECONDS, check)
    except NotImplementedError as e:
        other = str(e).removeprefix("task ")
        if other and other != name:
            failed(name, f"this task uses the function of the task {other}, which is not written yet. Finish {other} "
                         "first, then press Check again.")
        else:
            failed(name, "this function is not written yet: it still raises NotImplementedError. Replace the TODO and "
                         "the raise line with your code.")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        mine = own_lines(e)
        when = f"   It happened {WHEN}." if WHEN else ""
        if isinstance(e, (StillRunning, SystemExit)):
            where = f" (line {mine[-1].lineno} of {os.path.basename(mine[-1].filename)}: {mine[-1].line})" if mine else ""
            why = error_text(e)
            failed(name, f"your function did not come back{where}: {why}" + ("" if why.endswith("?") else ".") + when)
        else:
            text = (str(e).splitlines() or [""])[0]
            kth = re.fullmatch(r"kth\(=(\d+)\) out of bounds \((\d+)\)", text)
            if kth:                                    # np.argpartition asked for a place that does not exist
                when += f" NumPy counts places from 0, so the last of {kth[2]} values has the place {int(kth[2]) - 1}."
            gone = re.match(r"module '(fieldbook|app)' has no attribute '(\w+)'", text)
            if gone:
                failed(name, f"{gone[1]}.py has no {gone[2]} any more. Was it renamed or deleted? Check looks for it under this name.")
            elif not mine and "object is not callable" in text:
                failed(name, f"the function's name now means something else ({text}). Is there a line further down in your file that puts a result under the "
                             "same name, like  score = score(...) ? Give the result another name.")
            elif mine:
                first, deep = mine[0], mine[-1]
                inside = f"   It happens in {deep.name}, line {deep.lineno}: {deep.line[:120]}" if deep is not first else ""
                failed(name, f"line {first.lineno} of {os.path.basename(first.filename)} stopped with {type(e).__name__}: {text[:220]}   The line: {first.line[:160]}{inside}{when}")
            elif isinstance(e, TypeError) and "argument" in text:
                failed(name, f"Check calls your function the way the lesson does, and that failed: {text[:220]}. Leave the first line of the function, "
                             "with its name and its inputs, as it was.")
            else:
                failed(name, f"Check could not work with what your function gave back ({type(e).__name__}: {text[:220]}). Print the result yourself "
                             "and compare it with the one in the lesson." + when)


def close(a, b, tol=1e-4) -> bool:
    return abs(float(a) - float(b)) <= tol

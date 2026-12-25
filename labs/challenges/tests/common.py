"""Shared by the checks of all challenges, the daily (d..) and the weekly ones (w..): starts the learner's file, tries it on
many inputs and says what went wrong.

    judge(task, work)      runs work() and prints its one @@RESULT line. work returns the text for a pass, or raises Wrong.
    find(file, name)       the learner's function or class. A Wrong says what is in the way: no file, a syntax error, another name.
    call(fn, *args)        its answer. A loop without an end is stopped; an error becomes a Wrong that names the line.
    expect(got, want, ..)  compares an answer with the right one. True is not 1, but 3.0 is 3: that one gets a remark.
    check(task, ...)       all of it for a challenge that is one function: Cases, and what to say about the typical slips.

A message says what was called, what came out and what should have, then the cause when it is known, in one or two plain
sentences. It never shows the solution, and it never guesses ("you forgot the return"): the helpers below read the learner's
code first. A message is one paragraph, and the app shows `this` as code.

Fair: what the task's text allows, passes. A harmless extra passes too, and the message for the pass says what to tidy up."""
import ast
import builtins
import contextlib
import copy
import difflib
import importlib.util
import inspect
import json
import keyword
import os
import re
import resource
import select
import signal
import sys
import textwrap
import threading
import time
import traceback
import types

sys.dont_write_bytecode = True

W = "/check/workspace"
SECONDS = 1  # of work for one call. A right answer needs a few thousandths of one; a long input may ask for more.
PATIENCE = 45  # seconds on the clock for a whole check: for what neither works nor ends (a sleep, a thread, a wait)
MEMORY = 400 * 1024 * 1024  # for the learner's code; the machine of a check has 512 MB
PRINTED = 20_000  # bytes of what the learner's code prints; the app shows the last 4,000 characters


class Wrong(Exception):
    """Not right yet. want and got, when given, stand in two boxes below the message."""

    def __init__(self, message: str, want: str | None = None, got: str | None = None):
        super().__init__(message.strip())
        self.want, self.got = want, got


class NeverEnds(BaseException):
    """Raised inside the learner's code when it goes on and on. No Exception, so that `except Exception:` cannot swallow it."""


CRASH = (Exception, SystemExit, NeverEnds)  # SystemExit: exit() in the learner's code is no reason to end the check


def words(*parts: str) -> str:
    """The parts that are there, one behind the other, as one paragraph."""
    return " ".join(p.strip() for p in parts if p and p.strip())


# ---------- one result, whatever the learner's code does ----------

_pipe = None  # where the process with the learner's code tells the other one what it is doing


def judge(task: str, work) -> None:
    """Runs work() in a process of its own and prints its result. The learner's code can end a process, fill the memory or hang
    where no signal reaches it: then this process is still here to say so. What it prints comes through here as well: only the end
    of it is passed on (a loop without an end can print a hundred megabytes in a second), and a result line in it is none."""
    global _pipe
    sys.stdout.flush()
    ear, mouth = os.pipe()
    page, pen = os.pipe()
    child = os.fork()
    if not child:
        os.dup2(pen, 1)
        os.dup2(pen, 2)
        _pipe = mouth
        verdict = _verdict(work)
        with contextlib.suppress(Exception):  # the learner's code may have closed them
            sys.stdout.flush()
            sys.stderr.flush()
        _tell(result=verdict)
        os._exit(0)
    os.close(mouth)
    os.close(pen)
    ends, rest, printed, doing, result, late, until = [ear, page], b"", b"", "", None, False, time.monotonic() + PATIENCE
    while result is None and ear in ends:
        ready = select.select(ends, [], [], max(0, until - time.monotonic()))[0]
        if not ready or time.monotonic() > until:
            late = True
            os.kill(child, signal.SIGKILL)
            break
        for end in ready:
            piece = os.read(end, 65536)
            if not piece:
                ends.remove(end)
            elif end == page:
                printed = (printed + piece)[-PRINTED:]
            else:
                *lines, rest = (rest + piece).split(b"\n")
                for line in map(json.loads, lines):
                    doing, result = line.get("doing", doing), line.get("result", result)
    while page in ends and select.select([page], [], [], 0)[0] and (piece := os.read(page, 65536)):
        printed = (printed + piece)[-PRINTED:]
    status = os.waitpid(child, 0)[1]
    if printed:
        print(("... (only the end of it)\n" if len(printed) == PRINTED else "") + printed.decode(errors="replace").replace("@@", "@ @").rstrip("\n"))
    result = result or {"passed": False, "message": _gone(doing, late, status)}
    print("@@RESULT " + json.dumps({"task": task, **result}), flush=True)


def _tell(**what) -> None:
    if _pipe is not None:
        os.write(_pipe, json.dumps(what).encode() + b"\n")


def _verdict(work) -> dict:
    signal.signal(signal.SIGVTALRM, _time_is_up)
    _memory(MEMORY)
    threading.stack_size(1024 * 1024)  # and not 8 MB, so that there is room for as many threads as the machine allows
    try:
        return {"passed": True, "message": work() or "ok"}
    except Wrong as w:
        _to_output(w.__cause__)
        boxes = {} if w.want is None else {"expected": w.want, "actual": w.got}
        return {"passed": False, "message": str(w), **boxes}
    except Exception as e:
        traceback.print_exception(e)
        return {"passed": False, "message": "Something went wrong in this check itself. That is our mistake, not yours: the reason is in Output. "
                "Please press Check again, and tell us if it stays."}


def _memory(most: int | None) -> None:
    """How much memory this process may take from now on. None: as much as there is. It is the memory for data that counts (RLIMIT_DATA), and not
    every address (RLIMIT_AS): a thread reserves 70 MB of addresses and uses almost nothing, so the sixth thread of a right answer was refused."""
    hard = resource.getrlimit(resource.RLIMIT_DATA)[1]
    with contextlib.suppress(ValueError, OSError):  # where this is not allowed, the machine's own limit has to do
        resource.setrlimit(resource.RLIMIT_DATA, (most or hard, hard))


def _to_output(e: BaseException | None) -> None:
    """The traceback, from the learner's own file on, for the Output of the check."""
    if e is None or isinstance(e, (NeverEnds, SyntaxError)):
        return
    tb = e.__traceback__
    while tb and not tb.tb_frame.f_code.co_filename.startswith(W):
        tb = tb.tb_next
    with contextlib.suppress(Exception):
        sys.stdout.flush()  # first what the learner's code has printed, and then this
    print("".join(traceback.format_exception(type(e), e, tb)).replace(W, "/workspace"), file=sys.stderr)


def _gone(doing: str, late: bool, status: int) -> str:
    """The learner's process ended without an answer. Why?"""
    where = code(doing) if doing else "Your code"
    if late:
        return (f"{where} was still not finished after {PATIENCE} seconds, so we stopped it. Look for a loop that has no way out, or for a line "
                "that waits for something.")
    if os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL:
        return f"{where} filled the whole memory, so it was stopped. Look for a list or a text that grows without an end."
    if os.WIFSIGNALED(status):
        return f"{where} made Python itself crash. The usual reason is a function that calls itself again and again without coming to an end."
    return f"{where} ended the whole program. A function gives back its answer, or raises an error: it never ends the program."


# ---------- a loop that never ends ----------

def _time_is_up(signum, frame) -> None:
    """Comes when the work of one call takes too long. It counts the work of the processor and not the time on the clock, so a busy
    computer never stops a right answer. Stops the learner's code, and leaves the check itself alone."""
    places = []
    while frame:
        if frame.f_code.co_filename.startswith(W):
            places.append((frame.f_code.co_filename, frame.f_lineno))
        frame = frame.f_back
    if places:
        raise NeverEnds(_which_loop(places))


def _which_loop(places: list[tuple[str, int]]) -> str:
    """The learner's loops that were running, and what to do about them. places: (file, line), from the inside out."""
    loops = {}
    for path, line in dict.fromkeys(places):
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            loops |= {n.lineno: text.splitlines()[n.lineno - 1].strip() for n in ast.walk(ast.parse(text))
                      if isinstance(n, (ast.For, ast.While)) and n.lineno <= line <= n.end_lineno}
        except (OSError, SyntaxError, ValueError):
            pass
    if not loops:
        return f"It was busy in line {places[0][1]}. Look for a loop that has no way out."
    lines = sorted(loops)
    where = f"The loop in line {lines[0]} ({code(loops[lines[0]])})" if len(lines) == 1 else (
        f"One of the loops in lines {', '.join(map(str, lines[:-1]))} and {lines[-1]}")
    if all(first.startswith("for") for first in loops.values()):
        return f"{where} goes round and round: its body makes the list longer that it goes through. Put the new items into another list."
    return (f"{where} goes round and round. A while loop ends when its condition becomes false, or at a break or a return. Which line in "
            "the loop brings that end closer, on every lap?")


def _watched(fn, args=(), named=None, seconds: float = SECONDS):
    """fn(*args), stopped when it works longer than that."""
    signal.setitimer(signal.ITIMER_VIRTUAL, seconds, SECONDS)  # and again, for code that swallows every error
    try:
        return fn(*args, **(named or {}))
    except MemoryError:
        _memory(None)  # some room, to be able to say so
        raise
    finally:
        signal.setitimer(signal.ITIMER_VIRTUAL, 0)


# ---------- the learner's file ----------

def load(file: str):
    """Runs the learner's file (d01-run-length/squeeze.py) as the terminal does, from inside its own folder. The module, or a Wrong."""
    path = os.path.join(W, file)
    folder, name = os.path.split(path)
    if not os.path.isfile(path):
        raise Wrong(_no_file(file, folder, name))
    sys.path[:] = [folder] + [p for p in sys.path if not p.startswith(W)]
    os.chdir(folder)
    sys.modules.pop("common", None)  # a learner may have a common.py too, and wants that one
    sys.modules["__main__"] = types.ModuleType("__main__")  # `from __main__ import ...` in the learner's file finds none of the check's own code
    spec = importlib.util.spec_from_file_location(name[:-3], path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    _tell(doing=f"python3 {name}")
    try:
        _watched(spec.loader.exec_module, [module], seconds=3)  # there may be tests of the learner's own at the end of the file
        return module
    except SyntaxError as e:
        raise Wrong(_syntax(e, folder, name)) from None
    except CRASH as e:
        raise Wrong(_stopped(path, e)) from e


def _no_file(file: str, folder: str, name: str) -> str:
    here = sorted(f for f in os.listdir(folder) if f.endswith(".py")) if os.path.isdir(folder) else []
    near = difflib.get_close_matches(name.lower(), [f.lower() for f in here], 1)
    return words(f"Could not find {file} in your workspace.", near and
                 f"There is a {next(f for f in here if f.lower() == near[0])} in that folder: the name has to be exactly {name}.")


def _syntax(e: SyntaxError, folder: str, name: str) -> str:
    where = os.path.basename(e.filename) if e.filename and e.filename.startswith(folder) else name
    line = (e.text or "").strip()
    return words(f"{where} has a syntax error" + (f" in line {e.lineno}" if e.lineno else "") + (f", {code(line)}" if line else "")
                 + f", so Python cannot run it yet. It says: {_sentence(e.msg or '')}", _syntax_tip(e))


def _syntax_tip(e: SyntaxError) -> str:
    """What to do about a syntax error whose message leads the wrong way, or an empty text."""
    line = e.text or ""
    first = (re.findall(r"^\s*([A-Za-z]+)", line) or [""])[0]
    if first != first.lower() and first.lower() in keyword.kwlist:
        return f"Python's own words have small letters: `{first.lower()}`, and not `{first}`."
    if re.search(r"\belse +if\b", line) and not re.search(r"\belse +if\b.*\belse\b", line):
        return "In Python, `else if` is one word: `elif`."
    if re.search(r"=>|=<", line):
        return "The `=` stands behind the other sign: `>=` and `<=`."
    if re.search(r"\b(and|or) +(<|>|==|!=)", line):
        return "Behind `and`, and behind `or`, a whole question begins again, with the name in it."
    if re.search("[\u2018\u2019\u201c\u201d]", line):
        return "These are printed quotes, as web pages and chats make them. Code needs the straight ones: \" or '."
    if "&&" in line or "||" in line:
        return "Python writes these two as words: `and`, `or`."
    if re.match(r"\s*(def|if|elif|else|for|while|class)\b.*\{\s*$", line):
        return "Python has no curly braces around a block. The line ends with a colon, and the lines below it are indented."
    if re.search(r"\w(\+\+|--)\s*$", line):
        return "Python has no `++` and no `--`. Adding one is written `+= 1`."
    if (e.msg or "").startswith("expected 'else' after 'if' expression"):
        return "In a list comprehension, the if that leaves things out stands at the very end, after the for part, and has no else."
    return ""


def _stopped(path: str, e: BaseException) -> str:
    """The file stopped before anything in it could be tried, often at a try-out line of the learner's own."""
    name = os.path.basename(path)
    frame = next((f for f in traceback.extract_tb(e.__traceback__) if f.filename == path), None)
    if frame is None:
        return f"{name} stops before your code could be tried. Python says: {_python_says(e)} Run `python3 {name}` in the terminal to see where."
    where = f"line {frame.lineno}, {code(frame.line)}"
    if isinstance(e, NeverEnds):
        return (f"{name} never comes to an end, so your code could not be tried yet. {e} If you added it to try something out, delete it. Then "
                "press Check again.")
    if isinstance(e, SystemExit):
        return f"{name} ends at {where}, before your code could be tried: that line stops the whole program. Take it out and press Check again."
    if isinstance(e, EOFError):
        return (f"{name} waits at {where}, for somebody to type something, and during a check nobody is at the keyboard. A function gets its "
                "values from its parameters. Take `input()` out and press Check again.")
    start = f"{name} stops at {where}, so your code could not be tried yet. Python says: {_python_says(e)}"
    if isinstance(e, ImportError):
        return words(start, plain_words(e))
    if frame.line.startswith(("def ", "class ", "@")):
        return words(start, plain_words(e) or "Repair that line first.")
    return words(start, "Did you add that line to try something out? Delete it, or put a `#` in front of it, and press Check again.")


def find(file: str, name: str, what: str = "function"):
    """The learner's function (or class) with this name, out of <folder>/<file>.py."""
    thing = getattr(load(file), name, None)
    if callable(thing):
        return thing
    with open(os.path.join(W, file), encoding="utf-8") as f:
        raise Wrong(_no_such(ast.parse(f.read()), os.path.basename(file), name, what, thing))


def _no_such(tree, file: str, name: str, what: str, thing) -> str:
    kinds, word = ((ast.FunctionDef, ast.AsyncFunctionDef), "def") if what == "function" else ((ast.ClassDef,), "class")
    start = f"No {what} named `{name}` was found in {file}."
    if thing is not None:
        return f"{start} The last thing with that name is a value, {show(thing, 60)}. Give the value another name."
    for outer in ast.walk(tree):
        if not isinstance(outer, ast.Module) and any(isinstance(n, kinds) and n.name == name for n in getattr(outer, "body", None) or []):
            around = f"{'class' if isinstance(outer, ast.ClassDef) else 'function'} {outer.name}" if hasattr(outer, "name") else (
                f"{type(outer).__name__.lower()} in line {outer.lineno}")
            return f"{start} Its `{word}` line stands inside the {around}. Start it at the very left."
    if not tree.body:
        return f"{file} is empty. Did you save it?"
    there = [n.name for n in tree.body if isinstance(n, kinds)]
    near = difflib.get_close_matches(name, there, 1, 0.5) or (there if len(there) == 1 else [])
    return words(start, f"There is one called `{near[0]}`: give it the name from the task." if near else
                 f"Check the spelling of the line that begins with `{word}`." if there else f"There is no {what} in it at all.")


# ---------- calling it ----------

def say(name: str, args) -> str:
    """The call the way the lesson writes it, ready to be tried in the terminal: squeeze("AAB")"""
    return f"{name}({', '.join(show(a) for a in args)})"


def call(fn, *args, said: str = "", seconds: float = SECONDS, late: str = ""):
    """The answer of fn(*args). What goes wrong becomes a Wrong whose message begins with `said`, the call as the learner would write it.
    The error itself is its __cause__. late: what to say about code that is too slow for a long input."""
    said = said or say(getattr(fn, "__name__", "the function"), args)
    _tell(doing=said)
    try:
        return _watched(fn, args, seconds=seconds)
    except NeverEnds as e:
        raise Wrong(late or f"Not yet: {code(said)} never came to an end, so we stopped it. {e}") from e
    except CRASH as e:
        raise Wrong(crashed(said, e, fn)) from e


def crashed(said: str, e: BaseException, fn=None, tip: str = "") -> str:
    """The message for an error in the learner's code: what Python says, the line, and what to do about it."""
    if isinstance(e, SystemExit):
        return (f"Not yet: {code(said)} ends the whole program with `exit()`. A function gives back its answer, or raises an error, and the code that "
                "called it decides what happens next.")
    if isinstance(e, EOFError):
        return (f"Not yet: {code(said)} waits for somebody to type something, with `input()`, and during a check nobody is at the keyboard. A "
                "function gets its values from its parameters.")
    if type(e).__name__ == "BdbQuit":
        return "There is still a `breakpoint()` in your code. It waits for you to type, and during a check nobody is at the keyboard. Take that line out."
    if inspect.isfunction(fn) and isinstance(e, TypeError) and not _line_of(e):
        return f"Not yet: the task calls {code(said)}, and your `def` line takes other values: `{fn.__name__}{inspect.signature(fn)}`."
    return words(f"Not yet: {code(said)} raised {_python_says(e)}", _line_of(e), tip or plain_words(e, fn))


def _python_says(e: BaseException) -> str:
    """The last line of the terminal about this error, with Python's own hint (Did you mean: 'total'?)."""
    return _sentence(traceback.format_exception_only(e)[-1].splitlines()[0].replace(W, "/workspace"))


def _line_of(e: BaseException) -> str:
    """The line in the learner's own file that an error came from."""
    frame = next((f for f in reversed(traceback.extract_tb(e.__traceback__)) if f.filename.startswith(W)), None)
    return f"That happened in line {frame.lineno} of {os.path.basename(frame.filename)}, {code(frame.line)}." if frame else ""


def _sentence(text: str) -> str:
    text = text.strip().rstrip(":").strip()
    return text if text.endswith((".", "?", "!")) else text + "."


# ---------- comparing answers ----------

def show(value, most: int = 200) -> str:
    """A value the way the lesson writes it: texts in double quotes (so a call can be pasted into the command of the lesson), and long
    things cut, with their length."""
    if isinstance(value, str):
        text = repr(value)
        text = f'"{text[1:-1]}"' if '"' not in value else text
        return text if len(text) <= most else f"{text[:most // 2]}...{text[0]} ({len(value):,} characters)"
    if type(value) in (list, tuple, set, frozenset) and value:
        items = [show(v, most) for v in list(value)[:60]]
        left, right = {list: "[]", tuple: "()", set: "{}", frozenset: ("frozenset({", "})")}[type(value)]
        whole = ", ".join(items) + ("," if type(value) is tuple and len(value) == 1 else "")
        if len(value) <= 60 and len(whole) <= most * 2:
            return left + whole + right
        while len(items) > 1 and len(", ".join(items)) > most // 2:
            items.pop()
        return f"{left}{', '.join(items)}, ...{right} ({len(value):,} items)"
    if type(value) is dict and value and len(value) <= 60:
        return "{" + ", ".join(f"{show(k, most)}: {show(v, most)}" for k, v in value.items()) + "}"
    try:
        text = re.sub(r" at 0x[0-9a-f]+", "", repr(value))
    except Exception:  # an object of the learner's own, with a slip in its __repr__
        text = f"<{type(value).__name__} object>"
    return text if len(text) <= most * 2 else text[:most] + "..."


def code(text: str) -> str:
    """The text as the app shows code, unless it has a backtick of its own."""
    return text if "`" in text else f"`{text}`"


def same(got, want) -> bool:
    """The right answer? 3.0 is 3, one number in two forms. True is not 1: who asks yes or no wants True or False."""
    if isinstance(got, bool) != isinstance(want, bool):
        return False
    try:
        return bool(got == want)
    except Exception:
        return False


def expect(got, want, said: str, tip: str = "", fn=None) -> str:
    """Raises a Wrong when got is not the right answer to the call `said`. Gives back a remark for the pass, mostly an empty text.
    tip: the cause, when the check knows it. fn: the learner's function, so that the reason for a None can be read in its code."""
    if same(got, want):
        return (f"One small thing: {code(said)} gives {got!r}, with a decimal point, and the task's answer is the whole number {want}. `/` always "
                "makes such a number, and `//` keeps it whole.") if type(got) is float and type(want) is int else ""
    tip = kind_tip(got, want) or tip or text_slip(got, want) or (none_tip(fn) if got is None and fn else "")
    raise Wrong(words(f"Not yet: {code(said)} gave {code(show(got))}, but it should be {code(show(want))}.", tip), show(want), show(got))


def kind_tip(got, want) -> str:
    """The tip for an answer of the wrong kind (a text in place of a number, a tuple in place of a list), or an empty text."""
    asked = {str: "one text", list: "a list", tuple: "a tuple", int: "a number", float: "a number", dict: "a dictionary"}.get(type(want), "")
    if inspect.isroutine(got) or inspect.isclass(got):
        return "That is the function itself, not its answer. Brackets behind its name call it."
    if isinstance(want, bool):
        if isinstance(got, str) and got.lower() == str(want).lower():
            return f"With quotes it is a text. {want} without quotes is one of Python's two answers to a yes-or-no question."
        if got is not None and not isinstance(got, bool) and bool(got) == want:
            return f"That counts as {want}, but the task asks for True or False themselves. A comparison gives one of the two, and `bool(...)` makes one."
        return ""
    if isinstance(got, bool):
        return f"That is the answer to a yes-or-no question, and the task asks for {asked}." if asked else ""
    if want is None:
        return "With quotes it is a text. None is a value of its own, and stands without quotes." if isinstance(got, str) and got.lower() == "none" else ""
    if inspect.isgenerator(got) and asked and not isinstance(want, (list, tuple)):
        return f"`yield` hands out one value after the other, and the task asks for {asked}. Collect the pieces, and give all of it back with `return`."
    if (hasattr(got, "__next__") or isinstance(got, range)) and asked:
        return f"That hands its values out one by one, and the task asks for {asked}." + (
            f" `{type(want).__name__}(...)` makes one of it." if isinstance(want, (list, tuple)) else "")
    if isinstance(want, str):
        glued = isinstance(got, (list, tuple)) and all(isinstance(x, str) for x in got) and want in ("".join(got), " ".join(got))
        return "Those are the right pieces, one by one, and the task asks for one text. `join` puts them together." if glued else ""
    if isinstance(want, (int, float)):
        if isinstance(got, (list, set, tuple, frozenset)) and len(got) == 1 and same(next(iter(got)), want):
            return f"The right answer, but it still lies inside a {type(got).__name__}. Take it out before you give it back."
        try:
            return "That is a text, as its quotes show. Give back the number itself." if isinstance(got, str) and float(got) == want else ""
        except ValueError:
            return ""
    if isinstance(want, tuple) and not isinstance(got, tuple) and any(type(got) is type(part) and same(got, part) for part in want):
        return "That is one part of the answer. The task asks for all of them together, as a tuple."
    if isinstance(got, str) and asked:
        return (f"That is a text that only looks like {asked}. Give back the values themselves, without `str(...)` or an f-string."
                if got.startswith(("[", "(", "{")) else f"That is one text, and the task asks for {asked}.")
    if isinstance(got, dict) and asked:
        return f"That is a dictionary, and the task asks for {asked}."
    if isinstance(want, (list, tuple)):
        try:
            made = f"`{type(want).__name__}(...)` makes one of it."
            if list(got) == list(want):
                return f"The right values, but that is a {type(got).__name__}, and the task asks for {asked}. {made}"
            if want and all(isinstance(x, (list, tuple)) for x in want) and [list(x) for x in got] == [list(x) for x in want] and type(got) is type(want):
                inner = next((g, w) for g, w in zip(got, want) if type(g) is not type(w))
                return (f"The right values, but {code(show(inner[0]))} in there is a {type(inner[0]).__name__}, and the task asks for a "
                        f"{type(inner[1]).__name__}, {code(show(inner[1]))}.")
        except (TypeError, StopIteration):
            pass
    return ""


def text_slip(got, want) -> str:
    """The tip for a text that is almost right, or an empty text."""
    if not isinstance(got, str) or not isinstance(want, str):
        return ""
    if got.strip() == want:
        return f"Only a space or a line break {'at the end' if got.startswith(want[:1] or 'x') else 'in front'} is too many."
    if got.lower() == want.lower():
        return "The letters are right. Only small and capital ones are not where they should be."
    if got.strip("\"'") == want:
        return "Your text has quotes inside it as well. The ones in the task only show where the text starts and stops."
    if "{" in got and "{" not in want:
        return "The curly braces are still there: with an f in front of the first quote, Python puts the values in their place."
    return ""


# ---------- one function, many inputs ----------

class Case:
    """One call and its right answer. want=ValueError (or another error): the call has to raise it.

    tip    what to say when this input goes wrong and no better reason is known: why the right answer is what it is
    said   what the message calls it, for values that are too long to show
    slow   for a long input: what to say about an answer that is right and needs too long. Such cases are tried last.
    """

    def __init__(self, *args, want, tip: str = "", said: str = "", slow: str = "", seconds: int = 3):
        self.args, self.want, self.tip, self.said, self.slow = args, want, tip, said, slow
        self.seconds = seconds if slow else SECONDS


class Raised:
    """An error that a call ended with, in the place of its answer. (A function can also give back an error, and that is no raise.)"""

    def __init__(self, error: BaseException):
        self.error = error


def check(task: str, file: str, name: str, cases: list[Case], slips=(), done: str = "ok", keep: str = "", also=None, look=None) -> None:
    """The whole check of a challenge that is one function.

    cases   from the everyday input to the special ones. All of them are tried, and the learner reads about the first that goes wrong.
    slips   [(a wrong function, a sentence), ...]: what people typically get wrong, written down as code. When the learner's answers are
            those of a wrong function, the cause is known, and the sentence says it.
    done    what a pass teaches.
    keep    the task forbids to change what came in: the sentence for a function that does it all the same. Without it, that is a remark.
    also    also(args, got) -> a sentence, or an empty text: what the task asks for and the value alone does not show. Like keep, it goes on
            after "the answer is right, but".
    look    look(fn, args, got, want) -> a sentence, or an empty text: a cause that only the learner's code shows, or what everybody can see in
            the answer (a line that is too long). Learners often have two slips at once, and then no slip of the list fits."""
    judge(task, lambda: _check(file, name, cases, slips, done, keep, also, look))


def _check(file, name, cases, slips, done, keep, also, look) -> str:
    fn = find(file, name)
    short, long = [c for c in cases if not c.slow], [c for c in cases if c.slow]
    gave, bad, remarks, form = [], [], [], ""  # bad: (the case, or a sentence about an answer whose value is right, and the call)
    for case in short:
        args, said = copy.deepcopy(case.args), case.said or say(name, case.args)
        try:
            handed = call(fn, *args, said=said)
            got = kept(handed)
        except Wrong as w:
            if isinstance(w.__cause__, (NeverEnds, MemoryError)):  # the other inputs would only take long
                raise Wrong(words(str(w), gave and case.tip)) from w.__cause__  # other inputs came to an end: then it lies in this one
            handed = got = Raised(w.__cause__)
        gave.append(got)
        if not _right(got, case.want):
            bad.append((case, said))
        elif keep and args != case.args:
            bad.append((f"Not yet: the answer of {code(said)} is right, but {keep}", said))
        elif also and not isinstance(got, Raised) and (missing := also(args, handed)):
            bad.append((f"Not yet: the answer of {code(said)} is right, but {missing}", said))
        elif args != case.args:
            remarks.append("One thing to tidy up: your function changes the list that it is given, and whoever calls it may still need that list. "
                           "A copy, or `sorted(...)` in place of `.sort()`, leaves it alone.")
        elif not isinstance(got, Raised):
            form = form or expect(got, case.want, said)
    if bad:
        case, said = bad[0]
        if isinstance(case, str):
            raise Wrong(case)
        got, right = gave[short.index(case)], len(short) - len(bad)
        tip = _cause(fn, file, name, short, gave, slips, look, case, got)
        close = right >= 0.7 * len(short) and tip != ALWAYS_THE_SAME  # who always says False is right now and then, and not close
        _refuse(fn, case, said, got, tip, f"{right} of {len(short)} inputs come out right already." if close else "")
    for case in long:
        try:
            got = call(fn, *copy.deepcopy(case.args), said=case.said, seconds=case.seconds, late=words(
                f"Your answers are right, but {code(case.said)} was still at work after {case.seconds} seconds, so we stopped it.", case.slow))
        except Wrong as w:
            if isinstance(w.__cause__, RecursionError):
                raise Wrong(f"Your answers are right, but {code(case.said)} is too long for a function that calls itself: Python stops when about 1,000 "
                            "calls lie inside each other. A loop goes as far as you like.") from w.__cause__
            raise
        form = form or expect(got, case.want, case.said, case.tip, fn)
    return words(done, form, *dict.fromkeys(remarks))


def kept(value):
    """The value as it is now. The learner's code may go on changing a list that it has handed out: then an old answer looks like the last one."""
    if value is None or type(value) in (int, float, str, bool):
        return value
    try:
        return copy.deepcopy(value)
    except Exception:
        return value


ALWAYS_THE_SAME = "Your function gives this same answer for every input."


def _right(got, want) -> bool:
    if isinstance(got, Raised) or isinstance(want, type):
        return isinstance(got, Raised) and isinstance(want, type) and isinstance(got.error, want)
    return same(got, want)


def _refuse(fn, case, said: str, got, tip: str, count: str) -> None:
    """Raises the Wrong for a case that went wrong."""
    if isinstance(case.want, type) and isinstance(got, Raised):
        why = ("Behind `raise` stands an error, not a text: `raise ValueError(...)`." if "must derive from BaseException" in str(got.error) else
               f"`assert` always raises an AssertionError. Ask with `if`, and raise the {case.want.__name__} by its name." if isinstance(got.error, AssertionError)
               else tip or case.tip)
        raise Wrong(words(f"Not yet: {code(said)} should raise a {case.want.__name__}, and it raised {_python_says(got.error)}", _line_of(got.error),
                          why, count)) from got.error
    if isinstance(case.want, type):
        how = ("The word that brings an error on its way is `raise`. `return` only hands it over like any other value."
               if got is case.want or isinstance(got, case.want) else
               "That is only a text. The word that brings an error on its way is `raise`." if isinstance(got, str) and "error" in got.lower() else
               "`print` only shows a text to a person. The word that brings an error on its way is `raise`." if got is None and called(fn, "print") else "")
        raise Wrong(words(f"Not yet: {code(said)} gave {code(show(got))}, but it should raise a {case.want.__name__}.", how or tip or case.tip, count),
                    f"raises a {case.want.__name__}", show(got))
    if isinstance(got, Raised):
        about_the_input = case.tip if isinstance(got.error, (LookupError, ArithmeticError, ValueError)) else ""  # and not a slip of the pen
        raise Wrong(words(crashed(said, got.error, fn, tip or about_the_input), count)) from got.error
    try:
        expect(got, case.want, said, tip or text_slip(got, case.want) or case.tip, fn)
    except Wrong as w:
        raise Wrong(words(str(w), count), w.want, w.got) from None


def _cause(fn, file, name, cases, gave, slips, look, case, got) -> str:
    """Why did it go wrong on this case? The first reason that is certain, or an empty text."""
    always = False
    if not isinstance(got, Raised):
        if got is None and case.want is not None and none_tip(fn, sure=True):
            return none_tip(fn, sure=True)
        if not isinstance(case.want, type) and kind_tip(got, case.want):
            return ""  # expect() says it
        always = len(cases) > 3 and all(not isinstance(g, Raised) and same(g, got) for g in gave)
        if always and _never_looks(fn):
            return ALWAYS_THE_SAME
    if _right(_alone(file, name, case), case.want):
        return words("On its own, this call comes out right, and after other calls it does not: your function remembers something from before.",
                     _default_list(fn) or "What it collects has to start empty inside the function, on every call.")
    tip = (equals_plus(fn) or thrown_away(fn) or no_brackets(fn) or half_question(fn) or _typical(slips, cases, gave, case)
           or (look(fn, case.args, got, case.want) if look else ""))
    if tip:
        return tip
    if isinstance(got, Raised):
        return plain_words(got.error, fn) if case is cases[0] else ""  # a plain input is no reason for an error: it lies in the code
    if got is None and case.want is not None:
        return words(none_tip(fn), "" if called(fn, "print") else case.tip)
    return ALWAYS_THE_SAME if always else ""


def _never_looks(fn) -> bool:
    """Does the function not even use what comes in?"""
    try:
        return bool(_tree(fn)) and not {n.id for n in nodes(fn, ast.Name)} & set(inspect.signature(fn).parameters)
    except (TypeError, ValueError):
        return False


def _alone(file, name, case):
    """What this one call gives in a file that was started anew, without a word in the Output."""
    out, err = sys.stdout, sys.stderr
    with open(os.devnull, "w") as quiet:
        sys.stdout = sys.stderr = quiet
        try:
            return call(find(file, name), *copy.deepcopy(case.args))
        except Wrong as w:
            return Raised(w.__cause__ or w)
        finally:
            sys.stdout, sys.stderr = out, err


def _typical(slips, cases, gave, case) -> str:
    """The sentence about the wrong function that answers like the learner's, on every input: a wrong cause is worse than none. Only where the
    learner's code stopped with an error it may differ, for that can be a second slip. When several fit, the one that is like it most often."""
    def answer(wrong, args):
        try:
            return wrong(*copy.deepcopy(args))
        except Exception as e:
            return Raised(e)

    def alike(a, b) -> bool:
        if isinstance(a, Raised) or isinstance(b, Raised):
            return isinstance(a, Raised) and isinstance(b, Raised) and type(a.error) is type(b.error)
        return same(a, b)

    here, best, most = cases.index(case), "", 0
    for wrong, sentence in slips:
        hits = [alike(answer(wrong, c.args), g) for c, g in zip(cases, gave)]
        if hits[here] and all(hit or isinstance(g, Raised) for hit, g in zip(hits, gave)) and sum(hits) > most:
            best, most = sentence, sum(hits)
    return best


# ---------- reading the learner's code ----------

def _tree(fn):
    try:
        return ast.parse(textwrap.dedent(inspect.getsource(fn)))
    except (OSError, SyntaxError, TypeError):
        return None


def nodes(fn, *kinds) -> list:
    """Every piece of these kinds in the learner's function; none when its code cannot be read."""
    return [n for n in ast.walk(_tree(fn) or ast.Module([], [])) if isinstance(n, kinds)]


def called(fn, name: str) -> list:
    """The calls of name(...) and something.name(...) in the learner's function."""
    return [c for c in nodes(fn, ast.Call) if name in (getattr(c.func, "id", None), getattr(c.func, "attr", None))]


def in_loop(fn, *kinds) -> list:
    """Every piece of these kinds that stands inside a for or while loop."""
    return [n for loop in nodes(fn, ast.For, ast.While) for part in loop.body for n in ast.walk(part) if isinstance(n, kinds)]


def in_place_slip(fn) -> str:
    """The tip for `return x.sort()`, `x = x.append(...)` and `x.sort()[:2]`, or an empty text."""
    for node in nodes(fn, ast.Return, ast.Assign, ast.Subscript, ast.Attribute):
        method = node.value.func if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) else None
        if method and getattr(method.value, "id", "") != "self" and method.attr in (
                "sort", "reverse", "append", "extend", "add", "update", "remove", "insert", "rotate"):
            better = {"sort": "`sorted(...)` gives back a new, sorted list.",
                      "reverse": "`reversed(...)` goes through it backwards, and `[::-1]` makes a new list."}.get(
                          method.attr, f"Write `.{method.attr}(...)` on a line of its own, without `=` or `return` in front of it.")
            return f"`.{method.attr}()` changes the value itself and gives back None. {better}"
    return ""


def equals_plus(fn) -> str:
    """The tip for `count =+ 1`, or an empty text."""
    for a in nodes(fn, ast.Assign):
        if isinstance(a.value, ast.UnaryOp) and isinstance(a.value.op, ast.UAdd):
            return f"`=+ {ast.unparse(a.value.operand)}` stores this number again on every lap. To add it to what is there, the plus stands in front: `+=`."
    return ""


def thrown_away(fn) -> str:
    """The tip for a line such as `text.lower()` or `count + 1`, whose new value nobody keeps, or an empty text. A line inside a try has a job
    of its own: `int(text)` there asks whether this is a number."""
    tree = _tree(fn) or ast.Module([], [])
    tried = {id(n) for t in ast.walk(tree) if isinstance(t, ast.Try) for part in t.body for n in ast.walk(part)}
    for n in ast.walk(tree):
        if not isinstance(n, ast.Expr) or id(n) in tried:
            continue
        line = code(ast.unparse(n.value))
        if isinstance(n.value, ast.BinOp):
            return f"The line {line} works out a new value, and nobody keeps it. Store it under a name."
        if isinstance(n.value, ast.Compare):
            return f"The line {line} only asks a question, and nobody hears the answer. `==` compares, and one `=` stores a value."
        name = getattr(n.value.func, "attr", "") if isinstance(n.value, ast.Call) else ""
        tool = getattr(n.value.func, "id", "") if isinstance(n.value, ast.Call) else ""
        if tool in ("round", "sorted", "int", "float", "str", "reversed") or name in (
                "strip", "lower", "upper", "title", "capitalize", "replace", "split", "join", "lstrip", "rstrip"):
            return f"The line {line} alone changes nothing. `{tool or name}` gives back something new, and you have to keep it, or use it right there."
        if name == "sort" and isinstance(n.value.func.value, (ast.Call, ast.Subscript)):
            return f"The line {line} sorts a copy without a name, and then nobody can find it. Give the copy a name first."
    return ""


def no_brackets(fn) -> str:
    """The tip for `if ch.isdigit:`, or an empty text. (`filter(str.isdigit, text)` is fine: there the name alone is what is wanted.)"""
    asked = [n.test for n in nodes(fn, ast.If, ast.IfExp, ast.While)] + [n.value for n in nodes(fn, ast.Return, ast.Assign)]
    asked += [v for n in nodes(fn, ast.BoolOp) for v in n.values] + [n.operand for n in nodes(fn, ast.UnaryOp)]
    asked += [v for n in nodes(fn, ast.Compare) for v in [n.left, *n.comparators]] + [v for n in nodes(fn, ast.comprehension) for v in n.ifs]
    name = next((n.attr for n in asked if isinstance(n, ast.Attribute) and n.attr in OF_A_TEXT and getattr(n.value, "id", "") != "str"), "")
    return f"`.{name}` stands there without its brackets. The name alone does nothing: `.{name}()` does the work." if name else ""


def open_pattern(fn) -> str:
    """The tip for re.match(...) or re.search(...) that says yes to a text with something more behind it, or an empty text."""
    if called(fn, "match"):
        return "`match` looks at the beginning only, so anything may follow. `fullmatch` looks at the whole text."
    return "`search` is content when it finds this anywhere in the text. `fullmatch` looks at the whole text." if called(fn, "search") else ""


def half_question(fn) -> str:
    """The tip for `if ch == "(" or "[":`, or an empty text. (Outside of a question, `parts or "0s"` is a good habit.)"""
    asked = [n.test for n in nodes(fn, ast.If, ast.IfExp, ast.While)] + [v for n in nodes(fn, ast.comprehension) for v in n.ifs]
    for n in (n for test in asked for n in ast.walk(test) if isinstance(n, ast.BoolOp)):
        side = next((v for v in n.values if isinstance(v, ast.Constant) and not isinstance(v.value, bool)), None)
        if side:
            return (f"{code(show(side.value))} stands alone beside `{'or' if isinstance(n.op, ast.Or) else 'and'}`, and that is no question: it always counts as "
                    f"{'true' if side.value else 'false'}. Write the whole comparison on that side too.")
    return ""


def _default_list(fn) -> str:
    """The tip for def flatten(items, out=[]), or an empty text."""
    values = [*(getattr(fn, "__defaults__", None) or ()), *(getattr(fn, "__kwdefaults__", None) or {}).values()]
    kind = next((type(v).__name__ for v in values if isinstance(v, (list, dict, set))), "")
    return f"The {kind} in the `def` line is made only once, and every call gets that same one. Make a new one inside the function." if kind else ""


def none_tip(fn, sure: bool = False) -> str:
    """Why did the function give back None? sure: only a reason that is certain whatever the input."""
    def nothing(r) -> bool:
        return r.value is None or isinstance(r.value, ast.Constant) and r.value.value is None

    if in_place_slip(fn):
        return in_place_slip(fn)
    returns, tree = nodes(fn, ast.Return), _tree(fn)
    if any(isinstance(r.value, ast.Call) and getattr(r.value.func, "id", "") == "print" for r in returns):
        return "`print(...)` itself gives back None. Leave `print` out, so that the answer stands right after `return`."
    if not tree or not isinstance(tree.body[0], ast.FunctionDef):
        return ""
    if all(nothing(r) for r in returns):
        return ("`print` only shows a value to a person. To give the answer back to the code, the function needs a `return`."
                if called(fn, "print") else "It needs a `return` with the answer behind it.")
    if any(nothing(r) for r in in_loop(fn, ast.Return)):
        return "A `return` without an answer stands inside the loop, so the function gives up there. Put it after the loop, in line with it."
    last = tree.body[0].body[-1]
    if sure:
        return ""
    if isinstance(last, ast.Return):
        return "For this input it comes to the line `return None`." if nothing(last) else ""
    if isinstance(last, ast.Expr) and isinstance(last.value, ast.Call) and getattr(last.value.func, "id", "") == "print":
        return "The last line only shows the answer to a person. To give it back to the code, it has to be a `return`."
    return "For this input the function reaches its end without passing a `return`."


# ---------- errors in plain words ----------

HOME = {"Counter": "collections", "defaultdict": "collections", "deque": "collections", "OrderedDict": "collections", "groupby": "itertools",
        "chain": "itertools", "islice": "itertools", "accumulate": "itertools", "combinations": "itertools", "reduce": "functools",
        "lru_cache": "functools", "bisect_left": "bisect", "bisect_right": "bisect", "ceil": "math", "floor": "math", "dataclass": "dataclasses"}
MODULES = ("re", "math", "itertools", "collections", "string", "functools", "operator", "bisect", "heapq", "textwrap", "ipaddress", "datetime",
           "time", "json", "sys", "os")
OF_A_TEXT = ("strip", "lower", "upper", "title", "capitalize", "replace", "split", "isalpha", "isdigit", "startswith", "endswith")
SAID = [  # what Python says, and what to do about it
    (r"can only concatenate str", "`+` joins a text to a text. `str(...)` or an f-string makes a text of a number."),
    (r"'str' object does not support item assignment",
     "A text never changes. Build a new one, or work on a list of its characters and join them at the end."),
    (r"'tuple' object does not support item assignment", "A tuple never changes. Put a new one in its place."),
    (r"'str' object has no attribute 'sort'", "A text has no `sort`. `sorted(...)` takes a text and gives back a list of its characters in order."),
    (r"invalid literal for int\(\)", "`int(...)` reads whole numbers and nothing else. Ask first whether every character is a digit."),
    (r"list.remove\(x\): x not in list", "`remove` stops when there is nothing to take out, and it takes out only the first one."),
    (r"unhashable type: '(list|dict|set)'", r"A \1 cannot go into a set or be the key of a dictionary, because it could change there."),
    (r"'float' object cannot be interpreted as an integer|indices must be integers or slices, not float|non-int of type 'float'",
     "`/` always makes a number with a decimal point. `//` gives a whole one."),
    (r"(dictionary|set|Set|deque|OrderedDict) (changed size|mutated|changed) during iteration",
     "A loop goes through it, and meanwhile the body puts something in or takes something out. Do that behind the loop, or go through a copy."),
    (r"pop from (an )?empty", "There is nothing left to take out. Ask first whether it is empty."),
    (r"(string|list) index out of range", r"The positions of a \1 go from 0 to one less than its length, and an empty one has none."),
    (r"(min|max)\(\) (iterable argument|arg) is an? empty|(min|max)\(\) iterable argument is empty",
     "Of nothing, there is no biggest and no smallest. Ask first whether it is empty."),
    (r"exceptions must derive from BaseException", "Behind `raise` stands an error, not a text: `raise ValueError(...)`."),
    (r"takes no arguments", "Python found no `__init__` in the class: it has two underscores on each side, and is indented under `class`."),
    (r"takes \d+ positional arguments? but \d+ (was|were) given",
     "Count the values in the call and in the `def` line. The first parameter of every method in a class is `self`."),
    (r"(too many|not enough) values to unpack", "The names in front of the `=` sign and the values behind it are not the same number."),
    (r"not supported between instances of '(\w+)' and '(\w+)'", r"That compares a value of the kind \1 with one of the kind \2, and Python knows no order "
     "between them."),
    (r"empty separator", "Between those quotes there is nothing to cut at. Leave the brackets of `split` empty: then it cuts at every gap."),
]


def plain_words(e: BaseException, fn=None) -> str:
    """What to do about an error whose message is hard to read. An empty text for all the others."""
    said, name = str(e), getattr(e, "name", None) or ""
    if isinstance(e, RecursionError):
        return ("The function calls itself again and again without coming to an end. Every call has to get something smaller, and the smallest one "
                "needs an answer without another call.")
    if isinstance(e, MemoryError):
        places = [(f.filename, f.lineno) for f in reversed(traceback.extract_tb(e.__traceback__)) if f.filename.startswith(W)]
        return "That means the memory is full. " + (_which_loop(places) if places else "Look for a list or a text that grows without an end.")
    if isinstance(e, ModuleNotFoundError):
        return ("Check runs your file on a machine of its own, with the modules that come with Python and no others. A file of your own has to be in "
                "the same folder.")
    if "NoneType" in said and fn and in_place_slip(fn):
        return in_place_slip(fn)
    if isinstance(e, KeyError):
        key = show(e.args[0], 40) if e.args else "this one"
        return f"A dictionary finds only what it has as a key, and {key} is none of its keys. Ask first, with `in` or with `.get(...)`."
    if isinstance(e, UnboundLocalError):
        own = (re.findall(r"'(\w+)'", said) or ["This name"])[0]
        return (f"{own} is also the name of a tool that comes with Python, and inside this function your variable hides it. Give the variable another "
                "name." if own in dir(builtins) else
                f"{own} has no value yet when the function needs it for the first time. Give it one at the top, before the loop if there is one.")
    if isinstance(e, NameError):
        if name in ("true", "false", "none", "null"):
            return "Python's own words True, False and None begin with a capital letter."
        if name in HOME:
            return f"{name} has to be brought in at the top of the file: `from {HOME[name]} import {name}`."
        return f"{name} is a module. It has to be brought in at the top of the file: `import {name}`." if name in MODULES else ""
    kind, method = (re.findall(r"'(\w+)' object has no attribute '(\w+)'", said) or [("", "")])[0]
    if method in OF_A_TEXT and kind in ("list", "int", "float"):
        return f"What you have there is a {'list' if kind == 'list' else 'number'}, and `.{method}()` works on a text."
    if (kind, method) in (("list", "add"), ("set", "append")):
        return "A list has `append`, and a set has `add`."
    if kind[:1].isupper() and kind != "NoneType":
        return f"Every {kind} needs its own {method} before a method can use it. Make it in `__init__`, with `self.` in front."
    for pattern, tip in SAID:
        if found := re.search(pattern, said):
            return found.expand(tip)
    return ""

"""Used by check.py and checks.py: how a learner's file is started, and what to say about a wrong answer. Reads the learner's
code before it names a reason, because "it needs a return" or "you used //" is not always true.

A message is one paragraph in the app: line breaks in it are lost. Texts of several lines belong in expected and actual, and
a whole traceback in the output."""
import ast
import importlib.util
import inspect
import os
import re
import signal
import sys
import textwrap
import traceback

W = "/check/workspace"
LIMIT = 1  # second of work before a loop counts as endless; a right answer needs a few thousandths of one
MARK = "\0"  # stands round the advice of a NeverEnds in a message, until waiting() has made a whole message of it


class NeverEnds(BaseException):
    """Raised inside the learner's code when it goes on and on. Not an Exception, so that `except Exception:` cannot swallow it."""


CRASH = (Exception, SystemExit, NeverEnds)  # SystemExit: a learner's exit() or sys.exit() would end the whole check
IN_PLACE = ("sort", "reverse", "append", "extend", "add", "update", "remove", "insert")


def an(word: str) -> str:
    return ("an " if word[0] in "aeiou" else "a ") + word


def sentence(text: str) -> str:
    """The text with a full stop at its end, unless it has an end already (Did you mean: 'print'?)."""
    text = text.strip().rstrip(":").strip()
    return text if text.endswith((".", "?", "!")) else text + "."


def python_says(e: BaseException) -> str:
    """What the terminal says about this error, on its last line, with Python's own hint (Did you mean: 'total'?)."""
    if isinstance(e, NeverEnds):
        return f"{MARK}{e}{MARK}"
    return sentence(traceback.format_exception(e)[-1].splitlines()[0])


# ---------- a loop that never ends ----------

def stop_endless_loops() -> None:
    """From now on, a loop of the learner's that never ends is stopped, and the tasks after it still get their answer. This counts
    the work of the processor and not the time on the clock, so a busy computer never stops a right answer."""
    signal.signal(signal.SIGVTALRM, _time_is_up)
    signal.setitimer(signal.ITIMER_VIRTUAL, LIMIT, LIMIT)


def _time_is_up(signum, frame) -> None:
    """Comes after every LIMIT seconds of work. Stops the learner's code, and leaves the check itself alone."""
    while frame and not frame.f_code.co_filename.startswith(W):
        frame = frame.f_back
    if frame:
        raise NeverEnds(_which_loop(frame.f_code.co_filename, frame.f_lineno))


def _which_loop(path: str, line: int) -> str:
    """The loop that this line of the learner's file stands in, and what to do about it."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        loops = sorted({n.lineno for n in ast.walk(ast.parse(text)) if isinstance(n, (ast.For, ast.While))
                        and n.lineno <= line <= n.end_lineno})
    except (OSError, SyntaxError, ValueError):
        loops = []
    if not loops:
        return "Look for a loop that has no way out."
    first = text.splitlines()[loops[0] - 1].strip()
    where = f"The loop in line {loops[0]} ({first})" if len(loops) == 1 else f"One of the loops in lines {' and '.join(map(str, loops))}"
    if len(loops) == 1 and first.startswith("for"):
        return (f"{where} goes round and round: its body makes the list longer that it goes through. Put the new items into another "
                "list.")
    return (f"{where} goes round and round. A while loop ends when its condition becomes false, or at a break or a return. Which line "
            "in the loop brings that end closer?")


# ---------- starting a learner's file ----------

def load(folder: str, module: str):
    """Run <folder>/<module>.py as the terminal does: from inside its own folder. Returns (module, error message)."""
    here = os.path.join(W, folder)
    path = os.path.join(here, f"{module}.py")
    if not os.path.isfile(path):
        return None, f"Could not find {folder}/{module}.py in your workspace."
    # Only this chapter's folder is on the path. It stays there, because a function may import something when it is called.
    sys.path[:] = [here] + [p for p in sys.path if not p.startswith(W)]
    os.chdir(here)
    spec = importlib.util.spec_from_file_location(f"{module}_{folder.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
        return mod, None
    except SyntaxError as e:
        name = os.path.basename(e.filename) if e.filename and e.filename.startswith(here) else f"{module}.py"
        return None, f"{folder}/{name} has a syntax error on line {e.lineno}: {sentence(e.msg)} Run it in the terminal to see where."
    except CRASH as e:
        traceback.print_exc()
        return None, stopped(path, e)


def stopped(path: str, e: BaseException) -> str:
    """The file stopped before its functions could be tried, often at a try-out line of the learner's own. Which line, what
    Python says, and what to do about it."""
    name = os.path.basename(path)
    frame = next((f for f in traceback.extract_tb(e.__traceback__) if f.filename == path), None)
    if frame is None:
        return f"{name} stops before your code could be tried. Python says: {python_says(e)} Run python3 {name} in the terminal to see where."
    where = f"line {frame.lineno}, {frame.line}"
    if isinstance(e, NeverEnds):
        return (f"{name} never comes to an end, so your functions could not be tried yet. {e} If you added it to try something out, "
                "delete it. Then save and press Check again.")
    if isinstance(e, SystemExit):
        return (f"{name} ends at {where}, before your code could be tried: that line stops the whole program. Take it out, save, and "
                "press Check again.")
    start = f"{name} stops at {where}, so your code could not be tried yet. Python says: {python_says(e)}"
    if isinstance(e, ImportError):
        return f"{start} Check the spelling. A module of your own has to be in the same folder."
    if frame.line.startswith(("def ", "class ", "@")):
        return f"{start} Repair that line first. Then save and press Check again."
    return f"{start} Did you add that line to try something out? Delete it, or put a # in front of it. Then save and press Check again."


def get_func(module, err, name: str):
    """(the learner's function, None), or (None, what is wrong)."""
    if module is None:
        return None, err
    fn = getattr(module, name, None)
    if not callable(fn):
        return None, f"No function named {name} was found. Check the spelling of its def line."
    return fn, None


def last_line(text: str) -> str:
    """The last line of a traceback: the one that says what is wrong."""
    return (text.strip().splitlines() or ["an error"])[-1].strip()


def ended_with(stderr: str, name: str) -> str:
    """How a program ended, in one line: the last line of its traceback, and the last line of the file `name` that it was on."""
    at = re.findall(rf'{re.escape(name)}", line (\d+)', stderr)
    return last_line(stderr) + (f" (line {at[-1]} of {name})" if at else "")


# ---------- reading a learner's code ----------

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


def early_return(fn) -> str:
    """The tip for a function that gives its answer on an early lap, or an empty text."""
    return ("A return inside the loop ends the function at once, on an early lap. Line it up with for, so that it runs after the "
            "whole loop.") if in_loop(fn, ast.Return) else ""


def broad_except(fn, other: str = "") -> str:
    """The `except:` or `except Exception:` that stands in the function or in a helper of the learner's that it calls, or an
    empty text. other: a function with a task of its own, which is not looked at here."""
    todo, seen = [fn], set()
    while todo:
        f = todo.pop()
        seen.add(f)
        for h in nodes(f, ast.ExceptHandler):
            for kind in h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]:
                name = getattr(kind, "id", "")
                if kind is None or name in ("Exception", "BaseException"):
                    return f"except {name}:" if name else "except:"
        for call in nodes(f, ast.Call):
            helper = getattr(f, "__globals__", {}).get(getattr(call.func, "id", None))
            if inspect.isfunction(helper) and helper.__globals__ is f.__globals__ and helper.__name__ != other and helper not in seen:
                todo.append(helper)
    return ""


def broad_tip(broad: str, better: str) -> str:
    """What is wrong with the broad except that broad_except found."""
    what = "An except without a name" if broad == "except:" else broad.rstrip(":")
    return (f"{what} catches every error there is, also a typing mistake of your own, and then nobody sees it. Name only what you "
            f"expect: {better}")


def in_place_slip(fn) -> str:
    """The tip for `return x.sort()` and `x = x.append(...)`, or an empty text when the function does neither."""
    for node in nodes(fn, ast.Return, ast.Assign):
        name = getattr(node.value.func, "attr", "") if isinstance(node.value, ast.Call) else ""
        if name in IN_PLACE:
            better = ("Use sorted(...) instead: it gives back a new, sorted list." if name == "sort"
                      else f"Write .{name}(...) on a line of its own, without = or return in front of it.")
            return f".{name}() changes the value itself and gives back None. {better}"
    return ""


def _nothing(node) -> bool:
    """`return` alone, or `return None`."""
    return node.value is None or (isinstance(node.value, ast.Constant) and node.value.value is None)


def none_tip(fn) -> str:
    """Why did the function give back None?"""
    slip = in_place_slip(fn)
    if slip:
        return slip
    returns = nodes(fn, ast.Return)
    if any(isinstance(r.value, ast.Call) and getattr(r.value.func, "id", "") == "print" for r in returns):
        return "print(...) itself gives back None. Leave print out, so that the answer stands right after return."
    if all(_nothing(r) for r in returns):
        return ("print only shows a value to a person. To give the answer back to the code, the function needs a return."
                if called(fn, "print") else "It needs a return statement with the answer.")
    if any(_nothing(r) for r in in_loop(fn, ast.Return)):
        return ("The line return None stands inside the loop, so the function gives up on the first lap that finds nothing. "
                "Put it after the loop, in line with for.")
    last = _tree(fn).body[0].body[-1]
    if isinstance(last, ast.Return):
        return ("For this input it comes to the line return None." if _nothing(last)
                else "Look at what stands after return: for this input that is None.")
    return "For this input the function reaches its end without passing a return."


def text_tip(got, expected) -> str:
    """The tip for '100.0' and 'True' where the task wants 100.0 and True, or an empty text."""
    if not isinstance(got, str) or isinstance(expected, str) or expected is None:
        return ""
    if isinstance(expected, bool):
        return (f"With quotes it is text. Give back {expected} without quotes: that is one of Python's two answers to a "
                "yes-or-no question.") if got.lower() == str(expected).lower() else ""
    try:
        same = isinstance(expected, (int, float)) and float(got) == expected
    except ValueError:
        return ""
    return "That is text, as its quotes show, and an f-string always makes text. Give back the number itself." if same else ""


def waiting(message: str) -> str:
    """The same message, or a clear one when the code never ended, or waited for somebody at the keyboard."""
    if MARK in message:
        start, why, _ = message.split(MARK, 2)
        call = start.removesuffix(" raised ") if start.endswith(" raised ") else "Your code"
        return f"{call} never came to an end, so we stopped it. {why}"
    if "BdbQuit" in message:
        return ("There is still a breakpoint() in your code. It pauses the program and waits for you to type, and during a check "
                "nobody is at the keyboard. Take that line out, save, and press Check again.")
    if "SystemExit" in message:
        return ("Your code calls exit() or sys.exit(). That ends the whole program, so a function should not do it: it gives back an "
                "answer, or it raises an error, and the code that called it decides what happens next.")
    if "EOFError" in message:
        return ("Your code waits for somebody to type something, with input(), and during a check nobody is at the keyboard. "
                "Take input() out. A function gets its values from its parameters.")
    return message

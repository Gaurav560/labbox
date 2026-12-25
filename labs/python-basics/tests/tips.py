"""Used by check.py and checks.py: how a learner's file is started, and what to say about a wrong answer. Reads the learner's
code before it names a reason, because "it needs a return" or "you used //" is not always true.

A message is one paragraph in the app: line breaks in it are lost. Texts of several lines belong in expected and actual, and
a whole traceback in the output."""
import ast
import builtins
import importlib.util
import inspect
import keyword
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
OF_A_TEXT = ("strip", "lower", "upper", "title", "capitalize", "replace", "split", "isalpha")  # methods that a list does not have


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
    return sentence(traceback.format_exception(e)[-1].splitlines()[0].replace(W, "/workspace"))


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
        return None, f"{folder}/{name} has a syntax error on line {e.lineno}: {sentence(e.msg)}{syntax_tip(e)} Run it in the terminal to see where."
    except CRASH as e:
        traceback.print_exc()
        return None, stopped(path, e)


def syntax_tip(e: SyntaxError) -> str:
    """What to do about a syntax error whose message leads a beginner the wrong way, or an empty text."""
    first = (re.findall(r"^\s*([A-Za-z]+)", e.text or "") or [""])[0]
    if first != first.lower() and first.lower() in keyword.kwlist:
        return f" Python's own words have small letters: {first.lower()}, and not {first}."
    line = e.text or ""
    if re.search(r"\belse +if\b", line) and not re.search(r"\belse +if\b.*\belse\b", line):
        return " In Python, else if is one word: elif."
    if re.search(r"=>|=<", line):
        return " The = stands behind the other sign: >= and <=."
    if re.search(r"\b(and|or) +(<|>|==|!=)", line):
        return " Behind and, and behind or, a whole question begins again, with the name in it."
    if re.match(r"\s*(def|if|elif|else|for|while|class)\b.*\{\s*$", line):
        return " Python has no curly braces around a block. The line ends with a colon, and the lines below it are indented."
    if re.search(r"\.get\([^)]*\)\s*[+-]?=[^=]", line):
        return " get only reads. To store the new value, the left side is the dictionary with the key in square brackets."
    if (e.msg or "").startswith("expected 'else' after 'if' expression"):
        return " In a list comprehension, the if that leaves things out stands at the very end, after the for part, and has no else."
    return ""


def stopped(path: str, e: BaseException) -> str:
    """The file stopped before its functions could be tried, often at a try-out line of the learner's own. Which line, what
    Python says, and what to do about it."""
    name, frames = os.path.basename(path), traceback.extract_tb(e.__traceback__)
    frame = next((f for f in frames if f.filename == path), None)
    if frame is None:
        return f"{name} stops before your code could be tried. Python says: {python_says(e)} Run python3 {name} in the terminal to see where."
    # It may stop while it brings in another file of the learner's. Then the line to look at stands in that one, not at the import.
    inner = next((f for f in frames if f.name == "<module>" and f.filename != path and f.filename.startswith(W)), None)
    if inner:
        frame, name = inner, f"{name} brings in {os.path.basename(inner.filename)}, and that file"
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


def stopped_at(e: BaseException) -> str:
    """The line of the learner's that an error came from, for the errors that speak for themselves."""
    frame = ([None] + [f for f in traceback.extract_tb(e.__traceback__) if f.filename.startswith(W)])[-1]
    if frame is None:
        return "Run it in the terminal to see the line."
    return f"That happened in line {frame.lineno} of {os.path.basename(frame.filename)}: {frame.line}"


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
    """The tip for `return x.sort()`, `x = x.append(...)` and `x.sort()[:2]`, or an empty text when the function does none of them."""
    for node in nodes(fn, ast.Return, ast.Assign, ast.Subscript, ast.Attribute):
        name = getattr(node.value.func, "attr", "") if isinstance(node.value, ast.Call) else ""
        if name in IN_PLACE:
            better = {"sort": "Use sorted(...) instead: it gives back a new, sorted list.",
                      "reverse": "sorted(..., reverse=True) gives back a new list, the biggest first."}.get(
                          name, f"Write .{name}(...) on a line of its own, without = or return in front of it.")
            return f".{name}() changes the value itself and gives back None. {better}"
    return ""


def starts_again(fn) -> str:
    """The tip for a list or a dictionary that is made anew on every lap, or an empty text."""
    for a in in_loop(fn, ast.Assign):
        what = "list" if isinstance(a.value, ast.List) and not a.value.elts else (
            "dictionary" if isinstance(a.value, ast.Dict) and not a.value.keys else "")
        maker = getattr(a.value.func, "id", "") if isinstance(a.value, ast.Call) else ""
        if maker == "defaultdict" or maker in ("list", "dict", "Counter", "set") and not a.value.args:
            what = maker if maker in ("list", "set") else "dictionary"
        if what and isinstance(a.targets[0], ast.Name):
            return f"Your {what} starts empty again on every lap: make it once, before the loop."
    return ""


def item_as_position(fn) -> str:
    """The tip for `for i in items: ... items[i]`, or an empty text."""
    for loop in nodes(fn, ast.For):
        lap, many = getattr(loop.target, "id", ""), getattr(loop.iter, "id", "")
        if lap and many and any(isinstance(n, ast.Subscript) and getattr(n.value, "id", "") == many and getattr(n.slice, "id", "") == lap
                                for part in loop.body for n in ast.walk(part)):
            return (f"for {lap} in {many} gives you the things themselves, one on each lap, and not their positions. So {lap} is one of them "
                    f"already: it needs no {many}[...] around it.")
    return ""


def only_the_name(fn) -> str:
    """The tip for `for w in words: w = w.title()`, where the list stays as it was, or an empty text."""
    for loop in nodes(fn, ast.For):
        name = getattr(loop.target, "id", "")
        inside = [n for part in loop.body for n in ast.walk(part)]
        for a in inside:
            if (isinstance(a, ast.Assign) and getattr(a.targets[0], "id", None) == name and not any(
                    isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load) and n.lineno > a.end_lineno for n in inside)):
                return (f"{name} = ... gives the name {name} a new value, and the list stays as it was. Put each new value into a new list, "
                        "with append.")
    return ""


def without_brackets(fn, name: str) -> str:
    """The tip for `if ch.isalpha:`, or an empty text when the method is called, or not there at all."""
    used = [n for n in nodes(fn, ast.Attribute) if n.attr == name]
    return (f".{name} stands there without its brackets. The name alone does nothing: .{name}() asks the question."
            if used and not called(fn, name) else "")


def half_question(fn) -> str:
    """The tip for `marks < 0 or 100` and for `year % 4 == 0 and 100 != 0`, or an empty text. For functions that only ask yes-or-no questions."""
    for n in nodes(fn, ast.BoolOp):
        word = "or" if isinstance(n.op, ast.Or) else "and"
        for side in n.values:
            if isinstance(side, ast.Constant) and not isinstance(side.value, bool):
                return (f"{side.value!r} stands alone beside {word}, and that is no question: it always counts as {'true' if side.value else 'false'}. "
                        "Write the whole comparison on that side too, with the name in it.")
            if isinstance(side, ast.Compare) and all(isinstance(x, ast.Constant) for x in [side.left, *side.comparators]):
                return f"{ast.unparse(side)} compares two fixed values, so its answer is always the same. The name belongs into that question too."
    return ""


def equals_plus(fn) -> str:
    """The tip for `count =+ 1`, or an empty text."""
    for a in nodes(fn, ast.Assign):
        if isinstance(a.value, ast.UnaryOp) and isinstance(a.value.op, ast.UAdd):
            return f"=+ {ast.unparse(a.value.operand)} stores this number again on every lap. To add it to what is there, the plus stands in front: +=."
    return ""


def thrown_away(fn) -> str:
    """The tip for a line such as `text.lower()`, `round(result, 2)` or `count + 1`, whose new value nobody keeps, or an empty text."""
    for n in nodes(fn, ast.Expr):
        if isinstance(n.value, ast.BinOp):
            return (f"The line {ast.unparse(n.value)} works out a new value, and nobody keeps it. Store it "
                    + ("in the dictionary, under its key." if ".get(" in ast.unparse(n.value) else "under a name."))
        if isinstance(n.value, ast.Compare):
            return f"The line {ast.unparse(n.value)} only asks a question, and nobody hears the answer. == compares, and one = stores a value."
        name = getattr(n.value.func, "attr", "") if isinstance(n.value, ast.Call) else ""
        tool = getattr(n.value.func, "id", "") if isinstance(n.value, ast.Call) else ""
        if tool in ("round", "sorted", "int", "float", "str"):
            return (f"The line with {tool}(...) alone changes nothing. {tool} gives back something new, and you have to keep it, or use it right "
                    "there.")
        if name == "split":
            return ("The line with .split() alone changes nothing. split gives back a list of the pieces, and you have to keep it, or use it right "
                    "there.")
        if name == "sort" and isinstance(n.value.func.value, (ast.Call, ast.Subscript)):
            return (f"The line {ast.unparse(n.value)} sorts a copy without a name, and then nobody can find it. Give the copy a name first, or use "
                    "sorted(...).")
        if name in OF_A_TEXT:
            return (f"The line with .{name}() alone changes nothing. A text never changes: the method gives back a new one, and you have to "
                    "keep it, or use it right there.")
    return ""


def not_called(got) -> str:
    """The tip for an answer that is a function, because its brackets are missing, or an empty text."""
    return "That is the function itself, not its answer. Brackets behind its name call it." if callable(got) else ""


def plain_words(e: BaseException, fn=None) -> str:
    """What to do about an error whose message a beginner cannot read, for the slips that are behind it again and again. An empty
    text for all the others."""
    said = str(e)
    kind, name = (re.findall(r"'(\w+)' object has no attribute '(\w+)'", said) or [("", "")])[0]
    two_names = any(isinstance(loop.target, ast.Tuple) and getattr(loop.iter, "id", "") == "expenses" for loop in nodes(fn, ast.For))
    if ("NoneType" in said or "can only join an iterable" in said) and in_place_slip(fn):
        return in_place_slip(fn)
    if type(e) is NameError and getattr(e, "name", "") == "join":
        return "join belongs to the glue, and the glue is a text: it stands in front of the dot, and the list goes between the brackets."
    if type(e) is NameError and getattr(e, "name", "") in OF_A_TEXT + IN_PLACE:
        return (f"{e.name} is a method, a tool that belongs to a value. The {'text' if e.name in OF_A_TEXT else 'list'} comes first, then a dot, "
                f"and then {e.name} with its brackets.")
    if kind in ("int", "float") and name in OF_A_TEXT:
        return (f"What you have there is a number, and .{name}() works on a text."
                + (" len gave you that number: cut the text first, inside the brackets of len." if name == "split" and called(fn, "len") else ""))
    if kind in ("int", "float") and name in ("get", "items", "setdefault", "append"):
        return ("That was a list once, and a line of yours put a number in its place. A new thing goes into a list with append, on a line of its own."
                if name == "append" else
                "That was a dictionary once, and a line of yours put a number in its place. A new value goes into a dictionary under its key, in "
                "square brackets.")
    if kind == "dict" and name == "append":
        return ("append belongs to a list. A dictionary gets a new pair with square brackets: the key stands in them, and the value behind the = "
                "sign.")
    if kind == "list" and name in ("get", "setdefault"):
        return f"[] makes a list, and {name} belongs to a dictionary. {{}} makes an empty dictionary."
    if "list indices must be integers or slices, not str" in said:
        whole = [getattr(loop.iter, "id", "") for loop in nodes(fn, ast.For)]
        many = next((n.value.id for n in nodes(fn, ast.Subscript) if getattr(n.value, "id", "") in whole), "")
        lap = next((loop.target.id for loop in nodes(fn, ast.For) if getattr(loop.iter, "id", "") == many and isinstance(loop.target, ast.Name)), "")
        return (f"{many} is the whole list. The keys belong to one thing out of it, and on every lap that is {lap}." if many and lap else
                "Only numbers find something in a list: its positions. To find things by a word you need a dictionary, and {} makes an empty one.")
    if 'can only concatenate str (not "list")' in said:
        return "+ joins a text to a text, and this is a whole list. join makes one text out of a list of words."
    if "builtin_function_or_method" in said or "'method'" in said or "can only join an iterable" in said:
        bare = [n.attr for n in nodes(fn, ast.Attribute) if not called(fn, n.attr)]
        return (f".{bare[0]} stands there without its brackets. The name alone does nothing: .{bare[0]}() does the work." if bare else
                "The name of a function stands there without its brackets. The name alone does nothing.")
    if "empty separator" in said:
        return "Between those quotes there is nothing to cut at. Leave the brackets of split empty: then it cuts at every gap."
    if "list indices must be integers or slices, not tuple" in said:
        return "A slice has a colon between its two ends, and not a comma."
    if "slice indices must be integers" in said:
        return "The two ends of a slice are whole numbers. In quotes, or with a decimal point, they are something else."
    if type(e) is NameError and getattr(e, "name", "") in ("true", "false", "none", "null"):
        return "Python's own words True, False and None begin with a capital letter."
    if type(e) is NameError and getattr(e, "name", "") in ("Counter", "defaultdict", "deque"):
        return f"{e.name} is not one of Python's everyday tools. It has to be brought in at the top of the file: from collections import {e.name}."
    if type(e) is NameError and getattr(e, "name", "") in ("csv", "json", "math", "re", "random", "os", "sys", "statistics", "datetime", "time"):
        return f"{e.name} is a module. It has to be brought in at the top of the file: import {e.name}."
    if "sorted expected 1 argument" in said:
        return "sorted takes the list alone. What comes after it needs its name in front: key= for the function, and reverse= for the direction."
    if kind in ("dict_items", "dict_keys", "dict_values") or re.match(r"'dict_(items|keys|values)' object is not subscriptable", said):
        return "That gives you the things of a dictionary one after the other, and it is no list. sorted(...) or list(...) makes a list of them."
    if "object is not iterable" in said and ".extend(" in stopped_at(e):
        return "extend adds all the things of another list, and this is a single thing. append adds one thing."
    if "object is not iterable" in said and "+=" in stopped_at(e):
        return "+= joins a whole list to your list, and this is a single thing. append adds one thing."
    if "'list' object cannot be interpreted as an integer" in said and called(fn, "range"):
        return "range counts up to a number, and this is a whole list. Go through the list itself, without range."
    if kind == "list" and name == "join":
        return "join belongs to the glue, and the glue is a text: it stands in front of the dot, and the list goes between the brackets."
    if kind == "list" and name in OF_A_TEXT:
        return (f"What you have there is a list, and .{name}() works on a text."
                + (" split() gave you that list: put its words back together first, or go through them one by one." if called(fn, "split") else ""))
    if "can only concatenate list" in said:
        return "+ joins one list to another, and this is a single thing. .append(...) puts a single thing at the end."
    if kind == "list" and name == "add":
        return "A list has append. add does the same for a set."
    if kind == "set" and name == "append":
        return "A set has add. append does the same for a list."
    if kind == "set" and name == "sort":
        return "A set has no order, so nothing in it can be sorted. sorted(...) takes a set and gives back a list in order."
    if kind == "dict" and name == "add":
        return "Empty curly braces make a dictionary, and not a set. An empty set is written set()."
    if name in ("len", "sum", "max", "min", "sorted", "round"):
        return f"{name} does not stand behind a dot. It comes first, and the value goes into its brackets."
    if kind == "list" and name == "items":
        return ("What you have there is a list, and .items() belongs to a dictionary. Go through the list itself: every lap gives you one "
                "thing out of it.")
    if kind == "dict" and name in ("name", "category", "amount"):
        return f"The values of a dictionary are read with square brackets and the key in quotes, as in e[\"{name}\"]. A dot does not find them."
    if type(e) is NameError and getattr(e, "name", "") in ("name", "category", "amount"):
        return f"Without quotes, {e.name} is a variable, and there is none. The key of a dictionary is a text, so it needs its quotes."
    if two_names and isinstance(e, (TypeError, ValueError)):
        return ("Every lap gives you one whole expense, and that is a dictionary. Two names in the for line take its keys apart, not its "
                "values. Give the loop one name, and read the values by their keys.")
    if "NoneType" in said and "operand" in said and any(len(c.args) == 1 for c in called(fn, "get")):
        return "get gives None for a key that is not there yet, and None cannot be added to. Give get a second value: the number to start from."
    if isinstance(e, UnboundLocalError):
        own = (re.findall(r"'(\w+)'", said) or ["This name"])[0]
        return (f"{own} is also the name of a tool that comes with Python, and inside this function your variable hides it. Give the variable "
                "another name." if own in dir(builtins) else
                f"{own} has no value yet when the function needs it for the first time. Give it one at the top, before the loop if there is one.")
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
    """The tip for '100.0', 'True' and 'None' where the task wants 100.0, True and None, or an empty text."""
    if not isinstance(got, str) or isinstance(expected, str):
        return ""
    if expected is None:
        return "With quotes it is text. None is a value of its own, and it stands without quotes." if got.lower() == "none" else ""
    if isinstance(expected, (list, tuple, dict, set)) and got.startswith(("[", "(", "{")):
        return f"That is text, and it only looks like {an(type(expected).__name__)}. Give back the values themselves, without str(...) or an f-string."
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

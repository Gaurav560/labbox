"""Used by check.py and checks.py: what to say about a wrong answer. Reads the learner's code before it names a reason,
because "it needs a return" or "you used //" is not always true."""
import ast
import inspect
import textwrap

IN_PLACE = ("sort", "reverse", "append", "extend", "add", "update", "remove", "insert")


def an(word: str) -> str:
    return ("an " if word[0] in "aeiou" else "a ") + word


def sentence(text: str) -> str:
    """The text with a full stop at its end, unless it has an end already (Did you mean: 'print'?)."""
    text = text.strip().rstrip(":").strip()
    return text if text.endswith((".", "?", "!")) else text + "."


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
    """The same message, or a clear one when the code stopped because it waited for somebody at the keyboard."""
    if "BdbQuit" in message:
        return ("There is still a breakpoint() in your code. It pauses the program and waits for you to type, and during a check "
                "nobody is at the keyboard. Take that line out, save, and press Check again.")
    if "EOFError" in message:
        return ("Your code waits for somebody to type something, with input(), and during a check nobody is at the keyboard. "
                "Take input() out. A function gets its values from its parameters.")
    return message

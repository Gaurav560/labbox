"""Hidden checks for chapters 7 to 10, 13 to 15, 19 and 20 of Python from zero. Prints one @@RESULT line per task.
The other chapters are in checks.py; run_checks.sh starts the right one."""
import ast
import importlib
import inspect
import json
import os
import subprocess
import sys
import tempfile
import traceback

# Before the learner's folders are on the path:
from tips import an, called, early_return, in_loop, in_place_slip, none_tip, sentence, text_tip, waiting

sys.path.insert(0, "/check/workspace")
# Every chapter has its own folder. (The number in a folder's name is not always the chapter's: 12-functions-in-depth is chapter 13.)
for _folder in ("07-strings", "08-lists", "09-dictionaries", "10-tuples-and-sets", "12-functions-in-depth",
                "13-errors", "14-files", "19-capstone"):
    sys.path.insert(0, f"/check/workspace/{_folder}")
sys.dont_write_bytecode = True


# Content standard: a pass teaches (one line on what went right), a failure says what to try.
PASS = {
    "count_words": "Correct, even with extra spaces, tabs and new lines. split() with no argument does the hard work.",
    "clean_name": "Tidy: no extra spaces and every word capitalised. split, join and title, one after the other, is the classic way to do this.",
    "count_letters": "Nice counting: the get-with-a-default line is the classic way to count with a dictionary.",
    "total_by_category": "Correct totals per category. Lists of small dictionaries are how real data arrives.",
    "common_items": "Right: the shared items, each once, and sorting made the answer predictable. With two sets, & finds them in one step.",
    "min_max": "Good: two answers at once in a tuple, and a clear answer for an empty list.",
    "add_item": "You fixed one of Python's most famous traps. Many experienced developers have shipped this bug; you will spot it now.",
    "total": "Correct, and the discount can only be given by name, so nobody passes it by mistake.",
    "to_number": "Clear errors that name the bad value: whoever reads them will know exactly what to fix.",
    "safe_sum": "Robust: good values added, bad ones reported, nothing crashes.",
    "save_lines": "The file holds exactly your lines. Opening with 'w' and a with block is the safe way to write files.",
    "read_totals": "You read a messy real file without crashing, quoted commas and all. That is a real-world skill.",
    "summary_top": "Your program runs from the command line and prints a clean answer. You built a real tool.",
    "summary_errors": "A friendly message, the right exit code, and silence on import: this is how professional tools behave.",
    "fix_budget": "Found and fixed all three bugs in someone else's code: the crash, the boundary and the wrong value given back.",
    "monthly_report": "A complete report from messy data, with the right line numbers. You have finished Python from zero: well done.",
}


def report(task: str, passed: bool, message: str, expected=None, actual=None) -> None:
    if passed and message == "ok":
        message = PASS.get(task, "ok")
    result = {"task": task, "passed": passed, "message": message if passed else waiting(message)}
    if expected is not None:
        # Optional v2 fields: the UI shows them side by side.
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)


def load(module_name: str):
    """Import a user module. Returns (module, error_message)."""
    try:
        return importlib.import_module(module_name), None
    except SyntaxError as e:
        return None, f"{module_name}.py has a syntax error on line {e.lineno}: {sentence(e.msg)} Run it in the terminal to see where."
    except ModuleNotFoundError as e:
        if e.name == module_name:
            return None, f"Could not find {module_name}.py in your workspace"
        traceback.print_exc()
        return None, f"{module_name}.py failed to import: {e}"
    except Exception as e:
        traceback.print_exc()
        return None, f"{module_name}.py crashed while importing: {type(e).__name__}: {e}"


def get_func(module, module_err, name: str):
    if module is None:
        return None, module_err
    fn = getattr(module, name, None)
    if not callable(fn):
        return None, f"No function named {name} was found"
    return fn, None


def advice(task: str, args, got, expected, fn=None) -> str:
    """One line on the likely mistake, for the wrong answers learners really give."""
    if got is None and task == "min_max" and not args[0]:
        return "An empty list needs two values as well: give back the tuple (None, None), so that low, high = min_max([]) works."
    if got is None:
        return none_tip(fn)
    tip = text_tip(got, expected) or _specific(task, args, got, expected, fn)
    if tip:
        return tip
    if type(got) is not type(expected) and got == expected:
        return f"The value is right but the type is not: give back {an(type(expected).__name__)}, not {an(type(got).__name__)}."
    return ""


def _specific(task: str, args, got, expected, fn=None) -> str:
    """The mistakes a task is known for, checked before the general advice."""
    if task == "clean_name" and got == args[0]:
        return ("The text came back unchanged. A string's methods give back a new string: keep it in a variable, or put the next "
                "method right behind it.")
    if task == "clean_name" and isinstance(got, list):
        return "That is a list of words. join puts them back together, with one space as the glue."
    if task == "clean_name" and isinstance(got, str) and "  " in got:
        return "There are still double spaces inside: split() with no argument, then join with one space."
    if task == "clean_name" and isinstance(got, str) and got.lower() == expected.replace(" ", "").lower():
        return "The words stick together: between two of them belongs one space."
    if task == "clean_name" and isinstance(got, str) and got == expected.capitalize():
        return "Only the very first letter is a capital. .capitalize() takes the whole text as one piece; .title() looks at every word."
    if task == "clean_name" and isinstance(got, str) and got.lower() == expected.lower():
        return "The spaces are right. Each word should start with a capital letter and go on in small ones."
    if task == "count_words" and isinstance(got, list):
        return "Those are the words themselves. The task asks how many there are: len counts the items of a list."
    if task == "count_words" and args[0] and got == len(args[0]):
        return "That is the number of characters. Cut the text into words first, then count those."
    if task == "count_words" and isinstance(got, int) and got > expected and any(c.args for c in called(fn, "split")):
        return "split(\" \") makes an empty piece for every extra space; split() with no argument does not."
    if task == "count_words" and isinstance(got, int) and got > expected and called(fn, "count"):
        return "Several spaces can stand in a row, so counting spaces is not counting words. Cut the text into words, then count those."
    if task == "count_letters" and isinstance(got, dict) and any(not k.isalpha() or k.isupper() for k in got):
        return "Count only letters (isalpha), and lower() the text first so A and a count together."
    if task == "count_letters" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "count_letters" and isinstance(got, dict) and set(got) == set(expected) and set(got.values()) == {1}:
        return "Every letter counts 1. Add 1 to the count so far, which get can read."
    if task == "count_letters" and not isinstance(got, dict):
        return "The task wants a dictionary: every letter with its own count."
    if task == "common_items" and isinstance(got, list) and got == sorted(set(args[0]) | set(args[1])):
        return "Those are the items of either list. With two sets, & gives what is in both."
    if task == "common_items" and isinstance(got, list) and len(got) != len(set(got)):
        return "Some items appear twice: turn the lists into sets first."
    if task == "common_items" and isinstance(got, list) and sorted(got) == expected:
        return "The right items, in another order: give back sorted(...)."
    if task == "common_items" and isinstance(got, (set, frozenset, tuple)) and sorted(got) == expected:
        return "The right items, but the task wants a sorted list: sorted(...) gives back a list."
    if task == "min_max" and args[0] and got in (min(args[0]), max(args[0])):
        return "That is one answer. Give back two at once, with a comma between them: the smallest and the largest."
    if task == "min_max" and args[0] and got == (args[0][0], args[0][-1]):
        return "Those are the first and the last number, not the smallest and the largest."
    if task == "min_max" and isinstance(got, list) and tuple(got) == expected:
        return "The right values, but in a list. Without the square brackets, two values after return make a tuple."
    if task == "min_max" and isinstance(got, tuple) and got[::-1] == expected and got != expected:
        return "The right values, the wrong way round: the smallest comes first."
    if task == "safe_sum" and isinstance(got, list) and tuple(got) == expected:
        return "The right values, but in a list. Without the square brackets, two values after return make a tuple."
    if task == "safe_sum" and isinstance(got, (int, float)):
        return "Two answers are wanted: the total, and the list of the values that were not numbers."
    if task == "fix_budget" and isinstance(got, list) and got != expected and sorted(got) == expected:
        return "The right categories, in another order: the result is always a sorted list."
    if task == "fix_budget" and isinstance(got, list) and any(args[0].get(c) == args[1].get(c) for c in got):
        return "Spending exactly the budget is not over: look at the comparison."
    return ""


def crash_tip(task: str, args, e: Exception, fn=None) -> str:
    """One line on the errors a task is known for."""
    if "NoneType" in str(e) and in_place_slip(fn):
        return in_place_slip(fn)
    if task == "min_max" and isinstance(e, ValueError) and not args[0]:
        return "Check for an empty list before you ask for min and max."
    if task == "min_max" and isinstance(e, IndexError) and not args[0]:
        return "An empty list has no first item: check for it before anything else."
    if task == "common_items" and "unsupported operand type(s) for &" in str(e):
        return "& works on sets, not on lists: turn both lists into sets first."
    if task == "count_letters" and isinstance(e, KeyError):
        return "The first time a letter shows up it is not in the dictionary yet: ask with get and a default of 0."
    if task == "fix_budget" and isinstance(e, KeyError):
        return f"There is a budget for {e}, but nobody spent anything on it: its total is 0, and that is not over."
    if task == "safe_sum" and isinstance(e, TypeError) and "NoneType" in str(e):
        return "Your to_number gave back None here: finish the first task, then come back to this one."
    return "Run it in the terminal to see the line."


def run_cases(task: str, fn, err, cases) -> None:
    """cases: list of (args, expected). Reports first failure."""
    if fn is None:
        report(task, False, err)
        return
    call, args = fn.__name__, ()
    try:
        for args, expected in cases:
            call = f"{fn.__name__}({', '.join(repr(a) for a in args)})"
            got = fn(*args)
            if got != expected or type(got) is not type(expected):
                msg = f"Not yet: {call} gave {got!r}, but it should be {expected!r}."
                tip = advice(task, args, got, expected, fn)
                report(task, False, f"{msg} {tip}" if tip else msg, repr(expected), repr(got))
                return
        report(task, True, "ok")
    except Exception as e:
        traceback.print_exc()
        report(task, False, f"{call} raised {sentence(f'{type(e).__name__}: {e}')} {crash_tip(task, args, e, fn)}")


# Chapters 1 to 6, 11, 12 and 16 to 18 are checked by checks.py.

# ---------- chapter 7: strings ----------
txt_mod, txt_err = load("text_tools")

fn, err = get_func(txt_mod, txt_err, "clean_name")
run_cases("clean_name", fn, err, [
    (("  riya   SHARMA ",), "Riya Sharma"), (("ARJUN",), "Arjun"), (("   ",), ""), (("meera\tnair",), "Meera Nair"),
    (("a b",), "A B"), (("priya",), "Priya"),
])

fn, err = get_func(txt_mod, txt_err, "count_words")
run_cases("count_words", fn, err, [
    (("Python is fun",), 3), (("  lots   of   spaces  ",), 3), (("",), 0), (("hello, world",), 2), (("one",), 1),
    (("tab\tand\nnew line",), 4),
])

# ---------- chapter 8: lists ----------
# Content standard: a failure says what happened, why, and what to try; a pass says what went right.
lst_mod, lst_err = load("lists")

fn, err = get_func(lst_mod, lst_err, "remove_duplicates")
if fn is None:
    report("remove_duplicates", False, err)
else:
    try:
        for items, expected in [([3, 1, 3, 2, 1], [3, 1, 2]), (["rice", "cookie", "rice"], ["rice", "cookie"]), ([], []),
                                ([5, 5, 5], [5]), ([2, 1], [2, 1])]:
            given = list(items)
            call = f"remove_duplicates({items!r})"
            got = fn(given)
            if got == expected and given != items:
                msg = (f"{call} gave the right list, but the list it was given changed too: it is now {given!r}. Start with "
                       "an empty list, and append to that.")
            elif got == expected:
                continue
            elif got is None:
                msg = f"{call} gave None. {none_tip(fn)}"
            elif not isinstance(got, list):
                kind = type(got).__name__
                why = {"set": "A set has no order, so the first-come order is lost.", "tuple": "The task wants a list.",
                       "dict": "Its keys are in the right order, but the task wants a list."}.get(kind, "The task wants a list.")
                msg = (f"{call} gave {got!r}, {an(kind)}. {why} Build a new list with a loop and append, as in the worked "
                       "example.")
            elif sorted(map(str, got)) == sorted(map(str, expected)) and got != expected:
                msg = (f"{call} gave {got!r}: the right items, but in a different order. A set loses the order; "
                       "build the result with a loop and append, as in the worked example.")
            elif len(got) > len(expected):
                msg = f"{call} gave {got!r}: some items appear twice. Append an item only when it is not in the result yet."
            elif got == [i for i in items if items.count(i) == 1]:
                msg = f"{call} gave {got!r}: only what was there once. Every item belongs in the answer, one time each."
            elif early_return(fn):
                msg = f"{call} gave {got!r}, but it should be {expected!r}. {early_return(fn)}"
            else:
                msg = f"{call} gave {got!r}, but it should be {expected!r}."
            report("remove_duplicates", False, msg, repr(expected), repr(got))
            break
        else:
            report("remove_duplicates", True, "Nice: each item once, and the original order kept. "
                   + ("That loop-and-append pattern is one you will use in almost every program." if called(fn, "append") else
                      "The loop with append from the worked example does the same, and you will meet it in almost every program."))
    except Exception as e:
        traceback.print_exc()
        tip = (in_place_slip(fn) if "NoneType" in str(e) else "") or "See Output for the line."
        report("remove_duplicates", False, f"{call} raised {type(e).__name__}: {e}. {tip}")

fn, err = get_func(lst_mod, lst_err, "top_n")
if fn is None:
    report("top_n", False, err)
else:
    try:
        marks = [72, 45, 90, 66]
        got = fn(marks, 2)
        if marks != [72, 45, 90, 66]:
            start = ("The answer is right, but top_n" if got == [90, 72] else "top_n gave back None, and it" if got is None
                     else f"top_n([72, 45, 90, 66], 2) gave {got!r}, and it")
            why = (".sort() sorts the list itself and gives back None; sorted() makes a new one. Try sorted()." if called(fn, "sort")
                   else "Work on a list of your own: sorted() makes a new one, and so does numbers.copy().")
            report("top_n", False, f"{start} changed the list it was given: the caller's list is now {marks}. {why}",
                   "[72, 45, 90, 66]", repr(marks))
        else:
            for args, expected in [(([72, 45, 90, 66], 2), [90, 72]), (([5, 1], 5), [5, 1]), (([3, 1, 2], 0), []),
                                   (([], 3), []), (([4, 4, 1], 2), [4, 4])]:
                got = fn(*args)
                if got != expected:
                    call = f"top_n({args[0]!r}, {args[1]!r})"
                    if got is None:
                        msg = f"{call} gave None. {none_tip(fn)}"
                    elif isinstance(got, list) and got != expected and got == sorted(expected):
                        msg = f"{call} gave {got!r}: the right numbers, but the biggest should come first."
                    elif isinstance(got, list) and got == sorted(set(args[0]), reverse=True)[: args[1]]:
                        msg = f"{call} gave {got!r}, but it should be {expected!r}: a set keeps only one of two equal numbers."
                    elif isinstance(got, list) and got and got == sorted(args[0])[: args[1]]:
                        msg = f"{call} gave {got!r}: smallest first. Ask sorted() for the biggest first with reverse=True."
                    elif isinstance(got, list) and len(got) != len(expected):
                        msg = f"{call} gave {len(got)} numbers but should give {len(expected)}. A slice like [:n] keeps the first n."
                    else:
                        msg = f"{call} gave {got!r}, but it should be {expected!r}."
                    report("top_n", False, msg, repr(expected), repr(got))
                    break
            else:
                report("top_n", True, "Well done: the biggest first, and the caller's list left exactly as it was. "
                       "Leaving inputs alone is a habit good developers are known for.")
    except Exception as e:
        traceback.print_exc()
        report("top_n", False, f"top_n raised {type(e).__name__}: {e}. See Output for the line.")

# ---------- chapter 9: dictionaries ----------
dct_mod, dct_err = load("dict_tools")

fn, err = get_func(dct_mod, dct_err, "count_letters")
run_cases("count_letters", fn, err, [
    (("Hello!",), {"h": 1, "e": 1, "l": 2, "o": 1}), (("A a",), {"a": 2}), (("123 ?!",), {}), (("",), {}),
    (("Mississippi",), {"m": 1, "i": 4, "s": 4, "p": 2}),
])


def same_values(task, fn, err, cases):
    """Like run_cases, but 200 and 200.0 count as the same answer."""
    if fn is None:
        report(task, False, err)
        return
    try:
        for args, expected in cases:
            got = fn(*args)
            if got != expected:
                call = f"{fn.__name__}({', '.join(repr(a) for a in args)})"
                spends, tip = args[0], ""
                if got is None:
                    tip = none_tip(fn)
                elif isinstance(got, dict) and got == {e["category"]: e["amount"] for e in spends}:
                    tip = "Each amount takes the place of the one before it. Add it to the total so far, which get can read."
                elif isinstance(got, dict) and got == {e["category"]: [x["category"] for x in spends].count(e["category"]) for e in spends}:
                    tip = "That is how many expenses there are, not how much they cost: add the amount, not 1."
                elif isinstance(got, dict) and len(spends) > 1 and got == {spends[0]["category"]: spends[0]["amount"]}:
                    tip = "Only the first expense is in it: a return inside the loop ends the function at once. Put it after the loop."
                report(task, False, f"Not yet: {call} gave {got!r}, but it should be {expected!r}. {tip}".strip(), repr(expected), repr(got))
                return
        report(task, True, "ok")
    except KeyError as e:
        traceback.print_exc()
        report(task, False, f"{fn.__name__} raised KeyError: {e}. The first time a category shows up it is not in the dictionary "
               "yet: ask with get and a default of 0.")
    except Exception as e:
        traceback.print_exc()
        report(task, False, f"{fn.__name__} raised {type(e).__name__}: {e}. Run it in the terminal to see the line.")


EXPENSES = [{"category": "food", "amount": 120}, {"category": "travel", "amount": 40}, {"category": "food", "amount": 80}]
fn, err = get_func(dct_mod, dct_err, "total_by_category")
same_values("total_by_category", fn, err, [
    ((EXPENSES,), {"food": 200, "travel": 40}), (([],), {}),
    (([{"category": "fun", "amount": 120.5}, {"category": "fun", "amount": 0.5}],), {"fun": 121.0}),
    (([{"category": "rent", "amount": 9000}],), {"rent": 9000}),
])

# ---------- chapter 10: tuples and sets ----------
st_mod, st_err = load("sets_tuples")

fn, err = get_func(st_mod, st_err, "common_items")
run_cases("common_items", fn, err, [
    ((["bread", "cookie", "mint"], ["mint", "bread", "jelly"]), ["bread", "mint"]), (([1, 2, 2, 3], [2, 2, 4]), [2]),
    (([1, 2], [3, 4]), []), (([], [1]), []), (([3, 2, 1], [1, 2, 3]), [1, 2, 3]),
])

fn, err = get_func(st_mod, st_err, "min_max")
run_cases("min_max", fn, err, [
    (([72, 45, 90],), (45, 90)), (([7],), (7, 7)), (([],), (None, None)), (([-3, -10, 4.5],), (-10, 4.5)),
])

# ---------- chapter 13: functions in depth ----------
fun_mod, fun_err = load("functions")

fn, err = get_func(fun_mod, fun_err, "add_item")
if fn is None:
    report("add_item", False, err)
else:
    try:
        first, second, third = fn("mint"), fn("bread"), fn("eggs")
        mine = ["mint"]
        given = fn("jelly", mine)
        own_empty = []
        fn("mint", own_empty)
        if second != ["bread"]:
            report("add_item", False, f'add_item("mint") then add_item("bread") gave {second!r}: the calls share one basket. '
                   "A default list is made once and reused; use None as the default.", "['bread']", repr(second))
        elif first != ["mint"] or third != ["eggs"]:
            report("add_item", False, f"Three calls without a basket gave {first!r}, {second!r}, {third!r}; each should hold one item.")
        elif given is not mine or mine != ["mint", "jelly"]:
            report("add_item", False, 'add_item("jelly", basket) should add to the basket it was given and return that same '
                   f"basket, but the caller's basket is still {mine!r} (a copy was changed instead).", "['mint', 'jelly']", repr(mine))
        elif own_empty != ["mint"]:
            report("add_item", False, 'A caller passed a basket that was still empty, add_item("mint", basket), and it stayed '
                   f"{own_empty!r}: the mint went into a new list. `if not basket` is true for an empty list as well. Ask exactly "
                   "whether nothing was given: `if basket is None`.", "['mint']", repr(own_empty))
        else:
            report("add_item", True, "ok")
    except Exception as e:
        traceback.print_exc()
        report("add_item", False, f"add_item raised {type(e).__name__}: {e}")


def collects_prices(fn) -> bool:
    """Does the def line have *prices, and discount after it?"""
    kinds = {p.name: p.kind for p in inspect.signature(fn).parameters.values()}
    return inspect.Parameter.VAR_POSITIONAL in kinds.values() and kinds.get("discount") is inspect.Parameter.KEYWORD_ONLY


fn, err = get_func(fun_mod, fun_err, "total")
if fn is None:
    report("total", False, err)
else:
    try:
        cases = [((100, 50), {}, 150.0), ((100, 50), {"discount": 10}, 135.0), ((), {}, 0.0), ((99.99, 0.01), {}, 100.0),
                 ((100, 10), {}, 110.0), ((10,), {"discount": 33}, 6.7)]
        for args, kw, expected in cases:
            call = "total(" + ", ".join([*map(repr, args), *(f"{k}={v!r}" for k, v in kw.items())]) + ")"
            got = fn(*args, **kw)
            if got != expected or type(got) is not float:
                tip = ""
                if got is None:
                    tip = none_tip(fn)
                elif got == expected:
                    tip = f"The number is right, but it is an {type(got).__name__}: the answer is always a float."
                elif isinstance(got, float) and round(got, 2) == expected:
                    tip = "The value is right but not rounded: round(..., 2) keeps two decimals."
                elif kw and got == round(float(sum(args)) - kw["discount"], 2):
                    tip = "That takes off rupees. The discount is a percentage of the sum."
                elif not collects_prices(fn):
                    tip = "The first line should be def total(*prices, discount=0): with the star, every price lands in prices."
                report("total", False, f"Not yet: {call} gave {got!r}, but it should be {expected!r}. {tip}".strip(), repr(expected), repr(got))
                break
        else:
            report("total", True, "ok")
    except TypeError as e:
        traceback.print_exc()
        if "argument" in str(e) and "total()" in str(e):
            report("total", False, f"total could not be called like {call}: {e}")
        else:
            report("total", False, f"{call} raised TypeError: {e}. "
                   + ("prices is a tuple: work with the sum of it." if collects_prices(fn) and "'tuple'" in str(e)
                      else "Run it in the terminal to see the line." if collects_prices(fn)
                      else "The first line should be def total(*prices, discount=0): with the star, every price lands in prices."))
    except Exception as e:
        traceback.print_exc()
        report("total", False, f"{call} raised {type(e).__name__}: {e}. Run it in the terminal to see the line.")

# ---------- chapter 14: errors ----------
err_mod, err_mod_err = load("errors")

fn, err = get_func(err_mod, err_mod_err, "to_number")
if fn is None:
    report("to_number", False, err)
else:
    try:
        call = "to_number"
        for args, expected in [(("12.5",), 12.5), ((" 7 ",), 7.0), (("-3",), -3.0), (("1e3",), 1000.0)]:
            call = f"to_number({args[0]!r})"
            got = fn(*args)
            if got != expected or type(got) is not float:
                tip = none_tip(fn) if got is None else "The answer is always a float." if got == expected else ""
                report("to_number", False, f"Not yet: to_number({args[0]!r}) gave {got!r}, but it should be {expected!r}. {tip}".strip(),
                       repr(expected), repr(got))
                break
        else:
            for bad in ("abc", "", "12a"):
                try:
                    got = fn(bad)
                except ValueError as e:
                    want = f"'{bad}' is not a number"
                    if bad and want not in str(e):
                        own = str(e).startswith("could not convert string to float")
                        tip = ("Those are Python's own words. Catch that error, and raise yours." if own
                               else "It should be the message from the task, with the bad text in single quotes.")
                        report("to_number", False, f"to_number({bad!r}) raised a ValueError with the message {str(e)!r}. {tip}",
                               want, str(e))
                        break
                except Exception as e:
                    traceback.print_exc()
                    report("to_number", False, f"to_number({bad!r}) raised {type(e).__name__}: {e}. It should raise a ValueError.")
                    break
                else:
                    report("to_number", False, f"to_number({bad!r}) gave back {got!r} instead of raising a ValueError. Whoever called it "
                           "does not notice that anything is wrong.")
                    break
            else:
                report("to_number", True, "ok")
    except Exception as e:
        traceback.print_exc()
        report("to_number", False, f"{call} raised {type(e).__name__}: {e}. This text is a number: float(...) can read it.")

fn, err = get_func(err_mod, err_mod_err, "safe_sum")
if fn is not None:
    try:
        empty = fn([])
        if empty is None:
            fn, err = None, f"safe_sum([]) gave None. {none_tip(fn)}"
        elif not isinstance(empty, tuple) or len(empty) != 2:
            fn, err = None, (f"safe_sum([]) gave {empty!r}. Give back two values at once, the total and the list of bad values: "
                             "(0.0, [])")
        elif type(empty[0]) is not float:
            fn, err = None, f"safe_sum([]) gave {empty!r}: the total should always be a float, so start it at 0.0. Then this is (0.0, [])"
    except Exception:
        pass  # run_cases below reports the error
run_cases("safe_sum", fn, err, [
    ((["10", "x", "2.5", ""],), (12.5, ["x", ""])), ((["1", "2"],), (3.0, [])), (([],), (0.0, [])),
    ((["abc"],), (0.0, ["abc"])), (([" 4 ", "1e1"],), (14.0, [])),
])

# ---------- chapter 15: files ----------
TMP = tempfile.mkdtemp(prefix="labbox-check-")
SAMPLE = "date,category,amount\n2026-03-02,food,120\n2026-03-02,travel,40.50\n\n2026-03-03,food,80\n2026-03-04,food,abc\n2026-03-04,travel,\n"


def tmp_file(name: str, text: str) -> str:
    path = os.path.join(TMP, name)
    with open(path, "w") as f:
        f.write(text)
    return path


ft_mod, ft_err = load("file_tools")

fn, err = get_func(ft_mod, ft_err, "read_totals")
if fn is None:
    report("read_totals", False, err)
else:
    try:
        cases = [
            ("sample.csv", SAMPLE, {"food": 200.0, "travel": 40.5}),
            ("header_only.csv", "date,category,amount\n", {}),
            ("quoted.csv", 'date,category,amount\n2026-03-05,"snacks, jelly",30\n2026-03-06,"snacks, jelly",12.25\n', {"snacks, jelly": 42.25}),
            ("decimals.csv", "date,category,amount\n2026-03-05,fun,0.1\n2026-03-06,fun,0.2\n", {"fun": 0.3}),
            ("cut_short.csv", "date,category,amount\n2026-03-19,food,80\n2026-03-20,food\n", {"food": 80.0}),
        ]
        name = text = ""
        for name, text, expected in cases:
            got = fn(tmp_file(name, text))
            if got != expected:
                why = ""
                if got is None:
                    why = none_tip(fn)
                elif name == "quoted.csv":
                    why = "One value has a comma inside its quotes: let the csv module read the file, split(\",\") cuts it in two."
                elif name == "decimals.csv" and isinstance(got, dict) and got.get("fun") == 0.1 + 0.2:
                    why = "Adding decimals leaves tiny leftovers: round each total to 2 decimals before you give the dictionary back."
                elif isinstance(got, dict) and set(got) == set(expected) and all(isinstance(v, str) for v in got.values()):
                    why = "The amounts are still text: turn each one into a number with float(...)."
                elif name == "sample.csv" and isinstance(got, dict) and got.get("food") == 80.0:
                    why = "Each amount takes the place of the one before it: add it to the total so far."
                report("read_totals", False, f"Not yet: for a file like\n{text.strip()}\nread_totals gave {got!r}, but it should be "
                       f"{expected!r}. {why}".strip(), repr(expected), repr(got))
                break
        else:
            report("read_totals", True, "ok")
    except Exception as e:
        traceback.print_exc()
        why = "Skip a row whose amount is missing or not a number."
        if name == "cut_short.csv" and isinstance(e, TypeError):
            why = ("The last row is cut short: it has no amount at all, so csv gives None for it, and float(None) raises a "
                   "TypeError. Catch (TypeError, ValueError).")
        report("read_totals", False, f"For a file like\n{text.strip()}\nread_totals raised {type(e).__name__}: {e}. {why}")

fn, err = get_func(ft_mod, ft_err, "save_lines")
if fn is None:
    report("save_lines", False, err)
else:
    try:
        path = tmp_file("out.txt", "old content that must go\n")
        n = fn(path, ["food: 200.00", "travel: 40.50"])
        text = open(path).read()
        n0 = fn(tmp_file("empty.txt", "x"), [])
        text0 = open(os.path.join(TMP, "empty.txt")).read()
        if text != "food: 200.00\ntravel: 40.50\n":
            report("save_lines", False, f"The file should contain each line followed by a new line, and nothing else; it contains {text!r}.",
                   repr("food: 200.00\ntravel: 40.50\n"), repr(text))
        elif n != 2 or n0 != 0:
            report("save_lines", False, f"save_lines should return how many lines it wrote: got {n!r} for 2 lines and {n0!r} for none.")
        elif text0 != "":
            report("save_lines", False, f"save_lines with no lines should leave an empty file; it contains {text0!r}.")
        else:
            report("save_lines", True, "ok")
    except Exception as e:
        traceback.print_exc()
        report("save_lines", False, f"save_lines raised {type(e).__name__}: {e}")

# ---------- chapter 19: a command-line program ----------
BIG = ("date,category,amount\n2026-03-01,rent,18000\n2026-03-02,food,120\n2026-03-03,shopping,799\n"
       "2026-03-03,food,abc\n2026-03-04,travel,60\n2026-03-05,food,80.5\n2026-03-06,fun,350\n")


def run_py(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd="/check/workspace/18-running-a-program", capture_output=True, text=True, timeout=20)


if not os.path.exists("/check/workspace/18-running-a-program/summary.py"):
    report("summary_top", False, "Could not find 18-running-a-program/summary.py in your workspace")
    report("summary_errors", False, "Could not find 18-running-a-program/summary.py in your workspace")
else:
    data = tmp_file("big.csv", BIG)
    try:
        r2, r3 = run_py("summary.py", data, "--top", "2"), run_py("summary.py", data)
        want2, want3 = "rent: 18000.00\nshopping: 799.00\n", "rent: 18000.00\nshopping: 799.00\nfun: 350.00\n"
        if r2.returncode != 0:
            report("summary_top", False, f"python3 summary.py big.csv --top 2 stopped with an error:\n{(r2.stderr or r2.stdout)[-600:]}")
        elif not r2.stdout.strip():
            report("summary_top", False, "python3 summary.py big.csv --top 2 printed nothing. Read the arguments, get the totals, and "
                   "print one line for each of the top categories.", want2, "(nothing)")
        elif r2.stdout != want2:
            report("summary_top", False, f"python3 summary.py big.csv --top 2 printed\n{r2.stdout}but it should print\n{want2}", want2, r2.stdout)
        elif r3.returncode != 0:
            report("summary_top", False, "With --top 2 it works. Without --top it should print the top 3, but it stopped with an "
                   f"error:\n{(r3.stderr or r3.stdout)[-600:]}")
        elif r3.stdout != want3:
            report("summary_top", False, f"Without --top it should print the top 3; it printed\n{r3.stdout}", want3, r3.stdout)
        else:
            report("summary_top", True, "ok")
    except subprocess.TimeoutExpired:
        report("summary_top", False, "summary.py did not finish within 20 seconds (is it waiting for input?)")

    try:
        missing = os.path.join(TMP, "missing.csv")
        r = run_py("summary.py", missing)
        imp = run_py("-c", "import summary")
        if "Traceback" in r.stderr:
            report("summary_errors", False, "A missing file should give one friendly line, not a traceback:\n" + r.stderr[-400:])
        elif f"File not found: {missing}" not in r.stderr:
            said = repr(r.stderr.strip()) if r.stderr.strip() else "nothing"
            report("summary_errors", False, f"For a missing file, stderr should say 'File not found: {missing}'; it said {said}"
                   + (f" and stdout said {r.stdout.strip()!r}. print(..., file=sys.stderr) sends a line to the error channel."
                      if r.stdout.strip() else ""))
        elif r.returncode != 1:
            report("summary_errors", False, f"The message is right. The exit code should be 1 for a missing file, and it was "
                   f"{r.returncode}: end the program with sys.exit(1) after the message.")
        elif imp.returncode != 0 or imp.stdout or imp.stderr:
            report("summary_errors", False, "import summary should print nothing (put the work under if __name__ == \"__main__\"); it printed "
                   + repr((imp.stdout + imp.stderr)[-300:]))
        else:
            report("summary_errors", True, "ok")
    except subprocess.TimeoutExpired:
        report("summary_errors", False, "summary.py did not finish within 20 seconds")

# ---------- chapter 20: the capstone ----------
rep_mod, rep_err = load("report")

KEYS = ["total", "count", "average", "biggest", "per_category", "bad_lines"]
MONTHS = [
    ("the five lines of five.csv",
     "date,category,amount\n2026-03-02,food,120\n2026-03-03,,45\n2026-03-03,travel,abc\n2026-03-04,rent,18000\n",
     [18120.0, 2, 9060.0, {"category": "rent", "amount": 18000.0}, {"food": 120.0, "rent": 18000.0}, [3, 4]]),
    ("a file with a blank line (line numbers must count it)",
     "date,category,amount\n2026-03-01,food,10\n\n2026-03-02,food,x\n2026-03-03,fun,20.5\n",
     [30.5, 2, 15.25, {"category": "fun", "amount": 20.5}, {"food": 10.0, "fun": 20.5}, [4]]),
    ("a file with only the header", "date,category,amount\n", [0.0, 0, 0.0, None, {}, []]),
    ("a file with amounts that need rounding",
     "date,category,amount\n2026-03-01,fun,10.1\n2026-03-02,fun,20.2\n2026-03-03,food,40.4\n",
     [70.7, 3, 23.57, {"category": "food", "amount": 40.4}, {"fun": 30.3, "food": 40.4}, []]),
    ("a file with a category of only spaces (line 3)",
     "date,category,amount\n2026-03-01,food,10\n2026-03-02,   ,45\n2026-03-03,fun,20\n",
     [30.0, 2, 15.0, {"category": "fun", "amount": 20.0}, {"food": 10.0, "fun": 20.0}, [3]]),
    ("a file with a row cut short after the date (line 3)",
     "date,category,amount\n2026-03-01,food,10\n2026-03-02\n2026-03-03,fun,20\n",
     [30.0, 2, 15.0, {"category": "fun", "amount": 20.0}, {"food": 10.0, "fun": 20.0}, [3]]),
]


def rounded(value):
    """The same value, with every number in it rounded to 2 decimals."""
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return round(value, 2) if isinstance(value, float) else value


def report_tip(key: str, got, want, label: str) -> str:
    if got != want and rounded(got) == want:
        return "The value is right but not rounded: the contract asks for 2 decimals."
    if key == "bad_lines" and "five.csv" in label and got == [4]:
        return "Line 3 has an amount but no category: that row is bad too."
    if key == "bad_lines" and "five.csv" in label and got == [3]:
        return "The amount in line 4 is abc, which is not a number: that row is bad too."
    if key == "bad_lines" and "blank" in label and got == [3]:
        return "The blank line counts too: reader.line_num knows the line the reader is on."
    if key == "bad_lines" and got == [] and "only spaces" in label:
        return "A category of only spaces is an empty one: take the spaces off before you ask."
    if key == "biggest" and isinstance(got, (tuple, list)):
        return "The contract asks for a dictionary with the keys category and amount."
    return ""


def report_crash_tip(label: str, e: Exception) -> str:
    if "header" in label and isinstance(e, ZeroDivisionError):
        return "With no good rows the count is 0: the average is 0.0 then, without dividing."
    if "header" in label and isinstance(e, ValueError):
        return "With no good rows there is no biggest one: check for an empty list first, and use None."
    if "cut short" in label and "NoneType" in str(e):
        return "In a row cut short, csv gives None for what is missing. None has no strip(), and float(None) raises a TypeError."
    return "Run it in the terminal to see the line."


fn, err = get_func(rep_mod, rep_err, "monthly_report")
if fn is None:
    report("monthly_report", False, err)
else:
    label = ""
    try:
        for n, (label, text, values) in enumerate(MONTHS):
            got = fn(tmp_file(f"month{n}.csv", text))
            if got is None:
                report("monthly_report", False, f"monthly_report gave back None. {none_tip(fn)}")
                break
            if not isinstance(got, dict):
                report("monthly_report", False, f"monthly_report should give back a dictionary; it gave {got!r}")
                break
            missing, extra = [k for k in KEYS if k not in got], [k for k in got if k not in KEYS]
            if missing or extra:
                report("monthly_report", False, "The report needs exactly the keys of the contract. "
                       + (f"Missing: {', '.join(missing)}. " if missing else "") + (f"Not in it: {', '.join(map(str, extra))}." if extra else ""),
                       ", ".join(KEYS), ", ".join(map(str, got)))
                break
            wrong = [(k, want) for k, want in zip(KEYS, values) if got[k] != want]
            if wrong:
                # A bad row that was kept, or a good one that was lost, changes everything else: name it first.
                k, want = next((w for w in wrong if w[0] == "bad_lines"), wrong[0])
                tip = report_tip(k, got[k], want, label)
                report("monthly_report", False, f"For {label}, {k!r} is {got[k]!r}, but it should be {want!r}. {tip}".strip(),
                       repr(want), repr(got[k]))
                break
        else:
            report("monthly_report", True, "ok")
    except Exception as e:
        traceback.print_exc()
        report("monthly_report", False, f"For {label}, monthly_report raised {type(e).__name__}: {e}. {report_crash_tip(label, e)}")

bud_mod, bud_err = load("budget")
fn, err = get_func(bud_mod, bud_err, "over_budget")
run_cases("fix_budget", fn, err, [
    (({"food": 500, "travel": 50}, {"food": 400, "travel": 100}), ["food"]),
    (({"food": 500}, {"food": 400, "fun": 100}), ["food"]),
    (({"b": 10, "a": 10}, {"b": 5, "a": 5}), ["a", "b"]),
    (({"food": 400}, {"food": 400}), []),
    (({}, {}), []),
])

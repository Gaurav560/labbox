"""Hidden checks for chapters 7 to 10, 13 to 15, 19 and 20 of Python from zero. The other chapters are in checks.py.

Prints one @@RESULT line per task. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter, so that a mistake in the
file of one chapter (an endless loop, a leftover exit()) never stops the check of another.
"""
import ast
import inspect
import json
import os
import subprocess
import sys
import tempfile
import traceback

from tips import (CRASH, W, an, broad_except, broad_tip, called, early_return, ended_with, equals_plus, get_func, in_loop,
                  in_place_slip, item_as_position, last_line, load, nodes, none_tip, not_called, only_the_name, plain_words,
                  python_says, sentence, starts_again, stop_endless_loops, stopped_at, text_tip, thrown_away, waiting,
                  without_brackets)

sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="labbox-check-")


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
    "money_left": "Two files, one in JSON and one in CSV, and together they give an answer that neither of them has alone. Nobody showed you the "
                  "way: you found it.",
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


def tmp_file(name: str, text: str) -> str:
    path = os.path.join(TMP, name)
    with open(path, "w") as f:
        f.write(text)
    return path


def advice(task: str, args, got, expected, fn=None) -> str:
    """One line on the likely mistake, for the wrong answers learners really give."""
    if got is None and task == "min_max" and not args[0]:
        return "An empty list needs two values as well: give back the tuple (None, None), so that low, high = min_max([]) works."
    if got is None:
        return none_tip(fn)
    tip = not_called(got) or text_tip(got, expected) or equals_plus(fn) or _specific(task, args, got, expected, fn) or thrown_away(fn)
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
    if task == "clean_name" and isinstance(got, str) and got.startswith("["):
        return "That is a list of words that was made into one text, with its brackets and quotes. join makes a text out of the words alone."
    if task == "clean_name" and isinstance(got, str) and got != expected and got.strip("\"'") == expected:
        return "Your quotes are part of the text now. Python shows quotes around every text, so that you see where it ends. Leave out your own."
    if task == "clean_name" and got == "Sunita Devi" != expected:
        return "The third word is lost. A name can have any number of words, so do not count on two."
    if task == "clean_name" and isinstance(got, str) and called(fn, "join") and got.lower() == " ".join(args[0].strip()).lower():
        return "join was given a text here, so it put a space between all the letters. It needs a list of words, and split() makes one."
    if task == "clean_name" and isinstance(got, str) and "\t" in got:
        return "\\t is a tab: a gap between two words, like a space. split() with no argument cuts at tabs too."
    if task == "clean_name" and isinstance(got, str) and "  " in got and args[0].count(" ") > 8:
        return ("There can be any number of spaces in a row, and replacing them two by two a few times is not enough for this many. split() with "
                "no argument takes a gap of any size.")
    if task == "clean_name" and isinstance(got, str) and "  " in got:
        return "There are still double spaces inside: split() with no argument, then join with one space."
    if task == "clean_name" and isinstance(got, str) and got != got.strip() and got.strip().lower() == expected.lower():
        where = "at both ends" if got[0] == got[-1] == " " else "at the start" if got[0] == " " else "at the end"
        return (f"There is still a space {where}. strip() takes away the spaces around a text, and join puts its glue only between the words, "
                "never at the ends.")
    if task == "clean_name" and isinstance(got, str) and "\t" in args[0] and got.lower() == expected.replace(" ", "").lower():
        return "The tab is gone, and nothing came in its place. It is a gap between two words, so one space belongs there."
    if task == "clean_name" and isinstance(got, str) and got.lower() == expected.replace(" ", "").lower():
        return "The words stick together: between two of them belongs one space."
    if task == "clean_name" and expected and got == expected.split()[0] != expected:
        return "Only the first word came back. " + (early_return(fn) or "All of them belong to the name, with one space between two of them.")
    if task == "clean_name" and isinstance(got, str) and got == expected.capitalize():
        return "Only the very first letter is a capital. .capitalize() takes the whole text as one piece; .title() looks at every word."
    if task == "clean_name" and isinstance(got, str) and got.lower() == expected.lower():
        return "The spaces are right. " + (thrown_away(fn) or only_the_name(fn)
                                           or "Each word should start with a capital letter and go on in small ones.")
    if task == "count_words" and isinstance(got, list):
        return "Those are the words themselves. The task asks how many there are: len counts the items of a list."
    if task == "count_words" and not args[0]:
        return "An empty text has no words, and that is the number 0."
    if task == "count_words" and args[0] and got == len(args[0]):
        return "That is the number of characters. " + (thrown_away(fn) or "Cut the text into words first, then count those.")
    if task == "count_words" and isinstance(got, int) and got > expected and any(c.args for c in called(fn, "split")):
        return "split(\" \") makes an empty piece for every extra space; split() with no argument does not."
    if task == "count_words" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "count_words" and got == len(set(args[0].split())) != expected:
        return "A word that comes twice counts twice, and a set keeps only one of the two. Count the words of the list."
    if task == "count_words" and called(fn, "isalpha") and got != expected:
        return "isalpha() says no to a piece with a comma or a digit in it, and that is a word as well: every piece between two gaps counts."
    if task == "count_words" and isinstance(got, int) and got > expected and (called(fn, "count") or got == args[0].count(" ") + 1):
        return "Several spaces can stand in a row, so counting spaces is not counting words. Cut the text into words, then count those."
    if task == "count_words" and got == args[0].count(" ") == expected - 1 and not called(fn, "split"):
        return "That is the number of spaces, and a word stands on both sides of each. Cut the text into words, then count those."
    if task == "count_words" and isinstance(got, int) and got < expected and "\t" in args[0]:
        return "\\t is a tab and \\n a new line, and they stand between words as well. split() with no argument cuts at all of them."
    if task == "count_words" and isinstance(got, int) and got < expected and any(c.args for c in called(fn, "split")):
        return "What stands in the brackets of split is the only place where it cuts. With nothing in them it cuts at every gap."
    if task == "count_words" and got == expected - 1 and nodes(fn, ast.Sub):
        return "That is one too few. The number of pieces is the number of words, and nothing has to be taken away."
    if task == "count_words" and got == expected + 1 and nodes(fn, ast.Add):
        return "That is one too many. A count starts at 0, and the number of pieces is the number of words."
    if task == "count_letters" and isinstance(got, dict) and any(not isinstance(k, str) for k in got):
        return "The keys should be the letters themselves."
    if task == "count_letters" and isinstance(got, dict) and any(len(k) > 1 for k in got):
        word = next(k for k in got if len(k) > 1)
        return (f"Everything is counted under {word!r}. In quotes it is a word, always the same one. Without quotes, {word} is the letter "
                "of this lap." if word in [n.value for n in nodes(fn, ast.Constant)] else
                "Those are whole words. A loop over the text itself gives one character per lap.")
    if task == "count_letters" and isinstance(got, dict) and any(not k.isalpha() for k in got):
        sign = next(k for k in got if not k.isalpha())
        return without_brackets(fn, "isalpha") or (f"{sign!r} is not a letter. isalpha() tells you which characters are letters, one at a time."
                                                   + (" isalnum() says yes to digits too." if called(fn, "isalnum") else ""))
    if task == "count_letters" and isinstance(got, dict) and any(k.isupper() for k in got):
        big = next(k for k in got if k.isupper())
        return without_brackets(fn, "lower") or thrown_away(fn) or (
            f"{big!r} is a capital letter. " + ("lower() makes small letters, and upper() makes capitals." if called(fn, "upper") else
                                                "Make the letters small with lower() before you count, so that A and a count together."))
    if task == "count_letters" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "count_letters" and got == {"a": 1} and expected == {"a": 2}:
        return ("The count is looked up under one letter and stored under another: A is looked up as A, and stored as a. Make the letter "
                "small first, and then use it in both places." if called(fn, "get") and not nodes(fn, ast.DictComp) else
                "A and a were counted apart, and then one count took the place of the other. Make the letters small first, before you count "
                "anything.")
    if task == "count_letters" and starts_again(fn):
        return starts_again(fn)
    if task == "count_letters" and got == {} and thrown_away(fn):
        return thrown_away(fn)
    if task == "count_letters" and got == {} and any(
            getattr(getattr(c, "func", None), "attr", "") == "isalpha" for n in nodes(fn, ast.Compare) for c in n.comparators):
        return "isalpha() gives True or False, and a letter is never equal to that. It is a whole question by itself: if, and then the call."
    if task == "count_letters" and got == {} and called(fn, "isalpha") and not any(
            getattr(c.func, "attr", "") == "isalpha" for c in in_loop(fn, ast.Call)):
        return "One space or one ! is enough, and isalpha() says no to the whole text. Ask about each character, inside the loop."
    if task == "count_letters" and isinstance(got, dict) and expected and got == {k: v + 1 for k, v in expected.items()}:
        return "Every count is one too many. The first time a letter comes, nothing has been counted yet: get has to start from 0."
    if task == "count_letters" and isinstance(got, dict) and expected and got == {k: v - 1 for k, v in expected.items()}:
        return "Every count is one too few. The first time a letter comes, it counts already: its count is 1 then, and not 0."
    if task == "count_letters" and isinstance(got, dict) and set(got) == set(expected) and set(got.values()) == {1}:
        return "Every letter counts 1. Add 1 to the count so far, which get can read."
    if task == "count_letters" and not isinstance(got, dict):
        return "The task wants a dictionary: every letter with its own count."
    if task == "common_items" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "common_items" and called(fn, "zip"):
        return "An item counts wherever it stands in the other list. Your code only compares items at the same position."
    if task == "common_items" and nodes(fn, ast.BitXor):
        return "^ keeps what is in only one of the two sets. You want what is in both."
    if task == "common_items" and called(fn, "set") and not nodes(fn, ast.For) and nodes(fn, ast.Sub):
        return "The minus sign keeps what is only in the first set. You want what is in both."
    if task == "common_items" and isinstance(got, list) and got == sorted(set(args[0]) | set(args[1])):
        return "Those are the items of either list. With two sets, & gives what is in both."
    if task == "common_items" and isinstance(got, list) and len(got) != len(set(got)):
        return "Some items appear twice: turn the lists into sets first."
    if task == "common_items" and isinstance(got, list) and sorted(got) == expected:
        return "The right items, in another order: give back sorted(...)."
    if task == "common_items" and isinstance(got, (set, frozenset, tuple)) and sorted(got) == expected:
        return "The right items, but the task wants a sorted list: sorted(...) gives back a list."
    if task == "min_max" and not args[0] and isinstance(got, tuple):
        if not got:
            return "An empty list needs two values as well, one for the smallest and one for the largest: None for each of them."
        if "None" in got:
            return "With quotes it is text. None is a value of its own, and it stands without quotes."
        return f"An empty list has no smallest and no largest number, so {got[0]!r} would be made up. Give back None for each of the two."
    if task == "min_max" and isinstance(got, tuple) and any(callable(x) for x in got):
        return "min and max stand there without their brackets. The names alone ask nothing: the list belongs in brackets behind each."
    if task == "min_max" and isinstance(got, set):
        return "Curly braces make a set. A set has no order, so nobody can tell which one is the smallest. Round brackets make a tuple."
    if task == "min_max" and args[0] and got in (min(args[0]), max(args[0])):
        return "That is one answer. Give back two at once, with a comma between them: the smallest and the largest."
    if task == "min_max" and isinstance(got, tuple) and made_up(got, args[0]):
        return made_up(got, args[0])
    if task == "min_max" and args[0] and got == (args[0][0], args[0][-1]):
        return "Those are the first and the last number, not the smallest and the largest."
    if task == "min_max" and isinstance(got, list) and tuple(got) == expected:
        return "The right values, but in a list. Without the square brackets, two values after return make a tuple."
    if task == "min_max" and isinstance(got, tuple) and got[::-1] == expected and got != expected:
        return "The right values, the wrong way round: the smallest comes first."
    if task == "safe_sum" and isinstance(got, list) and tuple(got) == expected:
        return "The right values, but in a list. Without the square brackets, two values after return make a tuple."
    if task == "safe_sum" and isinstance(got, tuple) and len(got) == 2 and not isinstance(got[1], list):
        return "The second answer is a list with the bad values themselves, each of them just as it came in."
    if task == "safe_sum" and isinstance(got, (int, float)):
        return "Two answers are wanted: the total, and the list of the values that were not numbers."
    if task == "safe_sum" and isinstance(got, tuple) and len(got) == 2 and isinstance(got[1], list):
        return _safe_sum_tip(args[0], *got, *expected, fn)
    if task == "fix_budget" and isinstance(got, list) and got != expected and sorted(got) == expected:
        return "The right categories, in another order: the result is always a sorted list."
    if task == "fix_budget" and isinstance(got, list) and any(args[0].get(c) == args[1].get(c) for c in got):
        return "Spending exactly the budget is not over: look at the comparison."
    if task == "fix_budget" and isinstance(got, (set, str, tuple)):
        return "The task wants a list, also when there is only one category in it, or none. sorted(...) always gives back a list."
    if task == "fix_budget" and isinstance(got, list):
        return early_return(fn) or _budget_tip(args[0], args[1], got, expected)
    return ""


def _budget_tip(totals: dict, budgets: dict, got: list, expected: list) -> str:
    """over_budget gave a list with a category too many, or one that is missing: why?"""
    more, lost = [c for c in got if c not in expected], [c for c in expected if c not in got]
    if more and more[0] not in budgets:
        return f"Nobody set a budget for {more[0]!r}, so it cannot be over one. Go through the budgets, as the loop of your colleague did."
    if more and more[0] not in totals:
        return f"Nobody spent anything on {more[0]!r}, and nothing spent is never over the budget."
    if lost and any(c not in totals for c in budgets):
        return f"{lost[0]!r} is over its budget. Does your loop stop at the first category that nobody spent anything on? It has to go on."
    if lost:
        return f"{totals[lost[0]]} is more than {budgets[lost[0]]}, if only by a little. Compare the two numbers as they are."
    return ""


def made_up(got, numbers) -> str:
    """The tip for a search that began with 0 or 999999 and never let go of it, or an empty text."""
    strange = [x for x in got if x not in numbers]
    return (f"{strange[0]!r} is not one of the numbers. A search starts with the first number of the list, not with a number of your own: "
            "every other number is then compared with a real one.") if strange else ""


def try_around_loop(fn) -> bool:
    return any(isinstance(n, (ast.For, ast.While)) for t in nodes(fn, ast.Try) for n in ast.walk(t))


def _safe_sum_tip(values: list, total, bad: list, want_total: float, want_bad: list, fn) -> str:
    """safe_sum gave two answers, but not the right ones: which of the known slips is it?"""
    broad = broad_except(fn, other="to_number")
    if early_return(fn) or starts_again(fn):
        return early_return(fn) or starts_again(fn)
    if try_around_loop(fn):
        return ("The loop stopped at the first bad value, because the try stands around the whole loop. Put the try inside the loop: "
                "then every value gets a try of its own.")
    if in_loop(fn, ast.Break):
        return "break ends the whole loop at the first bad value. Leave it out: after the except, the loop goes on by itself."
    if bad == values != want_bad:
        return "Every value landed in the list of bad ones, the good ones too. " + (
            f"Something in your try fails each time, and {broad.rstrip(':')} hides what it is. Write except ValueError: there and run it "
            "again: then Python shows the real error." if broad else "Is to_number finished? It raises a ValueError for each of them.")
    if any(b not in values for b in bad):
        return "The list should hold the bad values just as they came in, such as 'x', and not a message or an error about them."
    if bad == want_bad:
        if isinstance(total, (int, float)) and abs(total - want_total) < 1:
            return "The list is right, but the part of the total behind the point got lost. Leave out round(...) and int(...)."
        return "The list is right, the total is not. Add every good value to the total so far, with +=."
    if not bad:
        return ("Nothing went into the list of bad values. In the except block you know that a value is bad: that is the place to put it "
                "into the list.")
    if any(b not in want_bad for b in bad):
        return (f"{next(b for b in bad if b not in want_bad)!r} is a number, and it landed in the list of bad ones. Let to_number decide: it "
                "raises its error for the others only.")
    if set(bad) == set(want_bad):
        return f"{bad[0]!r} came more than once. Every bad value belongs in the list, also when the same one comes again."
    return f"{next(b for b in want_bad if b not in bad)!r} is missing from the list. It is not a number either."


def name_it(broad: str) -> str:
    """What is left to do when every answer is right, but an except catches everything. An empty text when none does."""
    return f"The answers are right, and one thing is left. {broad_tip(broad, 'except ValueError:')}" if broad else ""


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
    if task == "clean_name" and (isinstance(e, IndexError) or "to unpack" in str(e)):
        return "Not every name has two words, and one of only spaces has none. Go through all the words, however many there are."
    if task == "count_words" and called(fn, "sum") and "for +: 'int' and 'str'" in str(e):
        return "sum adds up numbers, and these are words. How many there are is a job for len."
    if task == "count_words" and "takes exactly one argument (0 given)" in str(e):
        return "count wants to know which thing to count. How many things a list has is a job for len, and the list goes into its brackets."
    if task == "count_letters" and isinstance(e, KeyError):
        return "The first time a letter shows up it is not in the dictionary yet: ask with get and a default of 0."
    if task == "fix_budget" and isinstance(e, KeyError) and e.args[0] in args[0]:
        return f"There is spending for {e}, but nobody set a budget for it, so it cannot be over one. Go through the budgets, as your colleague did."
    if task == "fix_budget" and isinstance(e, KeyError):
        return f"There is a budget for {e}, but nobody spent anything on it: its total is 0, and that is not over."
    if task == "fix_budget" and "'NoneType'" in str(e) and called(fn, "get"):
        return ("get gives None for a category that nobody spent anything on, and None cannot be compared with a number. Give get a second value: "
                "the one that counts then.")
    if task == "safe_sum" and isinstance(e, TypeError) and "NoneType" in str(e):
        return "Your to_number gave back None here: finish the first task, then come back to this one."
    if task == "safe_sum" and isinstance(e, TypeError) and "'str'" in str(e) and called(fn, "to_number"):
        return "What you add there is still a text. to_number gives back the number: add that one."
    if task == "safe_sum" and isinstance(e, ValueError):
        return ("The error about the bad value came through. safe_sum has to catch it: put the call of to_number into a try, inside the loop, "
                "with an except for this kind of error.")
    return plain_words(e, fn) or stopped_at(e)


def run_cases(task: str, fn, err, cases, left: str = "", ok: str = "ok") -> None:
    """cases: list of (args, expected). Reports first failure. left: what is still to do when every answer is right. ok: another
    message for a pass."""
    if fn is None:
        report(task, False, err)
        return
    call, args = fn.__name__, ()
    try:
        for args, expected in cases:
            call = f"{fn.__name__}({', '.join(repr(a) for a in args)})"
            got = fn(*args)
            if isinstance(expected, dict) and isinstance(got, dict):
                got = dict(got)  # a Counter or a defaultdict is a dictionary as well
            if got != expected or type(got) is not type(expected):
                msg = f"Not yet: {call} gave {got!r}, but it should be {expected!r}."
                tip = advice(task, args, got, expected, fn)
                report(task, False, f"{msg} {tip}" if tip else msg, repr(expected), repr(got))
                return
        report(task, not left, left or ok)
    except CRASH as e:
        traceback.print_exc()
        report(task, False, f"{call} raised {python_says(e)} {crash_tip(task, args, e, fn)}")


# ---------- chapter 7: strings ----------

def strings() -> None:
    txt_mod, txt_err = load("07-strings", "text_tools")

    fn, err = get_func(txt_mod, txt_err, "clean_name")
    run_cases("clean_name", fn, err, [
        (("  riya   SHARMA ",), "Riya Sharma"), (("ARJUN",), "Arjun"), (("   ",), ""), (("meera\tnair",), "Meera Nair"),
        (("a b",), "A B"), (("priya",), "Priya"), (("sunita DEVI  rao",), "Sunita Devi Rao"), (("anil         kumar",), "Anil Kumar"),
    ])

    fn, err = get_func(txt_mod, txt_err, "count_words")
    run_cases("count_words", fn, err, [
        (("Python is fun",), 3), (("  lots   of   spaces  ",), 3), (("",), 0), (("hello, world",), 2), (("one",), 1),
        (("tab\tand\nnew line",), 4), (("the cat and the dog",), 5),
    ], ok="ok" if fn is None or any(not c.args for c in called(fn, "split")) else
       "Correct, even with extra spaces, tabs and new lines. split() with no argument does all of this in one step.")


# ---------- chapter 8: lists ----------

def _once_tip(fn, items: list, got: list, expected: list, changed: bool) -> str:
    """remove_duplicates gave a list, but not the right one: which of the known slips is it?"""
    first = fn.__code__.co_varnames[0]
    asked = [n for n in nodes(fn, ast.Compare) if getattr(n.comparators[0], "id", "") == first]
    laps = [loop.target.id for loop in nodes(fn, ast.For) if isinstance(loop.target, ast.Name)]
    build = "build the result with a loop and append, as in the worked example."
    if any(isinstance(x, list) for x in got):
        return "The whole list goes in on every lap. Append only the item of this lap."
    if any(isinstance(n.ops[0], ast.NotIn) for n in asked) and not got:
        return f"Every item is in {first}, so a question about {first} never lets one through. Ask about your new list."
    if any(isinstance(n.ops[0], ast.In) for n in asked) and got == items:
        return f"Every item is in {first}, the list it comes from, so that question says yes each time. Ask about your new list."
    if item_as_position(fn):
        return item_as_position(fn)
    if got == items and called(fn, "append") and any(getattr(r.value, "id", "") == first for r in nodes(fn, ast.Return)):
        return f"That is the list that went in. Your new list has a name of its own: give that one back, and not {first}."
    if any(isinstance(n.ops[0], ast.NotEq) and getattr(n.left, "id", "") in laps and isinstance(n.comparators[0], ast.Name)
           and n.comparators[0].id not in laps for n in nodes(fn, ast.Compare)):
        return "A single item is never equal to a whole list, so != says yes every time. not in asks whether it is inside the list."
    if sorted(map(str, got)) == sorted(map(str, expected)):
        why = ("Taking items out of a list while a loop goes through it makes the loop jump over some, and the caller's list is changed as well. "
               "Leave it alone, and" if changed else
               "A set loses the order;" if called(fn, "set") or nodes(fn, ast.Set, ast.SetComp) else
               "Each item belongs where it came first, so do not sort them:" if called(fn, "sorted") or called(fn, "sort") else
               "insert(0, ...) puts every new item in front of the others:" if called(fn, "insert") else
               "remove takes out the first match, and that is the one that has to stay:" if called(fn, "remove") else
               "Each item belongs where it came first:")
        return f"The right items, but in a different order. {why} {build}"
    if len(got) > len(expected):
        return "Some items appear twice. Append an item only when it is not in the result yet."
    if got == [i for i in items if items.count(i) == 1]:
        return ("An item that comes again is taken out again. Let it stay: when it comes a second time, there is nothing to do." if called(
            fn, "remove") else "Only what was there once came back. Every item belongs in the answer, one time each.")
    if early_return(fn) or starts_again(fn):
        return early_return(fn) or starts_again(fn)
    if in_loop(fn, ast.Break):
        return "break ends the whole loop at the first item that comes again. Leave it out: the loop goes on with the next item by itself."
    if not got and any(isinstance(n.ops[0], ast.Gt) for n in nodes(fn, ast.Compare)) and called(fn, "count"):
        return "At the start your new list is empty, so every count in it is 0, and > 1 lets nothing in. An item belongs in while its count is 0."
    if not got and in_loop(fn, ast.For):
        return ("The inner loop goes through your new list. That is empty at the start, so the inner loop has no lap at all, and nothing ever "
                "gets in. not in asks about the whole list in one question.")
    if got == list(dict.fromkeys(items[:-1])) != expected:
        return "The last item is missing." + (" range(len(...)) stops in time by itself: take nothing away from it." if nodes(fn, ast.Sub) else "")
    if any(isinstance(a.value, ast.List) and a.value.elts for a in in_loop(fn, ast.Assign)):
        return "= [...] puts a new list in the place of the old one, so only one item is left at the end. append adds to the list you have."
    return thrown_away(fn)


def _top_tip(fn, numbers: list, n: int, got, expected: list) -> str:
    """top_n gave the wrong answer: which of the known slips is it?"""
    if got is None:
        return none_tip(fn)
    if not_called(got) or text_tip(got, expected):
        return not_called(got) or text_tip(got, expected)
    if isinstance(got, tuple) and list(got) == expected:
        return "The right numbers, but as a tuple, with round brackets. The task wants a list, and a slice of a list is a list already."
    if isinstance(got, (int, float)):
        return ("That is all of them added up. The task wants the numbers themselves, in a list." if called(fn, "sum") else
                "That is one number. The task wants a list, even for one: a slice has a colon in its brackets.")
    if not isinstance(got, list):
        return "The task wants a list."
    if thrown_away(fn):
        return thrown_away(fn)
    if got == sorted(expected):
        return "The right numbers, but the biggest should come first."
    if got == sorted(set(numbers), reverse=True)[:n]:
        return "A set keeps only one of two equal numbers."
    if n == 0 and any(isinstance(m.op, ast.USub) and isinstance(m.operand, ast.Name) for m in nodes(fn, ast.UnaryOp)):
        return "For n = 0, [-n:] means [-0:], and that is the same as [0:]: the whole list. Put the biggest first, and keep the first n with [:n]."
    if got and got == sorted(numbers)[:n]:
        return ("With a key, sorted compares something else than the numbers. Leave it out." if any(
            k.arg == "key" for c in nodes(fn, ast.Call) for k in c.keywords) else
            "Smallest first. Ask sorted() for the biggest first with reverse=True.")
    if got == numbers[:n] and not called(fn, "sorted") and not called(fn, "sort"):
        return "Those are the first ones of the list as it was given. Sort it first, the biggest at the front, and then keep the first n."
    if got == numbers:
        return "That is the list just as it was given, and nobody has put it in order. Sort it first, also when n is bigger than the list."
    if got == sorted(numbers[:n], reverse=True):
        return f"That sorts only the first {n} of the list. Sort the whole list first, and then keep the first n."
    if got == numbers[::-1][:n]:
        return "That is the list backwards. [::-1] and reverse() only turn a list round, so it has to be in order first."
    if made_up(got, numbers):
        return made_up(got, numbers)
    if n and got == sorted(numbers, reverse=True)[n:]:
        return "[n:] begins behind the first n and keeps the rest. The first n stand in front of the colon: [:n]."
    if len(got) != len(expected):
        return "The number of items is not right: a slice like [:n] keeps the first n."
    if called(fn, "max") and len(set(got)) == 1:
        return "max finds the same number again, because it is still in the list. Sort the numbers instead."
    return ""


def lists() -> None:
    lst_mod, lst_err = load("08-lists", "lists")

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
                    how = next((name for name in ("pop", "remove", "clear") if called(fn, name)), "")
                    msg = (f"{call} gave the right list, but the list it was given changed too: it is now {given!r}. "
                           + (f"{how} takes items out of the caller's own list. A for loop goes through it and leaves it as it was." if how else
                              "Start with an empty list, and append to that."))
                elif got == expected:
                    continue
                elif got is None:
                    msg = f"{call} gave None. {none_tip(fn)}"
                elif not isinstance(got, list):
                    kind = type(got).__name__
                    why = {"set": "A set has no order, so the first-come order is lost.",
                           "dict": "Its keys are in the right order, but the task wants a list."}.get(kind, "The task wants a list.")
                    msg = f"{call} gave {got!r}, {an(kind)}. " + (text_tip(got, expected) or not_called(got) or (
                        f"{why} Build a new list with a loop and append, as in the worked example."))
                else:
                    tip = _once_tip(fn, items, got, expected, given != items)
                    msg = f"{call} gave {got!r}, but it should be {expected!r}. {tip}".strip()
                report("remove_duplicates", False, msg, repr(expected), repr(got))
                break
            else:
                report("remove_duplicates", True, "Nice: each item once, and the original order kept. "
                       + ("That loop-and-append pattern is one you will use in almost every program." if called(fn, "append") else
                          "The loop with append from the worked example does the same, and you will meet it in almost every program."))
        except CRASH as e:
            traceback.print_exc()
            tip = ("An empty list has no first item. Start with an empty list of your own: the loop brings the first item by itself."
                   if isinstance(e, IndexError) and not items else item_as_position(fn) if isinstance(e, IndexError) else "")
            report("remove_duplicates", False, f"{call} raised {python_says(e)} {tip or plain_words(e, fn) or stopped_at(e)}")

    fn, err = get_func(lst_mod, lst_err, "top_n")
    if fn is None:
        report("top_n", False, err)
    else:
        call = "top_n([72, 45, 90, 66], 2)"
        try:
            for numbers, n, expected in [([72, 45, 90, 66], 2, [90, 72]), ([5, 1], 5, [5, 1]), ([3, 1, 2], 0, []), ([], 3, []),
                                         ([4, 4, 1], 2, [4, 4]), ([-5, -1, -3], 2, [-1, -3]), ([1, 4, 2], 9, [4, 2, 1])]:
                call, given = f"top_n({numbers!r}, {n!r})", list(numbers)
                got = fn(given, n)
                if given != numbers:
                    start = ("The answer is right, but top_n" if got == expected else "top_n gave back None, and it" if got is None
                             else f"{call} gave {got!r}, and it")
                    why = (".sort() sorts the list itself and gives back None; sorted() makes a new one. Try sorted()." if called(fn, "sort")
                           else "Work on a list of your own: sorted() makes a new one, and so does numbers.copy().")
                    report("top_n", False, f"{start} changed the list it was given: the caller's list is now {given}. {why}",
                           repr(numbers), repr(given))
                    break
                if got != expected:
                    msg = f"{call} gave {got!r}, but it should be {expected!r}. {_top_tip(fn, numbers, n, got, expected)}".strip()
                    report("top_n", False, msg, repr(expected), repr(got))
                    break
            else:
                report("top_n", True, "Well done: the biggest first, and the caller's list left exactly as it was. "
                       "Leaving inputs alone is a habit good developers are known for.")
        except CRASH as e:
            traceback.print_exc()
            tip = ""
            if isinstance(e, IndexError):
                tip = "Nothing stands at that position: there can be fewer numbers than n. A slice never goes too far, it stops at the end by itself."
            elif "empty" in str(e) and called(fn, "max"):
                tip = ("There can be fewer numbers than n, and an empty list has no biggest one. Stop when nothing is left, or take a slice of the "
                       "sorted list: it stops at the end by itself.")
            elif type(e) is NameError and getattr(e, "name", "") == "reverse":
                tip = "reverse is a setting of sorted, and a setting needs its value too: reverse=True."
            elif "'bool' object is not subscriptable" in str(e):
                tip = "The slice stands inside the round brackets, right behind True, so it cuts True and not the list. Close the round bracket first."
            report("top_n", False, f"{call} raised {python_says(e)} {tip or plain_words(e, fn) or stopped_at(e)}")


# ---------- chapter 9: dictionaries ----------

def _totals_tip(fn, spends: list, got, expected: dict) -> str:
    """total_by_category gave the wrong answer: which of the known slips is it?"""
    if got is None:
        return none_tip(fn)
    if isinstance(got, (int, float)):
        return "That is one number for all of them. The task wants a dictionary: a total of its own for each category."
    if not isinstance(got, dict):
        return not_called(got) or text_tip(got, expected) or (
            "Those are the pairs of the dictionary. Give back the dictionary itself, without .items()." if called(fn, "items") else
            "The task wants a dictionary: a total of its own for each category.")
    costs = {}
    for e in spends:
        costs.setdefault(e["category"], []).append(e["amount"])
    if equals_plus(fn):
        return equals_plus(fn)
    if got == {} and thrown_away(fn):
        return thrown_away(fn)
    if any(c.args and getattr(c.args[0], "value", "") == "category" for c in called(fn, "get") if len(c.args) > 1) and list(got) != ["category"]:
        return "get looks under the word category, and nothing is stored there. It needs the same key as the square brackets in front of the =."
    if got == {c: a[-1] for c, a in costs.items()}:
        return "Each amount takes the place of the one before it. Add it to the total so far, which get can read."
    if got == {c: len(a) for c, a in costs.items()}:
        return "That is how many expenses there are, not how much they cost: add the amount, not 1."
    if len(spends) > 1 and got == {spends[0]["category"]: spends[0]["amount"]}:
        return "Only the first expense is in it: a return inside the loop ends the function at once. Put it after the loop."
    if list(got) == ["category"]:
        return "Everything lies under the word category. The key has to be what stands under category in this expense: food, travel and so on."
    if starts_again(fn):
        return starts_again(fn)
    if any(isinstance(v, str) for v in got.values()):
        return "The totals are texts, as their quotes show. Give back the numbers, without str(...) or an f-string."
    if any(k not in expected for k in got):
        strange = next(k for k in got if k not in expected)
        return (f"Nobody spent anything on {strange!r} here. The categories can be any words, so take each one from the expense itself, and make "
                "its key when it comes for the first time.")
    if (called(fn, "int") or called(fn, "round")) and set(got) == set(expected) and all(abs(got[c] - expected[c]) < 2 for c in got):
        return "The part behind the point got lost. Add the amounts just as they are, without int(...) or round(...)."
    if got == {c: max(a) for c, a in costs.items()}:
        return "That is the biggest amount of each category. The total is all its amounts added up."
    if got == {c: sum(a) + a[0] for c, a in costs.items()}:
        return ("The first amount of each category counts twice: once when its key is made, and once more when it is added. Only one of the two "
                "belongs there.")
    if got == {c: sum(a[1:]) for c, a in costs.items()}:
        return "The first amount of each category is lost. When a key is made, it starts with that first amount, and not with 0."
    if spends and got.get(spends[-1]["category"]) == sum(e["amount"] for e in spends):
        return "One total runs on through all the categories. Each category needs its own: read it from the dictionary, under its key."
    return thrown_away(fn)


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
                tip = _totals_tip(fn, args[0], got, expected)
                report(task, False, f"Not yet: {call} gave {got!r}, but it should be {expected!r}. {tip}".strip(), repr(expected), repr(got))
                return
        report(task, True, "ok")
    except KeyError as e:
        traceback.print_exc()
        known = any(x["category"] == e.args[0] for x in args[0])
        why = ("The first time a category shows up it is not in the dictionary yet: ask with get and a default of 0." if known else
               "An expense is a dictionary, so its values have no positions. They are read by their keys, category and amount." if isinstance(
                   e.args[0], int) else "An expense has two keys, category and amount, both in small letters.")
        report(task, False, f"{fn.__name__} raised KeyError: {e}. {why}")
    except CRASH as e:
        traceback.print_exc()
        report(task, False, f"{fn.__name__} raised {python_says(e)} {plain_words(e, fn) or stopped_at(e)}")


EXPENSES = [{"category": "food", "amount": 120}, {"category": "travel", "amount": 40}, {"category": "food", "amount": 80}]


def dictionaries() -> None:
    dct_mod, dct_err = load("09-dictionaries", "dict_tools")

    fn, err = get_func(dct_mod, dct_err, "count_letters")
    run_cases("count_letters", fn, err, [
        (("Hello!",), {"h": 1, "e": 1, "l": 2, "o": 1}), (("A a",), {"a": 2}), (("aA",), {"a": 2}), (("123 ?!",), {}), (("",), {}),
        (("Mississippi",), {"m": 1, "i": 4, "s": 4, "p": 2}),
    ], ok="ok" if fn is None or not called(fn, "Counter") else "Right, and in one line. A Counter is a dictionary that counts by itself: chapter "
       "12 is about it. The line with get and a default does the same by hand.")

    fn, err = get_func(dct_mod, dct_err, "total_by_category")
    same_values("total_by_category", fn, err, [
        ((EXPENSES,), {"food": 200, "travel": 40}), (([],), {}),
        (([{"category": "fun", "amount": 120.5}, {"category": "fun", "amount": 0.5}],), {"fun": 121.0}),
        (([{"category": "rent", "amount": 9000}],), {"rent": 9000}),
        (([{"category": "food", "amount": 99.5}, {"category": "food", "amount": 45.25}],), {"food": 144.75}),
    ])


# ---------- chapter 10: tuples and sets ----------

def tuples_and_sets() -> None:
    st_mod, st_err = load("10-tuples-and-sets", "sets_tuples")

    fn, err = get_func(st_mod, st_err, "common_items")
    run_cases("common_items", fn, err, [
        # First the two that never come out sorted by luck. Python gives the numbers 8, 1, 3 of a set in exactly this order.
        (([1, 8, 3], [8, 3, 5, 1]), [1, 3, 8]),
        ((["rice", "mint", "salt", "eggs", "bread", "oil", "jam", "corn"], ["corn", "salt", "bread", "jam", "rice", "oil", "mint", "eggs"]),
         ["bread", "corn", "eggs", "jam", "mint", "oil", "rice", "salt"]),
        ((["bread", "cookie", "mint"], ["mint", "bread", "jelly"]), ["bread", "mint"]), (([1, 2, 2, 3], [2, 2, 4]), [2]),
        (([1, 2], [3, 4]), []), (([], [1]), []), (([3, 2, 1], [1, 2, 3]), [1, 2, 3]), (([2, 1, 2, 3], [3, 2, 1]), [1, 2, 3]),
    ])

    fn, err = get_func(st_mod, st_err, "min_max")
    run_cases("min_max", fn, err, [
        (([72, 45, 90],), (45, 90)), (([7],), (7, 7)), (([],), (None, None)), (([-3, -10, 4.5],), (-10, 4.5)), (([-2, -5],), (-5, -2)),
        (([9 * 10**12, 4 * 10**12],), (4 * 10**12, 9 * 10**12)), (([-4 * 10**12, -9 * 10**12],), (-9 * 10**12, -4 * 10**12)),
    ])


# ---------- chapter 13: functions in depth ----------

def collects_prices(fn) -> bool:
    """Does the def line have *prices, and discount after it?"""
    kinds = {p.name: p.kind for p in inspect.signature(fn).parameters.values()}
    return inspect.Parameter.VAR_POSITIONAL in kinds.values() and kinds.get("discount") is inspect.Parameter.KEYWORD_ONLY


FIRST_LINE = ("The first line should be def total(*prices, discount=0): with the star, every price lands in prices, and the discount can only be "
              "given by its name.")


def _price_tip(fn, args, kw: dict, got, expected: float) -> str:
    """total gave the wrong answer: which of the known slips is it?"""
    percent, whole = kw.get("discount", 0), sum(args)
    exact = whole * (1 - percent / 100)
    if got is None:
        return none_tip(fn)
    if not_called(got) or text_tip(got, expected):
        return not_called(got) or text_tip(got, expected)
    if not isinstance(got, (int, float)):
        return "The answer is one number, and always a float."
    if got == expected:
        return f"The number is right, but it is an {type(got).__name__}: the answer is always a float."
    if not collects_prices(fn):
        return FIRST_LINE
    if early_return(fn):
        return early_return(fn)
    if isinstance(got, float) and round(got, 2) == expected:
        return thrown_away(fn) or "The value is right but not rounded: round(..., 2) keeps two decimals."
    if percent and got == round(whole - percent, 2):
        return "That takes off rupees. The discount is a percentage of the sum."
    if percent and got == round(whole - percent / 100, 2):
        return f"* comes before -, so 1 - {percent} / 100 is torn apart. Brackets around it keep it together."
    if percent and got == round(whole * (1 - percent), 2):
        return f"discount is {percent} here, and that means {percent} percent: divide it by 100 first."
    if percent and got == round(whole * (1 + percent / 100), 2):
        return "The discount was added. It makes the sum smaller, so it has to be taken off."
    if percent and got == whole:
        return ("// cuts off everything behind the point, so 10 // 100 is 0. / gives 0.1." if nodes(fn, ast.FloorDiv) else
                "Nothing was taken off. The discount can be any percent, so the calculation has to use the name discount.")
    if args and got == 0:
        return "Without a discount the whole sum is left. This is only the part that a discount takes away."
    if args and not percent and got < expected:
        return "There is no discount in this call, so nothing should be taken off."
    if got in (round(exact), round(exact, 1)):
        return "That is rounded too much. round(..., 2) keeps two decimals."
    if abs(got - expected) < 0.02:
        return ("The rest behind the second decimal was cut off. round(..., 2) looks at it, and rounds up or down." if called(fn, "int") else
                "Something was rounded too early. Add up all the prices, take the discount off, and round once, at the very end.")
    return ""


def _basket_tip(second) -> str:
    """Two calls without a basket, and the second one did not give ["bread"]: why?"""
    if not isinstance(second, list):
        return "That is not a basket. Give back the whole list, with the item in it."
    if not second:
        return "The basket came back empty: the item never went in. Append it before the return, also when the basket is new."
    if second == ["bread", "bread"]:
        return "The item is in there twice. A new basket starts empty, [], and the append puts the item in."
    return "The calls share one basket. A default list is made once and reused; use None as the default."


def functions_in_depth() -> None:
    fun_mod, fun_err = load("13-functions-in-depth", "functions")

    fn, err = get_func(fun_mod, fun_err, "add_item")
    if fn is None:
        report("add_item", False, err)
    else:
        try:
            baskets, seen = [], []
            for thing in ("mint", "bread", "eggs"):
                baskets.append(fn(thing))
                seen.append(list(baskets[-1]) if isinstance(baskets[-1], list) else baskets[-1])  # as it is now: a shared basket grows later
            first, second, third = seen
            mine = ["mint"]
            given = fn("jelly", mine)
            own_empty = []
            fn("mint", own_empty)
            if first is None or second is None:
                report("add_item", False, f'add_item("mint") gave None. {none_tip(fn)} The basket has to come back.', "['mint']", "None")
            elif second != ["bread"]:
                report("add_item", False, f'add_item("mint") and then add_item("bread") gave {second!r}, but it should be ["bread"]. '
                       + _basket_tip(second), "['bread']", repr(second))
            elif first != ["mint"] or third != ["eggs"]:
                report("add_item", False, f"Three calls without a basket gave {first!r}, {second!r}, {third!r}; each should hold one item.")
            elif baskets[0] != ["mint"]:
                report("add_item", False, f'add_item("mint") gave ["mint"], and after two more calls that same basket holds {baskets[0]!r}. The calls '
                       "share one basket. A default list is made once and reused; use None as the default.", "['mint']", repr(baskets[0]))
            elif given is None:
                report("add_item", False, 'add_item("jelly", basket) gave None. Without a basket the answer is right, but with one the function '
                       "never comes to its return. The return belongs at the end, in line with the if, and not inside it.",
                       "['mint', 'jelly']", "None")
            elif given is mine and mine == ["mint"]:
                report("add_item", False, "add_item(\"jelly\", basket) gave back the basket without the jelly. The append stands inside the if, so "
                       "it runs only when no basket was given. It belongs behind the if, in line with it.", "['mint', 'jelly']", repr(mine))
            elif mine != ["mint", "jelly"]:
                report("add_item", False, 'add_item("jelly", basket) should add to the basket it was given and return that same '
                       f"basket, but the caller's basket is still {mine!r}: the jelly went into another list, a copy or a new one. Make a new "
                       "list only when no basket was given.", "['mint', 'jelly']", repr(mine))
            elif given != mine:
                report("add_item", False, 'add_item("jelly", basket) put the jelly into the basket, and that is right. But it gave back '
                       f"{given!r}, and the task wants the whole basket back.", "['mint', 'jelly']", repr(given))
            elif own_empty != ["mint"]:
                report("add_item", False, 'A caller passed a basket that was still empty, add_item("mint", basket), and it stayed '
                       f"{own_empty!r}: the mint went into a new list. `if not basket` is true for an empty list as well. Ask exactly "
                       "whether nothing was given: `if basket is None`.", "['mint']", repr(own_empty))
            else:
                report("add_item", True, "ok" if given is mine else PASS["add_item"] + " One small thing: when a basket is given, your function gives "
                       "back a copy of it. The copy is not needed: the jelly is in the basket itself, so give that one back.")
        except CRASH as e:
            traceback.print_exc()
            quoted = any(getattr(c, "value", "") == "None" for n in nodes(fn, ast.Compare) for c in n.comparators)
            tip = (thrown_away(fn) if any(isinstance(n.value, ast.Compare) for n in nodes(fn, ast.Expr)) else
                   "In quotes, \"None\" is a text. The default is the value None, and it stands without quotes." if quoted else
                   "Without a basket, basket is None, and None has no append. Ask for that first, and make a new list for it; then append."
                   if "'NoneType' object has no attribute 'append'" in str(e) else
                   "A call may leave the basket out, so basket needs a default value in the def line: None." if "missing" in str(e) else
                   "That name has a value only when no basket was given. Use the one name basket for both: when it is None, a new list goes into it."
                   if isinstance(e, UnboundLocalError) else plain_words(e, fn) or stopped_at(e))
            report("add_item", False, f"add_item raised {python_says(e)} {tip}".strip())

    fn, err = get_func(fun_mod, fun_err, "total")
    if fn is None:
        report("total", False, err)
    else:
        try:
            cases = [((100, 50), {}, 150.0), ((100, 50), {"discount": 10}, 135.0), ((), {}, 0.0), ((99.99, 0.01), {}, 100.0),
                     ((100, 50, 10), {}, 160.0), ((10,), {"discount": 33}, 6.7), ((0.99, 0.99, 0.99), {"discount": 33}, 1.99)]
            for args, kw, expected in cases:
                call = "total(" + ", ".join([*map(repr, args), *(f"{k}={v!r}" for k, v in kw.items())]) + ")"
                got = fn(*args, **kw)
                if got != expected or type(got) is not float:
                    tip = _price_tip(fn, args, kw, got, expected)
                    report("total", False, f"Not yet: {call} gave {got!r}, but it should be {expected!r}. {tip}".strip(), repr(expected), repr(got))
                    break
            else:
                report("total", True, "ok")
        except TypeError as e:
            traceback.print_exc()
            if "argument" in str(e) and "total()" in str(e):
                tip = ("A call may leave the discount out, so it needs a default value in the def line: 0." if "missing" in str(e) and
                       "'discount'" in str(e) else "After the star, the discount needs its name: discount." if "'discount'" in str(e) else
                       "Any number of prices has to fit in, also none. The first line should be def total(*prices, discount=0).")
                report("total", False, f"total could not be called like {call}: {sentence(str(e))} {tip}")
            else:
                report("total", False, f"{call} raised TypeError: {e}. "
                       + (FIRST_LINE if not collects_prices(fn) else
                          "discount is None when nobody gives one, and None cannot be used to calculate. Its default is 0." if "NoneType" in str(e)
                          else "prices is a tuple: work with the sum of it." if "'tuple'" in str(e) or "multiply sequence" in str(e)
                          else "The star belongs in the def line only. Inside the function you write prices without it: that is a tuple with all of "
                          "them." if nodes(fn, ast.Starred) else plain_words(e, fn) or stopped_at(e)))
        except CRASH as e:
            traceback.print_exc()
            tip = ("Here there is no price at all, so there is no first one. Start at 0, and add every price that came." if isinstance(e, IndexError)
                   and not args else plain_words(e, fn) or stopped_at(e))
            report("total", False, f"{call} raised {python_says(e)} {tip}")


# ---------- chapter 14: errors ----------

def errors() -> None:
    err_mod, err_mod_err = load("14-errors", "errors")

    fn, err = get_func(err_mod, err_mod_err, "to_number")
    if fn is None:
        report("to_number", False, err)
    else:
        broad = broad_except(fn)
        # A broad except turns every mistake into "not a number", so the message below may be about something else.
        hidden = (f" Something else in your try may have failed, and {broad.rstrip(':')} hides it: write except ValueError: there and run it "
                  "again, then Python shows the real error.") if broad else ""
        try:
            call = "to_number"
            for args, expected in [(("12.5",), 12.5), ((" 7 ",), 7.0), (("-3",), -3.0), (("1e3",), 1000.0)]:
                call = f"to_number({args[0]!r})"
                got = fn(*args)
                if got != expected or type(got) is not float:
                    tip = (none_tip(fn) if got is None else "The answer is always a float." if got == expected else
                           "That is still the text. Give back the number that float(...) makes of it." if isinstance(got, str) else "")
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
                            tip = ("Those are Python's own words. Catch that error, and raise yours." if own else
                                   "The curly braces are still there: with an f in front of the first quote, Python puts the bad text in their "
                                   "place." if "{" in str(e) else
                                   "It should be the message from the task, with the bad text in single quotes.")
                            report("to_number", False, f"to_number({bad!r}) raised a ValueError with the message {str(e)!r}. {tip}",
                                   want, str(e))
                            break
                    except CRASH as e:
                        traceback.print_exc()
                        tip = ("A text alone cannot be raised. Behind raise stands the kind of error, ValueError, with your message in its "
                               "brackets." if "must derive from BaseException" in str(e) else "It should raise a ValueError.")
                        report("to_number", False, f"to_number({bad!r}) raised {python_says(e)} {tip}")
                        break
                    else:
                        tip = (" return hands the error over like any other value: only raise makes it ring." if isinstance(got, BaseException) else
                               " print shows the message to a person, and the code that called to_number goes on." if got is None and called(fn, "print")
                               else "")
                        report("to_number", False, f"to_number({bad!r}) gave back {got!r} instead of raising a ValueError. Whoever called it "
                               f"does not notice that anything is wrong.{tip}")
                        break
                else:
                    report("to_number", not broad, name_it(broad) or "ok")
        except CRASH as e:
            traceback.print_exc()
            report("to_number", False, f"{call} raised {python_says(e)} This text is a number: float(...) can read it.{hidden}")

    fn, err = get_func(err_mod, err_mod_err, "safe_sum")
    if fn is not None:
        try:
            empty = fn([])
            if empty is None:
                fn, err = None, f"safe_sum([]) gave None. {early_return(fn) or none_tip(fn)}"
            elif isinstance(empty, list) and len(empty) == 2:
                fn, err = None, (f"safe_sum([]) gave {empty!r}. The two answers stand in a list there. Without the square brackets, two values "
                                 "after return make a tuple: (0.0, [])")
            elif not isinstance(empty, tuple) or len(empty) != 2:
                fn, err = None, (f"safe_sum([]) gave {empty!r}. Give back two values at once, the total and the list of bad values: "
                                 "(0.0, [])")
            elif empty == ([], 0):
                fn, err = None, (f"safe_sum([]) gave {empty!r}. The right two answers, the wrong way round: the total comes first, then the "
                                 "list. It should be (0.0, [])")
            elif type(empty[0]) is not float:
                fn, err = None, f"safe_sum([]) gave {empty!r}: the total should always be a float, so start it at 0.0. Then this is (0.0, [])"
        except CRASH:
            pass  # run_cases below reports the error
    run_cases("safe_sum", fn, err, [
        ((["10", "x", "2.5", ""],), (12.5, ["x", ""])), ((["1", "2"],), (3.0, [])), (([],), (0.0, [])),
        ((["abc"],), (0.0, ["abc"])), (([" 4 ", "1e1"],), (14.0, [])), ((["x", "5", "x"],), (5.0, ["x", "x"])),
    ], left=name_it(broad_except(fn, other="to_number") if fn else ""))


# ---------- chapter 15: files ----------

SAMPLE = "date,category,amount\n2026-03-02,food,120\n2026-03-02,travel,40.50\n\n2026-03-03,food,80\n2026-03-04,food,abc\n2026-03-04,travel,\n2026-03-05,gifts,free\n2026-03-06,fun,25\n"


def stopped_early(fn) -> str:
    """Why read_totals lost every row after the first bad one."""
    if early_return(fn):
        return early_return(fn)
    if in_loop(fn, ast.Break):
        return "break ends the whole loop. To leave out one row and go on with the next, take continue."
    if try_around_loop(fn):
        return ("The try stands around the whole loop, so the first bad row ends all of it. Put the try inside the loop: then every row has "
                "a try of its own.")
    return "Leave out only the bad row, and go on with the next one."


def _month_tip(fn, name: str, got, expected: dict) -> str:
    """read_totals gave the wrong answer for this file: which of the known slips is it?"""
    broad = broad_except(fn)
    if got is None:
        return none_tip(fn)
    if isinstance(got, (int, float)):
        return "That is one number for everything. The task wants a dictionary: a total of its own for each category."
    if not isinstance(got, dict):
        return not_called(got) or text_tip(got, expected) or "The task wants a dictionary: a total of its own for each category."
    if any(isinstance(v, str) for v in got.values()):
        return "The amounts are still text: turn each one into a number with float(...)."
    if any(isinstance(v, list) for v in got.values()):
        return "Under each category stands a list of its amounts. The task wants their sum, one number."
    if not got and expected and broad:
        return (f"Not one row came through. Something in your try fails for each of them, and {broad.rstrip(':')} hides what it is. Write "
                "except (TypeError, ValueError): there, and run it again: then Python shows the real error.")
    if name == "quoted.csv" and called(fn, "split"):
        return "One value has a comma inside its quotes: let the csv module read the file, split(\",\") cuts it in two."
    if name == "decimals.csv" and got.get("fun") == 0.1 + 0.2:
        return thrown_away(fn) or "Adding decimals leaves tiny leftovers: round each total to 2 decimals before you give the dictionary back."
    if name == "sample.csv" and got.get("rent") == 18000:
        return "That is the answer for expenses.csv. Open the file that the function is given: path."
    if called(fn, "isdigit") and "travel" in expected and "travel" not in got:
        return "isdigit() knows whole numbers only: it says no to 40.50, because of the point. Let float(...) try each amount."
    if called(fn, "int") and name == "sample.csv" and "travel" not in got and "fun" in got:
        return "int(\"40.50\") raises a ValueError, because of the point, and so a good row was left out. float(...) knows decimals."
    if called(fn, "int") and got == {c: float(int(v)) for c, v in expected.items()}:
        return "The part behind the point got lost: int(...) cuts it off, and float(...) keeps it."
    if name == "refund.csv":
        return "-50 is a number as well: money that came back (chapter 5). Let float(...) decide what is a number, and add it up."
    if name == "zero.csv" and "fun" not in got:
        return "0 is a number as well, so fun belongs in the answer. Only a row without a number is left out."
    if name == "sample.csv" and got.get("gifts") == 0:
        return "gifts has no row with a number, so it does not belong in the answer. " + (
            "A defaultdict makes the category as soon as you ask for it, before float(...) fails. Turn the amount into a number on a line of its "
            "own first, then add it." if called(fn, "defaultdict") or "defaultdict" in type(got).__name__ else
            "Leave the whole row out, with continue under except, and do not count it as 0.")
    if name == "sample.csv" and got.get("gifts"):
        return ("A row without a number has added the amount of the row before it once more. pass only goes on to the next line of the same lap. "
                "continue leaves the whole row.")
    if name == "sample.csv" and got == {"food": 2, "travel": 1, "fun": 1}:
        return "That is how many rows there are, not how much they cost: add the amount, not 1."
    if name == "sample.csv" and got.get("food") == 80.0:
        return "Each amount takes the place of the one before it: add it to the total so far."
    if starts_again(fn):
        return starts_again(fn)
    if name == "sample.csv" and got and "fun" not in got:
        return f"The reading stopped too early, so the rows after that are lost. {stopped_early(fn)}"
    if set(got) == set(expected) and all(abs(got[c] - expected[c]) <= 0.5 for c in got) and called(fn, "round"):
        return "That is rounded too much. round(..., 2) keeps two decimals."
    return ""


def _month_crash(fn, name: str, e: BaseException) -> str:
    """What to do about an error that read_totals stops with."""
    said = str(e)
    if "closed file" in said:
        return "The with block has ended there, and the file is closed. The loop that reads it is indented under with."
    if "not readable" in said:
        return "With the mode \"w\" or \"a\" a file is open for writing only, and \"w\" empties it first. To read, open it without a mode."
    if isinstance(e, KeyError) and any(c.args and (getattr(c.args[0], "id", "") == fn.__code__.co_varnames[0] or isinstance(c.args[0], ast.Constant))
                                       for c in called(fn, "DictReader")):
        return ("DictReader was given the name of the file, and so it reads the letters of that name. It needs the open file: the name that stands "
                "behind as in your with line.")
    if isinstance(e, KeyError):
        return ("The first time a category shows up it is not in the dictionary yet: ask with get and a default of 0."
                if e.args[0] in ("food", "travel", "fun") else "The columns are called date, category and amount, in small letters.")
    if "string indices must be integers" in said:
        return "Every line of the file is one text, and a text has no keys. csv.DictReader(...) around the open file makes a dictionary of every row."
    if type(e) is NameError and e.name in ("DictReader", "reader"):
        return f"{e.name} belongs to the csv module, so csv and a dot stand in front of it."
    if "unsupported operand" in said and "'str'" in said:
        return "Everything in a CSV file is text, the amounts too: make a number of each one with float(...) before you add it."
    if name == "cut_short.csv" and isinstance(e, TypeError):
        return ("The last row is cut short: it has no amount at all, so csv gives None for it, and float(None) raises a TypeError. Catch "
                "(TypeError, ValueError).")
    if isinstance(e, ValueError):
        return ("Skip a row whose amount is missing or not a number, whatever stands there instead. Put float(...) into a try, inside the loop: it "
                "finds out.")
    return plain_words(e, fn) or stopped_at(e)


OLD, SAVED = "old content that must go\n", "food: 200.00\ntravel: 40.50\n"


def saved_tip(fn, text: str) -> str:
    """Why the file of save_lines does not hold the two lines. text: what it does hold."""
    if text == OLD:
        fixed = [c.args[0].value for c in called(fn, "open") if c.args and isinstance(c.args[0], ast.Constant)]
        return "That line was there before, so nothing was written to this file. " + (
            f"Your function opens {fixed[0]!r}, always the same file: open path, the one it is given." if fixed else "Open path, and write to it.")
    if text.startswith(OLD):
        return "The first line was there before: \"a\" keeps what is in the file and adds to its end. \"w\" empties the file first."
    if "/n" in text:
        return "The sign for a new line has a backslash: \\n."
    if text.startswith("["):
        return "That is the whole list as one text, with its brackets and quotes. Go through the list with a loop, and write each line."
    if text.startswith("\n"):
        return "The new line stands in front of each line. It belongs behind it."
    if text == SAVED.replace("\n", "\n\n"):
        return "Behind each line comes an empty one. " + ("print ends the line by itself, so your \"\\n\" is one too many." if called(fn, "print")
                                                         else "One \"\\n\" is enough.")
    if text == SAVED.replace("\n", " \n"):
        return "At the end of each line stands a space that is not in your list."
    if text == "":
        return "print shows a line on the screen. Into the file it goes with the file's own write." if called(fn, "print") else "Nothing was written."
    if text == SAVED.replace("\n", ""):
        return "write adds no new line of its own: every line needs a \"\\n\" behind it."
    if text == SAVED[:-1]:
        return "The \"\\n\" is missing after the last line."
    if text.startswith("travel"):
        return "Only the last line is left, because \"w\" empties the file each time it is opened. Open it once, before the loop."
    return early_return(fn)


def _count_tip(fn, n) -> str:
    """save_lines wrote the right file for two lines and gave back n, which is not 2: why?"""
    if n is None:
        return none_tip(fn)
    if any(getattr(getattr(r.value, "func", None), "attr", "") == "write" for r in nodes(fn, ast.Return, ast.AugAssign, ast.Assign)):
        return "write gives back how many characters it wrote. The answer is the number of lines, and that is the length of the list."
    if isinstance(n, list):
        return "Those are the lines themselves. len counts them."
    return not_called(n) or text_tip(n, 2) or ("That is one too many: a count starts at 0." if n == 3 else "")


def save_crash_tip(e: BaseException, fn) -> str:
    said = str(e)
    if "not writable" in said:
        return "Without a mode, and with \"r\", a file is open for reading only. To write, open it with the mode \"w\"."
    if "exactly one argument (2 given)" in said:
        return "write takes one text. Make one of the line and the \"\\n\", with + or in an f-string."
    if "not list" in said or "concatenate list" in said:
        return "lines is a list, and write takes one text at a time. Go through the list with a loop, and write each line."
    if "closed file" in said:
        return "The with block has ended there, and the file is closed. Everything that writes to it is indented under with."
    return plain_words(e, fn) or stopped_at(e)


def files() -> None:
    ft_mod, ft_err = load("15-files", "file_tools")

    fn, err = get_func(ft_mod, ft_err, "read_totals")
    if fn is None:
        report("read_totals", False, err)
    else:
        try:
            cases = [
                ("sample.csv", "food 120, travel 40.50, a blank line, food 80, three rows to skip (food abc, travel without an amount, gifts free) "
                 "and fun 25", SAMPLE, {"food": 200.0, "travel": 40.5, "fun": 25.0}),
                ("header_only.csv", "nothing but the header line", "date,category,amount\n", {}),
                ("quoted.csv", 'two rows of the category "snacks, jelly", 30 and 12.25, in quotes because of the comma',
                 'date,category,amount\n2026-03-05,"snacks, jelly",30\n2026-03-06,"snacks, jelly",12.25\n', {"snacks, jelly": 42.25}),
                ("decimals.csv", "fun 0.1 and fun 0.2", "date,category,amount\n2026-03-05,fun,0.1\n2026-03-06,fun,0.2\n", {"fun": 0.3}),
                ("refund.csv", "travel 150 and a refund, travel -50", "date,category,amount\n2026-03-05,travel,150\n2026-03-06,travel,-50\n",
                 {"travel": 100.0}),
                ("cut_short.csv", "food 80 and a last row that is cut short: 2026-03-20,food", "date,category,amount\n2026-03-19,food,80\n2026-03-20,food\n",
                 {"food": 80.0}),
                ("zero.csv", "food 45 and one row fun 0", "date,category,amount\n2026-03-05,food,45\n2026-03-06,fun,0\n", {"food": 45.0, "fun": 0.0}),
            ]
            name = inside = ""
            for name, inside, text, expected in cases:
                got = fn(tmp_file(name, text))
                if got != expected:
                    why = _month_tip(fn, name, got, expected)
                    report("read_totals", False, f"Not yet: for a file with {inside}, read_totals gave {got!r}, but it should be "
                           f"{expected!r}. {why}".strip(), repr(expected), repr(got))
                    break
            else:
                broad = broad_except(fn)
                report("read_totals", True, "It works, quoted commas and all. One thing could be better. "
                       + broad_tip(broad, "except (TypeError, ValueError):") if broad else "ok")
        except CRASH as e:
            traceback.print_exc()
            why = _month_crash(fn, name, e)
            report("read_totals", False, f"For a file with {inside}, read_totals raised {python_says(e)} {why}")

    fn, err = get_func(ft_mod, ft_err, "save_lines")
    if fn is None:
        report("save_lines", False, err)
    else:
        try:
            path = tmp_file("out.txt", OLD)
            n = fn(path, ["food: 200.00", "travel: 40.50"])
            text = open(path).read()
            n0 = fn(tmp_file("empty.txt", "x"), [])
            text0 = open(os.path.join(TMP, "empty.txt")).read()
            odd = ["  - rice", "", "- salt"]
            fn(tmp_file("odd.txt", "x"), odd)
            text1 = open(os.path.join(TMP, "odd.txt")).read()
            if text != SAVED:
                report("save_lines", False, "The file should contain each line followed by a new line, and nothing else; it contains "
                       f"{text!r}. {saved_tip(fn, text)}".strip(), repr(SAVED), repr(text))
            elif n != 2 or n0 != 0:
                report("save_lines", False, f"save_lines should return how many lines it wrote: got {n!r} for 2 lines and {n0!r} for none. "
                       f"{_count_tip(fn, n)}".strip(), "2", repr(n))
            elif text0 != "":
                report("save_lines", False, f"save_lines with no lines should leave an empty file; it contains {text0!r}. "
                       + ("That was in it before. Open the file with \"w\" also when there is nothing to write: that alone empties it." if text0 == "x"
                          else "With nothing to save there is nothing to write, not even a new line."), "''", repr(text0))
            elif text1 != "  - rice\n\n- salt\n":
                report("save_lines", False, f"For the lines {odd!r} the file should contain '  - rice\\n\\n- salt\\n'; it contains {text1!r}. Write every "
                       "line just as it is: its spaces belong to it, and an empty one is a line too.", repr("  - rice\n\n- salt\n"), repr(text1))
            else:
                report("save_lines", True, "ok")
        except CRASH as e:
            traceback.print_exc()
            report("save_lines", False, f"save_lines raised {python_says(e)} {save_crash_tip(e, fn)}".strip())

    _money_left()


# What stands in the month, in words and in rows; the budgets; and what was really spent.
LEFT = [
    ("food 120, food 80 and travel 40.5", ["food,120", "food,80", "travel,40.5"], {"food": 500, "travel": 100}, {"food": 200.0, "travel": 40.5}),
    ("food 120 and nothing for gifts", ["food,120"], {"gifts": 300, "food": 500}, {"food": 120.0}),
    ("rent 9000 and food 120", ["rent,9000", "food,120"], {"food": 500}, {"rent": 9000.0, "food": 120.0}),
    ("food 450 and food 170.25", ["food,450", "food,170.25"], {"food": 500}, {"food": 620.25}),
    ("fun 60, two rows that do not count (fun abc, and fun without an amount) and fun 30", ["fun,60", "fun,abc", "fun,", "fun,30"], {"fun": 200},
     {"fun": 90.0}),
    ("fun 99.95", ["fun,99.95"], {"fun": 100}, {"fun": 99.95}),
    ("nothing but the header line", [], {"food": 500, "fun": 200}, {}),
]


def _base_tip(mod, month: str, spent: dict) -> str:
    """money_left.py asks the learner's read_totals, and that one gives a wrong answer for this month: says so. Otherwise an empty text."""
    with open(mod.__file__, encoding="utf-8") as f:
        calls = [n.func for n in ast.walk(ast.parse(f.read())) if isinstance(n, ast.Call)]
    theirs = getattr(mod, "read_totals", None) or getattr(sys.modules.get("file_tools"), "read_totals", None)
    if not callable(theirs) or not any("read_totals" in (getattr(c, "id", ""), getattr(c, "attr", "")) for c in calls):
        return ""
    try:
        got = theirs(month)
        what = "" if got == spent else f"gives {got!r}"
    except CRASH as e:
        what = f"stops with {type(e).__name__}"
    return f"Your money_left asks read_totals for the spending, and for this month read_totals {what}. Make its task pass first." if what else ""


def _left_tip(fn, budgets: dict, spent: dict, got, expected: dict) -> str:
    """money_left gave the wrong answer: which of the known slips is it?"""
    if got is None:
        return none_tip(fn)
    if isinstance(got, (int, float)):
        return "That is one number for everything. The task wants a dictionary: every category that has a budget, with what is left of it."
    if not isinstance(got, dict):
        return not_called(got) or text_tip(got, expected) or "The task wants a dictionary: every category that has a budget, with what is left of it."
    odd = [c for c, v in got.items() if not isinstance(v, (int, float))]
    idle = [c for c in got if c in budgets and c not in spent and got[c] != budgets[c]]
    if idle:
        return f"Nobody spent anything on {idle[0]!r}, so its whole budget is still there."
    if odd and expected.get(odd[0], 0) < 0:
        return "When more was spent than the budget allows, the answer is a number as well, only below zero."
    if odd:
        return ("The amounts are texts, as their quotes show. Give back the numbers, without str(...) or an f-string." if isinstance(got[odd[0]], str)
                else "Behind every category stands one number: what is left of its budget.")
    if got == {"food": -262.5, "travel": 69.5, "fun": -250.0, "gifts": 500}:
        return "That is the answer for budgets.json and expenses.csv. Open the two files whose paths the function was given."
    strange, lost = [c for c in got if c not in budgets], [c for c in budgets if c not in got]
    if strange:
        return f"Nobody set a budget for {strange[0]!r}, so it does not belong in the answer. Go through the budgets, and not through what was spent."
    if lost and (early_return(fn) or starts_again(fn)):
        return early_return(fn) or starts_again(fn)
    if lost:
        return (f"{lost[0]!r} has a budget, so it belongs in the answer." if lost[0] in spent else
                f"Nobody spent anything on {lost[0]!r}, so its whole budget is still there, and it belongs in the answer too.")
    if any(expected[c] < 0 <= got[c] for c in got):
        return "More was spent than the budget allows. Then the answer is below zero, so that you see how much too much it was."
    if got == {c: -v for c, v in expected.items()}:
        return "The numbers are right, and their sign is turned round. What is left is the budget minus the spending."
    if got == {c: spent.get(c, 0) for c in budgets}:
        return "That is what was spent. What is left is the budget minus that."
    if {c: round(v, 2) for c, v in got.items()} == expected:
        return thrown_away(fn) or "Taking away leaves tiny leftovers behind, just as adding does (chapter 3). Round what is left to 2 decimals."
    if got == budgets:
        return thrown_away(fn) or "Those are the budgets just as they stand in the file: nothing was taken away from them yet."
    if all(abs(got[c] - expected[c]) < 1 for c in got):
        return "That is rounded too much" + (", because int(...) cuts off everything behind the point" if called(fn, "int") else "") + (
            ". round(..., 2) keeps two decimals.")
    if got == {"fun": 140}:
        return f"The reading stopped at the first row without a number, so the 30 below it is lost. {stopped_early(fn)}"
    if got == {"fun": -10}:
        return ("The two rows without a number took away the 60 of the row before them, once more each. pass only goes on to the next line of the same "
                "lap. continue leaves the whole row.")
    if got.get("food") == 420 and "travel" in got:
        return "Only the last food row was taken away. Every row of a category counts, so add them up, or take one after the other away."
    if got.get("food") == 498:
        return "That takes away how many rows there are, and not how much they cost."
    if got.get("food") == 259.5:
        return "All the spending was taken away from every budget. Each budget is there for its own category only."
    return ""


def _left_crash(fn, e: BaseException, budgets: dict, spent: dict) -> str:
    """What to do about an error that money_left stops with."""
    said, paths = str(e), fn.__code__.co_varnames[:fn.__code__.co_argcount]
    given = {name for name in ("loads", "load", "DictReader", "reader") for c in called(fn, name) if c.args and getattr(c.args[0], "id", "") in paths}
    if "money_left()" in said and "argument" in said:
        return "The function gets two paths, first the one of the budgets and then the one of the month: money_left(budgets_path, month_path)."
    if "has no attribute 'read'" in said:
        return "json.load reads from an open file, and here it got only the name of one. Open the file first, and give it the name that stands behind as."
    if isinstance(e, json.JSONDecodeError):
        return ("json.loads reads a text that holds JSON, and here it got the name of the file. json.load, without the s, reads from the open file."
                if "loads" in given else "What was read there is no JSON. The first path belongs to the budgets, a JSON file, and the second one to the "
                "month, a CSV file.")
    if isinstance(e, KeyError) and e.args[0] in budgets:
        return (f"{e.args[0]!r} has a budget, and this month nobody spent anything on it. So there is nothing to look up, and the whole budget is left. "
                "get with a second value gives you an answer for that (chapter 9).")
    if isinstance(e, KeyError) and e.args[0] in spent:
        return f"There is spending for {e.args[0]!r}, and no budget. Such a category does not belong in the answer, so go through the budgets."
    if isinstance(e, KeyError) and given & {"DictReader", "reader"}:
        return ("DictReader was given the name of the file, and so it reads the letters of that name. It needs the open file: the name that stands "
                "behind as in your with line.")
    if "NoneType" in said and "operand" in said and any(len(c.args) == 1 for c in called(fn, "get")):
        return ("get gives None for a category that nobody spent anything on, and None cannot be taken away from a number. Give get a second value: "
                "the amount that was spent then.")
    if isinstance(e, FileNotFoundError):
        return (f"In quotes, {e.filename} is only a text. Without quotes it is the path that the function was given." if e.filename in paths else
                "Open the two paths that the function was given, and no others.")
    if type(e) is NameError and e.name == "read_totals":
        return "read_totals stands in file_tools.py. A line at the top of money_left.py has to bring it in, as split_bill.py does with to_number in chapter 14."
    return _month_crash(fn, "", e)


def _money_left() -> None:
    mod, err = load("15-files", "money_left")
    fn, err = get_func(mod, err, "money_left")
    if fn is None:
        report("money_left", False, err)
        return
    month = where = ""
    spent = budgets = {}
    try:
        for n, (inside, rows, budgets, spent) in enumerate(LEFT):
            month = tmp_file(f"april{n}.csv", "\n".join(["date,category,amount", *(f"2026-04-0{i},{row}" for i, row in enumerate(rows, 1)), ""]))
            where = f"with the budgets {budgets!r} and a month with {inside}, money_left"
            expected = {c: round(budget - spent.get(c, 0), 2) for c, budget in budgets.items()}
            got = fn(tmp_file(f"limits{n}.json", json.dumps(budgets, indent=2)), month)
            got = dict(got) if isinstance(got, dict) else got  # a Counter or a defaultdict is a dictionary as well
            if got != expected:
                why = _base_tip(mod, month, spent) or _left_tip(fn, budgets, spent, got, expected)
                report("money_left", False, f"Not yet: {where} gave {got!r}, but it should be {expected!r}. {why}".strip(), repr(expected), repr(got))
                return
    except CRASH as e:
        traceback.print_exc()
        why = _base_tip(mod, month, spent) or _left_crash(fn, e, budgets, spent)
        report("money_left", False, f"{where[0].upper()}{where[1:]} raised {python_says(e)} {why}")
        return
    broad = broad_except(fn)
    more = (f" One thing could be better. {broad_tip(broad, 'except (TypeError, ValueError):')}" if broad else
            " One thing could be better: split(\",\") cuts a category such as \"snacks, jelly\" in two. The csv module knows what the quotes mean."
            if any(getattr(a, "value", "") == "," for c in called(fn, "split") for a in c.args) else
            " And you let your own read_totals do half of the work: that is how programs grow." if called(fn, "read_totals") else "")
    report("money_left", True, PASS["money_left"] + more)


# ---------- chapter 19: a command-line program ----------

BIG = ("date,category,amount\n2026-03-01,rent,18000\n2026-03-02,food,120\n2026-03-03,shopping,799\n"
       "2026-03-03,food,abc\n2026-03-04,travel,60\n2026-03-05,food,80.5\n2026-03-06,fun,350\n")
TOP = ["rent: 18000.00", "shopping: 799.00", "fun: 350.00", "food: 200.50", "travel: 60.00"]
LAST_LINES = 'The last two lines of the file do that: if __name__ == "__main__": and, indented under it,'
OURS = "(big.csv is a small test file of ours.)"


def run_py(*args: str) -> subprocess.CompletedProcess:
    """Runs python3 in the chapter's folder. The whole text goes to the output as well, for Show output."""
    r = subprocess.run([sys.executable, *args], cwd=f"{W}/19-running-a-program", capture_output=True, text=True, timeout=6)
    r.stdout, r.stderr = (s.replace(f"{TMP}/", "").replace(W, "/workspace") for s in (r.stdout, r.stderr))
    print(f"$ python3 {' '.join(a.replace(f'{TMP}/', '') for a in args)}\n{r.stdout}{r.stderr}", flush=True)
    return r


def lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip("\n").splitlines()]


def silent_tip() -> str:
    """Why does summary.py print nothing at all? Looks at the last two lines: is main() called, and only under the right name?"""
    try:
        with open(f"{W}/19-running-a-program/summary.py", encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError, ValueError):
        return ""
    for test in [n.test for n in ast.walk(tree) if isinstance(n, ast.If)]:
        words = [x.value for x in ast.walk(test) if isinstance(x, ast.Constant) and isinstance(x.value, str)]
        if "__name__" in words:
            return 'The line if "__name__" == ... compares two texts, so it is never true. __name__ is a variable: it stands without quotes.'
        if any(getattr(x, "id", "") == "__name__" for x in ast.walk(test)) and words and "__main__" not in words:
            return (f'The program never starts, because __name__ is compared with "{words[0]}". The word has to be "__main__", with two '
                    "underscores on each side.")
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    for f in sorted(functions, key=lambda n: n.name != "main"):
        own = set(map(id, ast.walk(f)))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == f.name]
        if any(id(n) not in own for n in calls):
            continue
        if any(isinstance(n, ast.Expr) and getattr(n.value, "id", "") == f.name for n in ast.walk(tree)):
            return f"The name {f.name} alone does not start the function. It needs its brackets: {f.name}()."
        if calls:
            return f"{f.name}() is called only inside {f.name} itself, so nobody starts it. Move the last two lines to the left edge."
        return f"Nobody calls {f.name}(), so nothing runs. {LAST_LINES} {f.name}()."
    return ""


def _stopped_tip(said: str) -> str:
    """What to do about the errors that summary.py is known for."""
    if "slice indices must be integers" in said:
        return "args.top is still a text. With type=int in its add_argument line, argparse makes a number of it."
    if "unrecognized arguments" in said:
        return ("Your parser does not know that argument yet. path and --top each need an add_argument line of their own: \"path\" without "
                "dashes, and \"--top\" with them.")
    if "name 'args' is not defined" in said:
        return "args is what parser.parse_args() gives back. That line has to come before args is used, and in the same function."
    if "slice(" in said or "unhashable type: 'slice'" in said or "'dict_items' object is not subscriptable" in said:
        return "A dictionary has no first two things to cut off. sorted(...) makes a list of its items, and a list can be cut."
    if "unary -" in said or "values to unpack" in said:
        return "Going through a dictionary gives you its keys alone. .items() gives you pairs: a category and its amount."
    if "name 'main' is not defined" in said:
        return "main() is called before Python has read its def. The last two lines belong at the very end of the file."
    if "NameError" in said and any(f"name '{n}' is not defined" in said for n in ("_name_", "name", "__name", "name__", "_name__", "__name_",
                                                                                 "__main__")):
        return 'It has to be __name__, without quotes, and "__main__", with quotes. Both have two underscores on each side.'
    return "Show output has the whole message."


def _lines_tip(out: str, n: int) -> str:
    """What is wrong with the lines that summary.py printed for big.csv? n: how many it should print."""
    got = lines(out)
    names, order = [line.partition(":")[0].strip() for line in got], [line.partition(":")[0] for line in TOP]
    more = [line for line in got if line not in TOP]
    if "4095" in out:
        return "That is the answer for expenses.csv. Read the file that the user names: args.path."
    if got == TOP[: len(got)]:
        return (f"The order is right, but it printed {len(got)} line{'s'[: len(got) != 1]}, not {n}. --top says how many: keep the first "
                "args.top of them.")
    if more and [line for line in got if line in TOP] == TOP[:n]:
        return f"The right lines are there, and one line too many: {more[0]!r}. Print only the categories."
    if names == order[:n]:
        return ("The right categories in the right order. Only the form differs: the category, a colon, a space, and the amount with "
                "two decimals, as :.2f makes it.")
    if len(got) == n and all(line.endswith(right) for line, right in zip(got, TOP)):
        return "The right lines, but something stands in front of each one. A line begins with the category."
    if names == list(dict.fromkeys(row.split(",")[1] for row in BIG.splitlines()[1:]))[:n]:
        return f"Those are the first {n} of the file. Sort all of them by their amount first, and keep the first args.top after that."
    if names in (sorted(order)[:n], sorted(order, reverse=True)[:n]):
        return "They are sorted by name. Sort by the amount: the key has to give back the second half of each pair."
    if names == order[::-1][:n]:
        return "Smallest first. The biggest should come first."
    return "Print one line for each category, the biggest amount first."


def _summary_top() -> None:
    data, call = tmp_file("big.csv", BIG), "python3 summary.py big.csv --top 2"
    want2, want3 = "\n".join(TOP[:2]), "\n".join(TOP[:3])
    r2 = run_py("summary.py", data, "--top", "2")
    if r2.returncode != 0 and not r2.stderr.strip():
        report("summary_top", False, f"{call} ended with exit code {r2.returncode}, and nothing was wrong. {OURS} Only 0 means that all went well. "
               "Does your program always come to sys.exit(1)? That line is for a missing file alone.")
        return
    if r2.returncode != 0:
        said = ended_with(r2.stderr or r2.stdout, "summary.py")
        report("summary_top", False, f"{call} stopped with an error: {sentence(said)} {OURS} {_stopped_tip(said)}")
        return
    if not r2.stdout.strip():
        report("summary_top", False, f"{call} printed nothing. {OURS} " + (silent_tip() or "Read the arguments, get the totals, and print one "
               "line for each of the top categories."), want2, "(nothing)")
        return
    if lines(r2.stdout) != TOP[:2]:
        report("summary_top", False, f"{call} printed something else than it should. {OURS} {_lines_tip(r2.stdout, 2)}", want2, r2.stdout)
        return
    r3 = run_py("summary.py", data)
    if r3.returncode != 0:
        said = ended_with(r3.stderr or r3.stdout, "summary.py")
        report("summary_top", False, f"With --top 2 it works. Without --top it should print the top 3, but it stopped with an error: {sentence(said)} "
               "Give --top a default of 3.")
        return
    if lines(r3.stdout) != TOP[:3]:
        report("summary_top", False, "With --top 2 it works. Without --top it should print the top 3: that is what default=3 is for.", want3, r3.stdout)
        return
    word = run_py("summary.py", data, "--top", "two")
    if "Traceback" in word.stderr or word.returncode != 2:
        did = (f"it stopped with a traceback: {ended_with(word.stderr, 'summary.py')}" if "Traceback" in word.stderr
               else f"it ended with exit code {word.returncode}")
        report("summary_top", False, "The answers are right, and one thing is left. --top two is not a number, so argparse should refuse it with one "
               f"line and exit code 2, but {did}. Let argparse read the arguments, with type=int for --top.")
        return
    report("summary_top", True, "ok")


def _summary_errors() -> None:
    r = run_py("summary.py", "no-such-file.csv")
    want, said, printed = "File not found: no-such-file.csv", r.stderr.strip(), r.stdout.strip()
    if "Traceback" in said:
        end = ended_with(said, "summary.py")
        report("summary_errors", False, "For a file that does not exist, your program should print one friendly line. It stops with a traceback "
               f"instead: {sentence(end)} " + ("Catch that error where the file is read." if "FileNotFoundError" in end else _stopped_tip(end)))
        return
    if want not in said:
        if want in printed:
            why = "The words are right, but they go to the normal output. print(..., file=sys.stderr) sends a line to the error channel."
        elif not said and not printed:
            why = f"Your program printed nothing at all. {silent_tip()}".strip()
        else:
            why = (f"There, your program said {last_line(said)!r}." if said else
                   f"Your program said {last_line(printed)!r}, and that on the normal output.")
            if "{" in said + printed:
                why += " The curly braces are still there: with an f in front of the first quote, Python puts the path in their place."
            elif "File not found" in said + printed:
                why += " Behind the colon stands the path that the user has typed, and nothing else."
        report("summary_errors", False, f"For a file that does not exist, the error channel should say {want}. {why}")
        return
    if want in printed:
        report("summary_errors", False, "The line is on the error channel, and a second time on the normal output. Whoever keeps the results with "
               "> out.txt would find it among them. Print it once, with file=sys.stderr.")
        return
    if r.returncode != 1:
        report("summary_errors", False, f"The message is right. The exit code should be 1 for a missing file, and it was {r.returncode}: "
               "end the program with sys.exit(1) after the message.")
        return
    imp = run_py("-c", "import summary")
    if imp.returncode != 0 or imp.stdout or imp.stderr:
        report("summary_errors", False, f"The message and the exit code are right. import summary should print nothing, and it printed "
               f"{last_line(imp.stderr or imp.stdout)!r}. Put the work into a function main(), and call it in the last two lines: "
               'if __name__ == "__main__": and, indented under it, main().')
        return
    odd = run_py("summary.py", tmp_file("no_amount.csv", "date,category\n2026-03-01,rent\n"))
    if "File not found" in odd.stdout + odd.stderr:
        report("summary_errors", False, "Almost. We ran it on a file that is there but has no amount column, and it said File not found too. That is "
               "not true, and it hides the real mistake. Catch only FileNotFoundError.")
        return
    fine = run_py("summary.py", tmp_file("big.csv", BIG))
    if fine.returncode != 0 and not fine.stderr.strip():
        report("summary_errors", False, f"For a missing file all is right. But when the file is there, your program ends with exit code {fine.returncode} "
               "too, and only 0 means that all went well. sys.exit(1) is for the missing file alone: indent it as far as the message.")
        return
    report("summary_errors", True, "ok")


def running_a_program() -> None:
    for task, check in [("summary_top", _summary_top), ("summary_errors", _summary_errors)]:
        if not os.path.exists(f"{W}/19-running-a-program/summary.py"):
            report(task, False, "Could not find 19-running-a-program/summary.py in your workspace.")
            continue
        try:
            check()
        except subprocess.TimeoutExpired:
            report(task, False, "summary.py did not finish within 6 seconds. Is there a loop in it that never ends?")


# ---------- chapter 20: the capstone ----------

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
    ("a file with amounts that have three decimals (fun 1.114, fun 2.224, food 40.4)",  # sum() makes 70.7 of the last file even without round
     "date,category,amount\n2026-03-01,fun,1.114\n2026-03-02,fun,2.224\n2026-03-03,food,40.4\n",
     [43.74, 3, 14.58, {"category": "food", "amount": 40.4}, {"fun": 3.34, "food": 40.4}, []]),
    ("a file with a category of only spaces (line 3)",
     "date,category,amount\n2026-03-01,food,10\n2026-03-02,   ,45\n2026-03-03,fun,20\n",
     [30.0, 2, 15.0, {"category": "fun", "amount": 20.0}, {"food": 10.0, "fun": 20.0}, [3]]),
    ("a file with a row cut short after the date (line 3)",
     "date,category,amount\n2026-03-01,food,10\n2026-03-02\n2026-03-03,fun,20\n",
     [30.0, 2, 15.0, {"category": "fun", "amount": 20.0}, {"food": 10.0, "fun": 20.0}, [3]]),
    ("a file with the amount 0 (line 3)",
     "date,category,amount\n2026-03-01,food,10\n2026-03-02,fun,0\n",
     [10.0, 2, 5.0, {"category": "food", "amount": 10.0}, {"food": 10.0, "fun": 0.0}, []]),
    ("a file with nothing but refunds (food -50, fun -20)",
     "date,category,amount\n2026-03-01,food,-50\n2026-03-02,fun,-20\n",
     [-70.0, 2, -35.0, {"category": "fun", "amount": -20.0}, {"food": -50.0, "fun": -20.0}, []]),
]


def rounded(value):
    """The same value, with every number in it rounded to 2 decimals."""
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return round(value, 2) if isinstance(value, float) else value


def report_tip(key: str, got, want, label: str, whole: dict) -> str:
    """What is wrong with one value of the report. whole: all the values that came with it."""
    if label != MONTHS[0][0] and [whole[k] for k in KEYS] == MONTHS[0][2]:
        return "That is the answer for five.csv. Open the file whose path the function was given."
    if got != want and rounded(got) == want:
        return "The value is right but not rounded: the contract asks for 2 decimals."
    if "three decimals" in label and key in ("total", "per_category"):
        return "It was rounded on the way, and what is cut off each time adds up. Add everything first, and round once, at the end."
    if str(got) != str(want) and str(got).lower() == str(want).lower():
        return "Only capital letters differ. Keep the category as the file writes it, without the spaces around it."
    if key == "bad_lines" and "five.csv" in label and got == [4]:
        return "Line 3 has an amount but no category: that row is bad too."
    if key == "bad_lines" and "five.csv" in label and got == [3]:
        return "The amount in line 4 is abc, which is not a number: that row is bad too."
    if key == "bad_lines" and "blank" in label and got == [3]:
        return "The blank line counts too: reader.line_num knows the line the reader is on."
    if key == "bad_lines" and got == [] and "only spaces" in label:
        return "A category of only spaces is an empty one: take the spaces off before you ask."
    if key == "bad_lines" and "amount 0" in label and got == [3]:
        return "0 is a number, so that row is good. if not amount is true for 0 as well: ask whether it is None."
    if key == "bad_lines":
        return _bad_lines_tip(got, want, label)
    if key == "biggest" and want is None:
        return "With no good rows there is no biggest one, and the contract asks for None."
    if key == "biggest" and not isinstance(got, dict):
        return "The contract asks for a dictionary with the keys category and amount."
    if key == "biggest" and set(got) != {"category", "amount"}:
        return "The contract asks for two keys here and no more: category and amount."
    if key == "biggest" and isinstance(got["amount"], str):
        return "The amount is a number here, just as float(...) made it."
    if key == "biggest" and "refunds" in label:
        return "A search that starts at 0 finds nothing above it here. Start with the first good row, or let max do the work."
    if key == "biggest" and isinstance(whole["per_category"], dict) and got["category"] == max(whole["per_category"], default=""):
        return "That is the last category in the alphabet: max compared the names. Give it a key that gives back the amount."
    if key == "average" and want == 0.0:
        return "With no good rows, the contract asks for 0.0."
    if key == "total" and "five.csv" in label:
        return "Are only the good rows in it? When a row is bad, note its line number and go on with the next one: that is what continue does."
    if key == "count" and "five.csv" in label:
        return "The contract counts the good rows only."
    if key == "average" and "five.csv" in label:
        return "Divide the total by the number of good rows: the bad ones do not count."
    if key in ("total", "average") and isinstance(got, (int, float)) and got == round(want):
        return "The part behind the point got lost: round(..., 2) keeps two decimals."
    if key == "per_category" and not isinstance(got, dict):
        return "The contract asks for a dictionary: every category with its total."
    if key == "per_category" and all(type(v) is int for v in got.values()):
        return "Those are the numbers of rows. The contract wants the amounts of each category added up."
    if key == "per_category" and got == {"fun": 20.2, "food": 40.4}:
        return "Only the last amount of each category is left. Add the new one to what is there already."
    return ""


def _bad_lines_tip(got, want: list, label: str) -> str:
    if not isinstance(got, list):
        return "The contract asks for a list with the line number of every bad row."
    if got and all(isinstance(x, str) for x in got):
        return "Those are texts. A line number is a number: put it into the list just as reader.line_num gives it."
    if got and not all(isinstance(x, int) for x in got):
        return "The list holds line numbers, so that a person can find the rows in the file. reader.line_num knows them."
    if len(got) > len(set(got)):
        return "One bad row is in it twice. One reason is enough: after noting the line number, go on with the next row."
    if want and got == [n - 1 for n in want] and "five.csv" in label:
        return "The header is line 1, so the first row stands in line 2."
    if got and "refunds" in label:
        return "An amount below zero is a refund, and it counts like any other number."
    return ""


def report_crash_tip(label: str, e: Exception) -> str:
    if "header" in label and isinstance(e, ZeroDivisionError):
        return "With no good rows the count is 0: the average is 0.0 then, without dividing."
    if "header" in label and isinstance(e, ValueError):
        return "With no good rows there is no biggest one: check for an empty list first, and use None."
    if "cut short" in label and "NoneType" in str(e):
        return "In a row cut short, csv gives None for what is missing. None has no strip(), and float(None) raises a TypeError."
    if "could not convert string to float" in str(e):
        return "That is a bad row, and one bad row should not stop the report. Put float(...) into a try, inside the loop."
    if isinstance(e, KeyError):
        return "The columns of the file are called date, category and amount, all in small letters."
    return plain_words(e) or stopped_at(e)


def capstone() -> None:
    rep_mod, rep_err = load("20-capstone", "report")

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
                    report("monthly_report", False, ("The report needs exactly the keys of the contract. "
                           + (f"Missing: {', '.join(missing)}. " if missing else "")
                           + (f"Not in the contract: {', '.join(map(str, extra))}." if extra else "")).strip(),
                           ", ".join(KEYS), ", ".join(map(str, got)))
                    break
                wrong = [(k, want) for k, want in zip(KEYS, values) if got[k] != want]
                if wrong:
                    # A bad row that was kept, or a good one that was lost, changes everything else: name it first.
                    k, want = next((w for w in wrong if w[0] == "bad_lines"), wrong[0])
                    tip = report_tip(k, got[k], want, label, got)
                    report("monthly_report", False, f"For {label}, {k!r} is {got[k]!r}, but it should be {want!r}. {tip}".strip(),
                           repr(want), repr(got[k]))
                    break
            else:
                broad = broad_except(fn)
                report("monthly_report", True, "A complete report from messy data, with the right line numbers. One thing could be better. "
                       + broad_tip(broad, "except (TypeError, ValueError):") if broad else "ok")
        except CRASH as e:
            traceback.print_exc()
            report("monthly_report", False, f"For {label}, monthly_report raised {python_says(e)} {report_crash_tip(label, e)}")

    bud_mod, bud_err = load("20-capstone", "budget")
    fn, err = get_func(bud_mod, bud_err, "over_budget")
    run_cases("fix_budget", fn, err, [
        (({"food": 500, "travel": 50}, {"food": 400, "travel": 100}), ["food"]),
        (({"food": 500}, {"food": 400, "fun": 100}), ["food"]),
        (({"b": 10, "a": 10}, {"b": 5, "a": 5}), ["a", "b"]),
        (({"travel": 900, "food": 500, "rent": 9500, "books": 100, "fun": 700, "gifts": 450, "bills": 1600},
          {"travel": 800, "food": 400, "rent": 9000, "books": 300, "fun": 600, "gifts": 400, "bills": 1500}),
         ["bills", "food", "fun", "gifts", "rent", "travel"]),
        (({"food": 400}, {"food": 400}), []),
        (({"food": 500}, {"fun": 100, "food": 400}), ["food"]),  # the one without spending comes first
        (({"food": 500, "rent": 900}, {"food": 400}), ["food"]),
        (({"food": 400.5}, {"food": 400}), ["food"]),
        (({}, {}), []),
    ])


CHAPTERS = {
    "05-strings": strings,
    "06-lists": lists,
    "07-dictionaries": dictionaries,
    "08-tuples-and-sets": tuples_and_sets,
    "09-functions-in-depth": functions_in_depth,
    "10-errors": errors,
    "11-files": files,
    "12-running-a-program": running_a_program,
    "13-capstone": capstone,
}

if __name__ == "__main__":
    stop_endless_loops()
    wanted = os.environ.get("LABBOX_CHAPTER", "")
    for chapter, check in CHAPTERS.items():
        if not wanted or wanted == chapter:
            check()

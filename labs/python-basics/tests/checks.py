"""Hidden checks for chapters 1 to 6, 11, 12 and 16 to 18 of Python from zero.

Prints one @@RESULT line per task. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter. The other chapters
are in check.py; run_checks.sh starts both, and each looks for its own chapter.
"""
import ast
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import traceback
from collections import Counter

from tips import (CRASH, W, an, called, early_return, ended_with, equals_plus, get_func, half_question, in_loop, in_place_slip,
                  last_line, load, nodes, none_tip, not_called, plain_words, python_says, sentence, starts_again, stop_endless_loops,
                  stopped_at, text_tip, thrown_away, waiting)

sys.dont_write_bytecode = True

# A pass teaches: one line on what went right and why it matters.
PASS = {
    "hello_pocket": "Pocket said its first words. Every program you ever write starts like this: a file, run "
                    "from the top, line by line.",
    "fix_first_errors": "Two errors read and fixed. You found the syntax error before anything ran, and the name "
                        "error only when its line was reached: reading Python's messages is half of programming.",
    "average": "Right: the total divided by how many, rounded to two decimals. Pocket can tell you your average "
               "spend now.",
    "format_price": "Spot on: separators and exactly two decimals, even for 5 and 999.999.",
    "greet": "Your first function works: it takes a name and returns new text. Every program is built from pieces "
             "like this.",
    "add": "Correct. Returning the result (not printing it) lets other code use it.",
    "is_even": "Right, including zero and negative numbers. n % 2 == 0 is a check you will meet everywhere.",
    "grade": "All the edges are right: 80, 79, 40, 39 and the invalid marks. Testing the boundaries is what careful "
             "developers do.",
    "leap_year": "Correct for 1900 and 2000 too. A rule, an exception, and an exception to the exception: all three are in "
                 "your code.",
    "count_above": "Well done: the limit itself is not counted, exactly as asked. A counter, a loop and a condition are "
                   "behind every number a program counts for you.",
    "first_negative": "Good: you stop at the first match and say None when there is nothing to find.",
    "fix_daily_total": "Found it: the loop started at position 1 and quietly skipped the first expense. Off-by-one "
                       "bugs are among the most common in the world, and now you know how to catch one.",
    "large_expenses": "One line, three parts: what to keep, the loop and the condition. That is a list comprehension, "
                      "and you will see them in every Python codebase.",
    "by_amount": "Biggest first, ties by name, and the original list untouched. A key that gives back a tuple is the short "
                 "way to sort by two rules.",
    "top_categories": "Counted with Counter, ranked with a two-rule key, and ties settled A to Z, not by luck. Counting "
                      "and ranking like this is behind every 'top 10' list you have ever seen.",
    "names_by_category": "Every category has its own list, in the order the expenses came, with the second lunch kept. "
                         "defaultdict(list) is how Python programmers group things.",
    "expense_class": "Your first class: __init__ sets each Expense up, and label() lets it describe itself.",
    "pocket_class": "Each Pocket has its own list, made in __init__, and methods that answer questions about it.",
    "money_module": "Refactored: the output is exactly the same, but format_price now lives in one place, ready for "
                    "any program to import.",
    "median_spend": "The standard library did the maths, and your function handles the one case it cannot: no data.",
    "first_tests": "Your tests pass on correct code and fail on both broken versions: that is what makes a test worth "
                   "having.",
    "edge_tests": "Right on the boundary: 500 of 500 is not over, 501 is. Those two tests catch bugs that dozens of "
                  "easy cases would miss.",
    "fix_over_budget": "Fixed: spending exactly the budget is fine now. Boundaries (< or <=) are where bugs love "
                       "to hide, and looking at the values makes them visible.",
}


def report(task: str, passed: bool, message: str = "ok", expected=None, actual=None) -> None:
    if passed and message == "ok":
        message = PASS.get(task, "ok")
    result = {"task": task, "passed": passed, "message": message if passed else waiting(message)}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)


def run_file(folder: str, name: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([sys.executable, name], cwd=os.path.join(W, folder), capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([name], 1, "", f"{name} did not finish within 10 seconds (does it wait for "
                                           "input, or loop forever?)")


def lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip("\n").splitlines()]


def parsed(folder: str, name: str):
    """The learner's file as a syntax tree, so that words in comments are never taken for code. None if it cannot be read."""
    try:
        with open(os.path.join(W, folder, name), encoding="utf-8") as f:
            return ast.parse(f.read())
    except (OSError, SyntaxError, ValueError):
        return None


def imports_from(tree, module: str) -> bool:
    return tree is None or any((isinstance(n, ast.ImportFrom) and n.module == module and not n.level)
               or (isinstance(n, ast.Import) and any(a.name == module for a in n.names)) for n in ast.walk(tree))


def calls(tree, name: str) -> bool:
    """Is there a call of name(...) or something.name(...)?"""
    return tree is None or any(isinstance(n, ast.Call) and name in (getattr(n.func, "id", None), getattr(n.func, "attr", None))
               for n in ast.walk(tree))


def uses(tree, module: str, name: str) -> bool:
    """Does the code use this function of the module: name, module.name, or the other name that an import with `as` gave it?"""
    if tree is None:
        return True
    names = {name} | {a.asname for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == module for a in n.names if a.name == name}
    return any((isinstance(n, ast.Name) and n.id in names) or (isinstance(n, ast.Attribute) and n.attr == name) for n in ast.walk(tree))


def function_node(tree, name: str):
    return next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name), None) if tree else None


# ---------- the advice for wrong answers learners really give ----------

def specific(task: str, args, got, expected, fn=None) -> str:
    if task == "greet" and isinstance(got, tuple):
        return "A comma after return makes a group of separate things. One f-string makes one text."
    if task == "greet" and isinstance(got, set):
        return "The curly braces stand outside the quotes here. In an f-string they stand inside the text, around name."
    if task == "greet" and "{" in str(got):
        return "The curly braces are still there: with an f in front of the first quote, Python puts the name in their place."
    if task == "greet" and "<" in str(got):
        return ("The signs < and > only show you the place of the name in the task. "
                + ("Leave them out." if args[0] in got else "With an f-string and curly braces, the name itself stands there."))
    if task == "greet" and isinstance(got, str) and "name" in got and args[0] not in got:
        return "In quotes, name is only a word. In an f-string, curly braces around name put the real name there."
    if task == "greet" and isinstance(got, str) and got.strip("\"'") == expected:
        return "Your text has quotes inside it as well. The ones in the task only show where the text starts and stops."
    if task == "greet" and args[0] == "":
        return "An empty name needs no special rule. The same line makes \"Hello, \", then nothing, then the exclamation mark."
    if task == "greet" and isinstance(got, str) and args[0].islower() and got.lower().startswith("hello, "):
        return "Only the name is different. Put it into the text exactly as it came in, small letters and all."
    if task == "greet" and isinstance(got, str) and re.sub(r"\W", "", got.lower()) == re.sub(r"\W", "", expected.lower()):
        return "The words are right. Compare the small things: capital letters, the comma, the space and the exclamation mark."
    if task == "is_even" and not isinstance(got, bool):
        if type(got) is int and got == args[0] % 2 and nodes(fn, ast.Mod):
            return "That is the remainder itself. Compare it with 0: == answers with True or False."
        kind = "That is a number, and the question is a yes-or-no one: the" if isinstance(got, (int, float)) else "The"
        return f"{kind} answer is True or False. A comparison such as == gives one of them."
    if task == "is_even" and got is False and fn(3) is True:
        return "That answers the opposite question: is it odd?"
    if task == "is_even" and not called(fn, "str") and [c for n in nodes(fn, ast.Compare) for c in n.comparators
                                                        if isinstance(c, ast.Constant) and c.value in ("0", "1", "2")]:
        return "Your code compares a number with a text: with quotes around it, a number is a text. Take the quotes off."
    if task == "is_even" and nodes(fn, ast.Div, ast.FloorDiv) and not nodes(fn, ast.Mod):
        return "/ and // tell you how often the 2 fits in. Whether anything is left over tells you the remainder: that is %."
    if task == "is_even":
        return (f"{args[0]} is even as well: dividing it by 2 leaves nothing over. The same rule works for every number." if expected else
                f"{args[0]} is odd: dividing it by 2 leaves something over.")
    if task == "add" and isinstance(got, (tuple, list)):
        return "A comma puts the two numbers side by side. The sign that adds them is +."
    if task == "add" and isinstance(got, str):
        return "That is text, as its quotes show. " + (
            "str(...) turns a number into text, and + then glues the texts together. a and b are numbers already: leave them as they are."
            if called(fn, "str") else "An f-string always makes text. Give back a number." if nodes(fn, ast.JoinedStr) else
            "Python does not work out what stands in quotes.")
    if task == "add" and expected != int(expected) and isinstance(got, (int, float)):
        return "The part behind the point got lost. Add the two numbers as they come in, without int(...) or round(...)."
    if task == "average" and isinstance(got, int) and nodes(fn, ast.FloorDiv):
        return "// drops the decimal part; / keeps it."
    if task == "average" and isinstance(got, int) and any(len(c.args) == 1 for c in called(fn, "round")):
        return "round(...) with one value goes to a whole number. With a second one, round(..., 2), it keeps two decimals."
    if task == "average" and got == sum(args[0]):
        return "That is the total of the amounts. The average is the total divided by how many there are."
    if task == "average" and isinstance(got, tuple):
        return "The bracket of round closes too early. The 2 belongs inside it, behind a comma."
    if task == "average" and type(got) is int and called(fn, "int"):
        return "int cuts off everything behind the point. The task wants two decimals, and round(..., 2) keeps them."
    if task == "average" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "average" and isinstance(got, float) and got == round(expected, 1) != expected:
        return "That is one decimal. The second value of round says how many you want."
    if task == "average" and any(isinstance(n.op, ast.Div) and isinstance(n.right, ast.Constant) and n.right.value == 3 for n in nodes(fn, ast.BinOp)):
        return f"There are {len(args[0])} amounts in this list, and your code always divides by 3. len counts them, however many there are."
    if task == "average" and called(fn, "int") and isinstance(got, float) and 0 < expected - got < 0.011:
        return "int cuts the rest off. round goes to the nearest one, and that is what the task asks for."
    if task == "average" and isinstance(got, float) and got == round(len(args[0]) / sum(args[0]), 2):
        return "That is the number of amounts divided by the total. Turn it round: the total stands in front."
    if task == "average" and len(args[0]) > 1 and isinstance(got, float) and got == round(sum(args[0]) / (len(args[0]) - 1), 2):
        return "That divides by one too few. The number of amounts is what len gives you, without a - 1."
    if task == "average" and isinstance(got, float) and round(got, 2) == expected:
        return ("The value is right but not rounded. You do round, but the division comes after it: round last, around the whole sum."
                if called(fn, "round") else "The value is right but not rounded: round(..., 2) keeps two decimals.")
    if task == "format_price" and "{" in str(got):
        return ("The curly braces are still there: with an f in front of the first quote, Python puts the amount in their place, in the "
                "form you ask for.")
    if task == "format_price" and isinstance(got, tuple):
        return "A comma after return makes two separate things. The sign and the amount belong into one text: an f-string can hold both."
    if task == "format_price" and isinstance(got, str) and got.strip("\"'") == expected:
        return "Your text has quotes inside it as well. The ones in the task only show where the text starts and stops."
    if task == "format_price" and isinstance(got, str) and "e+" in got:
        return "The f at the end of the format is missing. .2 alone means two digits in all, and .2f two behind the point."
    if task == "format_price" and isinstance(got, str) and "," in got and got.replace(",", "") == expected.replace(",", ""):
        return "Those are the commas of lakh and crore. Here a comma stands after every three digits, the way the format writes them."
    if task == "format_price" and called(fn, "int") and isinstance(got, str) and got.startswith("₹") and len(got.partition(".")[2]) == 2:
        return "int cuts off everything behind the point. The format rounds to two decimals by itself, so nothing has to be cut before."
    if task == "format_price" and isinstance(got, str) and "," not in got and abs(args[0]) >= 1000:
        return "Big amounts need thousands separators: look again at what a comma does inside an f-string format."
    if task == "format_price" and isinstance(got, str) and not got.startswith("₹"):
        return "The amount needs the rupee sign ₹ at the front."
    if task == "format_price" and isinstance(got, str) and got.replace(" ", "") == expected:
        return "Only a space is too many: the sign stands right in front of the amount."
    if task == "format_price" and isinstance(got, str) and len(got.partition(".")[2]) != 2:
        return "A price shows exactly two decimals, also when the last one is a 0. That is the job of .2f in the format."
    if task == "grade" and isinstance(got, str) and got.lower() == expected.lower():
        return "The right one, but not written as the task writes it: for Python, a capital letter and a small one are different."
    if task in ("grade", "leap_year") and half_question(fn):
        return half_question(fn)
    if task == "grade" and any(isinstance(op, ast.Eq) for n in nodes(fn, ast.Compare) for op in n.ops):
        return "== asks for one mark alone. Everything from 80 up is an A, so ask with >=."
    if task == "grade" and got == "Invalid" and args[0] in (0, 100):
        return f"{args[0]} is a real mark: only below 0 and above 100 is invalid."
    if task == "grade" and expected != "Invalid" and _overwritten(fn):
        return ("Every if is a question of its own here, and a later one puts its grade over the one before. elif makes one chain of them: then "
                "Python stops at the first question that is true.")
    if task == "grade" and args[0] in (80, 60, 40):
        return "Check the boundary: 80 is an A, 60 a B, 40 a C. Use >=, not >."
    if task == "grade" and args[0] == 79.5:
        return "79.5 lies between 79 and 80. After the question for 80, asking for 60 and up is enough: it needs no upper end."
    if task == "grade" and args[0] in (100.5, -0.5):
        return f"{args[0]} is {'above 100' if args[0] > 0 else 'below 0'} too. Ask with {'> 100' if args[0] > 0 else '< 0'}, and not for the next whole number."
    if task == "grade" and got in ("C", "B") and args[0] >= 80:
        return "Python stops at the first true condition: test the highest grade first."
    if task == "grade" and args[0] in (101, -1):
        return invalid_tip(args[0], fn)
    if task == "leap_year" and isinstance(got, str):
        return "The task asks for True or False, and not for words of your own."
    if task == "leap_year" and got is False and fn(2023) is True:
        return "That answers the opposite question: which years are not leap years?"
    if task == "leap_year" and got is False and args[0] == 2024 and not nodes(fn, ast.Or) and any(len(n.values) > 2 for n in nodes(fn, ast.BoolOp)):
        return ("All the questions are joined with and, so a leap year would have to pass every one of them. The rule about the 400 is another way to "
                "be a leap year: it is joined with or.")
    if task == "leap_year" and type(got) in (int, float):
        return "That is a number, and the question is a yes-or-no one. Compare the remainder with 0: == answers with True or False."
    if task == "leap_year" and nodes(fn, ast.Div) and not nodes(fn, ast.Mod):
        return "/ divides. Whether anything is left over tells you the remainder: that is %."
    if task == "leap_year" and args[0] in (1900, 2100):
        return "Years divisible by 100 are not leap years, unless they are also divisible by 400."
    if task == "leap_year" and args[0] == 2000 and got is False:
        return "2000 is divisible by 100, but by 400 as well, so it is a leap year after all."
    if task == "leap_year" and args[0] in (1996, 2400) and got is False:
        return f"{args[0]} is not in the table of the task. The rule has to answer for every year, not only for the ones you know."
    if task == "leap_year" and args[0] % 4 and got is True:
        return f"{args[0]} is not divisible by 4, so it can never be a leap year. The rule about the 4 is missing."
    if task == "count_above" and isinstance(got, list):
        return "Those are the amounts themselves. The task asks how many there are."
    if task == "count_above" and got == sum(a for a in args[0] if a > args[1]):
        return "That is the sum of the amounts above the limit. Count them instead: add 1 for each one, not the amount."
    if task == "count_above" and got is True or task == "count_above" and got is False:
        return "That says whether there is one at all. The task asks how many there are."
    if task == "count_above" and called(fn, "count"):
        return "count(...) looks for one value and counts how often it is there. Here every amount above the limit counts, whatever it is."
    if task == "count_above" and expected == 1 and nodes(fn, ast.GtE):
        return "400.5 is greater than 400, if only by a little. Ask with >, and with limit as it is."
    if task == "count_above" and nodes(fn, ast.GtE):
        return "Only numbers greater than the limit count; the limit itself does not."
    if task == "count_above" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "count_above" and in_loop(fn, ast.Break):
        return "break ends the whole loop, and the amounts behind that one are never looked at. Leave it out: the loop goes on by itself."
    if task == "count_above" and _position_compared(fn):
        return "On every lap you compare the position, 0, 1, 2 and so on, and not the amount that stands there."
    if task == "count_above" and any(isinstance(b, ast.Assign) and isinstance(b.value, ast.Constant) for i in in_loop(fn, ast.If) for b in i.orelse):
        return "Every amount that is not above the limit sets the counter back to 0. Leave the else out: nothing has to happen there."
    if task == "count_above" and any(isinstance(a.value, ast.Constant) and a.value.value == 0 for a in in_loop(fn, ast.Assign)):
        return "The counter goes back to 0 on every lap: set it to 0 once, before the loop."
    if task == "count_above" and args[0] and got == len(args[0]):
        return "That is how many amounts there are in all. The line that adds 1 belongs into the if, so indent it once more."
    if task == "count_above" and nodes(fn, ast.For) and not in_loop(fn, ast.If, ast.IfExp, ast.comprehension) and nodes(fn, ast.If):
        return "The if stands behind the loop, so it asks about the last amount alone. Indent it, and it asks on every lap."
    if task == "count_above" and nodes(fn, ast.Lt) and not nodes(fn, ast.Gt):
        return "That counts the amounts below the limit. Turn the comparison round."
    if task == "count_above" and [c for n in nodes(fn, ast.Compare) for c in n.comparators if isinstance(c, ast.Constant) and c.value not in (0, 1)]:
        return "The caller decides about the limit: compare with limit, and not with a number of your own."
    if task == "count_above" and got == expected + 1:
        return "One too many. Does your counter start at 0?"
    if task in ("count_above", "first_negative") and any(isinstance(loop.iter, ast.List) for loop in nodes(fn, ast.For)):
        return "Your loop goes through a list of its own, whatever the function is given. Go through amounts."
    if task == "first_negative" and got is True:
        return "That only says that there is a refund. Give back the amount itself."
    if task == "first_negative" and isinstance(got, list):
        return "The task wants one amount, the first refund, and not a list. Return it as soon as you find it."
    if task == "first_negative" and got is False:
        return "When there is nothing to find, the answer is None, not False."
    if task == "first_negative" and got == 0:
        return "0 is not below zero: compare with < 0." if 0 in args[0] else "When there is nothing to find, the answer is None, not 0."
    if task == "first_negative" and expected is None:
        return "No amount in this list is below zero, so there is nothing to find: give back None."
    if task == "first_negative" and got == args[0].index(expected):
        return "That is the position of the refund. Give back the amount that stands there."
    if task == "first_negative" and expected == -0.5 and [n for n in nodes(fn, ast.UnaryOp) if ast.unparse(n) == "-1"]:
        return "-0.5 is below zero too. Compare with 0, and not with the next whole number."
    if task == "first_negative" and got == -expected:
        return "The minus sign belongs to it. Give back the amount as it stands in the list."
    if task == "first_negative" and got in args[0]:
        return "That one is below zero too, but it is not the first: return as soon as you find one."
    if task == "fix_daily_total" and isinstance(got, (int, float)) and args[0] and got == sum(args[0][1:]):
        return "The first expense is missing from the total. Print i inside the loop: which positions does it visit?"
    if task == "fix_daily_total" and isinstance(got, (int, float)) and args[0] and got == sum(args[0][:-1]):
        return "Now the last expense is missing from the total. range stops before its end: print i to see which positions it visits."
    if task == "fix_daily_total" and in_loop(fn, ast.Return):
        return early_return(fn)
    if task == "fix_daily_total" and any(isinstance(a.value, ast.Constant) and a.value.value == 0 for a in in_loop(fn, ast.Assign)):
        return "The total goes back to 0 on every lap: set it to 0 once, before the loop."
    if task == "fix_daily_total" and args[0] and got == 0:
        return "Each lap works out a sum, and nobody keeps it: store the new sum in total."
    if task == "fix_daily_total" and nodes(fn, ast.Div):
        return "/ divides, and that makes an average. The total of the day is everything added up."
    if task == "fix_daily_total" and len(args[0]) > 1 and got == args[0][-1]:
        return "That is the last amount alone. Each lap has to add its amount to the total so far."
    if task == "fix_daily_total" and len(args[0]) > 1 and got == sum(range(len(args[0]))):
        return "Those are the positions added up, 0, 1 and 2. Add the amount that stands at each position."
    if task == "fix_daily_total" and args[0] and got == sum(args[0]) + args[0][-1]:
        return "The last amount is in there twice, because position -1 is the last item. The first item has position 0."
    if task == "median_spend" and not args[0]:
        return "An empty list has no middle, and the value for that is None."
    if task == "median_spend" and (called(fn, "median_low") or called(fn, "median_high")):
        return "Four numbers have two in the middle, and the median is their average. median_low and median_high take only one of the two."
    if task == "median_spend" and called(fn, "mode"):
        return "mode finds the value that comes most often. The middle value is a job for median."
    if task == "median_spend" and (called(fn, "round") or called(fn, "int")):
        return "The median can lie between two numbers, so it can have decimals. Give it back just as it is."
    if task == "median_spend" and args[0] and got == sum(args[0]) / len(args[0]):
        return "That is the average. The median is the middle value of the sorted numbers."
    if task == "large_expenses" and isinstance(got, list) and any(isinstance(x, dict) for x in got):
        return "Those are whole expenses: keep only the name of each one."
    if task == "large_expenses" and isinstance(got, list) and args[1] == 120 and "books" in got:
        return "Books and lunch cost exactly 120. That is not greater than 120: use > and not >=."
    if task == "large_expenses":
        return _large_tip(args[0], args[1], got, expected, fn)
    if task == "fix_over_budget" and type(got) in (int, float):
        return "That is a number, and the question is a yes-or-no one. A comparison such as < gives back True or False."
    if task == "fix_over_budget" and isinstance(got, str):
        return "The task asks for True or False, and not for words of your own."
    if task == "fix_over_budget" and got is True and sum(args[0]) == args[1]:
        return "Spending exactly the budget leaves 0 rupees: that is not over. Print left and look at the comparison."
    if task == "fix_over_budget" and got is False and expected is True:
        return f"{sum(args[0])} spent of {args[1]} leaves {args[1] - sum(args[0])}. Over the budget means that left is below 0."
    if task == "fix_over_budget" and got is True:
        return f"{sum(args[0])} spent of {args[1]} leaves {args[1] - sum(args[0])}, so there is money left over. That is not over the budget."
    return ""


def _large_tip(expenses: list, limit, got, expected: list, fn) -> str:
    """large_expenses gave the wrong names, or something else: which of the known slips is it?"""
    if hasattr(got, "__next__"):
        return "Round brackets make a generator, which hands its values out one by one. With square brackets you get the list."
    if isinstance(got, set):
        return "Curly braces make a set, and a set has no order. With square brackets you get a list."
    if early_return(fn) or starts_again(fn):
        return early_return(fn) or starts_again(fn)
    if isinstance(got, str):
        return "That is a text. The task wants a list with every name as an item of its own, also when there is only one of them, or none."
    if not isinstance(got, list):
        return ""
    if None in got:
        return ("An if with an else at the front puts something in for every expense. To leave some out, the if stands at the end, "
                "after the for part, and has no else.")
    if got and all(type(x) in (int, float) for x in got):
        return "Those are the amounts. Keep the name of each expense instead."
    if got and not expenses:
        return "Your code goes through WEEK, whatever the function is given. Go through expenses."
    if got and got == [e["name"] for e in expenses if e["amount"] < limit]:
        return "Those are the small ones. Turn the comparison round: the amount has to be greater than limit."
    if got != expected and sorted(map(str, got)) == sorted(expected):
        return "The right names, in another order. Keep them in the order in which they stand in expenses."
    if [c for n in nodes(fn, ast.Compare) for c in [n.left, *n.comparators] if isinstance(c, ast.Constant) and type(c.value) in (int, float)]:
        return "The caller decides how big is big: compare with limit, and not with a number of your own."
    if not got and limit == 10:
        return "10.5 is greater than 10, if only by a little. Compare the amount with limit as it is."
    return ""


def _position_compared(fn) -> bool:
    """for i in range(...): if i > limit"""
    names = {n.target.id for n in nodes(fn, ast.For) if isinstance(n.target, ast.Name) and isinstance(n.iter, ast.Call) and getattr(n.iter.func, "id", "") == "range"}
    return any(getattr(n.left, "id", "") in names for n in nodes(fn, ast.Compare))


def _overwritten(fn) -> bool:
    """Does grade keep its letter in a variable, and ask with one if after the other? The last true one wins then."""
    alone = [n for n in nodes(fn, ast.If) if not n.orelse and any(isinstance(b, ast.Assign) for b in n.body)]
    return len(alone) > 2


def invalid_tip(marks: int, fn) -> str:
    """grade does not say "Invalid" for these marks. Is it not in the code at all, is only one half there, or is it never reached?"""
    if "Invalid" not in [n.value for n in nodes(fn, ast.Constant)]:
        return "Marks outside 0 to 100 are not marks at all: check for them first and return \"Invalid\"."
    if any(getattr(a, "value", "") == "Invalid" for c in called(fn, "print") for a in c.args):
        return "print shows the word to a person, and the function goes on to the grades. return ends the function there, with this answer."
    other = -1 if marks == 101 else 101
    if fn(other) == "Invalid":
        return f"{other} is \"Invalid\" already. Marks {'above 100' if marks == 101 else 'below 0'} are not marks either: ask about them too."
    both = [{c.value for c in ast.walk(n) if isinstance(c, ast.Constant)} for n in nodes(fn, ast.BoolOp) if isinstance(n.op, ast.And)]
    if {0, 100} in both or {1, 101} in both:
        return "No number is below 0 and above 100 at the same time, so that question is never true. Join its two halves with or."
    return f"An earlier question catches {marks}, so Python never comes to \"Invalid\". Ask about the invalid marks first."


def crash_tip(task: str, args, e: Exception, fn=None) -> str:
    """One line on the errors a task is known for."""
    if task == "median_spend" and type(e).__name__ == "StatisticsError":
        return "There is no middle of nothing: check for an empty list first, and give back None."
    if task == "median_spend" and "'statistics' has no attribute" in str(e) and os.path.exists("statistics.py"):
        return ("You have a file of your own called statistics.py in this folder, and Python finds it before its own module. Give your file another "
                "name.")
    if task == "median_spend" and type(e) is NameError and e.name == "median":
        return "median belongs to the module statistics, so statistics and a dot stand in front of it."
    if task == "median_spend" and "positional argument" in str(e) and nodes(fn, ast.Starred):
        return "median takes the list in one piece. The star takes it apart, so leave the star out."
    if task == "format_price" and "Invalid format specifier" in str(e):
        return "Python cannot read the format after the colon. The comma comes first, then .2f."
    if task == "first_negative" and called(fn, "min") and not args[0]:
        return ("An empty list has no smallest amount. And the smallest one is not always the first refund: go through the amounts, and stop "
                "at the first one below zero.")
    if task == "count_above" and "between instances of" in str(e) and "'list'" in str(e):
        return "amounts is the whole list, and a list cannot be compared with a number. Go through it with a loop, one amount on each lap."
    if task == "first_negative" and "is not iterable" in str(e):
        return "The word in searches a text or a list, and one amount is a number. Whether it is below zero is a comparison with 0."
    if task == "first_negative" and isinstance(e, IndexError):
        return "Without a refund that list is empty, and an empty list has no first item. Ask about that before you take one out."
    if task == "average" and isinstance(e, IndexError):
        return f"This list has only {len(args[0])} amounts, so there is no position {len(args[0])}. sum and len work for a list of any length."
    if task == "format_price" and "Unknown format code 'd'" in str(e):
        return "d is the format for whole numbers, and an amount can have paise. .2f shows two decimals."
    if task == "average" and "for /: 'list'" in str(e):
        return "amounts is the whole list, and a list cannot be divided. Add it up first: sum does that."
    if task == "average" and "takes exactly one argument" in str(e):
        return "A bracket closes too late: the 2 belongs to round, not to len."
    if task == "format_price" and "can only concatenate str" in str(e):
        return "+ joins texts only, and round gives a number. An f-string puts a number into a text, and shapes it."
    if task == "fix_daily_total" and isinstance(e, IndexError) and not args[0]:
        return ("An empty list has no first item, so there is nothing at position 0. Start the total at 0, and let the loop visit every "
                "position from 0 on: for an empty list it then has no lap at all.")
    if task == "fix_daily_total" and isinstance(e, IndexError):
        loops = [n.iter for n in nodes(fn, ast.For)]
        if any(getattr(i, "id", "") == "amounts" for i in loops):
            return ("for i in amounts gives you the amounts themselves, one on each lap, and not their positions. So i is an amount "
                    "already: it needs no brackets behind amounts.")
        if any(isinstance(i, ast.Call) and i.args and isinstance(i.args[-1], ast.Constant) for i in loops):
            return "Your loop visits the same positions for every list, however long it is. len(amounts) tells you how many there are."
        return "The loop goes one position too far: a list of 3 items has the positions 0, 1 and 2."
    if task == "large_expenses" and "between instances of" in str(e) and "'dict'" in str(e):
        return "That compares a whole expense, a dictionary, with a number. Compare its amount: read it with square brackets and its key."
    if task == "fix_over_budget" and "between instances of" in str(e) and "'list'" in str(e):
        return "amounts is the whole list, and a list cannot be compared with a number. Add it up first: sum does that."
    if task == "grade" and type(e) is NameError and e.name in ("A", "B", "C", "F", "Invalid"):
        return f"Without quotes, {e.name} is a variable, and there is none. The grade is a text, so it stands in quotes."
    if "takes 0 positional arguments" in str(e):
        return "The def line needs a parameter between its brackets, a name for the value that comes in."
    return plain_words(e, fn) or stopped_at(e)


def advice(task, args, got, expected, fn=None) -> str:
    if task == "first_negative" and got is None and expected is not None and not nodes(fn, ast.For, ast.While, ast.comprehension) and called(fn, "print") == []:
        return ("There is no loop in it, so not every amount is looked at. Go through them one after the other, and stop at the first below zero."
                if nodes(fn, ast.Return) else none_tip(fn))
    if got is None and expected is not None:
        return none_tip(fn)
    tip = not_called(got) or text_tip(got, expected) or equals_plus(fn) or thrown_away(fn) or specific(task, args, got, expected, fn)
    if tip:
        return tip
    if type(got) is not type(expected) and got == expected:
        return f"The value is right but the type is not: give back {an(type(expected).__name__)}, not {an(type(got).__name__)}."
    return ""


def shown(value) -> str:
    """An argument the way the lesson writes it: WEEK, not five dictionaries in a row."""
    return "WEEK" if value == WEEK else repr(value)


def same_number(got, expected) -> bool:
    """100 and 100.0: one number in two forms. True and 1 are not: a question of yes or no wants True or False."""
    return got == expected and {type(got), type(expected)} == {int, float}


def run_cases(task: str, fn, err, cases, ok: str = "ok") -> None:
    """cases: (args, expected) pairs. Reports the first one that goes wrong. ok: another message for a pass."""
    if fn is None:
        report(task, False, err)
        return
    call, form = fn.__name__, ""
    try:
        for args, expected in cases:
            call = f"{fn.__name__}({', '.join(shown(a) for a in args)})"
            got = fn(*args)
            if same_number(got, expected):
                kinds = {int: "a whole number (an int)", float: "a number with a decimal point (a float)"}
                form = form or (f" One small thing: {call} gives {got!r}, and the task shows {expected!r}. It is the same number in another form: "
                                f"{got!r} is {kinds[type(got)]}, and {expected!r} is {kinds[type(expected)]}.")
            elif got != expected or type(got) is not type(expected):
                msg = f"Not yet: {call} gave {got!r}, but it should be {expected!r}."
                tip = advice(task, args, got, expected, fn)
                report(task, False, f"{msg} {tip}" if tip else msg, repr(expected), repr(got))
                return
        report(task, True, (PASS[task] if ok == "ok" else ok) + form)
    except CRASH as e:
        traceback.print_exc()
        report(task, False, f"{call} raised {python_says(e)} {crash_tip(task, args, e, fn)}")


# ---------- chapter 1: your first program ----------

def first_program() -> None:
    folder = "01-first-program"
    want = ["Hello! I am Pocket.", "I will help you track your money."]
    if not os.path.isfile(os.path.join(W, folder, "hello.py")):
        report("hello_pocket", False, f"Could not find {folder}/hello.py in your workspace.")
    else:
        run = run_file(folder, "hello.py")
        got = lines(run.stdout)
        if run.returncode != 0:
            report("hello_pocket", False, f"hello.py stopped with an error: {sentence(last_line(run.stderr))} Run python3 hello.py in the "
                   "terminal and read the message from the bottom.")
        elif not got and [n for n in ast.walk(parsed(folder, "hello.py") or ast.Module([], []))
                          if isinstance(n, ast.FunctionDef) and calls(n, "print")]:
            report("hello_pocket", False, "hello.py ran but printed nothing. Your print(...) lines stand inside a def, and those only run "
                   "when something calls it. This program needs no def: start both print lines at the very left.", "\n".join(want), "")
        elif not got:
            report("hello_pocket", False, "hello.py ran but printed nothing. Lines that start with # are notes for "
                   "people; Python skips them. Add print(...) lines.", "\n".join(want), "")
        elif got == want:
            report("hello_pocket", True)
        elif len(got) < 2:
            report("hello_pocket", False, "Not yet: hello.py printed one line; Pocket should say two. Each print(...) "
                   "prints one line.", "\n".join(want), "\n".join(got))
        elif [g.lower() for g in got] == [w.lower() for w in want]:
            report("hello_pocket", False, "So close: the words are right, but a capital letter differs. Python "
                   "prints exactly what is between the quotes.", "\n".join(want), "\n".join(got))
        elif got == want[::-1]:
            report("hello_pocket", False, "The right two lines, the wrong way round. Python runs a file from the top, so the first "
                   "print(...) comes out first.", "\n".join(want), "\n".join(got))
        elif all(w in got for w in want):
            report("hello_pocket", False, "Both lines are there, and your program says more than that. The task asks for exactly these "
                   "two, so take the rest out. first.py is the place to play: no check reads it.", "\n".join(want), "\n".join(got))
        else:
            report("hello_pocket", False, "Not yet: the lines differ from what Pocket should say. Compare them "
                   "letter by letter, including the full stops.", "\n".join(want), "\n".join(got))

    want = ["Pocket is starting...", "Ready to count your rupees.", "Today's budget is 500 rupees."]
    if not os.path.isfile(os.path.join(W, folder, "fix_me.py")):
        report("fix_first_errors", False, f"Could not find {folder}/fix_me.py in your workspace.")
        return
    run = run_file(folder, "fix_me.py")
    got = lines(run.stdout)
    last = last_line(run.stderr)
    if last.startswith("SyntaxError"):
        tip = "A text needs a quote at both ends." if "unterminated string" in last else ""
        report("fix_first_errors", False, f"Python still finds a syntax error, so not one line runs. It says \"{last}\". Run "
               f"python3 fix_me.py: the ^ under the line points at the spot. {tip}".strip())
    elif last.startswith("NameError"):
        report("fix_first_errors", False, f"One mistake fixed. Now Python stops at a name it does not know. It says \"{last}\".")
    elif run.returncode != 0:
        report("fix_first_errors", False, f"fix_me.py still stops with an error: {last}")
    elif got != want:
        report("fix_first_errors", False, "It runs now, but the lines changed. Fix only the two mistakes and keep "
               "the words as they were.", "\n".join(want), "\n".join(got))
    else:
        report("fix_first_errors", True)


# ---------- chapter 3: numbers and text ----------

def numbers_and_text() -> None:
    mod, err = load("03-numbers-and-text", "numbers_text")
    fn, e = get_func(mod, err, "average")
    run_cases("average", fn, e, [
        (([120, 80, 100],), 100.0), (([70, 71],), 70.5), (([1, 2, 2],), 1.67),
        (([100],), 100.0), (([0, 0],), 0.0), (([33, 34, 34],), 33.67),
    ])
    fn, e = get_func(mod, err, "format_price")
    run_cases("format_price", fn, e, [
        ((1250.5,), "₹1,250.50"), ((5,), "₹5.00"), ((1234567.891,), "₹1,234,567.89"), ((0,), "₹0.00"),
        ((999.999,), "₹1,000.00"), ((12.3,), "₹12.30"),
    ])


# ---------- chapter 2: your first functions ----------

def functions() -> None:
    mod, err = load("02-functions", "greet")
    fn, e = get_func(mod, err, "greet")
    run_cases("greet", fn, e, [(("Asha",), "Hello, Asha!"), (("World",), "Hello, World!"), (("mia lin",), "Hello, mia lin!"),
                               (("",), "Hello, !")])
    mod, err = load("02-functions", "math_utils")
    fn, e = get_func(mod, err, "add")
    run_cases("add", fn, e, [((2, 3), 5), ((-1, 1), 0), ((0, 0), 0), ((100, 250), 350), ((2.5, 1.25), 3.75)])
    fn, e = get_func(mod, err, "is_even")
    run_cases("is_even", fn, e, [((2,), True), ((3,), False), ((0,), True), ((-4,), True), ((-7,), False), ((358,), True)])


# ---------- chapter 4: making decisions ----------

def decisions() -> None:
    mod, err = load("04-decisions", "decisions")
    fn, e = get_func(mod, err, "grade")
    run_cases("grade", fn, e, [
        ((95,), "A"), ((80,), "A"), ((79,), "B"), ((60,), "B"), ((59,), "C"), ((40,), "C"), ((39,), "F"),
        ((100,), "A"), ((0,), "F"), ((101,), "Invalid"), ((-1,), "Invalid"), ((79.5,), "B"), ((100.5,), "Invalid"), ((-0.5,), "Invalid"),
    ])
    fn, e = get_func(mod, err, "is_leap_year")
    run_cases("leap_year", fn, e, [
        ((2024,), True), ((2023,), False), ((1900,), False), ((2000,), True), ((2100,), False),
        ((1600,), True), ((2019,), False), ((1996,), True), ((1800,), False), ((2400,), True),
    ])


# ---------- chapter 5: loops ----------

def loops() -> None:
    mod, err = load("05-loops", "loops")
    fn, e = get_func(mod, err, "count_above")
    run_cases("count_above", fn, e, [
        (([350, 720, 400, 900], 400), 2), (([], 10), 0), (([-5, -1, 3], -2), 2), (([40, 40], 40), 0),
        (([1, 2, 3], 0), 3), (([400.5, 400], 400), 1),
    ])
    fn, e = get_func(mod, err, "first_negative")
    run_cases("first_negative", fn, e, [
        (([120, -50, 80, -20],), -50), (([1, 2, 3],), None), (([],), None), (([0, 5],), None), (([-1],), -1),
        (([0.0, -0.5, -3],), -0.5),
    ])


# ---------- chapter 6: finding bugs ----------

def finding_bugs() -> None:
    mod, err = load("06-finding-bugs", "spending")
    fn, e = get_func(mod, err, "daily_total")
    run_cases("fix_daily_total", fn, e, [
        (([120, 80, 100],), 300), (([50],), 50), (([],), 0), (([10, 20],), 30), (([0, 0, 7],), 7),
    ])
    fn, e = get_func(mod, err, "over_budget")
    run_cases("fix_over_budget", fn, e, [
        (([300, 200], 500), False), (([300, 250], 500), True), (([100], 500), False), (([], 0), False),
        (([1], 0), True), (([500.5], 500), True),
    ])


# ---------- chapter 11: sorting and comprehensions ----------

WEEK = [
    {"name": "books", "amount": 120}, {"name": "rent", "amount": 9000}, {"name": "bus", "amount": 40},
    {"name": "lunch", "amount": 120}, {"name": "phone", "amount": 599},
]


def sorting_and_comprehensions() -> None:
    mod, err = load("11-sorting-and-comprehensions", "sorting")
    fn, e = get_func(mod, err, "large_expenses")
    node = function_node(parsed("11-sorting-and-comprehensions", "sorting.py"), "large_expenses")
    in_one_line = node is not None and any(isinstance(n, (ast.ListComp, ast.GeneratorExp)) for n in ast.walk(node))
    run_cases("large_expenses", fn, e, [
        ((copy.deepcopy(WEEK), 500), ["rent", "phone"]), ((copy.deepcopy(WEEK), 100), ["books", "rent", "lunch", "phone"]),
        ((copy.deepcopy(WEEK), 120), ["rent", "phone"]), (([], 10), []), ((copy.deepcopy(WEEK), 9000), []),
        (([{"name": "pens", "amount": 10.5}, {"name": "ink", "amount": 10}], 10), ["pens"]),
    ], ok="ok" if in_one_line else "The right names, in the right order. Your version is longer than one line, and that is a "
       "good answer too. Now try it as a list comprehension: what to keep, the loop and the condition, in one line. You "
       "will see them in every Python codebase.")
    fn, e = get_func(mod, err, "by_amount")
    if fn is None:
        report("by_amount", False, e)
        return
    try:
        for given in (WEEK, SNACKS, []):
            mine = copy.deepcopy(given)
            got = fn(mine)
            wrong = _by_amount_tip(fn, given, mine, got)
            if wrong:
                report("by_amount", False, *wrong)
                return
        report("by_amount", True)
    except CRASH as ex:
        traceback.print_exc()
        report("by_amount", False, f"by_amount raised {python_says(ex)} {_key_tip(ex, fn)}")


# Two that cost the same, in the wrong order of the alphabet, and one name that comes twice.
SNACKS = [{"name": "toast", "amount": 15}, {"name": "bun", "amount": 15}, {"name": "cake", "amount": 40}, {"name": "bun", "amount": 10}]


def _names(expenses: list) -> list:
    return [x["name"] for x in expenses]


def _by_amount_tip(fn, given: list, after: list, got) -> tuple:
    """What is wrong with by_amount's answer for the list `given` (after: that list, once the function is done with it): the message, and
    with it what was expected and what came. Empty when all is right."""
    right = sorted(given, key=lambda e: (-e["amount"], e["name"]))
    want, before = _names(right), _names(given)
    whole = isinstance(got, list) and all(isinstance(x, dict) and "name" in x and "amount" in x for x in got)
    names = _names(got) if whole else got
    call = "by_amount(WEEK)" if given is WEEK else f"by_amount with the list {', '.join(before)}" if given else "by_amount([])"
    two_rules = "the same amount should come in alphabetical order of name. A key can give back a tuple: (first rule, second rule)."
    if after != given:
        start = ("The order is right, but the list" if names == want
                 else "by_amount gave back None, and the list" if got is None else "The list")
        if _names(after) == before:
            now, was = next((a, b) for a, b in zip(after, given) if a != b)
            return (f"{start} you were given changed: an expense in it is now {now}, and it was {was}. Leave the expenses as they are. A minus "
                    "sign inside the key turns the order round without changing anything.",)
        return (f"{start} you were given changed: its order is now {_names(after)}. .sort() sorts the list itself and gives back None; "
                "sorted() makes a new list and leaves the old one as it was.",)
    if got is None:
        return (f"{call} gave back None. {none_tip(fn)}",)
    if hasattr(got, "__next__"):
        return (f"{call} gave something that hands out its values one by one, and that is no list yet. list(...) makes a list of it.",)
    if isinstance(got, tuple):
        return (f"{call} gave a tuple. The task wants a list, and sorted(...) makes one.",)
    if not whole:
        return (f"{call} gave {got!r}. Give back a list of the expenses themselves, the whole dictionaries, not only a part of them.",)
    if names == want:
        wrong = [(g, r) for g, r in zip(got, right) if g["amount"] != r["amount"]]
        return (f"The names are in the right order, but an expense changed on the way: {wrong[0][0]} should be {wrong[0][1]}. Give back the "
                "expenses as they came in.",) if wrong else ()
    if sorted(names) == sorted(_names(WEEK)) != sorted(before):
        return (f"{call} gave back the expenses of WEEK. Your code sorts WEEK, whatever the function is given. Sort expenses.", repr(want), repr(names))
    if len(names) < len(want):
        return (f"{call}: {len(given)} expenses went in, and {len(names)} came back. Every one of them belongs in the answer, also when two "
                "have the same name.", repr(want), repr(names))
    if names == before:
        return ("The order has not changed. sorted(...) leaves the list as it is and gives back a new one: that is the list to return.",
                repr(want), repr(names))
    if names == _names(sorted(given, key=lambda e: (e["amount"], e["name"]))):
        return "Smallest first. Biggest first needs reverse=True, or a minus sign in the key.", repr(want), repr(names)
    if names == sorted(names):
        return ("That is the order of the alphabet. The amount is the first rule. The name only decides when two amounts are the same.",
                repr(want), repr(names))
    if names == ["rent", "phone", "lunch", "books", "bus"]:
        return f"Biggest first, well done, but books and lunch both cost 120: {two_rules}", repr(want), repr(names)
    if names == ["cake", "toast", "bun", "bun"]:
        return f"Biggest first works, but toast and bun both cost 15 and came out as toast, bun: {two_rules}", repr(want), repr(names)
    if called(fn, "str"):
        return ("Your code compares the amounts as texts, letter by letter, and then 40 comes after 120. Compare the numbers.", repr(want), repr(names))
    return f"Not yet: the names come out as {names}, but they should be {want}.", repr(want), repr(names)


def _key_tip(ex: BaseException, fn) -> str:
    """What to do about an error that by_amount stops with."""
    said = str(ex)
    if "between instances of 'dict'" in said:
        return "Python cannot tell which of two dictionaries is the bigger one. A key tells sorted what to compare."
    if "unary -" in said:
        return "A minus sign turns a number round, and a name is no number. Only the amount can have one."
    if type(ex) is NameError and any(k.arg == "key" and not isinstance(k.value, ast.Lambda) for c in nodes(fn, ast.Call) for k in c.keywords):
        return f"key wants a small function. With lambda {ex.name}: in front, {ex.name} stands for one expense after the other."
    if "expected 1 argument, got 2" in said or "takes no positional arguments" in said:
        return "The function that says what to compare needs its name in front: key=."
    return plain_words(ex, fn) or stopped_at(ex)


# ---------- chapter 12: counting and grouping ----------

MONTH = [
    {"name": "bus pass", "category": "travel", "amount": 500},
    {"name": "lunch", "category": "food", "amount": 120},
    {"name": "electricity", "category": "bills", "amount": 1450},
    {"name": "auto", "category": "travel", "amount": 90},
    {"name": "dinner", "category": "food", "amount": 300},
    {"name": "phone", "category": "bills", "amount": 599},
    {"name": "movie", "category": "fun", "amount": 250},
    {"name": "lunch", "category": "food", "amount": 120},
    {"name": "groceries", "category": "food", "amount": 2100},
]


def _spends(*pairs):
    return [{"name": n, "category": c, "amount": 100} for n, c in pairs]


def _crash_tip(ex: Exception, fn=None) -> str:
    start = f"It crashed with {python_says(ex)}"
    if "NoneType" in str(ex) and in_place_slip(fn):
        return f"{start} {in_place_slip(fn)}"
    if isinstance(ex, TypeError) and "unhashable type: 'dict'" in str(ex):
        return (f"{start} Counter(expenses) tries to count whole dictionaries, and a dictionary "
                "cannot be a key. Count the categories instead: Counter(e[\"category\"] for e in expenses).")
    if isinstance(ex, TypeError) and "must be callable" in str(ex):
        return (f"{start} defaultdict wants the function itself, list, not list(), which is "
                "an empty list. It calls list() for you each time a key is missing.")
    if isinstance(ex, KeyError) and str(ex.args[0]).lower() not in ("travel", "food", "bills", "fun", "home", "rent", "books"):
        return f"{start} An expense has three keys: name, category and amount, all three in small letters."
    if isinstance(ex, KeyError) and fn.__name__ == "top_categories":
        return (f"{start} The first time a category shows up, it is not in the dictionary yet, so there is no count to add 1 to. Counter starts "
                "every count at 0 by itself.")
    if isinstance(ex, KeyError):
        return (f"{start} The first time a category shows up, it is not in the dict yet, so there "
                "is no list to append to. defaultdict(list) makes the empty list for you.")
    if "bad operand type for unary -: 'str'" in str(ex) and called(fn, "items"):
        return (f"{start} The minus stands in front of a text. It belongs in front of the count only: a name has no opposite, and it goes from A "
                "to Z without one.")
    if "bad operand type for unary -: 'str'" in str(ex):
        return (f"{start} The minus stands in front of a text. sorted(counts) goes through the names only: counts.items() has the pairs, a name "
                "and its count.")
    if "'dict' object has no attribute 'append'" in str(ex) and any(isinstance(a.value, ast.Dict) for a in in_loop(fn, ast.Assign)):
        return f"{start} {{}} is an empty dictionary, and every group is a list. An empty list is written []."
    if "'NoneType' object has no attribute 'append'" in str(ex) and called(fn, "get"):
        return (f"{start} get gives None for a category that is not there yet, and None has no append. defaultdict(list) gives you an empty list "
                "for it, and stores it too.")
    return f"{start} {plain_words(ex, fn) or stopped_at(ex)}"


def _uses_month(fn, spends) -> str:
    """The tip for a function that looks at MONTH whatever it is given, or an empty text."""
    return ("Your function looks at MONTH, whatever list it is given. Use its parameter instead."
            if spends is not MONTH and any(n.id == "MONTH" for n in nodes(fn, ast.Name)) else "")


def _ranking_tip(fn, spends: list, n: int, got, want: list) -> str:
    """top_categories gave the wrong answer: which of the known slips is it?"""
    counts = Counter(e["category"] for e in spends)
    lucky = counts.most_common(n)
    if got is None:
        return none_tip(fn)
    if _uses_month(fn, spends):
        return _uses_month(fn, spends)
    if isinstance(got, dict):
        return "That is a dictionary. The task wants a list of pairs: counts.items() has the pairs, and sorted(...) makes a list of them."
    if isinstance(got, tuple) and list(got) == want:
        return "The right pairs, but round brackets around all of them make a tuple. The task wants a list: a slice of a sorted list is one."
    if not isinstance(got, list):
        return not_called(got) or text_tip(got, want) or "The task wants a list of pairs, like ('food', 4)."
    if got and all(isinstance(x, str) for x in got):
        return ("It gave back only the names. Give back (category, count) pairs, like ('food', 4)." if set(got) <= set(counts) else
                "Those are texts. Give back the pairs themselves, like ('food', 4), without an f-string.")
    if got and all(isinstance(x, list) for x in got):
        return "The pairs are lists. Give back tuples, like ('food', 4): counts.items() already gives tuples."
    if not all(isinstance(x, tuple) and len(x) == 2 for x in got):
        return "The task wants a list of pairs, like ('food', 4)."
    if got and all(isinstance(x[0], (int, float)) for x in got):
        return "The pairs are the wrong way round: the category stands first, and then its count."
    strange = [x[0] for x in got if x[0] not in counts]
    if strange and all(len(x) == 1 for x in strange):
        return ("Those are single letters. Counter goes through everything it is given one by one, and through a word letter by letter. Give it "
                "a list with one category for each expense.")
    if strange and all(x in [e["name"] for e in spends] for x in strange):
        return "Those are the names of the expenses. The task ranks their categories."
    if strange:
        return f"None of these expenses is in the category {strange[0]!r}. The answer has to come from the list that the function is given."
    if equals_plus(fn) or thrown_away(fn):
        return equals_plus(fn) or thrown_away(fn)
    if any(x not in counts.items() for x in got):
        return ("Every category counts 1, because a set holds each of them only once. Count over all the expenses." if {x[1] for x in got} == {1}
                else "The numbers are not counts. Count the expenses: 1 for each of them, whatever it cost.")
    if got == lucky and fn(_spends(("a", "bills"), ("b", "travel"), ("c", "travel"), ("d", "bills")), 2) == [("travel", 2), ("bills", 2)]:
        return ("Most first, well done, but categories with the same count come out Z to A. With reverse=True and a key of (count, category), "
                "the names are reversed too: use a minus on the count only, and no reverse.")
    if set(got) == set(lucky) != set(want) and any(c.args for c in called(fn, "most_common")) and (called(fn, "sorted") or called(fn, "sort")):
        return ("most_common(n) keeps only its first n, and a category with the same count can be gone before you sort. Sort all the pairs first, "
                "and cut with [:n] at the very end.")
    if got == lucky:
        return ("The counts are right, but the ties came out in the order the categories were first seen. That is what most_common does, and "
                "what a sort on the count alone does. The same count should come in alphabetical order: sort the counts' items with a key of "
                "(minus the count, the category).")
    if len(got) != len(want):
        return f"The number of pairs is not right: keep the first n (here {n}), or all of them if there are fewer."
    if got == list(counts.items())[:n]:
        return "Nobody has put the pairs in order yet: they stand there as the categories came. Sort them, the most first."
    if got == sorted(got):
        return "That order goes by the name. The count comes first in the key, with a minus in front of it."
    if got[0][1] < got[-1][1]:
        return "Smallest first. The most should come first: put a minus in front of the count in the key."
    if set(got) == set(want):
        return ("Most first, well done, but categories with the same count are not A to Z. If you used reverse=True with (count, category), it "
                "reversed the names too: use a minus on the count only.")
    return ""


def _groups_tip(fn, spends: list, got, want: dict) -> str:
    """names_by_category gave the wrong answer: which of the known slips is it?"""
    if got is None:
        return none_tip(fn)
    if _uses_month(fn, spends):
        return _uses_month(fn, spends)
    if early_return(fn):
        return early_return(fn)
    if not isinstance(got, dict):
        return not_called(got) or text_tip(got, want) or (
            "Those are the pairs of the dictionary. Give back the dictionary itself, without .items()." if called(fn, "items") else
            "The task wants a dictionary: every category with the list of its names.")
    values = list(got.values())
    inside = [x for v in values if isinstance(v, (list, set, tuple)) for x in v]
    if list(got) == ["category"] and list(want) != ["category"]:
        return "Everything lies under the word category. The key has to be what stands under category in this expense: food, travel and so on."
    if len(values) > 1 and all(isinstance(v, list) and v is values[0] for v in values):
        return ("Every category holds every name, because every category holds the same list. dict.fromkeys(keys, []) makes ONE empty list and "
                "gives it to every key. defaultdict(list) makes a new list for each key.")
    if values and all(isinstance(v, set) for v in values):
        return "The groups are sets, so the order is lost and the second lunch disappears. Use lists: defaultdict(list) and append."
    if values and all(isinstance(v, str) for v in values):
        return ("Each name takes the place of the one before it, so only the last one is left."
                if set(values) <= {e["name"] for e in spends} else "The names are glued together into one text."
                ) + " A group is a list, and every name is appended to it."
    if values and all(isinstance(v, tuple) for v in values):
        return "The groups are tuples. The task wants a list for each category."
    if values and all(isinstance(v, (int, float)) for v in values):
        return "Those are numbers. Under each category belongs a list, with the names of its expenses."
    if any(isinstance(x, dict) for x in inside):
        return "The lists hold whole expenses. Only their names belong there."
    if inside and all(isinstance(x, (int, float)) for x in inside):
        return "Those are the amounts. The lists hold the names of the expenses."
    if inside and any(isinstance(n.op, ast.Add) for n in in_loop(fn, ast.AugAssign)) and all(len(x) == 1 for x in inside):
        return "+= goes through each name and puts its letters into the list, one by one. append puts in the whole name."
    if set(got) == {e["name"] for e in spends}:
        return "It is the wrong way round: the category is the key, and the list under it holds the names."
    if starts_again(fn):
        return starts_again(fn)
    if not got and called(fn, "get"):
        return ("get(..., []) makes an empty list for this one moment, and nobody puts it into the dictionary. A defaultdict stores the new list "
                "by itself.")
    if got == {c: names[-1:] for c, names in want.items()}:
        return "= puts a new list in the place of the old one every time, so only the last name is left. append adds to the list that is there."
    if got == {c: names[:1] for c, names in want.items()}:
        return "Only the first name of each category is there. The later ones have to go into the same list too, with append."
    if got == {c: names[1:] for c, names in want.items()}:
        return "The first name of each category is missing: its list is made, and the name itself does not go in."
    if set(got) == set(want) and set(inside) == {e["name"] for e in spends} and len(inside) < len(spends):
        return "There were two lunches, and both belong in the list. Append every name, also one that is there already."
    if set(got) == set(want) and Counter(inside) == Counter(e["name"] for e in spends):
        return ("The right names, but not in the order the expenses appear. "
                + ("insert(0, ...) puts each new one in front; append puts it at the end." if called(fn, "insert") else
                   "Append them as you loop; do not sort."))
    if [c for c in got if c not in want]:
        return f"None of these expenses is in the category {[c for c in got if c not in want][0]!r}. Make a group when its category comes for the first time."
    return ""


def counting_and_grouping() -> None:
    mod, err = load("12-counting-and-grouping", "counting")

    fn, e = get_func(mod, err, "top_categories")
    if fn is None:
        report("top_categories", False, e)
    else:
        cases = [
            ((MONTH, 2), [("food", 4), ("bills", 2)]),
            ((MONTH, 3), [("food", 4), ("bills", 2), ("travel", 2)]),
            ((MONTH, 10), [("food", 4), ("bills", 2), ("travel", 2), ("fun", 1)]),
            ((_spends(("a", "rent"), ("b", "fun"), ("c", "fun"), ("d", "rent"), ("e", "books")), 2),
             [("fun", 2), ("rent", 2)]),
            (([], 3), []),
        ]
        try:
            for (spends, n), want in cases:
                given = copy.deepcopy(spends)
                got = fn(given, n)
                if got == want and all(type(x) is tuple for x in got):
                    continue
                call = (f"top_categories(MONTH, {n})" if spends is MONTH else f"top_categories([], {n})" if not spends else
                        f"for expenses in the categories {', '.join(x['category'] for x in spends)}, and with n = {n}, top_categories")
                tip = _ranking_tip(fn, spends, n, got, want)
                msg = f"Not yet: {call} gave {got!r}, but it should be {want!r}."
                report("top_categories", False, f"{msg} {tip}".strip(), repr(want), repr(got))
                break
            else:
                report("top_categories", True, "ok" if called(fn, "Counter") else "The right ranking: the most first, and ties settled "
                       "A to Z, not by luck. You counted by hand, with a dictionary. Counter does that part in one line.")
        except CRASH as ex:
            traceback.print_exc()
            report("top_categories", False, _crash_tip(ex, fn))

    fn, e = get_func(mod, err, "names_by_category")
    if fn is None:
        report("names_by_category", False, e)
        return
    want_month = {"travel": ["bus pass", "auto"], "food": ["lunch", "dinner", "lunch", "groceries"],
                  "bills": ["electricity", "phone"], "fun": ["movie"]}
    cases = [
        (MONTH, want_month),
        (_spends(("rent", "home"), ("auto", "travel"), ("wifi", "home")), {"home": ["rent", "wifi"], "travel": ["auto"]}),
        ([], {}),
    ]
    try:
        for spends, want in cases:
            given = copy.deepcopy(spends)
            got = fn(given)
            right = isinstance(got, dict) and dict(got) == want
            if given != spends:
                report("names_by_category", False, f"{'The groups are right, but the' if right else 'The'} list of expenses "
                       "you were given changed. Only read from it, and build a new dict.")
                return
            if right and type(got) is dict:
                continue
            if right:
                report("names_by_category", False, f"The groups are right, but names_by_category gave back a "
                       f"{type(got).__name__}. It keeps its extra rule: whoever asks it for a category that is not there "
                       "adds an empty one. The task wants a plain dict: put dict(...) around it when you give it back.",
                       repr(want), repr(got))
                return
            call = ("names_by_category(MONTH)" if spends is MONTH else "names_by_category([])" if not spends else
                    f"for the expenses {', '.join(x['name'] + ' (' + x['category'] + ')' for x in spends)}, names_by_category")
            tip = _groups_tip(fn, spends, got, want)
            msg = f"Not yet: {call} gave {got!r}, but it should be {want!r}."
            report("names_by_category", False, f"{msg} {tip}".strip(), repr(want), repr(got))
            return
        report("names_by_category", True)
    except CRASH as ex:
        traceback.print_exc()
        report("names_by_category", False, _crash_tip(ex, fn))


# ---------- chapter 16: classes ----------

def classes() -> None:
    mod, err = load("16-classes", "pocket")
    Expense = getattr(mod, "Expense", None) if mod else None
    Pocket = getattr(mod, "Pocket", None) if mod else None
    if Expense is None:
        report("expense_class", False, err or "No class named Expense was found in pocket.py.")
    else:
        _expense(Expense)
    if Pocket is None or Expense is None:
        report("pocket_class", False, err or "No class named Pocket was found in pocket.py.")
    elif not _made(Expense):
        report("pocket_class", False, "A pocket holds expenses, so the class Expense comes first. Finish that task, then come back to this one.")
    else:
        _pocket(Pocket, Expense)


def _made(Expense) -> bool:
    """Can an Expense be made at all? Without that, nothing can be said about Pocket."""
    try:
        return hasattr(Expense("lunch", 120), "amount")
    except CRASH:
        return False


def _class_tip(ex: Exception, cls) -> str:
    """What to do about the errors that first classes really give."""
    text = str(ex)
    if "takes no arguments" in text:
        return "Python found no __init__ in the class: it has two underscores on each side, and is indented under class."
    if "missing" in text and "'category'" in text:
        return "Give the parameter category a default value, so that it can be left out."
    if "unexpected keyword argument 'category'" in text:
        return "In the task this parameter is called category, and a call may use its name. Give it that name in the def line."
    if "positional argument" in text:
        named = re.findall(r"(\w+)\(\)", text)  # the method that Python complains about comes first
        for name, f in sorted(vars(cls).items(), key=lambda pair: pair[0] not in named):
            if hasattr(f, "__code__") and f.__code__.co_varnames[:1] != ("self",):
                return f"The first parameter of every method is self, and {name} does not have it."
        if "add()" in text:
            return "add gets one finished Expense and puts it into the pocket. It does not make a new one."
        return "__init__ takes self, name, amount and category=\"other\"." if "__init__" in text else ""
    if "can only concatenate str" in text:
        return "+ joins texts only, and the amount is a number. An f-string puts a number into a text, and shapes it."
    if "'NoneType' object has no attribute" in text:
        return next((in_place_slip(f) for f in vars(cls).values() if hasattr(f, "__code__") and in_place_slip(f)), "")
    if "'Pocket' object has no attribute" in text:
        return ("Every pocket needs its own list before a method can use it. Make it in __init__, with self. in front: a name without self. "
                "is gone as soon as __init__ ends.")
    if "not subscriptable" in text:
        return "An Expense is an object, not a dictionary: read its values with a dot, as in e.amount."
    if "not supported between instances" in text:
        return "Python cannot compare two expenses: give max a key that gives back the amount."
    if "unsupported operand" in text and "Expense" in text:
        return "Expenses cannot be added up, their amounts can: take e.amount from each one."
    if isinstance(ex, NameError):
        return "Inside a method, an object's own values are read through self, as in self.name."
    return ""


def _expense(Expense) -> None:
    call = "Expense('lunch', 120, 'food')"
    try:
        e = Expense("lunch", 120, "food")
        call = "Expense('rent', 18000)"
        plain = Expense("rent", 18000)
        call = "Expense('bus', 40.5, category='travel')"
        bus = Expense("bus", 40.5, category="travel")
        missing = [a for a in ("name", "amount", "category") if not hasattr(e, a)]
        if missing:
            report("expense_class", False, f"An Expense needs the attributes name, amount and category; missing: "
                   f"{', '.join(missing)}. Store each one on self in __init__.")
            return
        if (e.name, e.amount, e.category) != ("lunch", 120, "food"):
            tip = ("The name comes first, then the amount: look at the order in the def line of __init__."
                   if (e.name, e.amount) == (120, "lunch") else
                   "Keep the amount as it comes in, as a number: only label() turns it into text." if isinstance(e.amount, str) and e.name == "lunch" else
                   "The category that came in is 'food': keep that one. The default is for calls that leave it out."
                   if e.category == "other" and (e.name, e.amount) == ("lunch", 120) else
                   "Each value belongs in the attribute with its own name.")
            report("expense_class", False, f"Expense('lunch', 120, 'food') stored name={e.name!r}, amount={e.amount!r}, "
                   f"category={e.category!r}. {tip}")
            return
        if plain.category != "other":
            report("expense_class", False, f"Expense('rent', 18000).category is {plain.category!r}. Without a category it "
                   "should be 'other': give the parameter a default in __init__.")
            return
        if not callable(getattr(e, "label", None)):
            tip = ("Yours is a text that __init__ keeps on the object, and a text cannot be called: write a def for it, inside the class."
                   if hasattr(e, "label") else
                   "Yours stands outside the class: indent its def line as far as the one of __init__."
                   if any(isinstance(n, ast.FunctionDef) and n.name == "label" for n in getattr(parsed("16-classes", "pocket.py"), "body", []))
                   else "")
            report("expense_class", False, f"An Expense needs a method label(self). {tip}".strip())
            return
        for obj, call, want in [(e, "Expense('lunch', 120, 'food').label()", "lunch: ₹120.00 (food)"),
                                (plain, "Expense('rent', 18000).label()", "rent: ₹18,000.00 (other)"),
                                (bus, "Expense('bus', 40.5, category='travel').label()", "bus: ₹40.50 (travel)")]:
            got = obj.label()
            if got != want:
                report("expense_class", False, f"Not yet: {call} gave {got!r}, but it should be {want!r}. {_label_tip(got, obj, Expense)}".strip(),
                       repr(want), repr(got))
                return
        report("expense_class", True)
    except CRASH as ex:
        traceback.print_exc()
        report("expense_class", False, f"{call} raised {python_says(ex)} {_class_tip(ex, Expense)}".strip())


def _label_tip(got, expense, Expense) -> str:
    """What is wrong with the text that label() gave for this expense."""
    if got is None:
        return none_tip(Expense.label)
    if not isinstance(got, str):
        return "label() gives back one text. An f-string can hold all the parts of it."
    if "{" in got:
        return "The curly braces are still there: with an f in front of the first quote, Python puts the values in their place."
    if expense.name not in got:
        return "The text has to be made of the expense's own values: self.name, self.amount and self.category."
    if "₹" not in got:
        return "The amount needs the rupee sign ₹ in front of it."
    if "18000" in got:
        return "Big amounts need the thousands separator, as in chapter 3."
    if not re.search(r"₹[\d,]+\.\d\d(?![\d.])", got):
        return "The amount needs exactly two decimals, as in chapter 3: .2f in the format writes them for every amount."
    if f"({expense.category})" not in got:
        return "The category stands at the end, in round brackets."
    return ""


def _values(expense) -> tuple:
    return tuple(getattr(expense, name, None) for name in ("name", "amount", "category"))


def _pocket(Pocket, Expense) -> None:
    call = "Pocket()"
    try:
        a, b, c, d = Pocket(), Pocket(), Pocket(), Pocket()
        methods = ("add", "total", "biggest")
        hidden = next((m for m in methods if m in getattr(a, "__dict__", {}) and callable(getattr(Pocket, m, None))), None)
        if hidden:
            report("pocket_class", False, f"__init__ stores a value as self.{hidden}, and that hides the method {hidden}(): on one object, a name "
                   "stands for one thing only. Give the value another name.")
            return
        lost = [m for m in methods if not callable(getattr(a, m, None))]
        if lost:
            report("pocket_class", False, f"A Pocket needs three methods: add(expense), total() and biggest(). Not there yet: {', '.join(lost)}.")
            return
        call = "total() on an empty Pocket"
        got = a.total()
        if got != 0:
            tip = none_tip(Pocket.total) if got is None else "Give back the sum itself, a number and no text." if isinstance(got, str) else ""
            report("pocket_class", False, f"{call} gave {got!r}, but with no expenses the sum is 0. {tip}".strip(), "0", repr(got))
            return
        call = "biggest() on an empty Pocket"
        got = a.biggest()
        if got is not None:
            report("pocket_class", False, f"{call} gave {got!r}. With no expenses there is no biggest one: give back None.",
                   "None", repr(got))
            return
        call = "add(expense)"
        lunch, auto, ticket = Expense("lunch", 120, "food"), Expense("auto", 300, "travel"), Expense("ticket", -20, "fun")
        for pocket, expense in [(a, lunch), (a, Expense("bus", 30)), (c, Expense("bus", 30)), (c, auto), (c, Expense("movie", 90)),
                                (d, Expense("shoes", -900, "shopping")), (d, ticket)]:
            pocket.add(expense)
        if b.total() != 0:
            tip = ("The list in the def line of __init__ is made only once, and every pocket gets that same one (the trap of chapter 13). Make a "
                   "new list inside __init__." if any(isinstance(x, list) for x in getattr(Pocket.__init__, "__defaults__", None) or ()) else
                   "Make the list in __init__ (self.expenses = []): then every pocket gets a new one. In the class body, or above the class, "
                   "it is made only once.")
            report("pocket_class", False, f"Two pockets share their expenses: adding to one changed the other. {tip}")
            return
        for pocket, inside, total, biggest in [(a, "lunch (120) and bus (30)", 150, lunch),
                                               (c, "bus (30), auto (300) and movie (90)", 420, auto),
                                               (d, "two refunds, shoes (-900) and ticket (-20)", -920, ticket)]:
            call = f"total() with {inside}"
            got = pocket.total()
            if got != total:
                tip = (none_tip(Pocket.total) if got is None else early_return(Pocket.total) or
                       ("That is how many expenses there are. total adds up their amounts." if got == 2 else
                        "Only the last expense is left. add has to put it into the list beside the others: append does that." if got == 30 else ""))
                report("pocket_class", False, f"{call} gave {got!r}, but it should be {total}. {tip}".strip(), repr(total), repr(got))
                return
            call = f"biggest() with {inside}"
            got = pocket.biggest()
            if got is not biggest and _values(got) != _values(biggest):  # a pocket may keep a copy of each expense
                name = getattr(got, "name", got)
                tip = (none_tip(Pocket.biggest) if got is None and pocket is not d else
                       "That is only a part of it. With the whole object, the caller can read its name, its amount and its category."
                       if isinstance(got, (str, int, float)) else
                       "abs takes the minus signs away. With them, -900 is the smaller number and -20 the larger one." if called(Pocket.biggest, "abs") else
                       "A search that starts at 0 finds nothing above it here: start with the first expense, or let max do the work." if pocket is d else
                       "That is the smallest one. In a sorted list, the largest stands at the end."
                       if name == "bus" and (called(Pocket.biggest, "sorted") or called(Pocket.biggest, "sort")) else
                       "That is the smallest one." if name == "bus" and pocket is a else
                       "That is the first one that came in." if name == "bus" else
                       "That is the last name in the alphabet. The key has to give back the amount." if name == "movie" else "")
                report("pocket_class", False, f"{call} gave {name!r}. It should give back the Expense object with the largest amount, "
                       f"here {biggest.name}. {tip}".strip())
                return
            call = f"total() after biggest(), with {inside},"
            if pocket.total() != total:
                report("pocket_class", False, f"{call} is {pocket.total()!r} and no longer {total}: biggest() took an expense out of the pocket. "
                       "It should only look for the largest one, and leave the list as it is.", repr(total), repr(pocket.total()))
                return
        report("pocket_class", True)
    except CRASH as ex:
        traceback.print_exc()
        tip = _class_tip(ex, Pocket)
        if isinstance(ex, (ValueError, IndexError)) and "empty" in call:
            tip = "It should give back None: check for an empty list first."
        report("pocket_class", False, f"{call} raised {python_says(ex)} {tip}".strip())


# ---------- chapter 17: modules ----------

def _money(folder: str) -> str:
    """What is wrong with money.py, or an empty text."""
    mod, err = load(folder, "money")
    if mod is None:
        near = [f for f in sorted(os.listdir(os.path.join(W, folder))) if f.lower().startswith("mon") and f != "month_facts.py"]
        why = (" There is a money.py outside of that folder: move it in." if os.path.isfile(os.path.join(W, "money.py")) else
               f" You have a file called {near[0]}: the name has to be exactly money.py." if near else "")
        return err.replace("Could not find", "Create") + why if "Could not find" in err else err
    missing = [name for name in ("format_price", "to_paise") if not callable(getattr(mod, name, None))]
    if missing:
        return ("money.py needs two functions: format_price(amount) and to_paise(amount)."
                + (f" {missing[0]} is still missing there." if len(missing) == 1 else ""))
    for name, amount, want in [("format_price", 1250, "₹1,250.00"), ("to_paise", 45.5, 4550), ("to_paise", 0.1 + 0.2, 30),
                               ("to_paise", 0.29, 29), ("to_paise", 4.35, 435)]:
        call = f"{name}({'0.1 + 0.2' if want == 30 else amount})"
        try:
            got = getattr(mod, name)(amount)
        except CRASH as ex:
            traceback.print_exc()
            return f"In money.py, {call} raised {python_says(ex)}"
        if got == want and type(got) is type(want):
            continue
        msg = f"In money.py, {call} gave {got!r}, but it should be {want!r}."
        if got is None:
            return f"{msg} {none_tip(getattr(mod, name))}"
        if name == "format_price":
            return f"{msg} Move the function over from tracker.py just as it was there."
        if text_tip(got, want):
            return f"{msg} {text_tip(got, want)}"
        if name == "to_paise" and got == want:
            return f"{msg} The number is right, but paise are whole: round with no second number gives an int."
        if name == "to_paise" and got == want - 1:
            return f"{msg} {amount} * 100 is {amount * 100}, and int() cuts that down to {got}; round() goes to the nearest whole number."
        if name == "to_paise":
            return f"{msg} Multiply by 100, then round to a whole number."
        return msg
    return ""


def _import_tip(said: str, tree) -> str:
    """What to do when tracker.py stops at one of the names that it should get from money.py. said: the last line of the error."""
    if "partially initialized module" in said:
        return ("money.py and tracker.py import from each other, so each of them waits for the other one. format_price has to stand in money.py "
                "itself, and money.py needs nothing from tracker.py.")
    if re.search(r"name '(to_paise|format_price)' is not defined", said) and tree and any(
            isinstance(n, ast.Import) and any(a.name == "money" for a in n.names) for n in ast.walk(tree)):
        return "With import money, the name of the module stands in front of every call: money and a dot."
    if "'money.py'" in said:
        return "An import names a module without its ending: import money."
    if "name 'money' is not defined" in said:
        return "After from money import ... the functions stand alone: format_price(amount). money.format_price(amount) goes with import money."
    if "name 'to_paise' is not defined" in said or "name 'format_price' is not defined" in said:
        return "Import that name from money too."
    return ""


def _tracker(folder: str) -> tuple[str, str, str]:
    """What is wrong with tracker.py: (message, expected, actual), or three empty texts."""
    if not os.path.isfile(os.path.join(W, folder, "tracker.py")):
        return f"Could not find {folder}/tracker.py in your workspace.", "", ""
    run = run_file(folder, "tracker.py")
    if run.returncode != 0:
        said = sentence(ended_with(run.stderr, "tracker.py").replace(W, "/workspace"))
        tip = _import_tip(said, parsed(folder, "tracker.py"))
        return f"money.py is right, but python3 tracker.py stopped with an error: {said} {tip}".strip(), "", ""
    tree = parsed(folder, "tracker.py")
    if function_node(tree, "format_price"):
        return ("tracker.py still defines its own format_price. Delete it and import the one from money instead, so that "
                "there is only one."), "", ""
    if not imports_from(tree, "money"):
        return "tracker.py does not import from money yet.", "", ""
    if not run.stdout.strip():
        return "tracker.py runs, and prints nothing any more. The list of amounts stays in it, and so does the loop with its print.", "", ""
    if not uses(tree, "money", "to_paise"):
        return ("tracker.py still works the paise out by itself. Import to_paise from money as well, and use it there."), "", ""
    if not uses(tree, "money", "format_price"):
        return "tracker.py does not use format_price from money yet.", "", ""
    want = ["₹120.00 = 12000 paise", "₹45.50 = 4550 paise", "₹1,250.00 = 125000 paise"]
    if lines(run.stdout) != want:
        alone = lines(subprocess.run([sys.executable, "-c", "import money"], cwd=os.path.join(W, folder), capture_output=True, text=True,
                                     timeout=10).stdout)
        why = (f"money.py prints something by itself, {alone[0]!r}: import runs the whole file. Leave only the functions in it. The list and "
               "the loop stay in tracker.py." if alone else "Refactoring keeps the output the same.")
        return f"tracker.py runs, but its output changed. {why}", "\n".join(want), run.stdout.strip() or "(nothing)"
    return "", "", ""


def modules() -> None:
    folder = "17-modules"
    msg, want, got = _money(folder), "", ""
    if not msg:
        msg, want, got = _tracker(folder)
    if msg:
        report("money_module", False, msg, want or None, got or None)
    else:
        report("money_module", True)

    mod, err = load(folder, "stats_tools")
    fn, e = get_func(mod, err, "median_spend")
    if fn is not None and not imports_from(parsed(folder, "stats_tools.py"), "statistics"):
        report("median_spend", False, "Let the standard library find the median: import statistics at the top of the file, "
               "and use its median function.")
        return
    run_cases("median_spend", fn, e, [
        (([120, 45, 900],), 120), (([1, 2, 3, 4],), 2.5), (([],), None), (([5],), 5), (([300, 100],), 200.0),
    ])


# ---------- chapter 18: testing ----------

def _pytest(test_file: str, module: str, module_text: str) -> subprocess.CompletedProcess:
    """Run the learner's test file against one version of the module, in a fresh folder."""
    d = tempfile.mkdtemp(prefix="t17-")
    with open(os.path.join(d, test_file), "w", encoding="utf-8") as f:
        f.write(open(os.path.join(W, "18-testing", test_file), encoding="utf-8").read())
    with open(os.path.join(d, f"{module}.py"), "w", encoding="utf-8") as f:
        f.write(module_text)
    try:
        return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test_file], cwd=d,
                              capture_output=True, text=True, timeout=10, env={**os.environ, "COLUMNS": "200"})
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([test_file], 124, "", "")


def _why_unread(error: str, test_file: str, module: str) -> str:
    """What to do about an error that keeps pytest from running a single test."""
    if "fixture" in error:
        return "pytest calls a test without any values, so the brackets of its def line stay empty. Write the value into the call inside the test."
    if "invalid character '₹'" in error:
        return "The expected answer is a text, so it stands in quotes."
    if "No module named" in error:
        return f"The module is called {module}, without an ending."
    if "SyntaxError" in error and re.search(r"assert [^#\n]*[^=!<>]=[^=]", open(os.path.join(W, "18-testing", test_file), encoding="utf-8").read()):
        return "== compares two things. One = alone stores a value, and an assert cannot do that."
    return ""


def _why_red(out: str, test_file: str, module: str) -> str:
    """The tests are red on the correct code. Why: does a test expect the wrong answer, or is the test file itself broken?"""
    says = [line.strip() for line in re.findall(r"^E\s+(\S.*)$", out, re.M)] or ["see the terminal for the reason"]
    name = re.search(r"^FAILED [^\n]*?::(\w+)", out, re.M)
    if not name:
        error = next((s for s in says if re.match(r"\w*(Error|Exception)\b", s)), says[-1])
        line = re.search(r"line (\d+)$", says[0])
        where = f" on line {line.group(1)}" if line else ""
        return (f"pytest could not read {test_file}, so not one test ran. The mistake is in the test file itself{where}: "
                f"{sentence(error)} {_why_unread(error, test_file, module)}").strip()
    if not re.match(r"(AssertionError|assert)\b", says[0]):
        missing = re.match(r"NameError: name '(\w+)' is not defined", says[0])
        tip = (f" It has to be brought in at the top of the file: from {module} import {missing.group(1)}." if missing and missing.group(1) in (
            "format_price", "to_paise", "over_budget") else " Python's own words True and False begin with a capital letter." if missing and
            missing.group(1) in ("true", "false") else "")
        return (f"{name.group(1)} stopped before it could compare anything: {sentence(says[0])} The mistake is in the test, not in "
                f"{module}.py.{tip}")
    if " is '" in says[0] or ' is "' in says[0]:
        return f"{name.group(1)} fails: {says[0]}. Compare text with ==; is asks whether both are the very same object."
    gave = next((re.match(r"\+\s+where (.+) = (\w+\(.*\))$", s) for s in says[1:] if s.startswith("+")), None)
    tip = f" {gave.group(2)} gives {gave.group(1)}, and that is right." if gave else " The code is right."
    more = (" In quotes, it is a text. The answer is the value itself, without quotes." if re.search(r"(False|True) (==|is) '", says[0]) else
            " A text is never equal to a number: the answer you expect needs its quotes." if re.search(r"assert '.*' == [\d.]+$", says[0]) else
            " What was spent stands first in the brackets, and the budget second." if module == "budget" else "")
    return f"{name.group(1)} fails on the correct {module}.py: {says[0]}.{tip} So this test expects the wrong answer.{more}"


MONEY_OK = 'def format_price(amount):\n    return f"₹{amount:,.2f}"\n\n\ndef to_paise(amount):\n    return round(amount * 100)\n'
MONEY_BUGS = {
    "the one that forgets the thousands separator": MONEY_OK.replace(":,.2f", ":.2f"),
    "the one that rounds to one decimal": MONEY_OK.replace(":,.2f", ":,.1f"),
}
BUDGET_OK = "def over_budget(spent, budget):\n    return spent > budget\n"
BUDGET_BUGS = {
    "the one that says exactly the budget is over": "def over_budget(spent, budget):\n    return spent >= budget\n",
    "the one that only notices when you are more than one rupee over":
        "def over_budget(spent, budget):\n    return spent > budget + 1\n",
}


WHERE_IT_SHOWS = {
    "the one that forgets the thousands separator": "It shows only from 1,000 on. So one test needs an amount that big, and the whole text behind ==.",
    "the one that rounds to one decimal": "It shows at the end of the text, in the second decimal. So compare the whole text, with ==.",
    "the one that says exactly the budget is over": "It shows only when both numbers are the same. So one test has to spend exactly the budget.",
    "the one that only notices when you are more than one rupee over": "It shows only when you are over by one rupee. So one test has to spend just "
                                                                       "that one rupee more.",
}


def _weak_assert(test, assert_, name: str) -> str:
    """Why this assert never fails, or an empty text. name: the function that the tests are about."""
    asked = assert_.test
    if isinstance(asked, ast.Tuple):
        return f"{test.name} has a pair in brackets behind assert, and a pair always counts as true. Compare the two with == or is."
    if isinstance(asked, ast.Call) and isinstance(assert_.msg, ast.Constant):
        return f"a comma behind assert compares nothing, it only adds a note. In {test.name}, write == or is between the two."
    if assert_.msg is not None and any(isinstance(x, (ast.Compare, ast.Call)) for x in ast.walk(assert_.msg)):
        return f"what stands behind the comma in {test.name} is only a note, and nobody checks it. Give it an assert of its own."
    if isinstance(asked, ast.BoolOp) and isinstance(asked.op, ast.Or):
        return f"or in {test.name} is content when one of the two sides is right. Give each of them an assert of its own."
    if isinstance(asked, ast.Constant):
        return f"{test.name} asserts {asked.value!r}, and that never changes. Assert what the function gives back."
    if getattr(asked, "id", getattr(asked, "attr", "")) == name:
        return f"{test.name} only asks whether there is a function. Call it, with its values in brackets."
    if isinstance(asked, ast.Compare) and ast.dump(asked.left) == ast.dump(asked.comparators[0]):
        return f"{test.name} compares the answer with itself. Behind == belongs the answer that you worked out by hand."
    if isinstance(asked, ast.Compare) and isinstance(asked.ops[0], ast.NotEq):
        return f"!= in {test.name} only says what the answer is not. Compare with the right answer, with ==."
    if isinstance(asked, ast.Call) and getattr(asked.func, "id", "") == "isinstance":
        return f"{test.name} asks only what type the answer has. Compare the answer itself, with ==."
    return ""


def _weak_test(tests: list, tree=None, name: str = "", few: bool = False) -> str:
    """Why a planted bug can slip through, or why pytest finds fewer tests than the file seems to have (few); an empty text for neither.
    tests: the test functions of the file, as pieces of its syntax tree. name: the function that they are about."""
    names = [n.name for n in tests]
    twice = next((x for x in names if names.count(x) > 1), "")
    if twice:
        return f"Two functions are called {twice}, and in Python the second replaces the first. Give each test a name of its own."
    tree = tree or ast.Module([], [])
    if few:
        left_out = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("test")
                    and any(isinstance(x, ast.Assert) for x in ast.walk(n))]
        inner = [(x.name, n.name) for n in tests for x in ast.walk(n) if x is not n and isinstance(x, ast.FunctionDef) and x.name.startswith("test")]
        if inner:
            return f"{inner[0][0]} stands inside {inner[0][1]}, so pytest does not see it. Its def belongs at the very start of a line."
        if left_out:
            return f"{left_out[0]} does not begin with test_, so pytest leaves it out."
        return "Give each result a function of its own: when one fails, its name tells you what broke." if tests else ""
    if function_node(tree, name):
        return (f"Your file has {an(name)} of its own, so the tests look at that one, and never at the one in the module. Take it out, and import the "
                "real one.")
    if not calls(tree, name) and not any(getattr(x, "id", getattr(x, "attr", "")) == name for x in ast.walk(tree)):
        return f"Not one of your tests calls {name}."
    for test in tests:
        asserts = [x for x in ast.walk(test) if isinstance(x, ast.Assert)]
        weak = next((w for x in asserts if (w := _weak_assert(test, x, name))), "")
        if any(isinstance(x, ast.Try) and x.handlers for x in ast.walk(test)):
            return f"One reason: the except in {test.name} catches the error of the assert, and then the test passes whatever the code does."
        if any(isinstance(x, ast.If) and any(isinstance(y, ast.Assert) for y in ast.walk(x)) for x in ast.walk(test)):
            return f"One reason: the assert in {test.name} stands inside an if, so it is left out just when the answer is wrong. Take the if away."
        if weak:
            return f"One reason: {weak}"
        if not asserts and any(isinstance(x, ast.Return) for x in ast.walk(test)):
            return f"One reason: return in {test.name} only hands the answer back, and nobody looks at it. assert is the word that checks."
        if not asserts and not any(isinstance(x, ast.With) or "assert" in getattr(x, "attr", "") for x in ast.walk(test)):
            return f"One reason: {test.name} has no assert, so it passes whatever the code does."
    return ""


def _own_tests(task: str, test_file: str, module: str, ok: str, bugs: dict, min_tests: int) -> None:
    path = os.path.join(W, "18-testing", test_file)
    if not os.path.isfile(path):
        report(task, False, f"Could not find 18-testing/{test_file}.")
        return
    good = _pytest(test_file, module, ok)
    out = good.stdout + good.stderr
    passed = re.search(r"(\d+) passed", out)
    if good.returncode == 5:
        report(task, False, f"pytest found no tests in {test_file}. Each test is a function whose name starts with test_.")
        return
    if good.returncode == 124:
        report(task, False, f"The tests in {test_file} never came to an end, so we stopped them after 10 seconds. Look for a loop that "
               "has no way out.")
        return
    if good.returncode != 0 or not passed:
        print(out.strip()[-1500:], flush=True)
        report(task, False, _why_red(out, test_file, module))
        return
    tree = parsed("18-testing", test_file) or ast.Module([], [])
    tests = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    name = {"money": "format_price", "budget": "over_budget"}[module]
    found = int(passed.group(1))
    if found < min_tests:
        report(task, False, f"Write at least {min_tests} test functions; pytest found {found}. "
               f"{_weak_test(tests, tree, name, few=True)}".strip())
        return
    for bug, text in bugs.items():
        if _pytest(test_file, module, text).returncode == 0:
            report(task, False, f"Your tests pass on the correct code, good. But they also pass on a broken version, "
                   f"{bug}, so they would not catch that bug. {_weak_test(tests, tree, name) or WHERE_IT_SHOWS[bug]}")
            return
    report(task, True, "ok" if found > 1 else "Both planted bugs are caught, and by one test function. With one function for each side of the "
           "boundary, the name of the test that fails would tell you at once which side broke.")


def testing() -> None:
    _own_tests("first_tests", "test_money.py", "money", MONEY_OK, MONEY_BUGS, 2)
    _own_tests("edge_tests", "test_budget.py", "budget", BUDGET_OK, BUDGET_BUGS, 1)


CHAPTERS = {
    "first-program": first_program,
    "02-numbers-and-text": numbers_and_text,
    "01-functions": functions,
    "03-decisions": decisions,
    "04-loops": loops,
    "finding-bugs": finding_bugs,
    "sorting-and-comprehensions": sorting_and_comprehensions,
    "counting-and-grouping": counting_and_grouping,
    "classes": classes,
    "modules-and-packages": modules,
    "testing": testing,
}

if __name__ == "__main__":
    stop_endless_loops()
    wanted = os.environ.get("LABBOX_CHAPTER", "")
    for chapter, check in CHAPTERS.items():
        if not wanted or wanted == chapter:
            check()

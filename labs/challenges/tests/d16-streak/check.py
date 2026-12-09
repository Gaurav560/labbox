"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'longest_streak', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('streak', "/check/workspace/d16-streak/streak.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('longest_streak([4, 2, 3, 3, 10, 11])', env)
    want = 3
    if got != want:
        return report(False, '`longest_streak([4, 2, 3, 3, 10, 11])` returned something else.', repr(want), repr(got))
    got = eval('longest_streak([])', env)
    want = 0
    if got != want:
        return report(False, '`longest_streak([])` returned something else.', repr(want), repr(got))
    got = eval('longest_streak([7])', env)
    want = 1
    if got != want:
        return report(False, '`longest_streak([7])` returned something else.', repr(want), repr(got))
    got = eval('longest_streak([1, 3, 5])', env)
    want = 1
    if got != want:
        return report(False, '`longest_streak([1, 3, 5])` returned something else.', repr(want), repr(got))
    got = eval('longest_streak([5, 4, 3, 2, 1])', env)
    want = 5
    if got != want:
        return report(False, '`longest_streak([5, 4, 3, 2, 1])` returned something else.', repr(want), repr(got))
    got = eval('longest_streak(list(range(1, 50001, 2)) + list(range(100000, 100500)))', env)
    want = 500
    if got != want:
        return report(False, '`longest_streak(list(range(1, 50001, 2)) + list(range(100000, 100500)))` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"streak.py raised {type(e).__name__}: {e}")

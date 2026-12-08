"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'two_items', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('budget', "/check/workspace/d20-two-prices/budget.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('two_items([50, 120, 80, 30], 200)', env)
    want = (1, 2)
    if got != want:
        return report(False, '`two_items([50, 120, 80, 30], 200)` returned something else.', repr(want), repr(got))
    got = eval('two_items([100, 100], 200)', env)
    want = (0, 1)
    if got != want:
        return report(False, '`two_items([100, 100], 200)` returned something else.', repr(want), repr(got))
    got = eval('two_items([100], 200)', env)
    want = None
    if got != want:
        return report(False, '`two_items([100], 200)` returned something else.', repr(want), repr(got))
    got = eval('two_items([], 10)', env)
    want = None
    if got != want:
        return report(False, '`two_items([], 10)` returned something else.', repr(want), repr(got))
    got = eval('two_items([10, 20, 30, 40], 70)', env)
    want = (2, 3)
    if got != want:
        return report(False, '`two_items([10, 20, 30, 40], 70)` returned something else.', repr(want), repr(got))
    got = eval('two_items([5, 5, 5], 10)', env)
    want = (0, 1)
    if got != want:
        return report(False, '`two_items([5, 5, 5], 10)` returned something else.', repr(want), repr(got))
    got = eval('two_items(list(range(1, 20001)), 39999)', env)
    want = (19998, 19999)
    if got != want:
        return report(False, '`two_items(list(range(1, 20001)), 39999)` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"budget.py raised {type(e).__name__}: {e}")

"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'missing_token', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('tokens', "/check/workspace/d15-missing-token/tokens.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('missing_token([5, 1, 4, 2])', env)
    want = 3
    if got != want:
        return report(False, '`missing_token([5, 1, 4, 2])` returned something else.', repr(want), repr(got))
    got = eval('missing_token([])', env)
    want = 1
    if got != want:
        return report(False, '`missing_token([])` returned something else.', repr(want), repr(got))
    got = eval('missing_token([1])', env)
    want = 2
    if got != want:
        return report(False, '`missing_token([1])` returned something else.', repr(want), repr(got))
    got = eval('missing_token([2])', env)
    want = 1
    if got != want:
        return report(False, '`missing_token([2])` returned something else.', repr(want), repr(got))
    got = eval('missing_token(list(range(2, 10001)))', env)
    want = 1
    if got != want:
        return report(False, '`missing_token(list(range(2, 10001)))` returned something else.', repr(want), repr(got))
    got = eval('missing_token([1, 2, 3, 4, 5, 6, 8])', env)
    want = 7
    if got != want:
        return report(False, '`missing_token([1, 2, 3, 4, 5, 6, 8])` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"tokens.py raised {type(e).__name__}: {e}")

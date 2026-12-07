"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'runner_up', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('scores', "/check/workspace/d04-second-best/scores.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('runner_up([70, 90, 90])', env)
    want = 70
    if got != want:
        return report(False, '`runner_up([70, 90, 90])` returned something else.', repr(want), repr(got))
    got = eval('runner_up([5])', env)
    want = None
    if got != want:
        return report(False, '`runner_up([5])` returned something else.', repr(want), repr(got))
    got = eval('runner_up([])', env)
    want = None
    if got != want:
        return report(False, '`runner_up([])` returned something else.', repr(want), repr(got))
    got = eval('runner_up([4, 4, 4])', env)
    want = None
    if got != want:
        return report(False, '`runner_up([4, 4, 4])` returned something else.', repr(want), repr(got))
    got = eval('runner_up([1, 9, 3, 9, 7])', env)
    want = 7
    if got != want:
        return report(False, '`runner_up([1, 9, 3, 9, 7])` returned something else.', repr(want), repr(got))
    got = eval('runner_up([-2, -5])', env)
    want = -5
    if got != want:
        return report(False, '`runner_up([-2, -5])` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"scores.py raised {type(e).__name__}: {e}")

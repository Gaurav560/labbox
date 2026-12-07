"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'merge', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('hours', "/check/workspace/d09-merge-ranges/hours.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('merge([(9, 11), (10, 12), (14, 15)])', env)
    want = [(9, 12), (14, 15)]
    if got != want:
        return report(False, '`merge([(9, 11), (10, 12), (14, 15)])` returned something else.', repr(want), repr(got))
    got = eval('merge([(1, 3), (3, 5)])', env)
    want = [(1, 5)]
    if got != want:
        return report(False, '`merge([(1, 3), (3, 5)])` returned something else.', repr(want), repr(got))
    got = eval('merge([])', env)
    want = []
    if got != want:
        return report(False, '`merge([])` returned something else.', repr(want), repr(got))
    got = eval('merge([(5, 6), (1, 2)])', env)
    want = [(1, 2), (5, 6)]
    if got != want:
        return report(False, '`merge([(5, 6), (1, 2)])` returned something else.', repr(want), repr(got))
    got = eval('merge([(1, 10), (2, 3)])', env)
    want = [(1, 10)]
    if got != want:
        return report(False, '`merge([(1, 10), (2, 3)])` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"hours.py raised {type(e).__name__}: {e}")

"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'rotate', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('rota', "/check/workspace/d08-rotate/rota.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('rotate(["a", "b", "c", "d", "e"], 1)', env)
    want = ["e", "a", "b", "c", "d"]
    if got != want:
        return report(False, '`rotate(["a", "b", "c", "d", "e"], 1)` returned something else.', repr(want), repr(got))
    got = eval('rotate(["a", "b", "c"], 4)', env)
    want = ["c", "a", "b"]
    if got != want:
        return report(False, '`rotate(["a", "b", "c"], 4)` returned something else.', repr(want), repr(got))
    got = eval('rotate([], 3)', env)
    want = []
    if got != want:
        return report(False, '`rotate([], 3)` returned something else.', repr(want), repr(got))
    got = eval('rotate([1, 2, 3], 0)', env)
    want = [1, 2, 3]
    if got != want:
        return report(False, '`rotate([1, 2, 3], 0)` returned something else.', repr(want), repr(got))
    got = eval('rotate([1, 2, 3], 3)', env)
    want = [1, 2, 3]
    if got != want:
        return report(False, '`rotate([1, 2, 3], 3)` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"rota.py raised {type(e).__name__}: {e}")

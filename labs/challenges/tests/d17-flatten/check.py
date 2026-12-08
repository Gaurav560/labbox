"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'flatten', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('flatten', "/check/workspace/d17-flatten/flatten.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('flatten(["A", ["B", ["C"]], []])', env)
    want = ["A", "B", "C"]
    if got != want:
        return report(False, '`flatten(["A", ["B", ["C"]], []])` returned something else.', repr(want), repr(got))
    got = eval('flatten([])', env)
    want = []
    if got != want:
        return report(False, '`flatten([])` returned something else.', repr(want), repr(got))
    got = eval('flatten([[[[1]]], 2])', env)
    want = [1, 2]
    if got != want:
        return report(False, '`flatten([[[[1]]], 2])` returned something else.', repr(want), repr(got))
    got = eval('flatten(["AB", ["CD"]])', env)
    want = ["AB", "CD"]
    if got != want:
        return report(False, '`flatten(["AB", ["CD"]])` returned something else.', repr(want), repr(got))
    got = eval('flatten([1, [2, 3], [4, [5, [6]]]])', env)
    want = [1, 2, 3, 4, 5, 6]
    if got != want:
        return report(False, '`flatten([1, [2, 3], [4, [5, [6]]]])` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"flatten.py raised {type(e).__name__}: {e}")

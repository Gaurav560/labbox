"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'chunks', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('rows', "/check/workspace/d05-chunks/rows.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('chunks([1, 2, 3, 4, 5], 2)', env)
    want = [[1, 2], [3, 4], [5]]
    if got != want:
        return report(False, '`chunks([1, 2, 3, 4, 5], 2)` returned something else.', repr(want), repr(got))
    got = eval('chunks([], 3)', env)
    want = []
    if got != want:
        return report(False, '`chunks([], 3)` returned something else.', repr(want), repr(got))
    got = eval('chunks([1, 2], 5)', env)
    want = [[1, 2]]
    if got != want:
        return report(False, '`chunks([1, 2], 5)` returned something else.', repr(want), repr(got))
    got = eval("chunks(list('abcdef'), 3)", env)
    want = [['a', 'b', 'c'], ['d', 'e', 'f']]
    if got != want:
        return report(False, "`chunks(list('abcdef'), 3)` returned something else.", repr(want), repr(got))
    try:
        eval('chunks([1], 0)', env)
        return report(False, '`chunks([1], 0)` should raise ValueError.')
    except ValueError:
        pass
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"rows.py raised {type(e).__name__}: {e}")

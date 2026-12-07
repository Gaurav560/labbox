"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'balanced', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('brackets', "/check/workspace/d02-balanced/brackets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('balanced("{a: [1, (2)]}")', env)
    want = True
    if got != want:
        return report(False, '`balanced("{a: [1, (2)]}")` returned something else.', repr(want), repr(got))
    got = eval('balanced("([)]")', env)
    want = False
    if got != want:
        return report(False, '`balanced("([)]")` returned something else.', repr(want), repr(got))
    got = eval('balanced("")', env)
    want = True
    if got != want:
        return report(False, '`balanced("")` returned something else.', repr(want), repr(got))
    got = eval('balanced("(((")', env)
    want = False
    if got != want:
        return report(False, '`balanced("(((")` returned something else.', repr(want), repr(got))
    got = eval('balanced("}")', env)
    want = False
    if got != want:
        return report(False, '`balanced("}")` returned something else.', repr(want), repr(got))
    got = eval('balanced("f(x[0]) {}")', env)
    want = True
    if got != want:
        return report(False, '`balanced("f(x[0]) {}")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"brackets.py raised {type(e).__name__}: {e}")

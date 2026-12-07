"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'squeeze', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('squeeze', "/check/workspace/d01-run-length/squeeze.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('squeeze("AAAABBBCCD")', env)
    want = "A4B3C2D1"
    if got != want:
        return report(False, '`squeeze("AAAABBBCCD")` returned something else.', repr(want), repr(got))
    got = eval('squeeze("")', env)
    want = ""
    if got != want:
        return report(False, '`squeeze("")` returned something else.', repr(want), repr(got))
    got = eval('squeeze("x")', env)
    want = "x1"
    if got != want:
        return report(False, '`squeeze("x")` returned something else.', repr(want), repr(got))
    got = eval('squeeze("ababa")', env)
    want = "a1b1a1b1a1"
    if got != want:
        return report(False, '`squeeze("ababa")` returned something else.', repr(want), repr(got))
    got = eval('squeeze("9999900")', env)
    want = "9502"
    if got != want:
        return report(False, '`squeeze("9999900")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"squeeze.py raised {type(e).__name__}: {e}")

"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'valid_pin', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('pin', "/check/workspace/d07-pin-code/pin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('valid_pin("560001")', env)
    want = True
    if got != want:
        return report(False, '`valid_pin("560001")` returned something else.', repr(want), repr(got))
    got = eval('valid_pin(" 110001 ")', env)
    want = True
    if got != want:
        return report(False, '`valid_pin(" 110001 ")` returned something else.', repr(want), repr(got))
    got = eval('valid_pin("012345")', env)
    want = False
    if got != want:
        return report(False, '`valid_pin("012345")` returned something else.', repr(want), repr(got))
    got = eval('valid_pin("56 0001")', env)
    want = False
    if got != want:
        return report(False, '`valid_pin("56 0001")` returned something else.', repr(want), repr(got))
    got = eval('valid_pin("56000")', env)
    want = False
    if got != want:
        return report(False, '`valid_pin("56000")` returned something else.', repr(want), repr(got))
    got = eval('valid_pin("5600011")', env)
    want = False
    if got != want:
        return report(False, '`valid_pin("5600011")` returned something else.', repr(want), repr(got))
    got = eval('valid_pin("56000a")', env)
    want = False
    if got != want:
        return report(False, '`valid_pin("56000a")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"pin.py raised {type(e).__name__}: {e}")

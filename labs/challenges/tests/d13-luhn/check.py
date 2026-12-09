"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'luhn_ok', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('luhn', "/check/workspace/d13-luhn/luhn.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('luhn_ok("490154203237518")', env)
    want = True
    if got != want:
        return report(False, '`luhn_ok("490154203237518")` returned something else.', repr(want), repr(got))
    got = eval('luhn_ok("4111 1111 1111 1111")', env)
    want = True
    if got != want:
        return report(False, '`luhn_ok("4111 1111 1111 1111")` returned something else.', repr(want), repr(got))
    got = eval('luhn_ok("490154203237519")', env)
    want = False
    if got != want:
        return report(False, '`luhn_ok("490154203237519")` returned something else.', repr(want), repr(got))
    got = eval('luhn_ok("79927398713")', env)
    want = True
    if got != want:
        return report(False, '`luhn_ok("79927398713")` returned something else.', repr(want), repr(got))
    got = eval('luhn_ok("7992739871a")', env)
    want = False
    if got != want:
        return report(False, '`luhn_ok("7992739871a")` returned something else.', repr(want), repr(got))
    got = eval('luhn_ok("0")', env)
    want = False
    if got != want:
        return report(False, '`luhn_ok("0")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"luhn.py raised {type(e).__name__}: {e}")

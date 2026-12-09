"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'wrap', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('wrap', "/check/workspace/d18-sms-wrap/wrap.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('wrap("Platform 4 changed", 10)', env)
    want = ["Platform 4", "changed"]
    if got != want:
        return report(False, '`wrap("Platform 4 changed", 10)` returned something else.', repr(want), repr(got))
    got = eval('wrap("", 10)', env)
    want = []
    if got != want:
        return report(False, '`wrap("", 10)` returned something else.', repr(want), repr(got))
    got = eval('wrap("Train 12627 is running late by 20 minutes", 16)', env)
    want = ["Train 12627 is", "running late by", "20 minutes"]
    if got != want:
        return report(False, '`wrap("Train 12627 is running late by 20 minutes", 16)` returned something else.', repr(want), repr(got))
    got = eval('wrap("Thiruvananthapuram next", 8)', env)
    want = ["Thiruvananthapuram", "next"]
    if got != want:
        return report(False, '`wrap("Thiruvananthapuram next", 8)` returned something else.', repr(want), repr(got))
    got = eval('wrap("a  b   c", 3)', env)
    want = ["a b", "c"]
    if got != want:
        return report(False, '`wrap("a  b   c", 3)` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"wrap.py raised {type(e).__name__}: {e}")

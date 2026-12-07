"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'top_words', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('words', "/check/workspace/d06-top-words/words.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('top_words("Refund refund delay app delay refund", 2)', env)
    want = ["refund", "delay"]
    if got != want:
        return report(False, '`top_words("Refund refund delay app delay refund", 2)` returned something else.', repr(want), repr(got))
    got = eval('top_words("b a c", 2)', env)
    want = ["a", "b"]
    if got != want:
        return report(False, '`top_words("b a c", 2)` returned something else.', repr(want), repr(got))
    got = eval('top_words("", 3)', env)
    want = []
    if got != want:
        return report(False, '`top_words("", 3)` returned something else.', repr(want), repr(got))
    got = eval('top_words("Login login LOGIN otp", 1)', env)
    want = ["login"]
    if got != want:
        return report(False, '`top_words("Login login LOGIN otp", 1)` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"words.py raised {type(e).__name__}: {e}")

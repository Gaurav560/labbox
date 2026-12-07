"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'to_roman', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('roman', "/check/workspace/d03-roman/roman.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('to_roman(1994)', env)
    want = "MCMXCIV"
    if got != want:
        return report(False, '`to_roman(1994)` returned something else.', repr(want), repr(got))
    got = eval('to_roman(4)', env)
    want = "IV"
    if got != want:
        return report(False, '`to_roman(4)` returned something else.', repr(want), repr(got))
    got = eval('to_roman(3999)', env)
    want = "MMMCMXCIX"
    if got != want:
        return report(False, '`to_roman(3999)` returned something else.', repr(want), repr(got))
    got = eval('to_roman(58)', env)
    want = "LVIII"
    if got != want:
        return report(False, '`to_roman(58)` returned something else.', repr(want), repr(got))
    got = eval('to_roman(1)', env)
    want = "I"
    if got != want:
        return report(False, '`to_roman(1)` returned something else.', repr(want), repr(got))
    try:
        eval('to_roman(0)', env)
        return report(False, '`to_roman(0)` should raise ValueError.')
    except ValueError:
        pass
    try:
        eval('to_roman(4000)', env)
        return report(False, '`to_roman(4000)` should raise ValueError.')
    except ValueError:
        pass
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"roman.py raised {type(e).__name__}: {e}")

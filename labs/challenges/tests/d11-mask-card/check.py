"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'mask_card', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('mask', "/check/workspace/d11-mask-card/mask.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('mask_card("4111-1111-1111-1234")', env)
    want = "************1234"
    if got != want:
        return report(False, '`mask_card("4111-1111-1111-1234")` returned something else.', repr(want), repr(got))
    got = eval('mask_card("5500 0000 0000 0004")', env)
    want = "************0004"
    if got != want:
        return report(False, '`mask_card("5500 0000 0000 0004")` returned something else.', repr(want), repr(got))
    got = eval('mask_card("1234")', env)
    want = "1234"
    if got != want:
        return report(False, '`mask_card("1234")` returned something else.', repr(want), repr(got))
    got = eval('mask_card("12")', env)
    want = "12"
    if got != want:
        return report(False, '`mask_card("12")` returned something else.', repr(want), repr(got))
    got = eval('mask_card("378282246310005")', env)
    want = "***********0005"
    if got != want:
        return report(False, '`mask_card("378282246310005")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"mask.py raised {type(e).__name__}: {e}")

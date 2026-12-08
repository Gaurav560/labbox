"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'to_camel', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('names', "/check/workspace/d14-camel/names.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('to_camel("parcel_tracking_id")', env)
    want = "parcelTrackingId"
    if got != want:
        return report(False, '`to_camel("parcel_tracking_id")` returned something else.', repr(want), repr(got))
    got = eval('to_camel("id")', env)
    want = "id"
    if got != want:
        return report(False, '`to_camel("id")` returned something else.', repr(want), repr(got))
    got = eval('to_camel("__parcel__id")', env)
    want = "parcelId"
    if got != want:
        return report(False, '`to_camel("__parcel__id")` returned something else.', repr(want), repr(got))
    got = eval('to_camel("Delivery_Date")', env)
    want = "deliveryDate"
    if got != want:
        return report(False, '`to_camel("Delivery_Date")` returned something else.', repr(want), repr(got))
    got = eval('to_camel("")', env)
    want = ""
    if got != want:
        return report(False, '`to_camel("")` returned something else.', repr(want), repr(got))
    got = eval('to_camel("a_b_c")', env)
    want = "aBC"
    if got != want:
        return report(False, '`to_camel("a_b_c")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"names.py raised {type(e).__name__}: {e}")

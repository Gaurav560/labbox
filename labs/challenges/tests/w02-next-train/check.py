"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'next_departure', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('trains', "/check/workspace/w02-next-train/trains.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('next_departure(["06:45", "09:10", "18:30"], "08:00")', env)
    want = "09:10"
    if got != want:
        return report(False, '`next_departure(["06:45", "09:10", "18:30"], "08:00")` returned something else.', repr(want), repr(got))
    got = eval('next_departure(["06:45", "09:10", "18:30"], "09:10")', env)
    want = "09:10"
    if got != want:
        return report(False, '`next_departure(["06:45", "09:10", "18:30"], "09:10")` returned something else.', repr(want), repr(got))
    got = eval('next_departure(["18:30", "06:45"], "23:50")', env)
    want = "06:45"
    if got != want:
        return report(False, '`next_departure(["18:30", "06:45"], "23:50")` returned something else.', repr(want), repr(got))
    got = eval('next_departure([], "10:00")', env)
    want = None
    if got != want:
        return report(False, '`next_departure([], "10:00")` returned something else.', repr(want), repr(got))
    got = eval('next_departure(["13:05", "07:30", "21:00"], "13:06")', env)
    want = "21:00"
    if got != want:
        return report(False, '`next_departure(["13:05", "07:30", "21:00"], "13:06")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"trains.py raised {type(e).__name__}: {e}")

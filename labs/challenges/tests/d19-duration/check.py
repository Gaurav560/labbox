"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'human_time', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('duration', "/check/workspace/d19-duration/duration.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('human_time(3725)', env)
    want = "1h 2m 5s"
    if got != want:
        return report(False, '`human_time(3725)` returned something else.', repr(want), repr(got))
    got = eval('human_time(59)', env)
    want = "59s"
    if got != want:
        return report(False, '`human_time(59)` returned something else.', repr(want), repr(got))
    got = eval('human_time(3600)', env)
    want = "1h"
    if got != want:
        return report(False, '`human_time(3600)` returned something else.', repr(want), repr(got))
    got = eval('human_time(0)', env)
    want = "0s"
    if got != want:
        return report(False, '`human_time(0)` returned something else.', repr(want), repr(got))
    got = eval('human_time(120)', env)
    want = "2m"
    if got != want:
        return report(False, '`human_time(120)` returned something else.', repr(want), repr(got))
    got = eval('human_time(3605)', env)
    want = "1h 5s"
    if got != want:
        return report(False, '`human_time(3605)` returned something else.', repr(want), repr(got))
    got = eval('human_time(90000)', env)
    want = "25h"
    if got != want:
        return report(False, '`human_time(90000)` returned something else.', repr(want), repr(got))
    try:
        eval('human_time(-1)', env)
        return report(False, '`human_time(-1)` should raise ValueError.')
    except ValueError:
        pass
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"duration.py raised {type(e).__name__}: {e}")

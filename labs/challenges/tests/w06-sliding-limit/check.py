"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'sliding_limit', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('limiter', "/check/workspace/w06-sliding-limit/limiter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    local = dict(env)
    exec('s = SlidingLimiter(2, 10)', local)
    got = eval("[s.allow('98', t) for t in (0, 1, 2, 10, 11)]", local)
    want = [True, True, False, True, True]
    if got != want:
        return report(False, "After `s = SlidingLimiter(2, 10); [s.allow('98', t) for t in (0, 1, 2, 10, 11)]` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec('s = SlidingLimiter(1, 60)', local)
    got = eval("(s.allow('a', 0), s.allow('b', 0), s.allow('a', 30), s.allow('a', 60))", local)
    want = (True, True, False, True)
    if got != want:
        return report(False, "After `s = SlidingLimiter(1, 60); (s.allow('a', 0), s.allow('b', 0), s.allow('a', 30), s.allow('a', 60))` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec('s = SlidingLimiter(3, 5)', local)
    got = eval("[s.allow('k', t) for t in (0, 0, 0, 0, 4.9, 5)]", local)
    want = [True, True, True, False, False, True]
    if got != want:
        return report(False, "After `s = SlidingLimiter(3, 5); [s.allow('k', t) for t in (0, 0, 0, 0, 4.9, 5)]` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec("s = SlidingLimiter(2, 10)\ns.allow('x', 0)\ns.allow('x', 9)\ns.allow('x', 9.5)", local)
    got = eval("s.allow('x', 10)", local)
    want = True
    if got != want:
        return report(False, "After `s = SlidingLimiter(2, 10); s.allow('x', 0); s.allow('x', 9); s.allow('x', 9.5); s.allow('x', 10)` the result is not right.", repr(want), repr(got))
    try:
        exec('SlidingLimiter(0, 10)', dict(env))
        return report(False, '`SlidingLimiter(0, 10)` should raise ValueError.')
    except ValueError:
        pass
    try:
        exec('SlidingLimiter(5, 0)', dict(env))
        return report(False, '`SlidingLimiter(5, 0)` should raise ValueError.')
    except ValueError:
        pass
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"limiter.py raised {type(e).__name__}: {e}")

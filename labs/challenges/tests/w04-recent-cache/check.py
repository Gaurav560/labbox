"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'recent_cache', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('cache', "/check/workspace/w04-recent-cache/cache.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    local = dict(env)
    exec("c = RecentCache(2)\nc.put('a', 1)\nc.put('b', 2)\nc.get('a')\nc.put('c', 3)", local)
    got = eval("(c.get('b'), c.get('a'), c.get('c'))", local)
    want = (None, 1, 3)
    if got != want:
        return report(False, "After `c = RecentCache(2); c.put('a', 1); c.put('b', 2); c.get('a'); c.put('c', 3); (c.get('b'), c.get('a'), c.get('c'))` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec("c = RecentCache(1)\nc.put('x', 1)\nc.put('x', 2)", local)
    got = eval("(len(c), c.get('x'))", local)
    want = (1, 2)
    if got != want:
        return report(False, "After `c = RecentCache(1); c.put('x', 1); c.put('x', 2); (len(c), c.get('x'))` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec('c = RecentCache(3)', local)
    got = eval("c.get('missing')", local)
    want = None
    if got != want:
        return report(False, "After `c = RecentCache(3); c.get('missing')` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec("c = RecentCache(2)\nc.put('a', 1)\nc.put('b', 2)\nc.put('a', 9)\nc.put('c', 3)", local)
    got = eval("(c.get('a'), c.get('b'))", local)
    want = (9, None)
    if got != want:
        return report(False, "After `c = RecentCache(2); c.put('a', 1); c.put('b', 2); c.put('a', 9); c.put('c', 3); (c.get('a'), c.get('b'))` the result is not right.", repr(want), repr(got))
    try:
        exec('RecentCache(0)', dict(env))
        return report(False, '`RecentCache(0)` should raise ValueError.')
    except ValueError:
        pass
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"cache.py raised {type(e).__name__}: {e}")

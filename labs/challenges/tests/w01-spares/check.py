"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'spare_parts', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('store', "/check/workspace/w01-spares/store.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    local = dict(env)
    exec("s = Store()\ns.add('fuse', 10)\ns.take('fuse', 4)", local)
    got = eval("s.count('fuse')", local)
    want = 6
    if got != want:
        return report(False, "After `s = Store(); s.add('fuse', 10); s.take('fuse', 4); s.count('fuse')` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec('s = Store()', local)
    got = eval("s.count('wiper')", local)
    want = 0
    if got != want:
        return report(False, "After `s = Store(); s.count('wiper')` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec("s = Store()\ns.add('pad', 2)\ns.add('wiper', 9)\ns.add('fuse', 1)", local)
    got = eval('s.reorder(3)', local)
    want = ['fuse', 'pad']
    if got != want:
        return report(False, "After `s = Store(); s.add('pad', 2); s.add('wiper', 9); s.add('fuse', 1); s.reorder(3)` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec("s = Store(); s.add('pad', 2)\ntry:\n    s.take('pad', 5)\nexcept ValueError:\n    pass", local)
    got = eval("s.count('pad')", local)
    want = 2
    if got != want:
        return report(False, "After `s = Store(); s.add('pad', 2) / try: /     s.take('pad', 5) / except ValueError: /     pass / s.count('pad')` the result is not right.", repr(want), repr(got))
    try:
        exec("s = Store(); s.add('pad', 0)", dict(env))
        return report(False, "`s = Store(); s.add('pad', 0)` should raise ValueError.")
    except ValueError:
        pass
    try:
        exec("s = Store(); s.take('pad', 1)", dict(env))
        return report(False, "`s = Store(); s.take('pad', 1)` should raise ValueError.")
    except ValueError:
        pass
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"store.py raised {type(e).__name__}: {e}")

"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'token_counter', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('counter', "/check/workspace/w05-token-counter/counter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    local = dict(env)
    exec("t = TokenCounter()\na = t.issue('Ravi')\nb = t.issue('Kamala', priority=True)\nc = t.issue('Sunil')", local)
    got = eval('(a, b, c, t.waiting())', local)
    want = (1, 2, 3, 3)
    if got != want:
        return report(False, "After `t = TokenCounter(); a = t.issue('Ravi'); b = t.issue('Kamala', priority=True); c = t.issue('Sunil'); (a, b, c, t.waiting())` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec("t = TokenCounter()\nt.issue('Ravi')\nt.issue('Kamala', True)\nt.issue('Sunil')\nt.issue('Gopal', True)", local)
    got = eval('[t.call() for _ in range(5)]', local)
    want = [(2, 'Kamala'), (4, 'Gopal'), (1, 'Ravi'), (3, 'Sunil'), None]
    if got != want:
        return report(False, "After `t = TokenCounter(); t.issue('Ravi'); t.issue('Kamala', True); t.issue('Sunil'); t.issue('Gopal', True); [t.call() for _ in range(5)]` the result is not right.", repr(want), repr(got))
    local = dict(env)
    exec('t = TokenCounter()', local)
    got = eval('t.call()', local)
    want = None
    if got != want:
        return report(False, 'After `t = TokenCounter(); t.call()` the result is not right.', repr(want), repr(got))
    local = dict(env)
    exec("t = TokenCounter()\nt.issue('A')\nt.call()\nt.issue('B', True)", local)
    got = eval("(t.call(), t.waiting(), t.issue('C'))", local)
    want = ((2, 'B'), 0, 3)
    if got != want:
        return report(False, "After `t = TokenCounter(); t.issue('A'); t.call(); t.issue('B', True); (t.call(), t.waiting(), t.issue('C'))` the result is not right.", repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"counter.py raised {type(e).__name__}: {e}")

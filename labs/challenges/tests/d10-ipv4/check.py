"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'valid_ipv4', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('ip', "/check/workspace/d10-ipv4/ip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('valid_ipv4("192.168.1.10")', env)
    want = True
    if got != want:
        return report(False, '`valid_ipv4("192.168.1.10")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("0.0.0.0")', env)
    want = True
    if got != want:
        return report(False, '`valid_ipv4("0.0.0.0")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("255.255.255.255")', env)
    want = True
    if got != want:
        return report(False, '`valid_ipv4("255.255.255.255")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("192.168.1.300")', env)
    want = False
    if got != want:
        return report(False, '`valid_ipv4("192.168.1.300")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("10.0.0")', env)
    want = False
    if got != want:
        return report(False, '`valid_ipv4("10.0.0")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("10.0.0.01")', env)
    want = False
    if got != want:
        return report(False, '`valid_ipv4("10.0.0.01")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("10.0.-1.2")', env)
    want = False
    if got != want:
        return report(False, '`valid_ipv4("10.0.-1.2")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("1.2.3.4.5")', env)
    want = False
    if got != want:
        return report(False, '`valid_ipv4("1.2.3.4.5")` returned something else.', repr(want), repr(got))
    got = eval('valid_ipv4("a.b.c.d")', env)
    want = False
    if got != want:
        return report(False, '`valid_ipv4("a.b.c.d")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"ip.py raised {type(e).__name__}: {e}")

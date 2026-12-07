"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'ledger', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('ledger', "/check/workspace/w03-ledger/ledger.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('balances(["2026-12-01,Asha,-250", "2026-12-02,Ravi,400", "2026-12-03,Asha,100"])', env)
    want = ({"Asha": -150, "Ravi": 400}, [])
    if got != want:
        return report(False, '`balances(["2026-12-01,Asha,-250", "2026-12-02,Ravi,400", "2026-12-03,Asha,100"])` returned something else.', repr(want), repr(got))
    got = eval('balances(["2026-12-01,Asha,-250", "oops", "2026-12-02,Ravi,two", "", "2026-12-03,,5", "2026-12-04,Ravi,10"])', env)
    want = ({"Asha": -250, "Ravi": 10}, [2, 3, 5])
    if got != want:
        return report(False, '`balances(["2026-12-01,Asha,-250", "oops", "2026-12-02,Ravi,two", "", "2026-12-03,,5", "2026-12-04,Ravi,10"])` returned something else.', repr(want), repr(got))
    got = eval('balances([])', env)
    want = ({}, [])
    if got != want:
        return report(False, '`balances([])` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"ledger.py raised {type(e).__name__}: {e}")

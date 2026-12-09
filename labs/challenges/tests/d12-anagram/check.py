"""Hidden check for one challenge. Prints one @@RESULT line; never prints the solution."""
import importlib.util
import json
import sys
import traceback

sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    result = {"task": 'is_anagram', "passed": passed, "message": message}
    if expected is not None:
        result["expected"], result["actual"] = expected, actual
    print("@@RESULT " + json.dumps(result), flush=True)

def main():
    spec = importlib.util.spec_from_file_location('anagram', "/check/workspace/d12-anagram/anagram.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    env = dict(vars(mod))
    got = eval('is_anagram("listen", "silent")', env)
    want = True
    if got != want:
        return report(False, '`is_anagram("listen", "silent")` returned something else.', repr(want), repr(got))
    got = eval('is_anagram("Dormitory", "dirty room")', env)
    want = True
    if got != want:
        return report(False, '`is_anagram("Dormitory", "dirty room")` returned something else.', repr(want), repr(got))
    got = eval('is_anagram("apple", "papel")', env)
    want = True
    if got != want:
        return report(False, '`is_anagram("apple", "papel")` returned something else.', repr(want), repr(got))
    got = eval('is_anagram("apple", "apples")', env)
    want = False
    if got != want:
        return report(False, '`is_anagram("apple", "apples")` returned something else.', repr(want), repr(got))
    got = eval('is_anagram("aab", "abb")', env)
    want = False
    if got != want:
        return report(False, '`is_anagram("aab", "abb")` returned something else.', repr(want), repr(got))
    got = eval('is_anagram("", "")', env)
    want = True
    if got != want:
        return report(False, '`is_anagram("", "")` returned something else.', repr(want), repr(got))
    report(True, "Solved. Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"anagram.py raised {type(e).__name__}: {e}")

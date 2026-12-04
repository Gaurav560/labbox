"""Chapter 10: the learner's code checks against the reference on the whole recorded week; pytest.ini keeps judge tests
out of the default run."""
import configparser
import json
import re
import subprocess
import sys

import r
import reference10

ROWS = [json.loads(line) for line in open("/opt/ledgerline/datasets/v1.jsonl")]
EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))


def test_failure_mode_tests():
    def check():
        import grade
        found = {}
        for mode, ref in reference10.CHECKS.items():
            fn = grade.CHECKS.get(mode)
            if fn is None:
                return r.failed("failure_mode_tests", f"grade.CHECKS needs an entry for {mode}.")
            want = {x["conversation_id"] for x in ROWS if ref(x)}
            got = {x["conversation_id"] for x in ROWS if fn(x)}
            if got != want:
                missed, extra = sorted(want - got), sorted(got - want)
                example = missed[0] if missed else extra[0]
                row = next(x for x in ROWS if x["conversation_id"] == example)
                return r.failed("failure_mode_tests", f"{fn.__name__} {'misses' if missed else 'wrongly flags'} {example}"
                                f"{' and ' + str(len(missed or extra) - 1) + ' more' if len(missed or extra) > 1 else ''}: \"{row['turns'][0][:70]}\".",
                                f"{len(want)} flagged", f"{len(got)} flagged")
            found[mode] = len(got)
        total = sum(1 for x in ROWS for fn in grade.CHECKS.values() if fn(x))
        r.passed("failure_mode_tests", "Your checks find " + ", ".join(f"{n} {m}" for m, n in found.items()) +
                 f" in the week: {total} failures that code can see, in well under a second, for free, on every change.")
    r.task("failure_mode_tests", check)


def test_fast_and_slow():
    def check():
        ini = configparser.ConfigParser()
        ini.read("pytest.ini")
        markers = ini.get("pytest", "markers", fallback="")
        addopts = ini.get("pytest", "addopts", fallback="")
        if not re.search(r"^\s*judge\s*:", markers, re.M):
            return r.failed("fast_and_slow", "register the judge marker in pytest.ini under markers, with what it means.")
        if "--strict-markers" not in addopts:
            return r.failed("fast_and_slow", "add --strict-markers to addopts, so a misspelt marker is an error instead of a silent no-op.")
        default = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "test_judge.py"],
                                 capture_output=True, text=True, timeout=60).stdout
        judged = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "-m", "judge", "test_judge.py"],
                                capture_output=True, text=True, timeout=60).stdout
        if "test_replies_agree_with_the_handbook" in default:
            return r.failed("fast_and_slow", "the default run still collects the judge test: addopts = -m \"not judge\".")
        if "test_replies_agree_with_the_handbook" not in judged:
            return r.failed("fast_and_slow", "pytest -m judge should select the judge test.")
        r.passed("fast_and_slow", "pytest runs the code checks by default; the judge tests run only when asked for (pytest -m judge), "
                 "and a misspelt marker is an error.")
    r.task("fast_and_slow", check)

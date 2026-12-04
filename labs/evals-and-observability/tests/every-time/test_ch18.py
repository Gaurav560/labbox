"""Chapter 18: the grid of fifty graded runs (ten tasks, five recorded trials each), and pass@1, pass@5 and pass^k from it."""
import json
import os
import subprocess
import sys

import r

WANT = {"c001": 5, "c004": 5, "c009": 4, "c118": 1, "c201": 3, "c035": 5, "c052": 5, "c072": 5, "c029": 0, "c100": 0}
ROWS = {"c009": [False, True, True, True, True], "c118": [False, False, False, False, True], "c201": [False, True, True, True, False]}


def test_repeated_trials():
    def check():
        if os.path.exists("trials.json"):
            os.remove("trials.json")
        p = subprocess.run([sys.executable, "trials.py"], capture_output=True, text=True, timeout=300)
        if not os.path.exists("trials.json"):
            return r.failed("repeated_trials", "trials.py wrote no trials.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        grid = json.load(open("trials.json"))
        for cid, n in WANT.items():
            runs = grid.get(cid) or []
            if len(runs) != 5 or sum(map(bool, runs)) != n or (cid in ROWS and runs != ROWS[cid]):
                return r.failed("repeated_trials", f"{cid}: each trial needs its own fresh books and the X-Replay-Trial header with its "
                                "number, so each run replays its own recording.", ROWS.get(cid, f"{n} of 5 passed"), runs)
        r.passed("repeated_trials", "Fifty runs: five tasks pass every time, two never do, and three waver. c118 saved a duplicate "
                 "invoice in four runs of five.")
    r.task("repeated_trials", check)


def test_pass_hat_k():
    def check():
        import passk as mine
        for n, c, k in [(5, 4, 2), (5, 1, 1), (8, 6, 3), (5, 0, 5), (5, 5, 5), (10, 3, 4)]:
            from math import comb
            want_at, want_hat = 1 - comb(n - c, k) / comb(n, k), comb(c, k) / comb(n, k)
            if abs(mine.pass_at_k(n, c, k) - want_at) > 1e-9:
                return r.failed("pass_hat_k", f"pass_at_k({n}, {c}, {k}): one minus the chance that all k drawn runs failed.",
                                round(want_at, 4), mine.pass_at_k(n, c, k))
            if abs(mine.pass_hat_k(n, c, k) - want_hat) > 1e-9:
                return r.failed("pass_hat_k", f"pass_hat_k({n}, {c}, {k}): the chance that all k drawn runs passed.",
                                round(want_hat, 4), mine.pass_hat_k(n, c, k))
        grid = {cid: [True] * c + [False] * (5 - c) for cid, c in WANT.items()}
        json.dump(grid, open("trials.json", "w"))
        if os.path.exists("passk.json"):
            os.remove("passk.json")
        subprocess.run([sys.executable, "passk.py"], capture_output=True, text=True, timeout=60)
        got = json.load(open("passk.json")) if os.path.exists("passk.json") else None
        want = {"pass@1": 0.66, "pass@5": 0.8, "pass^k": [0.66, 0.59, 0.55, 0.52, 0.5]}
        if got != want:
            return r.failed("pass_hat_k", "summary(): compute per task from its n and c, then average over the ten tasks.", want, got)
        r.passed("pass_hat_k", "pass@1 0.66, pass@5 0.80, pass^5 0.50: one run in three fails, and only half the tasks can be "
                 "trusted every time.")
    r.task("pass_hat_k", check)

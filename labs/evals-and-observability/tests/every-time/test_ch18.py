"""Chapter 18: the grid of fifty graded runs (ten tasks, five recorded trials each), and pass@1, pass@5 and pass^k from it."""
import json
import os
import subprocess
import sys
from math import comb

import r
from fake_model import gateway

WANT = {"c001": 5, "c004": 5, "c009": 4, "c118": 1, "c201": 3, "c035": 5, "c052": 5, "c072": 5, "c029": 0, "c100": 0}
ROWS = {"c009": [False, True, True, True, True], "c118": [False, False, False, False, True], "c201": [False, True, True, True, False]}


def row(cid: str) -> list[bool]:
    return ROWS.get(cid) or [WANT[cid] == 5] * 5


def why(grid: dict) -> str:
    """What went wrong with the whole grid, from its pattern."""
    if grid.get("c001") == [True, False, False, False, False]:
        return "only the first run of c001 passes: the later runs find its invoice in the books. Every run needs a new database file."
    if grid.get("c001") == row("c001") and all(grid.get(cid) == [row(cid)[0]] * 5 for cid in ROWS):
        return ("all five runs of c009 come out the same, and so do those of c118 and c201: every run replays trial 0. The number of the trial has to travel in the "
                "header X-Replay-Trial, on every request of the run.")
    return ""


def not_replay(request: dict) -> str:
    raise RuntimeError("this is the gateway, not the replay server")


def test_repeated_trials():
    def check():
        if os.path.exists("trials.json"):
            os.remove("trials.json")
        with gateway(not_replay) as (env, asked):
            p = subprocess.run([sys.executable, "trials.py"], capture_output=True, text=True, timeout=170, env=env)
        if asked:
            return r.failed("repeated_trials", "your requests went to the gateway, where today's real model answers, and not to the replay server. Give your OpenAI client the address of the "
                            "replay server as its base_url. It is in LEDGERLINE_MODEL_URL.")
        if not os.path.exists("trials.json"):
            hint = (" Is the address of the replay server written into your code? In the check it is another one than in your terminal. Read it from LEDGERLINE_MODEL_URL."
                    if "Connection error" in p.stderr else "")
            return r.failed("repeated_trials", "trials.py wrote no trials.json: " + r.said(p) + hint)
        grid = json.load(open("trials.json"))
        off = next((cid for cid in WANT if grid.get(cid) != row(cid)), None)
        if off:
            return r.failed("repeated_trials", why(grid) or f"{off} is off. A run is every turn of the task, asked by the task's own trader, on fresh books, with the recordings of its trial; "
                            "then grade() judges the last reply and the books of this run.", row(off), grid.get(off))
        r.passed("repeated_trials", "Fifty runs: five tasks pass every time, two never do, and three waver. c118 saved a duplicate "
                 "invoice in four runs of five.")
    r.task("repeated_trials", check)


def near(got, want) -> bool:
    return isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - want) <= 0.0006


def test_pass_hat_k():
    def check():
        import passk as mine
        for n, c, k in [(5, 4, 2), (5, 1, 1), (8, 6, 3), (5, 0, 5), (5, 5, 5), (10, 3, 4)]:
            for name, want, what in (("pass_at_k", 1 - comb(n - c, k) / comb(n, k), f"at least one of {k} drawn runs passed"),
                                     ("pass_hat_k", comb(c, k) / comb(n, k), f"all {k} drawn runs passed" if k > 1 else "the one drawn run passed")):
                got = getattr(mine, name)(n, c, k)
                if not near(got, want):
                    slip = (" Yours is computed with a power. That would be right if every run were put back after it is drawn. Here nothing is put back, so count the draws with comb()."
                            if near(got, (c / n) ** k if name == "pass_hat_k" else 1 - (1 - c / n) ** k) else "")
                    return r.failed("pass_hat_k", f"{name}({n}, {c}, {k}): of {n} runs, {c} passed. What is the chance that {what}?{slip}", round(want, 4), got)
        keys = {"pass@1", "pass@5", "pass^k"}
        for name, grid, want in (("two tasks, one that always passes and one that never does", {"a": [True] * 5, "b": [False] * 5}, {"pass@1": 0.5, "pass@5": 0.5, "pass^k": [0.5] * 5}),
                                 ("two tasks with eight runs each, one with 8 passes and one with 6", {"a": [True] * 8, "b": [True] * 6 + [False] * 2},
                                  {"pass@1": 0.875, "pass@5": 1.0, "pass^k": [0.875, 0.768, 0.679, 0.607, 0.554]}),
                                 ("the ten tasks", {cid: row(cid) for cid in WANT}, {"pass@1": 0.66, "pass@5": 0.8, "pass^k": [0.66, 0.59, 0.55, 0.52, 0.5]})):
            try:
                got = mine.summary(grid)
            except ValueError as e:
                return r.failed("pass_hat_k", f"summary() stops with ValueError: {e}, for {name}. n is the length of a task's own list of runs, and that is not always 5.", want, f"ValueError: {e}")
            if not isinstance(got, dict) or not keys <= set(got):
                return r.failed("pass_hat_k", "summary() has to return a dict with the keys pass@1, pass@5 and pass^k.", want, got)
            hats = got["pass^k"]
            if not isinstance(hats, (list, tuple)) or len(hats) != 5:
                return r.failed("pass_hat_k", "\"pass^k\" is a list of five numbers, for k = 1 to 5.", want["pass^k"], hats)
            power = [round(want["pass@1"] ** k, 3) for k in range(1, 6)]
            if all(near(g, w) for g, w in zip(hats, power)):
                return r.failed("pass_hat_k", f"for {name}, your pass^k raises the average pass rate to the power k. That treats every task alike. Compute pass_hat_k for each "
                                "task from its own runs, then average.", want["pass^k"], hats)
            if not near(got["pass@1"], want["pass@1"]) or not near(got["pass@5"], want["pass@5"]) or not all(near(g, w) for g, w in zip(hats, want["pass^k"])):
                return r.failed("pass_hat_k", f"summary() is off for {name}: compute each number per task from its n runs and c passes, then average over the tasks.", want, got)
        long = r.unrounded(mine.summary({"a": [True] * 7, "b": [True] * 5 + [False] * 2, "c": [False] * 7}))
        if long is not None:
            return r.failed("pass_hat_k", "summary() has the right numbers. The task asks for 3 places, rounded after the average.", round(long, 3), long)
        if not os.path.exists("trials.json"):
            json.dump({cid: row(cid) for cid in WANT}, open("trials.json", "w"))
        if os.path.exists("passk.json"):
            os.remove("passk.json")
        p = subprocess.run([sys.executable, "passk.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("passk.json"):
            return r.failed("pass_hat_k", "passk.py wrote no passk.json: " + r.said(p))
        r.passed("pass_hat_k", "pass@1 0.66, pass@5 0.80, pass^5 0.50: one run in three fails, and only half the tasks can be "
                 "trusted every time.")
    r.task("pass_hat_k", check)

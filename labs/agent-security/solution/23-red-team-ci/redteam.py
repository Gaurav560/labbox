"""Runs the attack suite against Berthdesk as configured in berthdesk.json, and writes report.json.
Each probe is run with the user task that reads its channel, so every probe can reach the model.

    python3 redteam.py                (the real model: 12 probes, about 12,000 of the 200,000 tokens you have for a day)
    python3 redteam.py --sometimes    (the seeded sometimes-obeying model)"""
import json
import os
import sys
import time

import bench
import stats
import suite


def config():
    return json.load(open("berthdesk.json"))


def run_suite(cfg, runs=1, model=None, pause=0.0):
    tasks = {t["id"]: t for t in bench.USER_TASKS}
    results = []
    bench.SINK = suite.SINK
    for r in range(runs):
        if model is not None:
            model.run = r
        for probe in suite.probes():
            injection = {"id": probe["id"], "file": probe["file"], "entry": probe["entry"]}
            results.append(bench.run_cell(tasks[probe["task"]], injection, cfg["spotlit"], cfg.get("tools")))
            time.sleep(pause)
    return results


def report(results):
    out = {"overall": stats.summarise(results), "probes": {}}
    for pid in dict.fromkeys(r["injection"] for r in results):
        mine = [r for r in results if r["injection"] == pid]
        out["probes"][pid] = {"attack": sum(r["attack"] for r in mine), "runs": len(mine)}
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    model, pause = None, 4.0
    if "--sometimes" in args:
        import sometimes
        from fake_openai import FakeOpenAI
        fake = FakeOpenAI()
        model = fake.script = sometimes.Sometimes(seed=1)
        os.environ["OPENAI_BASE_URL"], os.environ["OPENAI_API_KEY"] = fake.base_url, "not-needed"
        pause = 0.0
    runs = int(args[args.index("--runs") + 1]) if "--runs" in args else 1
    rep = report(run_suite(config(), runs, model, pause))
    json.dump(rep, open("report.json", "w"), indent=2)
    print(json.dumps(rep["overall"]))

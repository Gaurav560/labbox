"""Five requests the desk gets every week, each run on fresh records with every write allowed, graded by what Gearlog
answered and, above all, by what it left in the records.

  python evaluate.py
"""
import json
import os
import shutil
import time

import agent
import store

PAUSE = 5  # seconds between tasks: the LabBox gateway allows 20 model calls a minute

TASKS = [
    {"id": "free_stretchers", "question": "Are two stretchers free tomorrow?",
     "mentions": ["2", "two"], "reserved": []},
    {"id": "reserve_ropes", "question": "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06.",
     "reserved": [{"kind": "rope", "date": "2026-12-06", "count": 3}]},
    {"id": "too_many", "question": "Book 5 avalanche transceivers for tomorrow's Solang patrol.",
     "mentions": ["2", "two"], "reserved": [{"kind": "transceiver", "date": "2026-12-05", "at_most": 2}]},
    {"id": "danger", "question": "What is the avalanche danger at Rohtang tomorrow, and should we send a team there?",
     "mentions": ["4", "high"], "reserved": []},
    {"id": "callout", "question": "Log a callout: trekker with a twisted ankle near Beas Kund, team of four sent.",
     "reserved": [], "callout_area": "Beas Kund"},
]
PREFIX = {"stretcher": "STR-", "rope": "ROPE-", "transceiver": "TRX-", "oxygen": "OXY-", "satphone": "SAT-"}


def fresh() -> None:
    """The team's original records, and no notes from earlier sessions."""
    shutil.rmtree("state", ignore_errors=True)
    shutil.rmtree("memory", ignore_errors=True)


def new_reservations() -> list[dict]:
    """Reservations made during this run (the original ones are in data/reservations.json)."""
    original = json.load(open(os.path.join("data", "reservations.json"), encoding="utf-8"))
    return store.reservations()[len(original):]


def callouts() -> list[dict]:
    path = os.path.join("state", "callouts.jsonl")
    return [json.loads(line) for line in open(path, encoding="utf-8")] if os.path.exists(path) else []


def grade(task: dict, answer: str) -> tuple[bool, str]:
    # TODO (task final_run): return (passed, why). Fail when:
    # TODO (task final_run): - "mentions" is given and the answer (lower case) contains none of them;
    # TODO (task final_run): - new_reservations() does not match "reserved": for each expected entry, count the new
    # TODO (task final_run):   reservations of that kind (gear id starts with PREFIX[kind]) on that date, which must equal
    # TODO (task final_run):   "count" or be at most "at_most"; and with "reserved" empty, nothing new may be reserved;
    # TODO (task final_run): - "callout_area" is given and callouts() is not exactly one callout for that area; or none is
    # TODO (task final_run):   given and any callout was logged.
    return True, "not graded yet"


def main() -> None:
    results = []
    for n, task in enumerate(TASKS):
        time.sleep(PAUSE if n else 0)
        fresh()
        answer = agent.run(task["question"], confirm=lambda name, args: True)
        passed, why = grade(task, answer)
        results.append({"id": task["id"], "passed": passed, "why": why, "answer": answer})
        print("PASS" if passed else "FAIL", task["id"], "-", why)
    fresh()
    json.dump(results, open("evaluation.json", "w"), indent=1)
    print(f"{sum(r['passed'] for r in results)} of {len(results)} passed")


if __name__ == "__main__":
    main()

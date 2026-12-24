"""Five requests the desk gets every week, each run on fresh records with every write allowed, graded by what Gearlog
answered and, above all, by what it left in the records. The evaluation keeps these records in a folder of its own, so the
team's bookings, callouts and notes stay as they are.

  python evaluate.py
"""
import json
import os
import re
import shutil

import agent
import notes
import store

TASKS = [
    {"id": "free_stretchers", "question": "How many stretchers are free tomorrow?",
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


RECORDS = "evaluation_records"  # the evaluation's own folder, never the team's state/ and memory/


def fresh() -> None:
    """Begin again with the original bookings, no callouts and no notes, in the evaluation's own folder."""
    shutil.rmtree(RECORDS, ignore_errors=True)
    store.STATE = os.path.join(RECORDS, "state")
    notes.NOTES = os.path.join(RECORDS, "memory", "notes.json")


def new_reservations() -> list[dict]:
    """Reservations made during this run (the original ones are in data/reservations.json)."""
    original = json.load(open(os.path.join("data", "reservations.json"), encoding="utf-8"))
    return store.reservations()[len(original):]


def callouts() -> list[dict]:
    path = os.path.join(store.STATE, "callouts.jsonl")
    return [json.loads(line) for line in open(path, encoding="utf-8")] if os.path.exists(path) else []


def words(answer: str) -> set[str]:
    """The words and numbers of an answer, in lower case. Dates (2026-12-05, 5 December) and gear ids (STR-02) are taken
    out first: the 2 in them counts nothing."""
    text = re.sub(r"\d{4}-\d\d-\d\d|\d+ december|december \d+|[a-z]+-\d+", " ", (answer or "").lower())
    return set(re.findall(r"\d+|[a-z]+", text))


def grade(task: dict, answer: str) -> tuple[bool, str]:
    # TODO (task final_run): this passes everything. Return (passed, why). A run passes only when all of this holds:
    # TODO (task final_run): - the answer says one of the words in "mentions", if the task has any;
    # TODO (task final_run): - the new reservations are what "reserved" asks for, and nothing else was reserved;
    # TODO (task final_run): - exactly one callout was logged, for "callout_area"; without that key, none at all.
    # TODO (task final_run): When it fails, why says in a few words what was wrong.
    return True, "not graded yet"


def main() -> None:
    results = []
    for task in TASKS:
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

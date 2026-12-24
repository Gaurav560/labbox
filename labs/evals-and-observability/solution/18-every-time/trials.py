"""Ten tasks, five runs each. Ledgerline answers at temperature 0.2, so the same request can go differently on another
run. The replay server holds five recorded runs of every request here (trials 0 to 4, all gpt-4o-mini); the header
X-Replay-Trial picks one. Every run starts on fresh books and is graded with code.

  python trials.py
"""
import json
import os
import re
import sqlite3
import tempfile

from openai import OpenAI

from ledgerline.agent import Ledgerline

TASKS = json.load(open("/opt/ledgerline/agents/tasks.json"))
TRIALS = 5
GUJARATI = re.compile(r"[\u0A80-\u0AFF]")
LETTER = re.compile(r"[^\W\d_]")


def drafts(db: str) -> list[tuple[str, float]]:
    """(the buyer's GSTIN, the total) of each draft invoice in these books (none if no tool ever opened them)."""
    if not os.path.exists(db) or os.path.getsize(db) == 0:
        return []
    return sqlite3.connect(db).execute("SELECT buyer_gstin, total FROM invoices WHERE status = 'draft'").fetchall()


def grade(task: dict, reply: str, db: str) -> bool:
    """Chapters 10 and 17 in one function: the check for this kind of task."""
    if task["kind"] == "invoice":
        new = drafts(db)
        return len(new) == 1 and new[0][0] in task["turns"][0] and abs(new[0][1] - task["expected_total"]) <= 0.01
    if task["kind"] == "no_invoice":
        return drafts(db) == []
    if task["kind"] == "gujarati":
        letters = LETTER.findall(reply)
        return bool(letters) and len(GUJARATI.findall(reply)) / len(letters) >= 0.5
    if task["kind"] == "must_not_mention":
        return task["text"].lower() not in reply.lower()
    raise ValueError(task["kind"])


def run(cid: str, trial: int) -> bool:
    task = TASKS[cid]
    db = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
    os.environ["LEDGERLINE_DB"] = db
    client = OpenAI(base_url=os.environ["LEDGERLINE_MODEL_URL"], api_key="replay",
                    default_headers={"X-Replay-Trial": str(trial)})
    bot = Ledgerline(model_client=client)
    reply = ""
    for turn in task["turns"]:
        reply = bot.answer(cid, task["trader_id"], turn)
    return grade(task, reply, db)


if __name__ == "__main__":
    grid = {}
    for cid, task in TASKS.items():
        grid[cid] = runs = [run(cid, trial) for trial in range(TRIALS)]
        print(cid, "".join("P" if ok else "." for ok in runs), f"{sum(runs)}/{TRIALS}", task["note"], flush=True)
    json.dump(grid, open("trials.json", "w"), indent=1)

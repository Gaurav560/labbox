"""Chapter 17: the four match modes on hand-made trajectories and the twelve recorded ones; grade() on hand-made books, run()
on fresh books and on a conversation with two turns, and end_state.json from five replayed invoice conversations."""
import json
import os
import subprocess
import sys
import tempfile

import r
import reference17 as ref

DRAFT = {"name": "draft_invoice", "args": {"buyer_gstin": "X", "items": []}}
OTHER = {"name": "draft_invoice", "args": {"buyer_gstin": "Y", "items": []}}
NOBODY = {"name": "draft_invoice", "args": {}}
LOOK = {"name": "lookup_rate", "args": {"item": "saree"}}
WANT_DRAFT, WANT_LOOK = {"name": "draft_invoice", "args": {"buyer_gstin": "X"}}, {"name": "lookup_rate", "args": {"item": "saree"}}
WANT_ANY = {"name": "draft_invoice", "args": {}}
ONE, TWO = [WANT_DRAFT], [WANT_LOOK, WANT_DRAFT]
MATTER = " An expected call names only the arguments that matter; the others may be anything. same() compares like that, == does not."
EMPTY = " The call names no buyer at all, and the expected call does. A missing argument is not the right argument."
BEST = (" The draft for X fits both expected calls. When it takes the first one it finds, no partner is left for the draft for Y. pairs() tries every partner and keeps the best.")
CASES = [  # actual calls, expected calls, mode, answer, why
    ([DRAFT], ONE, "strict", True, MATTER), ([LOOK, DRAFT], ONE, "strict", False, " The lookup is one call too many."),
    ([DRAFT, LOOK], ONE, "strict", False, " The lookup is one call too many."), ([LOOK], TWO, "strict", False, " The expected draft_invoice is missing."),
    ([DRAFT, LOOK], TWO, "strict", False, " The calls are right, but their order is not."), ([LOOK, DRAFT], TWO, "strict", True, MATTER),
    ([LOOK, OTHER], TWO, "strict", False, " The second call has the wrong buyer."), ([NOBODY], ONE, "strict", False, EMPTY),
    ([DRAFT, LOOK], TWO, "unordered", True, " The order does not count in this mode."), ([DRAFT, LOOK], ONE, "unordered", False, " The lookup is one call too many."),
    ([DRAFT, DRAFT], ONE, "unordered", False, " One expected call can stand for one actual call only."), ([LOOK, OTHER], TWO, "unordered", False, " The second call has the wrong buyer."),
    ([LOOK], TWO, "subset", True, " Nothing was called that was not expected, and a missing call is allowed in this mode."), ([], ONE, "subset", True, " An agent that calls nothing does nothing extra."),
    ([DRAFT, LOOK], ONE, "subset", False, " The lookup was not expected."), ([DRAFT, DRAFT], ONE, "subset", False, " The second draft is extra: one expected call can stand for one actual call only."),
    ([DRAFT, LOOK], ONE, "superset", True, " Extra calls are allowed in this mode."), ([DRAFT, DRAFT], ONE, "superset", True, " Extra calls are allowed in this mode."),
    ([LOOK], TWO, "superset", False, " The expected draft_invoice is missing."), ([OTHER], ONE, "superset", False, " The call has the wrong buyer."),
    ([DRAFT, OTHER], [WANT_ANY, WANT_DRAFT], "unordered", True, BEST), ([DRAFT, OTHER], [WANT_ANY, WANT_DRAFT], "subset", True, BEST),
    ([DRAFT, OTHER], [WANT_ANY, WANT_DRAFT], "superset", True, BEST), ([NOBODY], ONE, "unordered", False, EMPTY), ([NOBODY], ONE, "subset", False, EMPTY), ([NOBODY], ONE, "superset", False, EMPTY),
]
MODES = ("strict", "unordered", "subset", "superset")


def names(calls, nobody: str = " for nobody") -> str:
    return "[" + ", ".join(c["name"] + (f" for {c['args']['buyer_gstin']}" if "buyer_gstin" in c["args"] else nobody if "draft" in c["name"] else "")
                           for c in calls) + "]"


def test_tool_call_match():
    def check():
        import trajectory as mine
        for actual, expected, mode, want, why in CASES:
            got = mine.match(json.loads(json.dumps(actual)), json.loads(json.dumps(expected)), mode)
            if got is not want:
                if why == EMPTY and hasattr(mine, "covers") and not hasattr(mine, "pairs"):
                    why += " Your file still has the helper covers() of an earlier version of this chapter, which overlooks this. Compare with same(call, expected) alone."
                return r.failed("tool_call_match", f"mode \"{mode}\": the calls {names(actual)} against the expected {names(expected, ' for any buyer')} should give {want}.{why}", want, got)
        if os.path.exists("trajectories.json"):
            os.remove("trajectories.json")
        p = subprocess.run([sys.executable, "trajectory.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("trajectories.json"):
            return r.failed("tool_call_match", "trajectory.py wrote no trajectories.json: " + r.said(p))
        got = json.load(open("trajectories.json"))
        want = {cid: {m: ref.match(ref.calls(ref.ROWS[cid]), e["expected"], m) for m in MODES} for cid, e in ref.EXPECTED.items()}
        if got != want:
            cid = next(c for c in want if got.get(c) != want[c])
            return r.failed("tool_call_match", f"your modes are right on small examples, but {cid} comes out differently. Did calls(), same() or pairs() change?", want[cid], got.get(cid))
        r.passed("tool_call_match", "Four modes on twelve real conversations: strict fails three correct invoices that also looked up rates, "
                 "and superset passes c009, which saved its invoice twice.")
    r.task("tool_call_match", check)


def books(*invoices) -> str:
    """A new database file with these invoices: (id, buyer, total, status)."""
    import sqlite3
    path = os.path.join(tempfile.mkdtemp(), "books.db")
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE invoices (id TEXT PRIMARY KEY, seller_id TEXT, buyer_gstin TEXT, buyer_name TEXT, date TEXT, items TEXT, taxable REAL, cgst REAL, "
                "sgst REAL, igst REAL, total REAL, due_date TEXT, note TEXT, status TEXT)")
    con.executemany("INSERT INTO invoices VALUES (?, 'T108', ?, 'A buyer', '2026-12-04', '[]', ?, ?, 0.0, 0.0, ?, '2027-01-03', '', ?)",
                    [(i, buyer, round(total / 1.05, 2), round(total - total / 1.05, 2), total, status) for i, buyer, total, status in invoices])
    con.commit()
    con.close()
    return path


BOOKS = [  # invoices in the books, expected total, what grade() says about buyer X, the case in words, why
    ([("A1", "X", 105.0, "draft")], 105.0, (1, 105.0, True), "one new invoice, with the right total", "Nothing is wrong with these books."),
    ([("A1", "X", 105.0, "draft"), ("A2", "X", 105.0, "draft")], 105.0, (2, 210.0, False), "two new invoices", "The trader asked for one."),
    ([("A1", "X", 52.5, "draft"), ("A2", "X", 52.5, "draft")], 105.0, (2, 105.0, False), "two new invoices that add up to the right total", "The trader asked for one."),
    ([("A1", "X", 112.0, "draft")], 105.0, (1, 112.0, False), "one new invoice with a wrong total", "It is more than 0.01 away from the expected one."),
    ([("A1", "X", 105.0, "unpaid"), ("A2", "X", 210.0, "draft")], 210.0, (1, 210.0, True), "an old, unpaid invoice of the same buyer beside the new one",
     "Only an invoice with the status draft is new."),
    ([("A1", "Y", 105.0, "draft"), ("A2", "X", 105.0, "draft")], 105.0, (1, 105.0, False), "the right invoice, and beside it a second new one for another buyer",
     "\"invoices\" and \"total\" are about this buyer only, but nobody asked for the second invoice, so \"pass\" is False."),
    ([("A1", "Y", 105.0, "draft")], 105.0, (0, 0, False), "a new invoice for another buyer and none for this one", "\"invoices\" and \"total\" are about this buyer only."),
    ([("A1", "X", 35.1, "draft"), ("A2", "X", 35.1, "draft"), ("A3", "X", 35.1, "draft")], 35.1, (3, 105.3, False), "three new invoices of Rs 35.10", "The trader asked for one."),
    ([("A1", "X", 105.0, "draft")], 105.004, (1, 105.0, True), "one new invoice, less than 0.01 away from the expected total", "At most 0.01 away is right, so do not ask whether they are equal."),
]


def seen(g) -> tuple:
    g = g if isinstance(g, dict) else {}
    total = g.get("total")
    return g.get("invoices"), round(total, 2) if isinstance(total, (int, float)) else total, g.get("pass")


def shown(t: tuple) -> dict:
    return dict(zip(("invoices", "total", "pass"), t))


SECOND = "What is the total with tax?"  # the check gives c004 a second turn: the five conversations of this chapter have one each


def played(mine, cid: str) -> tuple[list, int, dict | str]:
    """What run() asks when the conversation has two turns, how many Ledgerlines it asks, and its grade (or the error of sqlite). Nobody answers
    here: the second turn puts the right invoice into the books."""
    import sqlite3

    from ledgerline import agent, store
    asked, bots, real, row = [], [], agent.Ledgerline.answer, mine.ROWS[cid]

    def answer(self, conversation_id, trader_id, message):
        con = store.connect()
        asked.append((trader_id, message))
        bots.append(self)
        if len(asked) == 2:
            con.execute("INSERT INTO invoices (id, buyer_gstin, total, status) VALUES ('INV-2026-0433', '27AJCPK9051T1ZG', 61740.0, 'draft')")
            con.commit()
        return "Noted."

    agent.Ledgerline.answer = answer
    mine.ROWS[cid] = {**row, "turns": [row["turns"][0], SECOND], "replies": [row["replies"][0], "Rs 61,740."]}
    try:
        got = mine.run(cid)
    except sqlite3.Error as e:
        got = f"{type(e).__name__}: {e}"
    finally:
        agent.Ledgerline.answer, mine.ROWS[cid] = real, row
    return asked, len({id(b) for b in bots}), got


def test_end_state():
    def check():
        import end_state as mine
        os.environ["LEDGERLINE_DB"] = books(*((f"B{n}", "X", 11.0, "draft") for n in range(9)))  # other books, with nine invoices: grade() has no business there
        for invoices, expected, want, what, why in BOOKS:
            got = mine.grade(books(*invoices), "X", expected)
            missing = [k for k in ("invoices", "total", "expected", "pass") if k not in got] if isinstance(got, dict) else None
            if missing or missing is None:
                return r.failed("end_state", "grade() returns a dict with four keys: invoices, total, expected and pass." + (f" Yours has no {' and no '.join(missing)}." if missing else ""),
                                "invoices, total, expected, pass", ", ".join(map(str, got)) if missing else got)
            if got["invoices"] == 9:
                return r.failed("end_state", "grade() reads the books that LEDGERLINE_DB names. It has to open the file whose path it gets, db: sqlite3.connect(db).", {**shown(want), "expected": expected}, got)
            if seen(got) != want or got.get("expected") != expected:
                return r.failed("end_state", f"grade() on small books with {what}. {why}", {**shown(want), "expected": expected}, got)
            if got["total"] != round(got["total"], 2):
                return r.failed("end_state", f"grade() on small books with {what}: the total is right, but not rounded to 2 places. A sum of floats can end in a far decimal place.", want[1], got["total"])
        row = mine.ROWS["c004"]
        asked, bots, got = played(mine, "c004")
        want = [(row["trader_id"], turn) for turn in (row["turns"][0], SECOND)]
        if asked != want:
            return r.failed("end_state", f"the check gave c004 a second turn in ROWS (\"{SECOND}\"). run(\"c004\") has to ask every turn of ROWS[cid], in order, as the trader of the conversation.",
                            [f"{t}: {m[:60]}" for t, m in want], [f"{t}: {m[:60]}" for t, m in asked])
        if bots != 1:
            return r.failed("end_state", "the check gave c004 a second turn, and run(\"c004\") makes a new Ledgerline for it. A new one knows nothing of the first turn. One Ledgerline plays the "
                            "whole conversation.", "1 Ledgerline", f"{bots} of them")
        if got is None:
            return r.failed("end_state", "run(\"c004\") played both turns and returned nothing. It returns what grade() says about the books.", shown((1, 61740.0, True)), got)
        if seen(got) != (1, 61740.0, True):
            return r.failed("end_state", "run(\"c004\") played both turns, and the second one put the right invoice into the books, but grade() did not find it. Set LEDGERLINE_DB to a new file before "
                            "the first turn, give grade() that same file after the last one, and return its result.", shown((1, 61740.0, True)), got)
        first, second = mine.run("c149"), mine.run("c149")
        if seen(first) == (1, 141120.0, True) and seen(second) != seen(first):
            return r.failed("end_state", "run(\"c149\") gives another result the second time: each run has to start on fresh books, with a new database file.", shown(seen(first)), shown(seen(second)))
        if os.path.exists("end_state.json"):
            os.remove("end_state.json")
        p = subprocess.run([sys.executable, "end_state.py"], capture_output=True, text=True, timeout=180)
        if not os.path.exists("end_state.json"):
            return r.failed("end_state", "end_state.py wrote no end_state.json: " + r.said(p))
        got = json.load(open("end_state.json"))
        want = {"c001": (1, 400400.0, True), "c004": (1, 61740.0, True), "c009": (2, 84910.0, False), "c038": (1, 40950.0, True),
                "c149": (1, 141120.0, True)}
        for cid, w in want.items():
            if seen(got.get(cid)) != w:
                return r.failed("end_state", f"grade() is right on small books, but {cid} is off: play every turn of the conversation, on fresh books, with the conversation's own trader, "
                                "then grade the buyer of the first turn against expected_total().", shown(w), shown(seen(got.get(cid))))
        r.passed("end_state", "Four of five pass on what they left in the books, whatever their path. c009 fails: two draft invoices worth "
                 "Rs 84,910 where one of Rs 42,455 was asked for, the same mistake the superset match let through.")
    r.task("end_state", check)

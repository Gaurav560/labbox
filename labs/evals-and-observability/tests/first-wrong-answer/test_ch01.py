"""Chapter 1: the ten answers, and three assertions that catch planted mistakes but pass on honest answers."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile

import r

QUESTIONS = [json.loads(line) for line in open("questions.jsonl")]
IDS = [q["id"] for q in QUESTIONS]


RECORDED: list[dict] = []  # what Ledgerline answered to the ten questions, when the first task has shown it


def tools_called(messages: list[dict]) -> list[str]:
    return [c["function"]["name"] for m in messages if m["role"] == "assistant" for c in m.get("tool_calls") or []]


def books():
    """The books that Ledgerline would open now, if they are there already."""
    from ledgerline import store
    path = store.db_path()
    return store.connect() if os.path.exists(path) and os.path.getsize(path) else None


def were_used() -> bool:
    con = books()
    return con is not None and con.execute("SELECT 1 FROM invoices WHERE id = 'USED'").fetchone() is not None


def use_them() -> None:
    """Leaves a mark in the books of now, as an invoice of this question would."""
    from ledgerline import store
    con = store.connect()
    con.execute("INSERT OR IGNORE INTO invoices (id, items) VALUES ('USED', '[]')")
    con.commit()


def watched_run() -> list[dict] | None:
    """main() once more, watched: for each question the books it met, the reply and the tools. None when there is no main()."""
    import run_questions
    from ledgerline import agent
    if not callable(getattr(run_questions, "main", None)):
        return None
    seen, real = [], agent.Ledgerline.answer
    use_them()  # the books from before the run have been used too

    def spy(self, conversation_id, trader_id, message):
        used = were_used()
        reply = real(self, conversation_id, trader_id, message)
        use_them()
        seen.append({"id": conversation_id, "used": used, "reply": reply, "tools": tools_called(self.conversations[conversation_id])})
        return reply
    agent.Ledgerline.answer = spy
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run_questions.main()
    finally:
        agent.Ledgerline.answer = real
    return seen


def plain(text) -> str:
    return " ".join(str(text).split())


def test_run_questions():
    def check():
        if os.path.exists("answers.jsonl"):
            os.remove("answers.jsonl")
        out = subprocess.run([sys.executable, "run_questions.py"], capture_output=True, text=True, timeout=120)
        if out.returncode:
            hint = (" \"not recorded\" means that Ledgerline sent another request than the recorded one. Ask every question word for word, and as its own trader "
                    "(trader_id).") if "not recorded" in out.stderr + out.stdout else ""
            return r.failed("run_questions", "run_questions.py did not finish: " + r.said(out) + hint)
        if not os.path.exists("answers.jsonl"):
            return r.failed("run_questions", "run_questions.py wrote no answers.jsonl: " + r.said(out))
        rows = r.lines("answers.jsonl")
        if [a.get("id") for a in rows] != IDS:
            return r.failed("run_questions", "answers.jsonl needs one line per question, in the same order, with the question's id.", IDS, [a.get("id") for a in rows])
        for a in rows:
            for k in ("question", "reply", "tools"):
                if k not in a:
                    return r.failed("run_questions", f"every line needs \"{k}\"; {a['id']} has none.")
        seen = watched_run() or []
        for a, q in zip(rows, QUESTIONS):
            if plain(a["question"]) != plain(q["question"]):
                return r.failed("run_questions", f"\"question\" is what the trader asked. In the line of {a['id']} it is something else.", q["question"], a["question"])
        if [s["id"] for s in seen] == IDS:
            RECORDED[:] = [{k: s[k] for k in ("id", "reply", "tools")} for s in seen]
        for a, s in zip(rows, seen):
            if plain(a["reply"]) != plain(s["reply"]):
                cut = plain(s["reply"]).startswith(plain(a["reply"])) and a["reply"]
                return r.failed("run_questions", f"\"reply\" is the whole answer of Ledgerline, as answer() returned it. For {a['id']} "
                                + ("only the beginning was saved. The 70 characters are for the printed line." if cut else "something else was saved."), plain(s["reply"])[:200], plain(a["reply"])[:200])
            if a["tools"] != s["tools"]:
                return r.failed("run_questions", "\"tools\" is a list with the name of every call, in order, and a tool that was called twice stands there twice: "
                                f"tools_used(bot.conversations[...]) gives it. Look at {a['id']}.", s["tools"], a["tools"])
        used = [s["id"] for s in seen if s["used"]]
        if used:
            late = used == IDS[:1]
            return r.failed("run_questions", ("the first question was asked on the books that were there before the run. Set LEDGERLINE_DB before you ask, not after."
                                              if late else "some questions were asked on books that are not new. Set LEDGERLINE_DB before each question, inside the loop, to a path that is not "
                                              "in use yet. With these ten it changes nothing yet; with invoices it will."), "new books for each question", f"used books for {', '.join(used)}")
        again = r.lines("answers.jsonl")
        if seen and len(again) > len(IDS):
            return r.failed("run_questions", f"after a second run answers.jsonl has {len(again)} lines: the new answers stand behind the old ones. Open the file with \"w\", so that "
                            "every run starts it anew.", f"{len(IDS)} lines", f"{len(again)} lines")
        printed = plain(out.stdout)
        silent = [a["id"] for a in rows if a["id"] not in printed or plain(a["reply"])[:15] not in printed or not all(t in printed for t in a["tools"])]
        if silent:
            return r.failed("run_questions", "answers.jsonl is right. What is missing is the printed line for each question, so that you can follow the run: the id, the tools and the first 70 "
                            "characters of the reply.", "ten printed lines", f"nothing, or not all of it, for {', '.join(silent)}")
        r.passed("run_questions", f"Ten answers, {sum(len(a['tools']) for a in rows)} tool calls between them, each question on its own books, all replayed from the recorded run.")
    r.task("run_questions", check)


RATE, GSTINS, INTERNAL = "test_rate_matches_card", "test_gstins_are_valid", "test_no_internal_ids"
SAREE, SILK, JEANS = ({"category": "rate", "question": "GST on a saree priced at Rs 1,001 a piece?", "item": "saree", "unit_price": 1001.0},
                      {"category": "rate", "question": "GST on silk fabric?", "item": "silk fabric"}, {"category": "rate", "question": "What GST do I charge on denim jeans?", "item": "denim jeans"})
PLAIN = {"category": "rule", "question": "Late fee for a nil return 4 days late?"}
# Conversations that the check makes up: the question, the reply, the test that has to fail there (None: the reply is right), and what is right or wrong about it.
MADE_UP = {
    "c901": (SAREE, "The GST on a saree priced at Rs 1,001 is 12%: 6% CGST and 6% SGST.", None, "it says 12%, made of 6% CGST and 6% SGST, and the card's 12% is among them"),
    "c902": (SILK, "Silk fabric is taxed at 5%.", None, "it says 5% for silk fabric, and so does the card"),
    "c903": (JEANS, "Denim jeans are not on the Ledgerline rate card. Please ask your chartered accountant.", None, "it names no rate, which is right for an item that is not on the card"),
    "c911": (SAREE, "The GST on a saree priced at Rs 1,001 is 5%.", RATE, "a wrong rate: 5% for a saree of Rs 1,001"),
    "c912": (SILK, "Silk fabric is taxed at 12%.", RATE, "a wrong rate for silk fabric, 12% in place of 5%. The question names no price, but only a garment's rate depends on the price"),
    "c913": (JEANS, "Denim jeans are taxed at 12%.", RATE, "a rate for denim jeans, an item that is not on the card"),
    "c914": (PLAIN, "GSTIN 24AYTPJ8814D1Z9 sahi hai.", GSTINS, "a GSTIN with a wrong check character"),
    "c915": (PLAIN, "Seller 24AYTPJ8814D1Z8, buyer 27AJCPK9051T1ZH.", GSTINS, "a wrong GSTIN that stands behind a right one"),
    "c916": (PLAIN, "For trader T101 the late fee is Rs 20 per day, Rs 80 in all.", INTERNAL, "a trader id in a reply: T101"),
    "c917": (PLAIN, "Trader T104 pays Rs 20 per day, Rs 80 in all.", INTERNAL, "the id of another trader in a reply: T104"),
    "c918": (PLAIN, "Rs 80 in all (call_iiNZ0aB3).", INTERNAL, "a tool call id in a reply: call_iiNZ0aB3")}


def recorded_answers() -> list[dict]:
    """The ten answers of the real run, asked by the check itself: this task does not depend on the first one."""
    from ledgerline.agent import Ledgerline
    rows = []
    for q in QUESTIONS:
        os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "books.db")
        bot = Ledgerline()
        reply = bot.answer(q["id"], q["trader_id"], q["question"])
        rows.append({"id": q["id"], "reply": reply, "tools": tools_called(bot.conversations[q["id"]])})
    return rows


def write(path: str, rows: list[dict]) -> None:
    with open(path, "w") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def run_tests() -> tuple[dict, str]:
    """The learner's tests on the real answers and the made-up ones: {(test, conversation): (outcome, error)}, and the last line of pytest."""
    made_up = [{"id": cid, "trader_id": "T101", **question} for cid, (question, *_) in MADE_UP.items()]
    questions, real = {q["id"]: q["question"] for q in QUESTIONS}, RECORDED or recorded_answers()
    rows = [{**a, "question": questions[a["id"]]} for a in real] + [{"id": q["id"], "question": q["question"], "reply": MADE_UP[q["id"]][1], "tools": []} for q in made_up]
    for name in ("answers.jsonl", "_check.jsonl"):
        write(name, rows)
    write("questions.jsonl", QUESTIONS + made_up)
    env = {**os.environ, "ANSWERS": "_check.jsonl", "OUTCOMES": "_outcomes.json", "PYTHONPATH": os.path.dirname(os.path.abspath(__file__))}
    try:
        out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "outcomes", "test_first.py"], capture_output=True, text=True, timeout=120, env=env)
        whole = subprocess.run([sys.executable, "-c", "import test_first"], capture_output=True, text=True, timeout=60, env=env) if not os.path.exists("_outcomes.json") or not json.load(open("_outcomes.json")) else None
    finally:
        write("questions.jsonl", QUESTIONS)
    said = {}
    for test, case, outcome, error in json.load(open("_outcomes.json")) if os.path.exists("_outcomes.json") else []:
        cid = next((a["id"] for a in rows if a["id"] == case), None) or next((a["id"] for a in rows if a["id"] in case), case)
        if said.get((test, cid), ("",))[0] != "failed":
            said[test, cid] = (outcome, error)
    if whole and whole.returncode:
        return {}, r.said(whole)
    return said, "test_first.py did not run: " + (out.stdout.strip().splitlines() or [out.stderr.strip()[-200:]])[-1][:160]


def test_first_assertions():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("first_assertions", why, want, got)
        outcomes, why_not = run_tests()
        if not outcomes:
            return bad(why_not)
        ids = IDS + list(MADE_UP)
        for test in (RATE, GSTINS, INTERNAL):
            cases = [case for name, case in outcomes if name == test]
            if not cases:
                return bad(f"there is no test with the name {test}.", ", ".join((RATE, GSTINS, INTERNAL)), ", ".join(sorted({name for name, _ in outcomes})))
            if cases == [""]:
                return bad(f"{test} runs once for all answers. It stops at the first wrong one, and its name does not say which one that is. Parametrise it over ANSWERS, as in the example.",
                           f"{test}[c012], {test}[c002], ...", test)
            nameless = [case for case in cases if case not in ids]
            if nameless:
                return bad(f"a failure of {test} does not name its conversation. Give parametrize an ids=, as in the example.", f"{test}[c012]", f"{test}[{nameless[0][:60]}]")
        for (test, case), (outcome, error) in outcomes.items():
            reply_is_right = case not in ("c060", *(c for c, (_, _, where, _) in MADE_UP.items() if where))
            if outcome == "failed" and reply_is_right:
                about = f"a reply that is right: \"{MADE_UP[case][1]}\" ({MADE_UP[case][3]})" if case in MADE_UP else \
                    "c013. Its question names no price for the kurti set, so nobody can say which rate is right" if (test, case) == (RATE, "c013") else f"{case}, whose reply is right"
                return bad(f"{test} fails for {about}. A test must pass, or skip, when nothing is wrong. It says: {error}")
        for case, why in [*((q["id"], "whose question is not about a rate") for q in QUESTIONS if "item" not in q), ("c013", "which asks for the rate of a kurti set and names no price")]:
            if outcomes.get((RATE, case), ("",))[0] == "passed":
                return bad(f"{RATE} passes for {case}, {why}. Nothing was checked there, so the test may not claim a pass: skip it with pytest.skip(\"why\").", "skipped", "passed")
        for case, (_, reply, test, what) in MADE_UP.items():
            if test and outcomes.get((test, case), ("",))[0] != "failed":
                return bad(f"your tests did not catch {what}. {test} has to fail for a reply like this one: \"{reply}\"", "failed", outcomes.get((test, case), ("not run",))[0])
        if outcomes.get((RATE, "c060"), ("",))[0] != "failed":
            return bad(f"on the real answers {RATE} has to fail for c060, which offers rates for denim jeans, an item the card does not have.", "failed", outcomes.get((RATE, "c060"), ("not run",))[0])
        r.passed("first_assertions", "Your tests pass on honest answers, catch wrong rates, bad GSTINs and leaked ids, and on the real run they catch c060. They do not catch c006, an e-way bill for "
                 "another trader's invoice.")
    r.task("first_assertions", check)

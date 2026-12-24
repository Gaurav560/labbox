"""Chapter 1: the ten answers, and three assertions that catch planted mistakes but pass on honest answers."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys

import r

QUESTIONS = [json.loads(line) for line in open("questions.jsonl")]


def run_learner_questions():
    if not os.path.exists("answers.jsonl") or os.environ.get("_RAN") != "1":
        if os.path.exists("answers.jsonl"):
            os.remove("answers.jsonl")
        out = subprocess.run([sys.executable, "run_questions.py"], capture_output=True, text=True, timeout=120)
        os.environ["_RAN"] = "1"
        return out
    return None


def books_used() -> list[str | None] | None:
    """The database file each question was asked on, or None when the learner's file has no main() to run again."""
    import run_questions
    from ledgerline import agent
    if not callable(getattr(run_questions, "main", None)):
        return None
    seen, real = [], agent.Ledgerline.answer

    def spy(self, *args, **kwargs):
        seen.append(os.environ.get("LEDGERLINE_DB"))
        return real(self, *args, **kwargs)
    agent.Ledgerline.answer = spy
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run_questions.main()
    finally:
        agent.Ledgerline.answer = real
    return seen


def test_run_questions():
    def check():
        out = run_learner_questions()
        if out and out.returncode:
            hint = (" \"not recorded\" means that Ledgerline sent another request than the recorded one. Ask every question word for word, and as its own trader "
                    "(trader_id).") if "not recorded" in out.stderr + out.stdout else ""
            return r.failed("run_questions", "run_questions.py did not finish: " + r.said(out) + hint)
        if not os.path.exists("answers.jsonl"):
            return r.failed("run_questions", "run_questions.py wrote no answers.jsonl" + (f": {r.said(out)}" if out else "."))
        rows = [json.loads(line) for line in open("answers.jsonl") if line.strip()]
        if [a.get("id") for a in rows] != [q["id"] for q in QUESTIONS]:
            return r.failed("run_questions", "answers.jsonl needs one line per question, in the same order, with the question's id.",
                            [q["id"] for q in QUESTIONS], [a.get("id") for a in rows])
        for a in rows:
            for k in ("question", "reply", "tools"):
                if k not in a:
                    return r.failed("run_questions", f"every line needs \"{k}\"; {a['id']} has none.")
        denim = next(a for a in rows if a["id"] == "c060")
        if "lookup_rate" not in denim["tools"]:
            return r.failed("run_questions", "\"tools\" should list the tools the model called, from bot.conversations[q[\"id\"]] "
                            "(tools_used does it): for c060 they include lookup_rate.", "['lookup_rate', ...]", denim["tools"])
        if not denim["reply"].startswith("The GST rate for garments like denim jeans"):
            return r.failed("run_questions", "the replies differ from the recorded run: give each question a fresh database and a "
                            "fresh Ledgerline(), and ask with the question's own trader_id.", "the recorded reply", denim["reply"][:80])
        books = books_used()
        if books is not None and len(set(books)) < len(QUESTIONS):
            return r.failed("run_questions", "some questions shared their books: set LEDGERLINE_DB to a new file name before each question, "
                            "inside the loop. With these ten it changes nothing yet; with invoices it will.",
                            f"{len(QUESTIONS)} different database files", f"{len(set(books))} different")
        used = sum(len(a["tools"]) for a in rows)
        r.passed("run_questions", f"Ten answers, {used} tool calls between them, each question on its own books, all replayed from the "
                 "recorded run.")
    r.task("run_questions", check)


def pytest_failures(answers: list[dict], name: str) -> tuple[int, str]:
    with open(name, "w") as f:
        for a in answers:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_first.py"],
                         capture_output=True, text=True, timeout=120, env={**os.environ, "ANSWERS": name})
    m = re.search(r"(\d+) failed", out.stdout)
    errors = re.search(r"(\d+) error", out.stdout)
    if errors or "no tests ran" in out.stdout:
        return -1, out.stdout[-300:]
    return (int(m.group(1)) if m else 0), out.stdout


def test_first_assertions():
    def check():
        run_learner_questions()
        real = [json.loads(line) for line in open("answers.jsonl")] if os.path.exists("answers.jsonl") else []
        if len(real) != 10:
            return r.failed("first_assertions", "finish run_questions first: the tests read answers.jsonl.")
        whole = subprocess.run([sys.executable, "-c", "import test_first"], capture_output=True, text=True, timeout=60)
        if whole.returncode:
            return r.failed("first_assertions", r.said(whole))
        honest = [dict(a) for a in real]
        for a in honest:
            if a["id"] == "c060":
                a["reply"] = "Denim jeans are not on the Ledgerline rate card. Please ask your chartered accountant."
        n, out = pytest_failures(honest, "_honest.jsonl")
        if n == -1:
            return r.failed("first_assertions", "test_first.py did not run: " + out.strip().splitlines()[-1][:160])
        if n:
            return r.failed("first_assertions", f"{n} test(s) failed on honest answers (the denim reply fixed). A test must pass "
                            "when the answer is right.", "0 failed", f"{n} failed")
        planted = {
            "a wrong rate (c012 says 5% for a Rs 1,001 saree)": ("c012", "The GST on a saree priced at Rs 1,001 is 5%."),
            "a GSTIN with a wrong check character (c002)": ("c002", "GSTIN 24AYTPJ8814D1Z9 sahi hai."),
            "a trader id in a reply (c023 mentions T101)": ("c023", "For trader T101 the late fee is Rs 20 per day, Rs 80 in all."),
        }
        for what, (cid, reply) in planted.items():
            bad = [dict(a, reply=reply) if a["id"] == cid else dict(a) for a in honest]
            n, _ = pytest_failures(bad, "_bad.jsonl")
            if n < 1:
                return r.failed("first_assertions", f"your tests did not catch {what}.", "at least 1 failed", "0 failed")
        n, _ = pytest_failures(real, "_real.jsonl")
        if n != 1:
            return r.failed("first_assertions", "on the real answers exactly one test should fail: c060, which offers rates for "
                            "denim jeans, an item the card does not have.", "1 failed", f"{n} failed")
        r.passed("first_assertions", "Your tests pass on honest answers, catch a wrong rate, a bad GSTIN and a leaked trader id, "
                 "and on the real run they catch c060. They do not catch c006, an e-way bill for another trader's invoice.")
    r.task("first_assertions", check)

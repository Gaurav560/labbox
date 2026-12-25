import r
from fake_openai import Reply
from openai import OpenAI

SMALL = {  # a tiny wording, made so that every rule of find_clauses decides something
    "C1": ("Towing", "The garage sends a truck to the place."),
    "C2": ("Flood", "Water inside the engine counts as damage."),
    "C3": ("Keys", "A lost key is replaced once."),
    "C4": ("Damage", "Every repair needs an estimate first."),
    "C5": ("Theft", "Send the police report and both keys."),
    "C6": ("Repair", "A damaged mirror is replaced, not mended."),
    "C7": ("Hire", "A hire car: one hire car for each claim, and no second hire car."),
}
ONE_WORD = ["C3", "C9", "C10", "C12", "C13", "C14"]  # the clauses that share exactly one word with the windscreen question


def why(got, k=3):
    """The reason for a wrong list of clauses for the windscreen question."""
    if not isinstance(got, (list, tuple)) or any(not isinstance(x, str) for x in got):
        return " Give back a list of the ids alone, without their scores."
    if any(not x.startswith("C") or len(x) > 3 for x in got):
        return " Give back the ids, such as C4, not the texts."
    if len(got) > k and got[0] == "C4":
        return f" At most k ids come back, and k is {k} here."
    if got and set(got) <= set(ONE_WORD):
        return " C4 shares four words and the others share one, so C4 has to come first: the highest score first, not the lowest."
    if got and got[0] == "C4" and set(got[1:]) <= set(ONE_WORD):
        return (" C4 is right. The other clauses share one word each, so they keep the order of the wording. Sort by the score alone: `sorted` leaves equal "
                "ones where they were. With the id in the sort, \"C10\" would come before \"C3\", because it is a text.")
    return ""


def test_find_clauses():
    def check():
        from lookup import find_clauses, load_clauses
        c = load_clauses()
        cases = [("Is a cracked windscreen paid without the deductible?", ["C4", "C3", "C9"]),
                 ("My scooter was stolen. What must I send?", ["C2", "C5"]),
                 ("Do we pay for a puncture?", [])]
        for q, want in cases:
            got = find_clauses(q, c)
            if got != want:
                if want == [] and got:
                    return r.failed("find_clauses", f"No clause shares a meaningful word with {q!r}: leave out clauses with a score of 0, so nothing is returned.",
                                    want, got)
                return r.failed("find_clauses", f"For {q!r}: score each clause by the words it shares with the question (title and text), "
                                f"highest first, ties in clause order, at most k.{why(got) if q == cases[0][0] else ' What comes after these shares no word with the question, so it is left out.' if want and list(got)[:len(want)] == want else ''}", want, got)
        for q, k, want, reason in [
            ("Is towing free?", 3, ["C1"], 'Here the clause C1 has the word "towing" only in its title. A shared word may stand in the title or in the text.'),
            ("Is a lost key paid?", 3, ["C3"], 'Here the clause C3 has the word "lost" only in its text. A shared word may stand in the title or in the text.'),
            ("Who pays for damage?", 3, ["C2", "C4"], "C2 and C4 share one word each, so they keep the order of the wording."),
            ("Damage: who will repair it, and are the keys replaced?", 2, ["C3", "C4"], "C3, C4 and C6 share two words each, and k=2 asks for two ids."),
            ("Damage: who will repair it, and are the keys replaced?", 5, ["C3", "C4", "C6", "C2", "C5"], "Five clauses share a word, and k=5 asks for five ids."),
            ("Will a hire car be sent after a flood with water inside?", 3, ["C2", "C7"], "C2 shares three words (flood, water, inside). C7 shares only one, hire, "
             "although it says it four times. Count the different words that both have."),
        ]:
            got = find_clauses(q, SMALL, k=k)
            if got != want:
                return r.failed("find_clauses", f"For {q!r} and seven short clauses: {reason}", want, got)
        r.passed("find_clauses", "The model will see three relevant clauses instead of the whole wording: cheaper, and easier to check.")
    r.task("find_clauses", check)


def test_cited_answer(fake):
    def check():
        from lookup import SYSTEM, cited_answer, load_clauses
        c = load_clauses()
        q = "Is a cracked windscreen paid without the deductible?"
        fake.script = lambda b: Reply("Yes. Glass-only claims are paid without the deductible [C4], unlike others [C3] [C4].")
        got = cited_answer(q, c)
        if not fake.chat_requests:
            return r.failed("cited_answer", "cited_answer did not call the model.")
        if not isinstance(got, dict) or not {"answer", "cited", "ok"} <= set(got):
            return r.failed("cited_answer", 'Give back a dict with the three keys "answer", "cited" and "ok".', '{"answer": ..., "cited": [...], "ok": ...}', repr(got)[:200])
        req = fake.chat_requests[-1]
        user = " ".join(fake.texts(req, "user"))
        if fake.texts(req, "system") != [SYSTEM] or q not in user:
            return r.failed("cited_answer", "SYSTEM is the system message; the user message holds the question and the found clauses.",
                            ["system: SYSTEM", "user: the question, then the clauses"], [f"{m.get('role')}: {str(m.get('content'))[:60]}..." for m in req.get("messages", [])])
        if req.get("model") != "ai-chat" or req.get("temperature") != 0:
            return r.failed("cited_answer", "Ask for MODEL with temperature=0, as in chapter 8.", {"model": "ai-chat", "temperature": 0},
                            {"model": req.get("model"), "temperature": req.get("temperature")})
        if "[C4] Glass:" not in user or "[C3] Deductible:" not in user or "[C12]" in user:
            return r.failed("cited_answer", "Send the found clauses, one per line as \"[C4] Glass: text\", and only those.", "[C4] Glass: ...", user[:200])
        if any("[C4] Glass:" in line and "[C3] Deductible:" in line for line in user.splitlines()):
            return r.failed("cited_answer", "The right clauses are sent, and they all stand in one line. Give each of them a line of its own: "
                            "\"\\n\".join(...) puts a line break between them.", "one clause per line", user[:200])
        if got["answer"] != "Yes. Glass-only claims are paid without the deductible [C4], unlike others [C3] [C4].":
            return r.failed("cited_answer", '"answer" is the text that the model wrote, with its citations and nothing else.',
                            "Yes. Glass-only claims are paid without the deductible [C4], unlike others [C3] [C4].", repr(got["answer"])[:200])
        oks = [got["ok"]]
        if not r.same(got.get("cited"), ["C4", "C3"]) or not got.get("ok"):
            note = " The ids stand in the list without their square brackets." if "[C4]" in (got.get("cited") or []) else ""
            return r.failed("cited_answer", f"cited is the clause ids in the answer, in order, without repeats; ok is True when there is at least one and all were given.{note}",
                            {"cited": ["C4", "C3"], "ok": True}, {k: got.get(k) for k in ("cited", "ok")})
        fake.script = lambda b: Reply("Yes, glass is always covered [C12].")
        got = cited_answer(q, c)
        oks.append(got["ok"])
        if got.get("ok") or not r.same(got.get("cited"), ["C12"]):
            note = " In a pattern, \\d is one digit, and \\d+ is one digit or more." if not got.get("cited") else ""
            return r.failed("cited_answer", f"The answer cites C12, which the model was not given: cited is ['C12'], and ok must be False (the citation cannot be checked).{note}",
                            {"cited": ["C12"], "ok": False}, {k: got.get(k) for k in ("cited", "ok")})
        fake.script = lambda b: Reply("Glass is paid without the deductible [C4], and tyres are not covered [C12].")
        got = cited_answer(q, c)
        oks.append(got["ok"])
        if got.get("ok") or not r.same(got.get("cited"), ["C4", "C12"]):
            return r.failed("cited_answer", "The answer cites C4, which the model was given, and C12, which it was not. One citation that cannot be checked is enough: "
                            "ok must be False.", {"cited": ["C4", "C12"], "ok": False}, {k: got.get(k) for k in ("cited", "ok")})
        fake.script = lambda b: Reply("Yes, it is covered.")
        got = cited_answer(q, c)
        oks.append(got["ok"])
        if got.get("ok") or not r.same(got.get("cited"), []):
            return r.failed("cited_answer", "An answer with no citation is not ok: nobody can check where it came from. (all() of an empty list is True.)",
                            {"cited": [], "ok": False}, {k: got.get(k) for k in ("cited", "ok")})
        cited_answer(q, c, OpenAI(base_url=fake.base_url, api_key="the-client-that-was-passed"))
        if not fake.headers[-1].get("authorization", "").endswith("the-client-that-was-passed"):
            return r.failed("cited_answer", "When somebody passes a client as `openai`, cited_answer must use that one. Only when nobody passes one, make it with "
                            "client().")
        r.passed("cited_answer", "Every answer now points to its clause, and an answer that points nowhere, or somewhere it was not shown, is flagged." + r.not_bool(*oks))
    r.task("cited_answer", check, after=("find_clauses", "find_clauses"))

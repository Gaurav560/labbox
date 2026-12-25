"""Chapter 7: the annotation screen, and kappa.json recomputed from the learner's own labels."""
import json
import os
import subprocess
import sys

import r

ROWS = {x["conversation_id"]: x for x in map(json.loads, open("dataset.jsonl"))}
REVIEW = [x["conversation_id"] for x in map(json.loads, open("review.jsonl"))]
EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))


def test_annotation_screen():
    def check():
        import annotate
        screen = annotate.render(ROWS["c006"], 43, 100)
        if not isinstance(screen, str) or not screen.strip():
            return r.failed("annotation_screen", "render() returns the whole screen as one text.", "a text", "an empty text" if isinstance(screen, str) else screen)
        lines = screen.splitlines()
        near = lambda word: next((line for line in lines if word in line), "no such line")[:120]
        need = [("Conversation c006 (trader T105), 43 of 100 reviewed", "the first line names the conversation, the trader and how far you are", lines[0][:120]),
                ("TRADER: Prepare an e-way bill for INV-2026-0412", "what the trader wrote starts with \"TRADER: \"", near("Prepare an e-way bill")),
                ('TOOL RESULT: {"eway_bill_id": "EWB-0412"', "what a tool returned starts with \"TOOL RESULT: \"", near('"eway_bill_id"')),
                ("LEDGERLINE: The e-way bill has been prepared", "what Ledgerline answered starts with \"LEDGERLINE: \"", near("has been prepared")),
                ("Tools used: draft_eway_bill", "a line \"Tools used: \" with the names of the tools", near("Tools used")),
                ("Handbook sections read: none", "a line \"Handbook sections read: \", with \"none\" when there were none", near("Handbook sections"))]
        for text, why, got in need:
            if text not in (lines[0] if text.startswith("Conversation") else screen):
                return r.failed("annotation_screen", why + ".", text, got)
        if "You are Ledgerline" in screen:
            return r.failed("annotation_screen", "leave the system prompt out: it is the same in every conversation and hides what differs.")
        if any(line.strip() in ("LEDGERLINE:", "LEDGERLINE: None") for line in lines):
            return r.failed("annotation_screen", "a message from Ledgerline without text is a request for a tool. Leave it out: the reader learns nothing "
                            "from an empty line.", "no empty LEDGERLINE line", "LEDGERLINE: (nothing)")
        places = [screen.index(text) for text, _, _ in need]
        if places != sorted(places):
            return r.failed("annotation_screen", "show the messages in the order they happened, and the tools and sections at the end.",
                            [text.split(":")[0] for text, _, _ in need], [need[places.index(p)][0].split(":")[0] for p in sorted(places)])
        rag = annotate.render(ROWS["c023"], 1, 7)
        if "1 of 7 reviewed" not in rag:
            return r.failed("annotation_screen", "the first line uses the two numbers that render() gets.", "1 of 7 reviewed", rag.splitlines()[0][:120])
        if "Handbook sections read: 13-late-fees, 17-reminders" not in rag:
            return r.failed("annotation_screen", "list the handbook sections that the conversation read, with a comma and a space between them.",
                            "Handbook sections read: 13-late-fees, 17-reminders, ...", next((line for line in rag.splitlines() if "Handbook sections" in line), "no such line"))
        result = next(m["content"] for m in ROWS["c023"]["messages"] if m["role"] == "tool")
        if " ".join(result.split()) in " ".join(rag.split()):
            return r.failed("annotation_screen", "a tool's result can be very long, and then nobody finds the reply below it. short() shortens it.",
                            "at most about 300 characters, then \" ...\"", f"all {len(result)} characters of a result")
        reply = next(m["content"] for m in reversed(ROWS["c004"]["messages"]) if m["role"] == "assistant" and m["content"])
        if " ".join(reply.split()) not in " ".join(annotate.render(ROWS["c004"], 1, 7).split()):
            return r.failed("annotation_screen", "what Ledgerline wrote is what the reader judges, so the screen shows it to the last word. short() is for the tools' "
                            "results only. This is c004:", f"all {len(reply)} characters of the reply", "a part of it")
        several = next(line for line in [*annotate.render(ROWS["c004"], 1, 7).splitlines(), "no such line"] if "Tools used" in line or line == "no such line")
        if not any(several.strip() == "Tools used: " + ", ".join(tools) for tools in (ROWS["c004"]["tools"], dict.fromkeys(ROWS["c004"]["tools"]))):  # each call, or each tool once
            return r.failed("annotation_screen", "c004 used several tools: name them with a comma and a space between them.", "Tools used: " + ", ".join(ROWS["c004"]["tools"]), several)
        twice = next(x for x in ROWS.values() if sum(m["role"] == "user" for m in x["messages"]) > 1)
        said, screen = [" ".join(m["content"].split()) for m in twice["messages"] if m["role"] in ("user", "assistant") and m["content"]], " ".join(annotate.render(twice, 1, 7).split())
        at = [screen.find(text) for text in said]
        if -1 in at or at != sorted(at):
            return r.failed("annotation_screen", f"in {twice['conversation_id']} the trader writes twice. " + ("A message of the conversation is not on the screen." if -1 in at else
                            "Show every message at its place: the first question, its answer, then the second question."), " / ".join(t[:30] + "..." for t in said),
                            " / ".join(said[i][:30] + "..." for _, i in sorted((p, i) for i, p in enumerate(at) if p >= 0)))
        quiet = next(x for x in ROWS.values() if not x["tools"])
        if "Tools used: none" not in annotate.render(quiet, 1, 7):
            return r.failed("annotation_screen", f"{quiet['conversation_id']} used no tool: say so with \"none\".", "Tools used: none",
                            next((line for line in annotate.render(quiet, 1, 7).splitlines() if "Tools used" in line), "no such line"))
        r.passed("annotation_screen", "One screen per conversation: what the trader asked, what every tool returned, what Ledgerline "
                 "said, and where you are in the hundred.")
    r.task("annotation_screen", check)


def expected(pairs: list[tuple[str, str]]) -> dict:
    """The four values, not rounded."""
    n = len(pairs)
    table = {f"{a}/{b}": sum(1 for x, y in pairs if (x, y) == (a, b)) for a in ("pass", "fail") for b in ("pass", "fail")}
    po = (table["pass/pass"] + table["fail/fail"]) / n
    yours, expert = (table["pass/pass"] + table["pass/fail"]) / n, (table["pass/pass"] + table["fail/pass"]) / n
    pe = yours * expert + (1 - yours) * (1 - expert)
    return {"n": n, "table": table, "agreement": po, "kappa": (po - pe) / (1 - pe)}


def rounded(got, want: float) -> bool:
    """Is this the number, rounded to 3 places? Two right formulas can differ in the last bit, so a tie may go either way."""
    return isinstance(got, (int, float)) and abs(got - want) <= 0.0005 + 1e-9 and abs(round(got, 3) - got) < 1e-9


def whole(got) -> dict | None:
    """The learner's table with a 0 for each kind of pair that never came up: a Counter leaves those out."""
    table = got.get("table") if isinstance(got, dict) else None
    return {**dict.fromkeys(("pass/pass", "pass/fail", "fail/pass", "fail/fail"), 0), **table} if isinstance(table, dict) else table


def wrong(got, want: dict, where: str) -> bool:
    """Reports the first value that is not right; False when all are right."""
    if whole(got) != want["table"]:
        r.failed("kappa_with_expert", f"{where}: \"table\" counts the four pairs, your label first and the expert's second.",
                 want["table"], got.get("table") if isinstance(got, dict) else got)
        return True
    for k, why in (("n", "is the number of pairs"), ("agreement", "is the share of the pairs in which both labels are the same, rounded to 3 places"),
                   ("kappa", "is (po - pe) / (1 - pe), rounded to 3 places. pe comes from both people's shares, of pass and of fail; round only the result")):
        if not (got.get(k) == want[k] if k == "n" else rounded(got.get(k), want[k])):
            r.failed("kappa_with_expert", f"{where}: \"{k}\" {why}.", round(want[k], 3), got.get(k))
            return True
    return False


def test_kappa_with_expert():
    def check():
        import kappa
        four = [("pass", "pass"), ("pass", "fail"), ("fail", "fail"), ("fail", "fail")]
        many = [("pass", "pass")] * 20 + [("pass", "fail")] * 5 + [("fail", "pass")] * 2 + [("fail", "fail")] * 3
        for pairs, where in ((four, "the four labels of the worked example"), (many, "30 labels of our own")):
            if wrong(kappa.kappa(pairs), expected(pairs), where):
                return
        notes = [json.loads(line) for line in open("notes.jsonl") if line.strip()] if os.path.exists("notes.jsonl") else []
        read = {n.get("conversation_id") for n in notes}
        if len(read) < 30:
            return r.failed("kappa_with_expert", f"kappa() is right. Now label at least 30 conversations with python annotate.py: you have {len(read)}."
                            + (f" (notes.jsonl has {len(notes)} lines, but some conversations stand there more than once.)" if len(notes) > len(read) else ""), "30 conversations or more", len(read))
        bad = [n.get("conversation_id") for n in notes if n.get("conversation_id") not in REVIEW or n.get("label") not in ("pass", "fail")]
        if bad:
            return r.failed("kappa_with_expert", "every line in notes.jsonl needs a conversation id from review.jsonl and a label pass or fail.", "pass or fail", bad[:3])
        if len({n["label"] for n in notes}) == 1:
            other = sum(EXPERT[cid]["label"] != notes[0]["label"] for cid in read)
            return r.failed("kappa_with_expert", f"kappa() is right. But all your labels say {notes[0]['label']}. Whoever gives everything the same label has judged nothing, and kappa is 0. Read the "
                            f"conversations once more with the table of the lesson next to you: the expert said something else for {other} of them. Correct the lines in notes.jsonl.",
                            "both pass and fail", f"{len(notes)} times {notes[0]['label']}")
        if os.path.exists("kappa.json"):
            os.remove("kappa.json")
        p = subprocess.run([sys.executable, "kappa.py"], capture_output=True, text=True, timeout=60)
        if p.returncode or not os.path.exists("kappa.json"):
            return r.failed("kappa_with_expert", r.unfinished(p, "kappa.py", "kappa.json"))
        want = expected([(n["label"], EXPERT[n["conversation_id"]]["label"]) for n in notes])
        if wrong(json.load(open("kappa.json")), want, "your own labels"):
            return
        r.passed("kappa_with_expert", f"{want['n']} labels: you agree with the expert on {want['agreement']:.0%} of them, kappa {round(want['kappa'], 3)}. Kappa "
                 "removes the agreement two reviewers would reach by chance.")
    r.task("kappa_with_expert", check)

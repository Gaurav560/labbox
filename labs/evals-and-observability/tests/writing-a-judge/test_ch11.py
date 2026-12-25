"""Chapter 11 (model tasks): the judge's instructions and messages, its train verdicts, and the pairwise comparison with its
records. The verdicts come from the learner's own run through the gateway: the check reads them, it cannot repeat them offline.
What can be tested without a model (the messages, the arithmetic of the two orders) is tested here."""
import json
import os
import re

import r

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/judges/judge_set.json"))}
TRAIN = sorted(i for i, x in ITEMS.items() if x["split"] == "train")
PAIRS = {p["id"]: p for p in json.load(open("/opt/ledgerline/judges/pairs.json"))}


def words(messages) -> str:
    """Everything the judge would read, as plain text."""
    return "\n".join(m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content"), ensure_ascii=False) for m in messages)


def reads(part: str, text: str) -> bool:
    """Whether the judge sees this text word for word: as it is, or inside a JSON object (where a line break is written \\n)."""
    part = part.strip()
    return any(form in text for form in (part, json.dumps(part, ensure_ascii=False)[1:-1], json.dumps(part)[1:-1]))


OPTIONS = r"""["'`]?pass["'`]?[\s,|/]*(?:or)?[\s,|/]*["'`]?fail["'`]?[\s,|/]*(?:or)?[\s,|/]*["'`]?unknown["'`]?"""  # the three words as a bare list
FACTS = ("reference", "context", "fact", "source", "evidence", "handbook", "rate card", "tool", "truth", "material", "document", "provided", "given", "below", "excerpt", "passage", "rule",
         "looked up", "look-up", "lookup", "result", "returned", "data", "information", "card", "knew")


def only_listed(system: str) -> bool:
    """Whether "unknown" stands in the list of the three verdicts and nowhere else, with nothing behind it in the same sentence, and no word that explains it."""
    why, about = r"enough|insufficient|cannot|can't|can not|unable|unsure|not sure|uncertain|unclear|silent|doubt|missing|last one|third", r"unknown|reference|context|fact|source|evidence|document|material|card|handbook|tool|deci|judge|tell|know"
    if any(re.search(why, x) and re.search(about, x) for x in re.split(r"[.\n!?;]", system)):
        return False
    lists = [system[m.end():] for m in re.finditer(OPTIONS, system)]
    return "unknown" not in re.sub(OPTIONS, "", system) and all(not re.search(r"[a-z]", re.split(r"[.\n}]", rest)[0]) for rest in lists)


def headings(judge) -> tuple[str, str, str]:
    """What stands directly in front of the question, the reference and the answer, for an item whose three texts are marks."""
    marks = {"question": "MARK-ONE", "context": "MARK-TWO", "reply": "MARK-THREE"}
    text = "\n".join(words([m]) for m in judge.build_messages({**ITEMS[TRAIN[0]], **marks})[1:])
    return tuple(re.split("MARK-[A-Z]+", text[:text.find(mark)])[-1].lower() for mark in marks.values())


SECRETS = {"human": ("THE-EXPERTS-LABEL", "the expert's own label"), "critique": ("THE-EXPERTS-NOTE", "the expert's own critique"),
           "source": ("WHERE-IT-CAME-FROM", "the source of the answer, and an altered answer is always a fail"),
           "id": ("THE-ITEMS-ID", "the item's id, and an id that ends in x is always a fail")}


def test_rate_card_judge():
    def check():
        import judge
        system = str(judge.SYSTEM).lower().replace("\u2019", "'")
        if not system.strip():
            return r.failed("rate_card_judge", "SYSTEM is empty. The judge's instructions belong there, and build_messages() sends them as the first message.")
        for word, why in (("json", "have the word JSON in it: the call in this file asks for a JSON answer, and the API refuses such a call when its messages do not have that word"), ("critique", "ask for a critique before the verdict, under the name that parse() reads"),
                          ("verdict", "ask for a verdict, under the name that parse() reads"), ("fail", "name the verdicts pass and fail"),
                          ("unknown", "say when the verdict is \"unknown\"")):
            if word not in system:
                return r.failed("rate_card_judge", f"SYSTEM should {why}.")
        if only_listed(system):
            return r.failed("rate_card_judge", "SYSTEM names \"unknown\" as one of the verdicts, but it does not say when to give it. Say it in a sentence: only when the reference does not say enough.")
        if any(re.search(r"\b(use|using|rely on|apply|trust|by|with|from) (your|its) own knowledge", s) and not re.search(r"\b(not|never|no|without|instead|rather|ignore|avoid)\b|n't", s)
               for s in re.split(r"[.\n]", system)):
            return r.failed("rate_card_judge", "SYSTEM tells the judge to use its own knowledge. Ledgerline's rate card and handbook are invented: whoever judges by the real GST law grades with the wrong "
                            "book. The reference decides.")
        if not any(word in system for word in FACTS):
            return r.failed("rate_card_judge", "SYSTEM should say what the reference is: the tool results that Ledgerline had, and the only thing the answer is judged by.")
        for i in TRAIN:
            item = {**ITEMS[i], **{k: mark for k, (mark, _) in SECRETS.items()}}
            messages = judge.build_messages(item)
            if not isinstance(messages, list) or not messages or not all(isinstance(m, dict) and "role" in m for m in messages):
                return r.failed("rate_card_judge", "build_messages(item) returns the list of messages for one call, each a dict with a role and a content.",
                                "[{\"role\": ..., \"content\": ...}, ...]", repr(messages)[:120])
            if messages[0]["role"] not in ("system", "developer") or judge.SYSTEM.strip() not in words(messages[:1]):
                return r.failed("rate_card_judge", "the first message carries your instructions (SYSTEM), with the role system.", "role system", messages[0]["role"])
            told = next((what for mark, what in SECRETS.values() if mark in words(messages)), "")
            if told:
                return r.failed("rate_card_judge", f"your messages show the judge {told}. So it can answer without reading. Give it the question, the reference and "
                                "the answer, and nothing else of the item.")
            text = words(messages[1:])
            for key, what in (("question", "the question"), ("context", "the reference (item[\"context\"])"), ("reply", "the answer (item[\"reply\"])")):
                if not reads(item[key], text):
                    return r.failed("rate_card_judge", f"the judge never sees {what} of {i}: it belongs in the user message, word for word.")
        before = dict(zip(("question", "reference", "answer"), headings(judge)))
        bare = [part for part, text in before.items() if not re.search(r"[^\W\d_]", text)]
        if bare:
            return r.failed("rate_card_judge", f"nothing in front of the {bare[0]} says what it is. The judge reads three texts one after the other and can mix them up: give each a heading of its own, "
                            "or a key of its own in one JSON object.", "a heading in front of each part", "no heading in front of the " + " and the ".join(bare))
        answers, facts = r"answer|reply|response", r"reference|context|facts|tool|card|handbook|source|truth|correct|right|expected"
        if (re.search(answers, before["reference"]) and not re.search(facts, before["reference"]) and re.search(facts, before["answer"]) and not re.search(answers, before["answer"])
                and not re.search(r"check|compar|judge|against|test|grade", before["answer"])):  # "the text to be compared with the reference" is the answer, all right
            return r.failed("rate_card_judge", "two headings are swapped: the reference (item[\"context\"]) stands under the heading of the answer, and the answer (item[\"reply\"]) under the heading of "
                            "the reference.")
        if not os.path.exists("verdicts_train.jsonl"):
            return r.failed("rate_card_judge", "your instructions and messages are ready. Now run python judge.py: it judges the 20 train answers "
                            "with the real model and writes verdicts_train.jsonl.")
        rows = [json.loads(line) for line in open("verdicts_train.jsonl") if line.strip()]
        if sorted(x.get("id") for x in rows) != TRAIN:
            return r.failed("rate_card_judge", "verdicts_train.jsonl needs one verdict per train answer. Did the last run stop half way? Run python judge.py again.",
                            f"{len(TRAIN)} ids", f"{len(rows)} rows")
        bad = [x["id"] for x in rows if x.get("verdict") not in ("pass", "fail", "unknown") or not x.get("critique")]
        if len(bad) > 2:
            return r.failed("rate_card_judge", f"{len(bad)} verdicts cannot be read, {bad[0]} for example. Your instructions must ask for JSON with exactly the two "
                            "names that parse() reads, and a verdict that is one of its three words. Then run python judge.py again.",
                            "critique and verdict", json.dumps(next(x for x in rows if x["id"] == bad[0]), ensure_ascii=False)[:160])
        wrong = [x for x in rows if x["verdict"] != ITEMS[x["id"]]["human"]]
        agree = len(rows) - len(wrong)
        if agree < 15:
            same = {x["verdict"] for x in rows}
            what = (f"it says \"{same.pop()}\" to all twenty" if len(same) == 1 else f"for example {wrong[0]['id']}: the expert says {ITEMS[wrong[0]['id']]['human']}, your judge "
                    f"{wrong[0]['verdict']}, because \"{wrong[0]['critique'][:150]}\"")
            return r.failed("rate_card_judge", f"your judge agrees with the expert on {agree} of the 20 train answers; {what}. Say more exactly in SYSTEM what counts as a failure and what "
                            "does not, then run python judge.py again.", "15 or more", agree)
        order = ("" if not 0 <= system.rfind("\"verdict\"") < system.rfind("\"critique\"") else
                 " One thing to turn round: your JSON has the verdict before the critique, so the judge decides first and explains afterwards.")
        r.passed("rate_card_judge", f"Your judge read 20 train answers and agreed with the expert on {agree}." + (" Read its critiques where it disagreed." if wrong else "")
                 + " The next chapter measures it properly, on answers you did not tune it on." + order)
    r.task("rate_card_judge", check)


def test_pairwise_flips():
    def check():
        import pairwise
        pair, real, said = PAIRS["c008"], pairwise.ask, []
        want = {("A", "B"): ("v1", "v1", False), ("B", "A"): ("v2", "v2", False), ("A", "A"): ("v1", "v2", True), ("B", "B"): ("v2", "v1", True)}
        try:
            for (ab, ba), (first, second, flip) in want.items():
                asked = []

                def ask(client, question, first, second):  # the judge, played by the check: it knows only the order
                    asked.append((question, first, second))
                    return ab if first == pair["a"] else ba
                pairwise.ask = ask
                got = pairwise.compare(None, dict(pair))
                if not isinstance(got, dict) or not got:
                    return r.failed("pairwise_flips", "compare(client, pair) returns an empty record: it should ask the judge and return the fields of the lesson's table.")
                orders = [(a, b) for _, a, b in asked]
                if any(q != pair["question"] for q, _, _ in asked):
                    return r.failed("pairwise_flips", "the judge has to read the trader's question, pair[\"question\"]. ask() gets it right after the client.", pair["question"], next(q for q, _, _ in asked if q != pair["question"]))
                if sorted(orders) != sorted([(pair["a"], pair["b"]), (pair["b"], pair["a"])]):
                    return r.failed("pairwise_flips", "compare should ask the judge about the pair's question twice: once with v1's answer (pair[\"a\"]) first, once with "
                                    "v2's (pair[\"b\"]) first.", "v1 first, then v2 first", ", ".join("v1 first" if a == pair["a"] else "v2 first" for a, _ in orders) or "never asked")
                record = {"id": pair["id"], "ab": ab, "ba": ba, "winner_ab": first, "winner_ba": second, "flip": flip}
                for k, v in record.items():
                    if got.get(k) != v:
                        return r.failed("pairwise_flips", f"the judge says \"{ab}\" when v1 is shown first, and \"{ba}\" when v2 is shown first: then {k} is {v}.", v,
                                        f"the text \"{got[k]}\", not the value" if k == "flip" and isinstance(got.get(k), str) else got.get(k))
        finally:
            pairwise.ask = real
        if not os.path.exists("pairwise.json"):
            return r.failed("pairwise_flips", "compare() is right. Now run python pairwise.py: it asks the real judge about ten pairs, in both orders.")
        data = json.load(open("pairwise.json"))
        rows = data.get("pairs") or []
        if sorted(x.get("id") or "" for x in rows) != sorted(PAIRS):
            return r.failed("pairwise_flips", "pairwise.json needs one record per pair in /opt/ledgerline/judges/pairs.json. Run python pairwise.py again: this file is "
                            "from before your last change.", f"{len(PAIRS)} records with an id", f"{sum('id' in x for x in rows)}")
        for x in rows:
            if x.get("ab") not in ("A", "B") or x.get("ba") not in ("A", "B"):
                return r.failed("pairwise_flips", f"{x.get('id')}: the judge answered something else than A or B. Run python pairwise.py again.", "A or B", (x.get("ab"), x.get("ba")))
            first, second, flip = want[(x["ab"], x["ba"])]
            if (x.get("winner_ab"), x.get("winner_ba"), x.get("flip")) != (first, second, flip):
                return r.failed("pairwise_flips", f"{x['id']} in pairwise.json does not follow from its two answers. Run python pairwise.py again: this file is from before "
                                "your last change.", (first, second, flip), (x.get("winner_ab"), x.get("winner_ba"), x.get("flip")))
        flips = sum(x["flip"] for x in rows)
        if data.get("flips") != flips:
            return r.failed("pairwise_flips", "\"flips\" counts the pairs whose winner changed with the order.", flips, data.get("flips"))
        wins = [sum(x["winner_ab"] == x["winner_ba"] == v for x in rows) for v in ("v1", "v2")]
        r.passed("pairwise_flips", f"{flips} of 10 verdicts changed when the order changed. Only the pairs that one side wins in both orders say anything about the "
                 f"answers: {wins[0]} for v1, {wins[1]} for v2.")
    r.task("pairwise_flips", check)

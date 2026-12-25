import re

import r

SOURCES = [
    {"id": "FM-5.3", "title": "Fighting a ground fire", "text": "Never fight a crown fire.", "rerank": 4.0},
    {"id": "FM-5.1", "title": "The fire season", "text": "15 February to 31 May.", "rerank": 1.0},
]
# For grounded_prompt: four chunks with all the keys that two_stage gives them.
FOUND = [
    {"id": "FM-3.3", "title": "A missing or damaged camera trap", "text": "Photograph the tree and the ground around it, do not touch any marks, and call Vanrai Base by radio at once.", "kind": "manual", "zone": "all", "rerank": 6.4183},
    {"id": "R-0303", "title": "Patrol report R-0303, 2026-03-08, beat B-07", "text": "Gone from its place on the path to the Sambar water hole. The strap was cut. Daily patrols started in this beat.", "kind": "report", "zone": "core",
     "beat": "B-07", "date": "2026-03-08", "rerank": 2.7541},
    {"id": "FM-7.2", "title": "Signs of poaching", "text": "Shots heard at night, strangers on forest roads after closing time, and vultures gathering over one place.", "kind": "manual", "zone": "all", "rerank": -1.8126},
    {"id": "FM-2.3", "title": "The patrol log", "text": "Record the start and end time, the distance walked, and every animal seen.", "kind": "manual", "zone": "all", "rerank": -7.5302},
]
ASKED = "Somebody has stolen a trap. What do we do first?"


def places(piece, text):
    """Every place where a piece stands in the text, as (start, end). Capitals do not matter, nor line breaks between its words."""
    return [m.span() for m in re.finditer(r"[\s>|]+".join(map(re.escape, str(piece).split())), text, re.I)]


def numbers(zone, sources):
    """The whole numbers in a part of the text, without those that belong to a source or to the question."""
    pieces = [ASKED] + [str(value) for s in sources for value in s.values()]
    for piece in sorted(pieces, key=len, reverse=True):
        for start, end in reversed(places(piece, zone)):
            zone = zone[:start] + "\0" + zone[end:]
    return [int(n) for n in re.findall(r"(?<![\d.])\d+(?!\d|\.\d)", zone)]


def layout_problem(text, sources):
    """What the model or the app could not find in this text: (message, expected, actual), or None. Any layout will do."""
    n, first = len(sources), sources[0]
    hole = re.search(r"\{\w+(\[[^\]]*\]|\.\w+)*\}", text)
    if hole:
        return "The curly braces came through as they are, so Python put no value in. The text needs an f before its opening quote.", first["id"], text[max(0, hole.start() - 20):][:60]
    texts = []
    for s in sources:                                             # the texts are the landmarks: long, and each one only once
        spots = places(s["text"], text)
        texts.append(next((spot for spot in spots if not texts or texts[-1] is None or spot[0] >= texts[-1][1]), spots[0] if spots else None))
    missing = [i for i, spot in enumerate(texts) if spot is None]
    if missing:
        s = sources[missing[0]]
        if len(missing) == n and not places(first["id"], text):
            return "There is no source in the text. The model can only answer from what it reads there.", first["text"], text[:120]
        if missing == list(range(1, n)) and not any(places(x["id"], text) for x in sources[1:]):
            return f"Only the first source is in the text, and your function was given {n}. Is the return inside the loop?", f"{n} sources", "1 source"
        if places(" ".join(s["text"].split()[:4]), text):
            return f"The text of source {missing[0] + 1}, {s['id']}, is cut short. The answer can stand in its last sentence, so the model needs the whole text.", s["text"], "only its beginning"
        return f"Source {missing[0] + 1}, {s['id']}, is there without its text. The model answers from the text, not from the title.", s["text"], "no such text"
    if any(b[0] < a[0] for a, b in zip(texts, texts[1:])):
        return "The sources stand in another order than they were given. The best one comes first and gets the number 1, so keep the order of the list.", ", ".join(s["id"] for s in sources), \
            ", ".join(s["id"] for _, s in sorted(zip(texts, sources), key=lambda pair: pair[0]))

    asked = places(ASKED, text)
    if not asked:
        return "The question is not in the text, or not as it was asked.", ASKED, text[-100:]
    if asked[-1][0] < texts[-1][1]:
        return "The question stands before the last source. Put it after all of them, so that it is the last thing the model reads before it answers.", ASKED, text[-100:]

    zones = [text[start:end] for start, end in zip([0] + [spot[1] for spot in texts], [spot[0] for spot in texts] + [asked[-1][0]])]      # before the 1st text, between two, after the last
    for i, s in enumerate(sources):
        near = zones[i:i + 2]                                    # right before the text, or right after it
        for key in ("id", "title"):
            if not any(places(s[key], zone) for zone in near):
                also = " Its title names it, but the titles of the manual do not." if key == "id" and s["id"] in s["title"] else ""
                why = "Without the id, nobody can tell which section a number means." if key == "id" else "The title says what the text is about, and the chunk was found with it."
                far = " It stands in another part of your text, but it belongs right beside its own source." if places(s[key], text) else ""
                return f"Source {i + 1} has no {key} beside its text. {why}{far}{also}", s[key], (zones[i][-80:] + text[texts[i][0]:][:40]).strip()

    before, after = [numbers(zone, sources) for zone in zones[:-1]], [numbers(zone, sources) for zone in zones[1:]]
    want, zero = list(range(1, n + 1)), list(range(n))

    def rows(lists):
        """What stands in the same place beside every source: the last number, the one before it, ... and the first, the second, ..."""
        return [[numbers_[k] for numbers_ in lists] for k in (-1, -2, -3, 0, 1, 2) if all(len(numbers_) >= (k + 1 if k >= 0 else -k) for numbers_ in lists)]
    if want not in rows(before):
        start_at_1 = "The numbers start at 0. The first source is number 1, for the model, for people and for the app: with [0] in an answer, everybody opens the wrong section."
        shown = (zones[0][-60:] + text[texts[0][0]:][:40]).strip()
        if zero in rows(before) or (want not in rows(after) and zero in rows(after)):
            return start_at_1, f"1 with {first['id']}", shown
        if want not in rows(after):
            same = next((row[0] for row in rows(before) + rows(after) if n > 1 and len(set(row)) == 1), None)
            if same is not None:
                return f"All sources have the number {same}. The number has to grow from source to source, or nobody can tell which one an answer means.", ", ".join(map(str, want)), ", ".join([str(same)] * n)
            some = any(before) or any(after)
            return ("The numbers do not run from 1 upwards, one for each source, in the order of the list." if some else "The sources have no numbers. The rules tell the model to cite a number after each fact, so every source needs one."), \
                f"1 with {first['id']}, 2 with {sources[1]['id']}" if n > 1 else f"1 with {first['id']}", shown

    for i, s in enumerate(sources):
        title = (places(s["title"], zones[i]) or [None])[-1]
        between = zones[i][title[1]:] if title else zones[i + 1][:places(s["title"], zones[i + 1])[0][0]]
        if not re.search(r"\n|[^\w\s\0]", between):
            return "The text runs into the title, and nobody can see where the one ends and the other begins. Put the text on a line of its own, or a sign between the two.", \
                f"{s['title']} | {s['text'][:30]}...", (s["title"] + between + s["text"])[:len(s["title"]) + 40] + "..."
    return None


def test_grounded_prompt():
    name = "grounded_prompt"

    def check():
        import fieldbook as fb
        text = ""
        for sources in (FOUND, FOUND[:1]):
            r.trying(f"with {len(sources)} source{'s' if len(sources) > 1 else ''}")
            got = fb.grounded_messages(ASKED, [dict(s) for s in sources])
            if not isinstance(got, list) or len(got) != 2 or not all(isinstance(m, dict) for m in got):
                return r.failed(name, "Return a list of two messages: system, then user. Each is a dict with the keys role and content.", "a list of 2 messages",
                                f"a list of {len(got)}" if isinstance(got, list) else type(got).__name__)
            role, rules = got[0].get("role"), got[0].get("content")
            if role != "system":
                return r.failed(name, "The first message has the role \"system\": the model takes it for its standing instructions.", "system", role)
            if rules == "GROUNDED":
                return r.failed(name, "In quotes, GROUNDED is only a word. It is the name of a text in this file, so write it without quotes.", fb.GROUNDED[:60] + "...", rules)
            if rules == fb.SYSTEM:
                return r.failed(name, "These are the rules of chapter 1, SYSTEM. They ask for ids and know nothing about numbers. Here the first message carries GROUNDED.", "GROUNDED", "SYSTEM")
            if isinstance(rules, str) and rules.startswith(fb.GROUNDED) and rules != fb.GROUNDED:
                return r.failed(name, "The first message is GROUNDED, and then it goes on. The rules stay as they are in the file, and the sources and the question belong in the second message.",
                                "nothing after GROUNDED", rules[len(fb.GROUNDED):].strip()[:80])
            if rules != fb.GROUNDED:
                return r.failed(name, "The content of the first message is GROUNDED, exactly as it stands in the file: it tells the model to cite by number, and to say NOT_FOUND when the sources lack the answer.",
                                fb.GROUNDED[:60] + "...", str(rules)[:60])
            if got[1].get("role") != "user":
                return r.failed(name, "The second message has the role \"user\".", "user", got[1].get("role"))
            text = got[1].get("content")
            if not isinstance(text, str):
                joined = " join makes one text out of a list of pieces." if isinstance(text, list) else ""
                return r.failed(name, f"The content of the user message is one text, with the sources and the question in it.{joined}", "a text", type(text).__name__)
            problem = layout_problem(text, sources)
            if problem:
                return r.failed(name, *problem)
        costs = "score" in text.lower() or "rerank" in text.lower() or str(FOUND[0]["rerank"])[:3] in text
        r.passed(name, "Numbered sources: the model can now point at its evidence, and you can check every claim."
                 + (" One thing to tidy up: the reranker's score goes to the model, too. It says nothing about the question, and every token is paid." if costs else ""))
    r.task(name, check)


def both_keys(got):
    """The two keys that the lesson asks for. A key more does no harm."""
    return {key: got[key] for key in ("answer", "sources") if key in got} if isinstance(got, dict) else got


def wrong_result(got, text, sources):
    """(message, expected, actual) when the result is not the model's text with the ids of all the sources, or None."""
    want = {"answer": text, "sources": [s["id"] for s in sources]}
    if both_keys(got) == want:
        return None
    if not isinstance(got, dict) or not {"answer", "sources"} <= set(got):
        return "Return a dict with two keys, \"answer\" and \"sources\": the model's text, and the ids of all the sources.", want, got
    if type(got["answer"]).__name__.startswith("ChatCompletion"):
        return ("\"answer\" holds the model's whole reply. The text is deeper inside: the first of its choices has a message, and the text is the content of this message.",
                text, type(got["answer"]).__name__)
    if isinstance(got["sources"], list) and any(isinstance(s, dict) for s in got["sources"]):
        return "\"sources\" holds the chunks. Return their ids alone, in the same order.", want["sources"], [s.get("id") if isinstance(s, dict) else s for s in got["sources"]][:3] + ["..."]
    if got["sources"] != want["sources"]:
        return "\"sources\" has the ids of all the sources that the function was given, in the order in which they came: the app needs them to know what [1] and [2] mean.", want["sources"], got["sources"]
    return "\"answer\" is the model's text, just as it came.", text, got["answer"]


def test_refuse_unsure(fake):
    def check():
        from openai import OpenAI
        import fieldbook as fb
        client = OpenAI(default_headers={"X-Client": "given"})
        weak, more = [dict(SOURCES[0], rerank=fb.MIN_RERANK - 1)], []
        for sources, what in (([], "With an empty list of sources"), (weak, "With a best source that scores " + str(fb.MIN_RERANK - 1))):
            r.trying(what[0].lower() + what[1:])
            try:
                got = fb.answer("What is the entry fee for a foreign tourist?", sources, client)
            except IndexError as e:
                return r.failed("refuse_unsure", f"{what}, your function stopped with IndexError: {e}. An empty list has no first source: ask first whether there are any sources, then look at the score of the best.")
            if fake.chat_requests:
                return r.failed("refuse_unsure", f"{what}, the model was called. Return NOT_FOUND before that: no cost, and no invented answer.", "0 calls", f"{len(fake.chat_requests)} call")
            if both_keys(got) != {"answer": fb.NOT_FOUND, "sources": []}:
                return r.failed("refuse_unsure", f"{what}, return {{\"answer\": NOT_FOUND, \"sources\": []}}.", {"answer": fb.NOT_FOUND, "sources": []}, got)
            more += [key for key in got if key not in ("answer", "sources", *more)]
        q = "What should the crew do when the treetops are burning?"
        everyday = [dict(SOURCES[0], rerank=-7.6), dict(SOURCES[1], rerank=-10.2)]          # a real question in everyday words
        exact = [dict(SOURCES[0], rerank=fb.MIN_RERANK), dict(SOURCES[1], rerank=-10.2)]
        for question, sources, text in (("What do I do with the jeep?", everyday, "Open the tailgate first [1]."), (q, SOURCES, "Move the crew to a fire line and wait [1]."),
                                        ("Where may I cook?", exact, "Only at the camp [1]."), (q, SOURCES, fb.NOT_FOUND)):
            fake.reset()
            fake.script = lambda body, text=text: text
            best = sources[0]["rerank"]
            r.trying(f"with a best source that scores {best}")
            got = fb.answer(question, sources, client)
            if len(fake.chat_requests) > 1:
                return r.failed("refuse_unsure", f"The model was called {len(fake.chat_requests)} times for one question. Every call costs: keep the reply of the first one, and take from it what you need.", "1 call",
                                f"{len(fake.chat_requests)} calls")
            if not fake.chat_requests:
                why = (f"A best source that scores exactly {best} is not below MIN_RERANK ({fb.MIN_RERANK}), so the model must be asked." if best == fb.MIN_RERANK else
                       f"A best source of {best} is above MIN_RERANK ({fb.MIN_RERANK}), so the model must be asked, even if another source scores -10.2. Compare the first source's score with MIN_RERANK, not with 0.")
                return r.failed("refuse_unsure", why, "1 call", "0 calls")
            if "x-client" not in fake.headers[-1]:
                return r.failed("refuse_unsure", "The call did not go through the client that your function was given. Use client, as it is, and do not make another one: the caller decides about its settings.")
            req = fake.chat_requests[0]
            if req.get("model") != "lab-chat" or req.get("temperature") != 0:
                return r.failed("refuse_unsure", "Use model \"lab-chat\" with temperature 0.", "lab-chat, 0", f"{req.get('model')}, {req.get('temperature')}")
            if req.get("messages") != list(fb.grounded_messages(question, sources)):
                if req.get("messages") == list(fb.grounded_messages(question, [s for s in sources if s["rerank"] >= fb.MIN_RERANK])):
                    return r.failed("refuse_unsure", "The model did not get all the sources: the ones that score below MIN_RERANK were left out. Only the best source decides, and then all of them go to the model.")
                return r.failed("refuse_unsure", "Send the messages that your grounded_messages builds from this question and all of these sources.")
            wrong = wrong_result(got, text, sources)
            if wrong:
                also = " The model itself found nothing this time, and that changes nothing here: the app decides what it shows." if text == fb.NOT_FOUND else ""
                return r.failed("refuse_unsure", wrong[0] + also, *wrong[1:])
            more += [key for key in got if key not in ("answer", "sources", *more)]
        r.passed("refuse_unsure", "An assistant that knows when it does not know: no source, no answer, and no model call to pay for."
                 + (f" One thing to tidy up: your dict also holds {' and '.join(map(str, more))}. Chapter 13 sends this dict to a phone as it is, and the phone needs only the two." if more else ""))
    r.task("refuse_unsure", check)

import r

SOURCES = [
    {"id": "FM-5.3", "title": "Fighting a ground fire", "text": "Never fight a crown fire.", "rerank": 4.0},
    {"id": "FM-5.1", "title": "The fire season", "text": "15 February to 31 May.", "rerank": 1.0},
]


def head(n, s):
    return f"[{n}] {s['id']}: {s['title']}"


def test_grounded_prompt():
    def check():
        import fieldbook as fb
        q = "What should the crew do when the treetops are burning?"
        got = fb.grounded_messages(q, SOURCES)
        if not isinstance(got, list) or len(got) != 2:
            return r.failed("grounded_prompt", "Return a list of two messages: system, then user.", "a list of 2 messages",
                            f"a list of {len(got)}" if isinstance(got, list) else type(got).__name__)
        if got[0] != {"role": "system", "content": fb.GROUNDED}:
            return r.failed("grounded_prompt", "The system message is GROUNDED: it tells the model to cite by number and to say NOT_FOUND when the sources lack the answer.")
        text = got[1].get("content", "")
        if got[1].get("role") != "user":
            return r.failed("grounded_prompt", "The second message has the role \"user\".", "user", got[1].get("role"))
        if not isinstance(text, str) or not text.startswith("Sources:"):
            return r.failed("grounded_prompt", "The user message is one text that starts with \"Sources:\".", "Sources:", str(text)[:40])
        if "{" in text:
            return r.failed("grounded_prompt", "The curly braces came through as they are, so Python put no value in. The text needs an f before its opening quote.", head(1, SOURCES[0]), text[text.index("{") - 1:][:60])
        places = [text.find(f"{s['id']}: {s['title']}\n{s['text']}") for s in SOURCES]
        if places[0] > places[1] >= 0:
            return r.failed("grounded_prompt", "The sources stand in another order than they were given. The best one comes first and gets the number 1, so keep their order.", head(1, SOURCES[0]), text.split("\n")[2] if text.count("\n") > 1 else text[:80])
        if places[0] >= 0 and places[1] < 0 and SOURCES[1]["id"] not in text:
            return r.failed("grounded_prompt", "Only the first source is in the text, and it was given two. Is the return inside the loop?", head(2, SOURCES[1]), text[:120])
        for n, s in enumerate(SOURCES, start=1):
            want = f"{head(n, s)}\n{s['text']}"
            if want not in text:
                if n == 1 and f"[0] {s['id']}" in text:
                    return r.failed("grounded_prompt", "Number the sources from 1 (enumerate(sources, start=1)): people and models count from 1.", want, text[:80])
                if n == 2 and f"[1] {s['id']}" in text:
                    return r.failed("grounded_prompt", "Two sources have the number 1. The number has to grow from source to source, or nobody can tell which one a [1] in the answer means.", want, text[:120])
                return r.failed("grounded_prompt", "Each source as \"[1] FM-5.3: Fighting a ground fire\" on one line, its text on the next.", want, text[:120])
        if not text.rstrip().endswith(f"Question: {q}"):
            return r.failed("grounded_prompt", "End with \"Question: \" and the question.", f"Question: {q}", text.rstrip()[-60:])
        lines = [line.rstrip() for line in text.rstrip().split("\n")]
        want = ["Sources:", ""] + [line for n, s in enumerate(SOURCES, start=1) for line in (head(n, s), s["text"], "")] + [f"Question: {q}"]
        if lines != want:
            first = next((i for i, (a, b) in enumerate(zip(lines, want)) if a != b), min(len(lines), len(want)))
            if [x for x in lines if x] == [x for x in want if x]:
                return r.failed("grounded_prompt", "The lines are right, the empty lines are not: one empty line after \"Sources:\", one between two sources, and one before \"Question:\".",
                                "line " + str(first + 1) + ": " + (want[first] or "(empty)"), "line " + str(first + 1) + ": " + (lines[first] or "(empty)") if first < len(lines) else "the text ends there")
            return r.failed("grounded_prompt", "The user message holds more or other text than the lesson shows: \"Sources:\", the numbered sources, then the question.",
                            (want[first] or "(an empty line)") if first < len(want) else "nothing more", (lines[first][:80] or "(an empty line)") if first < len(lines) else "nothing more")
        r.passed("grounded_prompt", "Numbered sources: the model can now point at its evidence, and you can check every claim.")
    r.task("grounded_prompt", check)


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

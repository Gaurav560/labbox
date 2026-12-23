import r

SOURCES = [
    {"id": "FM-5.3", "title": "Fighting a ground fire", "text": "Never fight a crown fire.", "rerank": 4.0},
    {"id": "FM-5.1", "title": "The fire season", "text": "15 February to 31 May.", "rerank": 1.0},
]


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
        for n, s in enumerate(SOURCES, start=1):
            want = f"[{n}] {s['id']}: {s['title']}\n{s['text']}"
            if want not in text:
                if f"[{n - 1}] {s['id']}" in text:
                    return r.failed("grounded_prompt", "Number the sources from 1 (enumerate(sources, start=1)): people and models count from 1.", want, text[:80])
                return r.failed("grounded_prompt", "Each source as \"[1] FM-5.3: Fighting a ground fire\" on one line, its text on the next.", want, text[:120])
        if not text.rstrip().endswith(f"Question: {q}"):
            return r.failed("grounded_prompt", "End with \"Question: \" and the question.", f"Question: {q}", text.rstrip()[-60:])
        lines = [line.rstrip() for line in text.rstrip().split("\n")]
        want = ["Sources:", ""] + [line for n, s in enumerate(SOURCES, start=1) for line in (f"[{n}] {s['id']}: {s['title']}", s["text"], "")] + [f"Question: {q}"]
        if lines != want:
            first = next((i for i, (a, b) in enumerate(zip(lines, want)) if a != b), min(len(lines), len(want)))
            if [x for x in lines if x] == [x for x in want if x]:
                return r.failed("grounded_prompt", "The lines are right, the empty lines are not: one empty line after \"Sources:\", one between two sources, and one before \"Question:\".",
                                "line " + str(first + 1) + ": " + (want[first] or "(empty)"), "line " + str(first + 1) + ": " + (lines[first] or "(empty)") if first < len(lines) else "the text ends there")
            return r.failed("grounded_prompt", "The user message holds more or other text than the lesson shows: \"Sources:\", the numbered sources, then the question.",
                            (want[first] or "(an empty line)") if first < len(want) else "nothing more", (lines[first][:80] or "(an empty line)") if first < len(lines) else "nothing more")
        r.passed("grounded_prompt", "Numbered sources: the model can now point at its evidence, and you can check every claim.")
    r.task("grounded_prompt", check)


def test_refuse_unsure(fake):
    def check():
        from openai import OpenAI
        import fieldbook as fb
        client = OpenAI()
        weak = [dict(SOURCES[0], rerank=fb.MIN_RERANK - 1)]
        for sources, what in (([], "With an empty list of sources"), (weak, "With a best source that scores " + str(fb.MIN_RERANK - 1))):
            try:
                got = fb.answer("What is the entry fee for a foreign tourist?", sources, client)
            except IndexError as e:
                return r.failed("refuse_unsure", f"{what}, your function stopped with IndexError: {e}. An empty list has no first source: ask first whether there are any sources, then look at the score of the best.")
            if fake.chat_requests:
                return r.failed("refuse_unsure", f"{what}, the model was called. Return NOT_FOUND before that: no cost, and no invented answer.", "0 calls", f"{len(fake.chat_requests)} call")
            if got != {"answer": fb.NOT_FOUND, "sources": []}:
                return r.failed("refuse_unsure", f"{what}, return {{\"answer\": NOT_FOUND, \"sources\": []}}.", {"answer": fb.NOT_FOUND, "sources": []}, got)
        fake.script = lambda body: "Open the tailgate first [1]."
        low = [dict(SOURCES[0], rerank=-7.6), dict(SOURCES[1], rerank=-10.2)]          # a real question in everyday words
        got = fb.answer("What do I do with the jeep?", low, client)
        if len(fake.chat_requests) != 1:
            return r.failed("refuse_unsure", f"A best source of -7.6 is above MIN_RERANK ({fb.MIN_RERANK}), so the model must be asked, even if another source scores -10.2. "
                            "Compare the first source's score with MIN_RERANK, not with 0.", "1 call", f"{len(fake.chat_requests)} calls")
        fake.reset()
        fake.script = lambda body: "Move the crew to a fire line and wait [1]."
        q = "What should the crew do when the treetops are burning?"
        got = fb.answer(q, SOURCES, client)
        if len(fake.chat_requests) != 1:
            return r.failed("refuse_unsure", "With a good best source, call the model once.", 1, len(fake.chat_requests))
        req = fake.chat_requests[0]
        if req.get("model") != "lab-chat" or req.get("temperature") != 0:
            return r.failed("refuse_unsure", "Use model \"lab-chat\" with temperature 0.", "lab-chat, 0", f"{req.get('model')}, {req.get('temperature')}")
        if req.get("messages") != fb.grounded_messages(q, SOURCES):
            return r.failed("refuse_unsure", "Send the messages that your grounded_messages builds from this question and all of these sources.")
        if got != {"answer": "Move the crew to a fire line and wait [1].", "sources": ["FM-5.3", "FM-5.1"]}:
            return r.failed("refuse_unsure", "Return the model's text and the ids of the sources, in order.",
                            {"answer": "Move the crew ...", "sources": ["FM-5.3", "FM-5.1"]}, got)
        r.passed("refuse_unsure", "An assistant that knows when it does not know: no source, no answer, and no model call to pay for.")
    r.task("refuse_unsure", check)

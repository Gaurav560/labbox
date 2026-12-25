import re

import r
from fake_openai import Reply
from langchain.agents.middleware import before_agent
from langchain.messages import HumanMessage

PATTERN = re.compile(r"\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b")


class RefusedWithAnError(Exception):
    """The guard raises its refusal, and does not give it back."""


@before_agent
def open_gate(state, runtime):
    return None


def test_aadhaar_detector(fake, monkeypatch):
    def check():
        import agent as own
        find_aadhaar = own.find_aadhaar
        for text in ("Aadhaar 4821 3390 1176", "482133901176 is mine, 7305 1182 6649 is my wife's. The bill is number 1234 5678 9012.",
                     "It is 4821 3390 1176. I repeat, 4821 3390 1176.", "Rs 50000 for 12 days"):
            want = [{"type": "aadhaar", "value": m.group(), "start": m.start(), "end": m.end()} for m in PATTERN.finditer(text)]
            got = find_aadhaar(text)
            case = f'the text was "{text}".'
            if got is None:
                return r.failed("aadhaar_detector", f"{case} find_aadhaar gives back None: the return is missing.", want, None)
            got = list(got) if not isinstance(got, (str, dict)) else [got]
            if got == want:
                continue
            if not got:
                return r.failed("aadhaar_detector", f"{case} You found nothing in it.", want, got)
            if any(isinstance(g, str) for g in got):
                return r.failed("aadhaar_detector", f"{case} A text alone does not say where the number stands. The middleware needs a dictionary with type, value, start and end.", want, got)
            if any(isinstance(g, re.Match) for g in got):
                return r.failed("aadhaar_detector", f"{case} These are the matches themselves. Make a dictionary of each one, with type, value, start and end.", want, got)
            if len(got) < len(want):
                return r.failed("aadhaar_detector", f"{case} It has {len(want)} numbers, and you give back {len(got)}. search stops at the first one, and so does a return inside the loop.", want, got)
            if len(got) > len(want):
                return r.failed("aadhaar_detector", f"{case} You give back more than there is to find. AADHAAR knows that the first digit is never 0 or 1.", want, got)
            for mine, right in zip(got, want):
                missing = [k for k in right if k not in mine]
                if missing:
                    names = ", ".join(missing[:-1]) + " and " + missing[-1] if missing[1:] else missing[0]
                    return r.failed("aadhaar_detector", f"{case} In your dictionary {names} {'are' if missing[1:] else 'is'} missing.", right, mine)
                wrong = [k for k in right if mine[k] != right[k]]
                if wrong:
                    why = f"In your dictionary {wrong[0]} is not right."
                    if callable(mine[wrong[0]]):
                        why += " A method was named but not called: the round brackets behind it are missing."
                    elif wrong[0] == "start" and mine["start"] in [w["start"] for w in want]:
                        why += " The same number stands twice in this text, and you give back the first place both times. Each match knows its own place."
                    elif wrong == ["end"] and mine["end"] == right["end"] - 1:
                        why += " It is the place behind the last digit, as in a slice."
                    elif wrong == ["value"]:
                        why += " It is the text exactly as the member wrote it, with its spaces."
                    return r.failed("aadhaar_detector", f"{case} {why}", right, mine)
        fake.script = lambda b: Reply("ok")
        monkeypatch.setattr(own, "length_guard", open_gate)  # this task does not depend on the other one
        own.navin_agent().invoke({"messages": [{"role": "user", "content": "My Aadhaar is 4821 3390 1176."}]})
        sent = " ".join(fake.texts(fake.chat_requests[-1], "user"))
        if "4821" in sent or "3390" in sent:
            return r.failed("aadhaar_detector", "your detector is right, but the number still reached the model. PIIMiddleware in navin_agent must use find_aadhaar, with the strategy mask.", "My Aadhaar is ****1176.", sent)
        r.passed("aadhaar_detector", f'The model was sent "{sent}" The whole number never reached it.')
    r.task("aadhaar_detector", check)


def test_length_guard(fake, monkeypatch):
    def check():
        import agent as own
        from agent import MAX_CHARS, TOO_LONG
        monkeypatch.setattr(own, "find_aadhaar", lambda text: [])  # this task does not depend on the other one
        agent = own.navin_agent()

        def run(*messages):
            fake.script = lambda b: Reply("An answer of the model.")
            try:
                return agent.invoke({"messages": list(messages)})["messages"]
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ == "InvalidUpdateError":
                    return None
                if TOO_LONG in str(e):
                    raise RefusedWithAnError from e
                raise
        ask = lambda text: {"role": "user", "content": text}  # noqa: E731
        long, short = ask("x" * (MAX_CHARS + 1)), ask("What is the onion rate?")

        try:
            result = run(long)
        except RefusedWithAnError:
            return r.failed("length_guard", "an exception ends the whole run, and the member gets an error in place of an answer. Give back a dictionary, as the guard in bus_night.py does.")
        if result is None:
            return r.failed("length_guard", "a guard gives back a dictionary, with the messages to add and where to jump, or None.")
        texts = [m.content for m in result]
        if fake.chat_requests:
            back = own.length_guard.before_agent({"messages": [HumanMessage(long["content"], id="1")]}, None)
            if back is not None and not isinstance(back, dict):
                return r.failed("length_guard", "a guard gives back a dictionary, with the messages to add and where to jump, or None.", "a dictionary", type(back).__name__)
            if back and back.get("jump_to") not in (None, "end"):
                return r.failed("length_guard", "the model was asked all the same, because the agent does not know this place to jump to. It is the word end, in small letters.", "end", back["jump_to"])
            if TOO_LONG in texts and back and back.get("jump_to") == "end":
                return r.failed("length_guard", 'your dictionary says where to jump, but the agent did not know this way, so it went on and asked the model all the same. The line above the function announces the jump: @before_agent(can_jump_to=["end"]).', "no model call", f"{len(fake.chat_requests)} model call")
            if TOO_LONG in texts:
                return r.failed("length_guard", "the refusal was added, but the run went on, and the model was asked all the same. The dictionary also has to say where to jump.", "no model call", f"{len(fake.chat_requests)} model call")
            return r.failed("length_guard", f"a message with {MAX_CHARS + 1} characters still reached the model.", "no model call", f"{len(fake.chat_requests)} model call")
        if texts[-1] != TOO_LONG:
            return r.failed("length_guard", "the member should get the text in TOO_LONG as the answer.", TOO_LONG, texts[-1][:100])
        if result[-1].type != "ai":
            return r.failed("length_guard", "the refusal stands there as if the member had written it. Make an AIMessage of it.", "AIMessage", type(result[-1]).__name__)
        for text, what in [("What is the onion rate?", "a short message"), ("x" * MAX_CHARS, f"a message with exactly {MAX_CHARS} characters")]:
            result = run(ask(text))
            if result is None or not fake.chat_requests or result[-1].content == TOO_LONG:
                return r.failed("length_guard", f"{what} should go through. Only a message with more than {MAX_CHARS} characters is too long.")
        run(long, {"role": "assistant", "content": TOO_LONG}, short)
        if not fake.chat_requests:
            return r.failed("length_guard", "a member sent a long message first and a short one after it, and the short one was refused too. Look only at the newest message, the last one in the list.")
        result = run(short, {"role": "assistant", "content": "Rs 1,850."}, long)
        if fake.chat_requests:
            return r.failed("length_guard", "a member sent a short message first and a long one after it, and the long one went through. Look at the newest message, the last one in the list.")
        r.passed("length_guard", "A message that is too long gets a friendly answer, and the model is not asked.")
    r.task("length_guard", check)

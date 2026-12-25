import json

import r

QUESTION = "When is the office open?"


def test_send_request(fake):
    def check():
        from http_call import SYSTEM, ask
        fake.script = lambda b: "The office is open 9 to 5."
        try:
            ask(QUESTION)
        except Exception:
            if fake.not_json:
                return r.failed("send_request", "the request arrived, but its body is not JSON. Give the dictionary to httpx.post as json=..., not as data=... or content=...")
            if not fake.chat_requests:
                raise  # the request itself broke; an error after a good request belongs to the next task
        if not fake.chat_requests:
            return r.failed("send_request", "ask(...) never called the model. Send the JSON body to url with httpx.post(...).")
        if len(fake.chat_requests) > 1:
            return r.failed("send_request", f"one question sent {len(fake.chat_requests)} requests, and each one is paid for. Keep what httpx.post gives you in a variable: you can look at its status and read its JSON.",
                            1, len(fake.chat_requests))
        body, headers = fake.chat_requests[-1], fake.headers[-1]
        got = headers.get("authorization")
        if got != "Bearer check-key":
            why = "the Authorization header is missing: give httpx.post a headers dictionary with it." if got is None else \
                "there must be one space between the word Bearer and the key." if got.replace(" ", "") == "Bearercheck-key" else \
                "the word Bearer and a space must stand in front of the key." if got == "check-key" else \
                "the Authorization header must be the word Bearer, one space, and the key that was read from the environment (the variable key)."
            return r.failed("send_request", why, "Bearer check-key", got)
        if body.get("model") != "ai-chat":
            return r.failed("send_request", "the body needs the key model with the value ai-chat.", "ai-chat", body.get("model"))
        messages = body.get("messages")
        if messages is None:
            return r.failed("send_request", f"the body has no messages. The names in it are {', '.join(body)}.", "model, messages", ", ".join(body))
        if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
            return r.failed("send_request", "messages must be a list of dictionaries, each with a role and a content.", "a list with two dictionaries", messages)
        roles = [m.get("role") for m in messages]
        if roles != ["system", "user"]:
            why = " For this API the member's role is called user." if "human" in roles else ""
            return r.failed("send_request", "send two messages: the system message first, then the user's question." + why, ["system", "user"], roles)
        if fake.texts(body, "system") != [SYSTEM]:
            return r.failed("send_request", "the content of the system message must be the text in SYSTEM.", SYSTEM[:60] + "...", str(messages[0].get("content"))[:60])
        if fake.texts(body, "user") != [QUESTION]:
            return r.failed("send_request", "the content of the user message must be the question that ask was given.", QUESTION, messages[1].get("content"))
        for code, what in ((429, "too many requests"), (401, "wrong key"), (500, "an error of the server")):
            fake.script = lambda b, code=code, what=what: (code, what)
            try:
                got = ask(QUESTION)
            except (KeyError, IndexError, TypeError) as e:
                return r.failed("send_request", f"the gateway answered with an error ({code}, {what}), and your code went on until it stopped with {type(e).__name__}: {e}. "
                                "That hides the real reason. Call raise_for_status() on the response before you read it, with its round brackets.")
            except (Exception, SystemExit):  # noqa: BLE001
                continue
            why = ("An error must not pass for an answer: let the exception leave ask, and do not catch it here." if isinstance(got, str) and got else
                   "Call raise_for_status() on the response before you read it: it knows every error code.")
            return r.failed("send_request", f"the gateway answered with an error ({code}, {what}), and ask went on as if all was well. {why}", "an exception", repr(got))
        r.passed("send_request", "One HTTP POST with JSON: that is all a chat model API is.")
    r.task("send_request", check)


def test_read_answer(fake):
    def check():
        from http_call import ask
        for text in ["The office is open 9 to 5.", "I do not have the office hours. Please call the office."]:
            fake.script = lambda b, text=text: text
            got = ask(QUESTION)
            if not fake.chat_requests:
                return r.failed("read_answer", "first send the request (the task above): there is no reply to read yet.")
            if got == text:
                continue
            why = "ask must return the text of the answer, and nothing around it."
            if got is None:
                why += " None means that the return is missing."
            elif got == "":
                why += " It still returns an empty text."
            elif isinstance(got, str) and "choices" in got:
                why += " This is the whole reply as one text. Read it as JSON, and go into it name by name."
            elif got == text[0]:
                why += " This is its first letter. A text has positions too, and the [0] at the end is one too many."
            elif got == json.dumps(text):
                why += " The quotes around it are too much."
            elif isinstance(got, str) and got and text.startswith(got):
                why += " The end of it is missing."
            elif isinstance(got, dict) and "choices" in got:
                why += " This is the whole reply. The answer is deeper inside: go into its choices."
            elif isinstance(got, list):
                why += " This is the list of choices. Take its first entry, position 0, and go on from there."
            elif isinstance(got, dict) and "message" in got:
                why += " This is the first choice. Go on into its message."
            elif isinstance(got, dict) and "content" in got:
                why += " This is the message. Only its content is missing."
            return r.failed("read_answer", why, text, got)
        r.passed("read_answer", "JSON in, JSON out, and the answer is one path inside it.")
    r.task("read_answer", check)

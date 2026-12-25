import r


def test_sdk_client(fake):
    def check():
        from openai import OpenAI
        from sdk import client
        c = client()
        if c is None:
            return r.failed("sdk_client", "client() returned None. Return an OpenAI(...) object with the four settings.")
        if not isinstance(c, OpenAI):
            return r.failed("sdk_client", "client() must return an object of the class OpenAI, which is imported at the top of the file.", "OpenAI", type(c).__name__)
        if str(c.base_url).rstrip("/") != fake.base_url:
            return r.failed("sdk_client", "the client must call the address in the environment variable OPENAI_BASE_URL, so that it talks to LabBox's gateway.",
                            fake.base_url, c.base_url)
        if c.api_key != "check-key":
            return r.failed("sdk_client", "the key must be the one in the environment variable OPENAI_API_KEY.")
        seconds = getattr(c.timeout, "read", c.timeout)
        if seconds != 60:
            return r.failed("sdk_client", "the client must give up on a call after 60 seconds: that is the argument timeout.", 60, seconds)
        if c.max_retries != 2:
            return r.failed("sdk_client", "the client must try a failed call up to 2 more times: that is the argument max_retries.", 2, c.max_retries)
        r.passed("sdk_client", "A client with a timeout and retries: a busy gateway costs a short wait, not a crash.")
    r.task("sdk_client", check)


def test_sdk_ask(fake):
    def check():
        from openai import NotFoundError, OpenAI
        from sdk import SYSTEM, ask
        c = OpenAI(base_url=fake.base_url, api_key="key-of-this-check", max_retries=0)  # a client of our own: this task does not wait for the other one
        for question, answer in [("Do you store tomatoes?", "Yes, tomatoes can be stored."), ("Is Sunday free?", "The office is closed on Sundays.")]:
            fake.script = lambda b, answer=answer: answer
            try:
                got = ask(c, question)
            except NotFoundError as e:
                if "/v1/responses" not in str(e):
                    raise
                return r.failed("sdk_ask", "responses is OpenAI's newer way to ask, and the lab's gateway does not offer it. Use chat.completions, as in the lesson.")
            if not fake.chat_requests:
                return r.failed("sdk_ask", "ask(...) never called the model. Use the create method of the client's chat.completions.")
            if len(fake.chat_requests) > 1:
                return r.failed("sdk_ask", f"one question called the model {len(fake.chat_requests)} times, and each call is paid for. Keep the completion in a variable: the text and the usage are both in it.", 1, len(fake.chat_requests))
            if fake.headers[-1].get("authorization") != "Bearer key-of-this-check":
                return r.failed("sdk_ask", "another client made the call, not the one that ask was given. Use its argument openai.")
            body = fake.chat_requests[-1]
            if body.get("model") != "ai-chat":
                return r.failed("sdk_ask", "ask the model ai-chat.", "ai-chat", body.get("model"))
            messages = body["messages"]
            if [m.get("role") for m in messages] != ["system", "user"]:
                return r.failed("sdk_ask", "send two messages: the system message first, then the question.", ["system", "user"], [m.get("role") for m in messages])
            if messages[0].get("content") != SYSTEM:
                return r.failed("sdk_ask", "the content of the system message must be the text in SYSTEM.", SYSTEM[:60] + "...", str(messages[0].get("content"))[:60])
            if messages[1].get("content") != question:
                return r.failed("sdk_ask", "the content of the user message must be the question that ask was given.", question, messages[1].get("content"))
            if not isinstance(got, (tuple, list)) or len(got) != 2:
                return r.failed("sdk_ask", "ask must return two things: the text of the answer, then the usage object.", "(text, usage)",
                                type(got).__name__ if not isinstance(got, (tuple, list, str)) else repr(got)[:200])
            text, usage = got
            if text != answer:
                return r.failed("sdk_ask", "the first value must be the text of the answer: the content of the first choice's message.", answer, repr(text)[:200])
            if getattr(usage, "prompt_tokens", None) != 42:
                why = " This is a dictionary, and main.py reads the names with a dot." if isinstance(usage, dict) else " This is the completion itself. usage is one of its names." if hasattr(usage, "usage") else ""
                return r.failed("sdk_ask", "the second value must be the whole usage object of the completion, so that main.py can read prompt_tokens from it." + why,
                                "an object with prompt_tokens", repr(usage)[:200])
        r.passed("sdk_ask", "Objects instead of dictionaries: the answer and its usage, one dot at a time.")
    r.task("sdk_ask", check)

import r


def test_chat_model(fake):
    def check():
        from app import chat_model
        m = chat_model()
        if m is None:
            return r.failed("chat_model", "chat_model() returned None. Build the model with init_chat_model(...) and return it.")
        if not hasattr(m, "invoke"):
            why = " This is an answer of the model. Whoever calls chat_model wants to ask the questions." if type(m).__name__ == "AIMessage" else ""
            return r.failed("chat_model", "chat_model() must return the model object that init_chat_model builds." + why, "a ChatOpenAI", type(m).__name__)
        m.invoke("Hello")
        if not fake.chat_requests:
            return r.failed("chat_model", "the model did not reach the gateway.")
        body = fake.chat_requests[-1]
        if body.get("model") != "ai-chat":
            return r.failed("chat_model", "the model's name, behind the colon, must be ai-chat, without a space.", "ai-chat", repr(body.get("model")))
        if body.get("temperature") != 0:
            return r.failed("chat_model", "the temperature is not set to the steadiest value. Give init_chat_model temperature=0.", 0, body.get("temperature"))
        if body.get("reasoning_effort") not in (None, "none"):
            return r.failed("chat_model", "with reasoning switched on, the model accepts no temperature, and the real call stops with an error. Leave reasoning_effort out: Navin does not need it.")
        kind = type(m).__name__
        r.passed("chat_model", f"init_chat_model built a {kind if kind.startswith('Chat') else 'model with your settings'}. Another provider in front of the colon, and the rest of the program stays the same.")
    r.task("chat_model", check)


def test_system_message(fake):
    def check():
        from langchain.chat_models import init_chat_model
        from langchain.messages import AIMessage
        from app import SYSTEM, ask
        m = init_chat_model("openai:ai-chat", temperature=0, seed=7)  # a model of our own: this task does not wait for the other one
        for question, answer in [("What can you do?", "I can help with rates, storage and loans."), ("Is the office open?", "Yes, until 17:00.")]:
            fake.script = lambda b, answer=answer: answer
            got = ask(m, question)
            if not fake.chat_requests:
                return r.failed("system_message", "ask(...) never asked the model. Use the model's invoke method.")
            if len(fake.chat_requests) > 1:
                return r.failed("system_message", f"one question asked the model {len(fake.chat_requests)} times, and each time is paid for. It gets both messages in one call, and its reply goes into a variable.", 1, len(fake.chat_requests))
            body = fake.chat_requests[-1]
            if body.get("seed") != 7:
                return r.failed("system_message", "another model was asked, not the one that ask was given. Use its argument model.")
            system, user = fake.texts(body, "system"), fake.texts(body, "user")
            if system != [SYSTEM]:
                return r.failed("system_message", "the model must get Navin's instructions, the text in SYSTEM, as a system message.", [SYSTEM[:60] + "..."], [t[:60] for t in system])
            if user != [question]:
                return r.failed("system_message", "the model must get the question that ask was given as the human message, and nothing else in it.", [question], user)
            if [x["role"] for x in body["messages"]] != ["system", "user"]:
                return r.failed("system_message", "the system message must come first in the list.", ["system", "user"], [x["role"] for x in body["messages"]])
            if isinstance(got, AIMessage):
                return r.failed("system_message", "ask returned the whole AIMessage. Return only its text, the content.", answer, repr(got)[:160])
            if got != answer:
                return r.failed("system_message", "ask must return the text of the answer, and nothing around it." + (" None means that the return is missing." if got is None else ""), answer, got)
        r.passed("system_message", "Messages as objects: SystemMessage, HumanMessage, and an AIMessage back.")
    r.task("system_message", check)

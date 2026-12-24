import r


def test_chat_model(fake):
    def check():
        from app import chat_model
        m = chat_model()
        if m is None:
            return r.failed("chat_model", "chat_model() returned None. Build the model with init_chat_model(...) and return it.")
        if not hasattr(m, "invoke"):
            return r.failed("chat_model", "chat_model() must return the model object that init_chat_model builds.", "a ChatOpenAI", type(m).__name__)
        if getattr(m, "model_name", None) != "ai-chat":
            return r.failed("chat_model", "the model's name, behind the colon, must be ai-chat.", "ai-chat", getattr(m, "model_name", None))
        if getattr(m, "temperature", None) != 0:
            return r.failed("chat_model", "the temperature is not set to the steadiest value. Give init_chat_model temperature=0.", 0, getattr(m, "temperature", None))
        m.invoke("Hello")
        if not fake.chat_requests:
            return r.failed("chat_model", "the model did not reach the gateway.")
        r.passed("chat_model", f"init_chat_model built a {type(m).__name__}. Another provider in front of the colon, and the rest of the program stays the same.")
    r.task("chat_model", check)


def test_system_message(fake):
    def check():
        from langchain.chat_models import init_chat_model
        from langchain.messages import AIMessage
        from app import SYSTEM, ask
        m = init_chat_model("openai:ai-chat", temperature=0)  # a model of our own: this task does not wait for the other one
        for question, answer in [("What can you do?", "I can help with rates, storage and loans."), ("Is the office open?", "Yes, until 17:00.")]:
            fake.script = lambda b, answer=answer: answer
            got = ask(m, question)
            if not fake.chat_requests:
                return r.failed("system_message", "ask(...) never asked the model. Use the model's invoke method.")
            body = fake.chat_requests[-1]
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
                return r.failed("system_message", "ask must return the text of the answer." + (" None means that the return is missing." if got is None else ""), answer, got)
        r.passed("system_message", "Messages as objects: SystemMessage, HumanMessage, and an AIMessage back.")
    r.task("system_message", check)

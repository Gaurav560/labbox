"""Chapter 1: llm.chat() as a plain HTTP call (body, header, usage, errors), and a conversation kept in a list."""
import r
from conftest import Reply, scripted


def test_first_call(fake):
    def check():
        import llm
        llm.USAGE.update({"prompt_tokens": 0, "completion_tokens": 0})
        fake.script = scripted(Reply("A Bauman stretcher.", usage=(30, 7)), Reply("Again.", usage=(5, 2)))
        reply = llm.chat([{"role": "user", "content": "What do we carry a casualty in?"}])
        if not fake.chat_requests:
            return r.failed("first_call", "llm.chat() sent nothing to the model. POST the body to OPENAI_BASE_URL + "
                            "\"/chat/completions\".")
        body = fake.chat_requests[0]
        want = {"model": "ai-chat", "messages": [{"role": "user", "content": "What do we carry a casualty in?"}], "temperature": 0}
        if body != want:
            return r.failed("first_call", "The body should be exactly the model, the messages and temperature 0 (no tools "
                            "key when no tools are given).", want, body)
        if fake.headers[0].get("authorization") != "Bearer check-key":
            return r.failed("first_call", "Send the key as the header Authorization: Bearer <OPENAI_API_KEY>.",
                            "Bearer check-key", fake.headers[0].get("authorization"))
        if not isinstance(reply, dict) or reply.get("content") != "A Bauman stretcher.":
            return r.failed("first_call", "Return choices[0][\"message\"] from the reply: a dict with role and content.",
                            {"role": "assistant", "content": "A Bauman stretcher."}, reply)
        tool = {"type": "function", "function": {"name": "x", "parameters": {"type": "object", "properties": {}}}}
        llm.chat([{"role": "user", "content": "again"}], [tool])
        if fake.chat_requests[1].get("tools") != [tool]:
            return r.failed("first_call", "When tools are given, the body carries them under \"tools\".")
        if llm.USAGE != {"prompt_tokens": 35, "completion_tokens": 9}:
            return r.failed("first_call", "Add each reply's usage counts to USAGE.", {"prompt_tokens": 35, "completion_tokens": 9}, llm.USAGE)
        fake.script = lambda body: 429
        try:
            llm.chat([{"role": "user", "content": "x"}])
            raised = False
        except Exception:  # noqa: BLE001
            raised = True
        if not raised:
            return r.failed("first_call", "An HTTP error (here a 429, too many requests) must raise, not come back as an answer: "
                            "response.raise_for_status().")
        r.passed("first_call", "One POST, one JSON body, one header: that is every chat SDK underneath. Usage counted: 35 in, 9 out.")
    r.task("first_call", check)


def test_history(fake):
    def check():
        import converse
        fake.script = scripted(Reply("Six to eight."), Reply("Four."))
        replies = converse.converse(["On snow?", "And on flat ground?"])
        if replies != ["Six to eight.", "Four."]:
            return r.failed("history", "converse() returns the content of each reply, in order.", ["Six to eight.", "Four."], replies)
        second = fake.chat_requests[1]["messages"] if len(fake.chat_requests) > 1 else None
        want = [{"role": "system", "content": converse.SYSTEM}, {"role": "user", "content": "On snow?"},
                {"role": "assistant", "content": "Six to eight."}, {"role": "user", "content": "And on flat ground?"}]
        if second != want:
            return r.failed("history", "The second call must carry the whole conversation: system, the first question, the "
                            "first answer, then the second question.", want, second)
        r.passed("history", "The second call carried the first question and answer. The model remembers nothing: your "
                 "list is the memory.")
    r.task("history", check)

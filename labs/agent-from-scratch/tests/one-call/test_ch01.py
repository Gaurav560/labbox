"""Chapter 1: llm.chat() as a plain HTTP call (body, header, usage, errors), and a conversation kept in a list."""
import httpx
import r
from conftest import Reply, scripted

FILES = ("llm", "converse")  # the learner's files, loaded before the check begins
ACCIDENTS = (KeyError, IndexError, TypeError, AttributeError)  # errors of code that read an error reply like an answer


def test_first_call(fake, monkeypatch):
    waits, send = [], httpx.HTTPTransport.handle_request

    def handle_request(self, request):
        waits.append((request.extensions.get("timeout") or {}).get("read"))  # seconds until httpx gives up; None is never
        return send(self, request)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle_request)

    def check():
        import llm
        llm.USAGE.update({"prompt_tokens": 0, "completion_tokens": 0})
        fake.script = scripted(Reply("A Bauman stretcher.", usage=(30, 7)), Reply("Again.", usage=(5, 2)))
        reply, trouble = r.attempt(llm.chat, [{"role": "user", "content": "What do we carry a casualty in?"}])
        if not fake.chat_requests:
            if trouble and not fake.refused and "Connect" in trouble:
                trouble += " Take the address from os.environ[\"OPENAI_BASE_URL\"]."
            return r.failed("first_call", trouble or "llm.chat() sent nothing to the model. POST the body to OPENAI_BASE_URL + "
                            "\"/chat/completions\".")
        body = fake.chat_requests[0]
        want = {"model": "ai-chat", "messages": [{"role": "user", "content": "What do we carry a casualty in?"}], "temperature": 0}
        if body != want:
            return r.failed("first_call", "The body should be exactly the model, the messages and temperature 0 (no tools "
                            "key when no tools are given).", want, body)
        if fake.headers[0].get("authorization") != "Bearer check-key":
            return r.failed("first_call", "Send the key as the header Authorization: Bearer <OPENAI_API_KEY>.",
                            "Bearer check-key", fake.headers[0].get("authorization"))
        if trouble:
            return r.failed("first_call", trouble)
        if waits and not 10 <= (waits[0] or 0) <= 60:
            return r.failed("first_call", "Wait for the reply, but at most 60 seconds: timeout=60. When you give no time, httpx gives up "
                            "after 5 seconds without a sign of life, and a model can take longer than that to answer.",
                            "a wait of 60 seconds", "a wait without an end" if waits[0] is None else f"a wait of {waits[0]:g} seconds")
        if not isinstance(reply, dict) or reply.get("content") != "A Bauman stretcher.":
            return r.failed("first_call", "Return the message inside the reply's first choice: a dict with role and content.",
                            {"role": "assistant", "content": "A Bauman stretcher."}, reply)
        tool = {"type": "function", "function": {"name": "x", "parameters": {"type": "object", "properties": {}}}}
        llm.chat([{"role": "user", "content": "again"}], [tool])
        if fake.chat_requests[1].get("tools") != [tool]:
            return r.failed("first_call", "When tools are given, the body carries them under \"tools\".")
        if llm.USAGE != {"prompt_tokens": 35, "completion_tokens": 9}:
            return r.failed("first_call", "Add each reply's usage counts to USAGE.", {"prompt_tokens": 35, "completion_tokens": 9}, llm.USAGE)
        fake.script = lambda body: 429
        try:
            answer = llm.chat([{"role": "user", "content": "x"}])
            return r.failed("first_call", "The server answered 429 (too many requests), and chat() returned as if nothing had "
                            "happened. An HTTP error must stop here: response.raise_for_status().", "an HTTP error", answer)
        except ACCIDENTS as e:
            return r.failed("first_call", "The server answered 429 (too many requests). Your code read that error page like an "
                            f"answer and stopped with {type(e).__name__}: {e}, which hides the real problem. Call "
                            "response.raise_for_status() before you read the reply.")
        except Exception:  # noqa: BLE001  (an HTTPStatusError, or an error of the learner's own)
            pass
        r.passed("first_call", "One POST, one JSON body, one header. Usage counted: 35 in, 9 out. And a 429 stops with its own name.")
    r.task("first_call", check)


def test_history(fake):
    def check():
        import converse
        fake.script = scripted(Reply("Six to eight."), Reply("Four."))
        replies, trouble = r.attempt(converse.converse, ["On snow?", "And on flat ground?"])
        if trouble:
            return r.failed("history", trouble)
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

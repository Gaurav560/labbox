"""Chapter 1: llm.chat() as a plain HTTP call (body, header, usage, errors), and a conversation kept in a list."""
import inspect
import re

import httpx
import r
from conftest import Reply, scripted

FILES = ("llm", "converse")  # the learner's files, loaded before the check begins
ACCIDENTS = (KeyError, IndexError, TypeError, AttributeError)  # errors of code that read an error reply like an answer
ERRORS = {429: "too many requests", 401: "the key is not accepted", 500: "an error inside the server"}
ANYWAY = {"stream": False, "n": 1, "top_p": 1, "presence_penalty": 0, "frequency_penalty": 0}  # what the API takes when nothing is said


def advice(function) -> str:
    """How to stop at an HTTP error. A call without its brackets does nothing at all, and that is easy to overlook."""
    try:
        bare = re.search(r"raise_for_status\b(?!\s*\()", re.sub(r"#.*", "", inspect.getsource(function)))
    except (OSError, TypeError):
        bare = None
    return ("Your line response.raise_for_status has no brackets. The name alone calls nothing; with () behind it, it does its work."
            if bare else "Call response.raise_for_status() before you read the reply.")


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
        talk = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "What do we carry a casualty in?"}]
        reply, trouble = r.attempt(llm.chat, [dict(m) for m in talk])
        if not fake.chat_requests:
            if trouble and not fake.refused and ("Connect" in trouble or "UnsupportedProtocol" in trouble):
                trouble += " Take the address from os.environ[\"OPENAI_BASE_URL\"]."
            return r.failed("first_call", trouble or "llm.chat() sent nothing to the model. POST the body to OPENAI_BASE_URL + "
                            "\"/chat/completions\".")
        body = fake.chat_requests[0]
        spare = [k for k in body if k in ANYWAY and body[k] == ANYWAY[k]]  # they change nothing: the pass message names them
        if {k: v for k, v in body.items() if k not in ("messages", *spare)} != {"model": "ai-chat", "temperature": 0}:
            return r.failed("first_call", "The body should be exactly the model, the messages and temperature 0 (no tools "
                            "key when no tools are given).", {"model": "ai-chat", "messages": talk, "temperature": 0}, body)
        if body.get("messages") != talk:
            return r.failed("first_call", "The body must carry the messages just as chat() was given them: all of them, in the same order. Here "
                            "there were two.", talk, body.get("messages"))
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
        if (llm.USAGE.get("prompt_tokens"), llm.USAGE.get("completion_tokens")) != (35, 9):  # a counter of the learner's own may stand beside the two
            return r.failed("first_call", "Add each reply's usage counts to USAGE.", {"prompt_tokens": 35, "completion_tokens": 9}, llm.USAGE)
        for status, meaning in ERRORS.items():
            fake.script = lambda body, status=status: status
            try:
                answer = llm.chat([{"role": "user", "content": "x"}])
                return r.failed("first_call", f"The server answered {status} ({meaning}), and chat() returned as if nothing had happened. "
                                f"Every HTTP error must stop the program here. {advice(llm.chat)}", "an HTTP error", answer)
            except ACCIDENTS as e:
                return r.failed("first_call", f"The server answered {status} ({meaning}). Your code read that error page like an answer and "
                                f"stopped with {type(e).__name__}: {e}, which hides the real problem. {advice(llm.chat)}")
            except (Exception, SystemExit):  # noqa: BLE001  (an HTTPStatusError, an error of the learner's own, or sys.exit)
                pass
        r.passed("first_call", "One POST, one JSON body, one header. Usage counted: 35 in, 9 out. And an HTTP error stops the program right there."
                 + (f" One thing to tidy up: your body also has {' and '.join(spare)}, with the value that the API takes anyway. You can leave that out."
                    if spare else ""))
    r.task("first_call", check)


def said(messages, system: str) -> str:
    """A conversation in one line: "system | user: On snow? | assistant: Six." The text of SYSTEM itself is left out."""
    if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
        return str(messages)
    return " | ".join("system" if (m.get("role"), m.get("content")) == ("system", system) else f"{m.get('role')}: {m.get('content')}" for m in messages)


def amiss(n: int, got: list, want: list) -> str | None:
    """What is wrong with the messages that call number n carried, or None. The first thing that is missing says the most."""
    pairs = [(m.get("role"), m.get("content")) for m in got]
    if pairs == want:
        return None
    call = f"Call {n} to the model "
    for m in got:
        if not isinstance(m.get("content"), str):
            return call + (f"carried a message whose content is a {type(m.get('content')).__name__}. The content of a message is only its text.")
    if want[0] not in pairs:
        return call + ("had a system message, but its text was not the one in SYSTEM." if any(role == "system" for role, _ in pairs[:1]) else
                       "went out without the system message. Its text is in SYSTEM, and it comes first on every call.")
    for i, (role, content) in enumerate(want[1:-1]):
        if (role, content) in pairs:
            continue
        what = f"question {i // 2 + 1}" if role == "user" else f"the model's own answer to question {i // 2 + 1}"
        other = next((x for x, text in pairs if text == content), None)
        return call + (f"carried {what} with the role {other}. It is a message of the role {role}." if other else
                       f"did not carry {what} any more. The model remembers nothing: what is not in the list, it does not know.")
    if want[-1] not in pairs:
        return call + f"went out before question {n} was in the list."
    return call + "carried more than was said, or not in the order in which it was said."


def test_history(fake):
    def check():
        import converse
        questions = ["On snow?", "And on flat ground?", "And at night?"]
        answers = ["Six to eight.", "Four.", "Two more, with lamps."]
        fake.script = scripted(*map(Reply, answers))
        replies, trouble = r.attempt(converse.converse, list(questions))
        if trouble:
            return r.failed("history", trouble)
        want = [("system", converse.SYSTEM)]
        for n, question in enumerate(questions, start=1):
            want.append(("user", question))
            if n <= len(fake.chat_requests):
                sent = fake.chat_requests[n - 1]["messages"]
                why = amiss(n, sent, want)
                if why:
                    return r.failed("history", why, said([{"role": a, "content": b} for a, b in want], converse.SYSTEM), said(sent, converse.SYSTEM))
            want.append(("assistant", answers[n - 1]))
        if len(fake.chat_requests) != 3:
            return r.failed("history", ("" if fake.chat_requests else "converse() did not ask the model at all. ") + "Each question is one call to the "
                            "model. For three questions there must be three calls." + (" (A return inside the loop ends it at the first question.)"
                                                                                       if len(fake.chat_requests) == 1 else ""), 3, len(fake.chat_requests))
        if replies != answers:
            return r.failed("history", "converse() returns the content of each reply, in order.", answers, replies)
        fake.reset()
        fake.script = scripted(Reply("Nine kilos."))
        replies, trouble = r.attempt(converse.converse, ["How heavy is a stretcher?"])
        sent = fake.chat_requests[0]["messages"] if fake.chat_requests else []
        if trouble or len(sent) != 2 or replies != ["Nine kilos."]:
            return r.failed("history", trouble or "converse() was called a second time, for a new conversation, and it still carried the old "
                            "one. A list that is made outside the function, or as the default value of a parameter, is made only once. Make "
                            "your lists inside converse(), before the loop.", "sent: system | user: How heavy is a stretcher? (answers: 1)",
                            f"sent: {said(sent, converse.SYSTEM)} (answers: {len(replies) if isinstance(replies, list) else 'none'})")
        r.passed("history", "The third call carried both earlier questions and both answers. The model remembers nothing: your list is the memory.")
    r.task("history", check)

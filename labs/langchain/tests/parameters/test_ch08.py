import r


def test_steady_model(fake):
    def check():
        from params import steady_model
        m = steady_model()
        if m is None:
            return r.failed("steady_model", "steady_model() returned None. Build the model with init_chat_model(...) and return it.")
        m.invoke("Hello")
        if not fake.chat_requests:
            return r.failed("steady_model", "the model did not reach the gateway.")
        body = fake.chat_requests[-1]
        if body.get("model") != "ai-chat":
            return r.failed("steady_model", "the model's name, behind the colon, must be ai-chat.", "ai-chat", body.get("model"))
        if body.get("temperature") != 0:
            return r.failed("steady_model", "the request does not ask for the steadiest answers. Set the temperature to 0.", 0, body.get("temperature"))
        limit = body.get("max_tokens", body.get("max_completion_tokens"))
        if limit is None:
            return r.failed("steady_model", "no ceiling arrived with the request, so an answer could grow very long. The setting is max_tokens.", 120, None)
        if limit != 120:
            return r.failed("steady_model", "the ceiling must be 120 tokens.", 120, limit)
        r.passed("steady_model", "Temperature 0 for steady answers, and a ceiling on every answer's length and cost.")
    r.task("steady_model", check)


class SlowModel:
    """Stands in for a model that writes slowly: whenever the next piece is asked for, it notes how many pieces were shown by then."""
    pieces = ["", "Rain ", "spoils ", "stored ", "onions."]

    def __init__(self, seen):
        self.seen, self.shown = seen, []

    def stream(self, messages, **_):
        from langchain.messages import AIMessageChunk
        for piece in self.pieces:
            self.shown.append(len([p for p in self.seen if p]))
            yield AIMessageChunk(content=piece)


def test_stream_tokens(fake):
    def check():
        from langchain.chat_models import init_chat_model
        from params import SYSTEM, stream_answer
        m = init_chat_model("openai:ai-chat", temperature=0)  # a model of our own: this task does not wait for the other one
        answer, question = "Rain spoils stored onions, so supply falls.", "Why do prices rise?"
        fake.script = lambda b: answer
        seen = []
        got = stream_answer(m, question, seen.append)
        if not fake.chat_requests:
            return r.failed("stream_tokens", "stream_answer never asked the model. Loop over the model's stream method.")
        body = fake.chat_requests[-1]
        if not body.get("stream"):
            return r.failed("stream_tokens", "the request asked for the whole answer at once. Use the model's stream method, not invoke.")
        if fake.texts(body, "system") != [SYSTEM] or fake.texts(body, "user") != [question]:
            return r.failed("stream_tokens", "the model must get two messages, as in chapter 7: SYSTEM as the system message, then the question.",
                            [SYSTEM[:50] + "...", question], [t[:50] for t in fake.texts(body, "system") + fake.texts(body, "user")])
        if not seen:
            return r.failed("stream_tokens", "on_piece was never called. Call it with the text of every chunk, inside the loop.")
        if not all(isinstance(p, str) for p in seen):
            wrong = next(p for p in seen if not isinstance(p, str))
            return r.failed("stream_tokens", "on_piece must get text. Give it the content of the chunk, not the chunk itself.", "a str", type(wrong).__name__)
        if len([p for p in seen if p]) < 3:
            why = "It got the whole answer in one go." if "".join(seen) == answer else "Your loop ended early: a return belongs behind the loop, not inside it."
            return r.failed("stream_tokens", "call on_piece for every chunk, inside the loop. " + why, "several pieces", seen)
        if "".join(seen) != answer:
            return r.failed("stream_tokens", "the pieces that on_piece got do not make up the answer. Give it only the new text of each chunk, once.", answer, "".join(seen)[:200])
        if got != answer:
            return r.failed("stream_tokens", "return the whole answer as one text: all pieces joined." + (" None means that the return is missing." if got is None else ""), answer, got)
        seen2 = []
        slow = SlowModel(seen2)
        stream_answer(slow, question, seen2.append)
        if slow.shown[1:] != [0, 0, 1, 2, 3][1:]:
            return r.failed("stream_tokens", "the pieces reached on_piece too late: your code asked for the next piece before it showed the last one. Call on_piece inside "
                            "the loop, as soon as a chunk arrives.")
        r.passed("stream_tokens", "Each piece is shown the moment it exists: the member reads while the model writes.")
    r.task("stream_tokens", check)

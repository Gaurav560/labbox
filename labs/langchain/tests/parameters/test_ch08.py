import r


def test_steady_model(fake):
    def check():
        from params import steady_model
        m = steady_model()
        if m is None:
            return r.failed("steady_model", "steady_model() returned None. Build the model with init_chat_model(...) and return it.")
        if not hasattr(m, "invoke"):
            what = {"AIMessage": "an answer of the model. Whoever calls steady_model wants to ask the questions. Give back the model itself",
                    "dict": "a dictionary with the settings. Hand them to init_chat_model, and give back what it builds"}
            return r.failed("steady_model", f"steady_model() gives back {what.get(type(m).__name__, f'a {type(m).__name__}, not a chat model. Give back what init_chat_model(...) builds')}.")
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
        if body.get("reasoning_effort") not in (None, "none"):
            return r.failed("steady_model", "with reasoning switched on, the model accepts no temperature, and the real call stops with an error. Leave reasoning_effort out: Navin does not need it.")
        r.passed("steady_model", "Temperature 0 for steady answers, and a ceiling on every answer's length and cost.")
    r.task("steady_model", check)


def slow_model(seen):
    """A chat model that writes slowly, and a list. Whenever the next piece is asked for, the list gets the number of pieces shown by then."""
    from langchain_core.language_models import BaseChatModel
    from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
    from langchain.messages import AIMessage, AIMessageChunk
    pieces, shown = ["", "Rain ", "spoils ", "stored ", "onions."], []

    class SlowModel(BaseChatModel):
        @property
        def _llm_type(self):
            return "slow"

        def _generate(self, messages, stop=None, run_manager=None, **_):
            return ChatResult(generations=[ChatGeneration(message=AIMessage("".join(pieces)))])

        def _stream(self, messages, stop=None, run_manager=None, **_):
            for piece in pieces:
                shown.append(len([p for p in seen if p]))
                yield ChatGenerationChunk(message=AIMessageChunk(content=piece))

    return SlowModel(), shown


def test_stream_tokens(fake):
    def check():
        from langchain.chat_models import init_chat_model
        from params import SYSTEM, stream_answer
        m = init_chat_model("openai:ai-chat", temperature=0, seed=7)  # a model of our own: this task does not wait for the other one
        answer, question = "Rain spoils stored onions, so supply falls.", "Why do prices rise?"
        fake.script = lambda b: answer
        seen = []
        got = stream_answer(m, question, seen.append)
        if not fake.chat_requests:
            return r.failed("stream_tokens", "stream_answer never asked the model. Loop over the model's stream method.")
        body = next((b for b in fake.chat_requests if b.get("stream")), None)
        if body is None:
            return r.failed("stream_tokens", "the request asked for the whole answer at once. Use the model's stream method, not invoke.")
        if len(fake.chat_requests) > 1:
            return r.failed("stream_tokens", f"the model was asked {len(fake.chat_requests)} times for one answer, and each time costs money. One stream is enough: its pieces are the whole answer.")
        if body.get("seed") != 7:
            return r.failed("stream_tokens", "another model was asked, not the one that stream_answer got. Use its argument model.")
        if [m["role"] for m in body["messages"]] != ["system", "user"] or fake.texts(body, "system") != [SYSTEM] or fake.texts(body, "user") != [question]:
            return r.failed("stream_tokens", "the model must get two messages, as in chapter 7: SYSTEM as the system message, then the question.",
                            [f"system: {SYSTEM[:50]}...", f"user: {question}"], [f"{m['role']}: {str(m.get('content'))[:50]}" for m in body["messages"]])
        if not seen:
            return r.failed("stream_tokens", "on_piece was never called. Call it with the text of every chunk, inside the loop.")
        if not all(isinstance(p, str) for p in seen):
            wrong = next(p for p in seen if not isinstance(p, str))
            return r.failed("stream_tokens", "on_piece must get text. Give it the content of the chunk, not the chunk itself.", "a str", type(wrong).__name__)
        if len([p for p in seen if p]) < 3:
            why = "It got the whole answer in one go." if "".join(seen) == answer else "Your loop ended early: a return belongs behind the loop, not inside it."
            return r.failed("stream_tokens", "call on_piece for every chunk, inside the loop. " + why, "several pieces", seen)
        plain = lambda text: "".join(str(text).split())  # noqa: E731
        if "".join(seen) != answer:
            why = "The spaces are missing: hand on each piece as it came." if plain("".join(seen)) == plain(answer) else "Give it only the new text of each chunk, once."
            return r.failed("stream_tokens", "the pieces that on_piece got do not make up the answer. " + why, answer, "".join(seen)[:200])
        if got != answer:
            why = (" None means that the return is missing." if got is None else " That is still the list of the pieces." if isinstance(got, list) else
                   " A piece brings its own spaces, so nothing belongs between two of them." if isinstance(got, str) and plain(got) == plain(answer) else "")
            return r.failed("stream_tokens", "return the whole answer as one text: all pieces joined." + why, answer, got)
        seen2 = []
        slow, shown = slow_model(seen2)
        stream_answer(slow, question, seen2.append)
        if shown[1:] != [0, 1, 2, 3]:
            return r.failed("stream_tokens", "the pieces reached on_piece too late: your code asked for the next piece before it showed the last one. Call on_piece inside "
                            "the loop, as soon as a chunk arrives.")
        r.passed("stream_tokens", "Each piece is shown the moment it exists: the member reads while the model writes.")
    r.task("stream_tokens", check)

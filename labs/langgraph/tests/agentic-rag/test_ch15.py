import json

import r
from fake_openai import Reply

QUESTION = "The thing on my roof overflows. Is that your problem or mine?"
RULE = "New connections: an application costs Rs 1,500."
BETTER = "roof tank overflow, float valve, who is responsible"


def _state(rewrites=None):
    from langchain.messages import AIMessage, HumanMessage, ToolMessage
    state = {"messages": [HumanMessage(QUESTION), AIMessage("", tool_calls=[{"name": "search_rules", "args": {"query": "overflow"}, "id": "c1"}]),
                          ToolMessage(RULE, tool_call_id="c1")]}
    return state if rewrites is None else {**state, "rewrites": rewrites}


def _told(fake, body) -> str:
    """Everything that reached the model in one request, whichever message carried it."""
    return "\n".join(text for role in ("system", "user", "assistant", "tool") for text in fake.texts(body, role))


def test_grade_documents(fake):
    def check():
        import rag
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        for relevant, rewrites, want, why in [
            (False, None, "rewrite_question", "The text does not answer the question, and no rewrite was tried yet (the state has no rewrites so far)."),
            (False, 0, "rewrite_question", "The text does not answer the question, and no rewrite was tried yet."),
            (False, 1, "answer", "The text does not answer the question, but the one rewrite is used up. A second one would be the start of an endless loop."),
            (True, None, "answer", "The text answers the question, so nothing needs to be rewritten."),
            (True, 1, "answer", "After one rewrite, the text answers the question."),
        ]:
            fake.script = lambda b, value=relevant: Reply.tool("Grade", {"relevant": value}) if b.get("tools") else Reply(json.dumps({"relevant": value}))
            asked = len(fake.chat_requests)
            try:
                got = r.way(rag.grade_documents(r.state(rag.grade_documents, **_state(rewrites))))
            except KeyError as e:
                if e.args[0] != "rewrites":
                    raise
                return r.failed("grade_documents", "Before the first rewrite, the state has no key rewrites yet. A missing count means 0.", want, "KeyError: 'rewrites'")
            if len(fake.chat_requests) == asked and rewrites is None:
                return r.failed("grade_documents", "Nobody judged the text that was found. Ask the model first.", "one call to the model", "no call")
            body = fake.chat_requests[-1]
            if not body.get("response_format") and not body.get("tools"):
                return r.failed("grade_documents", "The model answers in free words here, and words are hard to compare. Ask for an answer in the shape of the class Grade, with structured output as in the meter example: then relevant is true or false.",
                                "an answer in the shape of Grade", "a text")
            if got != want:
                if got == "answer" and not relevant:
                    fake.script = lambda b: Reply.tool("Grade", {"relevant": True}) if b.get("tools") else Reply(json.dumps({"relevant": True}))
                    turned = r.way(rag.grade_documents(r.state(rag.grade_documents, **_state(rewrites)))) == "rewrite_question"
                    why += (" The model said relevant=false, and you went on to answer. With relevant=true you rewrite the question: the two are the wrong way round." if turned
                            else " Your except catches every error and answers. So it hides what went wrong before it, for example a state that has no key rewrites yet." if r.catches_all(rag.grade_documents)
                            else " The model said relevant=false, and you went on to answer. An if on the whole answer object is always true: look at its field relevant.")
                return r.failed("grade_documents", why, repr(want), r.node(got))
        told = _told(fake, body)
        if rag.GRADE not in told:
            return r.failed("grade_documents", "The way is right, but the model did not get the instruction in GRADE.", "GRADE, the question and the text", told or "nothing")
        missing = [name for name, text in (("the question", QUESTION), ("the text that was found", RULE)) if text not in told]
        if missing:
            return r.failed("grade_documents", f"The model judges a text against a question, and {' and '.join(missing)} did not reach it.",
                            "GRADE, the question and the text", told)
        r.passed("grade_documents", "The search result is checked before anyone answers from it.")
    r.task("grade_documents", check)


def test_rewrite_question(fake, monkeypatch):
    def check():
        from langgraph.errors import GraphRecursionError
        import rag
        fake.reset()
        name = "rewrite_question"
        fake.script = lambda b: Reply(BETTER)
        for rewrites in (None, 1):
            try:
                update = rag.rewrite_question(r.state(rag.rewrite_question, **_state(rewrites)))
            except KeyError as e:
                if e.args[0] != "rewrites":
                    raise
                return r.failed(name, "Before the first rewrite, the state has no key rewrites yet. A missing count means 0.", "rewrites: 1", "KeyError: 'rewrites'")
            except ValueError as e:  # Pydantic's ValidationError is one
                if "HumanMessage" not in str(e):
                    raise
                return r.failed(name, "The model's answer is a whole message object, and a HumanMessage needs text. The text of an answer is in its .content.", BETTER, "the whole answer object")
            if not fake.chat_requests:
                return r.failed(name, "The model was not asked. It should put the question into the rulebook's words.", "one call to the model", "no call")
            said = r.messages(update)
            if not said:
                return r.failed(name, "The model wrote a better search, and it is not in the update. Add it under messages, or the next search is the same as the first.", BETTER, update)
            if r.text(said[-1]) != BETTER:
                return r.failed(name, "The new message should hold the text that the model wrote, and nothing else.", BETTER, r.text(said[-1]))
            if said[-1].type != "human":
                return r.failed(name, "The rewritten question should be a human message. The model answers those, so it searches again.", "human", said[-1].type)
            count = (rewrites or 0) + 1
            if update.get("rewrites") != count:
                return r.failed(name, "The new question is there, but the rewrite is not counted. Without the count, the loop never ends.", f"rewrites: {count}", f"rewrites: {update.get('rewrites', 'not in the update')}")
        told = _told(fake, fake.chat_requests[-1])
        if rag.REWRITE not in told:
            return r.failed(name, "The model did not get the instruction in REWRITE.", "REWRITE and the question", told or "nothing")
        if QUESTION not in told:
            return r.failed(name, "The citizen's question did not reach the model, so it had nothing to rewrite.", "REWRITE and the question", told)

        # The whole graph, with a grade that never fits: search, rewrite, search again with the new words, answer.
        monkeypatch.setattr(rag, "grade_documents", lambda state: "answer" if r.value(state, "rewrites", 0) else "rewrite_question")
        fake.reset()

        def script(b):
            if b.get("tools"):
                return Reply.tool("search_rules", {"query": fake.texts(b, "user")[-1]})
            return Reply(BETTER if rag.REWRITE in _told(fake, b) else "I will ask a person at the desk.")

        fake.script = script
        try:
            state = rag.build_graph().invoke({"messages": [("user", QUESTION)]}, {"recursion_limit": 20})
        except GraphRecursionError:
            return r.failed(name, "The graph searched and rewrote again and again. The count of rewrites did not grow in the state.", "two searches, then an answer", "no end after 20 steps")
        searches = [m.tool_calls[0]["args"]["query"] for m in state["messages"] if m.type == "ai" and m.tool_calls]
        if searches != [QUESTION, BETTER]:
            return r.failed(name, "In the whole graph, the second search should use the rewritten question.", [QUESTION, BETTER], searches)
        r.passed(name, "A vague question became a search the rulebook can match, once.")
    r.task("rewrite_question", check)

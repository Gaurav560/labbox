import json
import re
from types import ModuleType

import r
from fake_openai import Reply

QUESTION = "My number is 98220. Will someone be here tomorrow morning?"
STATUS = "T-4471: crew assigned; East zone crew 2; Wednesday 8:00 to 11:00"


def _parts(fake, body) -> list[str]:
    """The texts that reached the model in one request. It does not matter which message holds what: the model reads all of them."""
    return [text for m in body["messages"] if m["role"] in ("system", "developer", "user") for text in fake.texts({"messages": [m]}, m["role"])]


def _what_the_model_got(fake, bodies, check: str, sentences: list[str]) -> str:
    """"" when CHECK and both texts reached the model, each text with a word in front of it that says what it is; else the
    reason. One call for the whole answer is the usual way, one call for each sentence is right too."""
    asked = [_parts(fake, body) for body in bodies]
    if not any(check in part for parts in asked for part in parts):
        return "The model did not get the instructions in CHECK."
    lost = [name for name, wanted in (("the tool results", [STATUS]), ("the answer", [s.rstrip(".!") for s in sentences]))
            if not all(any(text in part for parts in asked for part in parts) for text in wanted)]
    if lost:
        return f"The model compares two texts, and {' and '.join(lost)} did not reach it."
    whole = [parts for parts in asked if any(check in part for part in parts) and any(STATUS in part for part in parts)]
    alone = [s for s in sentences if not any(s.rstrip(".!") in part for parts in whole for part in parts)]
    if alone:
        return f'The model cannot compare this sentence with anything: "{alone[0]}" Every call that labels a sentence has to carry CHECK and the tool results too.'
    for parts in whole:
        first = next((s.rstrip(".!") for s in sentences if any(s.rstrip(".!") in part for part in parts)), None)
        if first is None:
            continue
        above = {}
        for text in (STATUS, first):  # what stands in front of each text, in its own message
            before = next(part for part in parts if text in part).split(text)[0]
            for other in (check, STATUS, *sentences):
                before = before.split(other)[-1] if other.rstrip(".!") != text else before
            above[text] = before.lower()
        if any(sum(c.isalpha() for c in before) < 3 for before in above.values()):
            return "The model gets two texts, and nothing says which one is the answer and which one the tools gave. Write above each what it is."
        if re.search("tool|result", above[first]) and "answer" not in above[first] and "answer" in above[STATUS] and not re.search("tool|result", above[STATUS]):
            return "The two headings have changed places: the answer stands under the one for the tool results."
    return ""


def test_check_claims(fake):
    def check():
        import reflection
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        verdict = []

        def script(body):  # labels for the sentences in this request, in whichever way the form was asked for: a schema, or a tool
            told = "\n".join(_parts(fake, body))
            labels = {"sentences": [{"text": t, "kind": k} for t, k in verdict if t.rstrip(".!") in told]}
            return Reply.tool(fake.tool_names(body)[0], labels) if body.get("tools") else Reply(json.dumps(labels))
        fake.script = script
        crew, back, dark, help_ = ("The crew visits Wednesday 8:00 to 11:00.", "Your water will be back tomorrow.",
                                   "Please keep some water in a bucket.", "Happy to help!")
        unknown = "I do not know when the water will be back."
        for sentences, want, why in [
            ([(crew, "from_tools"), (back, "new_claim"), (help_, "courtesy")], [back],
             "The model labelled three sentences, one of them new_claim. check should return a list with the text of that sentence, and nothing else."),
            ([(crew, "from_tools"), (unknown, "unknown"), (help_, "courtesy")], [],
             "No sentence was labelled new_claim. An honest \"I do not know\" and a friendly closing are fine, so there is no problem: an empty list."),
            ([(back, "new_claim"), (unknown, "unknown"), (dark, "new_claim")], [back, dark],
             "Two sentences were labelled new_claim. The list should have both, in the order of the answer."),
        ]:
            verdict[:] = sentences
            asked = len(fake.chat_requests)
            try:
                got = reflection.check(" ".join(t for t, _ in sentences), STATUS)
            except AttributeError as e:
                if "AIMessage" in str(e):
                    return r.failed("check_claims", "The model answered with an ordinary message, and a message has no sentences. Give the model the form of its answer: "
                                    f"structured output with the class Verdict. ({type(e).__name__}: {e})")
                if "tuple" in str(e):
                    return r.failed("check_claims", "The model's answer is one object of the class Verdict, not a list. The list is in its field sentences.")
                raise
            bodies = fake.chat_requests[asked:]
            if not bodies:
                return r.failed("check_claims", "check did not ask the model. The model has to label the sentences first.", "one call to the model", "no call")
            body = bodies[-1]
            if (body.get("response_format") or {}).get("type") != "json_schema" and not body.get("tools"):
                return r.failed("check_claims", "The model was asked for plain text. Give it the form of its answer: structured output with the class Verdict.")
            if why_not := _what_the_model_got(fake, bodies, reflection.CHECK, [t for t, _ in sentences]):
                return r.failed("check_claims", why_not, "CHECK, the tool results and the answer, each text with a heading",
                                "\n".join(_parts(fake, body)).replace(reflection.CHECK, "(CHECK)") or "nothing")
            if got is None:
                return r.failed("check_claims", "The model labelled the sentences, and check returned nothing. Return the list.", want, got)
            if got != want:
                if isinstance(got, list) and got and not all(isinstance(g, str) for g in got):
                    why = "The list should hold the texts of the sentences, not the whole Sentence objects."
                return r.failed("check_claims", why, want, got)
        r.passed("check_claims", "The model labels each sentence; Python decides what counts as a problem.")
    r.task("check_claims", check)


def _not_a_command(got, way: str) -> str:
    """Why check_answer did not give LangGraph a Command that says where to go, or ""."""
    if got is None:
        return f"check_answer returned nothing {way}. Every one of the three ways needs its return."
    if isinstance(got, str):
        return f"check_answer returned a text {way}. It has to give two things, where to go next and what changes in the state. A Command carries both, as goto and update."
    if not hasattr(got, "goto"):
        return f"check_answer returned only an update {way}, and nothing says where to go next. A Command carries both, as goto and update."
    if not got.goto:
        return f"The Command has no goto {way}. Without it the run simply ends there."
    return ""


def _where(command) -> str:
    """LangGraph takes one name, or a list of names."""
    goto = command.goto
    return goto[0] if isinstance(goto, (list, tuple)) and len(goto) == 1 else goto


def _update(command) -> dict:
    """LangGraph takes a dictionary, or a list of pairs."""
    return dict(command.update or {})


def _with_max_rounds(number: int):
    """The learner's file once more, with another value of MAX_ROUNDS; None when that line is not there any more."""
    with open("reflection.py") as f:
        source, found = re.subn(r"^MAX_ROUNDS\s*=\s*\d+", f"MAX_ROUNDS = {number}", f.read(), flags=re.M)
    if found != 1:
        return None
    module = ModuleType("reflection_with_other_limit")
    exec(compile(source, "reflection.py", "exec"), module.__dict__)
    return module


def test_revise_or_finish(fake, monkeypatch):
    def check():
        from langchain.messages import AIMessage, HumanMessage, ToolMessage
        from langgraph.errors import GraphRecursionError
        from langgraph.graph import END
        import reflection
        claim = "Your water will be back tomorrow."
        problems = []
        monkeypatch.setattr(reflection, "check", lambda answer, tool_results: list(problems))
        monkeypatch.setattr(reflection, "MAX_ROUNDS", 2)
        history = [HumanMessage(QUESTION), AIMessage("", tool_calls=[{"name": "ticket_status", "args": {"ticket_id": "T-4471"}, "id": "c1"}]),
                   ToolMessage(STATUS, tool_call_id="c1"), AIMessage(claim)]
        name = "revise_or_finish"

        def ask(rounds, found, module=reflection):
            """(what is wrong with the form of the answer, where to, the update) for one check."""
            problems[:] = found
            command = module.check_answer(r.state(module.check_answer, messages=list(history), **({} if rounds is None else {"rounds": rounds})))
            wrong = _not_a_command(command, f"at check {(rounds or 0) + 1}, {'with a problem' if found else 'without a problem'}")
            return (wrong, None, {}) if wrong else ("", _where(command), _update(command))

        for rounds in (None, 1, 2):
            wrong, goto, _ = ask(rounds, [])
            if wrong:
                return r.failed(name, wrong)
            if goto != END:
                return r.failed(name, f"The check found no problem{'' if rounds is None else f' after {rounds} rewrite(s)'}, so the answer can be sent: the run should end.", "END", r.node(goto))
        for rounds in (None, 0, 1):
            wrong, goto, update = ask(rounds, [claim])
            if wrong:
                return r.failed(name, wrong)
            number = (rounds or 0) + 1
            which = "first" if number == 1 else "second"
            if goto != "agent":
                why = ("The draft has a problem and may be rewritten twice. This was only the second check with a problem, so it should go back to agent once more."
                       if number == 2 and goto == "hand_over" else f"The {which} check found a problem. The draft should go back to agent.")
                return r.failed(name, why, "'agent'", r.node(goto))
            before = {r.text(m) for m in history}  # an update may carry the whole conversation: only what is new in it counts
            said = [m for m in r.messages(update) if r.text(m) not in before]
            texts = [r.text(m) for m in said]
            if not any(claim.rstrip(".") in t for t in texts):
                return r.failed(name, "The draft goes back to agent, but the feedback does not. Without it the writer does not know what was wrong. Put feedback into the update, under messages.",
                                "the feedback, in messages", texts or "no message")
            if sum(c.isalpha() for c in " ".join(texts).replace(claim.rstrip("."), "")) < 20:
                return r.failed(name, "The writer gets the list of claims and no word about what to do with them. Send the text in feedback: it names the claims and asks for a new answer.",
                                "the text in feedback", texts)
            if said[-1].type != "human":
                return r.failed(name, "The feedback should be a human message: those are the ones that the model answers.", "human", said[-1].type)
            if update.get("rounds") != number:
                why = ("The update has to carry rounds, or the loop never ends." if "rounds" not in update
                       else f"This was check number {number}, and rounds already holds that number. Put it into the update as it is.")
                return r.failed(name, f"The draft goes back to agent, but the counter in the state is wrong. {why}", f"rounds: {number}", f"rounds: {update.get('rounds', 'not in the update')}")
        wrong, goto, _ = ask(2, [claim])
        if wrong:
            return r.failed(name, wrong)
        if goto != "hand_over":
            return r.failed(name, "Two rewrites are used up, and the third check still finds a problem. Now a person should take over.", "'hand_over'", r.node(goto))

        # One thread, three questions, in the learner's own graph: every question gets its own rewrites.
        fake.script = lambda b: Reply(claim)
        verdicts = []
        monkeypatch.setattr(reflection, "check", lambda answer, tool_results: verdicts.pop(0) if verdicts else [])
        app, config = reflection.build_graph(), {"configurable": {"thread_id": "one"}, "recursion_limit": 30}

        def chat(*found):
            verdicts[:] = [list(f) for f in found]
            way = []
            for step in app.stream({"messages": [("user", QUESTION)]}, config, stream_mode="updates"):
                way += [n for n in step if n in ("agent", "hand_over")]
            return " > ".join(way)

        try:
            for found, before in [(([claim], [claim], []), "a new chat"), (([claim], [claim], [claim]), "a question that was sent after two rewrites"),
                                  (([claim], []), "a question that was handed over")]:
                want = " > ".join(["agent"] * min(len(found), 3) + (["hand_over"] if found[-1] else []))
                got = chat(*found)
                if got != want:
                    return r.failed(name, f"In one chat, this question came after {before}. It should get its own two rewrites, but the counter still held the old number. When a question is finished, rounds goes back to 0."
                                    if before != "a new chat" else "The graph does not follow the decisions of check_answer.", want, got)
        except GraphRecursionError:
            return r.failed(name, "The run went round and round and never ended. Does every draft that goes back carry the new number in rounds?", "at most three drafts", "no end after 30 steps")

        other = _with_max_rounds(1)
        if other:
            other.check = reflection.check  # not the model: one problem for this one question
            verdicts[:] = [[claim]]
            _, goto, _ = ask(1, [], other)
            if goto != "hand_over":
                return r.failed(name, "With MAX_ROUNDS = 1 only one rewrite is allowed, and the second check with a problem should go to hand_over. Compare rounds with MAX_ROUNDS, not with a number of your own.",
                                "'hand_over'", r.node(goto))
        r.passed(name, "Send it, rewrite it, or hand it to a person: three ways out, and every question starts from zero.")
    r.task("revise_or_finish", check)

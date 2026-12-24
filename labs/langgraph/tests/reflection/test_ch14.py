import json

import r
from fake_openai import Reply

QUESTION = "My number is 98220. Will someone be here tomorrow morning?"
STATUS = "T-4471: crew assigned; East zone crew 2; Wednesday 8:00 to 11:00"


def test_check_claims(fake):
    def check():
        import reflection
        verdict = []
        fake.script = lambda b: Reply(json.dumps({"sentences": [{"text": t, "kind": k} for t, k in verdict]}))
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
            answer = " ".join(t for t, _ in sentences)
            got = reflection.check(answer, STATUS)
            if len(fake.chat_requests) == asked:
                return r.failed("check_claims", "check did not ask the model. The model has to label the sentences first.", "one call to the model", "no call")
            body = fake.chat_requests[-1]
            if fake.texts(body, "system") != [reflection.CHECK]:
                return r.failed("check_claims", "The model needs the instructions in CHECK as its system message.", "CHECK", fake.texts(body, "system") or "no system message")
            told = " ".join(fake.texts(body, "user"))
            missing = [name for name, text in (("the tool results", STATUS), ("the answer", answer)) if text not in told]
            if missing:
                return r.failed("check_claims", f"The model compares two texts, and {' and '.join(missing)} did not reach it in the human message.",
                                "the tool results and the answer", told or "no human message")
            if got != want:
                if isinstance(got, list) and got and not all(isinstance(g, str) for g in got):
                    why = "The list should hold the texts of the sentences, not the whole Sentence objects."
                return r.failed("check_claims", why, want, got)
        r.passed("check_claims", "The model labels each sentence; Python decides what counts as a problem.")
    r.task("check_claims", check)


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

        def ask(rounds, found):
            problems[:] = found
            command = reflection.check_answer({"messages": history, **({} if rounds is None else {"rounds": rounds})})
            return command.goto, command.update if isinstance(command.update, dict) else {}

        name = "revise_or_finish"
        for rounds in (None, 1, 2):
            goto, _ = ask(rounds, [])
            if goto != END:
                return r.failed(name, f"The check found no problem{'' if rounds is None else f' after {rounds} rewrite(s)'}, so the answer can be sent: the run should end.", "END", r.node(goto))
        for rounds in (None, 0, 1):
            goto, update = ask(rounds, [claim])
            number = (rounds or 0) + 1
            which = "first" if number == 1 else "second"
            if goto != "agent":
                why = ("The draft has a problem and may be rewritten twice. This was only the second check with a problem, so it should go back to agent once more."
                       if number == 2 and goto == "hand_over" else f"The {which} check found a problem. The draft should go back to agent.")
                return r.failed(name, why, "'agent'", r.node(goto))
            said = r.messages(update)
            if not any(claim.rstrip(".") in r.text(m) for m in said):
                return r.failed(name, "The draft goes back to agent, but the feedback does not. Without it the writer does not know what was wrong. Put feedback into the update, under messages.",
                                "the feedback, in messages", [r.text(m) for m in said] or "no message")
            if said[-1].type != "human":
                return r.failed(name, "The feedback should be a human message: those are the ones that the model answers.", "human", said[-1].type)
            if update.get("rounds") != number:
                return r.failed(name, "The draft goes back to agent, but the counter in the state is wrong. The update has to carry rounds, or the loop never ends.", f"rounds: {number}", f"rounds: {update.get('rounds', 'not in the update')}")
        goto, _ = ask(2, [claim])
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
        r.passed(name, "Send it, rewrite it, or hand it to a person: three ways out, and every question starts from zero.")
    r.task("revise_or_finish", check)

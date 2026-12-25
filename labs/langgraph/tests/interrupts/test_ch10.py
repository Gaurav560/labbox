import r
from fake_openai import Reply

BRIEF = "Replace 40 m of main on Station Road."
BIG = {"job": "J-9", "work": "Replace the main", "street": "Station Road", "estimate": 65000}


def _config(job):
    return {"configurable": {"thread_id": job}}


def _app(fake):
    from langgraph.checkpoint.memory import InMemorySaver
    from repair import build_graph
    fake.script = lambda b: Reply(BRIEF)
    return build_graph(InMemorySaver())


def _question(state):
    asked = state.get("__interrupt__") if isinstance(state, dict) else None
    return asked[0].value if asked else None


def test_pause_for_engineer(fake, monkeypatch):
    def check():
        import repair
        from langgraph.types import Command
        asked, ask = [], getattr(repair, "interrupt", None)

        def interrupt(*args, **kwargs):  # the real one, and a note that it was called
            asked.append(args)
            return ask(*args, **kwargs)
        if ask:
            monkeypatch.setattr(repair, "interrupt", interrupt)
        app = _app(fake)
        value = _question(app.invoke(BIG, _config("J-9")))
        if value is None and asked:
            return r.failed("pause_for_engineer", "approval calls interrupt, and still the repair of Rs 65,000 went ahead without the engineer. interrupt stops the node by "
                            "raising an exception, and something caught it: a try with except Exception around it. Leave interrupt outside of the try.",
                            "the run stops at approval", app.get_state(_config("J-9")).values.get("status"))
        if value is None:
            return r.failed("pause_for_engineer", "A repair of Rs 65,000 went ahead without the engineer. The node approval has to stop the run and hand her a question.",
                            "the run stops at approval", app.get_state(_config("J-9")).values.get("status"))
        want = {"job": "J-9", "estimate": 65000, "brief": BRIEF, "question": "Approve this repair?"}
        if not isinstance(value, dict):
            return r.failed("pause_for_engineer", "The run stops, but the engineer gets no dictionary. Hand her one with the keys job, estimate, brief and question.", want, repr(value))
        missing = [k for k in want if k not in value]
        if missing:
            return r.failed("pause_for_engineer", f"The run stops, but the engineer does not see everything. Missing: {', '.join(missing)}.", want, value)
        wrong = [k for k in want if value[k] != want[k]]
        if wrong:
            return r.failed("pause_for_engineer", f"The run stops, but these keys do not hold what they should: {', '.join(wrong)}.",
                            {k: want[k] for k in wrong}, {k: value[k] for k in wrong})

        after = {}
        for job, answer in [("J-9", {"approve": True, "note": "before the festival"}), ("J-12", {"approve": False, "note": "no budget"}), ("J-13", {"approve": True})]:
            if job != "J-9":
                app.invoke({**BIG, "job": job}, _config(job))
            try:
                after[job] = app.invoke(Command(resume=answer), _config(job))
            except KeyError as e:
                if e.args[0] == "note":
                    return r.failed("pause_for_engineer", "The engineer approved without a note, and the node stopped with KeyError: 'note'. She may leave the note out: then it is an empty text.",
                                    "approved, with an empty note", "KeyError: 'note'")
                if e.args[0] == "approved":  # raised by after_approval, or by a node that looks for this key in her answer
                    if r._own_frames(e)[-1:] and r._own_frames(e)[-1][3] != "after_approval":
                        return r.failed("pause_for_engineer", "The node looked for the key approved in the engineer's answer. Her dictionary has the key approve. approved is its name in the state.", "her key approve", "KeyError: 'approved'")
                    return r.failed("pause_for_engineer", "The engineer answered, and then the graph did not know which way to go: the state has no approved. Her answer has the key approve, "
                                    "and the node has to return an update with the keys approved and note.", {"approved": answer["approve"], "note": answer.get("note", "")}, "no approved in the state")
                raise
        wanted = {"J-9": (True, "before the festival"), "J-12": (False, "no budget"), "J-13": (True, "")}
        for job, (approved, note) in wanted.items():
            got = (after[job].get("approved"), after[job].get("note"))
            if job == "J-13" and got == (True, None):
                return r.failed("pause_for_engineer", "The engineer approved and left the note out. Then note should be an empty text in the state.", {"approved": True, "note": ""}, {"approved": True, "note": None})
            if got != (approved, note):
                return r.failed("pause_for_engineer", "The engineer answered, but the state does not hold her answer. Return approved and note from the answer that comes back.",
                                {"approved": approved, "note": note}, {"approved": got[0], "note": got[1]})
        small = app.invoke({**BIG, "job": "J-10", "estimate": 1200}, _config("J-10"))
        if small.get("status") != "scheduled":
            return r.failed("pause_for_engineer", "A repair of Rs 1,200 should still be scheduled without a pause.", "scheduled", small.get("status"))
        r.passed("pause_for_engineer", "The run stopped at approval with everything the engineer needs, and her answer is in the state.")
    r.task("pause_for_engineer", check)


def test_resume_with_decision(fake, monkeypatch):
    def check():
        import repair
        from langgraph.types import interrupt
        answers = []

        def approval(state):  # a finished approval node of our own, so this task does not depend on the other one
            answers.append(interrupt({"job": r.value(state, "job"), "question": "Approve this repair?"}))
            return {"approved": bool(answers[-1].get("approve")), "note": answers[-1].get("note", "")}
        monkeypatch.setattr(repair, "approval", approval)
        app = _app(fake)
        for job in ("J-9", "J-11"):
            app.invoke({**BIG, "job": job}, _config(job))
        for job, approve, note, status in [("J-11", False, "no budget", "refused: no budget"), ("J-9", True, "before the festival", "scheduled (before the festival)")]:
            answers.clear()
            briefs = len(fake.chat_requests)
            try:
                state = repair.decide(app, job, approve, note)
            except (KeyError, AttributeError, TypeError) as e:
                if answers:
                    return r.failed("resume_with_decision", "The answer arrived, but not in the form that approval waits for: a dictionary with the keys approve and note.",
                                    {"approve": approve, "note": note}, repr(answers[-1]))
                if isinstance(e, KeyError) and e.args[0] in BIG:
                    return r.failed("resume_with_decision", f"The answer went to a thread that is not waiting, so a new, empty run started ({type(e).__name__}: {e}). The job's number is the id of its thread.",
                                    f"thread {job}", "another thread")
                raise
            saved = app.get_state(_config(job))
            if not answers and saved.next:
                why = "The answer did not reach it."
                if len(fake.chat_requests) > briefs:  # a second brief was written, so the run began at START
                    why = "It ran again from the beginning and stopped at the same place: LangGraph took the answer for a new input."
                elif isinstance(state, dict) and "__interrupt__" in state:
                    why = "It started the node approval again, which asked the same question again: your call carried no answer to it. An answer travels in a Command, under the name resume."
                return r.failed("resume_with_decision", f"decide was called for job {job}, and the job is still waiting. {why}", status, "still waiting")
            if not answers:  # the decision was written into the state (update_state, chapter 11), and the run went on: right too
                answers.append({"approve": approve, "note": note})
                if saved.values.get("status") != status:
                    return r.failed("resume_with_decision", f"Job {job} went on without her answer, and it did not end the way she decided.", status, saved.values.get("status"))
            if (answers[-1].get("approve"), answers[-1].get("note")) != (approve, note):
                return r.failed("resume_with_decision", "The answer arrived, but not in the form that approval waits for: a dictionary with the keys approve and note.",
                                {"approve": approve, "note": note}, answers[-1])
            if not isinstance(state, dict) or state.get("status") != status:
                return r.failed("resume_with_decision", "The job went on, but decide did not return its state: main.py prints the status from it.", status, state)
            more = [str(key) for key in answers[-1] if key not in ("approve", "note")]
        r.passed("resume_with_decision", "Each answer reached the job that was waiting for it, and each job went its own way."
                 + (f" Your answer also carries {', '.join(more)}. The node approval reads only approve and note, so that does no harm." if more else ""))
    r.task("resume_with_decision", check)

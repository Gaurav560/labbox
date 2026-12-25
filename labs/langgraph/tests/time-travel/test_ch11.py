import r

RUST = "The tap water tastes of rust since the storm."


def _config(thread):
    return {"configurable": {"thread_id": thread}}


def _before(app, thread, node):
    """The newest checkpoint of the thread at which the node was about to run: our own search."""
    return next((s for s in app.get_state_history(_config(thread)) if node in s.next), None)


def test_find_checkpoint():
    def check():
        from ticket import build_graph, snapshot_before
        app = build_graph()
        app.invoke({"text": "No water since morning."}, _config("C-0"))
        app.invoke({"text": RUST}, _config("C-1"))
        app.invoke({"text": "There are worms in the tank."}, _config("C-1"))
        for node in ("route", "reply"):
            found, want = snapshot_before(app, "C-1", node), _before(app, "C-1", node)
            if found is None:
                return r.failed("find_checkpoint", f"The history has a checkpoint just before {node}, but snapshot_before found none. The next of a snapshot is a tuple, not a text. "
                                "And the newest checkpoint is the end of the run: look at all of them, in the thread that the function is given, before you return None.", f"a snapshot with next = {want.next}", "None")
            if not hasattr(found, "values") or not hasattr(found, "next"):
                return r.failed("find_checkpoint", "Return the snapshot itself: its next, its values and its config are needed later.", "a StateSnapshot", repr(found)[:200])
            if found.config["configurable"]["thread_id"] != "C-1":
                return r.failed("find_checkpoint", "This checkpoint belongs to another thread. Search the history of the thread that was asked for.", "thread C-1", f"thread {found.config['configurable']['thread_id']}")
            if node not in found.next:
                return r.failed("find_checkpoint", f"This checkpoint is a different moment: {node} was not about to run.", f"next = {want.next}", f"next = {found.next}")
            if found.config != want.config:
                return r.failed("find_checkpoint", f"Two complaints came in on this thread, so there are two checkpoints before {node}. Return the newest one.",
                                f"step {want.metadata['step']}: {want.values['text']}", f"step {found.metadata['step']}: {found.values.get('text')}")
        try:
            nowhere = snapshot_before(app, "C-1", "nowhere")
        except StopIteration:
            return r.failed("find_checkpoint", "No checkpoint was about to run a node called nowhere, and next(...) stopped with StopIteration. The answer should be None then: next takes such an answer as its second argument.", "None", "StopIteration")
        if nowhere is not None:
            return r.failed("find_checkpoint", "No checkpoint was about to run a node called nowhere. Then the answer is None.", "None", f"a snapshot with next = {getattr(nowhere, 'next', nowhere)}")
        r.passed("find_checkpoint", "You found the exact moment just before route, and just before reply.")
    r.task("find_checkpoint", check)


def test_correct_and_rerun(monkeypatch):
    def check():
        import ticket
        monkeypatch.setattr(ticket, "snapshot_before", _before)  # so this task does not depend on the other one
        for thread, fields, want in [
            ("C-2", {"kind": "dirty_water", "severity": "urgent"}, "Your complaint is with the health team. We will respond within 4 hours."),
            ("C-3", {"kind": "billing", "severity": "normal"}, "Your complaint is with the billing office. We will respond within 72 hours."),
        ]:
            app = ticket.build_graph()
            app.invoke({"text": RUST}, _config(thread))
            moment = _before(app, thread, "route")
            try:
                state = ticket.correct(app, thread, fields)
            except KeyError as e:
                if e.args[0] != "team":
                    raise
                return r.failed("correct_and_rerun", "The graph ran reply without a team (KeyError: 'team'), so route was skipped. The fields should count as the answer of triage: then route comes next.",
                                "route, then reply", "reply")
            history = list(app.get_state_history(_config(thread)))
            updates = [s for s in history if s.metadata["source"] == "update"]
            if not updates:
                return r.failed("correct_and_rerun", "Nothing in the history shows a correction. Write the fields into the old checkpoint first, then run on.",
                                "a checkpoint made by an update", f"{len(history)} checkpoints, none made by an update")
            done = app.get_state(_config(thread)).values
            if done.get("kind") == "other" and any(s.metadata["source"] == "input" for s in history[:history.index(updates[0])]):
                return r.failed("correct_and_rerun", "The correction was saved, but then the graph got a new input and began again from the start: triage ran once more and put its old answer back. To carry on from a checkpoint, invoke gets None as its input.",
                                want, done.get("reply"))
            if done.get("kind") == "other":
                return r.failed("correct_and_rerun", "The correction was saved, but the graph ran on from the old checkpoint, with the old answer. Writing into a checkpoint makes a new one: run on from that.",
                                want, done.get("reply"))
            if done.get("kind") != fields["kind"]:
                return r.failed("correct_and_rerun", "correct was called with other fields this time. Write the fields it is given, not fixed ones.", fields, {k: done.get(k) for k in fields})
            if done.get("reply") and done.get("severity") != fields["severity"]:
                return r.failed("correct_and_rerun", "The graph ran on, but not every field was written into the checkpoint. Hand over all of fields.", fields, {k: done.get(k) for k in fields})
            if done.get("reply") != want:
                return r.failed("correct_and_rerun", "The correction was saved, but the rest of the graph did not run again from there: there is no new reply.", want, done.get("reply"))
            if updates[-1].parent_config["configurable"]["checkpoint_id"] != moment.config["configurable"]["checkpoint_id"]:
                return r.failed("correct_and_rerun", "The reply is right, but the correction was added at the end of the old run. Write it into the checkpoint just before route: that is what snapshot holds.",
                                f"a branch from step {moment.metadata['step']}", "an update after the last step")
            if not isinstance(state, dict) or state.get("reply") != want:
                return r.failed("correct_and_rerun", "The graph ran on correctly, but correct did not return the state: main.py prints from it.", want, state)
        r.passed("correct_and_rerun", "A new branch from the corrected step: health team, 4 hours. The old run is still in the history.")
    r.task("correct_and_rerun", check)

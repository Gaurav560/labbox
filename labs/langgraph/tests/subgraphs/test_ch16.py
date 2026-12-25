import r

BILL = {"ticket": "T-1", "phone": "98220", "text": "My bill is Rs 2,400."}


def _inside(app, ticket):
    """The steps that ran in a graph inside the desk's graph."""
    return {step for space, update in app.stream(ticket, stream_mode="updates", subgraphs=True) if space for step in update}


def _desk(task: str):
    """The learner's desk graph, or None after a message: add_node was given something that cannot be a node."""
    from desk import build_graph
    try:
        return build_graph()
    except TypeError as e:
        if "Expected a Runnable" not in str(e):
            raise
        got = str(e).rsplit("type: ", 1)[-1]
        got = "a graph that was never compiled" if "StateGraph" in got else "a text, or a dictionary with texts" if "'str'" in got else got
        r.failed(task, "add_node got something that is neither a graph nor a function. Give it the compiled graph itself: not its name in quotes, not the result of a run, and not a builder.",
                 "the compiled graph", got)
        return None


def test_add_subgraph():
    def check():
        app = _desk("add_subgraph")
        if app is None:
            return
        for ticket, want, why in [
            (BILL, "held: 2410 litres", "The billing office should hold the bill of phone 98220."),
            ({"ticket": "T-2", "phone": "70300", "text": "The meter bill looks high."}, "correct: 405 litres", "The billing office should find the bill of phone 70300 correct. It finds the readings by the phone of the ticket."),
        ]:
            try:
                verdict = app.invoke(ticket).get("verdict")
            except TypeError as e:
                if "positional argument" not in str(e):
                    raise
                return r.failed("add_subgraph", "The node billing is the function build_billing itself, so LangGraph calls it with the state. Call it yourself, with brackets: what it returns is the graph.",
                                "the compiled graph", f"TypeError: {e}")
            except KeyError as e:
                if e.args[0] != "job":
                    raise
                return r.failed("add_subgraph", "The node billing looked for a job, and that is a word of the repair office. The billing office has a graph of its own: build_billing gives it to you.",
                                "the billing office's graph", "the repair office's graph")
            if verdict is None:
                ran = "check_jump" in _inside(app, ticket)
                return r.failed("add_subgraph", "The billing office's graph ran, but its verdict did not come back to the desk. Both graphs call it verdict: the class Ticket needs that key, and so does a function that calls the graph." if ran
                                else "A ticket about a bill came back without a verdict. The node billing has to be the billing office's graph.", f"{want} ...", "no verdict")
            if isinstance(verdict, dict):
                return r.failed("add_subgraph", "Under verdict stands the whole state of the billing office. The graph itself as the node hands back only the keys that both know.", f"{want} ...", verdict)
            if not str(verdict).startswith(want):
                return r.failed("add_subgraph", why, f"{want} ...", verdict)
        inside = _inside(app, BILL)
        if not {"load_readings", "check_jump"} <= inside:
            return r.failed("add_subgraph", "The verdict looks right, but the billing office's graph did not run. The node billing has to be the graph that build_billing returns.",
                            "steps load_readings and check_jump", sorted(inside) or "no inner step")
        r.passed("add_subgraph", "The billing office's graph runs inside the desk graph, sharing phone and verdict.")
    r.task("add_subgraph", check)


def _office_with_another_step():
    """The repair office after a change of its own: it only looks at the street. Nobody at the desk can know that line."""
    from langgraph.graph import END, START, StateGraph
    from repairs import Job
    graph = StateGraph(Job)
    graph.add_node("look_at_street", lambda state: {"log": [f"{state['job']}: street looked at"]})
    graph.add_edge(START, "look_at_street")
    graph.add_edge("look_at_street", END)
    return graph.compile()


def test_map_state(monkeypatch):
    def check():
        import desk
        app = _desk("map_state")
        if app is None:
            return
        for ticket, text in [("T-2", "Pipe burst outside the school."), ("T-7", "No water in our lane.")]:
            given = {"ticket": ticket, "phone": "70300", "text": text}
            want = [f"{ticket}: crew booked", f"{ticket}: parts ordered"]
            try:
                log = app.invoke(given).get("repair_log")
            except KeyError as e:
                if e.args[0] == "repair_log":
                    return r.failed("map_state", "The job that comes back has no key repair_log. That is the desk's word. The repair office calls its list log.", "log", "KeyError: 'repair_log'")
                if e.args[0] != "job":
                    raise
                return r.failed("map_state", "The repair office's graph started without a job. That is its word for the ticket's number: hand it in under the key job.", f"job: {ticket}", "KeyError: 'job'")
            if log is None:
                ran = "order_parts" in _inside(app, given)
                return r.failed("map_state", "The repair office did its job, but the ticket came back without a repair_log. The node returns an update for the desk: the office's list, which it calls log, under the desk's name repair_log." if ran
                                else "The repair office's graph did not run, so the ticket came back without a repair_log. Run REPAIRS for this ticket.", want, "no repair_log")
            if isinstance(log, str):
                return r.failed("map_state", "The ticket's repair_log is one text. It should be the list, as the repair office wrote it.", "a list with two lines", repr(log))
            if isinstance(log, dict):
                return r.failed("map_state", "Under repair_log stands the whole job. Only its list belongs there: the repair office calls it log.", want, log)
            if log != want:
                other_job = isinstance(log, list) and [str(line).rsplit(": ", 1)[-1] for line in log] == ["crew booked", "parts ordered"]
                return r.failed("map_state", "The repair office worked, but on another job. Its job is the number of this ticket, and nothing else of it." if other_job
                                else "The ticket's repair_log should be the log of the repair office's job for this ticket: both lines, as they are.", want, log)
            inside = _inside(app, given)
            if not {"book_crew", "order_parts"} <= inside:
                return r.failed("map_state", "The log looks right, but the repair office's graph did not run. The lines have to come from REPAIRS.", "steps book_crew and order_parts", sorted(inside) or "no inner step")

        changed = _office_with_another_step()
        monkeypatch.setattr(desk, "REPAIRS", changed)
        monkeypatch.setattr(desk, "build_repairs", lambda: changed)
        given = {"ticket": "T-9", "phone": "70300", "text": "Pipe burst in Dam Road."}
        app = desk.build_graph()
        log = app.invoke(given).get("repair_log")
        if "look_at_street" in _inside(app, given) and log != ["T-9: street looked at"]:
            return r.failed("map_state", "Check gave the repair office another way of working, with one step only, and the ticket still tells of the old one. Do not write the lines at the desk: take them out of what REPAIRS gives back.",
                            ["T-9: street looked at"], log)
        r.passed("map_state", "A ticket went in as a job, and the job's log came back as the ticket's repair_log.")
    r.task("map_state", check)

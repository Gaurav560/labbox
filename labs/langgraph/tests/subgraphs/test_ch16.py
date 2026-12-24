import r

BILL = {"ticket": "T-1", "phone": "98220", "text": "My bill is Rs 2,400."}


def _inside(app, ticket):
    """The steps that ran in a graph inside the desk's graph."""
    return {step for space, update in app.stream(ticket, stream_mode="updates", subgraphs=True) if space for step in update}


def test_add_subgraph():
    def check():
        from desk import build_graph
        app = build_graph()
        for ticket, want, why in [
            (BILL, "held: 2410 litres", "The billing office should hold the bill of phone 98220."),
            ({"ticket": "T-2", "phone": "70300", "text": "The meter bill looks high."}, "correct: 405 litres", "The billing office should find the bill of phone 70300 correct."),
        ]:
            try:
                verdict = app.invoke(ticket).get("verdict")
            except TypeError as e:
                if "positional argument" not in str(e):
                    raise
                return r.failed("add_subgraph", "The node billing is the function build_billing itself, so LangGraph calls it with the state. Call it yourself, with brackets: what it returns is the graph.",
                                "the compiled graph", f"TypeError: {e}")
            if verdict is None:
                return r.failed("add_subgraph", "A ticket about a bill came back without a verdict. The node billing has to be the billing office's graph.", f"{want} ...", "no verdict")
            if not str(verdict).startswith(want):
                return r.failed("add_subgraph", why, f"{want} ...", verdict)
        inside = _inside(app, BILL)
        if not {"load_readings", "check_jump"} <= inside:
            return r.failed("add_subgraph", "The verdict looks right, but the billing office's graph did not run. The node billing has to be the graph that build_billing returns.",
                            "steps load_readings and check_jump", sorted(inside) or "no inner step")
        r.passed("add_subgraph", "The billing office's graph runs inside the desk graph, sharing phone and verdict.")
    r.task("add_subgraph", check)


def test_map_state():
    def check():
        from desk import build_graph
        app = build_graph()
        for ticket, text in [("T-2", "Pipe burst outside the school."), ("T-7", "No water in our lane.")]:
            given = {"ticket": ticket, "phone": "70300", "text": text}
            want = [f"{ticket}: crew booked", f"{ticket}: parts ordered"]
            try:
                log = app.invoke(given).get("repair_log")
            except KeyError as e:
                if e.args[0] != "job":
                    raise
                return r.failed("map_state", "The repair office's graph started without a job. That is its word for the ticket's number: hand it in under the key job.", f"job: {ticket}", "KeyError: 'job'")
            if log is None:
                return r.failed("map_state", "The ticket came back without a repair_log. The repair office calls it log: hand it on under the desk's name.", want, "no repair_log")
            if isinstance(log, str):
                return r.failed("map_state", "The ticket's repair_log is one text. It should be the list, as the repair office wrote it.", "a list with two lines", repr(log))
            if log != want:
                return r.failed("map_state", "The ticket's repair_log should be the log of the repair office's job for this ticket.", want, log)
            inside = _inside(app, given)
            if not {"book_crew", "order_parts"} <= inside:
                return r.failed("map_state", "The log looks right, but the repair office's graph did not run. The lines have to come from REPAIRS.", "steps book_crew and order_parts", sorted(inside) or "no inner step")
        r.passed("map_state", "A ticket went in as a job, and the job's log came back as the ticket's repair_log.")
    r.task("map_state", check)

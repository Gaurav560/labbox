import r


def _whole_graph(monkeypatch, other, plain):
    """The learner's whole graph, with the key of the other task as a plain one: so each task is judged by itself."""
    import graph
    monkeypatch.setitem(graph.Ticket.__annotations__, other, plain)
    return graph.build_graph()


def _reducer(key):
    """The function that Annotated attaches to this key of Ticket, or None."""
    from typing import get_type_hints
    from graph import Ticket
    extra = getattr(get_type_hints(Ticket, include_extras=True).get(key), "__metadata__", ())
    return extra[-1] if extra and callable(extra[-1]) else None


def _how_it_is_written() -> str:
    """A slip in the line of log that Python does not mind, or ""."""
    from typing import get_args, get_type_hints
    from graph import Ticket
    line = get_type_hints(Ticket, include_extras=True).get("log")
    if line is None:
        return "The class Ticket has no key log now. A key stands there as its name, a colon and its type. With an equals sign it is not a key of the state."
    kind, *extra = get_args(line) if hasattr(line, "__metadata__") else (line,)
    if extra and isinstance(extra[-1], str):
        return "The reducer of log stands in quotes, so it is only a text. LangGraph needs the function itself: its name, without quotes."
    if extra and callable(kind) and not isinstance(kind, type) and not get_args(kind) and extra[-1] is not None:
        return "Annotated takes the type first, and the reducer after it. In the line of log they have changed places."
    return ""


def _two_updates():
    """The log after two nodes of our own, each with one line, on the learner's Ticket."""
    from langgraph.graph import END, START, StateGraph
    from graph import Ticket
    g = StateGraph(Ticket)
    g.add_node("one", lambda state: {"log": ["line one"]})
    g.add_node("two", lambda state: {"log": ["line two"]})
    g.add_edge(START, "one")
    g.add_edge("one", "two")
    g.add_edge("two", END)
    return g.compile().invoke({"text": "a complaint"}).get("log")


def test_log_reducer(monkeypatch):
    def check():
        if problem := _how_it_is_written():
            return r.failed("log_reducer", problem)
        app = _whole_graph(monkeypatch, "severity", str)
        reducer = _reducer("log")
        if reducer is not None and reducer(["line one"], ["line two"]) is None:
            return r.failed("log_reducer", "The reducer of log gives nothing back (None). Functions such as list.append and list.extend change a list and return nothing. A reducer has to return the joined list.",
                            ["line one", "line two"], "None")
        log = app.invoke({"text": "Small leak behind the school"}).get("log")
        want = ["classify: leak", "check_location: near a hospital or school"]
        if log == want[1:]:
            return r.failed("log_reducer", "The log holds only the last node's line: each update still replaces the list. Give log a reducer that joins lists.", want, log)
        if log and any(hasattr(line, "content") for line in log):
            return r.failed("log_reducer", "The log holds message objects now. add_messages is made for chats and turns every text into a message. These are plain lists of text: they only need to be joined.",
                            want, [type(line).__name__ for line in log])
        if log != want:
            twice = " A line is in it more than once: with a reducer, a node returns only its own new line." if log and len(log) > len(want) else ""
            return r.failed("log_reducer", f"The log should hold one line from each node, in the order they ran.{twice}", want, log)
        joined = _two_updates()
        if joined != ["line one", "line two"]:
            return r.failed("log_reducer", "Every line is there, but only because your nodes copy the old lines into their own list. The key log itself has no reducer yet, so the next node that forgets this loses the log. "
                            "Give log a reducer in Ticket, and let each node return only its own line.", ["line one", "line two"], joined)
        r.passed("log_reducer", "A reducer says how an update joins the state: here, lists are added together.")
    r.task("log_reducer", check)


def test_severity_reducer(monkeypatch):
    def check():
        app = _whole_graph(monkeypatch, "log", list)
        from graph import higher
        cases = [("normal", "high", "high"), ("urgent", "high", "urgent"), ("high", "high", "high"), ("high", "normal", "high"),
                 ("high", "urgent", "urgent"), ("normal", "urgent", "urgent"), ("", "high", "high"), ("", "normal", "normal")]
        for current, new, want in cases:
            try:
                got = higher(current, new)
            except (ValueError, KeyError) as e:
                if current:
                    raise
                return r.failed("severity_reducer", f"higher({current!r}, {new!r}) stopped with {type(e).__name__}: {e}. On the first update there is no current value yet: handle the empty string before you compare.")
            if got is None:
                return r.failed("severity_reducer", f"higher({current!r}, {new!r}) returned nothing. Every way through the function needs a return, also when the current value stays.", want, "None")
            if got != want:
                why = "there is no current value yet, so the new one is the answer" if not current else "it should keep the more serious one"
                return r.failed("severity_reducer", f"higher({current!r}, {new!r}): {why}.", want, got)
        final = app.invoke({"text": "Brown water near the district hospital"})
        if final.get("severity") != "urgent":
            return r.failed("severity_reducer", "In the whole graph, check_location's \"high\" still lowers an urgent complaint. Is higher still the reducer of severity in Ticket?", "urgent", final.get("severity"))
        r.passed("severity_reducer", "Severity can only go up: a later node's \"high\" cannot hide an urgent complaint.")
    r.task("severity_reducer", check)

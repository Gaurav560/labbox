import r


def test_log_reducer():
    def check():
        from graph import build_graph
        log = build_graph().invoke({"text": "Small leak behind the school"}).get("log")
        want = ["classify: leak", "check_location: near a hospital or school"]
        if log == want[1:]:
            return r.failed("log_reducer", "The log holds only the last node's line: each update still replaces the list. Give log a reducer that joins lists.", want, log)
        if log != want:
            return r.failed("log_reducer", "The log should hold one line from each node, in the order they ran.", want, log)
        r.passed("log_reducer", "A reducer says how an update joins the state: here, lists are added together.")
    r.task("log_reducer", check)


def test_severity_reducer():
    def check():
        from graph import build_graph, higher
        cases = [("normal", "high", "high"), ("urgent", "high", "urgent"), ("high", "high", "high"), ("high", "normal", "high"),
                 ("high", "urgent", "urgent"), ("normal", "urgent", "urgent"), ("", "high", "high"), ("", "normal", "normal")]
        for current, new, want in cases:
            try:
                got = higher(current, new)
            except ValueError as e:
                if current:
                    raise
                return r.failed("severity_reducer", f"higher({current!r}, {new!r}) stopped with ValueError: {e}. On the first update there is no current value yet: handle the empty string before you compare.")
            if got != want:
                why = "there is no current value yet, so the new one is the answer" if not current else "it should keep the more serious one"
                return r.failed("severity_reducer", f"higher({current!r}, {new!r}): {why}.", want, got)
        final = build_graph().invoke({"text": "Brown water near the district hospital"})
        if final.get("severity") != "urgent":
            return r.failed("severity_reducer", "In the whole graph, check_location's \"high\" still lowers an urgent complaint. Is higher still the reducer of severity in Ticket?", "urgent", final.get("severity"))
        r.passed("severity_reducer", "Severity can only go up: a later node's \"high\" cannot hide an urgent complaint.")
    r.task("severity_reducer", check)

import r


def test_route_by_kind():
    def check():
        import graph
        cases = [("dirty_water", "health_team"), ("billing", "billing_office"), ("leak", "repair_crew"), ("no_water", "repair_crew"), ("other", "repair_crew")]
        for kind, want in cases:
            got = r.way(graph.choose_team(r.state(graph.choose_team, kind=kind, text="", street="station road", zone="South", tries=1)))
            if got != want:
                nodes = graph.build_graph().get_graph().nodes
                if got is None:
                    why = f"choose_team returned nothing for a {kind} complaint. Every kind needs a return, also the kinds that have no team of their own."
                elif not isinstance(got, str) or got not in nodes:
                    why = f"for a {kind} complaint, choose_team returned something that is not the name of a node. A routing function returns the name exactly as add_node got it, and nothing else."
                else:
                    why = f"choose_team should send a {kind} complaint to another node."
                return r.failed("route_by_kind", why, want, got)
        # The other task's loop may not be written yet: here every street counts as found.
        loop, graph.after_find_zone = graph.after_find_zone, lambda state: "route"
        try:
            for text, team in [("Brown water", "health team"), ("My bill is wrong", "billing office"), ("Pipe burst", "repair crew")]:
                final = graph.build_graph().invoke({"text": text, "street": "Gandhi Chowk"})
                if not final.get("team", "").startswith(team):
                    return r.failed("route_by_kind", f"In the whole graph, \"{text}\" should reach the {team}.", f"{team}...", final.get("team"))
        finally:
            graph.after_find_zone = loop
        r.passed("route_by_kind", "One conditional edge, three possible paths: the state decides which one runs.")
    r.task("route_by_kind", check)


def _wrong_name(graph):
    """What after_find_zone answered when it did not name one of its three nodes: (the attempt, the answer), or None."""
    for zone, tries in [("South", 1), ("", 1), ("", graph.MAX_TRIES), ("North", graph.MAX_TRIES)]:
        got = r.way(graph.after_find_zone(r.state(graph.after_find_zone, text="", kind="leak", street="a street", zone=zone, tries=tries)))
        if not isinstance(got, str) or got not in ("route", "find_zone", "ask_citizen"):
            found = f"the street was found ({zone})" if zone else "no street was found"
            return f"after try {tries}, when {found},", got
    return None


def test_retry_loop(monkeypatch):
    def check():
        import graph
        monkeypatch.setattr(graph, "choose_team", lambda state: "repair_crew")  # this task does not depend on the other one

        def run(street):
            final = graph.build_graph().invoke({"text": "No water since morning", "street": street}, {"recursion_limit": 40})
            return final, f"{final.get('tries')} {'try' if final.get('tries') == 1 else 'tries'}, zone {final.get('zone')!r}, {final.get('team')}"
        cases = [("Station Road", 1, "South", "A street found on the first try should go straight on to route."),
                 ("Gandi Chowk", 2, "North", "A misspelt street should get one more attempt, be found with the corrected spelling, and then go on to route."),
                 ("Shivaji Path", 2, "", "A street that is not on the map should stop after MAX_TRIES attempts and go to ask_citizen.")]
        for street, tries, zone, message in cases:
            try:
                final, got = run(street)
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ == "GraphRecursionError":
                    return r.failed("retry_loop", f"\"{street}\" never left the loop. {message}")
                wrong = _wrong_name(graph) if isinstance(e, (KeyError, TypeError)) else None
                if not wrong:
                    raise
                what = "returned nothing. Each of the three rows of the table needs a return" if wrong[1] is None else "returned something that is not the name of one of its three nodes"
                return r.failed("retry_loop", f"{wrong[0]} after_find_zone {what}.", "route, find_zone or ask_citizen", wrong[1])
            team = "repair crew" if zone else "front desk"
            want = f"{tries} {'try' if tries == 1 else 'tries'}, zone {zone!r}, {team}..."
            if final.get("tries") != tries or final.get("zone") != zone or not final.get("team", "").startswith(team):
                return r.failed("retry_loop", f"\"{street}\": {message}", want, got)
        other = r.with_constant("graph.py", "MAX_TRIES", 3)
        if other:
            other.choose_team = lambda state: "repair_crew"
            tries = other.build_graph().invoke({"text": "No water since morning", "street": "Shivaji Path"}, {"recursion_limit": 40}).get("tries")
            if tries != 3:
                return r.failed("retry_loop", "Check set MAX_TRIES to 3, and a street that nobody finds did not get three tries. Compare tries with MAX_TRIES, not with a number of your own.", "3 tries", f"{tries} tries")
        r.passed("retry_loop", "A loop with a limit: try again once with the corrected spelling, then ask a person.")
    r.task("retry_loop", check)

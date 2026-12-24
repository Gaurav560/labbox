import r


def test_route_by_kind():
    def check():
        import graph
        cases = [("dirty_water", "health_team"), ("billing", "billing_office"), ("leak", "repair_crew"), ("no_water", "repair_crew"), ("other", "repair_crew")]
        for kind, want in cases:
            got = graph.choose_team({"kind": kind, "text": "", "street": "station road", "zone": "South", "tries": 1})
            if got != want:
                return r.failed("route_by_kind", f"choose_team should send a {kind} complaint to another node.", want, got)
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


def test_retry_loop():
    def check():
        from graph import build_graph

        def run(street):
            final = build_graph().invoke({"text": "No water since morning", "street": street}, {"recursion_limit": 40})
            return final, f"{final.get('tries')} {'try' if final.get('tries') == 1 else 'tries'}, zone {final.get('zone')!r}, {final.get('team')}"
        cases = [("Station Road", 1, "South", "A street found on the first try should go straight on to route."),
                 ("Gandi Chowk", 2, "North", "A misspelt street should get one more attempt, be found with the corrected spelling, and then go on to route."),
                 ("Shivaji Path", 2, "", "A street that is not on the map should stop after MAX_TRIES attempts and go to ask_citizen.")]
        for street, tries, zone, message in cases:
            try:
                final, got = run(street)
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ != "GraphRecursionError":
                    raise
                return r.failed("retry_loop", f"\"{street}\" never left the loop. {message}")
            team = "repair crew" if zone else "front desk"
            want = f"{tries} {'try' if tries == 1 else 'tries'}, zone {zone!r}, {team}..."
            if final.get("tries") != tries or final.get("zone") != zone or not final.get("team", "").startswith(team):
                return r.failed("retry_loop", f"\"{street}\": {message}", want, got)
        r.passed("retry_loop", "A loop with a limit: try again once with the corrected spelling, then ask a person.")
    r.task("retry_loop", check)

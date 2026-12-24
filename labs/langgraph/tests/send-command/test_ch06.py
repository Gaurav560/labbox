import r


def test_fan_out():
    def check():
        from langgraph.types import Send
        from graph import build_storm_graph, fan_out
        texts = ["a leak", "brown water"]
        sends = fan_out({"complaints": texts})
        if not sends:
            return r.failed("fan_out", "fan_out returned no work, so no complaint is triaged. It needs one Send for each complaint.", "2 Sends", sends)
        if isinstance(sends, Send) or not isinstance(sends, (list, tuple)):
            return r.failed("fan_out", "fan_out should return a list, with one Send for each complaint.", "a list of 2 Sends", sends)
        if not all(isinstance(s, Send) for s in sends):
            return r.failed("fan_out", "fan_out returned something that is not a Send. A node's name alone starts the node once, with the whole night as its input.", "2 Sends", sends)
        if any(s.node != "triage_one" for s in sends):
            return r.failed("fan_out", "Each Send should start the node triage_one.", "triage_one", [s.node for s in sends])
        if [s.arg for s in sends] != [{"text": t} for t in texts]:
            return r.failed("fan_out", "Each run should get its own small input: a dictionary with one complaint under the key text.", [{"text": t} for t in texts], [s.arg for s in sends])
        final = build_storm_graph().invoke({"complaints": ["Pipe burst", "No water", "Brown water", "Bill wrong"]})
        if len(final.get("tickets", [])) != 4 or final.get("summary") != "4 complaints, 1 urgent":
            return r.failed("fan_out", "Every complaint should get its own triage, and all tickets should reach summarise.",
                            "4 complaints, 1 urgent", final.get("summary"))
        r.passed("fan_out", "One Send per complaint: the same node ran four times, each with its own small state.")
    r.task("fan_out", check)


def test_command_goto():
    def check():
        from graph import APPROVAL_OVER, build_repair_graph
        g = build_repair_graph()
        waiting, scheduled = "waiting for the engineer (sent to the executive engineer)", "scheduled for tomorrow"
        cases = [(65_000, waiting, "A repair that costs more than APPROVAL_OVER should go to engineer_approval."),
                 (18_000, scheduled, "A cheaper repair should go to schedule."),
                 (APPROVAL_OVER, scheduled, "Only repairs that cost more than APPROVAL_OVER need the engineer. One that costs exactly that much goes to schedule."),
                 (APPROVAL_OVER + 1, waiting, "One rupee more than APPROVAL_OVER already needs the engineer.")]
        for estimate, want, message in cases:
            got = g.invoke({"kind": "leak", "estimate": estimate}).get("status")
            if got != want:
                return r.failed("command_goto", f"Rs {estimate:,}: {message} The status in the update should say the same.", want, got)
        r.passed("command_goto", "The node chose where to go and what to write, in one return value.")
    r.task("command_goto", check)

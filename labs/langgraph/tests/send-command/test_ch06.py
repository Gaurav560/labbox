import r


def test_fan_out():
    def check():
        from langgraph.types import Send
        from graph import build_storm_graph, fan_out
        texts = ["a leak", "brown water", "a leak"]  # two citizens may write the same words
        sends = fan_out(r.state(fan_out, complaints=texts))
        if not sends:
            return r.failed("fan_out", "fan_out returned no work, so no complaint is triaged. It needs one Send for each complaint.", f"{len(texts)} Sends", sends)
        if isinstance(sends, Send) or not isinstance(sends, (list, tuple)):
            return r.failed("fan_out", "fan_out should return a list, with one Send for each complaint.", f"a list of {len(texts)} Sends", sends)
        if not all(isinstance(s, Send) for s in sends):
            return r.failed("fan_out", "fan_out returned something that is not a Send. A node's name alone starts the node once, with the whole night as its input.", f"{len(texts)} Sends", sends)
        if any(s.node != "triage_one" for s in sends):
            return r.failed("fan_out", "Each Send should start the node triage_one.", "triage_one", [s.node for s in sends])
        if len(sends) != len(texts):
            why = "Two of them have the same words, and each one still needs its own triage." if len(sends) == 2 else "If there is a loop, does the return stand after it?"
            return r.failed("fan_out", f"There are {len(texts)} complaints, and fan_out returned {len(sends)} Send{'s' if len(sends) != 1 else ''}. {why}", f"{len(texts)} Sends", f"{len(sends)}: {sends}")
        inputs = [r.plain(s.arg) for s in sends]
        if sorted(str(one.get("text")) if isinstance(one, dict) else "" for one in inputs) != sorted(texts):  # in any order: they all run at the same time
            return r.failed("fan_out", "Each run should get its own small input: a dictionary with one complaint under the key text.", [{"text": t} for t in texts], [s.arg for s in sends])
        final = build_storm_graph().invoke({"complaints": ["Pipe burst", "No water", "Brown water", "Bill wrong"]})
        if len(final.get("tickets", [])) != 4 or final.get("summary") != "4 complaints, 1 urgent":
            return r.failed("fan_out", "Every complaint should get its own triage, and all tickets should reach summarise.",
                            "4 complaints, 1 urgent", final.get("summary"))
        more = sorted({str(key) for one in inputs for key in one} - {"text"})
        r.passed("fan_out", "One Send per complaint: the same node ran four times, each with its own small state."
                 + (f" (Your Sends also carry {', '.join(more)}. triage_one reads only text, so that does no harm.)" if more else ""))
    r.task("fan_out", check)


def _what_is_wrong(estimate, node, status, rule):
    """Which part of plan's own answer is wrong, as (message, expected, got), or None when its answer is right."""
    from langgraph.types import Command
    from graph import build_repair_graph, plan
    rs, got = f"Rs {estimate:,}", plan(r.state(plan, kind="leak", estimate=estimate))
    if got is None:
        return f"{rs}: plan returned nothing. Every way through plan ends with the return of a Command.", "a Command", "None"
    if not isinstance(got, Command):
        return (f"{rs}: plan returned a plain update, and an update cannot say where to go. Here the node chooses the next node itself, so it returns a Command with goto and update.",
                "a Command", got)
    if not got.goto:
        return f"{rs}: the Command does not say where to go. {rule}", f"goto: {node}", "no goto"
    if got.goto not in (node, [node], (node,)):
        if isinstance(got.goto, str) and got.goto not in build_repair_graph().get_graph().nodes:
            return f"{rs}: the Command goes to a node that is not in the graph. LangGraph then stops without an error. {rule}", f"goto: {node}", f"goto: {got.goto}"
        return f"{rs}: {rule}", f"goto: {node}", f"goto: {got.goto}"
    update = dict(got.update) if isinstance(got.update, (list, tuple)) else got.update  # pairs are an update too
    wrote = update.get("status") if isinstance(update, dict) else update
    if wrote is None:
        return f"{rs}: the Command goes to the right node and writes no status. {node} adds its own words to the status, and finds none. Give the Command an update too.", f"status: {status}", "no status in the update"
    if wrote != status:
        return f"{rs}: the Command goes to the right node, but it writes another status than the table asks for.", f"status: {status}", f"status: {wrote}"
    return None


def test_command_goto():
    def check():
        from graph import APPROVAL_OVER, build_repair_graph
        g = build_repair_graph()
        dear, cheap = ("engineer_approval", "waiting for the engineer", " (sent to the executive engineer)"), ("schedule", "scheduled", " for tomorrow")
        cases = [(65_000, dear, "A repair that costs more than APPROVAL_OVER should go to engineer_approval."),
                 (18_000, cheap, "A cheaper repair should go to schedule."),
                 (APPROVAL_OVER, cheap, "Only repairs that cost more than APPROVAL_OVER need the engineer. One that costs exactly that much goes to schedule."),
                 (APPROVAL_OVER + 1, dear, "One rupee more than APPROVAL_OVER already needs the engineer.")]
        for estimate, (node, status, added), rule in cases:
            wrong = _what_is_wrong(estimate, node, status, rule)
            if wrong:
                return r.failed("command_goto", *wrong)
            got = g.invoke({"kind": "leak", "estimate": estimate}).get("status")
            if got != status + added:
                return r.failed("command_goto", f"Rs {estimate:,}: plan answers as it should, but the whole graph ends with another status. Does {node} still run after plan, and only that node?", status + added, got)
        other = r.with_constant("graph.py", "APPROVAL_OVER", 20_000)
        if other:
            goto = r.way(other.plan(r.state(other.plan, kind="leak", estimate=30_000)).goto)
            if goto != "engineer_approval":
                return r.failed("command_goto", "Check set APPROVAL_OVER to 20,000, and a repair for Rs 30,000 still did not go to the engineer. Compare the estimate with APPROVAL_OVER, not with a number of your own.",
                                "goto: engineer_approval", f"goto: {goto}")
        r.passed("command_goto", "The node chose where to go and what to write, in one return value.")
    r.task("command_goto", check)

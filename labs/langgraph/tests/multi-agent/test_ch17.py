import json

import r
from fake_openai import Reply

REPORT = "August bill held for a meter check."


def _command(got):
    """(goto, update) of a Command; goto as one name also when it was given as a list with one name."""
    from langgraph.types import Command
    if not isinstance(got, Command):
        return None, None
    goto = got.goto[0] if isinstance(got.goto, (list, tuple)) and len(got.goto) == 1 else got.goto
    return goto, got.update if isinstance(got.update, dict) else {}


def test_supervisor_route(fake, monkeypatch):
    def check():
        from langgraph.graph import END
        import team
        name = "supervisor_route"
        monkeypatch.setattr(team, "MAX_TURNS", 4)
        for choice, turns, want, why in [
            ("billing", None, "billing", "The model chose billing in a new case. The run should go there."),
            ("repairs", 1, "repairs", "The model chose repairs after one turn. The run should go there."),
            ("repairs", 3, "repairs", "The model chose repairs after three turns, and MAX_TURNS is 4. One turn is left, so the run should go there."),
            ("FINISH", None, END, "The model said FINISH. That is not a node: the run should end."),
            ("FINISH", 2, END, "The model said FINISH after two turns. That is not a node: the run should end."),
            ("billing", 4, END, "All four turns are used, and the model still wants billing. The limit should end the run."),
        ]:
            fake.script = lambda b, c=choice: Reply(json.dumps({"next": c, "reason": "a reason"}))
            state = {"messages": [("user", "My bill doubled.")]}
            try:
                got = team.supervisor(state if turns is None else {**state, "turns": turns})
            except KeyError as e:
                if e.args[0] != "turns":
                    raise
                return r.failed(name, "In a new case the state has no turns yet. Count a missing one as 0.", "turns: 1", "KeyError: 'turns'")
            goto, update = _command(got)
            if goto is None:
                return r.failed(name, "The supervisor should return a Command: it holds the next step and the update.", f"a Command to {want}", repr(got))
            if goto != want:
                return r.failed(name, why, r.node(want), r.node(goto))
            if want != END and update.get("turns") != (turns or 0) + 1:
                return r.failed(name, "The specialist is right, but the turn is not counted. Without the count, the limit can never end the run.",
                                f"turns: {(turns or 0) + 1}", f"turns: {update.get('turns', 'not in the update')}")
        r.passed(name, "The supervisor picks who acts next, and the run always ends.")
    r.task("supervisor_route", check)


def test_specialist_report(fake, monkeypatch):
    def check():
        from typing import Literal

        from langgraph.graph import END
        from langgraph.types import Command
        import team
        name = "specialist_report"

        def script(b):  # the agent looks something up first, then it reports
            return Reply(REPORT) if any(m.get("role") == "tool" for m in b["messages"]) else Reply.tool("recent_bills", {"phone": "98220"})

        fake.script = script
        got = team.specialist("billing", team.BILLING, team.BILLING_TOOLS)({"messages": [("user", "My number is 98220. My bill doubled.")]})
        if isinstance(got, dict):
            return r.failed(name, "The node returns only an update. No edge leads out of a specialist, so the run would end here. A Command can say where to go and carry the update.", 'a Command to "supervisor"', repr(got)[:200])
        goto, update = _command(got)
        if goto != "supervisor":
            return r.failed(name, "After its work, a specialist hands the case back to the supervisor.", "supervisor", "no Command" if goto is None else r.node(goto))
        said = r.messages(update)
        if not said:
            return r.failed(name, "The run goes back to the supervisor, but the report does not. Put it into the update, under messages.", REPORT, "no message in the update")
        if len(said) > 1:
            return r.failed(name, "The specialist hands over every message of its own run. The supervisor needs only the report.", "1 message", f"{len(said)} messages")
        if r.text(said[0]) != REPORT:
            return r.failed(name, "The message should be the specialist's report.", REPORT, r.text(said[0]))
        if said[0].name != "billing":
            return r.failed(name, "The report is there, but it is not signed. The variable report already carries the specialist's name.", "a message named billing", f"a message named {said[0].name}")

        def supervisor(state) -> Command[Literal["billing", "repairs", "__end__"]]:  # this task does not depend on the other one
            return Command(goto=["billing", "repairs", END][sum(m.type == "ai" for m in state["messages"])])

        monkeypatch.setattr(team, "supervisor", supervisor)
        fake.script = lambda b: Reply(REPORT)
        names = [m.name for m in team.build_graph().invoke({"messages": [("user", "My bill doubled, and the meter drips.")]}, {"recursion_limit": 20})["messages"][1:]]
        if names != ["billing", "repairs"]:
            return r.failed(name, "In the whole graph, each specialist should leave one signed report in the conversation.", ["billing", "repairs"], names)
        r.passed(name, "The specialist reports back under its own name, and the supervisor decides again.")
    r.task("specialist_report", check)

"""Chapter 17: the same case for the same two offices, in two other shapes.

    python shapes.py subagents    a desk asks the offices, as if they were tools
    python shapes.py handoff      one office hands the case over to the next
"""
import sys
import time

from langchain.agents import create_agent
from langchain.messages import AIMessage
from langchain.tools import tool
from langchain_core.tracers.run_collector import RunCollectorCallbackHandler
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.types import Command

from offices import BILLING_TOOLS, REPAIR_TOOLS
from team import BILLING, REPAIRS, model

DESK = ("You are Harsh, the Ujjwal Nagar Water Board's desk. Ask the offices for every problem the citizen raised, and "
        "ask each office once. Then answer the citizen in at most three sentences, in plain text.")
PASS_ON = " If the citizen has a problem for another office too, your last step is to hand the case over to that office."


def subagents():
    """One agent talks to the citizen. Its tools are other agents."""
    billing = create_agent(model(), tools=BILLING_TOOLS, system_prompt=BILLING)
    repairs = create_agent(model(), tools=REPAIR_TOOLS, system_prompt=REPAIRS)

    @tool
    def ask_billing(task: str) -> str:
        """The billing office: bills and meter readings. The task must name the citizen's phone number and the problem."""
        return billing.invoke({"messages": [("user", task)]})["messages"][-1].content

    @tool
    def ask_repairs(task: str) -> str:
        """The repair office: leaks, broken parts, visits. The task must name the citizen's phone number and the problem."""
        return repairs.invoke({"messages": [("user", task)]})["messages"][-1].content

    desk = create_agent(model(), tools=[ask_billing, ask_repairs], system_prompt=DESK)
    return desk


def handoff():
    """No desk and no supervisor. The office that has the case decides who gets it next."""

    @tool
    def hand_over_to_repairs(report: str) -> Command:
        """Hand the case over to the repair office (leaks, broken parts, visits). In report, say what you found and did."""
        return Command(goto="repairs", graph=Command.PARENT, update={"messages": [AIMessage(report, name="billing")]})

    graph = StateGraph(MessagesState)
    graph.add_node("billing", create_agent(model(), tools=[*BILLING_TOOLS, hand_over_to_repairs], system_prompt=BILLING + PASS_ON))
    graph.add_node("repairs", create_agent(model(), tools=REPAIR_TOOLS, system_prompt=REPAIRS, name="repairs"))
    graph.add_edge(START, "billing")
    return graph.compile()


def calls(run) -> int:
    """How often a model was called in this run, the offices' own calls included."""
    return (run.run_type == "llm") + sum(calls(part) for part in run.child_runs)


record, start = RunCollectorCallbackHandler(), time.monotonic()
case = "My number is 98220. My August bill is Rs 2,400 instead of about Rs 600, and the meter outside is dripping."
app = {"subagents": subagents, "handoff": handoff}[sys.argv[1]]()
state = app.invoke({"messages": [("user", case)]}, {"callbacks": [record]})
for m in state["messages"][1:]:
    if m.type == "ai" and m.tool_calls:
        print("  asks:", *(f"{c['name']}({c['args']})" for c in m.tool_calls), sep="\n    ")
    else:
        print(f"  [{m.name or 'desk'}] {m.content}")
print(f"  ({calls(record.traced_runs[0])} calls to the model, {time.monotonic() - start:.1f} seconds)")

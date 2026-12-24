"""Chapter 13: one run as a tree. Every node, every call to the model and every tool, with its time and its tokens.

    python watch.py "Is there water in Mill Lane right now?"
"""
import sys

from langchain_core.tracers.run_collector import RunCollectorCallbackHandler

import live  # the loop, with the tool that asks the sensors
import pressure_service


def show(run, depth: int = 0) -> None:
    """One line for this piece of the run, then the pieces inside it."""
    note = str(run.inputs) if run.run_type == "tool" else ""
    if run.run_type == "llm" and run.outputs:
        used = run.outputs["generations"][0][0]["message"]["kwargs"]["usage_metadata"]
        note = f"{used['input_tokens']} tokens in, {used['output_tokens']} out"
    if run.error:
        note += "  STOPPED: " + run.error.split("Traceback")[0]
    seconds = (run.end_time - run.start_time).total_seconds()
    print(f"{seconds:5.2f} s  {'    ' * depth}{run.name}  {note}".rstrip())
    for part in run.child_runs:
        show(part, depth + 1)


pressure_service.start()
record = RunCollectorCallbackHandler()
config = {"configurable": {"thread_id": "98220"}, "callbacks": [record]}
try:
    state = live.build_graph().invoke({"messages": [("user", " ".join(sys.argv[1:]))]}, config)
    print(state["messages"][-1].content)
finally:
    show(record.traced_runs[0])  # also when the run has failed

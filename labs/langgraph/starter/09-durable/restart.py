"""Chapter 9: the computer is restarted while the supplier's receipt is on its way.

    python restart.py J-105 sudden     the restart stops the program at once, in the middle of a step
    python restart.py J-106 clean      the program finishes its step first, and stops then
    python restart.py J-105            the next morning: the same job, started again
"""
import os
import signal
import sys
import time

from langgraph.errors import GraphDrained
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import RunControl

import board
from job import Job, open_saver

job, how = sys.argv[1], (sys.argv + [""])[2]


def order_parts(state: Job) -> dict:
    line = board.order_parts(state["job"])  # the supplier has the order
    print("  parts ordered, waiting for the receipt ...", flush=True)
    if how:
        os.kill(os.getpid(), signal.SIGTERM)  # what every program gets when the computer shuts down
    time.sleep(1)  # the receipt takes a second
    return {"log": [line]}


def notify_citizen(state: Job) -> dict:
    return {"log": [board.send_sms(state["job"])]}


graph = StateGraph(Job)
graph.add_node("order_parts", order_parts)
graph.add_node("notify_citizen", notify_citizen)
graph.add_edge(START, "order_parts")
graph.add_edge("order_parts", "notify_citizen")
graph.add_edge("notify_citizen", END)
app = graph.compile(checkpointer=open_saver())

control = RunControl()
if how == "clean":
    signal.signal(signal.SIGTERM, lambda *_: control.request_drain("the computer is restarted"))

config = {"configurable": {"thread_id": job}}
waiting = app.get_state(config).next
print(f"{job}: " + (f"continuing at {waiting[0]}" if waiting else "starting"))
try:
    app.invoke(None if waiting else {"job": job}, config, control=control, durability="sync")
    print("done")
except GraphDrained as stop:
    print(f"stopped cleanly: {stop.reason}. Saved: next step is {app.get_state(config).next}")

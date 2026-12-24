"""A slow tool says how far it is, and the program shows it at once. Run with  python bus_progress.py"""
import time

from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool


@tool
def next_buses(runtime: ToolRuntime) -> str:
    """The time of the next bus at every stop near the co-op."""
    found = []
    for stop, leaves in {"Pimpalgaon": "14:20", "Ozar": "14:45", "Niphad": "15:10"}.items():
        runtime.stream_writer({"progress": f"asking the bus stand of {stop}"})
        time.sleep(1)  # the bus stand takes its time
        found.append(f"{stop} {leaves}")
    return ", ".join(found)


agent = create_agent("openai:ai-chat", tools=[next_buses],
                     system_prompt="You help farmers get to the market. Answer in one short sentence.")
question = {"messages": [{"role": "user", "content": "Which stop near the co-op has the next bus?"}]}

start = time.perf_counter()
for part in agent.stream(question, stream_mode=["updates", "custom"], version="v2"):
    shown = part["data"] if part["type"] == "custom" else " and ".join(part["data"]) + " has finished"
    print(f"{time.perf_counter() - start:5.2f}s  {part['type']}: {shown}")

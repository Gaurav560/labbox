"""Two wrappers around the bus stand's tool: one takes the time, one closes the gate. Run with  python bus_timer.py"""
import time

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain.messages import ToolMessage
from langchain.tools import tool

PROMPT = "You help farmers get to the market by bus. Answer in one short sentence."
QUESTION = {"messages": [{"role": "user", "content": "When does the next bus leave Pimpalgaon?"}]}


@tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    time.sleep(0.5)  # a slow timetable
    return "14:20"


@wrap_tool_call
def take_the_time(request, handler):
    """Lets the tool run, and measures how long it takes."""
    start = time.perf_counter()
    result = handler(request)
    print(f"  {request.tool_call['name']} took {time.perf_counter() - start:.1f} seconds and gave {result.content}")
    return result


@wrap_tool_call
def strike(request, handler):
    """Never calls handler, so the tool does not run. The model gets this message in place of its result."""
    return ToolMessage(content="The bus drivers are on strike today.", tool_call_id=request.tool_call["id"])


for wrapper in [take_the_time, strike]:
    agent = create_agent("openai:ai-chat", tools=[next_bus], system_prompt=PROMPT, middleware=[wrapper])
    print(wrapper.name)
    print("  answer:", agent.invoke(QUESTION)["messages"][-1].content)

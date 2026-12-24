"""Chapter 11's bus helper, streamed in two ways. Run with  python bus_stream.py"""
from langchain.agents import create_agent
from langchain.tools import tool


@tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    return "14:20"


agent = create_agent("openai:ai-chat", tools=[next_bus],
                     system_prompt="You help farmers get to the market. Answer in one short sentence.")
question = {"messages": [{"role": "user", "content": "When does the next bus leave Pimpalgaon?"}]}

print('stream_mode="updates": one part for every finished step')
for part in agent.stream(question, stream_mode="updates", version="v2"):
    for step, update in part["data"].items():
        print(f"  {step} has finished, new messages: {len(update['messages'])}")

print('stream_mode="messages": every piece, behind the step it comes from', end="")
last = None
for part in agent.stream(question, stream_mode="messages", version="v2"):
    chunk, metadata = part["data"]
    step = metadata["langgraph_node"]
    if step != last:
        print(f"\n  {step}:", end="")
    print(f" {chunk.content!r}", end="", flush=True)
    last = step
print()

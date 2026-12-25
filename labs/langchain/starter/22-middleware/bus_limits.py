"""Two more middlewares for the bus stand: a limit, and a summary. Run with  python bus_limits.py"""
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, SummarizationMiddleware
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

PROMPT = "You help farmers get to the market by bus. Answer in one short sentence."


@tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    return "14:20"


print("A run that may ask the model once:")
agent = create_agent("openai:ai-chat", tools=[next_bus], system_prompt=PROMPT,
                     middleware=[ModelCallLimitMiddleware(run_limit=1, exit_behavior="end")])
for message in agent.invoke({"messages": [{"role": "user", "content": "When does the next bus leave Pimpalgaon?"}]})["messages"]:
    print(f"  {type(message).__name__}: {message.content or message.tool_calls}")

print("A conversation that is summarised from 4 messages on, and keeps the newest one:")
agent = create_agent("openai:ai-chat", tools=[], system_prompt=PROMPT, checkpointer=InMemorySaver(),
                     middleware=[SummarizationMiddleware("openai:ai-chat", trigger=("messages", 4), keep=("messages", 1))])
thread = {"configurable": {"thread_id": "meera"}}
for text in ["I am Meera. I wait in Pimpalgaon with 12 crates of tomatoes.", "My brother Anil waits in Ozar.", "In which village is my brother?"]:
    messages = agent.invoke({"messages": [{"role": "user", "content": text}]}, thread)["messages"]
    print(f"  > {text}\n    {messages[-1].content}\n    ({len(messages)} messages in the thread)")
print("The thread begins with this message now:\n")
print(messages[0].content)

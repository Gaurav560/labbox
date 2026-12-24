"""An agent for another job, asked twice: once without a checkpointer, once with one. Run with  python bus_memory.py"""
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

PROMPT = "You help farmers get to the market by bus. Answer in one short sentence."


def talk(agent, config):
    for text in ["I am Meera. I wait for the bus in Pimpalgaon.", "Where do I wait?"]:
        result = agent.invoke({"messages": [{"role": "user", "content": text}]}, config)
        print(f"  > {text}\n    {result['messages'][-1].content}")
        print(f"    (messages in the result: {len(result['messages'])})")


print("Without a checkpointer:")
talk(create_agent("openai:ai-chat", tools=[], system_prompt=PROMPT), {})
print("With a checkpointer:")
talk(create_agent("openai:ai-chat", tools=[], system_prompt=PROMPT, checkpointer=InMemorySaver()),
     {"configurable": {"thread_id": "meera"}})

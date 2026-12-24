"""Chapter 12, the same sum behind two descriptions: run with  python two_tools.py"""
from langchain.agents import create_agent
from langchain.tools import tool

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words. Use your tools for rates and charges; never calculate or guess them yourself."
QUESTIONS = ["What does the van cost for a trip of 12.5 km?", "How many kilos of onion seed do I need for 2.5 acres?"]


@tool
def calc2(x: float) -> int:
    """Calculates a value for a farm."""
    return int(x * 18)


@tool
def van_price(km: float) -> int:
    """The price in rupees of the co-op's van for a trip of some kilometres (Rs 18 per km)."""
    return int(km * 18)


for one_tool in (calc2, van_price):
    agent = create_agent("openai:ai-chat", tools=[one_tool], system_prompt=SYSTEM)
    print(f"--- {one_tool.name}: {one_tool.description}")
    for question in QUESTIONS:
        result = agent.invoke({"messages": [{"role": "user", "content": question}]})
        calls = [f"{call['name']}{call['args']}" for m in result["messages"] for call in getattr(m, "tool_calls", None) or []]
        print(f"> {question}\n  tool calls: {calls or 'none'}\n  {result['messages'][-1].content}")

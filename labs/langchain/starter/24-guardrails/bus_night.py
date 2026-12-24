"""A guard for the bus stand: at night nobody asks the model. Run with  python bus_night.py"""
from langchain.agents import create_agent
from langchain.agents.middleware import before_agent
from langchain.messages import AIMessage

PROMPT = "You help farmers get to the market by bus. Answer in one short sentence."
CLOSED = "The bus stand is closed until 5 in the morning. The first bus leaves at 05:30."


@before_agent(can_jump_to=["end"])
def closed_at_night(state, runtime):
    """Runs once, before the agent starts. From 22 o'clock on, the answer is fixed and the run ends."""
    if runtime.context["hour"] >= 22:
        return {"messages": [AIMessage(CLOSED)], "jump_to": "end"}
    return None


agent = create_agent("openai:ai-chat", tools=[], system_prompt=PROMPT, context_schema=dict, middleware=[closed_at_night])
question = {"messages": [{"role": "user", "content": "Do I need a ticket for a crate of onions?"}]}
for hour in [14, 23]:
    result = agent.invoke(question, context={"hour": hour})["messages"]
    asked = sum(1 for m in result if m.type == "ai" and m.usage_metadata)
    print(f"{hour} o'clock, model calls: {asked} | {result[-1].content}")

"""A system prompt that is made new for every model call: it says what time it is. Run with  python bus_prompt.py"""
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, dynamic_prompt

PROMPT = "You help farmers get to the market by bus. Answer in one short sentence."


@dynamic_prompt
def prompt_with_the_time(request: ModelRequest) -> str:
    """Runs before every model call. The time comes from the context of the run."""
    now = request.runtime.context["now"]
    return f"{PROMPT} The time is {now}."


agent = create_agent("openai:ai-chat", tools=[], context_schema=dict, middleware=[prompt_with_the_time])
question = {"messages": [{"role": "user", "content": "Has the bus at 14:20 left already?"}]}
for now in ["14:05", "14:40"]:
    print(now, "|", agent.invoke(question, context={"now": now})["messages"][-1].content)

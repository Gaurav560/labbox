"""What a tool's error does to a run: first without middleware, then with it. Run with  python bus_errors.py"""
from langchain.agents import create_agent
from langchain.agents.middleware import ToolErrorMiddleware
from langchain.tools import tool

PROMPT = "You help farmers get to the market by bus. Answer in one short sentence."
QUESTION = {"messages": [{"role": "user", "content": "When does the next bus leave Pimpalgaon?"}]}


@tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    raise TimeoutError("timetable-db.internal:5432 did not answer")  # as if the timetable's database were down


def explain(error: Exception, request) -> str | None:
    """A timetable that does not answer is explained. Every other error stops the run."""
    if isinstance(error, TimeoutError):
        return "The timetable does not answer at the moment. Try again in a few minutes."
    return None


print("Without middleware:")
try:
    create_agent("openai:ai-chat", tools=[next_bus], system_prompt=PROMPT).invoke(QUESTION)
except TimeoutError as error:
    print("  the run stopped with TimeoutError:", error)

print("With ToolErrorMiddleware(explain):")
agent = create_agent("openai:ai-chat", tools=[next_bus], system_prompt=PROMPT, middleware=[ToolErrorMiddleware(explain)])
for message in agent.invoke(QUESTION)["messages"]:
    print(f"  {type(message).__name__}: {message.content or message.tool_calls}")

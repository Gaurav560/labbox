"""Chapter 11: run with  python main.py"""
from agent import navin_agent, tools_used

agent = navin_agent()
for question in ["What does it cost to keep 25 crates of tomatoes for a week?", "What is the garlic rate today?"]:
    print(f"> {question}")
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    except ValueError as error:  # a tool raised it, and create_agent lets a tool's exception through (chapter 22 changes that)
        print(f"The run stopped. {type(error).__name__}: {error}\n")
        continue
    print(f"{result['messages'][-1].content}\n  tools: {tools_used(result)}, {len(result['messages'])} messages\n")

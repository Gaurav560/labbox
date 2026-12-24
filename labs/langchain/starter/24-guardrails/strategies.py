"""What each strategy of PIIMiddleware makes of a message, without a model. Run with  python strategies.py"""
from langchain.agents.middleware import PIIMiddleware
from langchain.messages import HumanMessage

TEXT = "Please write to ravi.patil@example.com about my loan."

print("The member writes:", TEXT)
for strategy in ["redact", "mask", "hash", "block"]:
    guard = PIIMiddleware("email", strategy=strategy)
    try:
        changed = guard.before_model({"messages": [HumanMessage(TEXT)]}, None)  # what an agent does before a model call
        print(f"{strategy:>6}: {changed['messages'][0].content}")
    except Exception as error:
        print(f"{strategy:>6}: the run stops with {type(error).__name__}: {error}")

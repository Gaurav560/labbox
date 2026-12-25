"""One day at the tanker desk, played with your graph from tankers.py. Compare every line with the lesson's table."""
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from tankers import build_graph

DAY = [
    ("chat-1", {"text": "Please send a tanker.", "house": "14 Tilak Nagar"}),
    ("chat-1", {"text": "One more, please."}),
    ("chat-1", "yes"),
    ("chat-2", {"text": "We need water here.", "house": "14 Tilak Nagar"}),
    ("chat-2", "no"),
    ("chat-3", {"text": "Please send a tanker."}),
    ("chat-3", {"text": "Sorry, this one.", "house": "3 Dam Road"}),
    ("chat-4", {"text": "Our tank is empty.", "house": "3 Dam Road"}),
    ("chat-5", {"text": "Can we have a tanker?", "house": "3 Dam Road"}),
    ("chat-4", "yes"),
    ("chat-5", "yes"),
    ("chat-3", {"text": "And one for tomorrow, please."}),
]

app = build_graph(InMemorySaver(), InMemoryStore())
for chat, what in DAY:
    if isinstance(what, str):
        print(f"{chat} | the engineer says {what}")
        what = Command(resume={"approve": what == "yes"})
    else:
        print(f"{chat} > {what['text']}" + (f" ({what['house']})" if "house" in what else ""))
    state = app.invoke(what, {"configurable": {"thread_id": chat}})
    print("  reply:", state.get("reply"))
    for question in state.get("__interrupt__", []):
        print("  the engineer is asked:", question.value)

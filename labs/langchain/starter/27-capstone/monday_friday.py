"""Chapter 27: one member, two conversations, one store. Run with  python monday_friday.py"""
from langgraph.store.memory import InMemoryStore

from navin import Member, navin_agent

store = InMemoryStore()
agent = navin_agent(store=store)
ravi, asha = Member("M-104", "Ravi Patil"), Member("M-221", "Asha Shinde")


def say(member: Member, thread: str, text: str) -> None:
    config = {"configurable": {"thread_id": thread}}
    result = agent.invoke({"messages": [{"role": "user", "content": text}]}, config, context=member)
    print(f"[{member.name}, {thread}] > {text}\n    {result['messages'][-1].content}\n")


say(ravi, "monday", "I farm 3 acres of onions in Lasalgaon.")
say(ravi, "friday", "How much crop loan can I get for my whole farm?")
for member in (ravi, asha):
    print(f"the store holds for {member.name}:", [item.value for item in store.search((member.member_id, "facts"))])

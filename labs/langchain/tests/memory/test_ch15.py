import r
from fake_openai import Reply
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver


def say(text):
    return {"messages": [{"role": "user", "content": text}]}


def test_memory_agent(fake):
    def check():
        from memory import SYSTEM, memory_agent
        try:
            agent = memory_agent()
        except TypeError as e:
            if "Invalid checkpointer" not in str(e):
                raise
            return r.failed("memory_agent", "the checkpointer has to be a saver that exists. InMemorySaver is only the kind of saver; with round brackets behind the name you make one.",
                            "an InMemorySaver object", str(e).split("Received ")[-1].split(".")[0])
        if other := r.no_agent(agent):
            return r.failed("memory_agent", f"memory_agent() gives back {other}.")
        saver = getattr(agent, "checkpointer", None)
        if saver is None:
            return r.failed("memory_agent", "this agent has no checkpointer, so it forgets everything after each invoke. Give create_agent one more argument.", "an InMemorySaver", None)
        if saver is True:
            return r.failed("memory_agent", "True is not a place to keep a conversation. Give the checkpointer an InMemorySaver.", "an InMemorySaver", True)
        fake.script = lambda b: Reply(f"reply {len(fake.chat_requests)}")
        thread = {"configurable": {"thread_id": "t"}}
        agent.invoke(say("I am Ravi"), thread)
        agent.invoke(say("Who am I?"), thread)
        first, second = fake.chat_requests[0], fake.chat_requests[-1]
        talk = [m.get("content") for m in second["messages"] if m["role"] != "system"]
        if talk != ["I am Ravi", "reply 1", "Who am I?"]:
            return r.failed("memory_agent", "the second request on the same thread should hold the whole conversation so far.", ["I am Ravi", "reply 1", "Who am I?"], talk)
        if first.get("model") != "ai-chat":
            return r.failed("memory_agent", "the request asks for a model the lab does not have. The name is openai:ai-chat.", "ai-chat", first.get("model"))
        if sorted(fake.tool_names(first)) != ["mandi_price", "storage_cost"]:
            return r.failed("memory_agent", "Navin remembers now, but it needs both tools of the co-op too, as in chapter 11: mandi_price and storage_cost.",
                            "['mandi_price', 'storage_cost']", sorted(fake.tool_names(first)))
        if SYSTEM not in " ".join(fake.texts(first, "system")):
            return r.failed("memory_agent", "Navin remembers now, but it does not get its instructions. Give SYSTEM to the agent as its system prompt, as in chapter 11.",
                            SYSTEM[:60] + "...", (fake.texts(first, "system") or ["no system message"])[0][:60])
        r.passed("memory_agent", "The checkpointer saves the conversation after every step, and the next message on the same thread starts from there.")
    r.task("memory_agent", check)


def test_thread_per_member(fake):
    def check():
        from memory import ask
        agent = create_agent("openai:ai-chat", tools=[], system_prompt="The agent of this check.", checkpointer=InMemorySaver())
        fake.script = lambda b: Reply(f"reply {len(fake.chat_requests)}")
        got = ask(agent, "M-104", "I am Ravi")
        if not fake.chat_requests:
            return r.failed("thread_per_member", f"ask gives back {got!r} and never asks the agent. Call the agent with invoke.")
        if len(fake.chat_requests) > 1:
            return r.failed("thread_per_member", "one message ran the agent twice. Both runs are paid for, and the member's message stands in the thread twice. Run the agent once, and keep the result in a variable.", 1, len(fake.chat_requests))
        if fake.texts(fake.chat_requests[0], "system") != ["The agent of this check."]:
            return r.failed("thread_per_member", "ask gets an agent and has to use that one. It asked another agent, and a new agent has an empty memory.")
        if fake.texts(fake.chat_requests[0], "user") != ["I am Ravi"]:
            return r.failed("thread_per_member", "ask(agent, \"M-104\", \"I am Ravi\") should send the member's text as the user's message.", ["I am Ravi"], fake.texts(fake.chat_requests[0], "user"))
        if got is None:
            return r.failed("thread_per_member", "ask asks the agent, but gives back None: the return is missing.", "reply 1", None)
        if not isinstance(got, str):
            what = "the whole result of the run" if isinstance(got, dict) else "a list" if isinstance(got, list) else "the message object, not its text"
            return r.failed("thread_per_member", f"ask gives back {what}. The answer is the content of the last message.", "reply 1", type(got).__name__)
        if got != "reply 1":
            return r.failed("thread_per_member", "ask should give back the text of the last message in the result.", "reply 1", repr(got))
        got = ask(agent, "M-221", "Who am I?")
        users = fake.texts(fake.chat_requests[-1], "user")
        if users != ["Who am I?"]:
            return r.failed("thread_per_member", "Asha (M-221) wrote her first message, and the model also got Ravi's words. Both members share one thread. The thread id has to be the member's id.",
                            ["Who am I?"], users)
        got = ask(agent, "M-104", "And my name?")
        users = fake.texts(fake.chat_requests[-1], "user")
        if users[:-1] != ["I am Ravi"] and users.count("I am Ravi") > 1:
            return r.failed("thread_per_member", "Ravi's first message reached the model twice. The thread keeps the older messages already, so send only the new one.", ["I am Ravi", "And my name?"], users)
        if users != ["I am Ravi", "And my name?"]:
            return r.failed("thread_per_member", "Ravi (M-104) wrote again, but his first message was not sent along. Every message of a member needs the same thread id, the member's id.",
                            ["I am Ravi", "And my name?"], users)
        if got != "reply 3":
            return r.failed("thread_per_member", "ask should give back the text of the last message in the result.", "reply 3", repr(got))
        r.passed("thread_per_member", "One thread per member: Ravi's conversation goes on, Asha's starts empty, and neither sees the other's.")
    r.task("thread_per_member", check)

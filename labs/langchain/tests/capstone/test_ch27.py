from types import SimpleNamespace

import r
from fake_openai import Reply


def test_remember_fact(fake):
    def check():
        from langgraph.store.memory import InMemoryStore
        from navin import Member, navin_agent, remember
        store = InMemoryStore()
        agent = navin_agent(store=store)
        ravi, asha = Member("M-104", "Ravi Patil"), Member("M-221", "Asha Shinde")

        def save(member, thread, fact):
            """One message in which the model calls remember. Gives back what the tool answered."""
            fake.reset()
            fake.script = lambda b: Reply.tool("remember", {"fact": fact}) if len(fake.chat_requests) == 1 else Reply("Noted.")
            result = agent.invoke({"messages": [{"role": "user", "content": fact}]}, {"configurable": {"thread_id": thread}}, context=member)
            return [m.content for m in result["messages"] if m.type == "tool"][-1]

        more = set()

        def facts(member_id):
            """What the store holds for a member. A value may have more in it than the fact, like the day: member_prompt does not look at that."""
            values = [i.value for i in store.search((member_id, "facts"), limit=1000)]
            full = [isinstance(v, dict) and "fact" in v for v in values]
            more.update(k for v, ok in zip(values, full) if ok for k in v if k != "fact")
            return [{"fact": v["fact"]} if ok else v for v, ok in zip(values, full)]

        try:
            answer = save(ravi, "a", "grows onions on 3 acres")
        except KeyError as e:
            if str(e) != "'fact'" or not facts("M-104"):
                raise
            return r.failed("remember_fact", "the value has another name than the one that member_prompt reads: it looks for fact, and stopped with KeyError: 'fact'.", [{"fact": "grows onions on 3 acres"}], facts("M-104"))
        if facts("M-104") != [{"fact": "grows onions on 3 acres"}]:
            places = [place for place, items in getattr(store, "_data", {}).items() if items]  # where the fact went instead
            why = "one fact was saved for M-104, and this is what the store holds under (\"M-104\", \"facts\")."
            if places and isinstance(places[0], str):
                why += f" Your fact stands under the plain text {places[0]!r}. A namespace is a tuple, and this one has two names."
            elif places and not facts("M-104"):
                why += f" Your fact stands under {places[0]}. member_prompt says where it looks."
            elif not places and str(answer).startswith("Saved"):
                why += " The tool said \"Saved.\", but nothing came into the store that the agent was given. That is runtime.store."
            return r.failed("remember_fact", why, [{"fact": "grows onions on 3 acres"}], facts("M-104") or f"nothing (the tool answered: {answer})")
        if str(answer).strip().rstrip(".").lower() != "saved":
            none = " It answers nothing now: the return is missing." if answer == "null" else ""
            return r.failed("remember_fact", "the fact is in the store, but the tool must also answer \"Saved.\", so the model knows it worked." + none, "Saved.", answer)
        save(ravi, "a", "lives in Lasalgaon")
        if len(facts("M-104")) != 2:
            return r.failed("remember_fact", "two facts were saved for M-104 and only one is left: the second took the place of the first, because "
                            "both had the same key. Every fact needs a key of its own.", 2, len(facts("M-104")))
        save(asha, "b", "grows grapes on 1.5 acres")
        if facts("M-221") != [{"fact": "grows grapes on 1.5 acres"}] or len(facts("M-104")) != 2:
            return r.failed("remember_fact", "a fact Asha (M-221) told Navin must be kept under M-221, not under another member. Take the id from the runtime's context.",
                            {"M-104": 2, "M-221": 1}, {"M-104": len(facts("M-104")), "M-221": len(facts("M-221"))})
        for n in range(8):  # now ten facts are stored; a key made by counting the found items starts to repeat
            store.put(("M-104", "facts"), f"older-{n}", {"fact": f"older fact {n}"})
        save(ravi, "a", "has a well")
        save(ravi, "a", "owns a tractor")
        if len(facts("M-104")) != 12:
            return r.failed("remember_fact", "M-104 told Navin 12 facts, and one was lost. store.search gives back at most 10 items, so counting them "
                            "gives the same key again and again. Use a key that cannot repeat, such as str(uuid.uuid4()).", 12, len(facts("M-104")))
        run = getattr(remember, "func", None)
        if run:  # a hundred facts, saved by the tool's own function: a key from a small range of numbers comes up twice
            many = InMemoryStore()
            runtime = SimpleNamespace(store=many, context=ravi, state={"messages": []}, config={}, tool_call_id="1", stream_writer=lambda _: None)
            try:
                for n in range(100):
                    run(fact=f"fact number {n}", runtime=runtime)
                left = len(many.search(("M-104", "facts"), limit=1000))
            except Exception:  # noqa: BLE001  it needs more than this stand-in for a runtime has: the runs above were real ones, and they went well
                left = 100
            if left != 100:
                return r.failed("remember_fact", f"M-104 told Navin 100 facts, and {left} are left: some keys came up twice. A short random number repeats sooner than one thinks. str(uuid.uuid4()) does not.", 100, left)
        fake.reset()
        fake.script = lambda b: Reply("Hello Asha.")
        agent.invoke({"messages": [{"role": "user", "content": "Hello"}]}, {"configurable": {"thread_id": "new-thread"}}, context=asha)
        system = " ".join(fake.texts(fake.chat_requests[-1], "system"))
        if "grows grapes on 1.5 acres" not in system:
            return r.failed("remember_fact", "the fact should reach the member's next conversation through member_prompt.")
        r.passed("remember_fact", "A fact saved in one conversation, known in the next: long-term memory, kept apart for every member."
                 + (f" Beside the fact, your values also hold {', '.join(sorted(map(str, more)))}. Navin does not read that yet, and it does no harm." if more else ""))
    r.task("remember_fact", check)


def test_chat_endpoint(fake):
    def check():
        from fastapi.exceptions import ResponseValidationError
        from fastapi.testclient import TestClient
        import app as web
        from booking import BOOKINGS
        client = TestClient(web.app)

        def chat(member_id, message, answer="Fine."):
            fake.reset()
            fake.script = lambda b: Reply(answer)
            res = client.post("/chat", json={"member_id": member_id, "message": message})
            return res.status_code, res.json()

        def system():
            return " ".join(fake.texts(fake.chat_requests[-1], "system"))

        def heard():
            return " ".join(fake.texts(fake.chat_requests[-1], "user"))

        want = {"status": "answered", "answer": "Hello Ravi, how can I help?"}
        try:
            code, got = chat("M-104", "Hello, I grow onions", "Hello Ravi, how can I help?")
        except AttributeError as e:
            if "member_id" not in str(e):
                raise
            return r.failed("chat_endpoint", "the agent stopped because it does not know who is asking (member_prompt found no member). Pass context= with a Member when you run the agent.")
        except ResponseValidationError as e:  # FastAPI holds what chat gives back against its -> dict
            gave = e.body
            if gave is None:
                return r.failed("chat_endpoint", "chat gives back None: the return is missing.", want, None)
            return r.failed("chat_endpoint", f"chat gives back a {type(gave).__name__}, and the website waits for a dictionary with status and answer. Give back what reply() makes of the result.", want, gave)
        if code != 200 or got != want:
            return r.failed("chat_endpoint", "a plain question should come back as an answer: run the agent with the member's message and give back what reply() makes of the result.", want, got)
        if "Hello, I grow onions" not in heard():
            return r.failed("chat_endpoint", "the member's message did not reach the model.", "Hello, I grow onions", heard())
        if len(fake.chat_requests) > 1:
            return r.failed("chat_endpoint", "the agent ran twice for one message. The co-op pays for both runs, and the message stands in the thread twice. Run it once, and keep the result in a variable.", 1, len(fake.chat_requests))
        if "Ravi Patil (M-104)" not in system():
            return r.failed("chat_endpoint", "the agent does not know who is asking: pass context= with a Member that has this member's id and name.",
                            "You are talking to Ravi Patil (M-104).", system()[-60:])
        chat("M-221", "Hello, I grow grapes")
        if "Asha Shinde (M-221)" not in system():
            return r.failed("chat_endpoint", "M-221 wrote, and the agent was told that somebody else is asking. The Member must be made from this request.",
                            "You are talking to Asha Shinde (M-221).", system()[-60:])
        if "I grow onions" in heard():
            return r.failed("chat_endpoint", "Asha's conversation contains Ravi's message: both use the same thread. The thread id must be the member's own id.",
                            "Hello, I grow grapes", heard())
        chat("M-104", "What do I grow?")
        if "Hello, I grow onions" not in heard():
            return r.failed("chat_endpoint", "Ravi's second message started a new conversation. Use the same thread for every message of one member: their member id. "
                            "(And the same agent, the one at the top of the file: a new agent has an empty memory.)",
                            "Hello, I grow onions What do I grow?", heard())
        try:
            code, got = chat("M-777", "Hello")
        except KeyError:
            code, got = 500, "KeyError: 'M-777'"
        if code != 200 or "a member (M-777)" not in system():
            return r.failed("chat_endpoint", "a member who is not in NAMES must get an answer too, under the name \"a member\". NAMES.get takes a second value for that.",
                            "You are talking to a member (M-777).", got if code != 200 else system()[-60:])

        booking = {"status": "waiting_for_manager", "action": "book_storage", "args": {"crates": 80, "days": 10, "crop": "onion"}}
        fake.reset()
        fake.script = lambda b: Reply.tool("book_storage", booking["args"]) if len(fake.chat_requests) == 1 else Reply("Booked.")
        got = client.post("/chat", json={"member_id": "M-221", "message": "Book 80 crates"}).json()
        if got != booking:
            return r.failed("chat_endpoint", "a booking should come back as waiting_for_manager, with the tool and its arguments.", booking, got)
        try:
            code, got = chat("M-221", "What is the onion rate today?")
        except Exception as e:  # noqa: BLE001
            if not fake.chat_requests:  # the agent did not run, which is right; what came after it stopped
                return r.failed("chat_endpoint", f"M-221 wrote again while the booking was waiting, and your code stopped with {type(e).__name__}. reply() reads the result of a "
                                "run: a dictionary, with the pauses under the name __interrupt__.", booking, e)
            code, got = 500, str(e)[:160]  # the agent ran, and the model refused the conversation
        if BOOKINGS:
            return r.failed("chat_endpoint", "M-221 only wrote again, and the booking was made, though the manager has not decided anything. A Command with a decision belongs into decide, "
                            "for the manager. Here the waiting booking is only given back once more.", booking, got)
        if fake.chat_requests:
            return r.failed("chat_endpoint", "M-221 wrote again while the booking was still waiting, and the agent ran. The booking's tool call has no result yet, so "
                            "the model refuses this conversation, now and for every later message. Look first whether something waits in this thread.", booking, got)
        if got != booking:
            return r.failed("chat_endpoint", "M-221 wrote again while the booking was waiting: give the waiting booking back once more.", booking, got)
        code, got = chat("M-104", "Is the office open?")
        if got.get("status") != "answered":
            return r.failed("chat_endpoint", "only Asha's booking waits, but Ravi was stopped too. Look at the state of this member's own thread.", "answered", got)
        fake.reset()
        fake.script = lambda b: Reply("Booked.")
        got = client.post("/manager/decide", json={"member_id": "M-221", "decision": {"type": "approve"}}).json()
        if got != {"status": "answered", "answer": "Booked."}:
            return r.failed("chat_endpoint", "after the manager approves, the same thread should finish.", {"status": "answered", "answer": "Booked."}, got)
        code, got = chat("M-221", "Thank you", "You are welcome.")
        if got != {"status": "answered", "answer": "You are welcome."}:
            return r.failed("chat_endpoint", "after the decision the member should be able to chat again.", {"status": "answered", "answer": "You are welcome."}, got)
        r.passed("chat_endpoint", "Navin is a web service: every member has their own thread, and a booking waits for the manager without breaking the chat.")
    r.task("chat_endpoint", check)

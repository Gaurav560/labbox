import r
from fake_openai import Reply

ONIONS = {"crates": 80, "days": 10, "crop": "onion"}
TOMATOES = {"crates": 20, "days": 5, "crop": "tomato"}


def ask(text):
    return {"messages": [{"role": "user", "content": text}]}


def thread(name):
    return {"configurable": {"thread_id": name}}


def model_asks_for(fake, tool, args):
    """The model asks for one tool call, and after its result it says Done."""
    fake.reset()
    fake.script = lambda b: Reply.tool(tool, args) if len(fake.chat_requests) == 1 else Reply("Done.")


def test_approval_middleware(fake, monkeypatch):
    def check():
        import agent as own
        import booking
        from langchain.agents.middleware import HumanInTheLoopMiddleware
        given, real = {}, own.create_agent

        def create_agent(*args, **settings):
            given.update(settings)
            return real(*args, **settings)
        monkeypatch.setattr(own, "create_agent", create_agent)
        try:
            agent = own.booking_agent()
        except AttributeError as e:
            if "no attribute 'items'" in str(e):
                return r.failed("approval_middleware", "interrupt_on has the wrong form. It is a dictionary: the tool's name, a colon, and then the settings for this tool.")
            if "no attribute 'get'" in str(e):
                return r.failed("approval_middleware", "the settings for book_storage have the wrong form. They are a dictionary too, with the name allowed_decisions in front of the list.")
            raise
        if other := r.no_agent(agent):
            return r.failed("approval_middleware", f"booking_agent() gives back {other}.")
        if getattr(agent, "checkpointer", None) is None:
            return r.failed("approval_middleware", "the agent has lost its checkpointer. A run that waits is kept there, and without it nobody could go on with the booking. Bring the line checkpointer=InMemorySaver() back.")
        gates = [m for m in given.get("middleware") or [] if isinstance(m, HumanInTheLoopMiddleware)]
        names = [name for m in gates for name in m.interrupt_on]
        for args in (ONIONS, TOMATOES):
            booking.BOOKINGS.clear()
            model_asks_for(fake, "book_storage", args)
            result = agent.invoke(ask("Please book cold storage."), thread(args["crop"]))
            first = fake.chat_requests[0]
            lost = [f"the tool {n}" for n in ("mandi_price", "storage_cost", "book_storage") if n not in fake.tool_names(first)] + (
                [] if own.SYSTEM in " ".join(fake.texts(first, "system")) else ["SYSTEM as its instructions"])
            if lost:
                return r.failed("approval_middleware", f"Navin has lost something that it had before: {' and '.join(lost)}. The middleware comes beside the other settings, not in their place.")
            if not result.get("__interrupt__"):
                what = f"the model asked for {args['crates']} crates, the booking was made, and nobody asked the manager."
                if not gates:
                    return r.failed("approval_middleware", f"{what} The agent has no HumanInTheLoopMiddleware.")
                if not names:
                    return r.failed("approval_middleware", f"{what} Your HumanInTheLoopMiddleware waits at no tool at all.")
                if "book_storage" not in names:
                    return r.failed("approval_middleware", f"{what} Your middleware waits at another name, and no error warns you about that.", "book_storage", ", ".join(names))
                return r.failed("approval_middleware", f"{what} Every booking should wait, a small one too.")
            pause = result["__interrupt__"][0].value
            if "review_configs" not in pause:
                return r.failed("approval_middleware", "the run waits, but in another form than main.py can read. Leave interrupt_mode out.")
            allowed = pause["review_configs"][0]["allowed_decisions"]
            if isinstance(allowed, str):
                return r.failed("approval_middleware", "allowed_decisions is one text now. It must be a list of three texts, each in quotes of its own.", ["approve", "edit", "reject"], repr(allowed))
            if sorted(set(allowed)) != ["approve", "edit", "reject"]:
                why = ("True allows a fourth decision too: with respond the manager would answer in the place of the tool." if "respond" in allowed
                       else "The manager needs all three.")
                return r.failed("approval_middleware", f"the booking waits, but the manager gets the wrong choice. {why}", "approve, edit, reject", ", ".join(allowed))
        model_asks_for(fake, "mandi_price", {"crop": "onion"})
        if agent.invoke(ask("What is the onion rate?"), thread("rate")).get("__interrupt__"):
            return r.failed("approval_middleware", "a question about the onion rate waits for the manager too. Only book_storage should wait.")
        model_asks_for(fake, "storage_cost", {"crates": 80, "days": 10})
        if agent.invoke(ask("What would 80 crates cost for 10 days?"), thread("cost")).get("__interrupt__"):
            return r.failed("approval_middleware", "a question about the price of cold storage waits for the manager too. Only book_storage should wait: it is the one tool that changes something.")
        r.passed("approval_middleware", "Every booking stops before it is made, and waits for the manager. A question about a rate goes on as before.")
    r.task("approval_middleware", check)


def test_resume_decision(fake):
    def check():
        import booking
        from agent import manager_decides
        from langchain.agents import create_agent
        from langchain.agents.middleware import HumanInTheLoopMiddleware
        from langgraph.checkpoint.memory import InMemorySaver
        # A finished agent of the check itself: this task does not depend on the other.
        agent = create_agent("openai:ai-chat", tools=[booking.book_storage], checkpointer=InMemorySaver(),
                             middleware=[HumanInTheLoopMiddleware(interrupt_on={"book_storage": {"allowed_decisions": ["approve", "edit", "reject"]}})])
        fewer = {"crates": 12, "days": 5, "crop": "tomato"}
        for member, asked, decision, want in [("M-104", ONIONS, {"type": "approve"}, [ONIONS]),
                                              ("M-221", TOMATOES, {"type": "edit", "edited_action": {"name": "book_storage", "args": fewer}}, [fewer]),
                                              ("M-305", ONIONS, {"type": "reject", "message": "The chamber is full."}, [])]:
            booking.BOOKINGS.clear()
            model_asks_for(fake, "book_storage", asked)
            agent.invoke(ask("Please book cold storage."), thread(member))
            case = f"the booking of {member} waits, and the manager decides {decision['type']}."
            try:
                result = manager_decides(agent, member, decision)
            except Exception as e:  # noqa: BLE001
                if type(e) is KeyError and e.args == (0,):
                    return r.failed("resume_decision", f"{case} The run stopped with KeyError: 0, because it looked for the first decision in a list. Put square brackets around the decision.")
                if "string indices must be integers" in str(e):
                    return r.failed("resume_decision", f"{case} The run found only a text where the decision should be. Give it the whole decision, the dictionary, not one part of it.")
                if "list indices must be integers" in str(e):
                    return r.failed("resume_decision", f"{case} The run found a list where it looked for a dictionary with the name decisions.")
                if "'str' object has no attribute 'items'" in str(e):
                    return r.failed("resume_decision", f"{case} invoke got only a text as its config. The config is the dictionary with configurable and thread_id, as in chapter 15.")
                if "must be followed by tool messages" in str(e):
                    return r.failed("resume_decision", f"{case} Your call began a new turn and did not go on with the paused one. Only a Command with resume goes on.")
                raise
            waits = bool(agent.get_state(thread(member)).interrupts)
            if waits:
                if len(fake.chat_requests) > 1:
                    why = "The decision went to another thread, or to another agent. Use the agent and the thread_id that your function gets."
                elif result is None:
                    why = "manager_decides gives back None, and does nothing with this decision."
                elif isinstance(result, dict) and result.get("__interrupt__"):
                    why = "Your call reached the right thread, but without the decision. A Command with resume brings it along."
                elif isinstance(result, dict) and "messages" in result:
                    why = f"Another thread went on, and it had nothing to decide. The config must name the thread_id that your function gets, here {member}."
                else:
                    why = f"manager_decides gives back a {type(result).__name__}, and the agent was never started again. Its method invoke does that."
                return r.failed("resume_decision", f"{case} After that the booking still waits. {why}")
            if booking.BOOKINGS != want:
                return r.failed("resume_decision", f"{case} The wrong bookings were made. Your function should pass on the decision it gets.", want or "no booking", booking.BOOKINGS or "no booking")
            if decision["type"] == "reject" and decision["message"] not in " ".join(fake.texts(fake.chat_requests[-1], "tool")):
                return r.failed("resume_decision", f"{case} The manager's reason did not reach the model, so Navin cannot tell the member why. Pass on the whole decision, as it is.", decision["message"], fake.texts(fake.chat_requests[-1], "tool"))
            if len(fake.chat_requests) > 2:
                return r.failed("resume_decision", f"{case} The agent ran more than once for one decision. Call invoke once, and keep its result in a variable.", "1 run", f"{len(fake.chat_requests) - 1} runs")
            if result is None:
                return r.failed("resume_decision", f"{case} The run went on, but your function gives back None: the return is missing.")
            if not isinstance(result, dict) or "messages" not in result:
                return r.failed("resume_decision", f"{case} Give back the whole result of invoke. main.py reads the messages in it.", "the result of invoke", type(result).__name__)
        r.passed("resume_decision", "Approved: booked as asked. Edited: booked with the manager's numbers. Rejected: nothing booked, and Navin knows why.")
    r.task("resume_decision", check)

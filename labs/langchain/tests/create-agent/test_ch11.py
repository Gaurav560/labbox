import r
from fake_openai import Reply


def test_first_agent(fake):
    def check():
        from agent import SYSTEM, navin_agent
        agent = navin_agent()
        if other := r.no_agent(agent):
            return r.failed("first_agent", f"navin_agent() gives back {other}.")
        fake.script = lambda b: Reply.tool("storage_cost", {"crates": 25, "days": 7}) if len(fake.chat_requests) == 1 else Reply("Rs 350.")
        result = agent.invoke({"messages": [{"role": "user", "content": "25 crates for a week?"}]})
        first = fake.chat_requests[0]
        if first.get("model") != "ai-chat":
            return r.failed("first_agent", "the request asks for a model the lab does not have. The name is openai:ai-chat (the provider, a colon, the model).", "ai-chat", first.get("model"))
        names = sorted(fake.tool_names(first))
        if extra := [n for n in names if n not in ("mandi_price", "storage_cost")]:
            return r.failed("first_agent", f"Navin has a tool that does not belong to it: {', '.join(extra)}. It needs the two tools of the co-op, and no other.", "['mandi_price', 'storage_cost']", names)
        if names != ["mandi_price", "storage_cost"]:
            return r.failed("first_agent", "Navin needs both tools of the co-op, mandi_price and storage_cost.", "['mandi_price', 'storage_cost']", names)
        system = " ".join(fake.texts(first, "system"))
        if SYSTEM not in system:
            return r.failed("first_agent", "Navin does not get its instructions. Give SYSTEM to the agent as its system prompt.", SYSTEM[:60] + "...", (system or "no system message")[:60])
        if len(fake.chat_requests) < 2 or result["messages"][-1].content != "Rs 350.":
            return r.failed("first_agent", "the agent should run the tool and call the model again with the result.")
        r.passed("first_agent", "Chapter 10's loop, in one call: create_agent runs the model, the tools and the loop for you.")
    r.task("first_agent", check)


def test_tools_used():
    def check():
        from agent import tools_used
        from langchain.messages import AIMessage, HumanMessage, ToolMessage
        storage = lambda i, crates: {"name": "storage_cost", "args": {"crates": crates, "days": 7}, "id": i}  # noqa: E731
        rate = {"name": "mandi_price", "args": {"crop": "onion"}, "id": "3"}
        result = {"messages": [HumanMessage("q"),
                               AIMessage("", tool_calls=[storage("1", 20), storage("2", 40)]),
                               ToolMessage("280", tool_call_id="1", name="storage_cost"), ToolMessage("560", tool_call_id="2", name="storage_cost"),
                               AIMessage("", tool_calls=[rate]), ToolMessage("1850", tool_call_id="3", name="mandi_price"),
                               AIMessage("One charge is still missing.", tool_calls=[storage("4", 60)]),
                               ToolMessage("840", tool_call_id="4", name="storage_cost"), AIMessage("done")]}
        try:
            got = tools_used(result)
        except (AttributeError, TypeError) as e:
            if "no attribute 'tool_calls'" in str(e):
                return r.failed("tools_used", f"{e}. Only the model's messages have tool_calls: ask with getattr(m, \"tool_calls\", None), which gives None for the others.")
            if "'dict' object has no attribute 'messages'" in str(e):
                return r.failed("tools_used", f"{e}. The result of a run is a dictionary, so its list is read with square brackets: result[\"messages\"].")
            if "'dict' object has no attribute" in str(e):
                return r.failed("tools_used", f"{e}. One call is a dictionary, so its name is read with square brackets: call[\"name\"].")
            if "'NoneType' object is not iterable" in str(e):
                return r.failed("tools_used", "a message without tool calls stopped your loop, because there was None instead of a list. With \"or []\" behind it, None becomes an empty list.")
            return r.failed("tools_used", r.explain(e))
        want = ["storage_cost", "storage_cost", "mandi_price", "storage_cost"]
        if got is None:
            return r.failed("tools_used", "tools_used gives back None: the return is missing.", want, None)
        if isinstance(got, list) and any(isinstance(g, dict) for g in got):
            return r.failed("tools_used", "you give back whole calls. Only the name of each call is wanted.", want, got)
        if got != want:
            why = "this run has four calls: two of storage_cost in one message, then mandi_price, then storage_cost once more. List all four names, in order."
            if isinstance(got, tuple) and list(got) == want:
                why = "the names are right, but they stand in round brackets, a tuple. Give back a list."
            elif isinstance(got, (set, frozenset)) or got == ["storage_cost", "mandi_price"]:
                why += " Every call counts: a name that was asked for three times stands in the list three times."
            elif got == want[1:]:
                why += " You take only the first call of each message. Loop over all its calls."
            elif got == want[:2]:
                why += " Yours ends after the first message with calls. A return belongs behind the loops, not inside them."
            elif got == want[:3]:
                why += " The last call is missing: its message has a short text too. Only tool_calls says whether a message holds calls, not its text."
            elif got == sorted(want):
                why += " Do not sort them."
            elif isinstance(got, list) and any(isinstance(g, list) for g in got):
                why += " You made a list for each message. One list with all the names is wanted."
            elif isinstance(got, str):
                why += " You give back one text. Give back a list, with each name as one item."
            return r.failed("tools_used", why, want, got)
        got = tools_used({"messages": [HumanMessage("Hello!"), AIMessage("Hello, how can I help?")]})
        if got != []:
            return r.failed("tools_used", "a run without a tool call should give an empty list.", [], got)
        r.passed("tools_used", "The messages list is the whole story of a run: who asked what, and what came back.")
    r.task("tools_used", check)

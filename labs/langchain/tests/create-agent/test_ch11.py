import r
from fake_openai import Reply


def test_first_agent(fake):
    def check():
        from agent import SYSTEM, navin_agent
        agent = navin_agent()
        if agent is None:
            return r.failed("first_agent", "navin_agent() gives back None. Build the agent with create_agent, and do not forget return.")
        fake.script = lambda b: Reply.tool("storage_cost", {"crates": 25, "days": 7}) if len(fake.chat_requests) == 1 else Reply("Rs 350.")
        result = agent.invoke({"messages": [{"role": "user", "content": "25 crates for a week?"}]})
        first = fake.chat_requests[0]
        if first.get("model") != "ai-chat":
            return r.failed("first_agent", "the request asks for a model the lab does not have. The name is openai:ai-chat (the provider, a colon, the model).", "ai-chat", first.get("model"))
        if sorted(fake.tool_names(first)) != ["mandi_price", "storage_cost"]:
            return r.failed("first_agent", "Navin needs both tools of the co-op, mandi_price and storage_cost.", "['mandi_price', 'storage_cost']", sorted(fake.tool_names(first)))
        if fake.texts(first, "system") != [SYSTEM]:
            return r.failed("first_agent", "Navin does not get its instructions. Give SYSTEM to the agent as its system prompt.", SYSTEM[:60] + "...", (fake.texts(first, "system") or ["no system message"])[0][:60])
        if len(fake.chat_requests) < 2 or result["messages"][-1].content != "Rs 350.":
            return r.failed("first_agent", "the agent should run the tool and call the model again with the result.")
        r.passed("first_agent", "Chapter 10's loop, in one call: create_agent runs the model, the tools and the loop for you.")
    r.task("first_agent", check)


def test_tools_used():
    def check():
        from agent import tools_used
        from langchain.messages import AIMessage, HumanMessage, ToolMessage
        result = {"messages": [HumanMessage("q"),
                               AIMessage("", tool_calls=[{"name": "mandi_price", "args": {"crop": "onion"}, "id": "1"},
                                                         {"name": "storage_cost", "args": {"crates": 1, "days": 1}, "id": "2"}]),
                               ToolMessage("1850", tool_call_id="1", name="mandi_price"), ToolMessage("2", tool_call_id="2", name="storage_cost"),
                               AIMessage("", tool_calls=[{"name": "mandi_price", "args": {"crop": "tomato"}, "id": "3"}]),
                               ToolMessage("1200", tool_call_id="3", name="mandi_price"), AIMessage("done")]}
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
        want = ["mandi_price", "storage_cost", "mandi_price"]
        if got is None:
            return r.failed("tools_used", "tools_used gives back None: the return is missing.", want, None)
        if isinstance(got, list) and any(isinstance(g, dict) for g in got):
            return r.failed("tools_used", "you give back whole calls. Only the name of each call is wanted.", want, got)
        if got != want:
            return r.failed("tools_used", "this run has three calls in two messages: first mandi_price and storage_cost together, then mandi_price again. List all three names, in order.", want, got)
        got = tools_used({"messages": [HumanMessage("Hello!"), AIMessage("Hello, how can I help?")]})
        if got != []:
            return r.failed("tools_used", "a run without a tool call should give an empty list.", [], got)
        r.passed("tools_used", "The messages list is the whole story of a run: who asked what, and what came back.")
    r.task("tools_used", check)

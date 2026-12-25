import r
from fake_openai import Reply


def test_run_tool_call():
    def check():
        from coop_tools import mandi_price, storage_cost
        from langchain.messages import ToolMessage
        from langchain.tools import tool
        from loop import run_tool_call

        @tool
        def rate_board(day: str) -> str:
            """The rate board of the mandi."""
            raise ConnectionError("the rate board does not answer")

        tools = {"mandi_price": mandi_price, "storage_cost": storage_cost, "rate_board": rate_board}
        def ask_for(name, args, call_id):  # a real call has a type too, and tool.invoke(call), LangChain's short way, needs it
            return {"name": name, "args": args, "id": call_id, "type": "tool_call"}

        for call, want in ((ask_for("storage_cost", {"crates": 60, "days": 10}, "call_7"), "1200"),
                           (ask_for("mandi_price", {"crop": "tomato"}, "call_9"), "1200"),
                           (ask_for("storage_cost", {"crates": 5, "days": 3}, "call_2"), "30")):
            shown = f"{call['name']}({', '.join(f'{k}={v}' for k, v in call['args'].items())})"
            try:
                m = run_tool_call(call, tools)
            except KeyError as e:
                if e.args != ("tool_call_id",):
                    raise
                return r.failed("run_tool_call", "a ToolMessage must say which call it answers. Give it the call's id, as tool_call_id.", f"tool_call_id {call['id']}", "a ToolMessage without it")
            if not isinstance(m, ToolMessage):
                return r.failed("run_tool_call", "run_tool_call must return a ToolMessage." + (" None means that a return is missing." if m is None else ""), "a ToolMessage", type(m).__name__)
            if m.content == "":
                return r.failed("run_tool_call", f"the ToolMessage for {shown} is empty. Run the tool and put its result into the content.", want, "an empty text")
            if m.content != want:
                why = (" This error does not come from the tool: a line of yours inside try stopped, and except caught that too." if str(m.content).startswith("Error") else
                       " The result alone, please, with nothing around it." if want in str(m.content) else "")
                return r.failed("run_tool_call", f"the call was {shown}. Run the tool that the call names, with the call's args, and put its result into the content.{why}", want, m.content)
            if m.tool_call_id != call["id"]:
                return r.failed("run_tool_call", "keep the call's id in tool_call_id: it tells the model which request this result answers.", call["id"], m.tool_call_id)
        for call, want in ((ask_for("mandi_price", {"crop": "garlic"}, "call_8"), "The co-op has no rate for garlic: it trades onion, tomato and grapes."),
                           (ask_for("rate_board", {"day": "today"}, "call_5"), "the rate board does not answer")):
            try:
                bad = run_tool_call(call, tools)
            except Exception as e:  # noqa: BLE001
                more = " You catch only some kinds of errors. A tool can fail in many ways, so catch Exception." if call["name"] == "rate_board" else " Catch it, and tell the model."
                return r.failed("run_tool_call", f"a tool failed with {type(e).__name__}, and the whole program stopped.{more}", f'ToolMessage "Error: {want}"', f"{type(e).__name__}: {e}")
            got = getattr(bad, "content", None)
            if not isinstance(got, str) or want not in got:
                if r.without_f(got):
                    return r.failed("run_tool_call", r.NO_F, f"Error: {want}", got)
                return r.failed("run_tool_call", "when a tool fails, the model must be able to read why: put the exception's own text behind Error and a colon.", f"Error: {want}", got)
            if not got.startswith("Error:"):
                return r.failed("run_tool_call", "start the content with Error and a colon, so that the model can tell an error from a result.", f"Error: {want}", got)
            if bad.tool_call_id != call["id"]:
                return r.failed("run_tool_call", "an error answers a call too, so it needs the same tool_call_id.", call["id"], bad.tool_call_id)
        r.passed("run_tool_call", "The model only asked; your code ran Python and handed back the result, or the error, with the call's id.")
    r.task("run_tool_call", check)


def test_agent_loop(fake):
    def check():
        from langchain.chat_models import init_chat_model
        from langchain.messages import HumanMessage, ToolMessage

        import loop
        from coop_tools import mandi_price, storage_cost

        def run_one(call, tools_by_name):  # this task does not wait for the other one: the check brings its own run_tool_call
            return ToolMessage(content=str(tools_by_name[call["name"]].invoke(call["args"])), tool_call_id=call["id"])
        run_one.__qualname__ = run_one.__name__ = "run_tool_call"  # an error message names it
        loop.run_tool_call = run_one

        final = "Onion is Rs 1,850 a quintal; storing 60 crates for 10 days costs Rs 1,200."
        model = init_chat_model("openai:ai-chat")
        fake.script = lambda b: Reply.tool("mandi_price", {"crop": "onion"}, ("storage_cost", {"crates": 60, "days": 10})) if len(fake.chat_requests) == 1 else Reply(final)
        messages = [HumanMessage("rate and storage?")]
        try:
            answer = loop.agent_loop(model, messages, [mandi_price, storage_cost], max_steps=2)
        except RuntimeError as e:
            why = ("The model was called only once: range(max_steps) gives exactly max_steps rounds." if len(fake.chat_requests) < 2 else
                   "A reply without tool calls is the answer, also in the last step: return it. (break only leaves the loop, and the raise behind it follows. And tool_calls is then an empty list, not None.)")
            return r.failed("agent_loop", f"the model answers in its second reply, and max_steps was 2, but the loop gave up. {why}", final[:40] + "...", f"RuntimeError: {e}")
        if fake.chat_requests and not fake.tool_names(fake.chat_requests[0]):
            return r.failed("agent_loop", "the model was asked without its tools, so it cannot know that they exist. Call model_with_tools, not model.", "mandi_price, storage_cost", "no tools")
        if len(fake.chat_requests) < 2:
            return r.failed("agent_loop", "the model asked for two tools, but it was never called again with their results. After the tools have run, the model "
                            "gets the longer list, until it answers.", "2 model calls", len(fake.chat_requests))
        if not all(fake.tool_names(b) for b in fake.chat_requests):
            return r.failed("agent_loop", "the first call to the model had the tools, and a later one had none. The model forgets everything between two calls, so it "
                            "needs the tools every time: call model_with_tools in every step.", "mandi_price, storage_cost", "no tools")
        results = [m["content"] for m in fake.chat_requests[1]["messages"] if m["role"] == "tool"]
        if sorted(results) != ["1200", "1850"]:
            return r.failed("agent_loop", "the second request must carry the results of both tools, one ToolMessage for every call.", "['1850', '1200']", results)
        if isinstance(answer, str):
            return r.failed("agent_loop", "return the model's whole reply, not only its text.", "an AIMessage", "a str")
        if getattr(answer, "content", None) != final:
            return r.failed("agent_loop", "return the reply that has no tool calls: that is the answer." + (" None means that a return is missing." if answer is None else ""), final, getattr(answer, "content", answer))
        kinds = [type(m).__name__ for m in messages]
        if kinds != ["HumanMessage", "AIMessage", "ToolMessage", "ToolMessage", "AIMessage"]:
            return r.failed("agent_loop", "the answer is right, but the list that came in did not grow to the whole run. Append to messages itself (the last reply too), so that main.py can print it.",
                            "HumanMessage, AIMessage, ToolMessage, ToolMessage, AIMessage", ", ".join(kinds))

        fake.reset()  # a member who only says hello: the first reply is the answer
        fake.script = lambda b: Reply("Hello, how can I help?")
        hello = loop.agent_loop(model, [HumanMessage("hello")], [mandi_price], max_steps=3)
        if len(fake.chat_requests) != 1 or getattr(hello, "content", None) != "Hello, how can I help?":
            return r.failed("agent_loop", "a reply without tool calls ends the run at once, also when it is the first one.", "1 model call", f"{len(fake.chat_requests)} model calls")

        fake.reset()  # a reply can hold words and a tool call together
        words = "I will look up the rate."
        fake.script = lambda b: Reply(words, tools=[("mandi_price", {"crop": "onion"})]) if len(fake.chat_requests) == 1 else Reply("Rs 1,850.")
        both = loop.agent_loop(model, [HumanMessage("the rate?")], [mandi_price], max_steps=3)
        if len(fake.chat_requests) != 2 or getattr(both, "content", None) != "Rs 1,850.":
            return r.failed("agent_loop", "one reply of the model held a few words and a tool call, and your loop took the words for the answer. The tool calls decide: "
                            "as long as a reply has some, the run goes on.", "Rs 1,850.", getattr(both, "content", both))

        fake.reset()  # a model that never stops asking
        fake.script = lambda b: Reply.tool("mandi_price", {"crop": "onion"}) if len(fake.chat_requests) <= 12 else (400, "the check ended an endless loop")
        try:
            loop.agent_loop(model, [HumanMessage("loop forever")], [mandi_price], max_steps=3)
        except RuntimeError:
            if len(fake.chat_requests) != 3:
                return r.failed("agent_loop", "call the model at most max_steps times.", 3, len(fake.chat_requests))
            return r.passed("agent_loop", "That loop is an agent: the model decides, your code acts, and max_steps keeps the bill bounded.")
        except Exception as e:  # noqa: BLE001
            if len(fake.chat_requests) == 3 and "max_steps" in str(e):
                return r.failed("agent_loop", f"the loop stops at the right moment, but with a {type(e).__name__}. Whoever calls it waits for a RuntimeError.", "RuntimeError", type(e).__name__)
            if len(fake.chat_requests) <= 3:
                raise
            return r.failed("agent_loop", "a model that keeps asking for tools must not go on for ever. Stop after max_steps model calls.", "3 model calls", f"{len(fake.chat_requests)} and still going")
        r.failed("agent_loop", "a model that never answers must not end quietly: when max_steps are used up, raise a RuntimeError.", "RuntimeError", f"no error after {len(fake.chat_requests)} model calls")
    r.task("agent_loop", check)

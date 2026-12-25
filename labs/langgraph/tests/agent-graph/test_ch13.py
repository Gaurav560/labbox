import r
from fake_openai import Reply

BOTH = ["find_tickets", "ticket_status"]


def _talk(fake, body) -> list[tuple[str, str]]:
    """The conversation as it reached the model, without the system message: (who, text or the name of the tool asked for)."""
    who = {"user": "citizen", "assistant": "agent", "tool": "tools"}
    return [(who.get(m["role"], m["role"]), fake.texts({"messages": [m]}, m["role"])[0] or ", ".join(c["function"]["name"] for c in m.get("tool_calls") or []))
            for m in body["messages"] if m["role"] not in ("system", "developer")]


def test_agent_node(fake):
    def check():
        from langchain.messages import AIMessage, HumanMessage, ToolMessage
        from agent import SYSTEM, agent
        start = [HumanMessage("Any update on my complaints?"), AIMessage("Please send me your phone number."), HumanMessage("98220")]
        looked_up = [AIMessage("", tool_calls=[{"name": "find_tickets", "args": {"phone": "98220"}, "id": "c0"}]), ToolMessage("T-4471: no_water", tool_call_id="c0")]
        for history in (start, start + looked_up):  # the first call, and the next one, with the result of a tool
            fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
            fake.script = lambda b: Reply.tool("ticket_status", {"ticket_id": "T-4471"}) if len(fake.chat_requests) == 1 else Reply("(asked again)")
            update = agent(r.state(agent, messages=list(history)))
            if not fake.chat_requests:
                return r.failed("agent_node", "The node agent did not call the model. A model with tools still has to be asked with invoke.", "one call", "no call")
            if len(fake.chat_requests) > 1:
                return r.failed("agent_node", "The node agent asked the model more than once, before the graph went on. One visit is one call. The way to the tools and back belongs to the graph: that is the next task.",
                                "one call", f"{len(fake.chat_requests)} calls")
            body = fake.chat_requests[-1]
            names = sorted(fake.tool_names(body))
            if names != BOTH:
                why = ("After a tool has answered, the model does not know the tools any more. It may need another one: give it both in every call." if history is not start and not names
                       else "The model does not know any tool. bind_tools returns a new model: that one has to be invoked." if not names
                       else "The model does not know both tools. They are in the list TOOLS.")
                return r.failed("agent_node", why, BOTH, names or "no tools in the request")
            if body.get("tool_choice") not in (None, "auto"):
                return r.failed("agent_node", "The model knows the tools, but tool_choice forces it to ask for one in every call. So it can never answer the citizen. Leave tool_choice out, then the model decides.",
                                "the model may ask for a tool", f"tool_choice: {body['tool_choice']}")
            if SYSTEM not in "\n".join(fake.texts(body, "system") + fake.texts(body, "developer")):
                return r.failed("agent_node", "The model knows the tools, but it no longer gets the system message.", "the text in SYSTEM", fake.texts(body, "system") or "no system message")
            want = [("citizen", "Any update on my complaints?"), ("agent", "Please send me your phone number."), ("citizen", "98220")]
            want += [("agent", "find_tickets"), ("tools", "T-4471: no_water")] if history is not start else []
            if _talk(fake, body) != want:
                return r.failed("agent_node", "The model knows the tools, but it no longer gets the whole conversation. Send it every message of the state, as before.", want, _talk(fake, body))
            got = r.messages(update)
            if len(got) == 1 and got[0].type == "human":
                return r.failed("agent_node", "The state got only the text of the model's answer, and a request for a tool has no text. Return the whole answer in messages, as before.", "the model's answer", got)
            if len(got) != 1 or not getattr(got[0], "tool_calls", None):
                return r.failed("agent_node", "The model asked for ticket_status, and the node did not hand the request on. Return the model's answer in messages, as before.",
                                "the model's answer", got or "nothing")
        r.passed("agent_node", "The model knows both ticket tools and can ask for them.")
    r.task("agent_node", check)


def test_tool_loop(fake, monkeypatch):
    def check():
        from langchain.messages import AIMessage, HumanMessage, ToolMessage
        from langgraph.errors import GraphRecursionError
        from langgraph.graph import END
        import agent as module

        def ask(name, args, text=""):
            return AIMessage(text, tool_calls=[{"name": name, "args": args, "id": f"call_{name}"}])
        question, asking, answer = HumanMessage("98220"), ask("find_tickets", {"phone": "98220"}), AIMessage("You have two open tickets.")
        for messages, want, why in [
            ([question, asking], "tools", "the last message asks for find_tickets, and should_continue does not choose the tools."),
            ([question, answer], END, "the last message is an answer without any request, so the run should end."),
            ([question, ask("find_tickets", {"phone": "98220"}, "One moment, I look it up.")], "tools",
             "the last message asks for find_tickets, and it has a text too. A model may do that. Its tool_calls tell you, not its text."),
            ([question, asking, ToolMessage("T-4471: no_water", tool_call_id="call_find_tickets"), answer], END,
             "the last message is an answer. An earlier one asked for a tool, but that request is done. Only the last message counts."),
        ]:
            got = module.should_continue(r.state(module.should_continue, messages=messages))
            if got != want:
                return r.failed("tool_loop", f"First part: {why}", r.node(want), r.node(got))

        steps = [asking, ask("ticket_status", {"ticket_id": "T-4471"}), AIMessage("Crew 2 comes on Wednesday.")]
        calls = []

        def agent(state):  # a finished one of our own, so this task does not depend on the other one; the name is for add_node(agent)
            calls.append(1)
            return {"messages": [steps[min(len(calls), 3) - 1]]}
        monkeypatch.setattr(module, "agent", agent)
        way_back = "After agent, should_continue has to choose the way every time."
        try:
            state = module.build_graph().invoke({"messages": [question]}, {"configurable": {"thread_id": "t"}, "recursion_limit": 20})
        except GraphRecursionError:
            return r.failed("tool_loop", f"Second part: the model has answered, and the run still goes round and round. {way_back}",
                            "citizen > agent > tools > agent > tools > agent", "no end after 20 steps")
        except KeyError as e:
            if e.args[0] not in (END, "tools"):
                raise
            name = r.node(e.args[0])
            return r.failed("tool_loop", f"Second part: should_continue chose {name}, and your conditional edges have no way with that name. They need both ways: 'tools' and END.", "ways to 'tools' and END", f"no way to {name}")
        except AttributeError as e:
            if "ToolMessage" not in str(e):
                raise
            return r.failed("tool_loop", "Second part: should_continue was asked after tools, and there the last message is the result of a tool. The decision belongs after agent. From tools, a plain edge goes back.",
                            "agent, then should_continue", f"{type(e).__name__}: {e}")
        kinds, last = [m.type for m in state["messages"]], state["messages"][-1]
        way = " > ".join({"human": "citizen", "ai": "agent", "tool": "tools"}.get(k, k) for k in kinds)
        want = "citizen > agent > tools > agent > tools > agent"
        if "tool" not in kinds:
            return r.failed("tool_loop", "Second part: should_continue is right, but nobody asks it. After agent, the graph still ends without running the tools.", want, way)
        if last.type == "tool":
            return r.failed("tool_loop", "Second part: the tool ran, and then the run ended with its result. The citizen got no answer: the result has to go back to agent.", want, way)
        if way != want or last.content != "Crew 2 comes on Wednesday.":
            return r.failed("tool_loop", "Second part: the model asked for a tool twice in a row, and then it answered. The run should follow it to the end.", want, way)
        r.passed("tool_loop", "Agent, tools, agent, until there is an answer: the loop is two nodes, a decision and an edge back.")
    r.task("tool_loop", check)

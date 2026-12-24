import r
from fake_openai import Reply


def test_agent_node(fake):
    def check():
        from langchain.messages import HumanMessage
        from agent import SYSTEM, agent
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        fake.script = lambda b: Reply.tool("find_tickets", {"phone": "98220"})
        got = r.messages(agent({"messages": [HumanMessage("My number is 98220. Any update?")]}))
        if not fake.chat_requests:
            return r.failed("agent_node", "The node agent did not call the model.", "one call", "no call")
        body = fake.chat_requests[-1]
        names = sorted(fake.tool_names(body))
        if names != ["find_tickets", "ticket_status"]:
            why = ("The model does not know any tool. bind_tools returns a new model: that one has to be invoked." if not names
                   else "The model does not know both tools. They are in the list TOOLS.")
            return r.failed("agent_node", why, ["find_tickets", "ticket_status"], names or "no tools in the request")
        if fake.texts(body, "system") != [SYSTEM] or fake.texts(body, "user") != ["My number is 98220. Any update?"]:
            return r.failed("agent_node", "The model knows the tools, but it no longer gets the system message and the conversation.",
                            "the system message and the citizen's message", f"{len(fake.texts(body, 'system'))} system, {len(fake.texts(body, 'user'))} user message(s)")
        if len(got) != 1 or not getattr(got[0], "tool_calls", None):
            return r.failed("agent_node", "The model asked for find_tickets, and the node did not hand the request on. Return the model's answer in messages, as before.",
                            "the model's answer", got or "nothing")
        r.passed("agent_node", "The model knows both ticket tools and can ask for them.")
    r.task("agent_node", check)


def test_tool_loop(fake):
    def check():
        from langchain.messages import AIMessage, HumanMessage
        from langgraph.errors import GraphRecursionError
        from langgraph.graph import END
        from agent import build_graph, should_continue
        question = HumanMessage("98220")
        asking = AIMessage("", tool_calls=[{"name": "find_tickets", "args": {"phone": "98220"}, "id": "c1"}])
        got = should_continue({"messages": [question, asking]})
        if got != "tools":
            return r.failed("tool_loop", "First part: the last message asks for find_tickets, and should_continue does not choose the tools.", "'tools'", r.node(got))
        got = should_continue({"messages": [question, AIMessage("You have two open tickets.")]})
        if got != END:
            return r.failed("tool_loop", "First part: the last message is an answer without any request, so the run should end.", "END", r.node(got))

        answers = [Reply.tool("find_tickets", {"phone": "98220"}), Reply.tool("ticket_status", {"ticket_id": "T-4471"}), Reply("Crew 2 comes on Wednesday.")]
        fake.script = lambda b: answers[min(sum(m.get("role") == "tool" for m in b["messages"]), 2)]
        try:
            state = build_graph().invoke({"messages": [question]}, {"configurable": {"thread_id": "t"}, "recursion_limit": 20})
        except GraphRecursionError:
            return r.failed("tool_loop", "Second part: the model has answered, and the run still goes round and round. After agent, should_continue has to choose the way every time.",
                            "citizen > agent > tools > agent > tools > agent", "no end after 20 steps")
        kinds, last = [m.type for m in state["messages"]], state["messages"][-1]
        way = " > ".join({"human": "citizen", "ai": "agent", "tool": "tools"}.get(k, k) for k in kinds)
        want = "citizen > agent > tools > agent > tools > agent"
        if "tool" not in kinds:
            return r.failed("tool_loop", "Second part: should_continue is right, but nobody asks it. After agent, the graph still ends without running the tools.", want, way)
        if last.type == "tool":
            return r.failed("tool_loop", "Second part: the tool ran, and then the run ended with its result. The citizen got no answer: the result has to go back to agent.", want, way)
        if way != want or last.content != "Crew 2 comes on Wednesday.":
            return r.failed("tool_loop", "The model asked for a tool twice in a row, and then it answered. The run should follow it to the end.", want, way)
        r.passed("tool_loop", "Agent, tools, agent, until there is an answer: the loop is two nodes, a decision and an edge back.")
    r.task("tool_loop", check)

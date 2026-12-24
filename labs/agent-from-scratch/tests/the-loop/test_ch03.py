"""Chapter 3: the agent loop runs every tool the model asks for until it answers, and stops after max_steps."""
import r
from conftest import Reply, scripted

FILES = ("agent",)  # the learner's files, loaded before the check begins


def tool_results(request):
    """The tool messages of a request, as data (or as they are, when one is not a JSON object)."""
    found = [r.data(m.get("content"))[0] or m.get("content") for m in request["messages"] if m.get("role") == "tool"]
    return [x if isinstance(x, dict) else {"content": x} for x in found]


def test_agent_loop(fake):
    def check():
        import agent
        final = "Two stretchers are free, but snow and danger 3 at Hampta Pass: wait a day."
        fake.script = scripted(Reply.tool("check_stock", {"kind": "stretcher", "date": "2026-12-05"}),
                               Reply.tool("weather", {"area": "Hampta Pass", "date": "2026-12-05"}), Reply(final))
        shown, show = [], agent.show
        agent.show = lambda step, reply: shown.append(step)
        try:
            answer, trouble = r.attempt(agent.run, "Is it safe to take two stretchers to Hampta Pass tomorrow?")
        finally:
            agent.show = show
        if trouble:
            return r.failed("agent_loop", trouble)
        for n, request in enumerate(fake.chat_requests, start=1):
            offered = fake.tool_names(request)
            if sorted(offered) != ["check_stock", "weather"]:
                return r.failed("agent_loop", "The model can only ask for tools that it was told about, and each call stands alone. Pass "
                                "tools.SCHEMAS to llm.chat on every call, as its second argument.", "check_stock and weather, on every call",
                                f"call {n} offered {' and '.join(offered) or 'no tool'}")
        if fake.chat_requests:
            begins = r.opening(fake.chat_requests[0]["messages"], agent.SYSTEM, "Is it safe to take two stretchers to Hampta Pass tomorrow?")
            if begins:
                return r.failed("agent_loop", begins, "system, user", [m.get("role") for m in fake.chat_requests[0]["messages"]])
        if len(fake.chat_requests) != 3:
            return r.failed("agent_loop", "Keep calling the model while it asks for tools: this task takes three calls "
                            "(check_stock, weather, then the answer).", 3, len(fake.chat_requests))
        results = tool_results(fake.chat_requests[2])
        if len(results) != 2 or results[0].get("free") != 2 or "avalanche danger 3" not in str(results[1].get("bulletin")):
            return r.failed("agent_loop", "By the third call the conversation must hold both tool results, in order.",
                            "the stock (2 free), then the bulletin", results)
        if answer != final:
            return r.failed("agent_loop", "Return the content of the reply that has no tool calls.", "the final answer", answer)
        if shown != [1, 2, 3]:
            return r.failed("agent_loop", "Call show(step, reply) after every model call, with step counting from 1, so that a person "
                            "can watch the agent work.", [1, 2, 3], shown)
        fake.reset()
        fake.script = scripted(Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-06"},
                                          ("check_stock", {"kind": "satphone", "date": "2026-12-06"})), Reply("8 ropes, 1 satphone."))
        _, trouble = r.attempt(agent.run, "Ropes and satphones on Sunday?")
        results = tool_results(fake.chat_requests[1]) if len(fake.chat_requests) > 1 else []
        if sorted(str(x.get("kind")) for x in results) != ["rope", "satphone"]:
            return r.failed("agent_loop", "One reply can ask for several tools at once: run every call, one tool message each.",
                            ["rope", "satphone"], [x.get("kind") for x in results])
        if trouble:
            return r.failed("agent_loop", trouble)
        fake.reset()
        fake.script = scripted(Reply("I will look that up.", tools=[("check_stock", {"kind": "oxygen", "date": "2026-12-05"})]), Reply("Six."))
        answer, trouble = r.attempt(agent.run, "How many oxygen sets are free tomorrow?")
        if trouble or answer != "Six.":
            return r.failed("agent_loop", trouble or "One reply can hold words and a tool call together, such as \"I will look that up.\" and "
                            "a call of check_stock. Then the tool call decides: run it and go on. Only a reply without a tool call is the "
                            "answer.", "Six.", answer)
        r.passed("agent_loop", "Three model calls, two tools, one answer, and two tools at once when the model asks. That loop is the agent.")
    r.task("agent_loop", check)


def test_step_limit(fake):
    def check():
        import agent
        fake.script = scripted(*[Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"})] * 20)
        answer = agent.run("Count the ropes again and again.")
        calls = len(fake.chat_requests)
        if calls != 6:
            return r.failed("step_limit", "A model that never stops asking must be stopped after max_steps (here 6) model calls."
                            if calls > 6 else "max_steps is 6 here, so the agent may call the model 6 times, and it gave up earlier. "
                            "(range(1, 6) ends at 5.)", 6, calls)
        if not str(answer).startswith("Stopped after 6 steps"):
            return r.failed("step_limit", "After the last step, return \"Stopped after 6 steps without an answer.\"", "Stopped after 6 steps ...", answer)
        fake.reset()
        fake.script = scripted(*[Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"})] * 20)
        answer = agent.run("Again.", max_steps=2)
        if len(fake.chat_requests) != 2 or not str(answer).startswith("Stopped after 2 steps"):
            return r.failed("step_limit", "With max_steps=2 the agent makes 2 model calls and says \"Stopped after 2 steps ...\": use the "
                            "argument, not the constant.", "2 calls, Stopped after 2 steps ...", f"{len(fake.chat_requests)} calls, {answer}")
        fake.reset()
        fake.script = scripted(Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"}), Reply("Eight."))
        answer = agent.run("How many ropes are free tomorrow?", max_steps=2)
        if answer != "Eight.":
            return r.failed("step_limit", "With max_steps=2 the model answered on its second call, the last one it had, and that answer got "
                            "lost. An answer on the last call counts like any other.", "Eight.", answer)
        r.passed("step_limit", "A model stuck asking for check_stock was stopped after 6 calls, with a clear message instead of a bill.")
    r.task("step_limit", check)

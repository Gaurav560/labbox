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
        shown, given, show = [], [], agent.show
        agent.show = lambda step, reply: (shown.append(step), given.append(reply))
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
        for n, request in enumerate(fake.chat_requests, start=1):
            begins = r.opening(request["messages"], agent.SYSTEM, "Is it safe to take two stretchers to Hampta Pass tomorrow?")
            if begins and n == 1:
                return r.failed("agent_loop", *begins)
            if begins:
                return r.failed("agent_loop", f"Call {n} went out without the beginning of the conversation. The model remembers nothing: the system "
                                "message and the question stay in the list, and every request and every result is added to them.",
                                "system, user, assistant, tool, ...", ", ".join(str(m.get("role")) for m in request["messages"]))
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
        if not all(isinstance(reply, dict) for reply in given):
            return r.failed("agent_loop", "show(step, reply) gets the whole reply of the model, the dictionary: it looks for the tool calls in it.",
                            "a reply with its role, content and tool_calls", next(x for x in given if not isinstance(x, dict)))
        fake.reset()
        fake.script = scripted(Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-06"},
                                          ("check_stock", {"kind": "satphone", "date": "2026-12-06"})), Reply("8 ropes, 1 satphone."))
        _, trouble = r.attempt(agent.run, "Ropes and satphones on Sunday?")
        if trouble and not fake.refused:
            return r.failed("agent_loop", trouble)
        results = tool_results(fake.chat_requests[1]) if len(fake.chat_requests) > 1 else []
        if sorted(str(x.get("kind")) for x in results) != ["rope", "satphone"]:
            return r.failed("agent_loop", "One reply can ask for several tools at once: run every call, one tool message each. Ask the model again when "
                            "all results are in the list." + (f" The API's own words: {fake.refused[-1]}" if fake.refused else ""),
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


def stopped(answer, steps: int) -> bool:
    return str(answer).strip().rstrip(".") == f"Stopped after {steps} steps without an answer"


def test_step_limit(fake):
    def check():
        import agent

        def stuck(max_steps=None, more=()):
            """A model that asks for tools for ever: (how often it was called, what run() gave back, what went wrong)."""
            fake.reset()
            fake.script = scripted(*[Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"}, *more)] * 20)
            answer, trouble = r.attempt(agent.run, "Count the ropes again and again.", **({} if max_steps is None else {"max_steps": max_steps}))
            if trouble and "Stopped after" in trouble:
                trouble += " run() gives this text back with return, like any other answer. An error would stop the whole program."
            return len(fake.chat_requests), answer, trouble

        calls, answer, trouble = stuck()
        if trouble:
            return r.failed("step_limit", trouble)
        if calls != 6:
            return r.failed("step_limit", "run() never called the model. The loop of the task before comes first." if not calls else
                            "A model that never stops asking must be stopped after max_steps (here 6) model calls." if calls > 6 else
                            "max_steps is 6 here, so the agent may call the model 6 times, and it gave up earlier." +
                            (" (range(1, 6) ends at 5.)" if calls == 5 else ""), 6, calls)
        if not stopped(answer, 6):
            return r.failed("step_limit", "After the last step, return the text from the lesson, with the number of steps.",
                            "Stopped after 6 steps without an answer.", answer)
        calls, answer, trouble = stuck(max_steps=2)
        if trouble or calls != 2 or not stopped(answer, 2):
            return r.failed("step_limit", trouble or "With max_steps=2 the agent makes 2 model calls and says \"Stopped after 2 steps ...\": use the "
                            "argument, not the constant.", "2 calls, Stopped after 2 steps without an answer.", f"{calls} calls, {answer}")
        calls, _, trouble = stuck(max_steps=4, more=[("check_stock", {"kind": "satphone", "date": "2026-12-05"})])
        if trouble or calls != 4:
            return r.failed("step_limit", trouble or "Here the model asks for two tools in every reply, and max_steps is 4. The limit counts the calls to "
                            "the model: not the tools, and not the messages in the list.", "4 calls to the model", f"{calls} calls to the model")
        fake.reset()
        fake.script = scripted(Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"}), Reply("Eight."))
        answer = agent.run("How many ropes are free tomorrow?", max_steps=2)
        if answer != "Eight.":
            return r.failed("step_limit", "With max_steps=2 the model answered on its second call, the last one it had, and that answer got "
                            "lost. An answer on the last call counts like any other.", "Eight.", answer)
        r.passed("step_limit", "A model stuck asking for check_stock was stopped after 6 calls, with a clear message instead of a bill.")
    r.task("step_limit", check)

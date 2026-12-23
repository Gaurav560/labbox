"""Chapter 3: the agent loop runs every tool the model asks for until it answers, and stops after max_steps."""
import json

import r
from conftest import Reply, scripted


def tool_results(request):
    return [json.loads(m["content"]) for m in request["messages"] if m.get("role") == "tool"]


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
        r.passed("step_limit", "A model stuck asking for check_stock was stopped after 6 calls, with a clear message instead of a bill.")
    r.task("step_limit", check)

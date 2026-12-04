"""Chapter 3: the agent loop runs every tool the model asks for until it answers, and stops after max_steps."""
import json

import r
from conftest import Reply, scripted


def tool_results(request):
    return [json.loads(m["content"]) for m in request["messages"] if m.get("role") == "tool"]


def test_agent_loop(fake):
    def check():
        import agent
        fake.script = scripted(Reply.tool("check_stock", {"kind": "stretcher", "date": "2026-12-05"}),
                               Reply.tool("weather", {"area": "Hampta Pass", "date": "2026-12-05"}),
                               Reply("Two stretchers are free, but snow and danger 3 at Hampta Pass: wait a day."))
        answer = agent.run("Is it safe to take two stretchers to Hampta Pass tomorrow?")
        if len(fake.chat_requests) != 3:
            return r.failed("agent_loop", "Keep calling the model while it asks for tools: this task takes three calls "
                            "(check_stock, weather, then the answer).", 3, len(fake.chat_requests))
        results = tool_results(fake.chat_requests[2])
        if len(results) != 2 or results[0].get("free") != 2 or "avalanche danger 3" not in results[1].get("bulletin", ""):
            return r.failed("agent_loop", "By the third call the conversation must hold both tool results, in order.")
        if answer != "Two stretchers are free, but snow and danger 3 at Hampta Pass: wait a day.":
            return r.failed("agent_loop", "Return the content of the reply that has no tool calls.", "the final answer", answer)
        fake.reset()
        fake.script = scripted(Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-06"},
                                          ("check_stock", {"kind": "satphone", "date": "2026-12-06"})), Reply("8 ropes, 1 satphone."))
        agent.run("Ropes and satphones on Sunday?")
        results = tool_results(fake.chat_requests[1]) if len(fake.chat_requests) > 1 else []
        if [x.get("kind") for x in results] != ["rope", "satphone"]:
            return r.failed("agent_loop", "One reply can ask for several tools at once: run every call, one tool message each.",
                            ["rope", "satphone"], [x.get("kind") for x in results])
        r.passed("agent_loop", "Three model calls, two tools, one answer, and two tools at once when the model asks. That loop is the agent.")
    r.task("agent_loop", check)


def test_step_limit(fake):
    def check():
        import agent
        fake.script = scripted(*[Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"})] * 20)
        answer = agent.run("Count the ropes again and again.")
        if len(fake.chat_requests) != 6:
            return r.failed("step_limit", "A model that never stops asking must be stopped: at most max_steps (6) model calls.",
                            6, len(fake.chat_requests))
        if not str(answer).startswith("Stopped after 6 steps"):
            return r.failed("step_limit", "After the last step, return \"Stopped after 6 steps without an answer.\"", "Stopped after 6 steps ...", answer)
        fake.reset()
        fake.script = scripted(*[Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-05"})] * 20)
        answer = agent.run("Again.", max_steps=2)
        if len(fake.chat_requests) != 2 or not str(answer).startswith("Stopped after 2 steps"):
            return r.failed("step_limit", "Use the max_steps argument, not the constant.", 2, len(fake.chat_requests))
        r.passed("step_limit", "A model stuck asking for check_stock was stopped after 6 calls, with a clear message instead of a bill.")
    r.task("step_limit", check)

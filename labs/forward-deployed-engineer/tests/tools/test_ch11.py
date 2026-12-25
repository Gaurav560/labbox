import json
import re

import r
from fake_openai import Reply
from openai import OpenAI


FACTS = {  # what comes back, by the words that people use for it
    "the holder": r"holder|\b(owners?|customers?|persons?|party|names?|who|whom|whose)\b", "the registration": r"regist|vehicle_reg|plate|\breg(n|d)?\b|vehicle (no|number)\b",
    "the vehicle": r"\b(vehicles?|cars?|bikes?|two-wheelers?)\b",
    "the start and end dates": r"\bdates?\b|_date|\b(starts?|ends?|begins?|expir\w*|incept\w*|commenc\w*|period|term|valid\w*|until|till|in force|first .{0,12}last day|from\b.{0,12}\bto)\b",
    "the sum insured": r"\b(insured|insures?|sum|idv|coverage)\b|sum_insured", "the deductible": r"deducta?i?ble|\bexcess\b|pays? (himself|themselves|first)|\bbears?\b|own (contribution|share)"}


def wrong_part(tool):
    """Which part of the tool's description is not as it has to be. Nothing when all of it is right."""
    if not isinstance(tool, dict) or tool.get("type") != "function" or not isinstance(tool.get("function"), dict):
        return "the outside: \"type\": \"function\", and next to it \"function\", which holds the rest"
    fn = tool["function"]
    params = fn.get("parameters") or {}
    field = (params.get("properties") or {}).get("policy_no") or {}
    if fn.get("name") != "get_policy":
        return f"the name, which is {fn.get('name')!r} in yours and has to be 'get_policy'"
    if not field:
        return "the parameter: there is no policy_no under \"properties\""
    if field.get("type") != "string":
        return f"the type of policy_no, which is {field.get('type')!r} in yours: DS-POL-40185 is a text, so 'string'"
    if params.get("required") != ["policy_no"]:
        return "the list \"required\", in which policy_no has to stand"
    return ""


def test_policy_tool():
    def check():
        import agent
        if isinstance(agent.TOOLS, dict):
            return r.failed("policy_tool", "TOOLS is a list of tools, and yours is the tool itself. Put square brackets around it.", "[{...}]", "{...}")
        if len(agent.TOOLS) != 1:
            return r.failed("policy_tool", "TOOLS should describe exactly one tool, get_policy.", 1, len(agent.TOOLS))
        if part := wrong_part(agent.TOOLS[0]):
            return r.failed("policy_tool", "The tool is {\"type\": \"function\", \"function\": {\"name\": \"get_policy\", \"description\": ..., \"parameters\": "
                            f"an object schema with a string property policy_no, required}}}}. Look at {part}.", "get_policy(policy_no: string)", agent.TOOLS[0])
        about = str(agent.TOOLS[0]["function"].get("description", ""))
        if "DS-POL" not in json.dumps(agent.TOOLS[0]):
            return r.failed("policy_tool", "Tell the model what a policy number looks like (DS-POL-12345), in the tool's description or in the description of policy_no. "
                            "Otherwise it may send only 12345.", "DS-POL-... in one of the two descriptions", repr(about)[:200])
        lost = [fact for fact, words in FACTS.items() if not re.search(words, about, re.IGNORECASE)]
        if len(lost) > 2:  # four of the six facts are enough: the words are the learner's own, and a word of theirs may be missing in FACTS
            return r.failed("policy_tool", "The tool's description must also tell the model what comes back. Otherwise it cannot know that this tool answers a question "
                            f"about dates or a deductible. Not found in yours: {', '.join(lost)}.", "a description that names what comes back", repr(about)[:200])
        if not re.search(r"rupee|\brs\b|\binr\b|₹", json.dumps(agent.TOOLS[0], ensure_ascii=False), re.IGNORECASE):
            return r.failed("policy_tool", "The description says what comes back, but not in which unit. The sum insured and the deductible are rupees. Without that word "
                            "the model may take 2000 for dollars.", "the amounts in rupees", repr(about)[:200])

        def run(name, arguments):
            try:
                text = agent.run_tool(name, arguments)
            except TypeError as e:
                if "string indices" not in str(e):
                    raise
                raise r.Told(f"`arguments` arrives as JSON text, like {arguments}. json.loads(arguments) makes a dict of it, and then args[\"policy_no\"] works. "
                             f"({r.explain(e)})") from e
            if text is None:
                raise r.Told("run_tool gave back nothing. The JSON text needs a `return`; print only shows it.")
            if not isinstance(text, str):
                raise r.Told(f"run_tool gives its result back as JSON text, because it goes into a message: json.dumps(...). Yours gave back a {type(text).__name__}.")
            try:
                return json.loads(text)
            except ValueError:
                raise r.Told(f"run_tool must give back JSON text, and this is not JSON: {text[:90]} ... str(policy) writes a dict the way Python does, with single "
                             "quotes and None. Use json.dumps(policy).") from None

        got = run("get_policy", json.dumps({"policy_no": "DS-POL-40185"}))
        if not isinstance(got, dict) or got.get("vehicle_reg") != "MH12GH9012" or got.get("deductible") != 2000:
            return r.failed("policy_tool", "run_tool(\"get_policy\", ...) should return the policy as JSON text: json.loads the arguments and call get_policy.",
                            "MH12GH9012, deductible 2000", got)
        missing = run("get_policy", json.dumps({"policy_no": "DS-POL-99999"}))
        if isinstance(missing, dict) and missing.get("policy_no") == "DS-POL-40185":
            return r.failed("policy_tool", "The model asked for DS-POL-99999, and run_tool gave back another policy. Take the number out of the arguments.",
                            {"error": "no policy DS-POL-99999"}, missing)
        if not isinstance(missing, dict) or "DS-POL-99999" not in str(missing.get("error")):
            return r.failed("policy_tool", "For an unknown policy return an error that names the number: the model must be told that it does not exist, not given null.",
                            {"error": "no policy DS-POL-99999"}, missing)
        try:
            refused = "error" in (run("delete_policy", "{}") or {})
        except (r.Told, KeyError):  # it went on with get_policy
            refused = False
        except Exception as e:
            return r.failed("policy_tool", f"For delete_policy, a tool that you do not have, run_tool stopped with {type(e).__name__}. That would end the whole "
                            "conversation. Give the error back as JSON text, so that the model can read it and go on.", '{"error": ...}', type(e).__name__)
        if not refused:
            return r.failed("policy_tool", "The model asked for delete_policy, a tool that you do not have. Look at the name first: give back an error, and run nothing.")
        ran = []
        agent.close_claim = lambda **arguments: ran.append(arguments) or {"closed": True}  # a function of the file that is not one of the tools
        run("close_claim", "{}")
        if ran:
            return r.failed("policy_tool", "Check put a function close_claim into agent.py and let the model ask for it. It is not in TOOLS, and run_tool ran it all the "
                            "same. A name that the model sends must never pick the code: compare it with get_policy, or look it up in a dict of your tools.")
        r.passed("policy_tool", "The model can now ask for a policy by number, and only that: one tool, one clear job."
                 + (f" (Your description could also name {' and '.join(lost)}.)" if lost else ""))
    r.task("policy_tool", check)


def test_tool_loop(fake):
    def check():
        import agent
        fake.script = lambda b: (Reply.tool("get_policy", {"policy_no": "DS-POL-40185"}) if len(fake.chat_requests) == 1
                                 else Reply("Yes, it is in force; the deductible is Rs 2,000."))
        answer, calls = agent.run_agent("Is DS-POL-40185 in force?")
        if len(fake.chat_requests) < 2:
            return r.failed("tool_loop", "After the model asks for get_policy, run it and call the model again with the result.", 2, len(fake.chat_requests))
        first, msgs = fake.chat_requests[0], fake.chat_requests[-1].get("messages", [])
        if fake.texts(first, "system") != [agent.SYSTEM] or fake.texts(first, "user") != ["Is DS-POL-40185 in force?"]:
            return r.failed("tool_loop", "The conversation starts with two messages: SYSTEM as the system message, then the question.",
                            ["system", "user"], [m.get("role") for m in first.get("messages", [])])
        tool_msgs = [m for m in msgs if m.get("role") == "tool"]
        if tool_msgs and not isinstance(tool_msgs[0].get("content"), str):
            return r.failed("tool_loop", "The content of a tool message has to be a text. Yours is a dict, and OpenAI refuses such a request. run_tool gives you the result as "
                            "JSON text.", "a text", repr(tool_msgs[0].get("content"))[:200])
        if not tool_msgs or "MH12GH9012" not in str(tool_msgs[0].get("content")) or tool_msgs[0].get("tool_call_id") != "call_1":
            return r.failed("tool_loop", "Each tool call is answered by a message with the role tool, the id of that call as tool_call_id, and the result of run_tool as content.",
                            "a tool message with the policy, for call_1", tool_msgs)
        if [m.get("role") for m in msgs] != ["system", "user", "assistant", "tool"] or not msgs[2].get("tool_calls"):
            return r.failed("tool_loop", "The model's own message, with its tool calls, must stand in the conversation before the tool message. Without it OpenAI refuses the request.",
                            ["system", "user", "assistant", "tool"], [m.get("role") for m in msgs])
        if not all(q.get("tools") for q in fake.chat_requests):
            return r.failed("tool_loop", "Offer the tools on every call: tools=TOOLS.")
        if any(q.get("model") != "ai-chat" or q.get("temperature") != 0 for q in fake.chat_requests):
            return r.failed("tool_loop", "Ask for MODEL with temperature=0 on every call, as in chapter 8.", {"model": "ai-chat", "temperature": 0},
                            {"model": first.get("model"), "temperature": first.get("temperature")})
        as_dict = r.same(calls, [("get_policy", {"policy_no": "DS-POL-40185"})])  # the same call, its arguments already read with json.loads
        if answer != "Yes, it is in force; the deductible is Rs 2,000." or not (as_dict or r.same(calls, [("get_policy", json.dumps({"policy_no": "DS-POL-40185"}))])):
            return r.failed("tool_loop", "Return the final message's content, and the list of (name, arguments) of the calls made.",
                            ("the answer", [("get_policy", '{"policy_no": "DS-POL-40185"}')]), (answer, calls))
        fake.reset()
        two = [("get_policy", {"policy_no": "DS-POL-40185"}), ("get_policy", {"policy_no": "DS-POL-40000"})]
        fake.script = lambda b: Reply(tools=two) if len(fake.chat_requests) == 1 else Reply("Both are in force.")
        answer, calls = agent.run_agent("Are DS-POL-40185 and DS-POL-40000 in force?")
        ids = [m.get("tool_call_id") for m in fake.chat_requests[-1].get("messages", []) if m.get("role") == "tool"]
        if ids == ["call_1", "call_1"]:
            return r.failed("tool_loop", "Two results went back, and both have the id of the first call. In each tool message, tool_call_id is the id of the call that this "
                            "result answers.", ["call_1", "call_2"], ids)
        if ids != ["call_1", "call_2"] or len(calls) != 2:
            return r.failed("tool_loop", "The model asked for two policies in one message. Every call needs its own tool message: go through all of message.tool_calls.",
                            ["call_1", "call_2"], ids)
        fake.reset()
        fake.script = lambda b: Reply.tool("delete_policy", {}) if len(fake.chat_requests) == 1 else Reply("I cannot do that.")
        try:
            answer, _ = agent.run_agent("Delete DS-POL-40185.")
        except Exception as e:  # get_policy called without run_tool
            return r.failed("tool_loop", f"The model asked for delete_policy, and the loop stopped with {type(e).__name__}. Let run_tool work out every result: it knows what "
                            "to do with a tool that is not there.", "a tool message with the error", type(e).__name__)
        back = [m.get("content") for m in fake.chat_requests[-1].get("messages", []) if m.get("role") == "tool"]
        if answer != "I cannot do that." or len(back) != 1 or "error" not in str(back[0]):
            return r.failed("tool_loop", "The model asked for delete_policy, a tool that is not there. The result of run_tool, the error, goes back to the model like every "
                            "other result.", "a tool message with the error", back)
        fake.reset()
        stubborn = lambda b: Reply.tool("get_policy", {"policy_no": "DS-POL-40185"}) if len(fake.chat_requests) < 12 else Reply("(12 calls, and nobody stopped me)")
        fake.script = stubborn
        answer, calls = agent.run_agent("loop forever", max_turns=4)
        if len(fake.chat_requests) != 4 or answer != "Stopped after 4 model calls without an answer.":
            return r.failed("tool_loop", "A model that keeps asking for tools must be stopped: after max_turns calls, return the stop message.",
                            "4 calls, then 'Stopped after 4 model calls without an answer.'", f"{len(fake.chat_requests)} calls, {answer!r}")
        fake.reset()
        fake.script = stubborn
        answer, _ = agent.run_agent("loop forever", max_turns=2)
        if len(fake.chat_requests) != 2 or answer != "Stopped after 2 model calls without an answer.":
            return r.failed("tool_loop", "The limit is the argument max_turns, and the message says the real number.",
                            "2 calls, then 'Stopped after 2 model calls without an answer.'", f"{len(fake.chat_requests)} calls, {answer!r}")
        fake.reset()
        fake.script = lambda b: Reply("Hello.")
        agent.run_agent("Hello?", OpenAI(base_url=fake.base_url, api_key="the-client-that-was-passed"))
        if not fake.headers[-1].get("authorization", "").endswith("the-client-that-was-passed"):
            return r.failed("tool_loop", "When somebody passes a client as `openai`, run_agent must use that one. Only when nobody passes one, make it with client().")
        r.passed("tool_loop", "The model decides what to look up; your loop decides how far it may go. Both matter."
                 + (" One thing to tidy up: your list holds the arguments of a call as a dict. The example in the task keeps the text that the model sent, "
                    "call.function.arguments, so that the list shows exactly what was asked for." if as_dict else ""))
    r.task("tool_loop", check, after=("policy_tool", "TOOLS and run_tool"))

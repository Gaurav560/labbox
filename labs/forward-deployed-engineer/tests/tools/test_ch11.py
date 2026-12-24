import json
import re

import r
from fake_openai import Reply
from openai import OpenAI


FACTS = {  # what comes back, by the words that people use for it
    "the holder": r"\b(holders?|owners?|customers?|names?|who|whose)\b", "the registration": r"regist|vehicle_reg|number plate|\breg\b",
    "the vehicle": r"\b(vehicles?|cars?)\b", "the start and end dates": r"\bdates?\b|_date|\b(starts?|ends?|period|valid|until)\b",
    "the sum insured": r"\b(insured|sum|idv)\b|sum_insured", "the deductible": r"deductible"}


def test_policy_tool():
    def check():
        import agent
        if len(agent.TOOLS) != 1:
            return r.failed("policy_tool", "TOOLS should describe exactly one tool, get_policy.", 1, len(agent.TOOLS))
        fn = agent.TOOLS[0].get("function", {})
        params = fn.get("parameters", {})
        if agent.TOOLS[0].get("type") != "function" or fn.get("name") != "get_policy" or params.get("required") != ["policy_no"] \
                or (params.get("properties", {}).get("policy_no", {}).get("type") != "string"):
            return r.failed("policy_tool", "The tool is {\"type\": \"function\", \"function\": {\"name\": \"get_policy\", \"description\": ..., \"parameters\": "
                            "an object schema with a string property policy_no, required}}.", "get_policy(policy_no: string)", agent.TOOLS[0])
        about = str(fn.get("description", ""))
        if "DS-POL" not in json.dumps(agent.TOOLS[0]):
            return r.failed("policy_tool", "Tell the model what a policy number looks like (DS-POL-12345), in the tool's description or in the description of policy_no. "
                            "Otherwise it may send only 12345.", "DS-POL-... in one of the two descriptions", repr(about)[:200])
        lost = [fact for fact, words in FACTS.items() if not re.search(words, about, re.IGNORECASE)]
        if len(lost) > 3:  # three of the six facts are enough: the words are the learner's own
            return r.failed("policy_tool", "The tool's description must also tell the model what comes back. Otherwise it cannot know that this tool answers a question "
                            f"about dates or a deductible. Not found in yours: {', '.join(lost)}.", "a description that names what comes back", repr(about)[:200])
        rupees = re.search(r"rupee|\brs\b|\binr\b|₹", json.dumps(agent.TOOLS[0], ensure_ascii=False), re.IGNORECASE)

        def run(name, arguments):
            try:
                text = agent.run_tool(name, arguments)
            except TypeError as e:
                if "string indices" not in str(e):
                    raise
                raise r.Told(f"`arguments` arrives as JSON text, like {arguments}. json.loads(arguments) makes a dict of it, and then args[\"policy_no\"] works. "
                             f"({r.explain(e)})") from e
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
        if not isinstance(missing, dict) or "DS-POL-99999" not in str(missing.get("error")):
            return r.failed("policy_tool", "For an unknown policy return an error that names the number: the model must be told that it does not exist, not given null.",
                            {"error": "no policy DS-POL-99999"}, missing)
        try:
            refused = "error" in (run("delete_policy", "{}") or {})
        except (r.Told, KeyError):  # it went on with get_policy
            refused = False
        if not refused:
            return r.failed("policy_tool", "The model asked for delete_policy, a tool that you do not have. Look at the name first: give back an error, and run nothing.")
        r.passed("policy_tool", "The model can now ask for a policy by number, and only that: one tool, one clear job."
                 + ("" if rupees else " (Say in the description that the amounts are rupees, or the model may take 2000 for dollars.)"))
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
        if r.same(calls, [("get_policy", {"policy_no": "DS-POL-40185"})]):
            return r.failed("tool_loop", "The right call, but keep its arguments as the text that the model sent, not as the dict that json.loads makes of it: "
                            "call.function.arguments.", [("get_policy", '{"policy_no": "DS-POL-40185"}')], calls)
        if answer != "Yes, it is in force; the deductible is Rs 2,000." or not r.same(calls, [("get_policy", json.dumps({"policy_no": "DS-POL-40185"}))]):
            return r.failed("tool_loop", "Return the final message's content, and the list of (name, arguments) of the calls made.",
                            ("the answer", [("get_policy", '{"policy_no": "DS-POL-40185"}')]), (answer, calls))
        fake.reset()
        two = [("get_policy", {"policy_no": "DS-POL-40185"}), ("get_policy", {"policy_no": "DS-POL-40000"})]
        fake.script = lambda b: Reply(tools=two) if len(fake.chat_requests) == 1 else Reply("Both are in force.")
        answer, calls = agent.run_agent("Are DS-POL-40185 and DS-POL-40000 in force?")
        ids = [m.get("tool_call_id") for m in fake.chat_requests[-1].get("messages", []) if m.get("role") == "tool"]
        if ids != ["call_1", "call_2"] or len(calls) != 2:
            return r.failed("tool_loop", "The model asked for two policies in one message. Every call needs its own tool message: go through all of message.tool_calls.",
                            ["call_1", "call_2"], ids)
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
        r.passed("tool_loop", "The model decides what to look up; your loop decides how far it may go. Both matter.")
    r.task("tool_loop", check, after=("policy_tool", "TOOLS and run_tool"))

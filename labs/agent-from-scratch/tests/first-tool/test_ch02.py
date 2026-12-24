"""Chapter 2: check_stock described as a JSON schema; one round of ask, run the tool, send the result, answer."""
import json
import re

import r
from conftest import Reply, scripted

FILES = ("tools", "once")  # the learner's files, loaded before the check begins

def test_tool_schema(fake):
    def check():
        import store
        import tools
        s = tools.CHECK_STOCK
        f = s.get("function", {})
        p = f.get("parameters", {})
        props = p.get("properties", {})
        if s.get("type") != "function" or f.get("name") != "check_stock":
            return r.failed("tool_schema", "The schema is {\"type\": \"function\", \"function\": {\"name\": \"check_stock\", ...}}.")
        if len(f.get("description") or "") < 20:
            return r.failed("tool_schema", "Write a description the model can choose the tool by: what it tells you, in a sentence.")
        if set(props) != {"kind", "date"}:
            return r.failed("tool_schema", "The parameters' properties are kind and date, nothing else.", ["kind", "date"], sorted(props))
        if props["kind"].get("type") != "string" or props["kind"].get("enum") != store.KINDS:
            return r.failed("tool_schema", "kind is a string whose \"enum\" is store.KINDS, so the model sees the only values that exist.",
                            {"type": "string", "enum": store.KINDS}, props["kind"])
        if props["date"].get("type") != "string":
            return r.failed("tool_schema", "date is a string (YYYY-MM-DD).", "string", props["date"].get("type"))
        about = f"{props['date'].get('description')} {f['description']}"
        if props["date"].get("format") != "date" and not re.search(r"yyyy.?mm.?dd|\d{4}-\d\d-\d\d|\biso\b", about, re.I):
            return r.failed("tool_schema", "Say in the description of date which form it has: YYYY-MM-DD. The store looks for bookings with "
                            "exactly that text. With \"5 December 2026\" it would find none, and call all three stretchers free.",
                            "a description with YYYY-MM-DD in it", props["date"])
        if p.get("type") != "object":
            return r.failed("tool_schema", "\"parameters\" has a type of its own: \"object\".", "object", p.get("type"))
        if sorted(p.get("required") or []) != ["date", "kind"]:
            return r.failed("tool_schema", "\"required\" lists the arguments that must be there: here both, kind and date. It belongs beside "
                            "\"properties\", not inside it.", ["kind", "date"], p.get("required"))
        if p.get("additionalProperties") is not False:
            return r.failed("tool_schema", "\"additionalProperties\": False says that no other argument exists. It belongs beside "
                            "\"properties\", not inside it.", False, p.get("additionalProperties"))
        r.passed("tool_schema", "The model will see a tool called check_stock, with five kinds to choose from and a date to give.")
    r.task("tool_schema", check)


def tool_messages(request):
    return [m for m in request["messages"] if m.get("role") == "tool"]


def read(text):
    """A tool message's content as data, or None when it is not JSON text."""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def test_one_round(fake):
    def check():
        import once
        fake.script = scripted(Reply.tool("check_stock", {"kind": "stretcher", "date": "2026-12-05"}),
                               Reply("Yes: two stretchers are free tomorrow, STR-02 and STR-03."))
        answer, trouble = r.attempt(once.answer_once, "Are two stretchers free tomorrow?")
        if not fake.chat_requests:
            return r.failed("one_round", trouble or "answer_once() never called the model: llm.chat(messages, ...).")
        begins = r.opening(fake.chat_requests[0]["messages"], once.SYSTEM, "Are two stretchers free tomorrow?")
        if begins:
            return r.failed("one_round", begins, "system, user", [m.get("role") for m in fake.chat_requests[0]["messages"]])
        if not fake.chat_requests[0].get("tools"):
            return r.failed("one_round", "The first call offers the model no tools, so it cannot ask for one. llm.chat takes them as "
                            "its second argument.")
        if len(fake.chat_requests) < 2:
            return r.failed("one_round", trouble or "After the model asks for a tool, run it and call the model a second time with "
                            "the result.")
        second = fake.chat_requests[1]
        said = f" The API's own words: {fake.refused[-1]}" if fake.refused else ""
        results = tool_messages(second)
        if not [m for m in second["messages"] if m.get("role") == "assistant" and m.get("tool_calls")]:
            return r.failed("one_round", "The second call must include the model's own message with its tool_calls, before the "
                            "result." + said)
        if not results or results[0].get("tool_call_id") != "call_1":
            return r.failed("one_round", "Send each result as a \"tool\" message with the tool_call_id of the call it answers." + said,
                            "call_1", results[0].get("tool_call_id") if results else None)
        if (read(results[0].get("content")) or {}).get("free") != 2:
            return r.failed("one_round", "The tool message's content is what tools.run(name, arguments) gives back for the call: "
                            "check_stock's result as JSON text.", '{"kind": "stretcher", ..., "free": 2, ...}', results[0].get("content"))
        if trouble:
            return r.failed("one_round", trouble)
        if second.get("tools") is None:
            return r.failed("one_round", "Send the same tools on the second call too.")
        if answer != "Yes: two stretchers are free tomorrow, STR-02 and STR-03.":
            return r.failed("one_round", "Return the content of the second reply.", "the second reply", answer)

        hello = "Hello! Ask me about the team's gear."
        fake.reset()
        fake.script = scripted(Reply(hello))
        answer, trouble = r.attempt(once.answer_once, "Hello")
        if trouble:
            return r.failed("one_round", "To \"Hello\" the model answers in words and asks for no tool, and " + trouble)
        if answer != hello or len(fake.chat_requests) != 1:
            return r.failed("one_round", "To \"Hello\" the model answers in words and asks for no tool: return those words, after one "
                            "model call.", hello, answer)

        fake.reset()
        fake.script = scripted(Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-06"},
                                          ("check_stock", {"kind": "satphone", "date": "2026-12-06"})), Reply("8 ropes, 1 satphone."))
        answer, trouble = r.attempt(once.answer_once, "How many ropes and satellite phones are free on 2026-12-06?")
        results = tool_messages(fake.chat_requests[1]) if len(fake.chat_requests) > 1 else []
        got = sorted((str(m.get("tool_call_id")), str((read(m.get("content")) or {}).get("kind"))) for m in results)
        want = [("call_1", "rope"), ("call_2", "satphone")]
        if got != want:
            return r.failed("one_round", "One reply can ask for several tools. Here it asked for two: run every call, and send one tool "
                            "message for each, with that call's id." + (f" The API's own words: {fake.refused[-1]}" if fake.refused else ""), want, got)
        if trouble:
            return r.failed("one_round", trouble)
        if answer != "8 ropes, 1 satphone.":
            return r.failed("one_round", "Return the content of the second reply.", "8 ropes, 1 satphone.", answer)

        fake.reset()
        fake.script = scripted(Reply("I will look that up.", tools=[("check_stock", {"kind": "oxygen", "date": "2026-12-05"})]), Reply("Six."))
        answer, trouble = r.attempt(once.answer_once, "How many oxygen sets are free tomorrow?")
        if trouble:
            return r.failed("one_round", trouble)
        if answer != "Six.":
            return r.failed("one_round", "One reply can hold words and a tool call together, such as \"I will look that up.\" and a call of "
                            "check_stock. Then the tool call decides: run it, send the result back, and ask once more.", "Six.", answer)
        r.passed("one_round", "The model asked, your code ran check_stock, and the answer came from the real stock: 2 free. Two calls "
                 "in one reply work too, and so does a plain hello.")
    r.task("one_round", check)

"""Chapter 2: check_stock described as a JSON schema; one round of ask, run the tool, send the result, answer."""
import json

import r
from conftest import Reply, scripted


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
            return r.failed("tool_schema", "kind is a string whose \"enum\" is store.KINDS, so the model can only pick a real kind.",
                            {"type": "string", "enum": store.KINDS}, props["kind"])
        if props["date"].get("type") != "string":
            return r.failed("tool_schema", "date is a string (YYYY-MM-DD).")
        if p.get("type") != "object" or sorted(p.get("required", [])) != ["date", "kind"] or p.get("additionalProperties") is not False:
            return r.failed("tool_schema", "parameters is an object with both properties required and additionalProperties False.")
        r.passed("tool_schema", "The model will see a tool called check_stock, with five kinds to choose from and a date to give.")
    r.task("tool_schema", check)


def test_one_round(fake):
    def check():
        import once
        fake.script = scripted(Reply.tool("check_stock", {"kind": "stretcher", "date": "2026-12-05"}),
                               Reply("Yes: two stretchers are free tomorrow, STR-02 and STR-03."))
        answer = once.answer_once("Are two stretchers free tomorrow?")
        if len(fake.chat_requests) < 2:
            return r.failed("one_round", "After the model asks for a tool, run it and call the model a second time with the result.")
        second = fake.chat_requests[1]
        if second.get("tools") is None:
            return r.failed("one_round", "Send the same tools on the second call too.")
        msgs = second["messages"]
        asked = [m for m in msgs if m.get("role") == "assistant" and m.get("tool_calls")]
        results = [m for m in msgs if m.get("role") == "tool"]
        if not asked:
            return r.failed("one_round", "The second call must include the model's own message with its tool_calls, before the result.")
        if not results or results[0].get("tool_call_id") != "call_1":
            return r.failed("one_round", "Send each result as a \"tool\" message with the tool_call_id of the call it answers.",
                            "call_1", results[0].get("tool_call_id") if results else None)
        if json.loads(results[0]["content"]).get("free") != 2:
            return r.failed("one_round", "The tool message's content is tools.run(...) for the call: check_stock's JSON result.")
        if answer != "Yes: two stretchers are free tomorrow, STR-02 and STR-03.":
            return r.failed("one_round", "Return the content of the second reply.", "the second reply", answer)
        r.passed("one_round", "The model asked, your code ran check_stock, and the answer came from the real stock: 2 free.")
    r.task("one_round", check)

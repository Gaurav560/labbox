"""Chapter 2: check_stock described as a JSON schema; one round of ask, run the tool, send the result, answer."""
import json
import re

import r
from conftest import Reply, scripted

FILES = ("tools", "once")  # the learner's files, loaded before the check begins


def part(d, key):
    """The dictionary that stands under a key, or an empty one when there is none."""
    return d[key] if isinstance(d.get(key), dict) else {}


LESSON = re.compile(r"mountain road|name of the road|road is open|kind of vehicle|\bRohtang\b", re.I)  # the words of ROAD_STATUS, copied and not changed


def date_form(about):
    """Do these descriptions say that a date is written 2026-12-05? "yes", "perhaps" (year, month, day, and nothing about what stands between them), or "no"."""
    if re.search(r"yyyy[-\u2010-\u2015]mm[-\u2010-\u2015]dd|(?<!\d)\d{4}[-\u2010-\u2015]\d\d[-\u2010-\u2015]\d\d(?!\d)|\biso\b|%y-%m-%d", about, re.I):
        return "yes"
    parts = re.search(r"yyyy(\W{1,3})mm(\W{1,3})dd|\byear\b([^.]{1,25})\bmonth\b([^.]{1,25})\bday\b|\byear first\b", about, re.I)
    if not parts or re.search(r"[/.]", "".join(x or "" for x in parts.groups())):  # another form: 2026/12/05
        return "no"
    return "yes" if re.search(r"hyphen|dash|year[-\u2010-\u2015]month|\s[-\u2010-\u2015]\W*$|[\"'`(][-\u2010-\u2015][\"'`)]", about, re.I) else "perhaps"


def test_tool_schema(fake):
    def check():
        import store
        import tools
        s = tools.CHECK_STOCK
        if not isinstance(s, dict):
            return r.failed("tool_schema", f"CHECK_STOCK is a {type(s).__name__}, and a schema is one dictionary. (A comma behind the last bracket "
                            "makes a tuple of it.)")
        f = part(s, "function")
        p = part(f, "parameters")
        props = part(p, "properties")
        kind, date = part(props, "kind"), part(props, "date")
        if s.get("type") != "function" or f.get("name") != "check_stock":
            return r.failed("tool_schema", "The schema is {\"type\": \"function\", \"function\": {\"name\": \"check_stock\", ...}}.")
        texts = [str(x.get("description") or "") for x in (f, kind, date)]
        short = len(texts[0]) < 20
        if short and len(re.findall(r"[^\W_]+", texts[0])) < 3:
            return r.failed("tool_schema", "CHECK_STOCK has no description yet, or a very short one. The model chooses a tool by this text: say in a "
                            "sentence what check_stock tells you.", "a sentence", texts[0] or "an empty text")
        if LESSON.search(" ".join(texts)) or re.match(r"\W*a description of what", texts[0], re.I):
            return r.failed("tool_schema", "One of the descriptions in CHECK_STOCK is still the text of the lesson. The model believes what it reads "
                            "there, so say in your own words what check_stock is about.", "a description of check_stock",
                            next((x for x in texts if LESSON.search(x)), texts[0]))
        inside = [k for k in ("required", "additionalProperties") if k in props]
        if inside:
            return r.failed("tool_schema", f"{' and '.join(inside)} inside \"properties\" would look like an argument of the tool. The place is one "
                            "level higher, beside \"properties\".", ["kind", "date"], list(props))
        if set(props) != {"kind", "date"}:
            return r.failed("tool_schema", "The parameters' properties are kind and date, nothing else." if props else
                            "kind and date stand inside \"properties\", and \"properties\" stands inside \"parameters\". Compare the levels with "
                            "ROAD_STATUS in the lesson.", ["kind", "date"], list(props) or "no properties at this place")
        values = kind.get("enum")
        if kind.get("type") != "string" or not isinstance(values, (list, tuple)) or sorted(map(str, values)) != sorted(store.KINDS):
            return r.failed("tool_schema", "kind is a string whose \"enum\" is store.KINDS, so the model sees the only values that exist.",
                            {"type": "string", "enum": store.KINDS}, props["kind"])
        if date.get("type") != "string":
            return r.failed("tool_schema", "date is a string (YYYY-MM-DD).", "string", date.get("type"))
        about = f"{texts[2]} {texts[0]}"
        form = "yes" if date.get("format") == "date" else date_form(about)
        if form == "no":
            return r.failed("tool_schema", "Say in the description of date which form it has: YYYY-MM-DD. The store looks for bookings with "
                            "exactly that text. With \"5 December 2026\" it would find none, and call all three stretchers free.",
                            "a description with YYYY-MM-DD in it", props["date"])
        if p.get("type") != "object":
            return r.failed("tool_schema", "\"parameters\" has a type of its own: \"object\".", "object", p.get("type"))
        must = p.get("required")
        if not isinstance(must, (list, tuple)) or sorted(map(str, must)) != ["date", "kind"]:
            return r.failed("tool_schema", "\"required\" is a list with the names of the arguments that must be there: here both, kind and date. It "
                            "stands beside \"properties\".", ["kind", "date"], "nothing" if must is None else must)
        if p.get("additionalProperties") is not False:
            other = p.get("additionalProperties", "nothing")
            return r.failed("tool_schema", "\"additionalProperties\": False says that no other argument exists. It stands beside \"properties\"."
                            + (" In quotes it is a word, not Python's False." if isinstance(other, str) and other.lower() == "false" else ""),
                            "False", repr(other) if other != "nothing" else other)
        if not any(x == s for x in tools.SCHEMAS):
            return r.failed("tool_schema", "CHECK_STOCK is complete, and the model does not get it: the list tools.SCHEMAS was made before it and "
                            "holds the old one. The line SCHEMAS = [CHECK_STOCK] belongs below your CHECK_STOCK.")
        r.passed("tool_schema", "The model will see a tool called check_stock, with five kinds to choose from and a date to give."
                 + (f" One thing to improve: the description of check_stock, \"{texts[0]}\", is very short. The model chooses a tool by this text, so "
                    "a whole sentence about what check_stock tells you helps it." if short else "")
                 + (" One thing to improve: your description of date names year, month and day, and not what stands between them. The store knows only the form 2026-12-05: "
                    "with an example like that, no model can miss it." if form == "perhaps" else ""))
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
            return r.failed("one_round", *begins)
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
        content = results[0].get("content")
        if (read(content) or {}).get("free") != 2:
            why = r.data(content)[1]
            if str(content).startswith("{'"):
                why = "it is Python's own way to write a dictionary, with single quotes: json.dumps(...) writes JSON"
            return r.failed("one_round", "The tool message's content is what tools.run(name, arguments) gives back for the call: "
                            "check_stock's result as JSON text." + (f" Here {why}." if why else ""), '{"kind": "stretcher", ..., "free": 2, ...}', content)
        if trouble:
            return r.failed("one_round", trouble)
        if r.opening(second["messages"], once.SYSTEM, "Are two stretchers free tomorrow?"):
            return r.failed("one_round", "The second call must carry the whole conversation: the system message, the question, the model's own message "
                            "with its tool_calls, and the result. The model remembers nothing of the first call.", "system, user, assistant, tool",
                            ", ".join(str(m.get("role")) for m in second["messages"]))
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
        if [i for i, _ in got] == ["call_1", "call_2"] and got != want:
            return r.failed("one_round", "The model asked for two things at once, ropes and satellite phones. Both calls got an answer, but not their "
                            "own. Run each call with the name and the arguments that stand in it.", want, got)
        if got != want:
            return r.failed("one_round", "One reply can ask for several tools. Here it asked for two: run every call, and add one tool "
                            "message for each, with that call's id. Ask the model again after that, when all results are in the list." +
                            (f" The API's own words: {fake.refused[-1]}" if fake.refused else ""), want, got)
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

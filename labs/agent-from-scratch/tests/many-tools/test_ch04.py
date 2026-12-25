"""Chapter 4: schemas built from Python functions, and every mistake of the model returned as an error it can read."""
import json

import r
from conftest import Reply, scripted

FILES = ("tools", "agent")  # the learner's files, loaded before the check begins
WHY = {  # what to say about the first field of the schema that is not right
    "description": "The description is the docstring on one line, its words joined with single spaces.",
    "properties": "Every parameter becomes a property: its name, with the JSON name of its type (JSON_TYPES). What the function "
                  "returns is not a parameter.",
    "required": "Required are the parameters without a default. Python marks \"no default\" with inspect.Parameter.empty; a default of "
                "False is still a default.",
    "additionalProperties": "\"additionalProperties\": False says that no other argument exists.",
}


def harmless(path, value) -> bool:
    """May this stand in the schema, too? A title, a description or a default says more about a parameter and forbids nothing."""
    if path == ("function", "strict"):
        return value is False  # the API's own default
    of_all = len(path) == 3 and path[:2] == ("function", "parameters")
    of_one = len(path) == 5 and path[:3] == ("function", "parameters", "properties")
    return (of_all or of_one) and path[-1] in ("title", "description") and isinstance(value, str) or of_one and path[-1] == "default"


def spare(want, got, path=()) -> list:
    """The names of what the schema says beyond the wanted one (difference() has let it through)."""
    if not isinstance(want, dict) or not isinstance(got, dict):
        return []
    return [k for k in got if k not in want] + [x for k in want if k in got for x in spare(want[k], got[k], (*path, k))]


def difference(want, got, path=()):
    """The first place where the schema is not as it should be: (path, expected, got), or None."""
    if isinstance(want, dict) and isinstance(got, dict):
        for k in want:
            found = difference(want[k], got[k], (*path, k)) if k in got else ((*path, k), want[k], "nothing")
            if found:
                return found
        extra = [k for k in got if k not in want and not harmless((*path, k), got[k])]
        return ((*path, extra[0]), "nothing", got[extra[0]]) if extra else None
    if path[-1:] == ("required",) and isinstance(got, list) and sorted(map(str, got)) == sorted(want):
        return None  # the order of the names does not matter
    return None if want == got else (path, want, got)


def test_registry(fake):
    def check():
        import tools

        def sample(name: str, count: int, weight: float, urgent: bool = False) -> dict:
            """Line one
            continues here."""
            return {"ok": True}

        back, trouble = r.attempt(tools.tool, sample)
        if trouble:
            return r.failed("registry", "The check hands tool() a function of its own, sample(name: str, count: int, weight: float, urgent: bool = False). "
                            f"With that one, {trouble}")
        kept = tools.TOOLS.pop("sample", None)
        if not isinstance(kept, (tuple, list)) or len(kept) != 2:
            return r.failed("registry", "tool(fn) keeps the pair (fn, schema) in TOOLS, under the function's name.", "(sample, {...})", kept)
        if callable(kept[1]) and not callable(kept[0]):
            return r.failed("registry", "The pair in TOOLS is turned round. It is (fn, schema): the function comes first.", "(sample, {...})", "({...}, sample)")
        want = {"type": "function", "function": {"name": "sample", "description": "Line one continues here.", "parameters": {
            "type": "object", "properties": {"name": {"type": "string"}, "count": {"type": "integer"}, "weight": {"type": "number"},
                                             "urgent": {"type": "boolean"}},
            "required": ["name", "count", "weight"], "additionalProperties": False}}}
        try:
            got = json.loads(json.dumps(kept[1]))
        except TypeError as e:
            return r.failed("registry", f"The schema must be data that JSON can hold (text, numbers, lists, dictionaries): {e}.")
        wrong = difference(want, got)
        if wrong:
            path, expected, actual = wrong
            why = next((WHY[k] for k in path if k in WHY), "The outer shape is the same as in chapter 2.")
            return r.failed("registry", f"In the schema of a test function, {' > '.join(path)} is not right yet. {why}", expected, actual)
        if not callable(back) or back("a", 1, 2.0) != {"ok": True}:
            return r.failed("registry", "tool(fn) must give the function back. Python puts whatever a decorator returns in the function's "
                            "place, so without return fn, check_stock would now be None.", "the function", back)
        names = [s["function"]["name"] for s in tools.schemas()]
        if names[:3] != ["check_stock", "weather", "reserve_gear"]:
            return r.failed("registry", "schemas() lists check_stock, weather and reserve_gear.", ["check_stock", "weather", "reserve_gear"], names)
        more = sorted(set(spare(want, got)))
        r.passed("registry", "Write a function, add @tool, and the model can use it: the schema comes from the code, so it cannot drift from it."
                 + (f" Your schema also holds {', '.join(more)}. That is more than the text asks for, and it does no harm." if more else "")
                 + (" One thing to tidy up: you keep the pair as a list, [fn, schema]. A tuple, (fn, schema), is the usual form: nobody changes it by "
                    "accident." if isinstance(kept, list) else ""))
    r.task("registry", check)


def test_error_results(fake):
    def check():
        import tools

        def result(name, args):
            """run_tool's result as data; anything else than JSON text is reported (and None comes back)."""
            call = f"run_tool({name!r}, {args!r})"
            try:
                out = tools.run_tool(name, args)
            except Exception as e:  # noqa: BLE001
                if "Error is not JSON serializable" in str(e):
                    return r.failed("error_results", f"{call} raised {type(e).__name__}: {e}. json.dumps cannot write an error object. Its text is "
                                    "str(e).")
                return r.failed("error_results", f"{call} raised {type(e).__name__}: {e}. A mistake that the model can fix must come "
                                "back as a result: JSON text with the key \"error\".")
            if not isinstance(out, str):
                return r.failed("error_results", f"{call} gave back {'nothing at all' if out is None else 'a ' + type(out).__name__}. A tool message "
                                "carries text, so return JSON text: json.dumps(...).", "JSON text", out)
            try:
                data = json.loads(out)
            except ValueError:
                data = None
            if not isinstance(data, dict):
                return r.failed("error_results", f"{call} gave back text that is not a JSON object.", '{"...": ...}', out)
            return data

        good = result("check_stock", json.dumps({"kind": "stretcher", "date": "2026-12-05"}))
        if good is None:
            return
        if good.get("free") != 2:
            return r.failed("error_results", "A call without a mistake returns the function's result as JSON text.", '{"kind": "stretcher", ..., "free": 2, ...}', good)
        cases = [("fly", "{}", "", "there is no tool with that name"),
                 ("check_stock", "{kind: rope", "", "the arguments are not valid JSON"),
                 ("check_stock", json.dumps({"kind": "rope"}), "date", "date is missing; the error should name it"),
                 ("check_stock", json.dumps({"kind": "rope", "date": "2026-12-05", "colour": "red"}), "colour",
                  "colour is not an argument of check_stock; the error should name it"),
                 ("reserve_gear", json.dumps({"kind": "stretcher", "count": 5, "date": "2026-12-05", "mission": "x"}), "only 2",
                  "the store says how many are free: pass its own message on"),
                 ("reserve_gear", json.dumps({"kind": "rope", "count": "two", "date": "2026-12-05", "mission": "x"}), "",
                  "count is a word here and no number, so the function raises a TypeError"),
                 ("check_stock", json.dumps({"kind": "kayak", "date": "2026-12-05"}), "unknown kind", "the store has no kayaks: pass its own message on")]
        for name, args, must_say, why in cases:
            out = result(name, args)
            if out is None:
                return
            if must_say not in str(out.get("error", "")) or "error" not in out:
                return r.failed("error_results", f"run_tool({name!r}, {args!r}) should return an error: {why}.",
                                f"an error with {must_say!r}" if must_say else "an error", out)

        def broken() -> dict:
            """A tool with a bug in its own code."""
            return {}["id"]

        tools.TOOLS["broken"] = (broken, {"type": "function", "function": {"name": "broken", "description": "A tool with a bug.", "parameters": {
            "type": "object", "properties": {}, "required": [], "additionalProperties": False}}})
        try:
            out = tools.run_tool("broken", "{}")
        except Exception:  # noqa: BLE001  (right: a bug stops the program where the programmer sees it)
            pass
        else:
            return r.failed("error_results", "A tool with a bug in its own code raised KeyError, and run_tool turned that into a result. The "
                            "model cannot repair your code: catch only ValueError and TypeError, and let the rest come through.", "KeyError", out)
        finally:
            tools.TOOLS.pop("broken", None)
        fake.script = scripted(Reply.tool("reserve_gear", {"kind": "stretcher", "count": 5, "date": "2026-12-05", "mission": "Hampta sweep"}),
                               Reply.tool("reserve_gear", {"kind": "stretcher", "count": 2, "date": "2026-12-05", "mission": "Hampta sweep"}),
                               Reply("Only two were free: I reserved STR-02 and STR-03."))
        import agent
        import store
        before = len(store.reservations())
        agent.run("Reserve 5 stretchers for tomorrow's Hampta sweep.")
        new = store.reservations()[before:]
        if len(new) != 2:
            return r.failed("error_results", "After the error, the model asked again for 2, and those should be reserved.", 2, len(new))
        r.passed("error_results", "The model asked for 5 stretchers, read \"only 2 stretcher free\", and asked again for 2. Errors are results, "
                 "and a bug of your own still stops the program.")
    r.task("error_results", check)

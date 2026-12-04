"""Chapter 4: schemas built from Python functions, and every tool problem returned as an error the model can read."""
import json

import r
from conftest import Reply, scripted


def test_registry(fake):
    def check():
        import tools

        def sample(name: str, count: int, weight: float, urgent: bool = False) -> dict:
            """Line one
            continues here."""
            return {}

        tools.tool(sample)
        got = tools.TOOLS.get("sample", (None, {}))[1]
        want = {"type": "function", "function": {"name": "sample", "description": "Line one continues here.", "parameters": {
            "type": "object", "properties": {"name": {"type": "string"}, "count": {"type": "integer"}, "weight": {"type": "number"},
                                             "urgent": {"type": "boolean"}},
            "required": ["name", "count", "weight"], "additionalProperties": False}}}
        tools.TOOLS.pop("sample", None)
        if got != want:
            return r.failed("registry", "tool(sample) should build this schema from the function's name, docstring (on one line) "
                            "and type hints; parameters with a default are not required.", want, got)
        names = [s["function"]["name"] for s in tools.schemas()]
        if names[:3] != ["check_stock", "weather", "reserve_gear"]:
            return r.failed("registry", "schemas() lists check_stock, weather and reserve_gear.", ["check_stock", "weather", "reserve_gear"], names)
        r.passed("registry", "Write a function, add @tool, and the model can use it: the schema comes from the code, so it cannot drift from it.")
    r.task("registry", check)


def test_error_results(fake):
    def check():
        import tools
        cases = [("fly", "{}", "no tool"), ("check_stock", "{kind: rope", "not valid JSON"),
                 ("check_stock", json.dumps({"kind": "rope"}), "missing"),
                 ("check_stock", json.dumps({"kind": "rope", "date": "2026-12-05", "colour": "red"}), "unknown"),
                 ("reserve_gear", json.dumps({"kind": "stretcher", "count": 5, "date": "2026-12-05", "mission": "x"}), "only 2"),
                 ("check_stock", json.dumps({"kind": "kayak", "date": "2026-12-05"}), "unknown kind")]
        for name, args, why in cases:
            try:
                out = json.loads(tools.run_tool(name, args))
            except Exception as e:  # noqa: BLE001
                return r.failed("error_results", f"run_tool({name!r}, {args!r}) raised {type(e).__name__}. It must never raise: "
                                "return {\"error\": ...} instead.")
            if "error" not in out:
                return r.failed("error_results", f"run_tool({name!r}, {args!r}) should return an error ({why}).", "an error", out)
        if "only 2" not in json.loads(tools.run_tool(cases[4][0], cases[4][1]))["error"]:
            return r.failed("error_results", "Pass the function's own message on: it says how many are free.")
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
        r.passed("error_results", "The model asked for 5 stretchers, read \"only 2 stretcher free\", and asked again for 2. Errors are results.")
    r.task("error_results", check)

"""Gearlog's tools, as plain Python functions. @tool reads each function's name, type hints and docstring and builds
the JSON schema the model sees, so a tool is written once. run_tool() runs a call; a mistake that the model can fix
comes back as {"error": ...}, which the model reads like any other result.

  python tools.py      (prints the schemas)
"""
import inspect
import json
import typing

import store

TOOLS: dict[str, tuple] = {}  # name -> (function, schema)
JSON_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}


def tool(fn):
    hints = typing.get_type_hints(fn)
    params = inspect.signature(fn).parameters
    schema = {
        "type": "function",
        "function": {
            "name": fn.__name__,
            "description": " ".join(inspect.getdoc(fn).split()),
            "parameters": {
                "type": "object",
                "properties": {name: {"type": JSON_TYPES[hints[name]]} for name in params},
                "required": [name for name, p in params.items() if p.default is inspect.Parameter.empty],
                "additionalProperties": False,
            },
        },
    }
    TOOLS[fn.__name__] = (fn, schema)
    return fn


def schemas() -> list[dict]:
    return [schema for _, schema in TOOLS.values()]


@tool
def check_stock(kind: str, date: str) -> dict:
    """How many pieces of one kind of rescue gear are free on a date (YYYY-MM-DD), and their ids. Kinds: stretcher, rope,
    transceiver, oxygen, satphone."""
    return store.check_stock(kind, date)


@tool
def weather(area: str, date: str) -> dict:
    """The mountain weather bulletin, with the avalanche danger level, for an area (Hampta Pass, Beas Kund, Rohtang or
    Solang) and a date (YYYY-MM-DD)."""
    return store.weather(area, date)


@tool
def reserve_gear(kind: str, count: int, date: str, mission: str) -> dict:
    """Reserve count pieces of one kind of rescue gear for a date (YYYY-MM-DD) and a mission. Kinds: stretcher, rope,
    transceiver, oxygen, satphone."""
    return store.reserve_gear(kind, count, date, mission)


@tool
def log_callout(area: str, summary: str) -> dict:
    """Write a callout (a rescue call: who, where, what happened, who was sent) to the team's log for an area."""
    return store.log_callout(area, summary)


# The tools that write something down: a person confirms each call. (remember is in notes.py.)
WRITES = {"reserve_gear", "log_callout", "remember"}


def run_tool(name: str, arguments: str) -> str:
    if name not in TOOLS:
        return json.dumps({"error": f"there is no tool called {name}; the tools are {', '.join(TOOLS)}"})
    try:
        args = json.loads(arguments or "{}")
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"the arguments are not valid JSON: {e}"})
    fn, schema = TOOLS[name]
    params = schema["function"]["parameters"]
    missing = [p for p in params["required"] if p not in args]
    unknown = [a for a in args if a not in params["properties"]]
    if missing or unknown:
        return json.dumps({"error": f"missing arguments: {missing}; unknown arguments: {unknown}"})
    try:
        return json.dumps(fn(**args))
    except (ValueError, TypeError) as e:
        return json.dumps({"error": str(e)})


if __name__ == "__main__":
    print(json.dumps(schemas(), indent=1))

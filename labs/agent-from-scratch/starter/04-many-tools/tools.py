"""Gearlog's tools, as plain Python functions. @tool reads each function's name, type hints and docstring and builds
the JSON schema the model sees, so a tool is written once. run_tool() runs a call and never raises: every problem comes
back as {"error": ...}, which the model reads like any other result.

  python tools.py      (prints the schemas)
"""
import inspect
import json
import typing

import store

TOOLS: dict[str, tuple] = {}  # name -> (function, schema)
JSON_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}


def tool(fn):
    # TODO (task registry): build the schema from fn: "name" is fn.__name__, "description" is inspect.getdoc(fn) on one
    # TODO (task registry): line (its words joined with single spaces); each
    # TODO (task registry): parameter of inspect.signature(fn) becomes a property {"type": JSON_TYPES[its type hint]}
    # TODO (task registry): (typing.get_type_hints(fn)); parameters without a default are "required"; add
    # TODO (task registry): "additionalProperties": False. Store (fn, schema) in TOOLS under the name; return fn.
    TOOLS[fn.__name__] = (fn, {"type": "function", "function": {"name": fn.__name__, "parameters": {"type": "object", "properties": {}}}})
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


def run_tool(name: str, arguments: str) -> str:
    # TODO (task error_results): never raise; return JSON text. An unknown name, arguments that are not valid JSON,
    # TODO (task error_results): missing required arguments or unknown ones, and a ValueError or TypeError from the
    # TODO (task error_results): function all become {"error": "<what went wrong, so the model can fix it>"}.
    fn, _ = TOOLS[name]
    return json.dumps(fn(**json.loads(arguments)))


if __name__ == "__main__":
    print(json.dumps(schemas(), indent=1))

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
    # TODO (task registry): this keeps every function with an empty schema, so the model would have to guess what to
    # TODO (task registry): send. Fill the schema in from the function itself: its docstring on one line, one property
    # TODO (task registry): per parameter with the JSON name of its type, and the list of parameters that must be given.
    # TODO (task registry): No other arguments are allowed. The lesson's table says where Python keeps each of these.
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
    # TODO (task error_results): today every mistake of the model stops the whole program. Turn each one into a result
    # TODO (task error_results): that says what is wrong, as JSON text: a tool that does not exist, arguments that are not
    # TODO (task error_results): JSON, missing or unknown arguments, and what the function itself complains about.
    fn, _ = TOOLS[name]
    return json.dumps(fn(**json.loads(arguments)))


if __name__ == "__main__":
    print(json.dumps(schemas(), indent=1))

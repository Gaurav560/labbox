"""Gearlog's tools. The model never runs anything: it reads these descriptions (JSON schemas), and when it wants a tool
it answers with a tool call, a name and arguments as JSON text. Our code runs the function and sends the result back.
"""
import json

import store

CHECK_STOCK = {
    "type": "function",
    "function": {
        "name": "check_stock",
        "description": "How many pieces of one kind of rescue gear are free on a date, and their ids.",
        "parameters": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": store.KINDS, "description": "the kind of gear"},
                "date": {"type": "string", "description": "the date, YYYY-MM-DD"},
            },
            "required": ["kind", "date"],
            "additionalProperties": False,
        },
    },
}

WEATHER = {
    "type": "function",
    "function": {
        "name": "weather",
        "description": "The mountain weather bulletin, with the avalanche danger level, for an area and a date.",
        "parameters": {
            "type": "object",
            "properties": {
                "area": {"type": "string", "description": "Hampta Pass, Beas Kund, Rohtang or Solang"},
                "date": {"type": "string", "description": "the date, YYYY-MM-DD"},
            },
            "required": ["area", "date"],
            "additionalProperties": False,
        },
    },
}

SCHEMAS = [CHECK_STOCK, WEATHER]
FUNCTIONS = {"check_stock": store.check_stock, "weather": store.weather}


def run(name: str, arguments: str) -> str:
    """Run the tool the model asked for, with its arguments (JSON text), and return the result as JSON text."""
    return json.dumps(FUNCTIONS[name](**json.loads(arguments)))

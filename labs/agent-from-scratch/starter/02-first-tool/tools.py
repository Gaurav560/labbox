"""Gearlog's tools. The model never runs anything: it reads these descriptions (JSON schemas), and when it wants a tool
it answers with a tool call, a name and arguments as JSON text. Our code runs the function and sends the result back.
"""
import json

import store

# TODO (task tool_schema): this tells the model only a name. Describe check_stock so that a model knows when to use it
# TODO (task tool_schema): and what to send: what it returns, the kind of gear (one of the kinds the store has, nothing
# TODO (task tool_schema): else) and the date. Both must be given, and no other argument exists. The lesson has a
# TODO (task tool_schema): finished schema of another tool to go by.
CHECK_STOCK = {"type": "function", "function": {"name": "check_stock", "description": "",
                                                "parameters": {"type": "object", "properties": {}}}}

SCHEMAS = [CHECK_STOCK]
FUNCTIONS = {"check_stock": store.check_stock}


def run(name: str, arguments: str) -> str:
    """Run the tool the model asked for, with its arguments (JSON text), and return the result as JSON text."""
    return json.dumps(FUNCTIONS[name](**json.loads(arguments)))

"""Gearlog's tools. The model never runs anything: it reads these descriptions (JSON schemas), and when it wants a tool
it answers with a tool call, a name and arguments as JSON text. Our code runs the function and sends the result back.
"""
import json

import store

# TODO (task tool_schema): describe check_stock for the model: "type": "function", and a "function" with its "name",
# TODO (task tool_schema): a "description" a model can choose by, and "parameters": a JSON schema object whose
# TODO (task tool_schema): "properties" are kind (a string, one of store.KINDS, as an "enum") and date (a string,
# TODO (task tool_schema): YYYY-MM-DD), both "required", with "additionalProperties": False.
CHECK_STOCK = {"type": "function", "function": {"name": "check_stock", "description": "",
                                                "parameters": {"type": "object", "properties": {}}}}

SCHEMAS = [CHECK_STOCK]
FUNCTIONS = {"check_stock": store.check_stock}


def run(name: str, arguments: str) -> str:
    """Run the tool the model asked for, with its arguments (JSON text), and return the result as JSON text."""
    return json.dumps(FUNCTIONS[name](**json.loads(arguments)))

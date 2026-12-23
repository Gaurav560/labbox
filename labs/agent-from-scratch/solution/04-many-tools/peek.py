"""A worked example: what a decorator does, and what Python can tell you about a function.

  python peek.py
"""
import inspect
import typing


def announce(fn):
    """A small decorator: it is handed a function, does something with it, and hands it back."""
    print("announce got the function", fn.__name__)
    return fn


@announce
def road_status(road: str, truck: bool = False) -> str:
    """Is a mountain road
    open today?"""
    return road + " is open"


print("a normal call:", road_status("The Solang road"))
print("docstring:", repr(inspect.getdoc(road_status)))
print("type hints:", typing.get_type_hints(road_status))
for name, parameter in inspect.signature(road_status).parameters.items():
    print("parameter", name, "| no default:", parameter.default is inspect.Parameter.empty)

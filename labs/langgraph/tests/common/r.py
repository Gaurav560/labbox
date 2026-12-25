"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import ast
import contextlib
import dataclasses
import inspect
import json
import linecache
import os
import re
import sys
import threading
import traceback
from types import ModuleType
from typing import get_type_hints


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def failed(task: str, message: str, expected=None, actual=None) -> None:
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
    print("@@RESULT " + json.dumps(result), flush=True)


def _own_frames(error: BaseException | None) -> list[tuple[str, int, str, str]]:
    """The learner's own lines that were running when the error came, the outermost first: (file, line number, the
    line, the function's name). Never a library's: a file name alone is not enough, LangGraph has a main.py too."""
    here = os.path.realpath(os.getcwd()) + os.sep
    while error is not None:
        own = [(path[len(here):], frame.lineno, (frame.line or "")[:120], frame.name)
               for frame in traceback.extract_tb(error.__traceback__) if not frame.filename.startswith("<")
               for path in [os.path.realpath(frame.filename)] if path.startswith(here) and not path.startswith(here + "_checks")]
        if own:
            return own
        error = error.__cause__ or error.__context__
    return []


def _is_a_try(line: str) -> bool:
    """A line that only runs something (print(...), app.invoke(...)), and that the rest of the file does not need.
    `graph = build_graph()` or an import is needed: nobody should be told to remove it."""
    try:
        first = ast.parse(line.strip()).body[0]
    except (SyntaxError, IndexError, ValueError):  # the first line of a longer statement
        return line.strip().startswith("print(")
    if isinstance(first, ast.Assign) and isinstance(first.value, ast.Call):  # state = app.invoke(...)
        return getattr(first.value.func, "attr", "") in ("invoke", "ainvoke", "stream", "batch", "get_state")
    return isinstance(first, ast.Expr)


def _explain(error: BaseException) -> str:
    """What went wrong, in one or two sentences, with the learner's own line and the error's own text."""
    first = str(error).strip().splitlines()[:1]
    what = f"{type(error).__name__}: {first[0]}" if first else type(error).__name__
    if isinstance(error, SyntaxError):  # its own text names the file and the line
        line = (error.text or "").strip()
        return f"Python cannot read your code. {what}" + (f". The line: `{line[:120]}`" if line else "")
    own = _own_frames(error)
    top = [f for f in own if f[3] == "<module>"]
    if top:  # not in a function: the line runs while the file is loaded, and nothing after it (or in the check) can run
        file, number, line, _ = top[-1]
        if isinstance(error, SystemExit):
            what = "It ends the program"
        remove = " If you added it only to try something, you can also remove it." if _is_a_try(line) else ""
        if own[-1][3] == "<module>":
            return f"line {number} of {file} stops the whole file, so the check cannot start: `{line}`. {what}. Fix this line.{remove}"
        inner, at, text, _ = own[-1]  # the mistake is inside a function that this line calls
        return (f"line {at} of {inner} fails while your code is loaded, so the check cannot start: `{text}`. {what}. "
                f"It runs because line {number} of {file} calls it: `{line}`.{remove.replace('added it', 'added line ' + str(number))}")
    if own:
        file, number, line, _ = own[-1]
        return f"your code stopped in {file}, line {number}: `{line}`. {what}"
    return f"the check could not use what your code returned. {what}"


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        failed(name, _explain(e))


def messages(update) -> list:
    """The messages in a node's update, read the way LangGraph's add_messages reads them: message objects, ("user", text)
    pairs, {"role": ..., "content": ...} dicts, or a single one of these without a list."""
    from langgraph.graph.message import add_messages
    value = update.get("messages") if isinstance(update, dict) else None
    return add_messages([], value) if value else []


def text(message) -> str:
    """A message's text, whether its content is a string or a list of parts."""
    content = getattr(message, "content", message)
    if isinstance(content, list):
        content = " ".join(p if isinstance(p, str) else p.get("text", "") for p in content)
    return str(content or "")


def state(function, **values):
    """The state as LangGraph hands it to this node or routing function: a dictionary, or an object when the class in its
    signature is a dataclass or a Pydantic model of the learner's own."""
    try:
        hints = get_type_hints(function if inspect.isfunction(function) else type(function).__call__)
    except Exception:  # noqa: BLE001  no signature that can be read: a dictionary, as LangGraph does
        hints = {}
    cls = next((c for name, c in hints.items() if name != "return"), None)
    return cls(**values) if dataclasses.is_dataclass(cls) or hasattr(cls, "model_fields") else values


def value(state, key: str, default=None):
    """One value of the state, whether it is a dictionary or an object."""
    return state.get(key, default) if isinstance(state, dict) else getattr(state, key, default)


def catches_all(code) -> bool:
    """Is there an except for every error in this function (or in this file, by its name)? It may hide the slip that the
    check is looking at."""
    try:
        text = open(code).read() if isinstance(code, str) else inspect.getsource(code)
    except (OSError, TypeError):
        return False
    return bool(re.search(r"except( Exception| BaseException)?( as \w+)?:", text))


def plain(value):
    """An object of a Pydantic class or a dataclass as a dictionary; everything else as it is."""
    if hasattr(value, "model_dump"):
        return value.model_dump()
    return dataclasses.asdict(value) if dataclasses.is_dataclass(value) and not isinstance(value, type) else value


def way(answer):
    """Where a routing function or the goto of a Command leads: LangGraph takes one name, or a list with one name."""
    return answer[0] if isinstance(answer, (list, tuple)) and len(answer) == 1 else answer


def with_constant(path: str, name: str, number: int):
    """The learner's file once more, with another number for one of its constants: a number written by hand in the code
    does not follow. None when there is no such line, or when the file cannot run a second time: a line that the learner
    added at the bottom to try something may need what is not there now."""
    with open(path) as f:
        source, found = re.subn(rf"^{name}\s*=\s*[\d_]+(?=\s*(#.*)?$)", f"{name} = {number}", f.read(), flags=re.M)
    if found != 1:
        return None
    module = sys.modules[f"with_{name}_{number}"] = ModuleType(f"with_{name}_{number}")
    try:
        exec(compile(source, path, "exec"), module.__dict__)
    except Exception:  # noqa: BLE001
        return None
    return module


def node(name) -> str:
    """How to show the answer of a routing function: LangGraph's END is not the text "END"."""
    from langgraph.graph import END
    if name == "END":
        return "the text 'END' (without quotes, END is the name imported from langgraph.graph)"
    return "END" if name == END else repr(name)


@contextlib.contextmanager
def ends(name: str, seconds: int = 60):
    """Ends an answer that never ends by itself, for example a loop without a way out: the task fails with a message that
    names the learner's line, and the check stops here. So only the last task of a file may use it."""
    def stop():
        here = os.path.realpath(os.getcwd()) + os.sep
        where = ""
        for frame in sys._current_frames().values():
            while frame is not None and not where:
                path = os.path.realpath(frame.f_code.co_filename)
                if os.path.isfile(path) and path.startswith(here) and not path.startswith(here + "_checks"):
                    line = linecache.getline(path, frame.f_lineno).strip()
                    where = f" It was at line {frame.f_lineno} of {path[len(here):]}: `{line[:120]}`."
                frame = frame.f_back
        failed(name, f"your code did not come to an end, and Check stopped it after {seconds} seconds.{where} Is there a loop without a way out?")
        os._exit(0)
    watch = threading.Timer(seconds, stop)
    watch.daemon = True
    watch.start()
    try:
        yield
    finally:
        watch.cancel()

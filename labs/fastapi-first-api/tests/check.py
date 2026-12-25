"""Hidden checks for the FastAPI course (Lostdesk).

Each task loads its chapter's app from a fresh copy of the chapter folder and calls it in-process with FastAPI's
TestClient: no server, no network, and nothing a task does (a POST, a database file) leaks into the next task.
LABBOX_CHAPTER (set by LabBox) limits the run to one chapter. One @@RESULT line per task; never fails as a whole.
"""
import ast
import contextlib
import functools
import importlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor

W = os.environ.get("LABBOX_WORKSPACE", "/check/workspace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
import warnings  # noqa: E402

warnings.filterwarnings("ignore", message="This declarative base already contains")  # each task re-imports its chapter


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = str(expected), str(actual)
    print("@@RESULT " + json.dumps(r), flush=True)


class Fail(Exception):
    def __init__(self, message, expected=None, actual=None):
        super().__init__(message)
        self.message, self.expected, self.actual = message, expected, actual


def inner(error):
    """A stream runs inside a group of tasks, and an error in it comes wrapped in an ExceptionGroup. This gives the error itself."""
    while len(getattr(error, "exceptions", None) or ()) == 1:
        error = error.exceptions[0]
    return error


def own_line(error):
    """Where it happened: the last line of the learner's own files that Python went through."""
    own = [f for f in traceback.extract_tb(error.__traceback__) if _added_path and f.filename.startswith(_added_path)]
    return f" It happened in line {own[-1].lineno} of your {os.path.relpath(own[-1].filename, _added_path)}: {code(own[-1].line)} ." if own else ""


def code(line):
    """A line of the learner's file without the comment behind it."""
    return re.sub(r"\s{2,}#.*$", "", line or "").strip()


class Crash(Fail):
    """The learner's code raised an exception while it answered a request. A real client would get a 500."""

    def __init__(self, what, error, hint=""):
        error = self.error = inner(error)
        where = own_line(error)
        line = (str(error).splitlines() or [""])[0][:220]
        if type(error).__name__ == "ResponseValidationError":  # its own first line only counts the problems
            first = (error.errors() or [{}])[0]
            line = ("the function gave back None (is a return missing?)" if "input" in first and first["input"] is None and len(first.get("loc", ())) == 1 else
                    "the function gave an HTTPException back with return, where raise is needed" if type(first.get("input")).__name__ == "HTTPException" else
                    f"{first.get('msg')}, at {show(list(first.get('loc', ())))}") + ", and that does not fit its response model"
        elif type(error).__name__ == "ValidationError" and hasattr(error, "errors"):  # the same: its first line only counts
            first = (error.errors() or [{}])[0]
            line += f", the first at {'.'.join(map(str, first.get('loc', ())))}: {first.get('msg')}"
        super().__init__(f"{what} crashed your code with {type(error).__name__}: {line.rstrip('.')}. A client would get 500 Internal Server "
                         f"Error.{where}{hint or ('' if where else ' The Output tab shows the line.')}", "an answer", "500 Internal Server Error")


def stopped(error, folder, root):
    """The sentence for a file that stops with an error while Python loads it: the line, its text, and what Python says."""
    says = f"{type(error).__name__}: {error}".strip().splitlines()[0]
    says = says.split(". If you are using a return type")[0]  # FastAPI adds a second hint there, which leads a beginner away
    says = (says if len(says) <= 300 else says[:300].rsplit(" ", 1)[0] + " (and more)").rstrip(".: ")
    hint = (" Depends takes the function itself, without brackets after its name." if "is not a callable object" in says
            or "required positional argument" in says and "Depends(" in (traceback.extract_tb(error.__traceback__)[-1].line or "") else
            " dependencies takes a list: put square brackets around the Depends." if "'Depends' object is not iterable" in says else
            " OAuth2PasswordRequestForm needs Depends() beside it, inside Annotated." if "OAuth2PasswordRequestForm" in says else
            " One dot means the folder of this file, and two dots mean the folder above it." if "No module named 'app.routers." in says else
            " It is a file of the same package, and those are imported with dots: two dots mean the folder above this one, as in items.py."
            if re.search(r"No module named '(database|models)'", says) else
            " There is no app in this file: its routes stand on the router, as in items.py." if "name 'app' is not defined" in says else
            " The new file has to be imported here, next to items." if "name 'reports' is not defined" in says else
            " Two files import each other, so each one waits for the other. A file with a router needs nothing from main.py." if "circular import" in says else
            " It needs a variable called router, as items.py has one." if re.search(r"module '[\w.]+' has no attribute 'router'", says) else
            " Does the router have its prefix, as in items.py?" if "Prefix and path cannot be both empty" in says else
            " tags takes a list: put square brackets around the tag." if "'str' object has no attribute 'copy'" in says else
            " lifespan takes the function itself, without brackets behind its name." if "lifespan() missing" in says else
            " The name of an API is its title." if "FastAPI.__init__() got an unexpected keyword argument 'name'" in says else
            " include_router wants the router, and this is the file it stands in: write .router behind the name." if "_contains_router" in says else
            " The function ran while the file was loading, because brackets stand behind its name. Depends takes the function itself, without brackets."
            if type(error).__name__ == "HTTPException" else
            " A session comes from get_session: give the parameter the type SessionDep, as in list_items." if "session.Session'>" in says else
            " Inside Annotated, the type comes first, and the note behind it: Annotated[int, Query(...)]." if re.search(r"Annotated\[(Query|Path|Header|Depends|Body)\(", says) else
            " In the decorator, the status has the name status_code." if re.search(r"FastAPI\.\w+\(\) got an unexpected keyword argument 'status'", says) else
            " The rules are called ge, gt, le and lt for a number, and min_length, max_length and pattern for a text."
            if re.search(r"\b(Query|Path|Field)\(\) got an unexpected keyword argument", says) else
            f" Does your class {re.search(r"schema for <class '[^']*?(\w+)'>", says)[1]} have (BaseModel) behind its name?" if re.search(r"schema for <class '[^']*?\w+'>", says) else
            " This type belongs to a function with yield, and FastAPI sends one event for every yield. Is there a return in the place of the yield?"
            if "Iterable[" in says and "ServerSentEvent" in says else
            " A list of a model is written with the word list in front of the square brackets." if "for response field" in says and "check that [" in says else
            " A list of a model is written with square brackets: list[...]." if "'ModelMetaclass' object is not iterable" in says else
            " The type of an answer has to be a model, or a list of one. Does your class have (BaseModel) behind its name?" if "for response field" in says else
            " A value from the path needs a simple type, like int or str. A model describes the answer: it stands behind the arrow." if "Path params must be" in says else
            " A field of a model is written with a colon: its name, a colon, and its type." if "non-annotated attribute" in says else
            " password_hash is a tool with methods. try_hash.py shows the one that makes a hash." if "'PasswordHash' object is not callable" in says else
            " FastAPI makes a member of the Enum out of the text before it calls your function. When you call it yourself, hand it a member, "
            "like Line.red." if "'str' object has no attribute 'value'" in says else
            " A class stands there, not an object made from it. Is a pair of brackets missing, as in settings = Settings()?"
            if isinstance(error, AttributeError) and re.fullmatch(r"\w+", str(error)) else "")
    if type(error).__name__ == "ValidationError" and hasattr(error, "errors"):  # its first line only counts the problems
        first = error.errors()[0]
        says += f", the first at {'.'.join(map(str, first.get('loc', ())))}: {first.get('msg')}"
    if isinstance(error, SyntaxError) and (error.filename or "").startswith(root):
        name = os.path.relpath(error.filename, root)
        dots = (" A version like 1.0.0 is a text, not a number: it needs quotes around it." if re.search(r"version\s*=\s*\d+\.\d+\.", error.text or "") else
                " A parameter above it has a default, so this one needs a default too: an equals sign and a value, behind the whole type."
                if "without a default follows" in error.msg or "non-default argument follows" in error.msg else "")
        return (f"Python cannot read line {error.lineno} of your {folder}/{name}: {(error.text or '').strip()} . It says: "
                f"{type(error).__name__}: {error.msg.rstrip('.')}{'' if error.msg.endswith('?') else '.'}{dots} Look at this line and at the one above it.")
    own = [f for f in traceback.extract_tb(error.__traceback__) if f.filename.startswith(root) and f.name == "<module>"]
    if not own:
        return f"{folder}/ could not be loaded. Python says: {says}.{hint} Run the file in the terminal to see the line."
    name = os.path.relpath(own[-1].filename, root)
    missing = re.match(r"NameError: name '(\w+)' is not defined", says)
    if missing:
        with open(own[-1].filename, encoding="utf-8") as f:
            later = [n for n, line in enumerate(f, 1) if n > own[-1].lineno and re.match(rf"(class|def|async def)\s+{missing[1]}\b|{missing[1]}\s*[:=]", line)]
        if later:
            return (f"line {own[-1].lineno} of your {folder}/{name} uses {missing[1]}, and {missing[1]} comes only in line {later[0]}. Python reads the file "
                    f"from top to bottom, so it stops here: {says}. Move {missing[1]} above this line.")
        if name != "main.py" and hasattr(sys.modules.get("main"), missing[1]):
            return f"line {own[-1].lineno} of your {folder}/{name} stops the file: {code(own[-1].line)} . Python says: {says}.{_not_imported(missing[1])}"
    return (f"line {own[-1].lineno} of your {folder}/{name} stops the file: {code(own[-1].line)} . Python says: {says}.{hint} Fix this line; "
            "or, if it only tries something out, remove it.")


def _not_imported(name):
    """For a name that main.py has, and that a file beside it uses without an import."""
    return f" Every file has its own imports, and this one does not know {name} yet. " + (
        'It stands in main.py: add it to the line "from main import ..." at the top.'
        if name in ("CurrentUser", "STAFF", "FOUND", "app", "get_current_user", "require_supervisor", "oauth2_scheme", "authenticate") else
        f"The first lines of main.py show where {name} comes from.")


def undo_tries(mod):
    """Learners try their functions with a line at the bottom of the file. Such a line may have logged or claimed something already.

    The checks start from the shelf as the file writes it: this puts FOUND and the like back, and empties the tables of the database."""
    with open(mod.__file__, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) else node.target if isinstance(node, ast.AnnAssign) else None
        name = getattr(target, "id", "")
        now = getattr(mod, name, None)
        if name not in ("FOUND", "REPORTS", "CLAIMS", "EVENTS") or not isinstance(now, (dict, list)) or node.value is None:
            continue
        first = eval(compile(ast.Expression(node.value), mod.__file__, "eval"), vars(mod))
        if now != first and type(now) is type(first):
            now.clear()
            now.update(first) if isinstance(now, dict) else now.extend(first)
    engine = getattr(mod, "engine", None) or getattr(sys.modules.get("app.database"), "engine", None)
    if engine is not None and os.path.exists("lostdesk.db"):
        from sqlalchemy import inspect
        from sqlmodel import SQLModel
        there = inspect(engine).get_table_names()
        with engine.begin() as connection:
            for table in reversed(SQLModel.metadata.sorted_tables):
                if table.name in there:
                    connection.execute(table.delete())


_added_path = None


def load(folder, module="main"):
    """Copies the chapter folder to a temporary place, changes into it and imports `module` from it, fresh."""
    global _added_path
    src = os.path.join(W, folder)
    if not os.path.isdir(src):
        raise Fail(f"{folder}/ is missing from your workspace.")
    dst = os.path.join(tempfile.mkdtemp(prefix="lostdesk-"), folder)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.db", ".pytest_cache", ".env"))
    os.chdir(dst)
    for name in list(sys.modules):
        if name in ("main", "app", "tests", "conftest", "settings", "signin") or name.startswith(("app.", "tests.", "test_")):
            del sys.modules[name]
    if _added_path in sys.path:
        sys.path.remove(_added_path)
    sys.path.insert(0, dst)
    _added_path = dst
    try:  # SQLModel keeps every table in one shared registry; a fresh import of a chapter must start from an empty one
        from sqlmodel import SQLModel
        SQLModel.metadata.clear()
    except ImportError:
        pass
    try:
        mod = importlib.import_module(module)
        undo_tries(mod)
        return mod
    except (Exception, SystemExit) as e:  # a syntax error, a missing import, a line at the bottom that tries something and fails, ...
        traceback.print_exc()
        raise Fail(stopped(e, folder, dst))


def _what_it_means(error, method=""):
    """One more sentence for errors whose own words say little to a beginner."""
    text = str(error)
    if type(error) is NameError and "your main.py" not in own_line(error) and hasattr(sys.modules.get("main"), str(error.name)):
        return _not_imported(error.name)
    if "get_current_user() missing" in text:
        return " You do not call this function yourself. FastAPI does it, when the route asks for the user among its parameters, as GET /me does."
    if "'coroutine' object" in text and "is not callable" not in text:
        return " A coroutine is a call of an async def function that nobody waited for. Put await in front of the call."
    if type(error) is KeyError and error.args and isinstance(error.args[0], int):
        return f" There is no {error.args[0]} in that dictionary. Look first, and answer 404 when it is not there."
    if isinstance(error, AttributeError) and re.fullmatch(r"\w+", text) and ".where(" in own_line(error):
        return " Only a table has columns, and only the class with table=True is a table."
    if isinstance(error, AttributeError) and re.fullmatch(r"\w+", text):
        return " You asked the class for it, and not an object made from the class. Use the name of your parameter, not the name of its type."
    if "NOT NULL constraint failed" in text and method == "PATCH":
        return " It means that None was copied into a field that was not sent. Copy only the fields that the client sent, as in chapter 9."
    if "is not mapped" in text and method == "PATCH":
        return " Only a class with table=True is a table. Save the row that you found, not the input."
    if "Operator 'contains' is not supported" in text:
        return " The word in does not work on a column of a table. A column has the method contains for this."
    if "operators can be used with None/True/False" in text:
        return " A filter that was not given is None. Ask first whether it was given, and add the where only then."
    if "no such table" in text:
        return " Nobody created the tables of the database. That happens at start-up: the app needs lifespan=lifespan among its arguments."
    if re.search(r"'bytes' object has no attribute '(filename|content_type|read)'", text):
        return " The type bytes gives you only the content of the file. With the type UploadFile, you also get its name and its type."
    if re.search(r"'NoneType' object has no attribute '(offset|limit)'", text):
        return " paginate gave nothing back. Does it end with a return?"
    if type(error).__name__ == "OperationalError" and re.search(r"syntax error|unrecognized token", text):
        return (" A value from the request stands inside the text of your SQL, and its apostrophe ended that text too early. Through the same hole, a stranger can send SQL "
                "of their own. Hand the value over apart: compare it with the column of the table.")
    if "UNIQUE constraint failed: item.id" in text:
        return " Two rows cannot have one id. The database chooses the id: leave it out when you make the row."
    if "Boolean value of this clause is not defined" in text:
        return " Python's words and, or and not do not work between two conditions of a query. Two where calls, one after the other, mean and."
    if "where() got an unexpected keyword argument" in text:
        return ' where takes a comparison with two equals signs, and the column stands behind the name of its class, as in Report.line == "red".'
    if "vars() argument must have __dict__ attribute" in text:
        return " FastAPI cannot make JSON of what the function gave back. Is it a query that nobody sent? session.exec(...) sends a query, and .first() takes one row out."
    if hasattr(error, "errors") and callable(error.errors) and isinstance((error.errors() or [{}])[0].get("input"), type):
        return " A class stands there, and not an object made from it: use the name of your parameter, not the name of its type."
    if "'NoneType' object has no attribute" in text:
        return " Your code looked for something, found nothing, and went on with None. Look for None first, and answer 404."
    if "'NoneType' object is not subscriptable" in text:
        return " Your code asked for something, got None, and went on with it. Look for None first, and refuse the request there."
    if "InstrumentedAttribute" in text and "has an attribute" in text:
        return " A column of a table is not a Python text, so the methods of texts do not work on it. A column has its own, like contains."
    if re.search(r"'dict' object has no attribute '(remove|delete|discard|append|add)'", text):
        return (" A dictionary has no such method. del takes a key out of it, with the name of the dictionary and the key in square brackets." if "app" not in text and "add" not in text else
                " A dictionary has no such method. A new entry gets its key: the name of the dictionary, the key in square brackets, an equals sign, and the value.")
    if isinstance(error, AttributeError) and "'dict' object has no attribute" in text:
        return " It is a dictionary: its values are read with square brackets and the name in quotes, and not with a dot."
    if "hash must be str or bytes" in text:
        return " The hash is one text. In the entry of a staff member, it stands under hashed_password."
    if type(error).__name__ == "UnknownHashError":
        return " The method verify takes the password first, and then the hash."
    if "is not persistent within this Session" in text:
        return " It means that the row was never saved: session.add and session.commit come before session.refresh, each with its brackets."
    if "No inspection system is available" in text:
        return " session.get takes the class of a table first, and then the id."
    if "is not mapped" in text:
        return " Only a class with table=True is a table. Make a row of the input first, with model_validate."
    if "only accepts Python date objects" in text:
        return " date.today() makes such a date: with its brackets, and without str(...) around it."
    if isinstance(error, FileNotFoundError):
        return " A folder has to be there before a file can be written into it: mkdir(exist_ok=True) makes it."
    if "unhashable type" in text:
        return (" Curly braces without a colon make a set, and a set keeps only simple values, like texts and numbers: no dictionaries, no lists.")
    if "'dict_values' object is not subscriptable" in text:
        return " .values() gives no list, and only a list can be cut. list(...) around it makes one."
    if "slice indices must be integers" in text:
        return " A number in the square brackets is a text, or has a decimal point. When its parameter has the type int, FastAPI makes a whole number of it."
    if re.search(r"Unable to apply constraint 'm(in|ax)_length'", text):
        return " min_length and max_length count the characters of a text. The rules for a number are ge and le."
    if re.search(r"Unable to apply constraint '[gl][et]'", text):
        return " ge and le are the rules for a number. The rules for the length of a text are min_length and max_length."
    if "object of type 'NoneType' has no len()" in text:
        return " A parameter that was not sent is None, and None has no length."
    if isinstance(error, re.error):
        return " The module re reads some characters as orders, like + and ( and ? . With re.escape(...) around the text, it takes them as they are."
    if "'int' object is not subscriptable" in text:
        return " Your code treated a number like a dictionary. A for over a dictionary itself gives its keys, and in FOUND these are numbers: .values() gives the entries."
    if isinstance(error, UnboundLocalError) and re.search(r"local variable '[A-Z_]+'", text):
        return " An equals sign inside a function makes a new name there, and it hides the one at the top of the file. .append(...) changes the list itself."
    if "missing 1 required positional argument: 'self'" in text:
        return " You asked the class for it, and not an object made from the class. Use the name of your parameter, not the name of its type."
    if "builtin_function_or_method" in text or re.search(r"'(method|function)' object is not (a mapping|iterable|subscriptable)", text):
        return " A function stands there without its brackets, so nobody called it. The brackets behind the name call it, as in len(...)."
    if re.search(r"'<' not supported between instances of '(str|set|list|tuple)' and 'int'", text) and not own_line(error):
        return " Is there something else than a number behind status_code? It takes a plain number, like 201, without quotes and without brackets."
    if "name 'perf_counter' is not defined" in text:
        return " It belongs to the module time, so it is called time.perf_counter()."
    if "is not callable" in text and "coroutine" not in text and "dict" in text:
        return " A plain dictionary stands where FastAPI needs a response or a function."
    return ""


def client_for(mod):
    from fastapi.testclient import TestClient

    class Client(TestClient):
        def request(self, method, url, **kwargs):
            try:
                r = super().request(method, url, **kwargs)
            except Exception as e:
                traceback.print_exc()
                raise Crash(f"{method} {url}", e, _what_it_means(inner(e), method))
            r.form = {**(kwargs.get("data") or {}), **(kwargs.get("files") or {})}  # what a form carried: expect() asks for it
            r.app = mod.app  # its routes explain a 404
            return r

    if not hasattr(mod, "app"):
        raise Fail("there is no app in the file. Keep the line app = FastAPI().")
    client = Client(mod.app)
    try:
        client.__enter__()  # runs the app's lifespan (chapter 12 on: the database tables are created there)
    except Exception as e:
        e = inner(e)
        if "object is not callable" not in str(e):
            raise
        raise Fail(f"your app does not start: {type(e).__name__}: {e}. At the start, FastAPI calls the function behind lifespan=. Write the name of the function there, "
                   "without quotes and without brackets.", "lifespan=lifespan", "something else behind lifespan=")
    return client


def has_route(r):
    """True when a route of the learner's app took this request. A 404 then comes from their function, and not from FastAPI."""
    from starlette.routing import Match
    try:
        scope = {"type": "http", "method": r.request.method, "path": r.request.url.path, "root_path": "", "headers": []}
        return any(route.matches(scope)[0] is Match.FULL for route in r.app.router.routes)
    except Exception:
        return False


def _its_paths(r):
    """The paths that the app does answer, as one sentence: a slip in a path shows at once."""
    try:
        paths = [f"{m.upper()} {p}" for p, ms in r.app.openapi()["paths"].items() for m in ms]
    except Exception:
        return ""
    slash = " Every path starts with a slash." if any(not p.split(" ")[1].startswith("/") for p in paths) else ""
    return f" Your app has {', '.join(paths)}.{slash}" if 0 < len(paths) <= 12 else " Your app has no route at all." if not paths else ""


def body(r):
    try:
        return r.json()
    except ValueError:
        return r.text


def show(v):
    return json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v


def kind(v):
    """What a JSON value is, in the words of the lessons."""
    return ("null" if v is None else "true or false" if isinstance(v, bool) else "a number" if isinstance(v, (int, float)) else
            "a text" if isinstance(v, str) else "a list" if isinstance(v, list) else "an object")


def _place(path):
    """("items", 0, "title") is the title of the first entry of the items: in words."""
    words = ""
    for step in path:
        part = f'"{step}"' if isinstance(step, str) else f"entry {step + 1}"
        words = part if not words else f"{part} {'in' if isinstance(step, str) else 'of'} {words}"
    return words or "the answer"


def enough(want, got):
    """The part of an answer that a task asks for: more keys than that are welcome. With a key missing it is the answer itself, so that differs() can
    name both."""
    return {k: got[k] for k in want} if isinstance(got, dict) and all(k in got for k in want) else got


def differs(want, got, path=()):
    """The first place where an answer is not what it should be, as one sentence. Empty when nothing differs."""
    def says(text):
        text = f"{_place(path)} {text}"
        return text[0].upper() + text[1:] + "."

    def small(v):
        text = json.dumps(v, ensure_ascii=False)
        return f", {text}" if len(text) <= 60 and v is not None else ""

    if want == got:
        return ""
    if got is None and not path:
        return "The answer is null. Does the function give something back, with return?"
    if isinstance(got, dict) and want in got.values():
        return says(f'has one layer too many: what is asked for stands inside "{next(k for k in got if got[k] == want)}". Give it back by itself')
    if isinstance(want, dict) and isinstance(got, dict):
        missing, more = [k for k in want if k not in got], [k for k in got if k not in want]
        if missing and more:
            return says(f'has the key "{more[0]}" where "{missing[0]}" should be')
        if missing:
            return says(f'has no "{missing[0]}"')
        if more:
            return says(f'has a "{more[0]}" in it that nobody asked for')
        key = next(k for k in want if want[k] != got[k])
        return differs(want[key], got[key], (*path, key))
    if isinstance(want, list) and isinstance(got, list):
        if len(got) == 1 and got[0] == want:
            return says("is a list inside a list. Take one pair of square brackets away")
        if len(want) != len(got):
            first = ". It is the first one: does the return stand inside a loop? There it ends the function after one round" if got == want[:1] else ""
            return says(f"has {len(got)} {'entry' if len(got) == 1 else 'entries'}, and it should have {len(want)}{first}")
        if sorted(map(show, want)) == sorted(map(show, got)):
            return says("has the right entries, but in another order")
        i = next(i for i, (a, b) in enumerate(zip(want, got)) if a != b)
        return differs(want[i], got[i], (*path, i))
    if kind(want) != kind(got):
        return says(f"should be {kind(want)}{small(want)}, and yours is {kind(got)}{small(got)}")
    more = ""
    if isinstance(want, str):
        more = " Capitals count." if want.lower() == got.lower() else " Look at the spaces." if want.split() == got.split() else ""
    return says(f"should be {json.dumps(want, ensure_ascii=False)}, and yours is {json.dumps(got, ensure_ascii=False)}") + more


def which(want, got):
    """Which items are missing in a list, and which ones should not be there, by number and title."""
    got = got.get("items") if isinstance(got, dict) else got
    if not isinstance(got, list) or not all(isinstance(i, dict) and "id" in i for i in got):
        return ""

    def names(items):
        return ", ".join(f"{i.get('id')} ({i.get('title')})" for i in items[:5]) + (" and more" if len(items) > 5 else "")
    ids, wanted = [i["id"] for i in got], [i["id"] for i in want]
    missing, more = [i for i in want if i["id"] not in ids], [i for i in got if i["id"] not in wanted]
    return (f" Missing: {names(missing)}." if missing else "") + (f" Not wanted: {names(more)}." if more else "")


def not_asked(r):
    """FastAPI ignores a query parameter that the route does not declare, without a word. This says it."""
    route = the_route(r)
    if not route:
        return ""
    known = {p["name"]: p["in"] for p in route.get("parameters", [])}
    sent = list(dict.fromkeys(r.request.url.params))
    lost, misplaced = [n for n in sent if n not in known], [n for n in sent if known.get(n) == "path"]
    return (f" Your route has no parameter {' and no '.join(lost)}, and FastAPI ignores what a route does not declare." if lost else
            f" {misplaced[0]} is marked with Path, and it does not stand in the path. The mark for a value behind the ? is Query." if misplaced else "")


def the_route(r):
    """What /openapi.json says about the route that took this request."""
    try:
        method, path = r.request.method.lower(), r.request.url.path
        return next(ops[method] for p, ops in r.app.openapi()["paths"].items() if method in ops and re.fullmatch(re.sub(r"\{[^}]*\}", "[^/]+", p), path))
    except Exception:
        return {}


def no_body(r):
    """A route that reads no body ignores the JSON that was sent."""
    route = the_route(r)
    return (" Your route reads no body: a parameter of a simple type, like str, comes from the address, behind a ?. Give the route one parameter whose type is the model."
            if route and "requestBody" not in route else "")


def text_id(r):
    """An id that is read as a text is never found among numbers."""
    for p in the_route(r).get("parameters", []):
        if p["in"] == "path" and p["name"].endswith("id") and p.get("schema", {}).get("type", "integer") != "integer":
            return f" In your function, {p['name']} is a text, and the ids are numbers: give it the type int."
    return ""


def given_back(r):
    """An HTTPException that was given back with return is data for FastAPI: 200."""
    b = body(r)
    return (" The answer is the HTTPException itself, as data: the function gave it back with return. An error has to be raised, with raise."
            if r.status_code == 200 and isinstance(b, dict) and {"status_code", "detail"} <= set(b) else "")


def two_routes():
    """Two routes for one path and method: FastAPI takes the first, so a new one below the starter's is never asked."""
    app = next((a for a in (getattr(sys.modules.get(m), "app", None) for m in ("main", "app.main")) if hasattr(a, "router")), None)
    seen = set()
    for route in getattr(getattr(app, "router", None), "routes", None) or ():
        for method in sorted(getattr(route, "methods", None) or ()):
            key = method, re.sub(r"\{[^}]*\}", "{}", str(getattr(route, "path", "")))
            if key in seen:
                return f" By the way, two of your routes answer {method} {route.path}: FastAPI takes the one that comes first in the file, and never asks the other."
            seen.add(key)
    return ""


def expect(r, status, what):
    """Fails unless the response has this status code (or one of them)."""
    ok = status if isinstance(status, tuple) else (status,)
    if r.status_code not in ok:
        hint = ""
        b = body(r)
        if r.status_code == 404 and 404 not in ok and isinstance(b, dict) and b.get("detail") == "Not Found":
            hint = (" A function of yours ran for this path, and raised the 404." if has_route(r) else
                    f" That is FastAPI's own 404: no route matches this path and method yet.{_its_paths(r)}")
        elif r.status_code == 404 and 404 not in ok:
            hint = text_id(r)
        elif isinstance(b, int) and b in ok:
            hint = f" The body is the number {b}. In FastAPI, what stands behind the return is data. The status stands in the decorator, as status_code."
        elif given_back(r):
            hint = given_back(r)
        elif r.status_code == 200 and min(ok) >= 400 and isinstance(b, dict) and b and set(b) <= {"detail", "error", "message"}:
            hint = " The words say that something is wrong, and the status says that all is well. An error is raised, with its status: raise HTTPException(...)."
        elif isinstance(b, list) and b and b[-1] in ok:
            hint = (f" The body is a list with the number {b[-1]} at its end. In FastAPI, a number behind the return is one more piece of data. " +
                    ("The status stands in the decorator, as status_code." if b[-1] < 400 else "An error is raised: raise HTTPException(status_code=..., detail=...)."))
        elif r.status_code == 405:
            hint = f" 405 means the path exists, but not for this method.{_its_paths(r)}"
        elif r.status_code == 422 and 422 not in ok:
            detail = b.get("detail") if isinstance(b, dict) else b
            first = detail[0] if isinstance(detail, list) and detail and isinstance(detail[0], dict) else {}
            if first:
                more = f" (and {len(detail) - 1} more)" if len(detail) > 1 else ""
                hint = f" 422 means FastAPI refused the input: {first.get('msg')}, at {show(first.get('loc'))}{more}."
            else:  # FastAPI's own 422 has a list of problems: these words come from the learner's code
                hint = f" It is your own code that sends this 422, with the words: {show(detail)}."
            if first.get("type") == "missing" and first.get("loc", [""])[0] == "body" and r.request.method in ("GET", "DELETE"):
                hint += (" It looked into the body of the request, because a parameter whose type is a model comes from there. If a dependency should give "
                         "the value, its type needs Depends(...), inside Annotated.")
            form = getattr(r, "form", {})
            if first.get("type") == "missing" and first.get("loc", [""])[0] == "body" and len(first["loc"]) > 1 and not form and r.request.method in ("POST", "PUT", "PATCH"):
                hint += f" The body that was sent has no {first['loc'][-1]}, and your model asks for it. Is it the right model, and are the names right?"
            if first.get("loc", [""])[0] == "body" and isinstance(form.get(first["loc"][-1]), tuple) and first.get("type") != "missing":
                hint += " An uploaded file has the type UploadFile."
            if first.get("type") == "missing" and first.get("loc", [""])[0] == "body" and form and first["loc"][-1] not in form:
                hint += f" The form that was sent has {' and '.join(form)}: the parameter needs the name of the field."
            if first.get("type") == "missing" and first.get("loc", [""])[0] == "header":
                hint += f" This request came without the header {first['loc'][-1]}: a default makes the parameter optional."
            if first.get("type") == "missing" and first.get("loc", [""])[0] == "query":
                name = first["loc"][-1]
                in_path = "a value from the path needs the same name in the function as in the curly braces."
                hint += f" It looked for {name} after the ?."
                hint += (f" A query parameter needs a default to be optional; {in_path}" if r.request.method in ("GET", "DELETE") else
                         f" An uploaded file comes in the body, and FastAPI takes it from there when the parameter {name} has the type UploadFile."
                         if isinstance(form.get(name), tuple) else
                         " A field of a form comes in the body, and FastAPI takes it from there when Form() stands in its type, as in "
                         "Annotated[str, Form()]." if name in form else
                         f" The form that was sent has no field with this name, and {in_path}" if form else
                         f" FastAPI takes a parameter from a JSON body when its type is a Pydantic model; {in_path}")
        raise Fail(f"{what} gave status {r.status_code}, but it should be {' or '.join(map(str, ok))}.{hint}",
                   " or ".join(map(str, ok)), f"{r.status_code} {show(body(r))}")


def run(task, fn):
    try:
        message = fn()
        report(task, True, message)
    except Fail as f:
        report(task, False, "Not yet: " + f.message + two_routes(), f.expected, f.actual)
    except Exception as e:
        traceback.print_exc()
        e = inner(e)
        where = own_line(e)
        gone = re.fullmatch(r"module '[\w.]+' has no attribute '(\w+)'", str(e))
        if not where and os.path.dirname(os.path.abspath(traceback.extract_tb(e.__traceback__)[-1].filename)) == HERE:  # not the learner's code
            report(task, False, f"Not yet: {gone[1]} is missing in your file. Keep the names that the starter file gives: the check looks for them." if gone else
                   "Not yet: an answer of your API has another shape than the lesson shows, so the check could not read it. It may be a list or null where an "
                   f"object is asked for. Send the same request with curl, and compare. (Python said: {type(e).__name__}: {str(e).rstrip('.')})")
            return
        report(task, False, f"Not yet: your code crashed with {type(e).__name__}: {str(e).rstrip('.')}."
                            f"{where}{_what_it_means(e) or ('' if where else ' The Output tab shows the line.')}")


# ---------------------------------------------------------------- Part 1: first steps

def ch1_menu():
    mod = load("01-first-api")
    c = client_for(mod)
    want = {"items": list(mod.FOUND.values())}
    try:
        r = c.get("/items")
    except Crash as crash:
        says, crashed = str(crash.error), (show(want), "500 Internal Server Error")
        if "unhashable type: 'list'" in says:
            raise Fail('GET /items crashed: Python read your answer as a set, and a set cannot hold a list. Between a key and its value stands a '
                       'colon, {"items": ...}, and not a comma.', *crashed)
        if "unhashable type" in says:
            raise Fail("GET /items crashed: curly braces around the items make a set, and a set cannot hold dictionaries. A list has square brackets, "
                       "or list(...) around FOUND.values().", *crashed)
        if isinstance(crash.error, KeyError):
            raise Fail(f"GET /items crashed: your function asked FOUND for the number {says}, and FOUND has none. Do not count the numbers yourself: "
                       "FOUND.values() gives every item that is there.", *crashed)
        if isinstance(crash.error, (ValueError, TypeError)):  # FOUND.values() without list(...)
            raise Fail("GET /items crashed: FastAPI could not turn your answer into JSON. FOUND.values() on its own is not a list "
                       "yet: put list(...) around it, as the worked example does with LINES.keys().", *crashed)
        raise
    expect(r, 200, "GET /items")
    got = body(r)
    if isinstance(got, list):
        raise Fail('GET /items gave back the list itself. Wrap it in a dictionary under the key "items".', show(want), show(got))
    if isinstance(got, str) and got.lstrip().startswith("{"):
        raise Fail("GET /items gave back one long text that only looks like JSON. Give back the dictionary itself: FastAPI turns it into JSON, so "
                   "json.dumps or str are not needed.", show(want), json.dumps(got))
    if got == {str(k): v for k, v in mod.FOUND.items()}:
        raise Fail('GET /items gave back the dictionary FOUND itself. It should be a dictionary with the one key "items", and behind it the list of '
                   "the items: FOUND.values() gives them.", show(want), show(got))
    if not isinstance(got, dict) or "items" not in got:
        raise Fail(f'GET /items should give back a dictionary with the key "items". {differs(want, got)}', show(want), show(got))
    if isinstance(got["items"], dict):
        raise Fail('under "items" there is a dictionary of ids. It should be a list of the items: FOUND.values() gives them.',
                   show(want), show(got))
    if got["items"] != want["items"]:  # more keys, like a total, are welcome
        raise Fail(f'under "items" should be every item in FOUND, in id order. {differs(want, enough(want, got))}', show(want), show(got))
    mod.FOUND[3]["title"] = "silver phone, cracked"
    if body(c.get("/items")).get("items") != want["items"]:
        raise Fail("we changed the title of item 3 in FOUND, and GET /items still gave the old one. Take the items from FOUND, with FOUND.values(), "
                   "and do not write them down a second time.", "silver phone, cracked", "silver phone")
    return "Your first route: a function, a decorator, and FastAPI turned the dict into JSON for you."


def ch1_price():
    mod = load("01-first-api")
    c = client_for(mod)
    r = c.get("/items/3")
    if r.status_code == 404 and has_route(r):  # the function ran, and did not find item 3
        gave = ("200", f"404 {show(body(r))}")
        if c.get("/items/1").status_code == 200:
            raise Fail("GET /items/1 works, but GET /items/3 gave 404, although item 3 exists: your function gave up before it had looked at every item. "
                       "In a loop, the 404 stands behind the loop, and not inside it.", *gave)
        try:
            is_int = c.get("/items/umbrella").status_code == 422
        except Crash:
            is_int = False
        raise Fail("GET /items/3 gave 404 although item 3 exists. " + (
            "The id does arrive as a number, so look at your condition: the 404 is for an id that is not in FOUND." if is_int else
            "Without item_id: int, the id arrives as the text \"3\", and FOUND's keys are numbers."), *gave)
    if r.status_code == 404 and c.get("/items/item_id").status_code != 404:
        raise Fail("GET /items/3 gave 404: your route answers only at the address /items/item_id, letter by letter. The changing part of a path stands in "
                   "curly braces, as {number} does in the example.", "200", f"404 {show(body(r))}")
    if r.status_code == 422 and '"query"' in r.text:
        raise Fail("GET /items/3 gave 422: FastAPI looked for your parameter after a ?, because no name in curly braces matches "
                   "it. The name in the path, {item_id}, and the parameter, item_id, must be the same.", "200", f"422 {show(body(r))}")
    expect(r, 200, "GET /items/3")
    if body(r) != mod.FOUND[3]:
        raise Fail(f"GET /items/3 should give back item 3 itself. {differs(mod.FOUND[3], body(r))}", show(mod.FOUND[3]), show(body(r)))
    mod.FOUND[50] = {"id": 50, "title": "red scarf", "station": "Airport"}
    for n, item in mod.FOUND.items():  # not only the item of the example
        r = c.get(f"/items/{n}")
        if r.status_code != 200 or body(r) != item:
            what = "we put item 50 into FOUND, and GET /items/50 did not find it." if n == 50 else f"GET /items/3 works, but GET /items/{n} does not give back item {n}."
            raise Fail(f"{what} Ask FOUND itself, every time: is this id among its keys? A number that is written into the code is wrong with the next item.",
                       f"200 {show(item)}", f"{r.status_code} {show(body(r))}")
    for n in (99, 5, 0):
        try:
            r = c.get(f"/items/{n}")
        except Crash as crash:
            if not isinstance(crash.error, KeyError):
                raise
            raise Crash(f"GET /items/{n}", crash.error, " Look first whether the id is in FOUND, and raise HTTPException with status_code 404 "
                        "when it is not." if n == 99 else f" GET /items/99 does give 404. But {n} is not in FOUND either: ask FOUND itself whether it has this id.")
        got = body(r)
        if n == 0 and r.status_code == 422:
            continue  # a rule on the parameter, like Path(ge=1), refuses it before the function runs
        if r.status_code == 200 and not isinstance(got, list) and not (isinstance(got, dict) and "status_code" in got):
            raise Fail(f"GET /items/{n} gave status 200, for an item that does not exist. " + (
                "Raise HTTPException(status_code=404)." if n == 99 else "GET /items/99 does give 404. Ask FOUND itself whether it has this id."),
                "404", f"200 {show(got)}")
        expect(r, 404, f"GET /items/{n}")
        if not isinstance(got, dict) or "detail" not in got:
            raise Fail(f'GET /items/{n} gave 404, and that is right, but the body has no "detail". HTTPException writes your message there, when you give it '
                       "one: HTTPException(status_code=..., detail=...).", '{"detail": "..."}', show(got))
        if got["detail"] in ("Not Found", "", None):
            raise Fail(f"GET /items/{n} gave 404, and that is right, but without a message of your own. " + (
                "FastAPI says Not Found, word for word, at every path that has no route, so nobody can tell the two apart. " if got["detail"] else "") +
                "Say what is missing, in your own words, with detail= behind the status_code.", "a detail of your own", show(got))
    try:
        r = c.get("/items/umbrella")
    except Crash as crash:
        if not isinstance(crash.error, ValueError):
            raise
        raise Crash("GET /items/umbrella", crash.error, " Let FastAPI do this: with item_id: int in the brackets of the function, it turns the text into a "
                    "number, and answers 422 when that does not work.")
    if r.status_code == 404:
        raise Fail("GET /items/umbrella gave status 404, but it should be 422, because umbrella is not a number at all. " + (
            "With item_id: int in the brackets of the function, FastAPI finds that out before your code runs." if has_route(r) else
            "The type stands in the path itself. Put it behind the parameter in the brackets of the function, item_id: int."), "422", f"404 {show(body(r))}")
    expect(r, 422, "GET /items/umbrella (not a number)")
    name = (body(r)["detail"][0].get("loc") or [""])[-1] if isinstance(body(r), dict) and isinstance(body(r).get("detail"), list) else "item_id"
    if name != "item_id":
        raise Fail(f"your route works, but its parameter is called {name}, and the step asks for item_id. The name is public: it stands in /docs, and in the "
                   "422 for /items/umbrella. Change it in both places, in the path and in the brackets of the function.", "item_id", name)
    return "A path parameter with a type, and a real 404: every program that calls Lostdesk can now tell found from not found."


def ch2_health():
    mod = load("02-http")
    c = client_for(mod)
    r = c.get("/health")
    expect(r, 200, "GET /health")
    want = {"status": "ok", "items": len(mod.FOUND)}
    got = enough(want, body(r))  # more keys, like a version, are welcome
    if got != want:
        raise Fail(f"GET /health should give back the status, which is ok, and how many items there are. {differs(want, got)}", show(want),
                   show(body(r)))
    mod.FOUND[50] = {"id": 50, "title": "red scarf", "station": "Airport"}
    got = body(c.get("/health")).get("items")
    if got == want["items"]:
        raise Fail("after one more item was added to FOUND, /health still said the old count. The number is written down, or it was counted only once, when "
                   "the file was loaded. Count FOUND with len(), inside the function.", str(len(mod.FOUND)), show(got))
    if got != len(mod.FOUND):
        raise Fail(f"after one more item was added to FOUND, with the number 50, there are {len(mod.FOUND)} items, and /health said {show(got)}. "
                   "len() counts what is there, whatever the numbers are.", str(len(mod.FOUND)), show(got))
    return "A health route: the first thing a load balancer or a monitoring tool asks a real API."


def ch2_stations():
    mod = load("02-http")
    c = client_for(mod)
    r = c.get("/stations")
    expect(r, 200, "GET /stations")
    want = {"stations": sorted({i["station"] for i in mod.FOUND.values()})}
    got = body(r)

    def look(want, got, when=""):
        names = got.get("stations") if isinstance(got, dict) else None
        if isinstance(names, list) and len(names) != len(set(map(show, names))):
            raise Fail(f"{when}a station appears more than once. Riverside has two items, but it is one station: a set keeps each once.", show(want), show(got))
        if enough(want, got) != want:  # more keys, like a count, are welcome
            order = isinstance(names, list) and sorted(map(show, names)) == sorted(map(show, want["stations"]))
            raise Fail(f'{when}GET /stations should give back each station once, A to Z, under the key "stations". {differs(want, enough(want, got))}' + (
                " A set has no order of its own, and it can be another one at the next start: sorted(...) puts it A to Z." if order else
                " The method .sort() changes a list and gives back None. The function sorted(...) gives back the new list." if isinstance(got, dict)
                and "stations" in got and names is None else ""), show(want), show(got))

    look(want, got)
    for n, station in enumerate(("Airport", "University", "Lake View", "Airport", "Central", "Old Fort", "Museum"), 50):
        mod.FOUND[n] = {"id": n, "title": "red scarf", "station": station}
    got = body(c.get("/stations"))
    if got == body(r):
        raise Fail("a new item at Airport did not add Airport to /stations. Work the list out from FOUND each time, inside the function.",
                   "Airport, Central, ...", show(got))
    look({"stations": sorted({i["station"] for i in mod.FOUND.values()})}, got, "with more items at more stations, it goes wrong: ")
    return "Stations worked out from the data on every request, each once, sorted: the answer can never go stale."


def ch3_search():
    mod = load("03-path-and-query")
    c = client_for(mod)

    def ask(path, want, what):
        r = c.get(path)
        expect(r, 200, f"GET {path}")
        got = enough({"items": want}, body(r))
        if got != {"items": want}:
            raise Fail(f"GET {path}: {what}. {differs({'items': want}, got)}{which(want, got)}{not_asked(r)}", show({"items": want}), show(body(r)))

    allx = list(mod.FOUND.values())
    for path, want, what in (
        ("/items", allx[:10], "with no query parameters, every item"),
        ("/items?q=UMBRELLA", [i for i in allx if "umbrella" in i["title"]], "q=UMBRELLA should match titles in any capitals"),
        ("/items?category=bag", [i for i in allx if i["category"] == "bag"], "category=bag"),
        ("/items?q=umbrella&category=umbrella&limit=1", [allx[0]], "q, category and limit together"),
        ("/items?limit=2", allx[:2], "limit=2 should give at most 2 items"),
        ("/items?q=umbrella&limit=2", [allx[0], allx[5]], "there are two umbrellas. The limit comes last, after the filters"),
    ):
        ask(path, want, what)
    # A fuller shelf: more than ten items, titles with capitals, and the word umbrella in other places than the title
    more = [("Striped Scarf", "clothing", "Umbrella Street"), ("umbrella stand", "furniture", "Airport"), ("pocket parasol", "umbrella", "Old Market"),
            ("tiny purse", "handbag", "Airport"), ("C++ textbook", "book", "University")] + [(f"glove {n}", "clothing", "Airport") for n in range(12, 17)]
    for number, (title, category, station) in enumerate(more, 7):
        mod.FOUND[number] = {"id": number, "title": title, "category": category, "line": "red", "station": station}
    shelf = mod.FOUND
    got = body(c.get("/items")).get("items", [])
    if got == allx:
        raise Fail("we put ten more items on the shelf while your app was running, and GET /items still gives back the six from before. Your list was made once, when "
                   "the file was loaded. Make it inside the function: then every request sees the shelf as it is.", "10 items", "6 items")
    if len(got) != 10:
        raise Fail(f"we put 16 items on the shelf, and /items without a limit gave back {len(got)} of them. limit should be 10 when it is not given.", "10 items",
                   f"{len(got)} items")
    for path, numbers, what in (
        ("/items?q=brella", (1, 6, 8), "q is a part of the title, wherever it stands there, and it is looked for in no other place"),
        ("/items?q=scarf", (7,), "item 7 is a Striped Scarf, with capitals of its own. Compare in small letters on both sides"),
        ("/items?q=school%20bag", (2,), "q can have a space in it (%20)"),
        ("/items?q=umbrella&category=umbrella", (1, 6), "an item has to pass both filters"),
        ("/items?category=bag", (2,), "handbag is another category than bag"),
        ("/items?q=c%2B%2B", (11,), "c++ is a part of the title C++ textbook (%2B is a plus sign)"),
        ("/items?limit=12", range(1, 13), "limit=12 should give 12 items"),
    ):
        ask(path, [shelf[n] for n in numbers], what)
    return "Query parameters with defaults: one route now answers many questions, and FastAPI converted limit to a number."


def ch3_by_line():
    mod = load("03-path-and-query")
    c = client_for(mod)

    def ask(line, before=""):
        r = c.get(f"/lines/{line}/items")
        expect(r, 200, f"GET /lines/{line}/items")
        want = {"line": line, "items": [i for i in mod.FOUND.values() if i["line"] == line]}
        got = enough(want, body(r))
        if got != want:
            red = [i for i in mod.FOUND.values() if i["line"] == "red"]
            typed = line != "red" and isinstance(got, dict) and (got.get("items") == red or got.get("line") == "red")
            raise Fail(f"{before}GET /lines/{line}/items should give back the line and the items found on it. {differs(want, got)}{which(want['items'], got)}" +
                       (" That is right for the red line only: is red written into your code, where the parameter should be?" if typed else ""), show(want), show(body(r)))

    ask("red")
    mod.FOUND[7] = {"id": 7, "title": "striped scarf", "category": "clothing", "line": "blue", "station": "University"}
    ask("blue", "we put a scarf from the blue line on the shelf. ")
    ask("green")
    r = c.get("/lines/purple/items")
    if r.status_code != 422:
        raise Fail(f"GET /lines/purple/items gave {r.status_code}, but it should be 422: there is no purple line. Give the parameter the type Line, "
                   f"and FastAPI refuses other values with 422 before your function runs.{given_back(r)}", "422", f"{r.status_code} {show(body(r))}")
    return "An Enum as a path type: only real lines get in, and the /docs page shows a drop-down of the three."


def ch4_limits():
    mod = load("04-validation")
    c = client_for(mod)
    allx = list(mod.FOUND.values())
    for path in ("/items?limit=0", "/items?limit=21", "/items?offset=-1"):
        r = c.get(path)
        if r.status_code != 422:
            raise Fail(f"GET {path} gave {r.status_code}. It should be refused with 422 before your function runs: "
                       f"limit 1 to 20 (ge, le), offset 0 or more.{not_asked(r)}{given_back(r)}", "422", f"{r.status_code} {show(body(r))}")
    for path, want, what in (("/items?limit=20", allx, ""), ("/items", allx[:10], ""), ("/items?limit=1", allx[:1], "1 is the smallest limit. "),
                             ("/items?offset=0", allx, "0 is the smallest offset. "), ("/items?offset=2&limit=2", allx[2:4], ""),
                             ("/items?offset=10", [], ""), ("/items?offset=1000", [], "An offset past the end is no error, only an empty page. "),
                             ("/items?category=umbrella&offset=1", [allx[5]], ""),
                             ("/items?category=bag&offset=1", [], "There is one bag, and offset=1 skips it. The filters come first. Then the page is cut out of the "
                              "list that is left, by the positions in it and not by the ids. "),
                             ("/items?category=umbrella&offset=1&limit=1", [allx[5]], "That is the second of the two umbrellas. ")):
        r = c.get(path)
        expect(r, 200, f"GET {path}")
        got = enough({"items": want}, body(r))
        if got != {"items": want}:
            raise Fail(f"GET {path} should give back the items from offset on, at most limit of them. {what}{differs({'items': want}, got)}{which(want, got)}",
                       show({"items": want}), show(body(r)))
    for i in range(7, 25):  # a fuller shelf, so that the default of 10 and the biggest limit of 20 can be seen
        mod.FOUND[i] = {"id": i, "title": f"glove {i}", "category": "clothing", "line": "red", "station": "Airport"}
    for path, n in (("/items", 10), ("/items?limit=20", 20)):
        got = len(body(c.get(path)).get("items", []))
        if got != n:
            raise Fail(f"we put 24 items on the shelf, and GET {path} gave back {got} of them. It should be {n}.", f"{n} items", f"{got} items")
    return "Limits and offsets with ge and le: the classic way an API pages through a long list, and refuses silly sizes."


def ch4_search_rules():
    mod = load("04-validation")
    c = client_for(mod)
    shelf = mod.FOUND
    length = "q is 3 to 40 characters long when it is given: one rule for the shortest and one for the longest, in its type."
    number = "item_id is 1 or more. The rule belongs in its type, so that FastAPI refuses other ids before your function looks for them."
    for path, status, why, want in (
            ("/items?q=ab", 422, length, None), ("/items?q=" + "x" * 41, 422, length, None), ("/items?q=bag", 200, length, {"items": [shelf[2]]}),
            ("/items", 200, "A request without a search stays welcome: q keeps its default, None.", {"items": list(shelf.values())}),
            ("/items?q=" + "x" * 40, 200, length, {"items": []}),
            ("/items/0", 422, number, None), ("/items/-3", 422, number, None), ("/items/1", 200, number, shelf[1]), ("/items/6", 200, number, shelf[6]),
            ("/items/99", 404, "99 is a good id that no item has, so your function answers as before.", None)):
        r = c.get(path)
        short = path if len(path) < 30 else path[:24] + "..."
        if r.status_code != status:
            raise Fail(f"GET {short} gave {r.status_code}, but it should give {status}. {why}{not_asked(r)}{given_back(r)}", str(status),
                       f"{r.status_code} {show(body(r))}"[:200])
        if want is not None and enough(want, body(r)) != want:
            raise Fail(f"GET {short} passes the rules, and its answer is not what it was before. {differs(want, enough(want, body(r)))} The new rules stand in the types: "
                       "the body of the function stays as it was.", show(want), show(body(r)))
    return "Rules in the signature: FastAPI checks them, refuses with a clear 422, and lists them in /docs."


def ch5_found_item():
    mod = load("05-request-body")
    c = client_for(mod)
    new = {"title": "red scarf", "category": "clothing", "line": "blue", "station": "University"}
    r = c.post("/items", json=new)
    expect(r, (200, 201), "POST /items")
    want = {"id": 4, **new}
    got = enough(want, body(r))
    if got != want:
        raise Fail("POST /items should give back the stored item with its new id (one more than the biggest so far). " + differs(want, got) + (
            " That is the item as it came in. Make a dictionary that has the id too, store it, and give it back." if body(r) == new else ""), show(want), show(body(r)))
    r = c.get("/items/4")
    held = getattr(mod, "FOUND", None)
    if r.status_code != 200:
        raise Fail("after POST /items, GET /items/4 did not find the new item. " + (
            'It stands in FOUND under the text "4", and the ids are numbers: leave the quotes and str(...) out.' if isinstance(held, dict) and "4" in held else
            "Store it in FOUND under its id."), show(want), f"{r.status_code} {show(body(r))}")
    if isinstance(body(r), dict) and "id" not in body(r):
        raise Fail(f"GET /items/4 finds the new item, but it has no id in it: FOUND holds {'the fields alone' if isinstance(held.get(4), dict) else 'the model object'}, not "
                   "what you gave back. Store the dictionary that has the id.", show(want), show(body(r)))
    if enough(want, body(r)) != want:
        raise Fail(f"GET /items/4 should give back exactly what POST /items stored. {differs(want, enough(want, body(r)))}", show(want), show(body(r)))
    for bad, why in (({**new, "line": "purple"}, "line purple"), ({k: v for k, v in new.items() if k != "station"}, "no station")):
        r = c.post("/items", json=bad)
        if r.status_code != 422:
            raise Fail(f"POST /items with {why} should be refused with 422. Use FoundItemIn as the parameter's type.",
                       "422", f"{r.status_code} {show(body(r))}")

    def next_id(number, title, story):
        r = c.post("/items", json={**new, "title": title})
        got = body(r).get("id") if r.status_code in (200, 201) and isinstance(body(r), dict) else None
        if got != number:
            raise Fail(f"{story} {number}, and it got {show(got)}. Look for the biggest id among all the ids in FOUND.", f"id {number}", f"{r.status_code} {show(body(r))}")

    if isinstance(held, dict) and 1 in held:
        umbrella = held.pop(1)  # it was collected: from now on the number of items is not the biggest id
        next_id(5, "green cap", "we took item 1 off the shelf and logged one more thing. The biggest id was 4 (the red scarf), so the new item should get")
        held[1] = umbrella  # and now the last entry has not the biggest id
        next_id(6, "blue cap", "we put item 1 back, so it stands at the end of FOUND now. The biggest id is 5, so the new item should get")
    return "A Pydantic model as the body: FastAPI read the JSON, checked every field and handed you a ready object."


def ch5_report_lost():
    mod = load("05-request-body")
    c = client_for(mod)
    one = {"title": "grey laptop bag", "line": "red", "station": "Tech Park", "contact": "98200 11111"}

    def listed():
        got = body(c.get("/reports"))
        return got.get("reports", []) if isinstance(got, dict) else []

    r = c.post("/reports", json=one)
    expect(r, (200, 201), "POST /reports")
    want = {"id": 1, **one, "details": None}
    got = enough(want, body(r))
    if got != want:
        raise Fail("POST /reports should give back what was stored: an id, the report's fields, and details as null when it was not sent. "
                   + differs(want, got), show(want), show(body(r)))
    if len(listed()) != 1:
        raise Fail("POST /reports gives back the report, and after it GET /reports should list one report. " + (
            "It is still empty: append the report to REPORTS." if not listed() else
            "extend puts every key of the dictionary into the list, one by one. append puts in the whole dictionary." if isinstance(listed()[0], str) else ""),
            "1 report", f"{len(listed())}: {show(listed())}")
    r = c.post("/reports", json={**one, "details": "has a sticker of a tiger"})
    expect(r, (200, 201), "a second POST /reports")
    two = {"id": 2, **one, "details": "has a sticker of a tiger"}
    got = enough(two, body(r))
    if got != two:
        raise Fail(f"the second report should get id 2 and keep its details. {differs(two, got)}", show(two), show(body(r)))
    both = listed()
    if len(both) != 2:
        raise Fail("after two POSTs, GET /reports should list two reports. Append each one to REPORTS.",
                   "2 reports", f"{len(both)}: {show(both)}")
    if all(isinstance(i, dict) and "id" in i for i in both):  # the newest may stand first
        both = sorted(both, key=lambda i: i["id"])
    got = [enough(w, i) for w, i in zip([want, two], both)]
    if got != [want, two]:
        raise Fail("GET /reports lists two reports, but not as you gave them back. Append the same dictionary, with the id in it. "
                   + differs([want, two], got), show([want, two]), show(listed()))
    r = c.post("/reports", json={k: v for k, v in one.items() if k != "contact"})
    if r.status_code != 422:
        raise Fail("a report with no contact should be refused with 422: contact is required in LostReport.", "422",
                   f"{r.status_code} {show(body(r))}")
    return "Two kinds of body, two models: required fields are enforced, optional ones get their default."


# ---------------------------------------------------------------- Part 2: models and responses

GOOD_ITEM = {"title": "red scarf", "category": "clothing", "location": {"line": "blue", "station": "University"},
             "found_on": "2026-11-27", "tags": ["wool", "long"]}


def ch6_nested_location():
    mod = load("06-models")
    c = client_for(mod)
    if not hasattr(mod, "Location"):
        raise Fail("there is no model called Location yet. Write it as a class with line and station.")
    flat = {k: v for k, v in GOOD_ITEM.items() if k != "location"} | {"line": "blue", "station": "University"}
    r = c.post("/items", json=GOOD_ITEM)
    loose = {"line", "station"} & set(getattr(getattr(mod, "FoundItemIn", None), "model_fields", {}))
    if r.status_code == 422 and (loose or "location" not in r.text and ("line" in r.text or "station" in r.text)):
        raise Fail("POST /items with a nested location was refused: FoundItemIn still wants line and station at the top. "
                   "Replace them with location: Location.", "200", f"422 {show(body(r))}"[:300])
    expect(r, (200, 201), "POST /items with a nested location")
    got = body(r)
    if got.get("location") != {"line": "blue", "station": "University"}:
        raise Fail("the stored item should keep the location as a nested object. "
                   + differs(GOOD_ITEM["location"], got.get("location"), ("location",)), show(GOOD_ITEM["location"]), show(got.get("location")))
    if {"line", "station"} & set(got):
        raise Fail(f"the stored item has its location, and beside it {' and '.join(sorted({'line', 'station'} & set(got)))} as well. The location stands in the place of "
                   "both: take them out of FoundItemIn.", show(["location"]), show(sorted({"location", "line", "station"} & set(got))))
    r = c.post("/items", json=flat)
    if r.status_code != 422:
        raise Fail("POST /items with line and station at the top level should now be refused with 422: they belong "
                   "inside location.", "422", f"{r.status_code} {show(body(r))}"[:300])
    for place, ok, why in (({"line": "blue", "station": "U"}, False, "a station of one letter should be refused: Location's station is 2 to 40 characters"),
                           ({"line": "blue", "station": "U" * 41}, False, "a station of 41 letters should be refused: Location's station is 2 to 40 characters"),
                           ({"line": "blue", "station": "Ox"}, True, "a station of 2 letters should be accepted: Location's station is 2 to 40 characters"),
                           ({"line": "blue", "station": "U" * 40}, True, "a station of 40 letters should be accepted: Location's station is 2 to 40 characters"),
                           ({"line": "pink", "station": "University"}, False, "the line pink should be refused: Location's line is a Line, not just any text"),
                           ({"line": "blue"}, False, "a location without a station should be refused: both of its fields are required"),
                           ({"station": "University"}, False, "a location without a line should be refused: both of its fields are required")):
        r = c.post("/items", json=GOOD_ITEM | {"location": place})
        if (r.status_code != 422) != ok:
            raise Fail(why + ". The rules stand in Location, and the field location in FoundItemIn has that type.",
                       "200" if ok else "422", f"{r.status_code} {show(body(r))}"[:300])
    return "A model inside a model: the JSON nests, the checks nest, and /docs shows the shape."


def ch6_item_fields():
    mod = load("06-models")
    c = client_for(mod)
    good = GOOD_ITEM
    fields = getattr(getattr(mod, "FoundItemIn", None), "model_fields", {})
    if "location" not in fields:  # this task can be done before nested_location: send line and station flat
        good = {k: v for k, v in GOOD_ITEM.items() if k != "location"} | {"line": "blue", "station": "University"}
    r = c.post("/items", json=good)
    if r.status_code == 422 and "location" in fields and {"line", "station"} & set(fields):
        raise Fail("a good item was refused: FoundItemIn asks for line and station beside location. Both stand inside location now, so take them out "
                   "of FoundItemIn.", "200", f"422 {show(body(r))}"[:300])
    expect(r, (200, 201), "POST /items with a good item")
    got = body(r)
    if "found_on" not in got and "tags" not in got:
        raise Fail("the stored item has no found_on and no tags: FoundItemIn does not have those fields yet, and "
                   "Pydantic quietly drops fields a model does not know.", '"found_on" and "tags"', show(got))
    if got.get("found_on") != "2026-11-27" or got.get("tags") != ["wool", "long"]:
        kept = {"found_on": "2026-11-27", "tags": ["wool", "long"]}
        raise Fail("the stored item should keep found_on (a date) and tags (a list). " + differs(kept, enough(kept, got)) + (
            " A datetime has a time of day in it: the type is date." if str(got.get("found_on")).startswith("2026-11-27T") else
            " A set has no order: the type is a list." if isinstance(got.get("tags"), list) and sorted(map(str, got["tags"])) == ["long", "wool"] else ""),
            '"2026-11-27" and ["wool", "long"]', f"{show(got.get('found_on'))} and {show(got.get('tags'))}")
    no_tags = {k: v for k, v in good.items() if k != "tags"}
    r = c.post("/items", json=no_tags)
    if r.status_code == 422:
        raise Fail("an item without tags was refused. tags may be left out: give the field a default, an empty list.",
                   "200", f"422 {show(body(r))}"[:300])
    expect(r, (200, 201), "POST /items without tags")
    if body(r).get("tags") != []:
        raise Fail("tags should be an empty list when they are not sent: give the field a default.", "[]", show(body(r).get("tags")))
    for fine, why in (({"title": "abc"}, "a title of 3 characters"), ({"title": "x" * 60}, "a title of 60 characters"),
                      ({"tags": ["e", "d", "c", "b", "a"]}, "five tags"), ({"tags": ["a", "b", "c", "d", "e"]}, "the same five tags in another order")):
        r = c.post("/items", json=good | fine)
        if r.status_code in (200, 201) and enough(fine, body(r)) != fine:
            raise Fail(f"POST /items with {why} should keep them as they were sent. {differs(fine, enough(fine, body(r)))}", show(fine), show(enough(fine, body(r))))
        if r.status_code == 422:
            raise Fail(f"POST /items with {why} was refused, but it is allowed: a title has 3 to 60 characters, and an item up to 5 tags.",
                       "200", f"422 {show(body(r))}"[:300])
    title = "title takes Field(min_length=..., max_length=...)."
    day = "Give found_on the type date and no default."
    tags = "tags is a list[str] with a max_length of its own."
    for bad, why, how in ((good | {"title": "ab"}, "a title of 2 characters", title), (good | {"title": "x" * 61}, "a title of 61 characters", title),
                          (good | {"found_on": "yesterday"}, "found_on that is not a date", day),
                          (good | {"found_on": "2026-02-30"}, "a day that does not exist (30 February)", day),
                          ({k: v for k, v in good.items() if k != "found_on"}, "no found_on", day),
                          (good | {"tags": ["a", "b", "c", "d", "e", "f"]}, "six tags", tags),
                          (good | {"tags": ["wool", 7]}, "a number among the tags", tags)):
        r = c.post("/items", json=bad)
        if r.status_code != 422:
            raise Fail(f"POST /items with {why} should be refused with 422. {how}", "422", f"{r.status_code} {show(body(r))}"[:300])
    return "Field rules, a real date and a list with a limit: the model now refuses what a person would refuse."


def _response_schema(mod, path, method="get", status="200"):
    """What /openapi.json says about the answer of a route, as text. FastAPI writes it from the response model."""
    try:
        op = mod.app.openapi()["paths"][path][method]
        return json.dumps(op["responses"][status].get("content", {}).get("application/json", {}).get("schema", {}))
    except KeyError:
        return ""


CONTACT_GONE = ("the answer hides the contact, but {what} lost it in REPORTS too: now the desk cannot call the passenger. Do not change "
                "REPORTS; let the response model leave the contact out of the answer.")


def _shows_report_public(mod, path):
    """The last question of both tasks: is it a response model that hides the contact, and is it the one that the task names?"""
    schema = _response_schema(mod, path)
    if "ReportPublic" in schema:
        return
    others = re.findall(r"#/components/schemas/(\w+)", schema)
    if others:
        raise Fail(f"GET {path} hides the contact with a model called {others[0]}. Both tasks ask for a model called ReportPublic, and /docs shows this "
                   "name to everybody who calls Lostdesk.", "ReportPublic", others[0])
    raise Fail(f"GET {path} hides the contact, but not with a response model: /docs does not show ReportPublic for this route. Give the function the "
               "response model, and FastAPI hides every field that is not in it, also one that is added next year.", "ReportPublic", schema or "nothing")


def _shows_contact(mod, what, path):
    """Why the phone number is still there: no response model, one that has the contact itself, or a finished response around it."""
    model = getattr(mod, "ReportPublic", None)
    if "contact" in getattr(model, "model_fields", {}):
        own = not any("contact" in getattr(above, "model_fields", {}) for above in model.__mro__[1:])
        return Fail(f"{what}, because your ReportPublic has the field contact. " +
                    ("Take it out: FastAPI sends every field that the model has." if own else
                     "It comes from ReportIn: a class that inherits gets every field of the class above it. Write ReportPublic as a model of its own."),
                    "no contact in ReportPublic", ", ".join(model.model_fields))
    if "ReportPublic" in _response_schema(mod, path):
        return Fail(f"{what}. The route has the response model, but the function gives back a finished response, like JSONResponse, and FastAPI sends such "
                    "a thing as it is. Give back the stored report itself.", "no contact", "a contact")
    return Fail(f"{what}. " + ("Write the model ReportPublic, without a contact, and give it to the function as its response model: FastAPI sends only the "
                               "fields that the model has." if model is None else
                               "Your ReportPublic is ready; now give it to the function as its response model, and FastAPI leaves the contact out."),
                "no contact", "a contact")


def _unfit(what, crash):
    """A stored report does not fit the learner's model, so the client gets 500: what Pydantic's first complaint means."""
    first = crash.error.errors()[0]
    name, value = first["loc"][-1], first.get("input")
    if len(first["loc"]) < 2 and "valid list" in first["msg"] and value is not None:
        return Fail(f"{what} gave 500: its response model describes a list of reports, and the function gives back {'one report' if '/reports/' in what else 'something else'}. " + (
                    "Write the model alone, without list[...]." if "/reports/" in what else "Give back the list of the stored reports, as the starter file did."),
                    "one report" if "/reports/" in what else "a list", "500 ResponseValidationError")
    if isinstance(value, type):
        return Fail(f"{what} gave 500: the function gives back the class {value.__name__} itself, and not a report. Give back the stored report: FastAPI puts it "
                    "into the model.", "a report", value.__name__)
    if len(first["loc"]) < 2 or "extract fields" in first["msg"]:
        return crash
    if first["type"] == "missing":
        return Fail(f'{what} gives 500: the response model asks for "{name}", and a stored report has no such key. The fields of the model need the names '
                    "that stand in REPORTS.", ", ".join(value) if isinstance(value, dict) else "a key of REPORTS", name)
    if value is None:
        return Fail(f"{what} gives 500: a stored report may have None for {name}, as report 2 has, and the response model allows only a value there. "
                    f"Say in the type of {name} that None is fine too, as ReportIn does.", f"{name} may be None", "500 Internal Server Error")
    value = json.dumps(value, ensure_ascii=False)
    return Fail(f'{what} gives 500: {value} does not fit the type of the field "{name}" in the response model. Pydantic says: {first["msg"]}.',
                f"a type that fits {value}", "500 Internal Server Error")


def ch7_public_report():
    mod = load("07-responses")
    c = client_for(mod)
    stored = json.loads(json.dumps(mod.REPORTS))  # with the ids as texts
    for number in ("1", "2"):  # report 2 has no details
        path = f"/reports/{number}"
        try:
            r = c.get(path)
        except Crash as crash:
            raise _unfit(f"GET {path}", crash) if type(crash.error).__name__ == "ResponseValidationError" else crash
        expect(r, 200, f"GET {path}")
        got, want = body(r), {k: v for k, v in stored[number].items() if k != "contact"}
        if isinstance(got, dict) and "contact" in got:
            raise _shows_contact(mod, f"GET {path} shows the passenger's phone number to anyone", "/reports/{report_id}")
        if got != want and not (want["details"] is None and got == {k: v for k, v in want.items() if k != "details"}):
            lost = [k for k in want if isinstance(got, dict) and k not in got]
            used = re.findall(r"#/components/schemas/(\w+)", _response_schema(mod, "/reports/{report_id}"))
            raise Fail(f"GET {path} should give back every field of the report but the contact. {differs(want, got)}"
                       + ("" if not lost else f" The route answers with the model {used[0]}, and it should be ReportPublic." if used and used[0] != "ReportPublic"
                          else " FastAPI sends only what stands in the response model, so the missing field has to stand in ReportPublic."),
                       show(want), show(got))
    for number in ("1", "2"):
        if mod.REPORTS[int(number)].get("contact") != stored[number]["contact"]:
            raise Fail(CONTACT_GONE.format(what=f"report {number}"), show(stored[number]), show(mod.REPORTS[int(number)]))
    _shows_report_public(mod, "/reports/{report_id}")
    try:
        r = c.get("/reports/99")
    except Crash as crash:
        raise Crash("GET /reports/99", crash.error, " Nobody reported number 99, and an unknown id must still give 404, as it did in the starter file.")
    expect(r, 404, "GET /reports/99")
    return "A response model as a filter: the contact stays in your data and never reaches the public."


def ch7_report_list_public():
    mod = load("07-responses")
    c = client_for(mod)
    stored = json.loads(json.dumps(list(mod.REPORTS.values())))
    try:
        r = c.get("/reports")
    except Crash as e:
        if type(e.error).__name__ == "ResponseValidationError" and "extract fields" in str(e.error):
            raise Fail("GET /reports gave 500: the function gives back a list, but its response model describes one report. Say that it "
                       "is a list of them.", "a list of public reports", "500 ResponseValidationError")
        raise _unfit("GET /reports", e) if type(e.error).__name__ == "ResponseValidationError" else e
    expect(r, 200, "GET /reports")
    got = body(r)
    if not isinstance(got, list):
        raise Fail("GET /reports should give back a JSON list of reports.", "a list", show(got)[:200])
    if any("contact" in x for x in got if isinstance(x, dict)):
        if "ReportPublic" not in _response_schema(mod, "/reports") and hasattr(mod, "ReportPublic"):
            other = re.findall(r"#/components/schemas/(\w+)", _response_schema(mod, "/reports"))
            raise Fail("GET /reports still shows contacts. " + (f"It answers with the model {other[0]}, and that one has the contact. " if other else "") +
                       "A response model for the whole list, with your ReportPublic, filters every report in it.", "no contact", show(got)[:300])
        raise _shows_contact(mod, "GET /reports still shows contacts", "/reports")
    want = [{k: v for k, v in x.items() if k != "contact"} for x in stored]
    if got != want:
        raise Fail(f"GET /reports should list every report with its public fields. {differs(want, got)}", show(want)[:300], show(got)[:300])
    if [x.get("contact") for x in mod.REPORTS.values()] != [x["contact"] for x in stored]:
        raise Fail(CONTACT_GONE.format(what="the reports"), "the contacts still in REPORTS", show(list(mod.REPORTS.values()))[:300])
    _shows_report_public(mod, "/reports")
    return "A list of response models: every report filtered the same way, and /docs shows exactly what callers get."


def ch8_created_201():
    mod = load("08-errors")
    c = client_for(mod)
    new = {"title": "red scarf", "line": "blue", "station": "University"}
    r = c.post("/items", json=new)
    want, got = {"id": 4, **new, "claimed_by": None}, body(r)
    if isinstance(got, list) and 201 in got:
        raise Fail(f"POST /items answered {r.status_code}, and its body is a list: the item, and the number 201. In FastAPI, a number behind the return "
                   "is one more piece of data. The status stands in the decorator, and the function gives back only the item.", f"201 {show(want)}",
                   f"{r.status_code} {show(got)}")
    if r.status_code == 200:
        raise Fail("POST /items worked, but answered 200. Something new was created: 201 Created says so. Add "
                   "status_code=status.HTTP_201_CREATED to the decorator.", "201", "200")
    expect(r, 201, "POST /items")
    if got != want:
        raise Fail(f"POST /items answers 201 now, but the body of the answer should stay as it was. {differs(want, got)}", show(want), show(got))
    r = c.get("/items/4")
    if r.status_code != 200 or body(r) != want:
        raise Fail("POST /items answers 201, and GET /items/4 does not find the new item. The function should store it in FOUND, as it did before.", show(want),
                   f"{r.status_code} {show(body(r))}")
    return "201 Created: the status code itself tells the client that something new now exists."


def ch8_claim_conflict():
    mod = load("08-errors")
    c = client_for(mod)

    def claim(item, report):
        try:
            return c.post(f"/items/{item}/claim", json={"report_id": report})
        except Crash as e:
            if type(e.error).__name__ == "AlreadyClaimed":
                others = [k.__name__ for k, f in mod.app.exception_handlers.items() if isinstance(k, type) and getattr(f, "__module__", "") == mod.__name__]
                raise Fail(f"claiming item {item} raised AlreadyClaimed, and " + (
                    f"your handler is registered for {others[0]}. Register it for AlreadyClaimed: this name stands in the brackets of @app.exception_handler." if others else
                    "nobody handles it, so a client gets 500. Register a handler: a function under @app.exception_handler(AlreadyClaimed) that answers 409."),
                    "409", f"a handler for {others[0]}" if others else "500 Internal Server Error")
            if "'Request' object has no attribute" in str(e.error) or re.search(r"\w+\(\) takes [01] positional arguments? but [12] w", str(e.error)):
                raise Fail(f"claiming item {item} reached your handler, and it stopped with {type(e.error).__name__}: {e.error}. A handler has two parameters: first "
                           "the request, and then the exception.", "two parameters: request, exc", str(e.error))
            if "did not receive any response" in str(e.error):
                raise Fail(f"claiming item {item} reached your handler, and the handler gave nothing back. Is there a return in front of JSONResponse?", "a response", "nothing")
            if isinstance(e.error, TypeError) and "is not callable" in str(e.error):
                raise Fail(f"claiming item {item} reached your handler, but the handler gives back a plain {str(e.error).split(chr(39))[1]}. "
                           "A route may do that; a handler has to give back a response object: JSONResponse(status_code=..., content=...).",
                           "a JSONResponse", str(e.error))
            raise

    def refused(r, item, report, about):
        """The 409 names the item, in any words, and the report that has it."""
        want, got = {"detail": f"Item {item} is already claimed", "claimed_by_report": report}, body(r)
        if isinstance(got, dict) and set(want) <= set(got):  # its own words for detail, and more keys, are welcome
            got = {k: got[k] for k in want}
            if isinstance(got["detail"], str) and "{'id':" in got["detail"]:
                raise Fail(f"{about} the detail of the 409 has the whole dictionary of the item in it. AlreadyClaimed takes the id of the item, and then the report.",
                           show(want), show(body(r)))
            if isinstance(got["detail"], str) and got["claimed_by_report"] == report:
                if re.search(rf"\b{item}\b", got["detail"]) or mod.FOUND[item]["title"] in got["detail"].lower():
                    return
                raise Fail(f"{about} the detail of the 409 should name the item, so that the clerk knows which one is meant. It is item {item}, and "
                           f"your detail says: {got['detail']}" + (" . An f in front of the quotes makes Python fill in what stands in the curly braces."
                                                                   if re.search(r"\{\w", got["detail"]) else ""), show(want), show(body(r)))
            if isinstance(got["detail"], str):
                want["detail"] = got["detail"]
        raise Fail(f"{about} the 409 should say which item, and which report already claimed it. {differs(want, got)}", show(want), show(body(r)))

    r = claim(1, 12)
    if r.status_code == 409:
        raise Fail("item 1 was free, but its first claim got 409. Refuse a claim only when claimed_by already has a report in it, and "
                   "look before you write the new one.", "200", f"409 {show(body(r))}")
    expect(r, 200, "POST /items/1/claim (an unclaimed item)")
    if body(r).get("claimed_by") != 12:
        raise Fail("the first claim should give back the item with its new claimed_by.", '"claimed_by": 12', show(body(r)))
    r = claim(1, 13)
    if r.status_code == 200 and isinstance(body(r), dict) and "report_id" in body(r) and "claimed_by" not in body(r):
        raise Fail("a second claim of item 1 got status 200, and the answer is your exception, as data: claim_item gave AlreadyClaimed back with return. "
                   "An exception has to be raised, with raise. Then its handler answers.", "409", f"200 {show(body(r))}")
    if r.status_code == 200 and isinstance(body(r), dict) and "claimed_by_report" in body(r):
        raise Fail("your handler answered the second claim, but with status 200. The status is a value of its own in the brackets of JSONResponse, status_code, beside the "
                   "content and not inside it.", "409", f"200 {show(body(r))}")
    if r.status_code == 200:
        raise Fail("item 1 was claimed twice, by report 12 and then by report 13. A second claim should be refused "
                   "with 409: raise AlreadyClaimed.", "409", f"200 {show(body(r))}")
    expect(r, 409, "a second claim of item 1")
    if isinstance(body(r), dict) and body(r).get("claimed_by_report") == 13:
        raise Fail("the 409 names report 13, the one that came too late. claimed_by_report is the report that already has the item.",
                   '"claimed_by_report": 12', show(body(r)))
    refused(r, 1, 12, "after a second claim of item 1,")
    owner = body(c.get("/items/1")).get("claimed_by")
    if owner != 12:
        raise Fail("the second claim got its 409, but it changed the item all the same. Raise before you write claimed_by.",
                   '"claimed_by": 12', f'"claimed_by": {show(owner)}')
    r = claim(3, 1)
    if r.status_code != 409:
        raise Fail("item 3 was already claimed by report 7 when the app started, so claiming it should give 409.", "409", f"{r.status_code} {show(body(r))}")
    refused(r, 3, 7, "item 3 was already claimed by report 7 when the app started, and")
    if getattr(mod, "AlreadyClaimed", None) not in mod.app.exception_handlers:
        raise Fail("the answers are right, but AlreadyClaimed has no handler: they are made inside claim_item. Raise the exception there "
                   "and register a handler for it, so that every route that raises it answers the same way.",
                   "a handler for AlreadyClaimed", "no handler")
    expect(claim(99, 1), 404, "POST /items/99/claim")
    return "Your own exception and its handler: a clear 409 Conflict that says who got there first."


def ch9_patch_item():
    mod = load("09-updates")
    c = client_for(mod)
    shelf = {n: dict(i) for n, i in mod.FOUND.items()}  # what should stand there
    r = c.patch("/items/2", json={"shelf": "B-12"})
    expect(r, 200, "PATCH /items/2")
    before = dict(shelf[2])
    want = before | {"shelf": "B-12"}
    if body(r) is None:
        raise Fail("PATCH /items/2 answered null: the function gave back nothing. dict.update changes the dictionary and returns None, so "
                   "give back the item itself afterwards.", show(want), "null")
    got = enough(want, body(r))
    if got != want:
        lost = [k for k in before if k not in ("shelf",) and got.get(k) != before[k]] if isinstance(got, dict) else []
        hint = f" These fields changed too: {', '.join(lost)}. Use model_dump(exclude_unset=True)." if lost else ""
        if lost and not set(lost) & set(got):
            stored = enough(want, body(c.get("/items/2"))) == want
            hint = (" The stored item is right, but your answer holds only what was sent. Give back the whole item." if stored and set(got) == {"shelf"} else
                    f" The stored item is right, but your answer has no {', '.join(lost)}. Give back the whole item." if stored else
                    " The item has no id any more. FoundItemIn knows no id: keep the stored dictionary, and change it." if lost == ["id"] else
                    f" The item has no {', '.join(lost)} any more: the few fields that were sent took its place. Merge them into the stored item.")
        raise Fail("PATCH /items/2 with only a shelf should change only the shelf." + (hint or f" {differs(want, got)}{no_body(r)}"), show(want), show(body(r)))
    got = body(c.get("/items/2"))
    if enough(want, got) != want:
        raise Fail(f"after the PATCH, GET /items/2 should show the new shelf: change the stored item. {differs(want, enough(want, got))}", show(want), show(got))
    shelf[2] = want

    def every_item(changed):
        for number, want in shelf.items():
            got = body(c.get(f"/items/{number}"))
            if enough(want, got) != want:
                raise Fail(f"we sent PATCH requests for {changed} only, and item {number} is not what it should be now. A request changes the item whose id stands in the "
                           f"path, and no other. {differs(want, enough(want, got))}", show(want), show(got))

    every_item("item 2")

    def patch(number, sent, what):
        r = c.patch(f"/items/{number}", json=sent)
        want = shelf[number] | sent
        got = enough(want, body(r))
        if r.status_code != 200 or got != want:
            raise Fail(f"PATCH /items/{number} {what}" + (f" {differs(want, got)}" if r.status_code == 200 else ""), show(want), f"{r.status_code} {show(body(r))}")
        shelf[number] = want

    patch(2, {"title": "blue rucksack", "line": "green"}, "with a title and a line should change both, and nothing else.")
    patch(3, {"station": "Airport"}, "with a station should change the station of item 3, and nothing else.")
    for name in ("shelf", "station"):
        patch(2, {name: None}, f'with "{name}": null was sent on purpose, so the {name} should become null. Ask which fields were set, not which ones are None: '
                               "exclude_unset, not exclude_none.")
    patch(2, {}, "with an empty body, {}, should change nothing.")
    every_item("items 2 and 3")
    r = c.patch("/items/2", json={"line": "purple"})
    if r.status_code == 200:
        raise Fail("PATCH /items/2 with line purple was accepted. ItemUpdate knows the three lines: is it the type of the parameter that takes the body?", "422", f"200 {show(body(r))}")
    expect(r, 422, "PATCH /items/2 with line purple")
    expect(c.patch("/items/99", json={"shelf": "x"}), 404, "PATCH /items/99")
    return "A partial update with exclude_unset: only what was sent changes, and the rules still apply."


def ch9_delete_item():
    mod = load("09-updates")
    c = client_for(mod)
    r = c.delete("/items/1")
    if r.status_code == 405:
        raise Fail("DELETE /items/1 gave 405: there is no DELETE route yet.", "204", "405")
    expect(r, 204, "DELETE /items/1")
    if r.content:
        raise Fail("a 204 answer must have no body.", "an empty body", r.text[:100])
    there = c.get("/items/1")
    if there.status_code == 200 and isinstance(body(there), dict) and body(there).get("title", "black umbrella") != "black umbrella":
        raise Fail(f"DELETE /items/1 answered 204, and GET /items/1 finds another item now: the {body(there)['title']}. Every other item keeps its own id.", "404", f"200 {show(body(there))}")
    if there.status_code == 200:
        raise Fail("DELETE /items/1 answered 204, but GET /items/1 still finds the item. Its key has to go out of the dictionary FOUND. (del with the name of "
                   "a variable removes only that name.)", "404", "200")
    expect(c.get("/items/1"), 404, "GET /items/1 after deleting it")
    try:
        r = c.delete("/items/1")
    except Crash as crash:
        raise Crash("a second DELETE /items/1, when the item is gone already,", crash.error,
                    " find(item_id) looks first, and answers 404 when there is no such item.")
    if r.status_code == 204:
        raise Fail("a second DELETE /items/1, when the item is gone already, gave 204 again. There was nothing to delete, so the answer is 404: find(item_id) "
                   "looks first, and raises it. (An HTTPException of your own has to be raised too. Given back with return, it does nothing here.)", "404", "204")
    expect(r, 404, "a second DELETE /items/1")
    bag = {"id": 2, "title": "blue school bag", "line": "blue", "station": "Old Market", "shelf": "B-11"}
    if c.get("/items/2").status_code != 200:
        raise Fail("DELETE /items/1 removed item 1, and now GET /items/2 finds nothing: item 2 is gone too. Only the item whose id stands in the path goes out of FOUND.",
                   "200", "404")
    expect(c.delete("/items/3"), 204, "DELETE /items/3")
    if c.get("/items/3").status_code == 200:
        raise Fail("DELETE /items/3 answered 204, but GET /items/3 still finds the item. Remove the item whose id stands in the path.", "404", "200")
    r = c.get("/items/2")
    expect(r, 200, "GET /items/2 (an item that nobody deleted)")
    if enough(bag, body(r)) != bag:
        raise Fail(f"we deleted items 1 and 3, and item 2 is not what it was. {differs(bag, enough(bag, body(r)))}", show(bag), show(body(r)))
    return "DELETE with 204 No Content, and 404 the second time: the item is really gone."


def _png(size, head=b"\x89PNG\r\n\x1a\n"):
    return head + b"0" * (size - len(head))


def _jpeg(size):
    return _png(size, b"\xff\xd8\xff\xe0\x00\x10JFIF\x00")


def ch10_upload_photo():
    mod = load("10-files")
    c = client_for(mod)

    def send(item, name, data, kind, field="photo"):
        try:
            return c.post(f"/items/{item}/photo", files={field: (name, data, kind)})
        except Crash as e:
            if "coroutine" in str(e.error):
                raise Fail("read() gave back a coroutine, not the bytes: write await before photo.read(), in an async def route.",
                           "the bytes of the photo", str(e.error))
            raise

    def on_disk(path):
        if not os.path.isfile(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    r = send(1, "scarf.png", _png(1000), "image/png")  # not the lesson's umbrella.png: a learner compared this size with that file
    if r.status_code == 404 and isinstance(body(r), dict) and body(r).get("detail") == "Not Found":
        raise Fail(f"there is no POST /items/{{item_id}}/photo route yet.{_its_paths(r)}", "200", "404")
    if r.status_code == 415:
        raise Fail("a small PNG was refused with 415. Its content_type is image/png, and that is one of the keys of PHOTO_TYPES.", "200", f"415 {show(body(r))}")
    if r.status_code == 413:
        raise Fail("a small PNG was refused with 413. It has 1000 bytes, and only more than MAX_PHOTO_BYTES is too large.", "200", f"413 {show(body(r))}")
    expect(r, (200, 201), "POST /items/1/photo with a small PNG")
    want, got = {"item_id": 1, "filename": "scarf.png", "saved_as": "photos/1.png", "size": 1000}, body(r)
    read_twice = ("Is the file read twice? The first read() goes on to the end of the file, and a second one finds nothing there. Read once, and keep the "
                  "bytes in a variable.")
    place = got.get("saved_as") if isinstance(got, dict) else None
    if isinstance(place, str) and place != want["saved_as"]:
        why = (" That is the client's name for the file, and a client can send any name, also ../main.py. Make the name yourself, from the item's id and "
               "the ending in PHOTO_TYPES." if "scarf" in place else
               " Give back the path as it starts in this chapter's folder, without the folders above it." if os.path.isabs(place) else
               " The folder is PHOTOS, the name is the item's id, and PHOTO_TYPES has the ending.")
        raise Fail(f'"saved_as" should be "photos/1.png", and yours is "{place}".{why}', show(want), show(got))
    if isinstance(got, dict) and got.get("size") == 0 and on_disk("photos/1.png") != _png(1000):
        raise Fail(f'"size" should be 1000, and yours is 0. {read_twice}', show(want), show(got))
    if enough(want, got) != want:  # more keys, like the type, are welcome
        raise Fail("the answer to an upload should say which item, the uploaded name, where it was saved and its size in bytes (Check sends scarf.png, 1000 bytes). "
                   + differs(want, enough(want, got)), show(want), show(got))
    if on_disk("photos/1.png") == b"":
        raise Fail(f"photos/1.png is there, but it is empty. {read_twice}", "a file of 1000 bytes", "a file of 0 bytes")
    if on_disk("photos/1.png") != _png(1000):
        raise Fail("photos/1.png was not saved with the uploaded bytes.", "a file of 1000 bytes",
                   "no file" if on_disk("photos/1.png") is None else f"a file of {len(on_disk('photos/1.png'))} bytes")
    item = body(c.get("/items/1"))
    if item.get("photo") != "photos/1.png":
        raise Fail("the photo is saved, but GET /items/1 does not know it. Set the item's photo field to the path.",
                   '"photo": "photos/1.png"', f'"photo": {json.dumps(item.get("photo"))}')
    r = send(2, "bag.jpg", _jpeg(500), "image/jpeg")
    if r.status_code not in (200, 201) or body(r).get("saved_as") != "photos/2.jpg":
        raise Fail("a JPEG for item 2 should be saved as photos/2.jpg. PHOTO_TYPES gives the ending for each type.", "photos/2.jpg",
                   f"{r.status_code} {show(body(r))}"[:200])
    want = {"item_id": 2, "filename": "bag.jpg", "saved_as": "photos/2.jpg", "size": 500}
    if enough(want, body(r)) != want:
        raise Fail(f"the first upload was answered well, but not the second one, bag.jpg for item 2. {differs(want, enough(want, body(r)))}", show(want), show(body(r)))
    limit = 2 * 1024 * 1024
    r = send(2, "exact.jpg", _jpeg(limit), "image/jpeg")
    if r.status_code == 413:
        raise Fail("a photo of exactly 2 MB was refused, and only more than that is too large. MAX_PHOTO_BYTES has the number: 2 * 1024 * 1024 = 2097152 bytes.", "200", "413")
    by_type = " The name of a file proves nothing. The type that the client states is in photo.content_type."
    for name, data, says, status, why, more in (
            ("notes.txt", b"hello", "text/plain", 415, "a text file", ""),
            ("photo.png", b"hello", "text/plain", 415, "a text file that is called photo.png", by_type),
            ("shelf.gif", b"GIF89a" + b"0" * 60, "image/gif", 415, "a GIF", " Its type is image/gif, and the desk takes only the types that are keys of PHOTO_TYPES."),
            ("huge.png", _png(limit + 1), "image/png", 413, "a PNG over 2 MB", ""),
            ("huge.jpg", _jpeg(limit + 1), "image/jpeg", 413, "a JPEG over 2 MB", "")):
        try:
            r = send(1, name, data, says)
        except Crash as crash:
            if not isinstance(crash.error, KeyError):
                raise
            raise Crash(f"uploading {why}", crash.error, f" PHOTO_TYPES has no key {says}. Look first whether the type is there, and answer {status} when it is not.")
        if r.status_code != status:
            raise Fail(f"uploading {why} should be refused with {status}.{more}", str(status), f"{r.status_code} {show(body(r))}"[:200])
    if on_disk("photos/1.png") != _png(1000):
        raise Fail("a photo over 2 MB was refused with 413, but it replaced the good one in photos/1.png. Check first, save last.",
                   "the photo of 1000 bytes", "the refused one")
    after = body(c.get("/items/1")).get("photo")
    if after != "photos/1.png" or on_disk("photos/1.jpg") is not None:
        raise Fail("a JPEG over 2 MB was refused with 413, but it left something behind: " + (
            f"item 1 now says that its photo is {show(after)}." if after != "photos/1.png" else "it lies in photos/1.jpg.") + " Check first, and change the item and "
            "the folder last.", "photos/1.png, and no photos/1.jpg", show(after))
    r = send(1, "umbrella.html", _png(1000), "image/png")  # a route may refuse this one, but it must not save it as a web page
    if r.status_code in (200, 201) and body(r).get("saved_as") != "photos/1.png":
        raise Fail(f"a PNG that the client calls umbrella.html was saved as {show(body(r).get('saved_as'))}. The ending came from the client's name, so the "
                   "client decides what kind of file lies on your server. PHOTO_TYPES has the right ending for each type.", "photos/1.png",
                   show(body(r).get("saved_as")))
    r = send(99, "a.png", _png(100), "image/png")
    expect(r, 404, "a photo for item 99")
    if on_disk("photos/99.png") is not None:
        raise Fail("item 99 does not exist, and its photo was saved all the same. Check first, save last.", "no file", "photos/99.png")
    expect(send(1, "a.png", _png(100), "image/png", "picture"), 422, "an upload whose field is not called photo")
    return "An UploadFile with its checks: type, size, and a predictable name on disk. Never trust the client's name."


def ch10_desk_header():
    mod = load("10-files")
    c = client_for(mod)
    form = {"title": "red scarf", "station": "University"}
    try:
        r = c.post("/items", data=form)
    except Crash as crash:
        if "NoneType" not in str(crash.error):
            raise
        raise Crash("POST /items without the header", crash.error, " Without the header, your parameter is None. Look at that first, and answer 401.")
    logged = lambda: len(mod.FOUND) > 2  # noqa: E731
    if r.status_code in (200, 201) and (logged() or r.status_code == 201 and isinstance(body(r), dict) and "status_code" not in body(r) and "detail" not in body(r)):
        raise Fail("POST /items without an X-Desk-Key header was accepted. Anyone could log items; answer 401.", "401",
                   str(r.status_code))
    if r.status_code in (200, 201):  # nothing was logged: the refusal is there, but as an ordinary answer
        raise Fail(f"POST /items without an X-Desk-Key header logged nothing, and that is right, but the status says {r.status_code}, so the desk thinks that all "
                   "is well. " + ("The body is the HTTPException itself: it was given back with return. " if isinstance(body(r), dict) and "status_code" in body(r) else "")
                   + "An error is raised: raise HTTPException(status_code=..., detail=...).", "401", f"{r.status_code} {show(body(r))}"[:300])
    first = (body(r).get("detail") or [{}])[0] if r.status_code == 422 and isinstance(body(r), dict) else {}
    if isinstance(first, dict) and (first.get("loc") or [""])[0] == "header":
        raise Fail("POST /items without the header gave 422: a header parameter without a default is required, so FastAPI refuses the "
                   "request before your code runs. Give it the default None, and answer 401 yourself.", "401", f"422 {show(body(r))}"[:300])
    if isinstance(first, dict) and (first.get("loc") or [""])[0] == "query":
        raise Fail(f"POST /items without the header gave 422: FastAPI looks for {first['loc'][-1]} after the ?, not in the headers. Annotated[..., Header()] says "
                   "where a value comes from, and the default None lets your own code answer 401.", "401", f"422 {show(body(r))}"[:300])
    expect(r, 401, "POST /items without X-Desk-Key")
    if not isinstance(body(r), dict) or not body(r).get("detail"):
        raise Fail('the status 401 is right, but the body has no "detail" that tells the desk what is wrong. HTTPException writes it for you, from detail=.',
                   '{"detail": "..."}', show(body(r)))
    for key, what in (("guess", "a wrong key"), ("riverside", "the key riverside, which is only a part of the right one"), ("", "an empty key"),
                      (mod.DESK_KEY.upper(), "the right key in capitals")):
        r = c.post("/items", data=form, headers={"X-Desk-Key": key})
        more = "" if key == "guess" or r.status_code == 401 else " Only one text opens the desk: compare the whole key with DESK_KEY."
        if r.status_code in (200, 201):
            raise Fail(f"POST /items with {what} was accepted, but it should give 401.{more}", "401", f"{r.status_code} {show(body(r))}")
        expect(r, 401, f"POST /items with {what}")
    r = c.post("/items", data=form, headers={"X-Desk-Key": mod.DESK_KEY})
    if r.status_code == 401:
        params = mod.app.openapi()["paths"]["/items"]["post"].get("parameters", [])
        names = [p["name"] for p in params if p.get("in") == "header"]
        if names and "x-desk-key" not in [n.lower() for n in names]:
            raise Fail(f"the right key in X-Desk-Key still gives 401: your route reads the header {names[0]}. The parameter's name decides "
                       "which header is read, with hyphens for underscores.", "x-desk-key", names[0])
        loose = [p["name"] for p in params if p.get("in") == "query"]
        if not names and loose:
            raise Fail(f"the right key in X-Desk-Key still gives 401: FastAPI looks for {loose[0]} after the ?, not in the headers. "
                       "Annotated[..., Header()] says where a value comes from.", "a header parameter", "a query parameter")
        if c.post("/items", data={**form, "x_desk_key": mod.DESK_KEY}).status_code == 201:
            raise Fail("the right key in X-Desk-Key still gives 401: your route looks for x_desk_key among the fields of the form. Form() says that a value comes "
                       "from there, and Header() that it comes from a header.", "a header parameter", "a form field")
        raise Fail(f'the right key, {mod.DESK_KEY}, gives 401 too. Compare the header with the variable DESK_KEY, without quotes around its name, and refuse only when '
                   "the two differ.", "201", f"401 {show(body(r))}")
    expect(r, 201, "POST /items with the right key")
    if not isinstance(body(r), dict) or body(r).get("title") != "red scarf":
        raise Fail("with the right key, the item should be logged from the form fields.", "red scarf", show(body(r)))
    if len(mod.FOUND) != 3:
        raise Fail("the refused requests logged an item all the same. Compare the key before you store anything.",
                   "3 items", f"{len(mod.FOUND)} items")
    return "A header parameter: x_desk_key in Python, X-Desk-Key on the wire. FastAPI translated the underscores."


# ---------------------------------------------------------------- Part 3: structure and data

def _swapped(mod, dep, stand_in, ask):
    """Runs `ask` while FastAPI uses `stand_in` for the dependency `dep`: only a route that really depends on it notices."""
    mod.app.dependency_overrides[dep] = stand_in
    try:
        return ask()
    finally:
        mod.app.dependency_overrides.pop(dep, None)


def _teapot():
    from fastapi import HTTPException
    raise HTTPException(status_code=418, detail="the stand-in was called")


def ch11_pagination_dep():
    mod = load("11-dependencies")
    c = client_for(mod)

    def page(path, key, rows, what):
        r = c.get(path)
        expect(r, 200, f"GET {path}")
        want = {key: rows}
        got = enough(want, body(r))
        if got != want:
            cut = isinstance(got, dict) and "offset=1&limit=2" in path and got.get(key) == mod.REPORTS[1:2]
            raise Fail(f"GET {path} {what} " + (
                "Yours stops at position 2. The second number of a slice is a position, not a count: offset plus limit." if cut else differs(want, got)), show(want), show(body(r)))

    page("/reports?offset=1&limit=2", "reports", mod.REPORTS[1:3],
         "should page like /items: from offset on, at most limit reports. Use your paginate dependency in both routes.")
    for path in ("/reports?limit=0", "/reports?limit=21", "/items?limit=0", "/reports?offset=-1"):
        r = c.get(path)
        if r.status_code == 200:
            raise Fail(f"GET {path} gave status 200, but it should be 422. The rules stand in the parameters of paginate, and FastAPI looks at them when it calls paginate "
                       "itself, through Depends.", "422", f"200 {show(body(r))}")
        expect(r, 422, f"GET {path}")
    page("/items?offset=2&limit=2", "items", list(mod.FOUND.values())[2:4], "should still give items 3 and 4.")
    if enough({"reports": 0}, body(c.get("/reports"))) != {"reports": mod.REPORTS}:
        raise Fail("GET /reports without anything after the path should start at the first report and show up to 10: give offset the "
                   "default 0 and limit the default 10.", "4 reports", show(body(c.get("/reports"))))
    for i in range(5, 26):  # longer lists, so that the default of 10 and the biggest limit of 20 can be seen
        mod.REPORTS.append({"id": i, "title": f"lost glove {i}"})
        mod.FOUND.setdefault(i, {"id": i, "title": f"glove {i}", "logged_at": "Airport"})
    for key, rows in (("items", list(mod.FOUND.values())), ("reports", mod.REPORTS)):
        page(f"/{key}", key, rows[:10], f"without a limit should show 10 of the 25 {key}.")
        page(f"/{key}?limit=1", key, rows[:1], "should show one: 1 is the smallest limit.")
        page(f"/{key}?limit=20", key, rows[:20], "should show 20: that is the biggest limit.")
        page(f"/{key}?offset=0", key, rows[:10], "should start at the first one: 0 is the smallest offset.")
    if not callable(getattr(mod, "paginate", None)):
        raise Fail("both routes page now, but there is no function called paginate: write the paging once, as a "
                   "dependency, and use it with Depends in both.")
    for path in ("/items", "/reports"):
        r = _swapped(mod, mod.paginate, _teapot, lambda: c.get(path))
        if r.status_code != 418:
            raise Fail(f"GET {path} pages, but not with paginate: it still has its own copy of the rules. Take the result of paginate as "
                       "a parameter, with Depends, and remove offset and limit from the route.", "paginate, asked for with Depends",
                       f"GET {path} never called it")
    return "One dependency, two routes: the paging rules live in one place, and /docs lists them on both."


def ch11_desk_dep():
    mod = load("11-dependencies")
    c = client_for(mod)
    r = c.delete("/items/1")
    if r.status_code == 204 and callable(getattr(mod, "require_desk", None)) and _swapped(mod, mod.require_desk, _teapot,
                                                                                          lambda: c.delete("/items/2")).status_code == 418:
        import inspect
        returns = "return HTTPException" in inspect.getsource(mod.require_desk)
        raise Fail("DELETE /items/1 without a desk key removed the item, although require_desk runs before it. So require_desk does not stop the request. " + (
            "It gives the HTTPException back with return, and only raise ends the request." if returns else
            "Without the header, its parameter is None, and None is not in DESK_KEYS either: that has to end with the 401 too."), "401", "204")
    if r.status_code == 204:
        raise Fail("DELETE /items/1 without a desk key removed the item. Anyone could empty the shelf: add "
                   "dependencies=[Depends(require_desk)] to the DELETE route.", "401", "204")
    if r.status_code == 422 and "x-desk-key" in r.text.lower():
        raise Fail("DELETE /items/1 without X-Desk-Key gave 422: a header without a default is required, so FastAPI refuses the request before require_desk "
                   "runs. Give the header the default None. Then require_desk runs, and answers 401 itself.", "401", f"422 {show(body(r))}"[:300])
    expect(r, 401, "DELETE /items/1 without X-Desk-Key")
    for wrong, why in (("guess", "a wrong key"), ("", "an empty key"), ("airport-desk", "a part of a key"), ("Airport", "the name of a station in place of a key")):
        r = c.delete("/items/1", headers={"X-Desk-Key": wrong})
        if r.status_code == 204:
            raise Fail(f'DELETE /items/1 with {why}, "{wrong}", removed the item. Only a whole key that stands in DESK_KEYS opens the door.', "401", "204")
        expect(r, 401, f"DELETE /items/1 with {why}")
    r = c.get("/items")
    if r.status_code == 401:
        raise Fail("GET /items without a desk key gave 401. Everybody may read the lists: only DELETE /items/{item_id} and POST /items ask for a desk. Does the guard stand "
                   "on the whole app?", "200", f"401 {show(body(r))}")
    if 1 not in mod.FOUND:
        raise Fail("DELETE /items/1 answered 401, but item 1 is gone all the same. The guard has to stop the route before it runs.",
                   "item 1 still there", "item 1 deleted")
    key = next(iter(mod.DESK_KEYS))
    r = c.delete("/items/1", headers={"X-Desk-Key": key})
    params = mod.app.openapi()["paths"].get("/items/{item_id}", {}).get("delete", {}).get("parameters", [])
    loose, names = ([p["name"] for p in params if p.get("in") == place] for place in ("query", "header"))
    if r.status_code == 401 and names and "x-desk-key" not in [n.lower() for n in names]:
        raise Fail(f"DELETE /items/1 gave 401 with a real desk key too: require_desk reads the header {names[0]}. The parameter's name decides which header is "
                   "read, with hyphens for underscores.", "x-desk-key", names[0])
    if r.status_code == 401 and loose:
        raise Fail(f"DELETE /items/1 gave 401 with a real desk key too: FastAPI looks for {loose[0]} after the ?, not in the headers. Header(), inside "
                   "Annotated, says where a value comes from.", "204", "401")
    expect(r, 204, "DELETE /items/1 with a desk key")
    r = c.delete("/items/99", headers={"X-Desk-Key": key})
    if r.status_code != 404:
        raise Fail(f"DELETE /items/99 with a desk key gave {r.status_code}. There is no item 99: the 404 of the route stays as it was, and the guard comes before it.", "404",
                   f"{r.status_code} {show(body(r))}")
    expect(c.post("/items", json={"title": "red scarf"}), 401, "POST /items without X-Desk-Key")
    r = c.post("/items", json={"title": "red scarf"}, headers={"X-Desk-Key": "airport-desk-2"})
    expect(r, 201, "POST /items with the Airport desk's key")
    if body(r).get("logged_at") != "Airport":
        raise Fail("an item logged with the Airport desk's key should say logged_at Airport: use the station the "
                   "dependency gives back.", "Airport", show(body(r).get("logged_at")))
    r = c.post("/items", json={"title": "red scarf"}, headers={"X-Desk-Key": "riverside-desk-7"})
    if mod.DESK_KEYS.get("riverside-desk-7") == "Riverside" and (r.status_code != 201 or body(r).get("logged_at") != "Riverside"):
        raise Fail("an item logged with the Riverside desk's key should say logged_at Riverside. DESK_KEYS has the station of every key: is one of them written into your "
                   "code?", "Riverside", show(body(r).get("logged_at") if r.status_code == 201 else body(r)))
    if not callable(getattr(mod, "require_desk", None)):
        raise Fail("there is no function called require_desk: write the key check once, as a dependency.")
    r = _swapped(mod, mod.require_desk, _teapot, lambda: c.delete("/items/2", headers={"X-Desk-Key": key}))
    if r.status_code != 418:
        raise Fail("DELETE /items/{item_id} checks the key, but not with require_desk. Put the dependency into its decorator.",
                   "require_desk, asked for with Depends", "DELETE never called it")
    r = _swapped(mod, mod.require_desk, lambda: "Testville", lambda: c.post("/items", json={"title": "red scarf"}))
    if r.status_code == 401:
        raise Fail("POST /items still checks the key by hand as well. Remove that check, so that the rule stands only in require_desk.",
                   "one check, in require_desk", "a second one in log_found_item")
    if body(r).get("logged_at") != "Testville":
        raise Fail("POST /items should take the station that require_desk gives back, and write it into logged_at.",
                   "what require_desk gives back", show(body(r).get("logged_at")))
    return "A dependency that guards and gives back a value: one check for every route that needs a desk."


def ch12_create_found():
    mod = load("12-database")
    c = client_for(mod)
    r = c.post("/items", json={"title": "red scarf", "station": "University"})
    if r.status_code == 405:
        raise Fail("there is no POST /items route yet.", "201", "405")
    expect(r, 201, "POST /items")
    got = body(r)
    if got == {}:
        raise Fail("POST /items saved something, but answered with an empty object. After a commit the row forgets its values: read them "
                   "back with session.refresh before you give it back.", '{"id": 1, ...}', "{}")
    if not isinstance(got, dict) or not isinstance(got.get("id"), int):
        raise Fail("POST /items should give back the saved item with the id the database gave it. Give back the Item row, after "
                   "session.commit and session.refresh.", '{"id": 1, ...}', show(got))
    want = {"id": got["id"], "title": "red scarf", "station": "University", "status": "held"}
    if enough(want, got) != want:
        raise Fail(f"POST /items should give back the saved row. {differs(want, enough(want, got))}", show(want), show(got))
    r = c.post("/items", json={"title": "ab", "station": "University"})
    if r.status_code == 201:
        raise Fail("POST /items accepted a title of 2 characters. The rules stand in ItemCreate: take that as the body. Item, the table "
                   "model, does not check what comes in.", "422", f"201 {show(body(r))}")
    expect(r, 422, "POST /items with a title of 2 characters")
    import sqlite3
    if not os.path.exists("lostdesk.db"):
        raise Fail("there is no lostdesk.db file after a POST: the item was not saved to the database.")
    rows = sqlite3.connect("lostdesk.db").execute("select title, station from item").fetchall()
    if ("red scarf", "University") not in rows:
        raise Fail("the item table in lostdesk.db does not have the scarf: add it to the session and commit.",
                   "red scarf", show(rows))
    if len(rows) != 1:
        raise Fail(f"one good POST /items, and the item table in lostdesk.db has {len(rows)} rows. One item is one row: add it once.", "1 row", show(rows))

    def second(title, station, what):
        r = c.post("/items", json={"title": title, "station": station})
        expect(r, 201, f"POST /items with {what}")
        want = {"title": title, "station": station, "status": "held"}
        if enough(want, body(r)) != want:
            raise Fail(f"POST /items with {what} should give back this row. {differs(want, enough(want, body(r)))}", show(want), show(body(r)))
        return body(r).get("id")

    ids = [got["id"], second("child's water bottle", "King's Gate", "a second item, with an apostrophe in its title")]
    db = sqlite3.connect("lostdesk.db")
    there = [row[0] for row in db.execute("select id from item order by id")]
    if len(there) != 2 or ids[0] == ids[1]:
        raise Fail(f"two items were posted, and the item table has {len(there)} {'row' if len(there) == 1 else 'rows'}, with the ids {show(there)}. The database chooses a new "
                   "id for every row: leave the id out when you make the row.", "2 rows with two ids", show(there))
    db.execute("delete from item where id = ?", (ids[0],))  # an owner came: from now on the number of rows is not the biggest id
    db.commit()
    db.close()
    second("green cap", "Airport", "one more item, after another one was collected")
    return "A row in a real database file: it survives a restart, and SQLite chose the id."


def ch12_read_found():
    mod = load("12-database")
    c = client_for(mod)
    with mod.Session(mod.engine) as session:
        for title, station in (("black umbrella", "Riverside"), ("blue cap", "Airport"), ("silver phone", "Tech Park")):
            session.add(mod.Item(title=title, station=station))
            session.commit()
        session.delete(session.get(mod.Item, 2))  # so the id is not the place in the list
        session.commit()
    for rid, title, station in ((1, "black umbrella", "Riverside"), (3, "silver phone", "Tech Park")):
        r = c.get(f"/items/{rid}")
        if r.status_code == 404 and isinstance(body(r), dict) and body(r).get("detail") == "Not Found":
            raise Fail("there is no GET /items/{item_id} route yet.", "200", "404")
        expect(r, 200, f"GET /items/{rid} (the table has the rows 1 and 3)")
        want = {"id": rid, "title": title, "station": station, "status": "held"}
        got = body(r)
        if enough(want, got) != want:
            raise Fail(f"GET /items/{rid} should give back this row from the database. " + (
                "Yours is a result with rows in it, as session.exec gives one: .first() takes one row out." if isinstance(got, dict) and any(k.startswith("_") for k in got) else
                differs(want, enough(want, got))), show(want), show(got))
    try:
        r = c.get("/items/999999")
    except Crash as e:
        if "gave back None" in e.message:
            raise Fail("there is no item 999999, so session.get gives None, and your route gave that back. Look for None first, and answer "
                       "404.", "404", "500 Internal Server Error")
        raise
    expect(r, 404, "GET /items/999999")
    expect(c.get("/items/2"), 404, "GET /items/2 (the row was deleted, and rows 1 and 3 are still there)")
    return "session.get by primary key, and a 404 when the row is not there: the database is now the shelf."


def _seed(mod, items):
    with mod.Session(mod.engine) as session:
        for title, category, station in items:
            session.add(mod.Item(title=title, category=category, station=station))
        session.commit()


SEED = [("black umbrella", "umbrella", "Riverside"), ("silver phone", "phone", "Tech Park"),
        ("green umbrella", "umbrella", "Airport"), ("bunch of keys", "keys", "Riverside")]


def _selects(engine, ask):
    """The SELECT statements that reach the database while ask() runs."""
    from sqlalchemy import event
    seen = []

    def note(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            seen.append(" ".join(statement.split()))

    event.listen(engine, "before_cursor_execute", note)
    try:
        ask()
    finally:
        event.remove(engine, "before_cursor_execute", note)
    return seen


def ch13_filter_db():
    mod = load("13-crud")
    c = client_for(mod)
    _seed(mod, SEED + [("blue backpack", "bag", "Airport")])

    def titles(path):
        r = c.get(path)
        expect(r, 200, f"GET {path}")
        return [i.get("title") for i in body(r)] if isinstance(body(r), list) else body(r)

    everything = [t for t, _, _ in SEED] + ["blue backpack"]
    for path, want, why in (
            ("/items", everything, "Without a filter, every item comes back: add a where only for a filter that was given."),
            ("/items?station=Riverside", ["black umbrella", "bunch of keys"], "Only the items of that station. where gives back a new "
             "query, so store what it gives."),
            ("/items?q=umbrella", ["black umbrella", "green umbrella"], "The text of q may stand anywhere in the title, so the title "
             "has to contain it, not be equal to it."),
            ("/items?q=umbrella&station=Airport", ["green umbrella"], "When both filters are given, both count: two where calls, one "
             "after the other, become an AND.")):
        got = titles(path)
        if got != want:
            raise Fail(f"GET {path} should give back {', '.join(want)}. {why}", show(want), show(got))
    _seed(mod, [("child's umbrella", "umbrella", "King's Gate"), ("pocket parasol", "umbrella", "Airport Terminal 2"), ("umbrella stand", "furniture", "Old Market")])
    for path, want, why in (
            ("/items?q=umbrella", ["black umbrella", "green umbrella", "child's umbrella", "umbrella stand"], "The pocket parasol has this word only in its category, and q "
             "looks at the title, from its first letter to its last."),
            ("/items?q=ack", ["black umbrella", "blue backpack"], "The text of q may stand in the middle of a word."),
            ("/items?q=UMBRELLA", ["black umbrella", "green umbrella", "child's umbrella", "umbrella stand"], "Capitals do not matter, as in the example of the step."),
            ("/items?q=child's", ["child's umbrella"], "An apostrophe is a sign like any other."),
            ("/items?station=King's%20Gate", ["child's umbrella"], "An apostrophe is a sign like any other."),
            ("/items?station=Airport", ["green umbrella", "blue backpack"], "Airport Terminal 2 is another station.")):
        got = titles(path)
        if got != want:
            raise Fail(f"with three more items in the table, GET {path} should give back {', '.join(want)}. {why}", show(want), show(got))
    path = "/items?q=umbrella&station=Airport"
    sent = _selects(mod.engine, lambda: titles(path))
    if not any(" where " in s.lower() for s in sent):
        raise Fail(f"GET {path} gives the right item, but the query that reached the database had no WHERE. So the database sent every "
                   "row, and Python did the filtering. Put the filters into the query instead.", "a SELECT with a WHERE",
                   "; ".join(sent) or "no SELECT")
    path = "/items?q=umbrella&offset=1&limit=1"
    if titles(path) != ["green umbrella"]:
        raise Fail(f"GET {path} should give the second umbrella: offset and limit count what is left after the filters. Put every "
                   "filter into the query before it is sent.", "green umbrella", show(titles(path)))
    return "Filters in SQL: the database does the searching, and sends back only the rows that match."


def ch13_update_db():
    mod = load("13-crud")
    c = client_for(mod)
    _seed(mod, SEED)
    try:
        r = c.patch("/items/2", json={"status": "returned"})
    except Crash as crash:
        says = str(crash.error)
        more = (" In this chapter, find needs two things: the session first, and then the id." if says.startswith("find() missing") else
                " In this chapter, find takes the session first, and then the id." if "'int' object has no attribute 'get'" in says else
                " A row is not a dictionary: its method for this is called sqlmodel_update." if "has no attribute 'update'" in says else
                " Give back the row that you changed, not what the client sent." if type(crash.error).__name__ == "ResponseValidationError" else "")
        if more:
            raise Crash("PATCH /items/2", crash.error, more)
        raise
    if r.status_code == 405:
        raise Fail("there is no PATCH /items/{item_id} route yet.", "200", "405")
    expect(r, 200, "PATCH /items/2")
    want = {"id": 2, "title": "silver phone", "category": "phone", "station": "Tech Park", "status": "returned"}
    got = enough(want, body(r))
    if got == want | {"status": "held"}:
        raise Fail("PATCH /items/2 with a new status gave back the row as it was before. Is the change saved? session.add and session.commit come before "
                   "session.refresh, which reads the row again from the database.", show(want), show(body(r)))
    if got != want:
        raise Fail(f"PATCH /items/2 with only a status should change only the status. {differs(want, got)}", show(want), show(body(r)))
    r = c.get("/items/2")
    if body(r).get("status") != "returned":
        raise Fail("after the PATCH, GET /items/2 still shows the old status: commit the change.", "returned", show(body(r)))
    for item_id, (title, _, _) in enumerate(SEED, 1):
        got = body(c.get(f"/items/{item_id}"))
        if item_id != 2 and (got.get("status"), got.get("title")) != ("held", title):
            raise Fail(f"after PATCH /items/2, item {item_id} has changed too. Only the row with the id from the path should change.", show({"title": title, "status": "held"}), show(got))
    three = {"title": "two keys", "category": "other", "station": "Airport"}
    want = {"id": 4, "status": "held", **three}
    r = c.patch("/items/4", json=three)
    expect(r, 200, "PATCH /items/4")
    if enough(want, body(r)) != want:
        raise Fail(f"PATCH /items/4 with {show(three)} should change these three fields. Every field of ItemUpdate can be sent, not only "
                   f"the status. {differs(want, enough(want, body(r)))}", show(want), show(body(r)))
    r = c.patch("/items/4", json={})
    expect(r, 200, "PATCH /items/4 with {}")
    if enough(want, body(r)) != want or enough(want, body(c.get("/items/4"))) != want:
        raise Fail("PATCH /items/4 with an empty object, {}, sends no field, so it should change nothing.", show(want), show(body(r)))
    for item_id, (title, _, _) in ((1, SEED[0]), (3, SEED[2])):
        if body(c.get(f"/items/{item_id}")).get("title") != title:
            raise Fail(f"after PATCH /items/2 and /items/4, item {item_id} has changed too. Only the row with that id should change.", title,
                       show(body(c.get(f"/items/{item_id}"))))
    r = c.patch("/items/2", json={"title": "ab"})
    if r.status_code == 200:
        raise Fail("PATCH /items/2 accepted a title of 2 characters. The rules stand in ItemUpdate: take that as the body.", "422",
                   f"200 {show(body(r))}")
    expect(r, 422, "PATCH /items/2 with a title of 2 characters")
    expect(c.patch("/items/999", json={"status": "returned"}), 404, "PATCH /items/999")
    if "ItemPublic" not in _response_schema(mod, "/items/{item_id}", method="patch"):
        shape = re.findall(r"schemas/(\w+)", _response_schema(mod, "/items/{item_id}", method="patch"))
        raise Fail("PATCH works, " + (f"and /docs says that it gives back {shape[0]}. " if shape else "but it does not say what it gives back: /docs shows no shape for its answer. ") +
                   "Give the function ItemPublic as its return type, like the other routes.", "ItemPublic", shape[0] if shape else "nothing")
    return "sqlmodel_update with exclude_unset, then commit: a partial update that the database keeps."


def _unused_imports(path, names):
    """Which of these names does the file import and never use?"""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    there = [a.asname or a.name for n in tree.body if isinstance(n, ast.ImportFrom) for a in n.names]
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    return [n for n in there if n in names and n not in used]


def ch14_reports_router():
    mod = load("14-bigger-app", "app.main")
    c = client_for(mod)
    try:
        reports = importlib.import_module("app.routers.reports")
    except ModuleNotFoundError as e:
        if e.name != "app.routers.reports":
            raise Fail(f"app/routers/reports.py could not be loaded: {e}.")
        near = sorted(os.path.relpath(os.path.join(d, f)) for d, _, files in os.walk("app") for f in files if re.fullmatch(r"reports?\.py", f, re.I))
        raise Fail("there is no app/routers/reports.py yet. " + (f"There is {near[0]}: the name and the folder have to be exactly app/routers/reports.py." if near else
                                                                 "Move the report routes there, on a router of their own."))
    if not hasattr(reports, "router"):
        raise Fail("app/routers/reports.py has no variable called router. Make one, as items.py does.")

    def named(path):  # {number} does the same work as {report_id}
        return re.sub(r"\{[^}]*\}", "{report_id}", path)

    moved = {(m, named(getattr(r, "path", ""))) for r in reports.router.routes for m in (getattr(r, "methods", None) or ())}
    twice = sorted(p for _, p in moved if p.startswith("/reports/reports"))
    if twice:
        raise Fail(f"a route in reports.py answers {twice[0]}. The prefix goes in front of every path in the router, so write only what comes "
                   "after /reports.", "/reports", twice[0])
    spec = {named(path): routes for path, routes in c.get("/openapi.json").json()["paths"].items()}
    if moved and not any(p.startswith("/reports") for _, p in moved):
        if not any(p.startswith("/reports") for p in spec):
            raise Fail("the routes in reports.py do not start with /reports. Give the router that prefix, as items.py does.", "/reports",
                       show(sorted(p for _, p in moved)))
        moved = {(m, "/reports" + p) for m, p in moved}  # the prefix comes from include_router in main.py: the app answers the same
    for route in (("POST", "/reports"), ("GET", "/reports"), ("GET", "/reports/{report_id}")):
        if route not in moved and (route[0], route[1] + "/") in moved:
            raise Fail(f"your route is {route[0]} {route[1]}/, with a slash at the end. A request for {route[1]} then gets only a 307, a redirect to the "
                       "address with the slash. " + ('Write "" instead of "/" behind the method: the prefix is the whole path already.' if route[1] == "/reports"
                                                     else "Take the last slash away."), " ".join(route), f"{' '.join(route)}/")
        if route not in moved:
            raise Fail(f"{' '.join(route)} is not in app/routers/reports.py yet. Three routes have to move.", " ".join(route),
                       show(sorted(" ".join(m) for m in moved)) if moved else "no routes in reports.py")
    left = sorted(f"{m} {r.path}" for r in mod.app.routes if getattr(r, "path", "").startswith("/reports") for m in r.methods)
    if left:
        raise Fail(f"{left[0]} is in reports.py now, but the old copy still stands in main.py. Remove the old report routes there.",
                   "no report routes in main.py", ", ".join(left))
    if "/reports/reports" in spec:
        raise Fail("the app answers at /reports/reports. Your router has its prefix already, and include_router puts one more in front of it: one of the two is enough.",
                   "/reports", "/reports/reports")
    if "/reports" not in spec:
        raise Fail("app/routers/reports.py is ready, but the app does not know it: GET /reports gives 404. Include its router in main.py.",
                   "a route /reports", "404")
    if "/items" not in spec:
        raise Fail("/reports is there, but /items is gone. main.py has to include both routers.", "/items and /reports", show(sorted(spec)))
    tidy = []
    for path, method in (("/reports", "get"), ("/reports", "post"), ("/reports/{report_id}", "get")):
        tags = spec[path][method].get("tags")
        if not tags or set(tags) != {"reports"}:
            raise Fail(f"{method.upper()} {path} " + (
                "has no tag, so /docs shows it under default. Give the router the tag reports, as the router in items.py has its own." if not tags else
                f"has the tag {', '.join(tags)}, and it should be reports, in small letters."), '["reports"]', show(tags) if tags else "no tag")
        if len(tags) > 1 and not tidy:  # given on the router and once more: the routes work, and one place is enough
            tidy.append("the tag reports is given more than once, and the one on the router is enough for every route")
    r = c.post("/reports", json={"title": "grey laptop bag", "station": "Tech Park", "contact": "98200 11111"})
    if r.status_code == 422 and "category" in r.text:
        raise Fail("POST /reports asks for a category now, and only an item has one. Was reports.py made from a copy of items.py? The three functions are the ones that "
                   "stood in main.py, with ReportCreate, Report and ReportPublic.", "201", f"422 {show(body(r))}"[:300])
    expect(r, 201, "POST /reports")
    if "contact" in body(r):
        raise Fail("POST /reports shows the contact now. Move the function as it was, with ReportPublic after the arrow.", "no contact",
                   show(body(r)))
    want = {"id": body(r)["id"], "title": "grey laptop bag", "station": "Tech Park", "status": "open"}
    for path, answer in ((f"/reports/{want['id']}", want), ("/reports", [want])):
        r = c.get(path)
        expect(r, 200, f"GET {path}")
        if body(r) != answer:
            raise Fail(f"GET {path} should give the same answer as before the move. {differs(answer, body(r))}", show(answer), show(body(r)))
    try:
        r = c.get("/reports/999")
    except Crash as crash:
        raise Crash("GET /reports/999", crash.error, " There is no report 999, and before the move this gave 404. Move the lines with HTTPException too.")
    expect(r, 404, "GET /reports/999")
    unused = _unused_imports("app/main.py", ("HTTPException", "status", "select", "SessionDep", "Report", "ReportCreate", "ReportPublic"))
    if unused:
        tidy.append(f"main.py still imports {', '.join(unused)}, and does not need {'it' if len(unused) == 1 else 'them'} any more")
    return "A router per subject, included with a prefix and a tag: main.py stays short however much Lostdesk grows." + (
        f" ({'One thing is' if len(tidy) == 1 else 'Two things are'} left to tidy up: {'; '.join(tidy)}.)" if tidy else "")


def ch14_app_metadata():
    mod = load("14-bigger-app", "app.main")
    c = client_for(mod)
    for name in ("title", "version", "summary"):
        given = getattr(mod.app, name, None)
        if given is not None and not isinstance(given, str):
            raise Fail(f"the {name} of the app is {show(given)}, and not a text. It needs quotes around it{', because 1.0.0 is no number' if name == 'version' else ''}.",
                       f"a text for {name}", f"{type(given).__name__} {given}")
    info = c.get("/openapi.json").json()["info"]
    with open("app/main.py", encoding="utf-8") as f:
        apps = [n.lineno for n in ast.parse(f.read()).body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "app" for t in n.targets)]
    for name, want in (("title", "Lostdesk"), ("version", "1.0.0")):
        if info.get(name) != want:
            raise Fail(f"the {name} at the top of /docs should be {want}. It is an argument of FastAPI(...)." + (
                f" main.py makes the app twice, in lines {' and '.join(map(str, apps))}, and only the last one counts." if len(apps) > 1 else ""), want, info.get(name))
    if not str(info.get("summary") or "").strip():
        raise Fail("the title and the version are there. Now give the app a summary too: one line that says what this API is for." + (
            " The description that you gave is another thing, a longer text below it." if info.get("description") else ""), "a summary", "no summary")
    expect(c.get("/items"), 200, "GET /items")  # without lifespan=lifespan there would be no tables
    return "Metadata for the people who read /docs: a name, a version, and one line on what Lostdesk is."


# What a database looks like that has run the first migration, 0001_first_tables.py, and nothing else.
_AT_0001 = """
CREATE TABLE item (title VARCHAR(60) NOT NULL, category VARCHAR NOT NULL, station VARCHAR NOT NULL, id INTEGER NOT NULL, status VARCHAR NOT NULL, PRIMARY KEY (id));
CREATE INDEX ix_item_station ON item (station);
CREATE INDEX ix_item_title ON item (title);
CREATE TABLE report (title VARCHAR(60) NOT NULL, station VARCHAR NOT NULL, id INTEGER NOT NULL, contact VARCHAR NOT NULL, status VARCHAR NOT NULL, PRIMARY KEY (id));
CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL, CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num));
INSERT INTO alembic_version VALUES ('0001');
"""


def _columns():
    """{table: [its columns]} of the lostdesk.db in this folder."""
    with contextlib.closing(sqlite3.connect("lostdesk.db")) as db:
        tables = [n for (n,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return {t: [c[1] for c in db.execute(f'PRAGMA table_info("{t}")')] for t in tables}


def _upgrade(which):
    """Types `alembic upgrade head` in this folder, as everybody who gets the project would. An error becomes the last line that it printed."""
    try:
        out = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Fail(f"`alembic upgrade head` on {which} was not done after a minute, so Check stopped it. Does a migration of yours wait for something, or repeat for ever?")
    print(out.stdout + out.stderr)
    if out.returncode == 0:
        return
    said = [x.strip() for x in out.stderr.splitlines() if re.match(r"\s*(FAILED: |[\w.]*(Error|Exception|Exit)\b)", x)]
    why = re.sub(r"^\s*(FAILED: |ERROR +\[[\w.]+\] )", "", said[-1] if said else (out.stderr.strip().splitlines() or ["it ended with an error"])[-1])
    why = re.sub(r"^[\w.]+Error: \((\w+\.)?(\w+)\) ", r"\2: ", why).split("; please specify")[0][:260].rstrip(".")
    place = re.findall(r'File "[^"]*/(migrations/versions/[^"]+)", line (\d+)', out.stderr)
    if place and "Multiple head" not in why:
        why += f" (line {place[-1][1]} of {place[-1][0]})"
    hint = (" The rows that are there already need a value for the new column. What should the database write into them?" if "NOT NULL column" in why else
            " Two files in migrations/versions say that they come after the same one (down_revision), so Alembic does not know which is the last. Keep one of them." if "Multiple head" in why else
            " A file in migrations/versions names a migration in its down_revision that is not there." if "Can't locate revision" in why or "KeyError" in why else
            " Two migrations make the same column. A new database runs them all, one after the other. Is 0001_first_tables.py still as it was?" if "duplicate column" in why else
            " Two migrations make the same table. A new database runs them all, one after the other." if "already exists" in why else
            " A migration needs the import that the others have in their first lines." if re.search(r"name '(sa|op|sqlmodel)' is not defined", why) else "")
    raise Fail(f"`alembic upgrade head` on {which} ended with an error. It says: {why}.{hint}", "the database is changed", why)


def ch14_change_table():
    load("14-bigger-app", "app.main")  # a file that cannot be read says so first
    versions = "migrations/versions"
    if not os.path.isfile("alembic.ini") or not os.path.isdir(versions):
        raise Fail("alembic.ini or the folder migrations/versions is missing in 14-bigger-app. Both came with this chapter, and Alembic needs them.")
    files = sorted(f for f in os.listdir(versions) if f.endswith(".py") and not f.startswith("__"))

    # 1. Last month's database, with rows of Check's own.
    items = [(4, "green raincoat", "clothing", "Old Market", "held"), (7, "silver laptop", "laptop", "Tech Park", "returned"), (31, "brown wallet", "wallet", "Airport", "held")]
    reports = [(2, "black gloves", "University", "98200 33333", "open"), (9, "metro card", "Riverside", "98200 44444", "closed")]
    with contextlib.closing(sqlite3.connect("lostdesk.db")) as db, db:
        db.executescript(_AT_0001)
        db.executemany("INSERT INTO item (id, title, category, station, status) VALUES (?, ?, ?, ?, ?)", items)
        db.executemany("INSERT INTO report (id, title, station, contact, status) VALUES (?, ?, ?, ?, ?)", reports)
    _upgrade("last month's database")
    here = _columns()
    if "item" not in here:
        raise Fail("after `alembic upgrade head`, last month's database has no table item any more. A migration changes a table and leaves its rows where they are.", "the table item, with one more column",
                   f"tables: {', '.join(sorted(here))}")
    if "colour" not in here["item"]:
        first = open(f"{versions}/0001_first_tables.py", encoding="utf-8").read() if "0001_first_tables.py" in files else ""
        elsewhere = [t for t, columns in here.items() if "colour" in columns]
        near = [c for c in here["item"] if c.lower() in ("color", "colours", "colors", "item_colour", "farbe") or c.lower() == "colour"]
        raise Fail("after `alembic upgrade head`, last month's table item still has no column colour. " + (
            "0001_first_tables.py knows a colour now, but last month's database has run that file already, and Alembic runs nothing twice. A change is a new file." if "colour" in first else
            f"The column went into the table {elsewhere[0]}." if elsewhere else
            f"It has a column {near[0]}: the task calls it colour." if near else
            "There is no new file in migrations/versions, so nobody who gets your project can make the change." if len(files) < 2 else
            "Your new migration changes nothing: open the file, and look into its upgrade()." if any(re.search(r"def upgrade\(\)[^:]*:\s*(#[^\n]*\s*|\"\"\"[^\"]*\"\"\"\s*)*pass\b", open(f"{versions}/{f}", encoding="utf-8").read()) for f in files) else
            "Your files in migrations/versions ran, and none of them adds it."),
            "item: title, category, station, id, status, colour", f"item: {', '.join(here['item'])}")
    with contextlib.closing(sqlite3.connect("lostdesk.db")) as db:
        now = db.execute("SELECT id, title, category, station, status FROM item ORDER BY id").fetchall()
        kept = db.execute("SELECT id, title, station, contact, status FROM report ORDER BY id").fetchall() if "report" in here else []
        colours = dict(db.execute("SELECT id, colour FROM item").fetchall())
    if now != items:
        raise Fail(f"last month's database had {len(items)} items, and after `alembic upgrade head` " + (f"it has {len(now)}. The migration must not lose a row." if len(now) != len(items) else
                   "they are not the same any more: a number or a field has changed."), show([list(i) for i in items]), show([list(i) for i in now]))
    if kept != reports:
        raise Fail(f"the items are all there, but the reports are not: last month's database had {len(reports)}, and after `alembic upgrade head` they are not what they were.", show([list(r) for r in reports]),
                   show([list(r) for r in kept]))

    # 2. The app on it: what do people see?
    c = client_for(sys.modules["app.main"])
    try:
        r = c.get("/items/31")
    except Crash as crash:
        text = str(inner(crash.error))
        raise Crash("GET /items/31, an item of last month,", crash.error, " The old rows have no colour, and your model says that there is always one." if "colour" in text and not colours[31] else
                    " Your model and the table do not fit: does the class Item have the colour, too?" if "no such column" in text else "")
    expect(r, 200, "GET /items/31, an item of last month,")
    if "colour" not in body(r):
        raise Fail("the table has the colour now, but GET /items/31 does not show it. What the API gives away stands in ItemPublic.", '"colour" in the answer', show(body(r)))
    if body(r)["colour"] != "not noted":
        got = body(r)["colour"]
        raise Fail("an item of last month should have the colour `not noted`, in exactly these words." + (
            " Nobody has filled the new column of the old rows yet." if got in (None, "") else ""), "not noted", show(got))
    try:
        r = c.get("/items")
    except Crash as crash:
        raise Crash("GET /items", crash.error, " Item 31 of last month has its colour, and another one has none: the migration has to reach every row." if "colour" in str(inner(crash.error)) else "")
    expect(r, 200, "GET /items")
    wrong = [i for i in body(r) if i.get("colour") != "not noted"]
    if wrong:
        raise Fail(f"item 31 has its colour, but item {wrong[0].get('id')} of last month has not. The migration has to reach every row, however many there are.", "not noted", show(wrong[0].get("colour")))

    # 3. New items, and 4. a database that nobody has used yet.
    def new_ones(c, where):
        for sent, want in (({"title": "small rucksack", "category": "bag", "station": "Airport", "colour": "dark red"}, "dark red"),
                           ({"title": "reading glasses", "category": "glasses", "station": "Airport"}, "not noted")):
            what = f"POST /items {'with' if 'colour' in sent else 'without'} a colour{where}"
            r = c.post("/items", json=sent)
            if r.status_code == 422 and "colour" not in sent:
                raise Fail(f"{what} was refused. Nobody has to know the colour: then it is `not noted`.", "201", f"422 {show(body(r))}"[:300])
            expect(r, 201, what)
            if body(r).get("colour") != want:
                raise Fail(f"{what} gave another colour." + (" Does ItemCreate, the model for what comes in, have the colour?" if "colour" in sent and body(r).get("colour") == "not noted" else ""), want,
                           show(body(r).get("colour", "no colour in the answer")))
            again = c.get(f"/items/{body(r)['id']}")
            expect(again, 200, f"GET /items/{body(r)['id']}, the item just made{where},")
            if body(again).get("colour") != want:
                raise Fail(f"{what} answered with the right colour, but it was not saved: GET /items/{body(r)['id']} gives another one.", want, show(body(again).get("colour")))

    new_ones(c, "")
    r = c.get("/reports/9")
    if r.status_code != 404 or has_route(r):
        expect(r, 200, "GET /reports/9, a report of last month,")
    mod = load("14-bigger-app", "app.main")
    _upgrade("a new, empty database")
    fresh = _columns()
    for table in ("item", "report"):
        if table not in fresh:
            raise Fail(f"after `alembic upgrade head`, a new database has no table {table}. A new computer has nothing but your migrations: run one after the other, they have to make all of it.", "item and report",
                       ", ".join(sorted(fresh)) or "no table")
    new_ones(client_for(mod), " on a new database")
    return "A table with a month of work in it has one more column, and not a row is lost. Whoever gets your project types one command: alembic upgrade head."


_REAL_ROWS = {}  # variant: how many items the learner's tests left in the copy's lostdesk.db


def _run_tests(variant, more=""):
    """Runs the learner's tests in a copy of 15-testing whose main.py is the planted variant. Gives back pytest's exit code, its output,
    and how many overrides were still in the app after the last test. more: tests of our own at the end of test_items.py; then only these run."""
    import subprocess
    src = os.path.join(W, "15-testing")
    if not os.path.isdir(os.path.join(src, "tests")):
        raise Fail("15-testing/tests/ is missing from your workspace.")
    dst = os.path.join(tempfile.mkdtemp(prefix=f"lostdesk-tests-{variant}-"), "15-testing")
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.db", ".pytest_cache", ".env"))
    shutil.copy(os.path.join(HERE, "testing", variant, "main.py"), os.path.join(dst, "main.py"))
    what = ["tests"]
    if more:
        what = [f"tests/test_items.py::{name}" for name in re.findall(r"^def (test_\w+)", more, re.M)]
        with open(os.path.join(dst, "tests", "test_items.py"), "a", encoding="utf-8") as f:
            f.write(more)
    left = os.path.join(os.path.dirname(dst), "left.json")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "-p", "lostdesk_left", *what], cwd=dst,
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": os.path.join(HERE, "testing"), "LOSTDESK_LEFT": left})
    if os.path.exists(os.path.join(dst, "lostdesk.db")):
        import sqlite3
        try:
            _REAL_ROWS[variant] = sqlite3.connect(os.path.join(dst, "lostdesk.db")).execute("select count(*) from item").fetchone()[0]
        except sqlite3.Error:  # a file without tables: a route has asked the real database, and the lifespan never ran
            _REAL_ROWS[variant] = "asked"
    try:
        with open(left) as f:
            swaps = json.load(f)
    except (OSError, ValueError):
        swaps = 0
    return r.returncode, r.stdout + r.stderr, swaps


def _red_means(says):
    """One more sentence for what pytest reports most often in this chapter."""
    for words, more in (
            ("no such table", " The route looked into a database without tables. Either this test does not use your fixture, or the tables "
             "are not where the route looks: the engine needs create_all, and one connection for everybody (StaticPool)."),
            ("'FixtureFunctionDefinition' object", " The name client means the fixture itself there. A test gets the client when client stands among its parameters, in the "
             "brackets behind its name."),
            ("'detail': 'N", " Every test starts with an empty database, so it finds only what it has logged itself. Log the item first, in the same test."),
            ("assert 422 ==", " 422 means that FastAPI refused the input. The item goes into json=, and it needs a title, a category and a station."),
            ("assert json ==", " json is a function, and its brackets are missing: response.json() gives the answer."),
            ("'Engine' object has no attribute", " The stand-in has to give a session, as the real get_session does, and not the engine."),
            ("is not a callable object", " Put the function itself into dependency_overrides, without brackets after its name."),
            ("can only be used in that same thread", " The engine of the tests needs the same connect_args as the one in main.py."),
            ("name 'get_session' is not defined", " Import get_session from main, next to app."),
            ("name 'StaticPool' is not defined", " Import it from sqlmodel.pool."),
            ("name 'Session' is not defined", " Import it from sqlmodel."),
            ("name 'SQLModel' is not defined", " Import it from sqlmodel."),
            ("name 'create_engine' is not defined", " Import it from sqlmodel.")):
        if words in says:
            return more
    return ""


def _why_red(out):
    """The first thing that went wrong in pytest's output, in one sentence: which line of the learner's file, and what Python said."""
    lines = out.splitlines()
    name = number = where = text = None
    for i, line in enumerate(lines):
        after = lines[i + 1].strip() if i + 1 < len(lines) else ""
        unread = re.match(r'E\s+File ".*?/(tests/[^"]+)", line (\d+)', line)
        if unread:
            error = next((x[1:].strip() for x in lines[i:] if re.match(r"E\s+\w*Error: ", x)), "SyntaxError")
            return f"Python cannot read line {unread[2]} of your 15-testing/{unread[1]}: {after[1:].strip()} . It says: {error}."
        frame = re.match(r"(tests/\S+\.py):(\d+): in (\S+)", line)
        if frame:
            name, number, where = frame.groups()
            text = after
        elif re.match(r"E\s{1,4}\S", line) and number:
            says = line[1:].strip()
            if where == "<module>":
                return (f"line {number} of your 15-testing/{name} stops the file: {text} . Python says: {says}. Fix this line; or, if it only "
                        "tries something out, remove it.")
            return f"{where} stops at line {number} of 15-testing/{name}: {text} . pytest says: {says}.{_red_means(says)}"
    fixture = re.search(r"^E\s+(fixture '\w+' not found)", out, re.M)
    if fixture:
        return (f"pytest says: {fixture[1]}. A test asks for a fixture by its name: the function under @pytest.fixture and the parameter of "
                "the test need the same one.")
    return f"pytest says: {([x for x in lines if x.strip()] or ['nothing'])[-1]}."


@functools.lru_cache  # both tasks begin with it, and one run is enough
def _run_on_good():
    return _run_tests("good")


def _green_on_good():
    code, out, swaps = _run_on_good()
    if code == 5:
        raise Fail("pytest found no tests in 15-testing/tests/. The name of a test function starts with test_, and so does the name of its file.")
    if code != 0:
        print(out[-3000:])
        why = _why_red(out)
        if _REAL_ROWS.get("good") == "asked" and "no such table" in why:
            why = why.split(" The route looked into")[0] + (
                " The route asked the real database, lostdesk.db, so your swap did not reach the app. The key in dependency_overrides is the function get_session "
                "from main, the value is your stand-in, both without quotes and brackets, and the clear comes after the yield.")
        elif _REAL_ROWS.get("good"):
            why += (" Your tests log their items in the real database, lostdesk.db, so each one also finds the items of the tests before it. Give the "
                    "fixture client a database of its own first.")
        elif " assert" in why and "rows of another test" in _run_tests("good", FRESH)[1]:
            why += (" Your tests share one database, so each one also finds the items of the tests before it. Make the engine inside the fixture client: "
                    "then every test gets a new, empty one.")
        raise Fail(why if why.startswith(("line ", "Python cannot read")) else "your tests are red on the correct app. " + why)
    return swaps


FRESH = """


def one_scarf(client):
    assert client.post("/items", json={"title": "red scarf", "category": "clothing", "station": "Airport"}).status_code == 201
    assert len(client.get("/items").json()) == 1, "rows of another test"


def test_the_check_logs_a_scarf(client):
    one_scarf(client)


def test_the_check_logs_a_scarf_again(client):
    one_scarf(client)
"""


def ch15_override_db():
    swaps = _green_on_good()
    code, out, _ = _run_tests("nodb")  # the same app, but its real get_session refuses to work
    if code != 0:
        print(out[-3000:])
        red = re.findall(r"^(?:FAILED|ERROR) \S+::(\w+)", out, re.M)
        raise Fail("a test still uses the real database, lostdesk.db. We ran your tests on a copy of the app whose get_session refuses to work, "
                   f"and {', '.join(red) or 'they'} failed. Swap get_session in the fixture client, and let every test use that fixture.",
                   "all tests green without the real database", f"{len(red)} red")
    if swaps:
        raise Fail("your tests use a database of their own, but the swap is still in the app after the last test. After the yield, clear "
                   "app.dependency_overrides.", "no overrides left", f"{swaps} left")
    code, out, _ = _run_tests("good", FRESH)
    if code != 0 and "rows of another test" in out:
        raise Fail("your tests share one database: a second test found the item that the first one had logged. Make the engine inside the "
                   "fixture, so that every test gets a new, empty one.", "1 item in every test", "2 items in the second test")
    if code != 0:
        print(out[-3000:])
        raise Fail("we ran two tests of our own with your fixture client, and they are red. " + _why_red(out))
    return "Tests on a throwaway database: fast, repeatable, and the real lostdesk.db never sees a test row."


def _proves_nothing():
    """Tests that can never turn red: what is wrong with them, in one sentence."""
    folder = os.path.join(W, "15-testing", "tests")
    for name in sorted(n for n in os.listdir(folder) if n.endswith(".py")):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for body in [tree.body, *(n.body for n in tree.body if isinstance(n, ast.ClassDef))]:
            tests = [n.name for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")]
            twice = next((n for n in tests if tests.count(n) > 1), None)
            if twice:
                return f" Two of your tests are called {twice}: the second takes the place of the first, and pytest runs only that one."
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert) and isinstance(node.msg, (ast.Compare, ast.BoolOp)):
                return (f" In line {node.lineno} of tests/{name}, a comma stands behind the assert. What follows the comma is only the message for a red test, and nobody "
                        "compares it. Write two asserts.")
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Compare):
                return f" Line {node.lineno} of tests/{name} compares two things, and nobody looks at the result. The word assert is missing in front of it."
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test") and any(isinstance(n, ast.Return) and n.value is not None for n in ast.walk(node)):
                return f" {node.name} gives its result back with return, and pytest does not look at it. Only an assert can turn a test red."
    if re.search(r"\b\d+ skipped", _run_on_good()[1]):
        return " pytest skipped one of your tests, and a skipped test proves nothing."
    return ""


def ch15_write_tests():
    _green_on_good()
    for variant, what in (("bug201", "POST /items answers 200 instead of 201"),
                          ("bugheld", "a new item gets the status returned instead of held"),
                          ("bugid", "the answer of POST /items has no id in it"),
                          ("bugread", "GET /items/{id} gives back a different status from the one that was created"),
                          ("bugplace", "GET /items/{id} gives back a different station from the one that was created. Compare the whole answers"),
                          ("bugfilter", "GET /items ignores station="),
                          ("bugempty", "GET /items?station=... finds nothing at all. A loop over an empty list compares nothing: look at what the list should be")):
        if _run_tests(variant)[0] == 0:
            raise Fail(f"your tests all pass even when {what}. Add a test that would catch it.{_proves_nothing()}", "at least one red test", "all green")
    return "Your tests caught seven planted bugs, among them a wrong status code, a wrong read-back, and a filter that finds nothing."


# ---------------------------------------------------------------- Part 4: production

class _CountsChecks:
    """Stands in for password_hash, and counts how often a password is checked against a hash."""

    def __init__(self, real):
        self.real, self.checks = real, []

    def __getattr__(self, name):
        method = getattr(self.real, name)
        if not name.startswith("verify"):
            return method

        def counted(password, stored, *more, **named):
            self.checks.append(stored)
            return method(password, stored, *more, **named)
        return counted


def ch16_hash_passwords():
    mod = load("16-security")
    right, wrong = "riverside-umbrella-42", "riverside-umbrella-43"
    h = mod.hash_password(right)
    if h is None:
        raise Fail("hash_password gives back None. Does it have a return?", "a hash starting $argon2", "None")
    if h == right:
        raise Fail("hash_password gives back the password itself. Anyone who reads STAFF would know every password. password_hash has a "
                   "method that makes a hash.", "a hash starting $argon2", h)
    if callable(h):
        raise Fail("hash_password gives back the method that makes hashes, and not a hash: nobody called it. The password belongs in brackets behind its name.",
                   "$argon2...", str(h)[:40])
    if not str(h).startswith("$argon2"):
        raise Fail("hash_password should make its hash with password_hash (pwdlib with Argon2).", "$argon2...", str(h)[:30])
    if mod.hash_password(right) == h:
        raise Fail("two hashes of the same password are the same: a good hash adds a random salt each time.")
    yes, no = mod.verify_password(right, h), mod.verify_password(wrong, h)
    if isinstance(yes, tuple):
        raise Fail("verify_password gives back two things, and it should be only True or False. password_hash has another method that gives just the answer: "
                   "try_hash.py uses it.", "True and False", f"{yes} and {no}")
    if yes is not True or no is not False:
        raise Fail("verify_password should be True for the right password and False for any other. A hash cannot be compared with ==, "
                   "because every hash has its own salt. password_hash has a method that checks a password against a hash.",
                   "True and False", f"{yes} and {no}")
    if any(not u["hashed_password"].startswith("$argon2") for u in mod.STAFF.values()):
        raise Fail("STAFF still stores a password that is not a hash.")
    from fastapi import HTTPException
    try:
        mod.authenticate("meera", "wrong"), mod.authenticate("nobody", "wrong")
    except HTTPException as e:
        raise Fail("authenticate raises an HTTPException itself. It only says who somebody is, and None means nobody: what a client gets then is decided by the "
                   "route, in the next task.", "None", f"HTTPException {e.status_code}")
    except Exception:
        pass  # each case has its own words below
    for name, password in (("meera", right), ("arjun", "airport-keys-77")):
        got = mod.authenticate(name, password)
        if got is None:
            raise Fail(f"authenticate gave None for {name} with the right password. It should give back the staff member.",
                       f"{name}'s entry in STAFF", "None")
        if got != mod.STAFF[name]:
            raise Fail(f"authenticate accepted {name}, but it should give back the staff member: the whole entry from STAFF.",
                       show(mod.STAFF[name]), str(got)[:300])
    if mod.authenticate("meera", "wrong") is not None:
        raise Fail("authenticate should give None for a wrong password.", "None", str(mod.authenticate("meera", "wrong"))[:200])
    if mod.authenticate("arjun", right) is not None:
        raise Fail("Arjun could sign in with Meera's password. Check the password against the hash of the person who signs in.", "None",
                   "Arjun's entry")
    try:
        got = mod.authenticate("nobody", "wrong")
    except KeyError as e:
        raise Fail(f"authenticate stopped with KeyError: {e} for a username that is not in STAFF. STAFF.get(username) gives None instead.",
                   "None", f"KeyError: {e}")
    if got is not None:
        raise Fail("authenticate should give None for an unknown username.", "None", str(got)[:200])
    if mod.authenticate("nobody", "not-a-real-password") is not None:
        raise Fail("somebody who does not exist could sign in with the password behind DUMMY_HASH. For an unknown username the answer is "
                   "always None, whatever the check against DUMMY_HASH says.", "None", "a staff member")
    counter = mod.password_hash = _CountsChecks(mod.password_hash)
    mod.authenticate("nobody", "wrong")
    if not counter.checks:
        raise Fail("authenticate says no at once for an unknown username, without checking any hash. With a stopwatch, an attacker learns which "
                   "usernames exist. Check the password against DUMMY_HASH first, then give back None.", "one check, against DUMMY_HASH",
                   "no check")
    return "Argon2 hashes with a fresh salt each time: even you cannot read the passwords you store."


def ch16_login_token():
    mod = load("16-security")
    c = client_for(mod)
    import jwt
    for name, password in (("meera", "riverside-umbrella-42"), ("arjun", "airport-keys-77")):
        r = c.post("/token", data={"username": name, "password": password})
        if r.status_code in (404, 405):
            raise Fail("there is no POST /token route yet." + (" /token is there, but not for POST, and a login is always sent with POST." if r.status_code == 405
                                                               else _its_paths(r)), "200", str(r.status_code))
        if r.status_code == 401 and mod.authenticate(name, password) is None:
            raise Fail("the right password was refused, because authenticate does not accept it. Finish the task hash_passwords first.", "200",
                       "401")
        if r.status_code == 401:
            raise Fail(f"authenticate accepts {name} and the right password, but your route answers 401 all the same. The 401 is only for the case that authenticate "
                       "gives back None.", "200", "401")
        if r.status_code == 422:
            raise Fail("the login form was refused with 422: " + show(body(r).get("detail"))[:200] + ". The username and the password arrive as "
                       "form fields. OAuth2PasswordRequestForm, with Depends(), reads them.", "200", "422")
        expect(r, 200, f"POST /token with {name}'s password")
        got = body(r)
        if not isinstance(got, dict) or got.get("token_type") != "bearer" or not got.get("access_token"):
            raise Fail("the answer should be a Token: access_token, and token_type with the word bearer, in small letters.",
                       '{"access_token": "...", "token_type": "bearer"}', show(got))
        try:
            claims = jwt.decode(got["access_token"], mod.SECRET_KEY, algorithms=[mod.ALGORITHM])
        except Exception as e:
            more = (" It takes the username alone, not the whole staff member." if "Subject must be a string" in str(e) else "")
            raise Fail(f"the access token cannot be opened with SECRET_KEY: {e}. Make it with create_access_token.{more}", "a token",
                       got["access_token"][:80])
        if claims.get("sub") != name:
            raise Fail(f"{name} signed in, but the token is about somebody else. create_access_token takes the username of the person who signed "
                       "in.", f'"sub": "{name}"', show(claims))
        if "exp" not in claims:
            raise Fail("the token never expires: it has no exp. create_access_token puts one in.", '"exp": ...', show(claims))
    said = []
    for form, what in (({"username": "meera", "password": "wrong"}, "a wrong password"), ({"username": "nobody", "password": "x"}, "an unknown username")):
        r = c.post("/token", data=form)
        if r.status_code != 401:
            raise Fail(f"{what} should give 401.", "401", f"{r.status_code} {show(body(r))}")
        if r.headers.get("www-authenticate") != "Bearer":
            raise Fail("the 401 should carry the header WWW-Authenticate: Bearer. HTTPException takes headers=, as in try_form.py.", "Bearer",
                       str(r.headers.get("www-authenticate")))
        said.append(body(r))
    if said[0] != said[1]:
        raise Fail("the two refusals say different things, so an attacker learns which usernames exist. Say the same in both cases.",
                   show(said[0]), show(said[1]))
    return "A login that gives a signed, expiring token: the server never has to remember who is signed in." + (
        "" if _response_schema(mod, "/token", method="post") not in ("", "{}") else
        " (One thing would make it even better: /docs shows no shape for the answer yet. With Token as the return type, everybody who calls Lostdesk can read it there.)")


def _token(mod, user, minutes=None):
    return mod.create_access_token(user) if minutes is None else mod.create_access_token(user, minutes)


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


@contextlib.contextmanager
def _decodes():
    """Notes what every jwt.decode of the learner's code gave or raised: an except InvalidTokenError hides the reason from the learner."""
    import jwt
    real, said = jwt.decode, []

    def decode(*args, **named):
        try:
            said.append(real(*args, **named))
        except Exception as e:
            said.append(e)
            raise
        return said[-1]
    jwt.decode = decode
    try:
        yield said
    finally:
        jwt.decode = real


def _returned_error(fn, *args):
    """True when the function hands an HTTPException back with return, instead of raising it."""
    from fastapi import HTTPException
    try:
        return isinstance(fn(*args), HTTPException)
    except Exception:
        return False


ARJUN = {"username": "arjun", "full_name": "Arjun Rao", "desk": "Airport", "role": "supervisor"}


def ch17_current_user():
    import time

    import jwt
    with _decodes() as said:
        mod = load("17-current-user")
        c = client_for(mod)
        good = _token(mod, "arjun")
        try:
            r = c.get("/me", headers=_bearer(good))
        except Crash as crash:
            if _returned_error(mod.get_current_user, good):
                r = None
            else:
                try:
                    gave = mod.get_current_user(good)
                except Exception:
                    raise crash
                if gave is None:
                    raise Fail("get_current_user gives back None for Arjun's good token. Does it end with a return?", "Arjun's entry in STAFF", "None")
                if isinstance(gave, str) or isinstance(gave, dict) and "username" not in gave:
                    raise Fail("get_current_user reads the token, but it gives back only what stands in it. The routes need the whole member of staff: look the name "
                               "from sub up in STAFF.", "Arjun's entry in STAFF", str(gave)[:200])
                raise
        problem = next((s for s in reversed(said) if isinstance(s, Exception)), None)
        if r is None or r.status_code == 401:
            if problem is not None:
                more = (" It needs the list of algorithms that you accept, as in try_token.py." if "algorithms" in str(problem) else
                        " Decode with the same SECRET_KEY that signed the token." if "Signature verification" in str(problem) else
                        " It takes the token first, and then the key." if "Not enough segments" in str(problem) or "Invalid header" in str(problem) else "")
                raise Fail(f"Arjun's good token was refused. jwt.decode said: {type(problem).__name__}: {str(problem).rstrip('.')}. Your except hides "
                           f"these words from you.{more}", "200, and Arjun", "401")
            claims = next((s for s in said if isinstance(s, dict)), None)
            raise Fail("Arjun's good token was refused" + (f", although jwt.decode could read it: {show(claims)}. The username stands in sub."
                                                           if claims else ". Decode it with jwt.decode, and look up the username in sub."),
                       "200, and Arjun", "401")
        expect(r, 200, "GET /me with Arjun's token")
        if body(r) != ARJUN:
            who = body(r).get("username") if isinstance(body(r), dict) else None
            if who == "meera":
                raise Fail("GET /me with Arjun's token says that he is Meera. get_current_user has to read the token: the username stands in it, "
                           "under sub.", show(ARJUN), show(body(r)))
            raise Fail(f"GET /me should give back the member of staff that the token names, without the password hash. {differs(ARJUN, body(r))}",
                       show(ARJUN), show(body(r)))
        later = int(time.time()) + 600
        cases = [
            (jwt.encode({"sub": "arjun", "exp": later}, "a-secret-that-somebody-else-has-made-up", algorithm="HS256"),
             "a token that was signed with another secret", " jwt.decode refuses it, as long as it may check the signature."),
            (_token(mod, "arjun", -5), "a token that expired five minutes ago", " jwt.decode refuses it, as long as it may check the time."),
            (_token(mod, "ghost"), "a good token for ghost, who is not in STAFF", " STAFF.get(...) gives None for such a name. Then raise the 401."),
            (jwt.encode({"exp": later}, mod.SECRET_KEY, algorithm=mod.ALGORITHM), "a good token that has no sub",
             ' payload.get("sub") gives None then, and None is not in STAFF.'),
            ("not-a-token", "a broken token", " jwt.decode raises an InvalidTokenError for it. Catch that, and raise the 401."),
        ]
        for token, what, more in cases:
            try:
                r = c.get("/me", headers=_bearer(token))
            except Crash as crash:
                if _returned_error(mod.get_current_user, token):
                    raise Fail(f"for {what}, get_current_user hands the HTTPException back with return. The route takes it for the user, and the client "
                               "gets 500. raise it instead: then the route never runs.", "401", "500 Internal Server Error")
                if isinstance(crash.error, UnboundLocalError):
                    more = " After a bad token your function goes on, although it has nothing to go on with. The except has to raise the 401."
                if isinstance(crash.error, jwt.InvalidTokenError):
                    more = " Catch InvalidTokenError around jwt.decode, and raise the 401 there: whatever is wrong with a token, the error is a kind of it."
                gave_none = "gave back None" in crash.message
                raise Fail(f"GET /me with {what} " + ("got None from get_current_user, and the client would get 500 Internal Server Error." if gave_none
                                                      else f"crashed your code with {type(crash.error).__name__}: {str(crash.error)[:200]}.") + more,
                           "401", "500 Internal Server Error")
            if r.status_code != 401:
                raise Fail(f"GET /me with {what} gave {r.status_code}. It should be 401.{more}", "401", f"{r.status_code} {show(body(r))}")
            if r.headers.get("www-authenticate") != "Bearer":
                raise Fail(f"the 401 for {what} should carry the header WWW-Authenticate: Bearer. HTTPException takes headers=, as in POST /token.",
                           "Bearer", str(r.headers.get("www-authenticate")))
        expect(c.get("/me"), 401, "GET /me with no token")
    return "The token checked on every request: a forged, expired or broken token gets nowhere."


def ch17_supervisor_only():
    from typing import Annotated

    from fastapi import Depends
    mod = load("17-current-user")
    c = client_for(mod)
    r = c.delete("/items/1")
    if r.status_code == 204:
        raise Fail("DELETE /items/1 without any token deleted the item. The route has no guard yet: put require_supervisor into its decorator.",
                   "401", "204")
    expect(r, 401, "DELETE /items/1 with no token")
    try:
        me = body(c.get("/me", headers=_bearer(_token(mod, "arjun"))))
    except Crash:
        me = "500 Internal Server Error"
    if me != ARJUN:
        raise Fail("this task needs get_current_user, which does not know Arjun by his token yet. Finish the task current_user first.", show(ARJUN),
                   show(me))
    from fastapi import HTTPException
    mod.STAFF["tara"] = {**mod.STAFF["meera"], "username": "tara", "full_name": "Tara Nair", "role": "trainee"}
    mod.STAFF["kabir"] = {**mod.STAFF["meera"], "username": "kabir", "full_name": "Kabir Shah", "role": "assistant supervisor"}
    for name, what in (("meera", "Meera, a clerk,"), ("tara", "Tara, who has the new role trainee,"),
                       ("kabir", "Kabir, who has the new role assistant supervisor,")):
        r = c.delete("/items/1", headers=_bearer(_token(mod, name)))
        if r.status_code == 204:
            if _returned_error(mod.require_supervisor, mod.STAFF[name]):
                raise Fail(f"{what} deleted item 1. require_supervisor hands the HTTPException back with return, and nobody looks at it. raise it "
                           "instead: only that stops the request.", "403", "204")
            refused = False
            with contextlib.suppress(Exception):
                try:
                    mod.require_supervisor(mod.STAFF[name])
                except HTTPException:
                    refused = True
            raise Fail(f"{what} deleted item 1. " + (
                "Your require_supervisor would refuse, but the route does not ask it: put it into the decorator of DELETE, with dependencies." if refused else
                "Only a supervisor may: answer 403." if name == "meera" else "Ask for the role that may delete, not for the ones that may not."
                if name == "tara" else "Compare the whole role: it has to be supervisor, and not only have this word in it."), "403", "204")
        if r.status_code == 401:
            raise Fail(f"{what} got 401. That says: we do not know who you are. But we do, and the answer is still no: that is 403.", "403", "401")
        expect(r, 403, f"DELETE /items/1 by {name}")
        if 1 not in mod.FOUND:
            raise Fail(f"{what} got 403, but item 1 is gone all the same. The role has to be asked before the item is deleted.", "item 1 still there",
                       "deleted")
    r = c.delete("/items/1", headers=_bearer(_token(mod, "arjun")))
    if r.status_code == 403:
        raise Fail("Arjun got 403, and he is a supervisor. In STAFF his role is the text supervisor, in small letters: compare the role with exactly this.",
                   "204", f"403 {show(body(r))}")
    expect(r, 204, "DELETE /items/1 by Arjun, a supervisor")
    if 1 in mod.FOUND:
        raise Fail("Arjun got 204, but item 1 is still there.", "item 1 deleted", "still there")
    mod.STAFF["meera"]["role"] = "supervisor"
    r = c.delete("/items/2", headers=_bearer(_token(mod, "meera")))
    if r.status_code == 403:
        raise Fail("we made Meera a supervisor too, and she still gets 403. Ask for the role, and not for a name: people get new roles, and new people come.",
                   "204", f"403 {show(body(r))}")
    expect(r, 204, "DELETE /items/2 by Meera, who is a supervisor now,")

    @mod.app.get("/the-check-asks-who")
    def who(user: Annotated[object, Depends(mod.require_supervisor)]):
        return {"user": user.get("username") if isinstance(user, dict) else None}
    got = body(c.get("/the-check-asks-who", headers=_bearer(_token(mod, "arjun"))))
    if got != {"user": "arjun"}:
        raise Fail("require_supervisor lets Arjun through, but it does not give back the user. A route that needs both the guard and the user would "
                   "get nothing. Does it end with a return?", "Arjun's entry in STAFF", str(got.get("user") if isinstance(got, dict) else got))
    return "401 for who are you, 403 for you may not: authentication and authorisation, kept apart."


def ch17_own_desk():
    folder = "17-current-user"
    if os.path.isdir(os.path.join(W, folder)) and not os.path.isfile(os.path.join(W, folder, "own_desk.py")):
        raise Fail(f"there is no own_desk.py in {folder}/. Make it again: it takes FOUND and app from main.py, gives items 1 and 2 their desks (Riverside and "
                   "Airport), and holds the new route.")
    mod = _in_time(lambda: load(folder, "own_desk"), 45, "own_desk.py was still loading after 45 seconds. Does a line of it start a server, or a loop without an end? "
                   "fastapi dev starts the server, so the file needs no such line.")
    main = sys.modules["main"]
    c, shelf = client_for(mod if hasattr(mod, "app") else main), getattr(mod, "FOUND", main.FOUND)
    try:
        me = body(c.get("/me", headers=_bearer(_token(main, "arjun"))))
    except Crash:
        me = "500 Internal Server Error"
    if me != ARJUN:
        raise Fail("this task needs get_current_user, which does not know Arjun by his token yet. Finish the task current_user first.", show(ARJUN),
                   show(me))
    if any("desk" not in shelf.get(n, {"desk": ""}) for n in (1, 2)):
        raise Fail("an item no longer says at which desk it lies. Keep the two lines at the top of own_desk.py: they give items 1 and 2 their desks.", "Riverside and Airport",
                   show(list(shelf.values())))

    def item(number, title, desk):
        return {"id": number, "title": title, "desk": desk}

    def fresh():
        """The shelf of the check: the two items of the lesson, and two that the learner has not seen."""
        shelf.clear()
        shelf.update({n: item(n, title, desk) for n, title, desk in ((1, "black umbrella", "Riverside"), (2, "blue school bag", "Airport"),
                                                                     (3, "silver phone", "Central"), (5, "bunch of keys", "Riverside"))})

    # New people: a trainee, a clerk at a desk that is new, one whose desk has almost the same name, and one whose role has the word supervisor in it.
    for name, full_name, desk, role in (("tara", "Tara Nair", "Airport", "trainee"), ("kabir", "Kabir Shah", "Central", "clerk"),
                                        ("rohan", "Rohan Das", "Airport Terminal 2", "clerk"), ("divya", "Divya Iyer", "Old Market", "assistant supervisor")):
        main.STAFF[name] = {**main.STAFF["meera"], "username": name, "full_name": full_name, "desk": desk, "role": role}

    def ask(who, number, sent, what):
        headers = {} if who is None else _bearer("nonsense" if who == "nonsense" else _token(main, who))
        return _in_time(lambda: c.patch(f"/items/{number}", json=sent, headers=headers), 20,
                        f"{what} got no answer within 20 seconds. Is there a loop without an end in your route?")

    def said(r):
        return f"{r.status_code} {show(body(r))}"

    fresh()
    new = "black umbrella, wooden handle"
    what = f'PATCH /items/1 with {{"title": "{new}"}}'
    r = ask(None, 1, {"title": new}, f"{what} and no token")
    if r.status_code == 405 or r.status_code == 404 and not has_route(r):
        raise Fail(f"there is no PATCH /items/{{item_id}} route yet. It belongs in own_desk.py.{_its_paths(r)}", "a route for PATCH /items/{item_id}", "no route")
    if r.status_code == 200 and not given_back(r):
        raise Fail(f"{what} got 200 without any token: a stranger may change your shelf. Your route does not ask who sends the request. GET /me does, and it only runs for "
                   "somebody who is signed in.", "401", said(r))
    if r.status_code == 422 and re.search(r'"(user|current_user|username|token|desk|role)"', r.text):
        raise Fail(f"{what} and no token gave 422, and it should be 401: FastAPI looks for the person among the data that the client sends. Who somebody is has to come "
                   "from the token, as in GET /me, and never from what they write about themselves.", "401", said(r))
    expect(r, 401, f"{what} and no token")
    expect(ask("nonsense", 1, {"title": new}, what), 401, f"{what} and a bad token")

    def only_who():
        """Meera may not correct an item of her own desk. Who may? That shows what the learner's rule asks."""
        fresh()
        arjun = [ask("arjun", n, {"title": "a try"}, f"PATCH /items/{n} by Arjun").status_code == 200 for n in (1, 2)]
        return (" At the moment only a supervisor gets through." if all(arjun) else " At the moment only a supervisor gets through, and only at his own desk: your rule wants two "
                "things to be true together. One of them is enough." if arjun == [False, True] else "")

    def allowed(who, number, title, about, why):
        """This change has to work, and to change only the title of this one item."""
        fresh()
        want, about = {**shelf[number], "title": title}, f"PATCH /items/{number} by {about}"
        others = {n: dict(i) for n, i in shelf.items() if n != number}
        r = ask(who, number, {"title": title}, about)
        if r.status_code in (401, 403):
            raise Fail(f"{about} got {r.status_code}. {why}{only_who() if (who, number) == ('meera', 1) else ''}", f"200 {show(want)}", said(r))
        expect(r, 200, about)
        if given_back(r):
            raise Fail(f"{about} got 200, and the answer is an HTTPException, as data. {why} And where a request is refused, the error has to be raised, with raise: given back "
                       "with return, it refuses nothing.", f"200 {show(want)}", said(r))
        got = enough(want, body(r))
        if got != want:
            old = isinstance(got, dict) and got.get("title") != title and shelf.get(number, {}).get("title") == title
            raise Fail(f"{about} should give back the item as it is now: its id, its new title and its desk. " +
                       ("Yours is the item from before the change." if old else differs(want, got)), show(want), show(body(r)))
        if shelf.get(number, {}).get("title") != title:
            raise Fail(f"{about} was answered with the new title, and in FOUND the item still has the old one, so nobody will ever see the new one. Change the item in FOUND, and not a "
                       "copy of it.", show(want), show(shelf.get(number)))
        if enough(want, shelf[number]) != want or {n: shelf.get(n) for n in others} != others:
            raise Fail(f"{about} changed more than this one title. {differs({**others, number: want}, dict(shelf))}", show([*others.values(), want]), show(list(shelf.values())))

    def refused(who, number, about, why):
        """This change has to get 403, and to leave the item alone."""
        fresh()
        before, about = dict(shelf[number]), f"PATCH /items/{number} by {about}"
        r = ask(who, number, {"title": "my new bag"}, about)
        if r.status_code == 200:
            raise Fail(f"{about} got 200" + ("." + given_back(r) if given_back(r) else f", and the item is called {show(shelf[number].get('title'))} now. {why}"),
                       "403", said(r))
        if r.status_code == 401:
            raise Fail(f"{about} got 401. That says: we do not know who you are. But we do, and the answer is still no: that is 403.", "403", said(r))
        if r.status_code == 404:
            raise Fail(f"{about} got 404. The item is there, and this person may not change it: that is 403.", "403", said(r))
        expect(r, 403, about)
        if shelf.get(number) != before:
            raise Fail(f"{about} got 403, and the title was changed all the same. Ask first, and change the item only when the answer is yes.", show(before), show(shelf.get(number)))

    own = "Everybody from the staff may correct the items of their own desk, whatever their role is."
    boss = "A supervisor may correct every item, at every desk."
    allowed("meera", 1, new, "Meera, a clerk at Riverside, where the item lies,", own)
    refused("meera", 2, "Meera, a clerk at Riverside, although the item lies at the Airport,", "It is none of her business: the desk of the item has to be her own desk, or "
            "her role supervisor.")
    allowed("arjun", 1, "black umbrella, long", "Arjun, a supervisor from the Airport (the item lies at Riverside),", boss)
    allowed("arjun", 2, "blue school bag, Class 4", "Arjun, a supervisor from the Airport, where the item lies,", boss)
    for who, whose in (("meera", "Meera"), ("arjun", "Arjun")):
        what = f"PATCH /items/999 by {whose} (there is no such item)"
        fresh()
        try:
            r = ask(who, 999, {"title": "a ghost"}, what)
        except Crash as crash:
            raise Crash(what, crash.error, " Look first whether FOUND has this number, and answer 404 when it has not." if isinstance(crash.error, KeyError) else
                        _what_it_means(crash.error, "PATCH"))
        if r.status_code == 200:
            raise Fail(f"{what} got 200. An item that does not exist cannot be corrected: that is 404.", "404", said(r))
        expect(r, 404, what)
        if 999 in shelf:
            raise Fail(f"{what} got 404, and now FOUND has an item 999.", "no item 999", show(shelf[999]))

    # Nobody of this was in the lesson: other desks, other people, other roles.
    seen = " (We added some people and items that the lesson does not know.)"
    refused("tara", 1, "Tara, a trainee from the Airport, although the item lies at Riverside,", f"Trainee is a new role. Ask for the role that may, not for the ones that may not.{seen}")
    allowed("tara", 2, "blue school bag, small", "Tara, a trainee from the Airport, where the item lies,", own + seen)
    allowed("kabir", 3, "silver phone, cracked", "Kabir, a clerk at Central, where the item lies,", own + seen)
    allowed("meera", 5, "five keys, red ribbon", "Meera, a clerk at Riverside, where the item lies,", own + seen)
    refused("meera", 3, "Meera, a clerk at Riverside, although the item lies at Central,", f"Compare the desk of the item with the desk of the person, whatever the two are called.{seen}")
    refused("rohan", 2, "Rohan, a clerk at Airport Terminal 2, although the item lies at the desk called Airport,", f"These are two desks: compare the whole names.{seen}")
    refused("divya", 1, "Divya, an assistant supervisor from Old Market, although the item lies at Riverside,", "Compare the whole role: it has to be supervisor, and not only have "
            f"this word in it.{seen}")
    main.STAFF["meera"]["role"] = "supervisor"
    allowed("meera", 2, "blue school bag, torn", "Meera, whom we made a supervisor (the item lies at the Airport),", f"{boss} Ask for the role, and not for a name: people get new roles.")
    main.STAFF["meera"]["role"] = "clerk"

    # Only the title: a body with more in it moves no item to another desk.
    fresh()
    sent = {"title": "black umbrella, bent", "desk": "Airport", "id": 77}
    what = f"PATCH /items/1 by Meera, with {show(sent)},"
    r = ask("meera", 1, sent, what)
    if r.status_code >= 500:
        expect(r, 200, what)
    want = item(1, sent["title"] if r.status_code == 200 else "black umbrella", "Riverside")
    if enough(want, shelf.get(1)) != want or 77 in shelf or r.status_code == 200 and enough(want, body(r)) != want:
        raise Fail(f"{what} changed more than the title. {differs(want, enough(want, shelf.get(1))) or differs(want, enough(want, body(r)))} Take only the title "
                   "out of the body: with the desk in it, a clerk could move any item to another desk.", show(want), show(shelf.get(1)) if enough(want, shelf.get(1)) != want else said(r))
    try:
        ask("meera", 1, {}, "PATCH /items/1 with an empty body, {}")
    except Crash:
        return OWN_DESK + (" (One thing would make it even better: a body without a title crashes your route, and a client gets 500. With a model as the type of the body, FastAPI "
                           "answers 422 by itself.)")
    return OWN_DESK


OWN_DESK = "A role says what kind of thing somebody may do. Your rule also asks whose thing it is, and nobody corrects the items of another desk."


class _Watched:
    """Stands in for the app, and notes in `order` when an answer has left completely."""

    def __init__(self, app, order):
        self.inner, self.order = app, order

    @property
    def app(self):
        return self

    async def __call__(self, scope, receive, send):
        async def noted(message):
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                self.order.append("the answer")
        await self.inner(scope, receive, noted)


def ch18_notify_background():
    import time
    mod = load("18-background")
    order = []

    def send_text_message(contact, message):
        time.sleep(0.2)  # slow enough to see what comes first, quick enough for a check
        order.append((contact, message))
    send_text_message.__qualname__ = "send_text_message"  # Python's own errors name it like the learner's function
    mod.send_text_message = send_text_message
    c = client_for(_Watched(mod.app, order))
    try:
        r = c.post("/items/1/match/1")
    except Crash as crash:
        if "super(type, obj)" in str(crash.error):
            raise Fail("BackgroundTasks is a type. When a parameter of your function has this type, FastAPI makes the object for it, and add_task belongs to this "
                       "object: use the name of the parameter.", "the answer, then the message", f"{type(crash.error).__name__}: {crash.error}")
        if ("must be callable" in str(crash.error) or "is not callable" in str(crash.error)) and all(o == "the answer" for o in order):
            raise Fail("add_task got something that is not a function. It takes the name of the function first, and then its two values, all three with commas between them: "
                       "no second pair of brackets around them, and no quotes around the name.", "the answer, then the message", f"{type(crash.error).__name__}: {crash.error}")
        if "must be callable" in str(crash.error) or "is not callable" in str(crash.error):
            raise Fail("add_task got the result of send_text_message(...), not the function. With brackets after its name, the function runs at once, and "
                       "the clerk waits as before. Give add_task the name alone, and then the two arguments, with commas between them.",
                       "the answer, then the message", f"{type(crash.error).__name__}: {crash.error}")
        if "missing 2 required positional arguments" in str(crash.error):
            raise Fail("the answer went out, and then the text message failed: add_task got the name send_text_message, but not what this function needs. The "
                       "contact and the message follow behind the name, with commas between them.", "the answer, then the message",
                       f"{type(crash.error).__name__}: {crash.error}")
        if "missing 1 required positional argument" in str(crash.error):
            raise Fail(f"the background task could not run send_text_message: {crash.error}. add_task takes the name of the function, and then each argument "
                       "by itself, with commas between them. No brackets around the two.", "the answer, then the message",
                       f"{type(crash.error).__name__}: {crash.error}")
        raise
    if r.status_code == 422 and "background_tasks" in r.text:
        raise Fail("FastAPI looked for background_tasks in the address, because the parameter has no type. It fills in a parameter of the type "
                   "BackgroundTasks by itself.", "200", f"422 {show(body(r))}")
    expect(r, 200, "POST /items/1/match/1")
    want = {"item_id": 1, "report_id": 1, "notice": "queued"}
    if body(r) != want:
        raise Fail(f"the answer of the route should stay as it was. {differs(want, body(r))}", show(want), show(body(r)))
    sent = [o for o in order if o != "the answer"]
    if not sent:
        time.sleep(0.5)
        if len(order) > 1:
            raise Fail("the message goes out after the answer, but in a thread or a task of your own, and FastAPI knows nothing about it. The step asks for a background task: "
                       "give send_text_message to background_tasks, and FastAPI runs it when the answer has gone.", "a background task", "a thread of its own")
        raise Fail("the answer comes at once, but no text message goes out at all, neither before it nor after it. Add send_text_message to the "
                   "background tasks. Their parameter needs its type: background_tasks: BackgroundTasks.", "one text message", "none")
    if order[0] != "the answer":
        raise Fail("the text message still goes out before the answer, so the clerk waits for it."
                   + (" And a second one goes out after the answer, so the passenger gets it twice. Take the direct call away." if len(sent) > 1 else
                      " Do not call send_text_message in the route: give it to the background tasks."),
                   "the answer, then the message", "the message, then the answer")
    if len(sent) > 1:
        raise Fail("the passenger gets the same text message more than once. Add it to the background tasks once.", "one text message", f"{len(sent)}")
    if sent[0] != ("98200 11111", "Lostdesk: a grey laptop bag has been found. Bring ID to the Tech Park desk."):
        raise Fail("a text message goes out after the answer, but not the right one. send_text_message takes the contact first, and then the message.",
                   'to "98200 11111": "Lostdesk: a grey laptop bag ..."', f"to {show(sent[0][0])}: {show(sent[0][1])}")
    for path in ("/items/1/match/9", "/items/9/match/1"):
        expect(c.post(path), 404, f"POST {path}")
    if len([o for o in order if o != "the answer"]) > 1:
        raise Fail("a text message went out although the item or the report does not exist.", "404 and no message", "404 and a message")
    mod.FOUND[2] = {"id": 2, "title": "blue bag", "station": "Airport"}
    mod.REPORTS[3] = {"id": 3, "title": "blue school bag", "contact": "98200 33333"}
    order.clear()
    try:
        r = c.post("/items/2/match/3")
    except Crash as crash:
        raise Crash("POST /items/2/match/3 (we added item 2 and report 3)", crash.error, " Does the id of the item look into FOUND, and the id of the report into REPORTS?")
    expect(r, 200, "POST /items/2/match/3 (we added item 2 and report 3)")
    want = {"item_id": 2, "report_id": 3, "notice": "queued"}
    if body(r) != want:
        raise Fail(f"we added item 2 and report 3. {differs(want, body(r))}", show(want), show(body(r)))
    right, sent = ("98200 33333", "Lostdesk: a blue school bag has been found. Bring ID to the Airport desk."), [o for o in order if o != "the answer"]
    if sent != [right]:
        raise Fail("we added item 2 (a blue bag, at the Airport) and report 3 (a blue school bag, contact 98200 33333), and matched the two. The text message should go to the "
                   "contact of the report, with the title from the report and the station from the item. Are values of the first match written into your code?",
                   f'to "{right[0]}": "{right[1]}"', "; ".join(f"to {show(s[0])}: {show(s[1])}" for s in sent) or "no message")
    return "The answer goes out at once; the slow text message follows in the background."


def ch18_parallel_search():
    import time
    mod = load("18-background")
    order = []

    def noted(real):
        @functools.wraps(real)
        async def search(q):
            order.append("start")
            try:
                return await real(q)
            finally:
                order.append("end")
        return search
    mod.search_reports, mod.search_station_logs = noted(mod.search_reports), noted(mod.search_station_logs)
    c = client_for(mod)
    want = {"reports": ["grey laptop bag"], "logs": ["grey laptop bag seen at Tech Park"]}
    start = time.perf_counter()
    try:
        r = c.get("/search", params={"q": "laptop"})
    except Crash as crash:
        says = f"{type(crash.error).__name__}: {crash.error}"
        if "unhashable type" in says and not order:
            raise Fail(f"asyncio.gather stopped with {says}. It got one list with the two calls in it. It wants the calls themselves, with a comma between "
                       "them and no square brackets.", show(want), "500 Internal Server Error")
        if "no current event loop" in says:
            raise Fail("asyncio.gather needs the event loop, and a plain def route runs in a thread beside it. search has to stay an async def function, with "
                       "await in front of asyncio.gather.", show(want), "500 Internal Server Error")
        if "awaitable is required" in says and not order:
            raise Fail(f"asyncio.gather stopped with {says}. It got the two functions themselves, and nobody called them: write the brackets behind each name, with q in them.",
                       show(want), "500 Internal Server Error")
        if "cannot be called from a running event loop" in says:
            raise Fail(f"your code stopped with {says}. The server has an event loop already, so inside a route an await in front of asyncio.gather is enough.", show(want),
                       "500 Internal Server Error")
        if "unhashable type" in says or "awaitable is required" in says:
            raise Fail(f"asyncio.gather stopped with {says}. It got finished lists, because an await stands in front of the searches inside its brackets: "
                       "that also runs them one after the other. Call them there without await. The only await stands in front of asyncio.gather.",
                       show(want), "500 Internal Server Error")
        if "await wasn't used with future" in says:
            raise Fail(f"your code stopped with {says}. asyncio.gather gives back something to wait for. Put await in front of it.", show(want),
                       "500 Internal Server Error")
        if "'coroutine' object" in says:
            raise Fail("a search was called, but nobody waited for it, so the answer holds a coroutine and not a result. Give both calls to asyncio.gather, "
                       "and put await in front of that.", show(want), "500 Internal Server Error")
        raise
    took = time.perf_counter() - start
    expect(r, 200, "GET /search?q=laptop")
    got = body(r)
    if got == {"reports": want["logs"], "logs": want["reports"]}:
        raise Fail("the two results are swapped. gather gives them back in the order in which you passed the calls.", show(want), show(got))
    if got != want:
        raise Fail(f"GET /search should give back the same answer as before: the results of both searches. {differs(want, got)}", show(want),
                   show(got))
    if len(order) > 4:
        raise Fail(f"the answer is right, but it took {took:.2f} s, because each search ran more than once: beside asyncio.gather, a search is still asked on a line of its own. "
                   "Take the old lines away.", "each search once", f"{len(order) // 2} searches")
    if len(order) < 4:
        raise Fail("the answer is right, but one of the two services was never asked. The route has to call search_reports and search_station_logs, both at the same time.",
                   "both searches", f"{len(order) // 2} search")
    if order[:2] != ["start", "start"]:
        raise Fail(f"the answer is right, but it took {took:.2f} s: the second search starts only when the first one has ended. asyncio.gather runs them "
                   "at the same time.", "both start, then both end", "one starts and ends, then the other")
    mod.FOUND[2], mod.REPORTS[2] = {"id": 2, "title": "red scarf", "station": "Airport"}, {"id": 2, "title": "red woollen scarf"}
    r = c.get("/search", params={"q": "scarf"})
    want = {"reports": ["red woollen scarf"], "logs": ["red scarf seen at Airport"]}
    if r.status_code != 200 or body(r) != want:
        raise Fail("we added a red scarf and a report about it, and GET /search?q=scarf does not find them. Hand q on to both searches, whatever the client asks for.",
                   show(want), f"{r.status_code} {show(body(r))}")
    return f"Two waits at once with asyncio.gather: {took:.2f} s instead of about 0.8."


def ch19_timing_header():
    import time
    mod = load("19-settings")

    @mod.app.get("/the-check-waits")
    def slow():
        time.sleep(0.08)
        return "done"
    c = client_for(mod)
    for path in ("/items", "/info", "/no-such-page", "/the-check-waits"):
        what = f"GET {path}" if path != "/the-check-waits" else "a route that waits for 80 ms"
        try:
            r = c.get(path)
        except Crash as crash:
            says, more = f"{type(crash.error).__name__}: {crash.error}", ""
            if "'coroutine' object has no attribute" in says:
                more = " call_next gives back something to wait for: put await in front of it."
            elif "'NoneType' object is not callable" in says:
                more = " A middleware has to hand the response on. Does it end with return response?"
            elif "has no attribute 'encode'" in says:
                more = " The value of a header is a text. Put the number into an f-string."
            elif "can't be used in 'await' expression" in says:
                more = " Write the middleware as async def."
            elif "'Headers' object does not support item assignment" in says:
                more = " Those are the headers of the request, and what the client sent stays as it is. The new header belongs to the response."
            elif isinstance(crash.error, AssertionError) and "call_next" in own_line(crash.error):
                more = " Is call_next called twice? It passes the request on once: call it once, and keep the response in a variable."
            if more:
                raise Fail(f"{what} stopped inside your middleware with {says}.{more}", "a response with X-Process-Time", "500 Internal Server Error")
            raise
        took = r.headers.get("x-process-time")
        if not took:
            with open(mod.__file__, encoding="utf-8") as f:
                bare = re.search(r"^@app\.middleware[ \t]*(#.*)?$", f.read(), re.M)
            raise Fail(f"{what} has no X-Process-Time header. " + ("The decorator of a middleware needs its brackets, with \"http\" in them. Without them, "
                       "FastAPI never uses your function." if bare else "A middleware can add it to every response, even to a 404."),
                       "X-Process-Time: ... ms", "none")
        number = re.fullmatch(r"(\d+(?:\.\d+)?) *ms", took.strip())
        if not number:
            raise Fail("X-Process-Time should be a number of milliseconds and then ms, like 0.42 ms." + (
                " Yours is negative: take the later reading minus the earlier one." if took.strip().startswith("-") else ""), "0.42 ms", took)
        if path == "/items":
            first = took
    ms = float(number.group(1))
    if took == first and 0.05 <= ms < 79:
        raise Fail(f"a route that waits for 80 ms gets X-Process-Time: {took}, and so does GET /items, which waits for nothing. The number has to be measured, "
                   "for every request anew.", "80 ms or a little more", took)
    with open(mod.__file__, encoding="utf-8") as f:
        works_only = "process_time(" in f.read()
    if ms < 79 and works_only:
        raise Fail(f"a route that waits for 80 ms gets X-Process-Time: {took}. time.process_time() counts only the work of the processor, and waiting is no work. "
                   "time.perf_counter() counts all the time that goes by.", "80 ms or a little more", took)
    if ms < 1:
        raise Fail(f"a route that waits for 80 ms gets X-Process-Time: {took}. " + (
            "perf_counter counts in seconds. A second has 1000 milliseconds." if ms >= 0.05 else
            "Is the clock read around call_next? Read it once before, and once after the response has come back."), "80 ms or a little more", took)
    if ms < 79 or ms > 5000:
        raise Fail(f"a route that waits for 80 ms gets X-Process-Time: {took}. Read the clock before call_next and after it, take the difference, and multiply "
                   "the seconds by 1000.", "80 ms or a little more", took)
    return "One middleware, every response timed: the first thing to look at when an API feels slow."


def _preflight(c, origin):
    r = c.options("/items", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
    if r.headers.get("access-control-allow-origin") == "*":
        raise Fail("CORS lets the pages of every website in: a star stands in allow_origins. Only the address from the settings belongs there.", "one website", "*")
    return r.headers.get("access-control-allow-origin") == origin


def ch19_settings_env():
    names = ("LOSTDESK_APP_NAME", "LOSTDESK_MAX_PHOTO_MB", "LOSTDESK_ALLOWED_ORIGIN")
    for name in names:
        os.environ.pop(name, None)
    mod = load("19-settings")
    c = client_for(mod)
    plain = body(c.get("/info"))
    if isinstance(plain, dict) and isinstance(plain.get("max_photo_mb"), str):
        raise Fail("max_photo_mb arrives in /info as a text. It is a number: give the field the type int. Then Pydantic turns the text from the environment "
                   "into a number by itself.", '"max_photo_mb": 2', f'"max_photo_mb": {show([plain["max_photo_mb"]])[1:-1]}')
    want = {"app_name": "Lostdesk", "max_photo_mb": 2}
    plain = enough(want, plain)
    if plain != want:
        raise Fail(f"when no variable is set, the defaults should apply: Lostdesk, and 2. {differs(want, plain)}", show(want), show(plain))
    address = str(getattr(getattr(mod, "settings", None), "allowed_origin", ""))
    if address.endswith("/") and not _preflight(c, "https://screens.metro.example"):
        raise Fail(f"allowed_origin is {address}, with a slash at its end. A browser sends the address of a website without this slash, so CORS never finds it in your "
                   "list. The type str leaves the address as it is.", "https://screens.metro.example", address)
    if not _preflight(c, "https://screens.metro.example"):
        raise Fail("when no variable is set, the station screens at https://screens.metro.example should still be allowed. That is the default of "
                   "allowed_origin.", "allowed", "refused")
    os.environ.update({"LOSTDESK_APP_NAME": "Lostdesk Airport", "LOSTDESK_MAX_PHOTO_MB": "5",
                       "LOSTDESK_ALLOWED_ORIGIN": "https://screens.airport.example"})
    try:
        mod = load("19-settings")
        c = client_for(mod)
        want = {"app_name": "Lostdesk Airport", "max_photo_mb": 5}
        got = enough(want, body(c.get("/info")))
        settings = getattr(mod, "settings", None)
        if got == plain and settings is None:
            raise Fail("LOSTDESK_APP_NAME and LOSTDESK_MAX_PHOTO_MB are set, but /info still shows the old values: they stand in the code. Read them with "
                       "a class Settings, and make an object of it called settings.", show(want), show(got))
        if got != want:
            values = {name: getattr(settings, name, None) for name in ("app_name", "max_photo_mb")}
            if values == want:
                raise Fail("settings has the values from the environment, but /info does not show them. Use settings.app_name and settings.max_photo_mb "
                           "there.", show(want), show(got))
            from pydantic_settings import BaseSettings
            if not isinstance(settings, BaseSettings):
                raise Fail("LOSTDESK_APP_NAME and LOSTDESK_MAX_PHOTO_MB are set, but your settings do not follow them. Only a class that inherits from "
                           "BaseSettings reads the environment.", show(want), show(got))
            fresh = None
            with contextlib.suppress(Exception):
                fresh = type(settings)()
            if fresh is not None and {name: getattr(fresh, name, None) for name in want} == want:
                raise Fail("LOSTDESK_APP_NAME and LOSTDESK_MAX_PHOTO_MB are set, and your class would follow them. But the object settings was made with values in its "
                           "brackets, and those win over the environment. Leave the brackets empty.", show(want), show(got))
            lost = [name for name in want if values[name] != want[name]]
            if len(lost) == 1:
                raise Fail(f"LOSTDESK_{lost[0].upper()} is set, but your settings do not follow it. The field has to be called {lost[0]}: the prefix and the "
                           "name of the field together make the name of the variable.", show(want), show(got))
            raise Fail("LOSTDESK_APP_NAME and LOSTDESK_MAX_PHOTO_MB are set, but your settings do not follow them. The names of the fields need the "
                       "prefix LOSTDESK_, as DESK_ in try_settings.py.", show(want), show(got))
        if settings is None:
            raise Fail("the values come from the environment, but there is no object called settings. Read them with a class Settings, and make an object of "
                       "it called settings.", "settings", "missing")
        gone = [name for name in ("app_name", "max_photo_mb", "allowed_origin") if not hasattr(settings, name)]
        if gone:
            raise Fail(f"your settings follow the environment, but they have no field called {gone[0]}. The step asks for app_name, max_photo_mb and allowed_origin: "
                       "the prefix LOSTDESK_ stands once, in SettingsConfigDict, and not in every name.", gone[0],
                       ", ".join(getattr(type(settings), "model_fields", {}) or vars(settings)))
        if type(settings).__name__ != "Settings":
            raise Fail(f"your settings follow the environment, but their class is called {type(settings).__name__}, and the step asks for Settings.", "class Settings",
                       f"class {type(settings).__name__}")
        if c.get("/openapi.json").json()["info"]["title"] != "Lostdesk Airport":
            raise Fail("the app's title, which /docs shows at the top, should come from settings.app_name too.", "Lostdesk Airport",
                       c.get("/openapi.json").json()["info"]["title"])
        if not _preflight(c, "https://screens.airport.example"):
            raise Fail("LOSTDESK_ALLOWED_ORIGIN=https://screens.airport.example is set, but CORS refuses that website. The CORS middleware should take its "
                       "address from settings.allowed_origin.", "allowed", "refused")
        if _preflight(c, "https://screens.metro.example"):
            raise Fail("LOSTDESK_ALLOWED_ORIGIN names another website, but the old one is still allowed as well.", "refused", "allowed")
        if _preflight(c, "https://screens.air"):
            raise Fail("CORS also lets a website in whose address is only a part of the allowed one, https://screens.air. allow_origins takes a list, so the "
                       "square brackets around the address have to stay.", "refused", "allowed")
    finally:
        for name in names:
            os.environ.pop(name, None)
    left = [name for name in ("APP_NAME", "MAX_PHOTO_MB", "ALLOWED_ORIGIN") if hasattr(mod, name)]
    return "Settings from the environment, checked by Pydantic: the same code runs on a laptop and in production." + (
        f" (One thing is left to tidy up: {' and '.join(left)} still {'stands' if len(left) == 1 else 'stand'} in main.py. The object settings has "
        f"{'its value' if len(left) == 1 else 'their values'} now, so take {'it' if len(left) == 1 else 'them'} out.)" if left else "")


def _in_time(fn, seconds, message):
    """Runs fn, but does not wait for it for ever: a stream without an end would never give the result."""
    box = []

    def work():
        try:
            box.append((True, fn()))
        except BaseException as e:
            box.append((False, e))
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if not box:
        raise Fail(message)
    if not box[0][0]:
        raise box[0][1]
    return box[0][1]


def _events(c, path, headers=None, missing=""):
    """The events of a stream, each as a dictionary of its lines: data, event, id."""
    try:
        r = _in_time(lambda: c.get(path, headers=headers or {}), 12,
                     f"GET {path} was still sending after 12 seconds. This feed sends the items that are there, and then its answer ends. Is there a loop "
                     "without an end?")
    except Crash as crash:
        says, more = str(crash.error), ""
        says = says if len(says.splitlines()) == 1 else " ".join(" ".join(says.splitlines()[1:3]).split())  # Pydantic's first line only counts
        if "'>' not supported" in says or "'<' not supported" in says or "'>=' not supported" in says:
            more = " What comes from the address or from a header is a text, and an id is a number. Give the parameter the type int, or turn it into a number with int(...)."
            if "NoneType" in says:
                more = " Something that was not sent is None, and None cannot be compared with a number. Decide first where the feed starts."
        elif "int() argument must be" in says and "NoneType" in says:
            more = " Without the header, its parameter is None, and None is no number. Decide first where the feed starts then."
        elif says.startswith("id ") and "valid string" in says:
            more = " The id of an event is a text: put the number into str(...)."
        elif "is not iterable" in says or "'async for' requires" in says:
            more = " Your function gives its answer back with return, all at once. A stream needs yield: one for each event, inside the loop."
        if more:
            raise Fail(f"GET {path} stopped with {type(crash.error).__name__}: {says[:200].rstrip('.')}.{own_line(crash.error)}{more}", "a stream of events",
                       "500 Internal Server Error")
        raise
    if r.status_code == 404:
        raise Fail(f"there is no GET /items/feed route yet.{missing}{_its_paths(r) if '/feed' in _its_paths(r) else ''}", "200", "404")
    expect(r, 200, f"GET {path}")
    kind = r.headers.get("content-type", "nothing")
    if not kind.startswith("text/event-stream"):
        raise Fail(f"GET {path} should be a stream of Server-Sent Events, with the content-type text/event-stream. It says {kind}. The decorator needs "
                   "response_class=EventSourceResponse, and the function yields its events.", "text/event-stream", kind)
    events = []
    for block in r.text.strip().split("\n\n"):
        lines = [line.split(":", 1) for line in block.splitlines() if ":" in line and not line.startswith(":")]
        event = {name.strip(): value.strip() for name, value in lines}
        if "data" in event:
            try:
                event["data"] = json.loads(event["data"])
            except ValueError:
                pass
            events.append(event)
    return events


def _ids(events):
    return [e["data"].get("id") if isinstance(e["data"], dict) else e["data"] for e in events]


def ch20_sse_feed():
    mod = load("20-live")
    c = client_for(mod)
    want = list(mod.FOUND.values())
    events = _events(c, "/items/feed")
    got = [e["data"] for e in events]
    if not mod.FOUND:
        raise Fail("your feed sends the items, and after it FOUND is empty: the feed takes them off the shelf. It should only look at them.", "3 items in FOUND", "0 items")
    if got != want:
        if got == [want]:
            raise Fail("the feed sends one event with all items in it. Send one event per item: yield each of them inside the loop.", "3 events", "1 event")
        if any(isinstance(g, str) and g.startswith("{") for g in got):
            raise Fail("the data of your events is a text with JSON in it: it was turned into JSON twice. Give data the item itself. ServerSentEvent does "
                       "the rest.", show(want[0]), show(got[0]))
        if len(got) == 1 and len(want) > 1 and got[0] == want[0]:
            raise Fail("the feed stops after the first item. Is there a return inside the loop, or right behind the yield?", "3 events", "1 event")
        raise Fail("GET /items/feed should send one event per item, and the data of each event is the whole item."
                   + (f" Your feed sends {len(got)} instead of {len(want)}." if len(got) != len(want) else f" The first event that differs: {differs(want, got)}"),
                   show(want), show(got) if got else "no events")
    for since, ids in ((2, [3]), (1, [2, 3]), (99, [])):
        got = _ids(_events(c, f"/items/feed?since={since}"))
        if got != ids:
            more = " That is one too many: the feed starts after this id, not with it." if got == [since, *ids] else ""
            raise Fail(f"GET /items/feed?since={since} should send only the items whose id is greater than {since}.{more}", show(ids), show(got))
    expect(c.post("/items", json={"title": "red scarf", "station": "University"}), 201, "POST /items")
    if _ids(_events(c, "/items/feed?since=3")) != [4]:
        raise Fail("an item that was logged a moment ago is missing in the feed. Look into FOUND with every request.", "[4]", show(_ids(_events(c, "/items/feed?since=3"))))
    del mod.FOUND[1]  # it was collected: from now on, an id is not a place in the list
    for since, ids in ((3, [4]), (2, [3, 4])):
        got = _ids(_events(c, f"/items/feed?since={since}"))
        if got != ids:
            raise Fail(f"we took item 1 off the shelf, so items 2, 3 and 4 are there. GET /items/feed?since={since} should send the ids {show(ids)}. since is an id, and not a "
                       "place in the list: compare it with the id of each item.", show(ids), show(got))
    return "A Server-Sent Events stream: text/event-stream, one data line per item, readable by any browser."


def ch20_sse_resume():
    mod = load("20-live")
    c = client_for(mod)
    events = _events(c, "/items/feed", missing=" Do the task sse_feed before this one.")
    if _ids(events) != [1, 2, 3]:
        raise Fail("without since and without Last-Event-ID, the feed should send all three items, from the beginning.", "[1, 2, 3]", show(_ids(events)))
    if events[0].get("event") != "found":
        raise Fail("an event has no name yet, or not the right one: a screen waits for events that are called found. ServerSentEvent takes the name as event.",
                   "event: found", f"event: {events[0].get('event', 'nothing')}")
    if [e.get("id") for e in events] != ["1", "2", "3"]:
        raise Fail("each event should carry the id of its item, so that a screen can say what it saw last. ServerSentEvent takes it as id, as a text.",
                   'id: 1, id: 2, id: 3', show([e.get("id") for e in events]))
    for last, ids in ((2, [3]), (1, [2, 3])):
        got = _ids(_events(c, "/items/feed", headers={"Last-Event-ID": str(last)}))
        if got != ids:
            known = c.get("/openapi.json").json()["paths"]["/items/feed"]["get"].get("parameters", [])
            query = "last_event_id" in [p.get("name") for p in known if p.get("in") == "query"]
            headers = [p.get("name") for p in known if p.get("in") == "header"]
            raise Fail(f"with the header Last-Event-ID: {last}, and without since, the feed should start after item {last}." +
                       (" FastAPI looks for last_event_id in the address at the moment. Header() says that it is a header." if query else
                        f" Your route reads the header {headers[0]}: the name of the parameter decides which one, with hyphens for underscores."
                        if headers and "last-event-id" not in [h.lower() for h in headers] else
                        " That is one too many: the screen has seen this item." if got == [last, *ids] else ""), show(ids), show(got))
    if _ids(_events(c, "/items/feed?since=1")) != [2, 3]:
        raise Fail("since does not work any more: GET /items/feed?since=1 should still start after item 1.", "[2, 3]", show(_ids(_events(c, "/items/feed?since=1"))))
    one, zero = (_ids(_events(c, f"/items/feed?since={n}", headers={"Last-Event-ID": "2"})) for n in (1, 0))
    if one == [2, 3] and zero != [1, 2, 3]:  # a feed in which the header always wins, as "Go deeper" describes, is fine too
        raise Fail("GET /items/feed?since=0 with the header Last-Event-ID: 2 should start from the beginning, because since was given. Your route takes this 0 "
                   "for \"not given\". Give since the default None, and ask whether it is None: then the two are not the same any more.", "[1, 2, 3]", show(zero))
    if one != [2, 3] and _ids(_events(c, "/items/feed?since=2", headers={"Last-Event-ID": "1"})) != [2, 3]:
        raise Fail("GET /items/feed?since=1 with the header Last-Event-ID: 2 should start after item 1: with since, everything stays as it is. Your route takes the bigger of "
                   "the two numbers.", "[2, 3]", show(one))
    del mod.FOUND[1]  # it was collected, and a new one came: from now on, an id is not a place in the list
    expect(c.post("/items", json={"title": "red scarf", "station": "University"}), 201, "POST /items")
    events = _events(c, "/items/feed")
    if [e.get("id") for e in events] != ["2", "3", "4"]:
        raise Fail("we took item 1 off the shelf and logged item 4. Each event should carry the id of its item, and not a number that is counted.", '["2", "3", "4"]',
                   show([e.get("id") for e in events]))
    got = _ids(_events(c, "/items/feed", headers={"Last-Event-ID": "3"}))
    if got != [4]:
        raise Fail("we took item 1 off the shelf and logged item 4. With the header Last-Event-ID: 3, the feed should send item 4 only: compare the ids, and do not count places "
                   "in the list.", "[4]", show(got))
    return "Named events with ids: a screen that loses its connection picks up exactly where it left off."


# The guard of the first version of this chapter's starter (before 24 December 2026). Workspaces from then keep it.
DESK_KEY = {"X-Desk-Key": "riverside-desk-7"}
WRITES = re.compile(r"\s*(INSERT|UPDATE|DELETE|REPLACE|WITH)\b", re.I)


class PowerCut(Exception):
    """Raised inside a request to see what the database keeps when a server stops halfway."""


@contextlib.contextmanager
def before_writes(engine, fn):
    """Calls fn(n) just before the n-th statement that writes to this database. Gives back the counter."""
    from sqlalchemy import event

    count = [0]

    def hook(conn, cursor, statement, parameters, context, executemany):
        if WRITES.match(statement):
            count[0] += 1
            fn(count[0])

    event.listen(engine, "before_cursor_execute", hook)
    try:
        yield count
    finally:
        event.remove(engine, "before_cursor_execute", hook)


class Counter:
    """The capstone app with a clerk who is signed in, and ways to look into its database and to disturb it."""

    def __init__(self):
        from fastapi.testclient import TestClient
        from sqlalchemy import event

        self.mod = load("21-capstone")
        for name in ("engine", "Item", "Report", "Claim"):
            if not hasattr(self.mod, name):
                raise Fail(f"{name} is gone from 21-capstone/main.py. The check needs it: put it back.")
        event.listen(self.mod.engine, "connect", lambda c, _: c.execute("PRAGMA synchronous = OFF"))  # do not wait for the disk
        self.c = client_for(self.mod)
        self.like_a_client = TestClient(self.mod.app, raise_server_exceptions=False)  # a crash is a 500 here
        r = self.c.post("/token", data={"username": "meera", "password": "riverside-umbrella-42"})
        self.clerk = "meera" if r.status_code == 200 else None
        self.staff = {"Authorization": f"Bearer {body(r)['access_token']}"} if self.clerk else DESK_KEY
        self.others = [self.item(), self.item()]  # so that the numbers of items, reports and claims are never the same by chance

    def post(self, path, want, what, json=None, headers=None):
        """The answer's body, when the status is the wanted one. A crash is explained in one sentence."""
        try:
            r = self.c.post(path, json=json, headers=self.staff if headers is None else headers)
        except Crash as crash:
            says = str(crash.error)
            hint = (" made_by must be the username of the clerk who is signed in: CurrentUser gives you the clerk."
                    if "NOT NULL constraint failed: claim.made_by" in says else
                    " A claim still names what your route deletes. Nothing is deleted here: the item stays, with the status returned."
                    if "FOREIGN KEY constraint failed" in says and path.endswith("/collect") else
                    " The claim names an item or a report that is not there. Look for both first." if "FOREIGN KEY constraint failed" in says else
                    _what_it_means(crash.error, "POST"))
            raise Crash(what, crash.error, hint + ("" if str(want) in hint else f" It should answer {want}."))
        if r.status_code in (404, 405) and isinstance(body(r), dict) and body(r).get("detail") in ("Not Found", "Method Not Allowed"):
            route = "/claims/{claim_id}/collect" if path.endswith("/collect") else path
            raise Fail(f"there is no POST {route} route yet." + (" That path is there, but not for POST." if r.status_code == 405 and route != "/claims" else
                                                                _its_paths(r) if r.status_code == 404 else ""), str(want), str(r.status_code))
        if r.status_code == 409 and want in (200, 201):
            raise Fail(f"{what} gave 409, but it should be {want}. " + (
                "Nobody has collected this claim, so the question in your where does not find it. An empty column is asked for with is_(None), as in the lesson: Python "
                "answers its own is None at once, before the database sees it." if path.endswith("/collect") else
                "rowcount is 1 when your update has changed the row, and 0 when it came too late. Does the where ask for the right id, and for the old status, held or open?"),
                str(want), f"409 {show(body(r))}")
        if r.status_code == 201 and want == 409:
            with open(self.mod.__file__, encoding="utf-8") as f:
                word = re.search(r"where\([^\n]*\)?[^\n]*[^\w]and[^\w]", f.read())
            raise Fail(f"{what} was accepted. " + ("In your where, the two questions are joined with the Python word and: only the first one is left then. A comma joins them."
                                                   if word else "The update has to ask for the old status too, in its where, and a rowcount of 0 means 409."), "409", "201")
        if want == 401 and r.status_code in (200, 201):
            raise Fail(f"{what} was accepted. Write the route on the desk router: it asks every request for a token.", "401", str(r.status_code))
        expect(r, want, what)
        return body(r)

    def item(self):
        return self.post("/items", 201, "logging an item", {"title": "grey laptop bag", "station": "Tech Park"})["id"]

    def report(self):
        return self.post("/reports", 201, "filing a report", {"title": "grey laptop bag", "contact": "98200 11111"})["id"]

    def claim(self, item, report, want, what, **more):
        return self.post("/claims", want, what, {"item_id": item, "report_id": report}, **more)

    def rows(self, item, report):
        """What the database says now: the item's status, the report's status, and how many claims name either of them."""
        from sqlmodel import Session, or_, select

        with Session(self.mod.engine) as s:
            Claim = self.mod.Claim
            claims = s.exec(select(Claim).where(or_(Claim.item_id == item, Claim.report_id == report))).all()
            it, rp = s.get(self.mod.Item, item), s.get(self.mod.Report, report)
            if item not in self.others and any(s.get(self.mod.Item, n).status != "held" for n in self.others):
                raise Fail(f"a request about item {item} changed other items as well. The where of the update needs the id, beside the status.",
                           f"items {self.others[0]} and {self.others[1]} still held", "not held any more")
            return (it.status if it else None, rp.status if rp else None, len(claims))

    def elsewhere(self, change):
        """Runs change(session) on a connection of its own, as another copy of the server would. False: it was locked out."""
        from sqlalchemy.exc import OperationalError
        from sqlmodel import Session, create_engine

        other = create_engine(self.mod.engine.url, connect_args={"timeout": 0.2, "check_same_thread": False})
        try:
            with Session(other) as s:
                change(s)
                s.commit()
            return True
        except OperationalError:
            return False
        finally:
            other.dispose()

    def meets_a_rival(self, call, change):
        """Sends call() while a rival makes his change after the route has looked and just before it writes.
        Gives back (did the rival get in, the route's answer)."""
        won = []
        with before_writes(self.mod.engine, lambda n: won.append(self.elsewhere(change)) if n == 1 else None):
            r = call(self.like_a_client)
        return bool(won and won[0]), r

    def survives_a_power_cut(self, call, state, words):
        """Stops the request before its first write, then before its second, and so on. Each time nothing may be kept."""
        before = state()
        for n in range(1, 20):
            def cut(k, n=n):
                if k == n:
                    raise PowerCut(f"the server stopped before write {n}")

            with before_writes(self.mod.engine, cut) as writes:
                call(self.like_a_client)
            if writes[0] < n:  # the request ended before its n-th write: every place was tried
                return
            if state() != before:
                raise Fail(f"we stopped the server in the middle of the work, just before write number {n}, and the database kept "
                           f"only half of it: {words(state())}. Make every change first, and commit once, at the end.",
                           words(before), words(state()))

    def at_the_same_moment(self, calls):
        """Sends the calls from two threads at once and gives back their status codes, sorted."""
        gate = threading.Barrier(len(calls))

        def send(call):
            gate.wait()
            return call(self.like_a_client).status_code

        with ThreadPoolExecutor(len(calls)) as pool:
            return sorted(pool.map(send, calls))


def _claim_words(rows):
    return f"the item is {rows[0]}, the report is {rows[1]}, and there {'is' if rows[2] == 1 else 'are'} {rows[2]} claim{'' if rows[2] == 1 else 's'}"


ONE_STEP = ("Reading the status and writing it are two steps, and another clerk fits between them. Let one UPDATE do both: "
            "it changes the row only WHERE it still has the old status, and rowcount tells you if it did.")


def ch21_claim_flow():
    from sqlmodel import update

    desk = Counter()
    item, report = desk.item(), desk.report()
    claim = desk.claim(item, report, 201, "POST /claims for an item that is held and a report that is open")
    if not isinstance(claim, dict) or claim.get("item_id") != item or claim.get("report_id") != report or not isinstance(claim.get("id"), int):
        raise Fail("POST /claims should give back the saved claim with its id.", "a claim with id, item_id, report_id", show(claim))
    if desk.clerk and "made_by" in desk.mod.Claim.model_fields and claim.get("made_by") != desk.clerk:
        raise Fail("made_by should be the username of the clerk who is signed in.", desk.clerk, show(claim.get("made_by")))
    if desk.clerk and "made_by" in desk.mod.Claim.model_fields:  # not always the same clerk
        r = desk.c.post("/token", data={"username": "arjun", "password": "airport-keys-77"})
        theirs = desk.claim(desk.item(), desk.report(), 201, "a claim by Arjun", headers={"Authorization": f"Bearer {body(r)['access_token']}"})
        if theirs.get("made_by") != "arjun":
            raise Fail(f"Arjun signed in and made a claim, and made_by says {show(theirs.get('made_by'))}. It has to be the username of the clerk who is signed in, whoever "
                       "that is.", "arjun", show(theirs.get("made_by")))
    if desk.rows(item, report) != ("claimed", "matched", 1):
        raise Fail("after a claim the item should be claimed and the report matched, with one claim, saved in the database.",
                   _claim_words(("claimed", "matched", 1)), _claim_words(desk.rows(item, report)))

    # What must be refused, and must change nothing
    desk.claim(item, report, 409, "the same claim a second time")
    free, waiting = desk.item(), desk.report()
    for what, pair, want in (
        ("a claim on item 999 (there is no such item)", (999, waiting), 404),
        ("a claim on report 999 (there is no such report)", (free, 999), 404),
        ("a claim on an item that is claimed already, with a new report", (item, waiting), 409),
        ("a claim that gives a new item to a report that is matched already", (free, report), 409),
    ):
        desk.claim(*pair, want, what)
        now = desk.rows(free, waiting)
        if now != ("held", "open", 0):
            raise Fail(f"{what} was refused with {want}, which is right, but something changed all the same. A refused claim "
                       "leaves every row as it was.", _claim_words(("held", "open", 0)), _claim_words(now))
    desk.claim(free, waiting, 401, "a claim without signing in", headers={})

    # All or nothing
    desk.survives_a_power_cut(lambda c: c.post("/claims", json={"item_id": free, "report_id": waiting}, headers=desk.staff),
                              lambda: desk.rows(free, waiting), _claim_words)

    # Two clerks at the same moment: first with a rival who comes between the look and the write, then for real
    Item, Report, Claim = desk.mod.Item, desk.mod.Report, desk.mod.Claim

    def rivals_claim(i, r):
        def change(s):
            s.exec(update(Item).where(Item.id == i).values(status="claimed"))
            s.exec(update(Report).where(Report.id == r).values(status="matched"))
            extra = {"made_by": "arjun"} if "made_by" in Claim.model_fields else {}
            s.add(Claim(item_id=i, report_id=r, **extra))
        return change

    for thing in ("item", "report"):
        i, r = desk.item(), desk.report()
        theirs = (i, desk.report()) if thing == "item" else (desk.item(), r)
        got_in, answer = desk.meets_a_rival(
            lambda c: c.post("/claims", json={"item_id": i, "report_id": r}, headers=desk.staff), rivals_claim(*theirs))
        want = 409 if got_in else 201
        if got_in and answer.status_code == 201:
            raise Fail(f"another clerk took the {thing} after your route had looked at it and before it wrote. Both were told 201, "
                       f"and two claims now name one {thing}. {ONE_STEP}", "409", "201")
        if answer.status_code != want:
            crash = " When the database refuses the second claim with an IntegrityError, catch it and answer 409." if answer.status_code == 500 else ""
            raise Fail(f"another clerk took the {thing} at the same moment, and your route answered {answer.status_code}. "
                       f"It should be {want}.{crash}", str(want), f"{answer.status_code} {show(body(answer))}")
    for number in range(1, 9):
        i, reports = desk.item(), [desk.report(), desk.report()]
        codes = desk.at_the_same_moment([
            lambda c, r=r: c.post("/claims", json={"item_id": i, "report_id": r}, headers=desk.staff) for r in reports])
        if codes != [201, 409]:
            raise Fail(f"two clerks claimed one item at the same moment (try {number}), and the answers were {codes[0]} and {codes[1]}. "
                       "One must get 201 and the other 409.", "201 and 409", f"{codes[0]} and {codes[1]}")
    return "Three rows, all or nothing, and when two clerks claim one item at the same moment, exactly one of them gets it."


def ch21_collect_item():
    from datetime import date

    from sqlmodel import Session, update

    desk = Counter()

    def claimed():
        try:
            pair = desk.item(), desk.report()
            return pair[0], desk.claim(*pair, 201, "POST /claims")["id"]
        except Fail:
            raise Fail("this task needs POST /claims, and it does not work yet: finish claim_flow first.")

    Item, Claim, today = desk.mod.Item, desk.mod.Claim, date.today()

    def rows(item, claim):
        with Session(desk.mod.engine) as s:
            if s.get(Claim, claim) is None:
                raise Fail("after collecting, the claim is gone from the database. It has to stay, with today's date: it says who fetched the bag, and when.",
                           "the claim with its date", "no claim")
            if s.get(Item, item) is None:
                raise Fail("after collecting, the item is gone from the database. It has to stay, with the status returned: the claim names it.",
                           "the item with the status returned", "no item")
            return s.get(Item, item).status, s.get(Claim, claim).collected_on

    def words(rows):
        return f"the item is {rows[0]}, and collected_on is {rows[1] or 'empty'}"

    item, claim = claimed()
    answer = desk.post(f"/claims/{claim}/collect", 200, f"POST /claims/{claim}/collect")
    if not isinstance(answer, dict) or answer.get("collected_on") != today.isoformat():
        raise Fail("the answer should be the claim, with today's date in collected_on.", today.isoformat(), show(answer))
    now = rows(item, claim)
    if now != ("returned", today):
        raise Fail("after collecting, the item should be returned and the claim should have today's date, saved in the database." + (
            " Your answer shows the date, and nothing of it was saved: session.commit() saves it." if now == ("claimed", None) else
            "" if now[1] != today else " The claim has its date. The item is the one whose number stands in item_id of the claim." if now[0] == "claimed" else
            f" The status of the item is {now[0]}, and the word is returned."), words(("returned", today)), words(now))
    desk.post(f"/claims/{claim}/collect", 409, "collecting the same claim twice")
    desk.post("/claims/999/collect", 404, "collecting claim 999 (there is no such claim)")
    item, claim = claimed()
    desk.post(f"/claims/{claim}/collect", 401, "collecting without signing in", headers={})

    def collect(c):
        return c.post(f"/claims/{claim}/collect", headers=desk.staff)

    desk.survives_a_power_cut(collect, lambda: rows(item, claim), words)
    item, claim = claimed()

    def rivals_visit(s):
        s.exec(update(Claim).where(Claim.id == claim).values(collected_on=today))
        s.exec(update(Item).where(Item.id == item).values(status="returned"))

    got_in, answer = desk.meets_a_rival(collect, rivals_visit)
    if got_in and answer.status_code == 200:
        raise Fail("another clerk recorded the visit after your route had looked at the claim and before it wrote, and both were "
                   "told 200. Let one UPDATE look and write: it sets collected_on only WHERE it is still empty.", "409", "200")
    want = 409 if got_in else 200
    if answer.status_code != want:
        raise Fail(f"another clerk recorded the same visit at the same moment, and your route answered {answer.status_code}. "
                   f"It should be {want}.", str(want), f"{answer.status_code} {show(body(answer))}")
    for number in range(1, 5):
        item, claim = claimed()
        codes = desk.at_the_same_moment([collect, collect])
        if codes != [200, 409]:
            raise Fail(f"two clerks recorded one visit at the same moment (try {number}), and the answers were {codes[0]} and "
                       f"{codes[1]}. One must get 200 and the other 409.", "200 and 409", f"{codes[0]} and {codes[1]}")
    return "The bag went home: Lostdesk followed it from the shelf to its owner. Course complete."

# ---------------------------------------------------------------- the table

CHAPTERS = {
    "01-menu-api": [("menu", ch1_menu), ("price", ch1_price)],
    "http-basics": [("health", ch2_health), ("stations", ch2_stations)],
    "path-and-query": [("search", ch3_search), ("by_line", ch3_by_line)],
    "validation": [("limits", ch4_limits), ("search_rules", ch4_search_rules)],
    "request-body": [("found_item", ch5_found_item), ("report_lost", ch5_report_lost)],
    "fields-and-nested": [("item_fields", ch6_item_fields), ("nested_location", ch6_nested_location)],
    "response-models": [("public_report", ch7_public_report), ("report_list_public", ch7_report_list_public)],
    "status-and-errors": [("created_201", ch8_created_201), ("claim_conflict", ch8_claim_conflict)],
    "updates": [("patch_item", ch9_patch_item), ("delete_item", ch9_delete_item)],
    "forms-and-files": [("desk_header", ch10_desk_header), ("upload_photo", ch10_upload_photo)],
    "dependencies": [("pagination_dep", ch11_pagination_dep), ("desk_dep", ch11_desk_dep)],
    "databases": [("create_found", ch12_create_found), ("read_found", ch12_read_found)],
    "crud": [("filter_db", ch13_filter_db), ("update_db", ch13_update_db)],
    "bigger-apps": [("reports_router", ch14_reports_router), ("app_metadata", ch14_app_metadata), ("change_table", ch14_change_table)],
    "testing": [("override_db", ch15_override_db), ("write_tests", ch15_write_tests)],
    "security": [("hash_passwords", ch16_hash_passwords), ("login_token", ch16_login_token)],
    "current-user": [("current_user", ch17_current_user), ("supervisor_only", ch17_supervisor_only), ("own_desk", ch17_own_desk)],
    "async-and-background": [("notify_background", ch18_notify_background), ("parallel_search", ch18_parallel_search)],
    "middleware-and-settings": [("timing_header", ch19_timing_header), ("settings_env", ch19_settings_env)],
    "live-updates": [("sse_feed", ch20_sse_feed), ("sse_resume", ch20_sse_resume)],
    "capstone": [("claim_flow", ch21_claim_flow), ("collect_item", ch21_collect_item)],
}


def main():
    only = os.environ.get("LABBOX_CHAPTER")
    for chapter, tasks in CHAPTERS.items():
        if only and only != chapter:
            continue
        for task, fn in tasks:
            run(task, fn)


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)  # a learner's endless loop may still run in a thread; every result is printed, so nobody has to wait for it

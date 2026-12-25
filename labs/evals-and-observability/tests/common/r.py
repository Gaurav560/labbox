"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import json
import linecache
import os
import re
import subprocess
import sys
import traceback
import types

NOT_THEIRS = ("/_checks/", "/site-packages/", "/dist-packages/", "/usr/lib/", "/usr/local/lib/", "/opt/", "<frozen")


_run, _last = subprocess.run, None


def _remembered(*args, **kwargs):
    """subprocess.run, which also keeps its result: task() can then say why a program left a file half written."""
    global _last
    _last = _run(*args, **kwargs)
    return _last


subprocess.run = _remembered


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def failed(task: str, message: str, expected=None, actual=None) -> None:
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
    print("@@RESULT " + json.dumps(result), flush=True)


class NotJsonLines(Exception):
    """A file that should be in JSON Lines format is not. The text says which line, in words for the learner."""


def lines(path: str) -> list[dict]:
    """The objects of a JSON Lines file. task() turns the error of another format into a message of its own."""
    rows = []
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            rows.append(None)
        if not isinstance(rows[-1], dict):
            raise NotJsonLines(f"{path.rsplit('/', 1)[-1]} is not in JSON Lines format: line {n} is not one JSON object. Every entry gets a line of its own: json.dumps() of one dictionary, "
                               "and a \"\\n\" behind it.")
    return rows


def again(script: str, files: dict[str, str], **values):
    """The learner's module once more, with other data: `files` says which path in its text becomes which other path, so that what it builds
    from its data at the top of the file sees the new data too. values: what these names of the module must hold after that (when somebody
    writes a path in another way, the name gets the value directly)."""
    text = re.sub("|".join(map(re.escape, files)), lambda m: files[m[0]], open(script, encoding="utf-8").read()) if files else open(script, encoding="utf-8").read()
    module = types.ModuleType(script.removesuffix(".py"))
    module.__file__ = os.path.abspath(script)
    lent = sys.modules.setdefault(module.__name__, module) is module  # a dataclass looks its own module up while it is made
    try:
        exec(compile(text, module.__file__, "exec"), module.__dict__)
    finally:
        if lent:
            del sys.modules[module.__name__]
    for name, value in values.items():
        if getattr(module, name, None) != value:
            setattr(module, name, value)
    return module


def rounded(number, places: int) -> bool:
    """Whether a number has no more places than the task asks for. (A sum or a difference of rounded numbers may end in ...0001.)"""
    return isinstance(number, (int, float)) and abs(round(number, places) - number) < 1e-9


def unrounded(value, places: int = 3):
    """The first number in a value (a number, a list or a dict of them) that has more places than the task asks for, or None."""
    inside = value.values() if isinstance(value, dict) else value if isinstance(value, (list, tuple)) else None
    if inside is not None:
        return next((x for x in (unrounded(v, places) for v in inside) if x is not None), None)
    return value if isinstance(value, float) and not rounded(value, places) else None


def _short(error: str, most: int = 240) -> str:
    """The error's own text. A long one ends at its last full stop, so that no sentence stops halfway."""
    error = error.split(" The replay server has only")[0]  # what follows is about asking the real model
    most = 340 if "not recorded: " in error else most
    cut = error[:most]
    return error if len(error) <= most else cut[:cut.rindex(". ")] if ". " in cut[60:] else cut + " ..."


def _where(frames: list[tuple[str, int, str, str]], error: str) -> str:
    """Which line of the learner's own file stopped it, in words. frames: (file, line, function, code), the innermost last."""
    own = [f for f in frames if not any(part in f[0] for part in NOT_THEIRS) and not f[0].startswith("<")]
    if not own:
        return ""

    def place(f, same_file=False):
        return ("" if same_file else f"{f[0].rsplit('/', 1)[-1]} ") + f"line {f[1]}" + (f" (`{f[3].strip()[:90]}`)" if f[3].strip() else "")

    outer, inner = next((f for f in reversed(own) if f[2] == "<module>"), None), own[-1]
    loose = outer and not linecache.getline(outer[0], outer[1])[:1].isspace()  # outside every function and outside the main block
    if loose:
        text = f"{outer[0].rsplit('/', 1)[-1]} stops at {place(outer, True)} with {error}"
        text += f", raised in {place(inner, inner[0] == outer[0])}" if inner is not outer else ""
        return text.rstrip(".") + ". If that line is a try-out of your own, fix it or remove it."
    text = f"{inner[0].rsplit('/', 1)[-1]} stops at {place(inner, True)} with {error}"
    text += f", called from {place(outer, inner[0] == outer[0])}" if outer and inner is not outer else ""
    return text.rstrip(".") + "."


def said(p) -> str:
    """What a script of the learner that did not finish said (a finished subprocess): the line of their file that stopped it and
    the error's own text, or else the last line it printed."""
    err = p.stderr or ""
    last = (err.strip() or (p.stdout or "").strip()).splitlines()
    error = next((line.strip() for line in reversed(last) if re.match(r"\s*[\w.]*(Error|Exception|Interrupt|Exit)\b", line)), last[-1].strip() if last else "")
    syntax = re.search(r'^  File "([^"]+)", line (\d+)\n(.*)\n', err, re.M)
    if syntax and re.search(r"^(SyntaxError|IndentationError|TabError)", err, re.M):
        return f"{syntax[1].rsplit('/', 1)[-1]} cannot be read: line {syntax[2]} (`{syntax[3].strip()[:90]}`) gives {_short(error, 200)}."
    frames = [(f, int(n), fn, code) for f, n, fn, code in re.findall(r'^  File "([^"]+)", line (\d+), in (\S+)\n    (.*)$', err, re.M)]
    stopped = _where(frames, _short(error)) if frames else ""
    words = f'its last line is "{_short(error, 300)}".' if last else "it printed nothing."
    return stopped or (words if p.returncode else f"it ran to its end without an error, and {words}")


def unfinished(p, script: str, out: str) -> str:
    """Why there is nothing to look at: the script stopped with an error, or it ended well and never wrote its file."""
    return f"{script} " + ("did not finish: " if p.returncode else f"wrote no {out}: ") + said(p)


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except SyntaxError as e:
        failed(name, f"{str(e.filename).rsplit('/', 1)[-1]} cannot be read: line {e.lineno} (`{(e.text or '').strip()[:90]}`) gives {type(e).__name__}: {e.msg}.")
    except subprocess.TimeoutExpired as e:
        script = next((str(a).rsplit("/", 1)[-1] for a in e.cmd if str(a).endswith(".py")), "a program") if isinstance(e.cmd, (list, tuple)) else "a program"
        failed(name, f"{script} did not come to an end within {e.timeout:.0f} seconds, so the check stopped it. Look for a loop that never ends.")
    except NotJsonLines as e:
        failed(name, str(e))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        mark = getattr(e, "problem_mark", None)
        if mark is not None:
            return failed(name, f"{mark.name} is not valid YAML at line {mark.line + 1}: {e.problem}. Look at the indentation there "
                                "(spaces, never a tab), the colons and the quotes.")
        frames = [(f.filename, f.lineno, f.name, f.line or linecache.getline(f.filename, f.lineno)) for f in traceback.extract_tb(e.__traceback__)]
        error = f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}".rstrip(": ")
        half = isinstance(e, json.JSONDecodeError) and _last is not None and _last.returncode and isinstance(_last.stderr, str)
        failed(name, _where(frames, _short(error)) or ("a file that your program writes is not complete: " + said(_last) if half else f"the check stopped with {error}"))

"""Shared by the weekly challenges whose answer is a class (w01, w04, w05, w06). common.py starts the learner's file and explains
errors; this one knows how to try out a class.

A Play is a few lines of code, the way a learner could type them: `s = Store()`, `s.add("fuse", 10)`, `s.count("fuse")`. Every play
runs twice: with the learner's class, and with a right one that the check brings along. What the lines give back is compared, line by
line, and nothing else is looked at: not the names of the attributes, not which data structure, not how it is written.

After the plays that were written by hand come a few hundred that are thrown together (always the same ones, so the same answer always
gets the same verdict). When one of them goes wrong, everything is left out that is not needed for it to go wrong: the learner reads
the shortest story that shows the mistake, and can type it into the terminal."""
import ast
import contextlib
import inspect
import io
import os
import random
import sys
from time import perf_counter_ns, process_time

from common import (CRASH, NeverEnds, Raised, Wrong, _default_list, _line_of, _python_says, _tell, _watched, called, code, crashed, equals_plus,
                    find, judge, kept, kind_tip, nodes, none_tip, plain_words, same, show, text_slip, thrown_away, words)


class Play:
    """A few lines of code. tip: what to say when it goes wrong and no better reason is known: why the right answer is what it is."""

    def __init__(self, *lines: str, tip: str = ""):
        self.lines, self.tip = list(lines), tip


def check_class(task: str, file: str, name: str, right: type, plays: list[Play], pair: Play, does=(), asks=(), slips=(), look=None,
                mixed=None, times: int = 300, also=None, done: str = "ok") -> None:
    """The whole check of a challenge that is a class.

    right   a class that does everything right. Its answers are the expected ones.
    plays   from the everyday to the special. All of them are tried, and the learner reads about the first that goes wrong.
    pair    a play with two objects, `a` and `b`, that must not know of each other.
    does    methods that only do something: whatever they give back is not looked at.
    asks    methods that only answer a question: a story can do without them.
    slips   [(a wrong class, a sentence), ...]: what people typically get wrong, written down as code. When the learner's class answers
            like the wrong one, the cause is known, and the sentence says it.
    look    look(cls, line, got, want) -> a sentence, or an empty text: a cause that the answer itself or the learner's code shows.
    mixed   mixed(rng) -> the lines of one play that is thrown together. rng is a random.Random.
    also    also(cls) -> a remark for the pass, or an empty text.
    done    what a pass teaches."""
    judge(task, lambda: _check(file, name, right, plays, pair, set(does), set(asks), slips, look, mixed, times, also, done))


def _check(file, name, right, plays, pair, does, asks, slips, look, mixed, times, also, done) -> str:
    cls = find(file, name, "class")
    with _quiet():
        tries = [_Try(play, cls, right, name, does) for play in [*plays, pair]]
        bad = next((t for t in tries if t.at is not None), None)
        rng = random.Random(7)
        for _ in range(times if mixed and not bad else 0):
            tries.append(_Try(Play(*mixed(rng)), cls, right, name, does))
            if tries[-1].at is not None:
                bad = None if _no_more_room(tries[-1]) else tries[-1]
                break
        if not bad:
            return words(done, also(cls) if also else "")
        bad, wrong = _explain(bad, tries, len(plays), pair, file, name, cls, right, asks, slips, look)
    _say_again(bad, cls, name)
    raise wrong


@contextlib.contextmanager
def _quiet():
    """What the learner's code prints in hundreds of plays goes nowhere."""
    out, err = sys.stdout, sys.stderr
    with open(os.devnull, "w") as nowhere:
        sys.stdout = sys.stderr = nowhere
        try:
            yield
        finally:
            sys.stdout, sys.stderr = out, err


def _say_again(bad, cls, name) -> None:
    """The learner's own print lines, for the Output: from the one story that the message tells, and from no other."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.suppress(Wrong):
        _run(bad.lines[:bad.at + 1], cls, name, bad.want, bad.does)
    if said.getvalue().strip():
        print(f"While this ran:\n    {'; '.join(bad.lines[:bad.at + 1])}\nyour code printed:\n{said.getvalue()[-2000:].rstrip()}\n", flush=True)


def grows(full, step, few: int = 30, many: int = 3000, times: int = 300) -> bool:
    """Does one step take much longer when a hundred times more lies in the object? That is no mistake, only worth a remark. It counts the work
    of the processor, so a busy computer changes nothing. full(size) -> the object; step(object, n) is what is measured."""
    def each(size: int) -> float:
        thing = full(size)
        start = process_time()
        for n in range(times):
            step(thing, n)
        return (process_time() - start) / times

    try:
        return _watched(each, [many]) > max(15 * _watched(each, [few]), 1e-5)
    except NeverEnds:
        return True
    except CRASH:
        return False


def _no_more_room(t) -> bool:
    """A class may start a thread of its own for every object. After a hundred objects the machine has no room for another one, and that is the
    check's doing, not the learner's: it has seen enough."""
    error = t.got[t.at].error if isinstance(t.got[t.at], Raised) else None
    return isinstance(error, MemoryError) or isinstance(error, RuntimeError) and "new thread" in str(error)


# ---------- one play, with the learner's class and with the right one ----------

_ready = {}  # line -> (eval or exec, its code, its method), so that no line is read twice


def _read(line: str) -> tuple:
    if line not in _ready:
        node = ast.parse(line).body[0]
        call, run = node.value, exec if isinstance(node, ast.Assign) else eval
        method = (call.func.attr if isinstance(call.func, ast.Attribute) else "__len__" if call.func.id == "len" else "__init__") if isinstance(
            call, ast.Call) else ""
        _ready[line] = run, compile(line, "<check>", run.__name__), method
    return _ready[line]


def _do(line: str, space: dict):
    run, ready, _ = _read(line)
    return run(ready, space)


def _method(line: str) -> str:
    """add for `s.add("fuse", 10)`, __len__ for `len(c)`, and __init__ for a line that makes a new object: `s = Store()`"""
    return _read(line)[2]


class _Try:
    """A play with both classes. at: the first line that comes out wrong, or None."""

    def __init__(self, play: Play, cls, right, name: str, does: set):
        self.play, self.lines, self.does = play, play.lines, does
        self.want, _ = _run(self.lines, right, name)
        self.got, self.at = _run(self.lines, cls, name, self.want, does)


def _run(lines: list[str], cls, name: str, want: list | None = None, does: set = frozenset()) -> tuple[list, int | None]:
    """What each line gives: a value, or a Raised. With want (that is the learner's class): watched, and with the first wrong line."""
    space, out, at = {name: cls}, [], None
    for i, line in enumerate(lines):
        try:
            if want is None:
                got = kept(_do(line, space))
            else:
                _tell(doing=line)
                _moment()
                got = kept(_watched(_do, (line, space)))
        except NeverEnds as e:
            if at is not None:  # one line is wrong already, and that is the news
                break
            raise Wrong(words(f"Not yet: {_after(lines[:i], want)}{code(line)} never came to an end, so we stopped it.", str(e))) from e
        except CRASH as e:
            got = Raised(e)
        out.append(got)
        if want is not None and at is None and not _right(got, want[i], _method(line) in does):
            at = i
    return out, at


def _moment() -> None:
    """Between two calls a moment goes by, as it does in real life. A class may put things in order by the clock of the computer, and datetime counts
    only millionths of a second: without this, two calls had the same time now and then, and a right answer was refused by bad luck."""
    start = perf_counter_ns()
    while perf_counter_ns() - start < 3000:
        pass


def _right(got, want, silent: bool) -> bool:
    """silent: the line only does something, so its value does not count. An error always does."""
    if isinstance(got, Raised) or isinstance(want, Raised):
        return isinstance(got, Raised) and isinstance(want, Raised) and isinstance(got.error, type(want.error))
    return silent or same(got, want)


def _shorter(bad: _Try, cls, right, name: str, may_go) -> _Try:
    """The same mistake in as few lines as possible. may_go(line): the story may do without this line."""
    lines, size = bad.lines[:bad.at + 1], len(bad.lines)
    while size := size // 2:
        i = 0
        while i + size < len(lines):
            less = lines[:i] + lines[i + size:]
            attempt = _Try(Play(*less, tip=bad.play.tip), cls, right, name, bad.does) if all(map(may_go, lines[i:i + size])) else None
            if attempt and attempt.at is not None:
                bad, lines = attempt, less[:attempt.at + 1]
            else:
                i += size
    return bad


# ---------- what the learner reads ----------

def listed(things: list[str]) -> str:
    """add, take and count"""
    return " and ".join([", ".join(things[:-1])] * (len(things) > 1) + things[-1:])


def _after(lines: list[str], want: list) -> str:
    """What was done before, as code to type: after `s = Store(); s.add("pad", 2)` and a refused `s.take("pad", 5)`, """
    parts, run = [], []
    for line, right in zip(lines, want):
        if isinstance(right, Raised):
            parts += [code("; ".join(run))] * bool(run) + [f"a refused {code(line)}"]
            run = []
        else:
            run.append(line)
    parts += [code("; ".join(run))] * bool(run)
    return f"after {listed(parts)}, " if parts else ""


def _explain(bad: _Try, tries: list, by_hand: int, pair, file, name, cls, right, asks, slips, look) -> tuple[_Try, Wrong]:
    """The first play that went wrong, in its shortest form, and what the learner reads about it."""
    first, fresh = bad, _again(file, name)
    leftover = fresh is not None and _Try(bad.play, fresh, right, name, bad.does).at is None  # right on its own: something is left from before
    if leftover:
        both = _Try(pair, _again(file, name), right, name, bad.does)
        bad = both if both.at is not None else bad
    elif bad.play is not pair:
        thrown = all(bad is not t for t in tries[:by_hand])
        bad = _shorter(bad, cls, right, name, lambda line: _method(line) in asks or thrown and _method(line) != "__init__")
    line, got, want = bad.lines[bad.at], bad.got[bad.at], bad.want[bad.at]
    fn = _written(cls, _method(line))
    if leftover or bad.play is pair:
        tip = words("" if bad.play is pair else "On its own, this comes out right, and after other objects it does not.", _shared(cls, name))
    else:
        tip = _cause(bad, first, tries, cls, name, line, fn, slips, look)
    fine = sum(t.at is None for t in tries[:by_hand])
    count = f"{fine} of {by_hand} tries come out right already." if 0.6 * by_hand <= fine < by_hand else ""
    start = "Not yet: " + _after(bad.lines[:bad.at], bad.want)
    if isinstance(want, Raised):
        wrong = _should_raise(line, got, cls, fn, start, tip or bad.play.tip, count)
    elif isinstance(got, Raised):
        own = _missing(cls, got.error)
        text = crashed(line, got.error, None if own else fn, own or tip or plain_words(got.error, fn) or bad.play.tip)
        wrong = Wrong(words(text.replace("Not yet: ", start, 1), count))
    else:
        tip = tip or bad.play.tip or text_slip(got, want)
        wrong = Wrong(words(f"{start}{code(line)} gave {code(show(got))}, but it should be {code(show(want))}.", tip, count), show(want), show(got))
    wrong.__cause__ = got.error if isinstance(got, Raised) else None
    return bad, wrong


def _again(file, name):
    """The learner's class out of a file that was started anew."""
    try:
        return find(file, name, "class")
    except Wrong:
        return None


def _written(cls, name: str):
    """The learner's own method, or None."""
    fn = getattr(cls, name, None)
    return fn if inspect.isfunction(fn) else None


def _should_raise(line: str, got, cls, fn, start: str, tip: str, count: str) -> Wrong:
    """For a line that has to raise a ValueError, and did not."""
    if isinstance(got, Raised):
        ends = "ended the whole program with exit()." if isinstance(got.error, SystemExit) else f"raised {_python_says(got.error)}"
        return Wrong(words(f"{start}{code(line)} should raise a ValueError, and it {ends}", _line_of(got.error),
                           _other_error(got.error) or _missing(cls, got.error) or tip, count))
    nothing = got is None or _method(line) == "__init__"
    what = "went through without one." if nothing else f"gave {code(show(got))}."
    return Wrong(words(f"{start}{code(line)} should raise a ValueError, and it {what}", _not_raised(fn, None if nothing else got) or tip, count),
                 "raises a ValueError", "no error" if nothing else show(got))


def _other_error(e: BaseException) -> str:
    if "must derive from BaseException" in str(e):
        return "Behind raise stands an error, not a text: raise ValueError(...)."
    if isinstance(e, AssertionError):
        return "assert is for tests, and it raises an AssertionError. Ask with if, and raise the ValueError yourself."
    if type(e) is Exception:
        return "Exception is the name for every kind of error. The task wants the one kind that says: this value is wrong."
    by_hand = ", `raise " in _line_of(e)
    return f"The right moment, and the wrong kind of error: a ValueError is asked for, and not a {type(e).__name__}." if by_hand else ""


def _not_raised(fn, got) -> str:
    """Why did no ValueError come out of this method? Only what its code shows for certain."""
    if isinstance(got, BaseException) or inspect.isclass(got) and issubclass(got, BaseException):
        return "The word that brings an error on its way is raise. return only hands it over like any other value."
    for n in nodes(fn, ast.Expr):
        if isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") in ("ValueError", "Exception"):
            return f"The line {code(ast.unparse(n.value))} makes an error, and nobody sends it on its way. The word raise belongs in front of it."
    for t in nodes(fn, ast.Try):
        if t.handlers and any(isinstance(x, ast.Raise) for part in t.body for x in ast.walk(part)):
            return f"The except in {fn.__name__} catches the error again, so whoever called it never hears of it. Raise it, and let it go."
    if called(fn, "print") and not nodes(fn, ast.Raise):
        return "print only shows a text to a person. The word that brings an error on its way is raise."
    if got is None or nodes(fn, ast.Raise):
        return ""
    return "A value that is given back is easily overlooked, and an error is not. The word for it is raise."


def _missing(cls, e: BaseException) -> str:
    """The tip for a method that is not there, that a value of the same name hides, or that has no self. Or an empty text."""
    if _line_of(e):
        return ""
    if isinstance(e, AttributeError) and type(getattr(e, "obj", None)) is cls:
        return f"Your class has no method called {e.name}. Is its def line indented like the others, and is it the name from the task?"
    if isinstance(e, TypeError) and "has no len()" in str(e):
        return "len(...) asks the method __len__ of your class, and there is none. It has two underscores on each side."
    if isinstance(e, TypeError) and "object is not callable" in str(e):
        return "Your class stores a value under the name of this method, and that hides the method. Give the value another name."
    if isinstance(e, TypeError) and "positional argument" in str(e):
        for name, fn in getattr(cls, "__dict__", {}).items():
            if inspect.isfunction(fn) and f"{name}()" in str(e) and fn.__code__.co_varnames[:1] != ("self",):
                return f"The first parameter of every method is self, and {name} does not have it."
    return ""


# ---------- the cause ----------

def _cause(bad: _Try, first: _Try, tries: list, cls, name, line, fn, slips, look) -> str:
    """Why did it go wrong? The first reason that is certain, or an empty text. first: the play before it was made shorter."""
    got, want = bad.got[bad.at], bad.want[bad.at]
    if seen := look(cls, line, got, want) if look else "":
        return seen
    used = {m: f for m in map(_method, bad.lines[:bad.at + 1]) if m != "__init__" and (f := _written(cls, m))}
    nothing = none_tip(fn, sure=True) if got is None and fn and not isinstance(want, Raised) else ""
    empty = [m for m, f in used.items() if _empty(f)]
    if empty and not (nothing and called(fn, "print")):
        return f"There is no code of yours in {listed(empty)} yet."
    if nothing:
        return nothing
    if not isinstance(got, Raised) and not isinstance(want, Raised) and got is not None and kind_tip(got, want):
        return kind_tip(got, want)
    return _typical(first, tries, name, slips) or next((t for f in used.values() if (t := equals_plus(f) or thrown_away(f))), "")


def _empty(fn) -> bool:
    """Is there nothing but pass, or one fixed answer, in this method?"""
    def fixed(node) -> bool:
        return node is None or isinstance(node, ast.Constant) or isinstance(node, (ast.List, ast.Tuple)) and not node.elts

    body = [n for f in nodes(fn, ast.FunctionDef)[:1] for n in f.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    return bool(nodes(fn, ast.FunctionDef)) and all(isinstance(n, ast.Pass) or isinstance(n, ast.Return) and fixed(n.value) for n in body)


def _typical(first: _Try, tries: list, name, slips) -> str:
    """The sentence about the wrong class that answers like the learner's: the same in the play that went wrong, and right wherever the
    learner's is right. When several fit, the one that is like it most often."""
    best, most = "", 0
    for wrong, sentence in slips:
        if _alike(first, wrong, name) and all(_alike(t, wrong, name) for t in tries if t.at is None):
            hits = sum(_alike(t, wrong, name) for t in tries)
            if hits > most:
                best, most = sentence, hits
    return best


def _alike(t: _Try, wrong, name) -> bool:
    """Does the wrong class answer like the learner's, on every line that was tried?"""
    answers, _ = _run(t.lines[:len(t.got)], wrong, name)
    return all(isinstance(a, Raised) and isinstance(b, Raised) and type(a.error) is type(b.error) if isinstance(a, Raised) or isinstance(b, Raised)
               else _method(line) in t.does | {"__init__"} or same(a, b) for line, a, b in zip(t.lines, t.got, answers))


def _shared(cls, name: str) -> str:
    """Two objects know of each other. Where is the thing that they share?"""
    init = _written(cls, "__init__")
    if init and _default_list(init):
        return _default_list(init).replace("the function", "__init__")
    body = {k: v for k, v in getattr(cls, "__dict__", {}).items() if not k.startswith("__") and not callable(v)
            and not isinstance(v, (property, staticmethod, classmethod))}
    where = next((k for k, v in body.items() if hasattr(v, "__len__")), next(iter(body), ""))
    what = f"{where} stands in the class itself. There it" if where else "What stands outside of the class"
    return f"{what} is made only once, and every {name} uses that same one. Make it in __init__, with self. in front."

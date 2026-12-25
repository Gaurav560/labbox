"""Chapter 7: a trace line per event and a summary of the last run; a scripted model, and tests of the loop that catch eight planted
bugs."""
import ast
import inspect
import json
import os
import shutil
import subprocess
import sys
import time

import r
from conftest import Reply, scripted

FILES = ("tracelog", "scripted", "agent")  # the learner's files, loaded before the check begins
HERE = os.path.dirname(os.path.abspath(__file__))
ABOUT = {  # what each number of the summary is
    "steps": "It is the number of model events.",
    "tool_calls": "It is the number of tool events.",
    "errors": "It is the number of tool results that have the key \"error\". A result is JSON text: read it with json.loads. The bare word "
              "can also stand in a good result; in this trace it is in the name of a mission.",
    "tokens": "It is the tokens of all model events together.",
    "ms": "It is the milliseconds of all model and tool events together, as a whole number.",
}
MISSING = {"ms": " The task event has no ms. Only the model events and the tool events have one.",
           "tokens": " Only the model events have tokens.", "result": " Only the tool events have a result.",
           "step": " Only the model events have a step."}


def written():
    """The trace file, read by the check itself: (its events, None), or (None, the first line that is not one JSON object)."""
    path = os.environ["GEARLOG_TRACE"]
    events = []
    for line in open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else []:
        event, _ = r.data(line)
        if not isinstance(event, dict):
            return None, line
        events.append(event)
    return events, None


def right_summary(want, what, *path):
    """Compares summary() with the five numbers of a trace; False when a number is not right (that is reported)."""
    import tracelog
    got, trouble = r.attempt(tracelog.summary, *path)
    if trouble:
        r.failed("step_trace", trouble + next((why for key, why in MISSING.items() if f"KeyError: '{key}'" in trouble), ""))
        return False
    if not isinstance(got, dict) or not set(want) <= set(got):  # numbers of the learner's own beside the five do no harm
        r.failed("step_trace", "summary() returns a dictionary with the five numbers from the table.", list(want), list(got) if isinstance(got, dict) else got)
        return False
    for name, number in want.items():
        same = isinstance(got[name], int) and not isinstance(got[name], bool) and abs(got[name] - number) <= (3 if name == "ms" else 0)
        if not same:
            r.failed("step_trace", f"The number \"{name}\" is not right yet for {what}. {ABOUT[name]}", f"{name}: {round(number)}", f"{name}: {got[name]!r}")
            return False
    return True


def test_step_trace(fake):
    def check():
        import agent
        fake.script = scripted(Reply(tools=[("reserve_gear", {"kind": "stretcher", "count": 9, "date": "2026-12-05", "mission": "x"})], usage=(100, 10)),
                               Reply(tools=[("check_stock", {"kind": "stretcher", "date": "2026-12-05"})], usage=(120, 20)),
                               Reply("Two are free.", usage=(150, 5)))
        _, trouble = r.attempt(agent.run, "Reserve nine stretchers for tomorrow.", confirm=lambda name, args: True)
        if trouble:
            return r.failed("step_trace", trouble + (" Is it time.time? Without brackets that is the function itself. time.time() gives the number."
                                                     if "builtin_function_or_method is not JSON" in trouble else ""))
        events, broken = written()
        if broken is not None:
            return r.failed("step_trace", "The trace cannot be read back: every event needs a line of its own, one JSON object with a line break "
                            "(\\n) after it.", "one event on each line", broken[:160])
        kinds, want = [e.get("kind") for e in events], ["task", "model", "tool", "model", "tool", "model"]
        if kinds != want:
            return r.failed("step_trace", "Only the last event is in the file. Mode \"w\" empties a file each time it is opened; mode \"a\" adds to "
                            "the end." if kinds in (["model"], ["task", "model"]) else
                            "record() adds one line for each event: the task, then every model call and every tool call, in this order. "
                            "The event's own fields stay as they are, beside the time.", want, kinds)
        if not all("t" in e for e in events[1:]):
            return r.failed("step_trace", "Every line carries the time too, under the name \"t\".", "a line with \"t\"",
                            next(e for e in events[1:] if "t" not in e))
        off = next((e["t"] for e in events[1:] if isinstance(e["t"], (str, bool)) or not isinstance(e["t"], (int, float))
                    or abs(e["t"] - time.time()) > 600), None)
        if off is not None:
            return r.failed("step_trace", "\"t\" is the number that time.time() gives: the seconds since 1 January 1970. With that number, `date -d @...` "
                            "tells when it happened.", f"\"t\": {time.time():.1f}", f"\"t\": {off!r}")
        if [e.get("step") for e in events if e["kind"] == "model"] != [1, 2, 3] or events[2].get("name") != "reserve_gear":
            return r.failed("step_trace", "record() keeps the event's own fields (step, name, result and so on), beside \"t\".",
                            "step 1, 2, 3 and the tools' names", events[1:3])
        if not right_summary({"steps": 3, "tool_calls": 2, "errors": 1, "tokens": 405, "ms": sum(e.get("ms", 0) for e in events)},
                             "the run that just ended"):
            return None

        import tracelog
        keeps = "record(" in inspect.getsource(tracelog.start)  # start() in a file from before 24 December 2026 empties the trace itself
        fake.script = scripted(Reply("Hello!", usage=(90, 3)))
        agent.run("Hello")
        after, _ = written()
        if keeps and (after or [])[:len(events)] != events:
            return r.failed("step_trace", "A second run began, and the lines of the first are gone. Open the file with mode \"a\", which adds to its "
                            "end, and leave the old lines alone.", f"{len(events) + 2} events", f"{len(after or [])} events")
        if not right_summary({"steps": 1, "tool_calls": 0, "errors": 0, "tokens": 93, "ms": after[-1].get("ms", 0)},
                             "the second of two runs in one file (read() gives you the events of the last run)"):
            return None

        def tool(name, result, ms):
            return {"t": 1.0, "kind": "tool", "name": name, "arguments": "{}", "result": json.dumps(result), "ms": ms}
        with open("another.jsonl", "w", encoding="utf-8") as f:
            for e in ({"t": 1.0, "kind": "task", "task": "Two ropes for the error drill, please."},
                      {"t": 1.0, "kind": "model", "step": 1, "tool_calls": ["reserve_gear", "check_stock"], "answer": None, "ms": 1000.4, "tokens": 300},
                      tool("reserve_gear", {"reserved": ["ROPE-01", "ROPE-02"], "date": "2026-12-05", "mission": "error drill"}, 20.2),
                      tool("check_stock", {"error": "unknown kind 'kayak'"}, 3.1),
                      {"t": 1.0, "kind": "model", "step": 2, "tool_calls": [], "answer": "Reserved.", "ms": 500.3, "tokens": 50}):
                f.write(json.dumps(e) + "\n")
        if not right_summary({"steps": 2, "tool_calls": 2, "errors": 1, "tokens": 350, "ms": 1524},
                             "another trace, another.jsonl (summary(path) hands path on to read)", "another.jsonl"):
            return None
        more = [str(k) for k in tracelog.summary("another.jsonl") if k not in ABOUT]
        r.passed("step_trace", "3 steps, 2 tool calls, 1 error, 405 tokens: one look tells you what a run did and cost, and the runs before it "
                 "are still in the file." + (f" Your summary also has {', '.join(more)}, beside the five numbers of the table. That does no harm."
                                             if more else ""))
    r.task("step_trace", check)


ERROR, LIMIT = "test_recovers_from_an_error", "test_stops_after_max_steps"
BUGS = [  # (file, right text, broken text, what is broken, the test that should fail, what that test has to look at)
    ("tools.py", "except (ValueError, TypeError) as e:", "except ZeroDivisionError as e:", "a tool's error stops the whole program", ERROR,
     "The model's first call must be one that the store refuses: 5 stretchers, when 2 are free."),
    ("tools.py", 'return json.dumps({"error": str(e)})', 'return "{}"', "a tool's error never reaches the model", ERROR,
     "Look at what the agent sent next, model.requests[1]: the error must be in there."),
    ("store.py", "_save(reservations() + [", "str([", "a booking is reported and never written down", ERROR,
     "Compare store.reservations() before and after the run."),
    ("store.py", "for i in ids])", "for i in ids + ids])", "every booking is written down twice", ERROR,
     "Count the new bookings: there must be exactly 2."),
    ("store.py", 'ids = stock["ids"][:count]', 'ids = [f"ROPE-{i:02d}" for i in range(1, count + 1)]', "ropes are booked in place of stretchers",
     ERROR, "Look at the gear_id of the new bookings, too."),
    ("agent.py", "range(1, max_steps + 1)", "range(1, 50)", "the agent never looks at max_steps", LIMIT,
     "Let the scripted model ask for a tool more often than the agent may call it."),
    ("agent.py", "range(1, max_steps + 1)", "range(1, max_steps + 2)", "the agent calls the model once more than it may", LIMIT,
     "Count the calls: model.requests has one entry for each."),
    ("agent.py", 'return f"Stopped after {max_steps} steps without an answer."', 'return ""', "the agent gives up without a word", LIMIT,
     "Look at the text that agent.run gives back."),
]


def pytest_on(folder):
    """Runs the learner's tests in a folder: (do they pass?, what pytest printed)."""
    try:
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_agent.py"], cwd=folder,
                           capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "the tests did not end within 60 seconds"
    return p.returncode == 0, p.stdout + p.stderr


def test_scripted_tests(fake):
    def check():
        from scripted import ScriptedModel, call, text
        talk = [{"role": "user", "content": word} for word in ("a", "b", "c", "d")]
        sent = [talk[:n] for n in (1, 2, 3, 4)]  # what the agent sends on four calls: its list grows
        script = [call("check_stock", kind="rope", date="2026-12-05"), text("Eight."), *[text("(the script has ended)")] * 2]
        model = ScriptedModel(script[:2])
        got, trouble = r.attempt(lambda: [model(messages) for messages in sent])
        if trouble:
            return r.failed("scripted_tests", trouble + (" When the script is over, answer text(\"(the script has ended)\")."
                                                         if "IndexError" in trouble else ""))
        if got != script:
            n = next(i for i in range(4) if got[i] != script[i])
            return r.failed("scripted_tests", "ScriptedModel gives back the replies of its script in order, one for each call" + (
                            ". When the script is over, it answers text(\"(the script has ended)\"), every time." if n > 1 else "."),
                            f"call {n + 1}: {script[n]}", f"call {n + 1}: {got[n]}")
        if model.requests != sent:
            return r.failed("scripted_tests", "ScriptedModel keeps the messages of every call in self.requests: one entry for each call, and each entry is the "
                            "whole list.", sent, model.requests)
        sent[0].append({"role": "assistant", "content": "b"})
        if len(model.requests[0]) != 1:
            return r.failed("scripted_tests", "self.requests changed after the call, because it holds the agent's own list, and the agent "
                            "went on adding to it. Keep a copy: list(messages).", "1 message", f"{len(model.requests[0])} messages")
        tree = ast.parse(open("test_agent.py", encoding="utf-8").read(), "test_agent.py")
        names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        lacking = [n for n in (ERROR, LIMIT) if n not in names]
        if lacking:
            return r.failed("scripted_tests", f"test_agent.py has no {' and no '.join(lacking)} yet. (pytest runs the functions whose names "
                            "begin with test_, and this check looks for these two.)")
        work = os.path.join(os.getcwd(), "_tests_copy")
        shutil.rmtree(work, ignore_errors=True)
        shutil.copytree(os.getcwd(), work, ignore=shutil.ignore_patterns("_checks", "_tests_copy", "__pycache__", "state", "memory", "*.jsonl"))
        good, out = pytest_on(work)
        if not good:
            lines = out.strip().splitlines()
            why = next((ln[1:].strip() for ln in lines if ln.startswith("E ")), "")
            return r.failed("scripted_tests", f"Your tests must pass on your own agent first. pytest says: {lines[-1][:160]}."
                            + (f" The first problem: {why[:200]}" if why else ""))
        for file, right, broken, what, name, look in BUGS:
            mine = open(file, encoding="utf-8").read()
            whole = mine if mine.count(right) == 1 else open(os.path.join(HERE, "whole", file), encoding="utf-8").read()
            with open(os.path.join(work, file), "w", encoding="utf-8") as f:
                f.write(whole.replace(right, broken))
            good, _ = pytest_on(work)
            shutil.copy(file, os.path.join(work, file))
            if good:
                return r.failed("scripted_tests", f"Your tests also pass on a broken copy of Gearlog, in which {what}. {name} has to fail there. "
                                + look, f"{name} fails", "every test passes")
        shutil.rmtree(work, ignore_errors=True)
        r.passed("scripted_tests", f"Your tests pass on Gearlog and fail on all {len(BUGS)} broken copies of it, with no network and no cost.")
    r.task("scripted_tests", check)

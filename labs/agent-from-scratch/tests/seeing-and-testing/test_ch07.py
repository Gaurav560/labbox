"""Chapter 7: a trace line per step with a summary; a scripted model, and tests of the loop that catch two planted bugs."""
import json
import os
import shutil
import subprocess
import sys

import r
from conftest import Reply, scripted

HERE = os.path.dirname(os.path.abspath(__file__))


def test_step_trace(fake):
    def check():
        import agent
        import tracelog
        tracelog.PATH = os.environ["GEARLOG_TRACE"]
        fake.script = scripted(Reply(tools=[("reserve_gear", {"kind": "stretcher", "count": 9, "date": "2026-12-05", "mission": "x"})], usage=(100, 10)),
                               Reply(tools=[("check_stock", {"kind": "stretcher", "date": "2026-12-05"})], usage=(120, 20)),
                               Reply("Two are free.", usage=(150, 5)))
        agent.run("Reserve nine stretchers for tomorrow.", confirm=lambda *a: True)
        try:
            events = tracelog.read()
        except ValueError:
            return r.failed("step_trace", "trace.jsonl cannot be read back: every event needs a line of its own, one JSON object with a line "
                            "break (\\n) after it.", "one event a line", open(tracelog.PATH, encoding="utf-8").readline()[:140])
        kinds = [e.get("kind") for e in events]
        if kinds != ["task", "model", "tool", "model", "tool", "model"]:
            return r.failed("step_trace", "record() should append one JSON line per event: the task, then each model call and "
                            "each tool call.", ["task", "model", "tool", "model", "tool", "model"], kinds)
        if not all("t" in e for e in events[1:]):
            return r.failed("step_trace", "Every recorded line carries the time too, under the name \"t\".", "a line with \"t\"",
                            next(e for e in events[1:] if "t" not in e))
        if [e.get("step") for e in events if e["kind"] == "model"] != [1, 2, 3] or events[2].get("name") != "reserve_gear":
            return r.failed("step_trace", "record() must keep the event's own fields (step, name, result and so on), next to \"t\".",
                            "step 1, 2, 3 and the tool names", events[1:3])
        s = tracelog.summary()
        want = {"steps": 3, "tool_calls": 2, "errors": 1, "tokens": 405}
        if {k: s.get(k) for k in want} != want or not isinstance(s.get("ms"), int):
            return r.failed("step_trace", "summary(): model events, tool events, tool results with an error, the tokens of the "
                            "model events, and the total ms as a whole number.", want, s)
        r.passed("step_trace", "3 steps, 2 tool calls, 1 error, 405 tokens: one look at the trace tells you what the run did and cost.")
    r.task("step_trace", check)


def pytest_on(folder):
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_agent.py"], cwd=folder,
                       capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout + p.stderr


def test_scripted_tests(fake):
    def check():
        from scripted import ScriptedModel, call, text
        model = ScriptedModel([call("check_stock", kind="rope", date="2026-12-05"), text("Eight.")])
        first, second, third = model([{"role": "user", "content": "a"}]), model([{"role": "user", "content": "b"}]), model([])
        if first.get("tool_calls") is None or second.get("content") != "Eight." or third.get("content") != "(the script has ended)":
            return r.failed("scripted_tests", "ScriptedModel returns its replies in order, then text(\"(the script has ended)\").")
        if model.requests != [[{"role": "user", "content": "a"}], [{"role": "user", "content": "b"}], []]:
            return r.failed("scripted_tests", "ScriptedModel keeps a copy of every call's messages in self.requests.")
        talk = [{"role": "user", "content": "a"}]
        model = ScriptedModel([text("b")])
        model(talk)
        talk.append({"role": "assistant", "content": "b"})
        if model.requests != [[{"role": "user", "content": "a"}]]:
            return r.failed("scripted_tests", "self.requests changed after the call, because it holds the agent's own list, and the agent "
                            "went on adding to it. Keep a copy: list(messages).", "1 message", f"{len(model.requests[0])} messages")
        work = os.path.join(os.getcwd(), "_tests_copy")
        shutil.rmtree(work, ignore_errors=True)
        shutil.copytree(os.getcwd(), work, ignore=shutil.ignore_patterns("_checks", "_tests_copy", "__pycache__", "state", "memory"))
        code, out = pytest_on(work)
        names = [n for n in ("test_recovers_from_an_error", "test_stops_after_max_steps") if f"def {n}" in open(os.path.join(work, "test_agent.py")).read()]
        if len(names) < 2:
            return r.failed("scripted_tests", "Write test_recovers_from_an_error and test_stops_after_max_steps in test_agent.py.")
        if code != 0:
            lines = out.strip().splitlines()
            why = next((ln[1:].strip() for ln in lines if ln.startswith("E ")), "")
            return r.failed("scripted_tests", f"Your tests must pass on your own agent first. pytest says: {lines[-1][:160]}"
                            + (f" The first problem: {why[:200]}" if why else ""))
        for bug, file, what in (("bug_steps", "agent.py", "an agent that ignores max_steps"),
                                ("bug_errors", "tools.py", "a run_tool that lets a tool's error escape")):
            shutil.copy(os.path.join(HERE, bug, file), os.path.join(work, file))
            code, out = pytest_on(work)
            shutil.copy(os.path.join(os.getcwd(), file), os.path.join(work, file))
            if code == 0:
                return r.failed("scripted_tests", f"Your tests still pass on {what}. A test has to fail when that behaviour breaks.")
        shutil.rmtree(work, ignore_errors=True)
        r.passed("scripted_tests", "Your tests pass on Gearlog and fail on both planted bugs, with no network and no cost.")
    r.task("scripted_tests", check)

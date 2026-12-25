"""Starts the real local server (langgraph dev) on this chapter's folder, with the fake model behind it."""
import inspect
import json
import re
import shutil
import socket
import subprocess
import time
import urllib.request

import pytest
import r
from fake_openai import Reply

BURST = "The main on Station Road has burst!"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    """The address of the running server, or None when it could not load the graph."""
    shutil.rmtree(".langgraph_api", ignore_errors=True)  # the threads of the learner's own server
    with open("check.langgraph.json", "w") as f:
        json.dump({"dependencies": ["."], "graphs": {"harsh": "./_checks/desk.py:graph"}, "env": {"LANGSMITH_TRACING": "false"}}, f)
    port = free_port()
    with open("server.log", "w") as log:
        proc = subprocess.Popen(["langgraph", "dev", "--config", "check.langgraph.json", "--no-browser", "--no-reload", "--port", str(port)],
                                stdout=log, stderr=subprocess.STDOUT)
    url, up = f"http://127.0.0.1:{port}", False
    for _ in range(180):
        try:
            urllib.request.urlopen(url + "/ok", timeout=1)
            up = True
            break
        except Exception:  # noqa: BLE001
            if proc.poll() is not None:
                break
            time.sleep(0.5)
    yield url if up else None
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def load_error() -> str:
    """The server's own words about a graph that it could not load."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", open("server.log").read())
    for line in text.splitlines():
        if "failed to load:" in line:
            return line.split("failed to load:")[1].split(" [langgraph_api")[0].strip()[:300]
    return next((line.strip()[:300] for line in text.splitlines() if "Error" in line), "the server did not start")


def test_route_intent():
    def check():
        from harsh.graph import route_intent
        name = "route_intent"
        for kind, want, why in [
            ("status", "status", "A question about complaints belongs to the status agent."),
            ("rules", "rules", "A question about charges and rules belongs to the rules agent."),
            ("repair", "repair", "A report of something broken belongs to repair."),
            ("other", "other", "A message of the kind other goes to the node other: a person reads it."),
            ("complaint", "other", "complaint is not one of the three kinds that have a part of the desk. Such a message goes to other, so that a person reads it."),
        ]:
            try:
                got = route_intent(r.state(route_intent, messages=[("user", "a message")], intent={"kind": kind, "problem": "none", "street": ""}))
            except KeyError as e:
                if e.args[0] != "kind":
                    raise
                return r.failed(name, "The state itself has no kind. The form that intake has filled in is a dictionary of its own, under intent, and kind is in there.", "the kind in the form", "KeyError: 'kind'")
            except ValueError as e:  # Pydantic's ValidationError is one
                if getattr(e, "title", "") != "Intent":
                    raise
                return r.failed(name, f"Your router makes an Intent again out of the form, and Intent refuses the word {kind}: the run would end here, and nobody would read the message. Read the word out of the dictionary. Then any word can go to other.",
                                f"{kind} -> {want!r}", "ValidationError")
            if isinstance(got, (list, tuple)) and len(got) == 1:
                got = got[0]
            if got is None:
                return r.failed(name, f"route_intent gives nothing back for the kind {kind}. It should return the name of a node.", repr(want), "None")
            if got != want:
                if got == "complaint" and re.search(r"""\bor\s+["']""", inspect.getsource(route_intent)):
                    why += " Look at your or: a text after it is always true, whatever the kind is. Compare the kind with each of the words."
                return r.failed(name, why, f"{kind} -> {want!r}", f"{kind} -> {got!r}")
        r.passed(name, "Every kind of message has its place, and what the desk does not know goes to a person.")
    r.task("route_intent", check)


def test_approve_over_api(fake, server):
    def check():
        import harsh.graph  # noqa: F401  (an error in the learner's own file is explained better here than in the server's log)
        from client import decide
        name = "approve_over_api"
        if not server:
            return r.failed(name, f"langgraph dev could not load the desk, so there is nothing to talk to. It says: {load_error()}")
        from langgraph_sdk import get_sync_client

        def script(body):
            if body.get("response_format"):
                return Reply(json.dumps({"kind": "repair", "problem": "main_burst", "street": "Station Road", "urgent": False}))
            return Reply("ok")
        client = get_sync_client(url=server)
        for approve, note, want in [(True, "go", "A crew is booked for the main burst at Station Road"), (False, "no budget", "could not approve this repair yet (no budget)")]:
            fake.reset()
            fake.script = script
            says = f"approve={approve}, note={note!r}"
            thread = client.threads.create()["thread_id"]
            client.runs.wait(thread, "harsh", input={"messages": [{"role": "user", "content": BURST}]})
            try:
                state = decide(client, thread, approve, note)
            except Exception as e:  # noqa: BLE001  (the server passes on what went wrong inside repair)
                if "is not subscriptable" in str(e) or "KeyError: 'approve'" in str(e):
                    return r.failed(name, "The answer reached repair, but repair could not read it. It looks for approve and note in a dictionary.",
                                    '{"approve": ..., "note": ...}', str(e)[:200])
                if "'Command' object" in str(e):
                    return r.failed(name, "Command is for a graph in your own program. The answer to the server travels as text, so there the command is a plain dictionary, with the key resume.",
                                    "a dictionary", f"{type(e).__name__}: {e}")
                if getattr(getattr(e, "response", None), "status_code", 0) in (404, 422):
                    return r.failed(name, f"The server refused the run: {e.response.status_code} {e.response.reason_phrase}. Does it know a graph with that name? In langgraph.json it is called harsh.", "a run of harsh", e.response.text[:200])
                if client.threads.get_state(thread)["next"] and not client.runs.list(thread, status="error"):
                    return r.failed(name, f"The run failed ({str(e)[:120]}), and the repair still waits: the answer went to another thread. Send it to the thread that decide was given.",
                                    "a run on this thread", "a run on another one")
                raise
            if client.threads.get_state(thread)["next"]:
                if state == {}:
                    return r.failed(name, "decide sends nothing to the server yet: the repair still waits.", f"the run goes on after {says}", "the thread still waits at repair")
                if isinstance(state, dict) and "run_id" in state:
                    return r.failed(name, "runs.create starts a run and comes back at once, before the repair has gone on. decide should wait for the end, with the method that say uses.", "the state at the end of the run", "a run that has just begun")
                return r.failed(name, "decide has run, and the repair still waits. An answer to a waiting run is not a new input: it travels as a command, under the key resume, and decide waits until the run is finished.",
                                f"the run goes on after {says}", "the thread still waits at repair")
            citizen = client.threads.get_state(thread)["values"]["messages"][-1]["content"]
            if want not in citizen:
                if approve or "could not approve" in citizen:
                    why = "The run went on, but the engineer's note got lost on the way: the citizen reads an empty pair of brackets."
                else:
                    why = "The engineer said no, and a crew was booked all the same. Send approve as decide was given it, True or False. (A text is always true, also the text 'no'.)"
                return r.failed(name, why, want, citizen)
            if state is None:
                return r.failed(name, "The engineer's answer arrived, and the run went on. But decide gives nothing back. Return the state that runs.wait gives you.", "the state of the thread", "None")
            answer = (state.get("messages") or [{}])[-1].get("content", "") if isinstance(state, dict) else ""
            if want not in answer:
                return r.failed(name, "The engineer's answer arrived, but decide returns something else than the state after it. Return what runs.wait gives you.", want, repr(state)[:200])
        r.passed(name, "The engineer's yes and her no both travelled over HTTP, and each one finished the run that was waiting for it.")
    r.task("approve_over_api", check)

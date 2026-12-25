"""Starts the real local server (langgraph dev) on this chapter's folder, with the fake model behind it."""
import importlib
import re
import shutil
import socket
import subprocess
import time
import urllib.request

import pytest
import r
from fake_openai import Reply


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    """The address of the running server, or None when it could not load the graph."""
    shutil.rmtree(".langgraph_api", ignore_errors=True)  # the threads of the learner's own server
    port = free_port()
    with open("server.log", "w") as log:
        proc = subprocess.Popen(["langgraph", "dev", "--no-browser", "--no-reload", "--port", str(port)], stdout=log, stderr=subprocess.STDOUT)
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


def why_not_loaded(module) -> str:
    """What is wrong with the app, in our words where the server's own words do not help."""
    said = load_error()
    if "JSONDecodeError" in said:
        return f"The server cannot read langgraph.json: {said.split('JSONDecodeError: ')[-1]}. It should look as in the step before."
    if "Could not find graph" in said:
        return "langgraph.json names a variable in harsh/graph.py that holds the graph, and the server does not find it. In the file as it was, the last line makes it, under the name graph."
    graph = getattr(module, "graph", "missing")
    if graph is None:
        return "The variable graph in harsh/graph.py holds nothing: build_graph has to return the compiled graph."
    if getattr(graph, "__name__", "") == "compile":
        return "build_graph returned the method compile itself. Without brackets behind its name it is never called."
    return f"langgraph dev could not load the graph. It says: {said}"


def test_server_graph(fake, server):
    def check():
        name = "server_graph"
        module = importlib.import_module("harsh.graph")
        # langgraph.json may name a function that builds the graph too, so there need not be a variable graph.
        mine = getattr(getattr(module, "graph", None), "checkpointer", None)
        if mine:
            return r.failed(name, "The graph still brings its own checkpointer, and the server refuses such a graph: it saves every thread itself.",
                            "no checkpointer", type(mine).__name__)
        if not server:
            return r.failed(name, why_not_loaded(module))
        from langgraph_sdk import get_sync_client
        fake.script = lambda b: Reply("Please tell me your phone number.")
        client = get_sync_client(url=server)
        thread = client.threads.create()
        state = client.runs.wait(thread["thread_id"], "harsh", input={"messages": [{"role": "user", "content": "Any update?"}]})
        answer = r.text(state["messages"][-1].get("content")) if state.get("messages") else state
        if answer != "Please tell me your phone number.":
            return r.failed(name, "The server loaded the graph, but a message to Harsh did not come back with the model's answer.", "Please tell me your phone number.", answer)
        r.passed(name, "langgraph dev loaded harsh/graph.py, answered a message, and saved the thread itself.")
    r.task("server_graph", check)


def test_sdk_client(fake, server):
    def check():
        name = "sdk_client"
        from client import ask
        if not server:
            return r.failed(name, f"The server could not load your graph, so there is nothing to talk to. Finish the first task of this chapter first. The server says: {load_error()}")
        import httpx
        from langgraph_sdk import get_sync_client
        client = get_sync_client(url=server)
        thread = client.threads.create()["thread_id"]
        got = []
        for text in ("Any update?", "98220"):
            fake.reset()
            fake.script = lambda b: Reply("I have read: " + " | ".join(fake.texts(b, "user")))
            try:
                answer = ask(client, thread, text)
            except httpx.HTTPStatusError as e:
                if e.response.status_code not in (404, 422):
                    raise
                return r.failed(name, f"The server refused the run: {e.response.status_code} {e.response.reason_phrase}. Does it know a graph with that name? In langgraph.json it is called harsh.", "a run of harsh", e.response.text[:200])
            except KeyError as e:
                if e.args[0] != "messages":
                    raise
                return r.failed(name, "The state had no messages in it yet, because the run was not finished. runs.create starts a run and comes back at once. The table names the method that waits for the end.", "the state at the end of the run", "KeyError: 'messages'")
            except TypeError as e:
                if "generator" not in str(e):
                    raise
                return r.failed(name, "runs.stream gives you the parts of a run one after the other, not the state. The table names the method that waits for the end and gives back the state.", "the state", f"TypeError: {e}")
            if not fake.chat_requests:
                return r.failed(name, "ask returned, but nothing arrived at Harsh. Start a run on the server and wait for its end.", "one run for each message", f"no run, and ask returned {answer!r}")
            heard = fake.texts(fake.chat_requests[-1], "user")
            if not heard:
                return r.failed(name, "Harsh was asked, and no word of the user reached him. The input is a dictionary with the key messages, and the message in it comes from the user.", f"a message of the user: {text}", "no message of the user")
            if "user" in heard or "human" in heard:
                return r.failed(name, "The role of the message arrived as a message of its own. JSON has no pairs, so a pair becomes a list of two texts. Write the message as a dictionary with role and content.", text, " | ".join(heard))
            if text not in heard[-1]:
                return r.failed(name, "Harsh answered, but he received another text than the one that ask was given.", text, heard[-1])
            if not client.runs.list(thread):
                return r.failed(name, "Harsh answered, but there was no run on the thread that ask was given. So he cannot know this message when the next one comes. Hand thread_id on to the server.", "a run on this thread", "none")
            if answer is None:
                return r.failed(name, "Harsh answered, and ask returned nothing. If it prints the answer, client.py still gets None: return the text.", f"I have read: {text}", "None")
            if isinstance(answer, dict):
                return r.failed(name, "ask returns a dictionary, not the answer as text. The text of a message is under its key content.", "a text", str(answer)[:300])
            got.append(answer)
        want = ["I have read: Any update?", "I have read: Any update? | 98220"]
        if got != want:
            return r.failed(name, "Harsh answered, but ask did not return his answer: it is the text of the last message in the state.", want, got)
        r.passed(name, "Two messages on one thread of the server, and Harsh knew the first one at the second.")
    r.task("sdk_client", check)

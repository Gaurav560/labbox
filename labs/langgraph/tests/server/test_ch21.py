"""Starts the real local server (langgraph dev) on this chapter's folder, with the fake model behind it."""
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


def test_server_graph(fake, server):
    def check():
        name = "server_graph"
        from harsh.graph import graph
        if getattr(graph, "checkpointer", None) is not None:
            return r.failed(name, "The graph still brings its own checkpointer, and the server refuses such a graph: it saves every thread itself.",
                            "no checkpointer", type(graph.checkpointer).__name__)
        if not server:
            return r.failed(name, f"langgraph dev could not load the graph. It says: {load_error()}")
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
        from langgraph_sdk import get_sync_client
        client = get_sync_client(url=server)
        thread = client.threads.create()["thread_id"]
        got = []
        for text in ("Any update?", "98220"):
            fake.reset()
            fake.script = lambda b: Reply("I have read: " + " | ".join(fake.texts(b, "user")))
            answer = ask(client, thread, text)
            if not fake.chat_requests:
                return r.failed(name, "ask returned, but nothing arrived at Harsh. Start a run on the server and wait for its end.", "one run for each message", f"no run, and ask returned {answer!r}")
            if isinstance(answer, dict):
                return r.failed(name, "ask returns a dictionary, not the answer as text. The text of a message is under its key content.", "a text", str(answer)[:300])
            got.append(answer)
        want = ["I have read: Any update?", "I have read: Any update? | 98220"]
        if got != want:
            if got[:1] == want[:1] and got[1:] == ["I have read: 98220"]:
                why = "Both messages arrived, but not in one conversation: at the second one, Harsh did not know the first. Use the thread that ask was given."
            elif str(got[0]).startswith("I have read: ") and got[0] != want[0]:
                why = "Harsh answered, but he received another text than the one that ask was given."
            else:
                why = "Harsh answered, but ask did not return his answer: it is the last message in the state."
            return r.failed(name, why, want, got)
        r.passed(name, "Two messages on one thread of the server, and Harsh knew the first one at the second.")
    r.task("sdk_client", check)

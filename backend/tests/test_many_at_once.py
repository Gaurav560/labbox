"""Many learners at once (24 December): an open terminal holds no thread and no database connection, and checks wait in
line. Before, a terminal held one thread of its worker for as long as it was open. A worker had processors + 4 of them, so
on a server with four processors the ninth terminal froze every terminal, Check and lab start of that worker, for good."""
import asyncio
import contextvars
import socket
import threading
import time
import uuid
from contextlib import ExitStack

import pytest
from fastapi.testclient import TestClient

from app import checker, containers
from app.config import get_settings
from app.db import engine
from app.main import app

LAB = "python-basics"
_PG = engine.dialect.name == "postgresql"  # SQLite has no pool of connections to run out of


def within(seconds: float, body) -> None:
    """Run body, but never wait for ever: the fault this file is about is a server that stops answering."""
    failed: list[BaseException] = []

    def run() -> None:
        try:
            body()
        except BaseException as e:  # noqa: BLE001 - handed to the test below
            failed.append(e)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    if failed:
        raise failed[0]
    if t.is_alive():
        pytest.fail(f"no answer within {seconds} s")


def test_open_terminals_hold_no_thread_and_no_database_connection(monkeypatch):
    machines: list[socket.socket] = []

    class Machine:
        id, container_name = None, "fake"

    def open_shell(lab, workspace):
        ours, theirs = socket.socketpair()
        machines.append(theirs)
        return uuid.uuid4().hex, ours, "/tmp/none"

    monkeypatch.setattr(get_settings(), "BLOCKING_THREADS", 2)
    monkeypatch.setattr(containers, "ensure_workspace", lambda *a, **k: Machine())
    monkeypatch.setattr(containers, "open_shell", open_shell)
    asked: list[int] = []
    monkeypatch.setattr(containers, "resize_shell", lambda *a: asked.append(engine.pool.checkedout() if _PG else 0))
    monkeypatch.setattr(containers, "close_shell", lambda name, raw, file: raw.close())

    def body() -> None:
        with TestClient(app) as client, ExitStack() as terminals:
            token = client.post("/api/auth/signup", json={"username": f"many{uuid.uuid4().hex[:8]}", "password": "secret123"}).json()["token"]
            sockets = [terminals.enter_context(client.websocket_connect(f"/ws/terminal/{LAB}?token={token}")) for _ in range(7)]
            for n, ws in enumerate(sockets):  # seven terminals, two threads
                assert ws.receive_json() == {"type": "status", "message": "connected"}
                ws.send_json({"type": "resize", "cols": 80, "rows": 24})  # goes through a thread
                ws.send_json({"type": "input", "data": f"ls {n}\n"})
            for n, (ws, machine) in enumerate(zip(sockets, machines)):
                machine.settimeout(10)
                assert machine.recv(100) == f"ls {n}\n".encode()  # what the learner typed arrives
                machine.sendall(f"answer {n}".encode())
                assert ws.receive_bytes() == f"answer {n}".encode()
            assert max(asked) <= 2  # seven terminals, but not seven database connections (one or two belong to the app itself)
            machines[0].close()  # the shell ends: the page is told
            assert sockets[0].receive_json() == {"type": "exit"}

    within(60, body)


def test_checks_wait_in_line(monkeypatch):
    monkeypatch.setattr(get_settings(), "CHECKS_AT_ONCE", 2)
    checker._pool.cache_clear()
    word = contextvars.ContextVar("word", default="none")
    now, most, guard = 0, 0, threading.Lock()

    def check(n: int) -> str:
        nonlocal now, most
        with guard:
            now += 1
            most = max(most, now)
        time.sleep(0.05)
        with guard:
            now -= 1
        return f"{n} {word.get()}"

    async def everybody() -> list[str]:
        word.set("kept")  # the request id of the log lines travels like this
        return await asyncio.gather(*(checker.in_line(check, n) for n in range(8)))

    try:
        assert asyncio.run(everybody()) == [f"{n} kept" for n in range(8)]
        assert most == 2
    finally:
        checker._pool.cache_clear()

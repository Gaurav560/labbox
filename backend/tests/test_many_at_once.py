"""Many learners at once (24 December): an open terminal holds no thread and no database connection, and checks wait in
line. Before, a terminal held one thread of its worker for as long as it was open. A worker had processors + 4 of them, so
on a server with four processors the ninth terminal froze every terminal, Check and lab start of that worker, for good."""
import asyncio
import contextvars
import socket
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

import pytest
import requests
from fastapi.testclient import TestClient

from app import checker, containers, lab_setup, limits, services
from app.config import get_settings
from app.db import engine
from app.labs import get_lab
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


@pytest.mark.skipif(not _PG, reason="SQLite needs no connection pool")
def test_machines_that_start_hold_no_database_connection(monkeypatch):
    """A class opens its lab together: every page asks for the setup (which starts the machine), the file to show and a
    terminal, and all of them wait for the machine. A worker has 30 connections for everything the site does."""
    asked: list[int] = []

    def slow(*args, **kwargs):  # Docker at work
        time.sleep(0.4)
        asked.append(engine.pool.checkedout())
        return False

    monkeypatch.setattr(containers, "container_status", lambda name: "missing")
    monkeypatch.setattr(containers, "_get", lambda name: None)
    monkeypatch.setattr(containers, "_create", slow)
    monkeypatch.setattr(services, "ensure_services", slow)
    monkeypatch.setattr(limits, "make_room", lambda *a: [])
    monkeypatch.setattr(limits, "check_server_memory", lambda: None)
    monkeypatch.setattr(lab_setup, "exec_setup", slow)

    def body() -> None:
        with TestClient(app) as client:
            first = get_lab(LAB).chapters[0]  # the labs are loaded when the app starts
            monkeypatch.setattr(first, "setup", ["true"])
            tokens = [client.post("/api/auth/signup", json={"username": f"many{uuid.uuid4().hex[:8]}", "password": "secret123"}).json()["token"]
                      for _ in range(6)]
            client.cookies.clear()

            def ask(token: str, what: str) -> int:
                headers = {"Authorization": f"Bearer {token}"}
                if what == "start":
                    return client.post(f"/api/labs/{LAB}/workspace/start", headers=headers).status_code
                return client.post(f"/api/labs/{LAB}/chapters/{first.id}/{what}", headers=headers, json={}).status_code

            with ThreadPoolExecutor(18) as class_:
                codes = list(class_.map(lambda job: ask(*job), [(t, w) for t in tokens for w in ("setup", "focus", "start")]))
            assert codes == [200] * 18

    within(90, body)
    assert len(asked) >= 18  # six machines: services, container, setup
    assert max(asked) <= 5, asked  # eighteen requests wait; the connections in use are those of a moment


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


def test_a_machine_that_prepares_itself_holds_no_place_in_the_line(monkeypatch):
    """Two learners whose Kubernetes chapter was being prepared stopped Check for everybody else on their worker (25 December)."""
    monkeypatch.setattr(get_settings(), "CHECKS_AT_ONCE", 1)
    checker._pool.cache_clear()
    slow, preparing, go_on = get_lab("kubernetes-from-zero"), threading.Event(), threading.Event()

    def make_ready(session, user, lab, chapter_id):
        if lab.id == slow.id:
            preparing.set()
            assert go_on.wait(60)

    monkeypatch.setattr(checker, "make_ready", make_ready)
    monkeypatch.setattr(checker, "run_check", lambda session, user, lab, chapter_id, only=None: checker.CheckResponse(
        passed_count=0, total_count=0, results=[], output=lab.id, duration_ms=1))
    try:
        with TestClient(app) as client:
            def press(lab):
                me = client.post("/api/auth/signup", json={"username": f"many{uuid.uuid4().hex[:8]}", "password": "secret123"}).json()["token"]
                return client.post(f"/api/labs/{lab.id}/check", json={"chapter_id": lab.chapters[1].id}, headers={"Authorization": f"Bearer {me}"}).json()

            with ThreadPoolExecutor(1) as other:
                first = other.submit(press, slow)
                assert preparing.wait(30)
                within(30, lambda: press(get_lab(LAB)))  # the only place is free
                assert not first.done()
                go_on.set()
                assert first.result(30)["output"] == slow.id
    finally:
        go_on.set()
        checker._pool.cache_clear()


@pytest.mark.parametrize("error", [requests.exceptions.ReadTimeout("read timeout=60"), requests.exceptions.ConnectionError("refused")])
def test_a_docker_that_does_not_answer_is_told_kindly(monkeypatch, error):
    """On an overloaded server Docker's library gives up after a minute (24 December: a Check said "Internal Server Error")."""

    def give_up(*args, **kwargs):
        raise error

    monkeypatch.setattr(checker, "run_check", give_up)
    with TestClient(app) as client:
        token = client.post("/api/auth/signup", json={"username": f"many{uuid.uuid4().hex[:8]}", "password": "secret123"}).json()["token"]
        chapter = get_lab(LAB).chapters[0].id
        r = client.post(f"/api/labs/{LAB}/check", json={"chapter_id": chapter}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 503
    assert r.json() == {"detail": limits.BUSY_MESSAGE}

"""WebSocket <-> docker exec bridge for the in-browser terminal."""
import asyncio
import json
import logging
import secrets
import time

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from sqlmodel import Session
from starlette.websockets import WebSocketState

import jwt
from jwt import PyJWTError as JWTError

from . import containers, shared, slots
from .auth import ALGORITHM, site_origins, user_from_token
from .config import get_settings
from .db import engine, give_back
from .labs import get_lab
from .models import User, Workspace

log = logging.getLogger(__name__)

RECV_BYTES = 4096
MAX_INPUT_CHARS = 64 * 1024
CLOSE_UNAUTHORIZED = 4401
CLOSE_NOT_FOUND = 4404
CLOSE_ERROR = 1011


TICKET_SECONDS = 60
TICKET_SCOPE = "terminal"


def make_ticket(user: User, lab_id: str) -> str:
    exp = int(time.time()) + TICKET_SECONDS
    return jwt.encode({"sub": str(user.id), "scope": TICKET_SCOPE, "lab": lab_id, "exp": exp, "jti": secrets.token_hex(8)},
                      get_settings().JWT_SECRET, algorithm=ALGORITHM)


def redeem_ticket(ticket: str, lab_id: str, session: Session) -> User | None:
    """The user of a valid, unused ticket for this lab; None otherwise. A ticket works once (Redis, or memory)."""
    try:
        p = jwt.decode(ticket, get_settings().JWT_SECRET, algorithms=[ALGORITHM])
        if p.get("scope") != TICKET_SCOPE or p.get("lab") != lab_id:
            return None
        user_id, jti = int(p["sub"]), str(p["jti"])
    except (JWTError, KeyError, ValueError, TypeError):
        return None
    if shared.claim(f"terminal-ticket:{jti}", TICKET_SECONDS * 2) is None:
        return None  # already used
    return session.get(User, user_id)


async def _fail(ws: WebSocket, code: int, message: str) -> None:
    await ws.send_json({"type": "error", "message": message})
    await ws.close(code=code)


async def run_terminal(ws: WebSocket, lab_id: str, token: str | None, ticket: str | None = None) -> None:
    # Accept first: closing before accept would send a plain HTTP 403 and lose our close code.
    await ws.accept()
    origin = ws.headers.get("origin")
    if origin and origin.rstrip("/") not in site_origins(ws):  # type: ignore[arg-type]
        await _fail(ws, CLOSE_UNAUTHORIZED, "This terminal must be opened from a LabBox page")
        return
    with Session(engine) as session:
        if ticket:
            user = redeem_ticket(ticket, lab_id, session)
        else:
            user = user_from_token(token, session) if token else None
        if user is None:
            await _fail(ws, CLOSE_UNAUTHORIZED, "Not authenticated")
            return
        try:
            lab = get_lab(lab_id)
            slots.require_open(session, user, lab)
            give_back(session)  # the machine may still be starting
            # A page that stayed open connects again by itself after a release: what runs stays as it is under the learner's
            # hands. Their machine and database become today's when they open the lab, or a chapter, themselves.
            workspace = await asyncio.to_thread(containers.ensure_workspace, session, user, lab, rebuild=False)
            exec_id, raw, session_file = await asyncio.to_thread(containers.open_shell, lab, workspace)
        except HTTPException as e:
            await _fail(ws, CLOSE_NOT_FOUND if e.status_code == 404 else CLOSE_ERROR, str(e.detail))
            return
        user_id, workspace_id, container = user.id, workspace.id, workspace.container_name

    # From here on a terminal holds no thread and no database connection. It used to hold one of each for as long as it
    # was open: a worker has only a few threads (processors + 4), so on a server with 4 processors the ninth terminal of
    # a worker froze every terminal, Check and lab start of that worker, for good (found 24 December, before it happened).
    loop = asyncio.get_running_loop()
    raw.setblocking(False)
    log.info("Terminal opened user=%s lab=%s exec=%s", user_id, lab.id, exec_id[:12])

    async def container_to_browser() -> None:
        while True:
            try:
                data = await loop.sock_recv(raw, RECV_BYTES)
            except OSError:
                data = b""
            if not data:
                await ws.send_json({"type": "exit"})
                return
            await ws.send_bytes(data)

    async def browser_to_container() -> None:
        last_touch = time.monotonic()
        while True:
            text = await ws.receive_text()
            try:
                msg = json.loads(text)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            kind = msg.get("type")
            if kind == "input" and isinstance(msg.get("data"), str):
                await loop.sock_sendall(raw, msg["data"][:MAX_INPUT_CHARS].encode())
            elif kind == "resize":
                try:
                    cols = max(1, min(500, int(msg["cols"])))
                    rows = max(1, min(200, int(msg["rows"])))
                except (KeyError, TypeError, ValueError):
                    continue
                await asyncio.to_thread(containers.resize_shell, exec_id, cols, rows)
            elif kind == "ping":
                await ws.send_json({"type": "pong"})
            if time.monotonic() - last_touch >= containers.TOUCH_MIN_SECONDS:
                last_touch = time.monotonic()
                await asyncio.to_thread(_touch, workspace_id)

    tasks: list[asyncio.Task[None]] = []
    try:
        await ws.send_json({"type": "status", "message": "connected"})
        tasks = [asyncio.create_task(container_to_browser()), asyncio.create_task(browser_to_container())]
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except (WebSocketDisconnect, RuntimeError):
        pass  # the page went away before the first message
    finally:
        for t in tasks:
            t.cancel()
        try:
            if tasks:
                await asyncio.wait(tasks)  # nobody listens on the socket any more: it can be closed
        finally:
            await asyncio.to_thread(containers.close_shell, container, raw, session_file)
        for t in tasks:
            exc = None if t.cancelled() else t.exception()
            if exc and not isinstance(exc, (WebSocketDisconnect, RuntimeError)):
                log.warning("Terminal task ended with %r", exc)
        if ws.client_state == WebSocketState.CONNECTED:
            try:
                await ws.close()
            except RuntimeError:
                pass
        log.info("Terminal closed user=%s lab=%s", user_id, lab.id)


def _touch(workspace_id: int | None) -> None:
    """The learner is typing: the machine is in use (its idle clock starts again)."""
    with Session(engine) as session:
        if workspace := session.get(Workspace, workspace_id):
            containers.touch(session, workspace)

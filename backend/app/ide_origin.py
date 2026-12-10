"""VS Code and Preview on their own address (IDE_ORIGIN; owner, 5 December).

The browser keeps every address (origin) apart: a script running in a learner's Preview, or in VS Code, cannot read the
main site's pages, storage or cookies when it runs on another address. So with IDE_ORIGIN set:

- the IDE address serves only VS Code (/ide/...), Preview (/preview/...), the sign-in hand-off (/ide-login) and their
  small files (/ide-fonts/..., /api/ide/bridge.js); everything else there is 404, the rest of the API included;
- the main address no longer serves /ide, /preview or /ide-login;
- the IDE address may be shown in a frame only by the main site's pages (frame-ancestors).

Signing the IDE address in: the main site cannot set a cookie for another address, so the lab page gets a one-minute,
single-use ticket and opens <IDE_ORIGIN>/ide-login?ticket=...&next=/ide/...; that sets the preview pass (an HttpOnly,
host-only cookie on the IDE address, never a login) and redirects to `next`.
"""
import re
import secrets
import time
from urllib.parse import urlsplit

import jwt
from jwt import PyJWTError as JWTError
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import shared
from .auth import ALGORITHM
from .config import get_settings
from .models import User

TICKET_SECONDS = 60
TICKET_SCOPE = "ide-login"
IDE_PATHS = ("/ide/", "/preview/", "/ide-fonts/")
IDE_FILES = ("/ide-login", "/api/ide/bridge.js", "/api/proxy/auth")  # the last: Caddy asks it before a websocket (DECISIONS.md)
_NEXT = re.compile(r"^/(ide|preview)/[A-Za-z0-9._-]+(/[^\s\\]*)?(\?[^\s\\]*)?$")


def origin() -> str:
    return get_settings().IDE_ORIGIN.rstrip("/")


def host() -> str | None:
    """host[:port] of the IDE address, or None when VS Code and Preview share the app's address."""
    return urlsplit(origin()).netloc.lower() or None


def app_origins() -> list[str]:
    """The main site's addresses: the only pages that may frame the IDE address and talk to VS Code's bridge."""
    s = get_settings()
    out = [s.PUBLIC_URL.rstrip("/")] if s.PUBLIC_URL else []
    return out + [o.rstrip("/") for o in s.cors_origins if o.rstrip("/") not in out]


def make_ticket(user: User) -> str:
    exp = int(time.time()) + TICKET_SECONDS
    return jwt.encode({"sub": str(user.id), "scope": TICKET_SCOPE, "exp": exp, "jti": secrets.token_hex(8)},
                      get_settings().JWT_SECRET, algorithm=ALGORITHM)


def redeem_ticket(ticket: str) -> int | None:
    """The user id of a valid, unused ticket; None otherwise. A ticket works once."""
    try:
        p = jwt.decode(ticket, get_settings().JWT_SECRET, algorithms=[ALGORITHM])
        if p.get("scope") != TICKET_SCOPE:
            return None
        user_id, jti = int(p["sub"]), str(p["jti"])
    except (JWTError, KeyError, ValueError, TypeError):
        return None
    if shared.claim(f"ide-login:{jti}", TICKET_SECONDS * 2) is None:
        return None
    return user_id


def login_url(user: User) -> str:
    """Where the lab page sends a frame first: add &next=<the /ide/... or /preview/... path>."""
    return f"{origin()}/ide-login?ticket={make_ticket(user)}"


def safe_next(path: str | None) -> str | None:
    """Only a VS Code or Preview path on the IDE address itself (never another site, never //host)."""
    if not path or "//" in path or not _NEXT.match(path):
        return None
    return path


def from_lab_page(headers) -> bool:
    """/ide-login only for a frame the lab page itself opens (security review, 5 December). Otherwise another site could
    send the learner's browser to it with the attacker's own ticket: the learner's Preview would then show the attacker's
    app, on the same address as the learner's VS Code next to it. Browsers mark such a load Sec-Fetch-Dest: iframe from
    the same site; one that sends no Sec-Fetch headers must come with the main site's address as its Referer."""
    dest, site = headers.get("sec-fetch-dest"), headers.get("sec-fetch-site")
    if dest or site:
        return dest == "iframe" and site in ("same-site", "same-origin")
    referer = headers.get("referer", "")
    return any(referer == o or referer.startswith(o + "/") for o in app_origins())


def _ide_path(path: str) -> bool:
    return path.startswith(IDE_PATHS) or path in IDE_FILES


class HostSplit:
    """Keeps the two addresses apart (pure ASGI, so streaming and websockets pass straight through)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        ide = host()
        if ide is None or scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        here = headers.get(b"host", b"").decode("latin-1").lower()
        path = scope.get("path", "")
        if here == ide:
            if not _ide_path(path):
                return await self._refuse(scope, receive, send, "The IDE address serves VS Code and Preview only.")
            if scope["type"] == "http":
                send = _with_frame_ancestors(send)
        elif path.startswith(("/ide/", "/preview/")) or path == "/ide-login":
            return await self._refuse(scope, receive, send, "VS Code and Preview open from the lab page.")
        await self.app(scope, receive, send)

    @staticmethod
    async def _refuse(scope: Scope, receive: Receive, send: Send, why: str) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4404, "reason": why})
            return
        await PlainTextResponse(why, status_code=404)(scope, receive, send)


def _with_frame_ancestors(send: Send) -> Send:
    """Only the main site's pages, and the IDE address's own, may show it in a frame (another site cannot dress it up as
    its own)."""
    # 'self' too: VS Code frames its own pages (the extension host, webviews) from this same address (8 December: without
    # it the extension host frame was refused with ERR_BLOCKED_BY_RESPONSE).
    value = ("frame-ancestors 'self' " + " ".join(app_origins())).encode()

    async def wrapped(message: Message) -> None:
        if message["type"] == "http.response.start":
            message = {**message, "headers": [*message.get("headers", []), (b"content-security-policy", value)]}
        await send(message)

    return wrapped

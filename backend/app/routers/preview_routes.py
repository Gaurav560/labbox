import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request, Response, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from .. import containers, ide, ide_origin, preview
from ..slots import lab_open
from ..auth import get_current_user, is_https
from ..config import get_settings
from ..db import get_session, give_back
from ..labs import PreviewPort, get_lab
from ..models import User, Workspace

router = APIRouter(tags=["preview"])


class PreviewInfo(BaseModel):
    ports: list[PreviewPort]
    origin: str = ""  # the IDE address the preview lives on ("" : the app's own address)
    login: str = ""  # with an IDE address: open <login>&next=<preview path> first, once (it signs that address in)


@router.post("/api/labs/{lab_id}/preview/ticket", response_model=PreviewInfo, dependencies=[Depends(lab_open)])
def preview_ticket(lab_id: str, response: Response, user: User = Depends(get_current_user)) -> PreviewInfo:
    """Sets the HttpOnly preview cookie for this browser. The lab page calls it when it opens. With an IDE address,
    the main site cannot set that address's cookie: it hands back a one-minute sign-in link instead."""
    lab = get_lab(lab_id)
    if ide_origin.host():
        return PreviewInfo(ports=lab.preview, origin=ide_origin.origin(), login=ide_origin.login_url(user))
    response.set_cookie(
        preview.COOKIE,
        preview.ticket(user),
        max_age=preview.TICKET_MINUTES * 60,
        httponly=True,
        samesite="strict",
        path="/preview",
    )
    return PreviewInfo(ports=lab.preview)


_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]


@router.api_route("/preview/{lab_id}/{port}", methods=_METHODS, include_in_schema=False)
@router.api_route("/preview/{lab_id}/{port}/{path:path}", methods=_METHODS, include_in_schema=False)
async def preview_http(request: Request, lab_id: str, port: int, path: str = ""):
    return await preview.proxy_http(request, lab_id, port, path)


@router.websocket("/preview/{lab_id}/{port}/{path:path}")
async def preview_ws(ws: WebSocket, lab_id: str, port: int, path: str = ""):
    await preview.proxy_ws(ws, lab_id, port, path)


@router.get("/api/proxy/auth", include_in_schema=False)
async def proxy_auth(request: Request):
    """Caddy's forward_auth for VS Code and Preview websockets (DECISIONS.md, 10 December): may this connection open,
    and to which machine? 200 with the machine's address in headers, or the error the browser gets instead."""
    uri = request.headers.get("x-forwarded-uri", "")
    # The same split as ide_origin.HostSplit: with an IDE address, VS Code and Preview open only there.
    ide_host = ide_origin.host()
    asked = (request.headers.get("x-forwarded-host") or request.headers.get("host", "")).split(",")[0].strip().lower()
    if ide_host and asked != ide_host:
        raise HTTPException(404, "VS Code and Preview open from the lab page.")
    headers = await asyncio.to_thread(preview.auth_upstream, uri, request.cookies.get(preview.COOKIE),
                                      request.headers.get("cookie", ""))
    return Response(status_code=200, headers={**headers, "Cache-Control": "no-store"})


@router.post("/api/labs/{lab_id}/active", status_code=204)
def machine_active(lab_id: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> Response:
    """The learner is typing in VS Code (the lab page hears it from VS Code's bridge and sends this at most once a
    minute). Since Caddy carries VS Code's messages, the backend no longer sees the keys, and the idle reaper would
    otherwise stop a busy machine."""
    lab = get_lab(lab_id)
    ws = session.exec(select(Workspace).where(Workspace.user_id == user.id, Workspace.lab_id == lab.id)).first()
    if ws is not None:  # never makes a workspace: typing in a lab you have no machine for touches nothing
        containers.touch(session, ws, force=False)
    return Response(status_code=204)


class IdeInfo(BaseModel):
    available: bool  # false: VS Code is not installed or switched off, use the classic editor
    ready: bool = False
    url: str = ""
    login: str = ""  # with an IDE address: open <login>&next=<the path of url> first (it signs that address in)
    started: bool = False  # it did not run in the machine: a window that was open before must load anew


@router.post("/api/labs/{lab_id}/ide", response_model=IdeInfo, dependencies=[Depends(lab_open)])
async def open_ide(lab_id: str, response: Response, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> IdeInfo:
    """Make sure the machine and its VS Code are running, set the proxy cookie for /ide, return the URL."""
    lab = get_lab(lab_id)
    if not ide.for_lab(lab):
        return IdeInfo(available=False)
    assert user.id is not None
    give_back(session)
    await asyncio.to_thread(containers.upgrade_for_ide, session, user, lab)
    ws = await asyncio.to_thread(containers.ensure_workspace, session, user, lab)
    started = bool(await asyncio.to_thread(ide.start, lab, ws))
    ready = await asyncio.to_thread(ide.wait_ready, lab, ws)
    path = f"{ide.base_path(lab.id)}/?tkn={ide.token(user.id, lab.id)}&workspace={ide.workspace_file(lab.id)}"
    if ide_origin.host():
        return IdeInfo(available=True, ready=ready, url=ide_origin.origin() + path, login=ide_origin.login_url(user), started=started)
    response.set_cookie(preview.COOKIE, preview.ticket(user), max_age=preview.TICKET_MINUTES * 60, httponly=True, samesite="strict", path="/ide")
    return IdeInfo(available=True, ready=ready, url=path, started=started)


_USED = ("<!doctype html><meta charset='utf-8'><title>Open it from the lab page</title>"
         "<body style='font:15px/1.6 system-ui,sans-serif;margin:24px;color:#555e70'>"
         "<p>This link has expired. Open VS Code or the preview again from the lab page.</p></body>")


@router.get("/ide-login", include_in_schema=False)
def ide_login(request: Request, ticket: str = "", next: str = "", session: Session = Depends(get_session)):
    """The IDE address signs itself in (see app/ide_origin.py): a one-minute ticket becomes the preview pass on this
    address, then on to VS Code or the preview. A used ticket is fine when the pass is already here (a frame reloaded)."""
    target = ide_origin.safe_next(next)
    if not ide_origin.host() or target is None:
        raise HTTPException(404, "Not found")
    if not ide_origin.from_lab_page(request.headers):
        return HTMLResponse(_USED.replace("This link has expired", "This link works only inside the lab page"),
                            status_code=403, headers={"Cache-Control": "no-store"})
    user_id = ide_origin.redeem_ticket(ticket) if ticket else None
    user = session.get(User, user_id) if user_id is not None else None
    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    if user is None:
        if preview._user(request.cookies.get(preview.COOKIE)) is not None:
            return RedirectResponse(target, status_code=303, headers=headers)
        return HTMLResponse(_USED, status_code=403, headers=headers)
    r = RedirectResponse(target, status_code=303, headers=headers)
    r.set_cookie(preview.COOKIE, preview.ticket(user), max_age=preview.TICKET_MINUTES * 60, httponly=True,
                 secure=is_https(request), samesite="strict", path="/")
    return r


@router.get("/api/ide/bridge.js", include_in_schema=False)
def ide_bridge():
    """The small script VS Code's start page loads (ide.inject_defaults): it tells the lab page, by message, what VS Code
    shows, where a line is and that the learner is typing, since the page may not look inside the frame itself."""
    return FileResponse(ide.BRIDGE_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@router.get("/ide-fonts/{name}", include_in_schema=False)
def ide_font(name: str):
    """JetBrains Mono for VS Code's editor and terminal. A fixed list of files, nothing else."""
    path = get_settings().IDE_DIR / "fonts" / name
    if name not in ide.FONT_FILES or not path.is_file():
        raise HTTPException(404, "No such font")
    return FileResponse(path, media_type="font/woff2", headers={"Cache-Control": "public, max-age=604800"})


@router.api_route("/ide/{lab_id}", methods=_METHODS, include_in_schema=False)
@router.api_route("/ide/{lab_id}/{path:path}", methods=_METHODS, include_in_schema=False)
async def ide_http(request: Request, lab_id: str, path: str = ""):
    if not ide.available():
        raise HTTPException(404, "VS Code is not set up on this server")
    if not ide.for_lab(get_lab(lab_id)):
        raise HTTPException(404, "This lab has no VS Code; it uses the Lite editor")
    if request.method == "GET" and (f := ide.static_file(path)) is not None:
        return FileResponse(f, headers={"Cache-Control": "public, max-age=31536000"})  # VS Code's own files: no pass needed
    return await preview.proxy_http(request, lab_id, ide.PORT, path, full_path=True)


@router.websocket("/ide/{lab_id}/{path:path}")
async def ide_ws(ws: WebSocket, lab_id: str, path: str = ""):
    await preview.proxy_ws(ws, lab_id, ide.PORT, path, full_path=True)

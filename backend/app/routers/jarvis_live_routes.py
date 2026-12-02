"""Jarvis live (specs/jarvis.md): the conversation WebSocket and the learner's own settings, memory, usage and history.

Every route here acts on the signed-in learner only; another learner's rows answer exactly like missing ones.
"""
import hashlib
import hmac
from typing import Literal
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlmodel import Session, col, func, select

from .. import jarvis, shared
from ..limits import client_ip
from ..auth import _bearer, get_current_user
from ..config import get_settings
from ..db import get_session
from ..jarvis_live import memory, usage
from ..jarvis_live.context import learner_zone
from ..jarvis_live.session import TICKET_SECONDS, LiveSession, Providers, get_providers, make_ticket
from ..models import JarvisMemory, JarvisPreference, JarvisTurn, User, utcnow

router = APIRouter(prefix="/api/jarvis/live", tags=["jarvis-live"])

TICKETS_PER_MINUTE = 20  # reconnects included; more than this is a loop or abuse


class Availability(BaseModel):
    available: bool
    reason: str = ""
    voice: bool  # Fish Audio is configured; without it Jarvis can only answer in text


def availability(session: Session, user: User) -> Availability:
    s = get_settings()
    voice = bool(s.FISH_API_KEY and s.FISH_VOICE_ID)
    if not s.JARVIS_ENABLED or not s.OPENAI_API_KEY:
        return Availability(available=False, reason="Jarvis is resting at the moment.", voice=voice)
    now = utcnow()
    if jarvis.spent_usd(session, jarvis._month_start(now)) >= jarvis.setting(session, "jarvis_monthly_usd") or \
            jarvis.spent_usd(session, jarvis._day_start(now)) >= jarvis.setting(session, "jarvis_daily_usd"):
        return Availability(available=False, reason="Jarvis has talked a lot today and is off duty until tomorrow.", voice=voice)
    if not jarvis.is_pro(user):
        return Availability(available=False, reason="Talking with Jarvis is part of Pro.", voice=voice)
    return Availability(available=True, voice=voice)


class TicketOut(BaseModel):
    ticket: str
    path: str = "/api/jarvis/live/ws"
    expires_in: int


@router.post("/ticket", response_model=TicketOut)
def ticket(creds: HTTPAuthorizationCredentials | None = Depends(_bearer), user: User = Depends(get_current_user),
           session: Session = Depends(get_session)) -> TicketOut:
    """A one-minute, single-use pass for the WebSocket (browsers cannot set headers on a WebSocket, and a long-lived
    token must never sit in a URL or a first message that might be logged)."""
    key = f"jarvis-ticket-rate:{user.id}"
    if shared.recent(key, 60) >= TICKETS_PER_MINUTE:
        raise HTTPException(429, "Too many reconnects; wait a minute")
    shared.hit(key, 60)
    a = availability(session, user)
    if not a.available:
        raise HTTPException(403, a.reason)
    return TicketOut(ticket=make_ticket(user, usage.login_key(creds.credentials)), expires_in=TICKET_SECONDS)


# ---------------------------------------------------------------- visitors (owner, 1 December)


class GuestStatus(BaseModel):
    available: bool
    reason: str = ""
    voice_limit_seconds: float


def _guest_name(ip: str) -> str:
    """One guest identity per address a day; the address itself is never stored (a keyed hash of it and the date)."""
    day = utcnow().strftime("%Y-%m-%d")
    digest = hmac.new(get_settings().JWT_SECRET.encode(), f"{ip}|{day}".encode(), hashlib.sha256).hexdigest()[:20]
    return f"{usage.GUEST_PREFIX}{digest}"


def _guest_check(session: Session, ip: str) -> tuple[GuestStatus, User | None]:
    limit = usage.voice_limit_seconds(session, User(username=usage.GUEST_PREFIX, password_hash="!"))
    if not get_settings().OPENAI_API_KEY:
        return GuestStatus(available=False, reason="Jarvis is not set up on this server.", voice_limit_seconds=limit), None
    if jarvis.spent_usd(session, jarvis._day_start(utcnow())) >= jarvis.setting(session, "jarvis_daily_usd"):
        return GuestStatus(available=False, reason="Jarvis has talked a lot today. Try again tomorrow.", voice_limit_seconds=limit), None
    guest = session.exec(select(User).where(User.username == _guest_name(ip))).first()
    if guest is None:
        started = session.exec(select(func.count()).select_from(User).where(col(User.username).startswith(usage.GUEST_PREFIX),
                                                                              col(User.created_at) >= jarvis._day_start(utcnow()))).one()
        if started >= jarvis.setting(session, "jarvis_guests_per_day"):
            return GuestStatus(available=False, reason="Jarvis has met many visitors today. Sign up to talk with him in the labs.",
                               voice_limit_seconds=limit), None
    elif usage.today(session, guest).voice_left <= 0:
        return GuestStatus(available=False, reason="That was your two minutes with Jarvis today. Sign up to keep talking.",
                           voice_limit_seconds=limit), guest
    return GuestStatus(available=True, voice_limit_seconds=limit), guest


@router.get("/guest", response_model=GuestStatus)
def guest_status(request: Request, session: Session = Depends(get_session)) -> GuestStatus:
    """Whether a visitor with no account may talk with Jarvis now (the home page's two minutes)."""
    return _guest_check(session, client_ip(request))[0]


@router.post("/guest-ticket", response_model=TicketOut)
def guest_ticket(request: Request, session: Session = Depends(get_session)) -> TicketOut:
    """A single-use pass for a visitor: two minutes a day per address, at most JARVIS_GUESTS_PER_DAY visitors a day."""
    ip = client_ip(request)
    key = f"jarvis-guest-rate:{ip}"
    if shared.recent(key, 60) >= TICKETS_PER_MINUTE:
        raise HTTPException(429, "Too many tries; wait a minute")
    shared.hit(key, 60)
    st, guest = _guest_check(session, ip)
    if not st.available:
        raise HTTPException(403, st.reason)
    if guest is None:
        guest = User(username=_guest_name(ip), password_hash="!", jarvis_mode="tap")
        session.add(guest)
        session.commit()
        session.refresh(guest)
        pref = usage.preference(session, guest.id)
        pref.memory, pref.screen, pref.proactive = False, False, False
        session.add(pref)
        session.commit()
    return TicketOut(ticket=make_ticket(guest, f"guest-{guest.id}"), expires_in=TICKET_SECONDS)


@router.websocket("/ws")
async def live(ws: WebSocket, providers: Providers = Depends(get_providers)) -> None:
    await LiveSession(ws=ws, providers=providers).run()


# ---------------------------------------------------------------- status and usage


class UsageOut(BaseModel):
    voice_seconds: float
    voice_limit_seconds: float
    initiations: int
    initiation_limit: int
    resets_at: datetime  # the learner's next midnight (IST unless they chose a zone), UTC


class StatusOut(BaseModel):
    availability: Availability
    usage: UsageOut
    preferences: "PreferencesOut"


def _usage(session: Session, user: User) -> UsageOut:
    t = usage.today(session, user)
    return UsageOut(voice_seconds=round(t.voice_seconds, 1), voice_limit_seconds=t.voice_limit_seconds,
                    initiations=t.initiations, initiation_limit=t.initiation_limit,
                    resets_at=usage.end_of_today(session, user))


@router.get("/usage", response_model=UsageOut)
def get_usage(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> UsageOut:
    return _usage(session, user)


# ---------------------------------------------------------------- preferences


class PreferencesOut(BaseModel):
    address: str | None
    timezone: str | None
    proactive: bool
    memory: bool
    screen: bool
    chattiness: str
    address_asked: bool = False  # the one-time "Sir or Ma'am?" was answered or dismissed (or "Call me" was set)


class PreferencesIn(BaseModel):
    address: str | None = Field(None, max_length=40)
    timezone: str | None = Field(None, max_length=64)
    proactive: bool | None = None
    memory: bool | None = None
    screen: bool | None = None
    chattiness: Literal["quiet", "normal", "leading"] | None = None
    clear_address: bool = False
    clear_timezone: bool = False
    address_asked: bool = False  # "Not now" on the one-time question: never ask again, keep the default


def _prefs_out(p: JarvisPreference) -> PreferencesOut:
    return PreferencesOut(address=p.address, timezone=p.timezone, proactive=p.proactive, memory=p.memory, screen=p.screen,
                          chattiness=p.chattiness, address_asked=p.address_asked_at is not None)


@router.get("/status", response_model=StatusOut)
def status(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> StatusOut:
    return StatusOut(availability=availability(session, user), usage=_usage(session, user),
                     preferences=_prefs_out(usage.preference(session, user.id)))


@router.get("/preferences", response_model=PreferencesOut)
def get_preferences(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> PreferencesOut:
    return _prefs_out(usage.preference(session, user.id))


@router.put("/preferences", response_model=PreferencesOut)
def put_preferences(body: PreferencesIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> PreferencesOut:
    p = usage.preference(session, user.id)
    if body.address is not None:
        address = " ".join(body.address.split())
        if any(ch in address for ch in "<>{}\n"):
            raise HTTPException(422, "Use letters, spaces and simple punctuation")
        p.address = address or None
    if body.clear_address:
        p.address = None
    if (body.address is not None or body.clear_address or body.address_asked) and p.address_asked_at is None:
        p.address_asked_at = utcnow()  # any answer about how to address them: the one-time question is never asked again
    if body.timezone is not None:
        if learner_zone(None, body.timezone).key != body.timezone:
            raise HTTPException(422, "Unknown time zone")
        p.timezone = body.timezone
    if body.clear_timezone:
        p.timezone = None
    if body.proactive is not None:
        p.proactive = body.proactive
    if body.memory is not None:
        p.memory = body.memory
    if body.screen is not None:
        p.screen = body.screen
    if body.chattiness is not None:
        p.chattiness = body.chattiness
    p.updated_at = utcnow()
    session.add(p)
    session.commit()
    session.refresh(p)
    return _prefs_out(p)


# ---------------------------------------------------------------- memory


class MemoryOut(BaseModel):
    id: int
    kind: str
    text: str
    updated_at: datetime


class MemoryIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=memory.MAX_TEXT)


class Deleted(BaseModel):
    deleted: int


def _mem_out(m: JarvisMemory) -> MemoryOut:
    return MemoryOut(id=m.id, kind=m.kind, text=m.text, updated_at=m.updated_at)


@router.get("/memory", response_model=list[MemoryOut])
def list_memory(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> list[MemoryOut]:
    return [_mem_out(m) for m in memory.list_for(session, user)]


@router.put("/memory/{memory_id}", response_model=MemoryOut)
def edit_memory(memory_id: int, body: MemoryIn, user: User = Depends(get_current_user),
                session: Session = Depends(get_session)) -> MemoryOut:
    row = memory.edit(session, user, memory_id, body.text)
    if row is None:
        raise HTTPException(404, "No such memory")
    return _mem_out(row)


@router.delete("/memory/{memory_id}", response_model=Deleted)
def delete_memory(memory_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> Deleted:
    if not memory.delete(session, user, memory_id):
        raise HTTPException(404, "No such memory")
    return Deleted(deleted=1)


@router.delete("/memory", response_model=Deleted)
def delete_all_memory(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> Deleted:
    return Deleted(deleted=memory.delete_all(session, user))


# ---------------------------------------------------------------- history


class TurnOut(BaseModel):
    role: str
    text: str
    interrupted: bool
    created_at: datetime


@router.get("/history", response_model=list[TurnOut])
def history(limit: int = 50, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> list[TurnOut]:
    rows = session.exec(select(JarvisTurn).where(JarvisTurn.user_id == user.id)
                        .order_by(col(JarvisTurn.created_at).desc(), col(JarvisTurn.id).desc()).limit(max(1, min(limit, 200)))).all()
    return [TurnOut(role=r.role, text=r.text, interrupted=r.interrupted, created_at=r.created_at) for r in reversed(rows)]


@router.delete("/history", response_model=Deleted)
def delete_history(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> Deleted:
    """Clears the words of past conversations. The seconds stay counted (as empty rows), so clearing history never
    gives back today's voice minutes."""
    rows = session.exec(select(JarvisTurn).where(JarvisTurn.user_id == user.id, JarvisTurn.text != "")).all()
    for r in rows:
        r.text = ""
        session.add(r)
    session.commit()
    return Deleted(deleted=len(rows))


StatusOut.model_rebuild()

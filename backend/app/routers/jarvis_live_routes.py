"""Jarvis live (specs/jarvis.md): the conversation WebSocket and the learner's own settings, memory, usage and history.

Every route here acts on the signed-in learner only; another learner's rows answer exactly like missing ones.
"""
from typing import Literal
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, WebSocket
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from .. import jarvis, shared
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


class PreferencesIn(BaseModel):
    address: str | None = Field(None, max_length=40)
    timezone: str | None = Field(None, max_length=64)
    proactive: bool | None = None
    memory: bool | None = None
    screen: bool | None = None
    chattiness: Literal["quiet", "normal", "leading"] | None = None
    clear_address: bool = False
    clear_timezone: bool = False


def _prefs_out(p: JarvisPreference) -> PreferencesOut:
    return PreferencesOut(address=p.address, timezone=p.timezone, proactive=p.proactive, memory=p.memory, screen=p.screen,
                          chattiness=p.chattiness)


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

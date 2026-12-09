"""Hackathons (owner, 9 December; app/hackathons.py). The list and each event's page are public; joining needs an
account; making an event is for admins."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from .. import hackathons
from ..auth import get_current_user, optional_user
from ..db import get_session
from ..labs import get_lab
from ..models import Hackathon, HackathonEntry, HackathonTeam, User
from .admin_routes import require_admin

router = APIRouter(prefix="/api/hackathons", tags=["hackathons"])


class Problem(BaseModel):
    chapter_id: str
    title: str
    tasks: int
    link: str | None  # only while live, for an entrant


class EventOut(BaseModel):
    slug: str
    title: str
    description: str
    state: str
    starts_at: datetime
    ends_at: datetime
    team_max: int
    entrants: int
    problems: list[Problem]
    joined: bool
    team_name: str | None = None
    team_code: str | None = None
    standings: list[hackathons.Row] = []


def _event(session: Session, h: Hackathon, viewer: User | None, full: bool, settle: bool = True) -> EventOut:
    if settle and hackathons.state(h) == "ended":
        hackathons.settle(session, h)
    e = hackathons.entry(session, h, viewer.id) if viewer else None
    team = session.get(HackathonTeam, e.team_id) if e and e.team_id else None
    lab = get_lab(h.lab_id)
    live = hackathons.state(h) == "live"
    problems = [Problem(chapter_id=c, title=lab.chapter(c).title, tasks=len(lab.chapter(c).tasks),
                        link=f"/labs/{h.lab_id}?chapter={c}" if (live and e) else None) for c in hackathons.chapters(h)]
    if hackathons.state(h) == "upcoming":
        problems = [p.model_copy(update={"title": f"Problem {i}"}) for i, p in enumerate(problems, 1)]  # hidden until the start
    entrants = len(session.exec(select(HackathonEntry.id).where(HackathonEntry.hackathon_id == h.id)).all())
    return EventOut(slug=h.slug, title=h.title, description=h.description, state=hackathons.state(h), starts_at=h.starts_at,
                    ends_at=h.ends_at, team_max=h.team_max, entrants=entrants, problems=problems, joined=e is not None,
                    team_name=team.name if team else None, team_code=team.code if team else None,
                    standings=hackathons.standings(session, h, viewer.id if viewer else None) if full else [])


@router.get("", response_model=list[EventOut])
def events(viewer: User | None = Depends(optional_user), session: Session = Depends(get_session)) -> list[EventOut]:
    rows = session.exec(select(Hackathon).order_by(Hackathon.starts_at.desc())).all()
    return [_event(session, h, viewer, full=False) for h in rows]


@router.get("/badges/me", response_model=list[hackathons.Badge])
def my_badges(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> list[hackathons.Badge]:
    return hackathons.badges(session, user.id)


@router.get("/{slug}", response_model=EventOut)
def event(slug: str, viewer: User | None = Depends(optional_user), session: Session = Depends(get_session)) -> EventOut:
    return _event(session, hackathons.get(session, slug), viewer, full=True)


class JoinIn(BaseModel):
    team_name: str | None = None
    team_code: str | None = None


@router.post("/{slug}/join", response_model=EventOut)
def join(slug: str, body: JoinIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> EventOut:
    h = hackathons.get(session, slug)
    hackathons.join(session, h, user, body.team_name, body.team_code)
    return _event(session, h, user, full=True)


class CreateIn(BaseModel):
    slug: str
    title: str
    description: str = ""
    lab_id: str
    chapters: list[str]
    starts_at: datetime
    ends_at: datetime
    team_max: int = 3


@router.post("", response_model=EventOut, dependencies=[Depends(require_admin)])
def create(body: CreateIn, admin: User = Depends(get_current_user), session: Session = Depends(get_session)) -> EventOut:
    h = hackathons.create(session, admin, body.slug, body.title, body.lab_id, body.chapters, body.starts_at, body.ends_at,
                          body.description, body.team_max)
    return _event(session, h, admin, full=True, settle=False)  # never settle in the reply that makes it

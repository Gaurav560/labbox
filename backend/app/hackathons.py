"""Hackathons (owner, 9 December 2026): timed events, auto-checked on real machines, free to every account, XP and a
badge at the end.

- An admin makes an event (`scripts/labbox hackathon create ...` or Admin): a title, a start and an end, and problems:
  chapters of a lab (the hidden challenges lab or any other), each with its tasks and hidden checks.
- Anyone signed in joins before or during the event, solo or in a team of up to team_max (3) with a team code. Joining
  opens the problems for them while the event runs, whatever their plan (billing.chapter_access asks here).
- Scoring comes from the check history (check_run), not from task progress: a task counts when its first passing check
  falls inside the event's window, so someone who solved the same problem before the event starts level. Each task is
  POINTS points; ties go to the smaller total time (minutes from the start to each first pass). A team scores the union
  of its members' solves, each at its earliest time.
- When the event ends, the first request that sees it (or the worker) settles it once: XP for every entrant who solved
  something (JOIN_XP), and PLACE_XP for the top three (each member of a top team). The places are the badges.
"""
import json
import re
import secrets
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import BaseModel
from sqlmodel import Session, col, select

from . import engagement, leaderboard
from .labs import LabConfig, get_lab
from .models import CheckRun, Hackathon, HackathonEntry, HackathonTeam, User, utcnow

POINTS = 100
JOIN_XP = 20
PLACE_XP = {1: 300, 2: 200, 3: 100}
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,40}$")


def _naive(at: datetime) -> datetime:
    return at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at


def state(h: Hackathon, now: datetime | None = None) -> str:
    now = _naive(now or utcnow())
    return "upcoming" if now < h.starts_at else "live" if now < h.ends_at else "ended"


def chapters(h: Hackathon) -> list[str]:
    return list(json.loads(h.chapters_json))


def create(session: Session, admin: User, slug: str, title: str, lab_id: str, chapter_ids: list[str], starts_at: datetime,
           ends_at: datetime, description: str = "", team_max: int = 3) -> Hackathon:
    if not SLUG_RE.match(slug):
        raise HTTPException(400, "The slug is 3 to 41 lowercase letters, digits or dashes.")
    if session.exec(select(Hackathon).where(Hackathon.slug == slug)).first():
        raise HTTPException(409, "That slug is taken.")
    lab = get_lab(lab_id)
    for c in chapter_ids:
        lab.chapter(c)  # 404 for an unknown chapter
    if not chapter_ids:
        raise HTTPException(400, "Pick at least one problem.")
    starts_at, ends_at = _naive(starts_at), _naive(ends_at)
    if ends_at <= starts_at:
        raise HTTPException(400, "The event must end after it starts.")
    h = Hackathon(slug=slug, title=title.strip()[:120], description=description.strip()[:2000], lab_id=lab_id,
                  chapters_json=json.dumps(chapter_ids), starts_at=starts_at, ends_at=ends_at, team_max=max(1, min(team_max, 5)),
                  created_by=admin.id)
    session.add(h)
    session.commit()
    session.refresh(h)
    return h


def get(session: Session, slug: str) -> Hackathon:
    h = session.exec(select(Hackathon).where(Hackathon.slug == slug)).first()
    if h is None:
        raise HTTPException(404, "No such hackathon")
    return h


def entry(session: Session, h: Hackathon, user_id: int) -> HackathonEntry | None:
    return session.exec(select(HackathonEntry).where(HackathonEntry.hackathon_id == h.id, HackathonEntry.user_id == user_id)).first()


def join(session: Session, h: Hackathon, user: User, team_name: str | None = None, team_code: str | None = None) -> HackathonEntry:
    if state(h) == "ended":
        raise HTTPException(409, "This hackathon has ended.")
    e = entry(session, h, user.id) or HackathonEntry(hackathon_id=h.id, user_id=user.id)
    if team_code:
        team = session.exec(select(HackathonTeam).where(HackathonTeam.code == team_code.strip().upper(),
                                                        HackathonTeam.hackathon_id == h.id)).first()
        if team is None:
            raise HTTPException(404, "No team with that code in this hackathon.")
        size = len(session.exec(select(HackathonEntry.id).where(HackathonEntry.team_id == team.id, HackathonEntry.user_id != user.id)).all())
        if size >= h.team_max:
            raise HTTPException(409, f"That team is full ({h.team_max} people).")
        e.team_id = team.id
    elif team_name:
        team = HackathonTeam(hackathon_id=h.id, name=team_name.strip()[:40] or "Team", code=secrets.token_hex(3).upper())
        session.add(team)
        session.commit()
        session.refresh(team)
        e.team_id = team.id
    session.add(e)
    session.commit()
    session.refresh(e)
    return e


def opens(session: Session, user: User, lab: LabConfig, chapter_id: str) -> bool:
    """True when the learner entered a live hackathon whose problems include this chapter (billing asks here)."""
    now = utcnow()
    rows = session.exec(select(Hackathon).join(HackathonEntry, HackathonEntry.hackathon_id == Hackathon.id)
                        .where(HackathonEntry.user_id == user.id, Hackathon.lab_id == lab.id,
                               Hackathon.starts_at <= now, Hackathon.ends_at > now)).all()
    return any(chapter_id in chapters(h) for h in rows)


# ---------- standings

class Solve(BaseModel):
    task: str
    minutes: float


class Row(BaseModel):
    rank: int
    name: str  # a team's name, or the learner's board name
    team: bool
    members: int
    points: int
    minutes: int
    solved: list[str]
    me: bool = False


def _first_passes(session: Session, h: Hackathon, user_ids: list[int], tasks: set[str]) -> dict[int, dict[str, datetime]]:
    out: dict[int, dict[str, datetime]] = {u: {} for u in user_ids}
    if not user_ids:
        return out
    runs = session.exec(select(CheckRun).where(col(CheckRun.user_id).in_(user_ids), CheckRun.lab_id == h.lab_id,
                                               col(CheckRun.chapter_id).in_(chapters(h)), CheckRun.created_at >= h.starts_at,
                                               CheckRun.created_at < h.ends_at).order_by(CheckRun.created_at)).all()
    for run in runs:
        for r in json.loads(run.results_json or "[]"):
            t = r.get("task")
            if r.get("passed") and t in tasks and t not in out[run.user_id]:
                out[run.user_id][t] = run.created_at
    return out


def _ranked(session: Session, h: Hackathon) -> list[tuple[Row, list[int]]]:
    """Every entrant or team, ranked: (row, its members' user ids)."""
    lab = get_lab(h.lab_id)
    tasks = {t.id for c in chapters(h) for t in lab.chapter(c).tasks}
    entries = session.exec(select(HackathonEntry).where(HackathonEntry.hackathon_id == h.id)).all()
    passes = _first_passes(session, h, [e.user_id for e in entries], tasks)
    names = leaderboard._names(session, [e.user_id for e in entries])
    teams = {t.id: t for t in session.exec(select(HackathonTeam).where(HackathonTeam.hackathon_id == h.id)).all()}
    groups: dict[str, dict] = {}
    for e in entries:
        key = f"t{e.team_id}" if e.team_id else f"u{e.user_id}"
        g = groups.setdefault(key, {"team": e.team_id, "users": [], "best": {}})
        g["users"].append(e.user_id)
        for t, at in passes[e.user_id].items():
            if t not in g["best"] or at < g["best"][t]:
                g["best"][t] = at
    out = []
    for g in groups.values():
        minutes = sum((at - h.starts_at).total_seconds() / 60 for at in g["best"].values())
        name = teams[g["team"]].name if g["team"] else names.get(g["users"][0], leaderboard.HIDDEN_NAME)
        out.append((Row(rank=0, name=name, team=g["team"] is not None, members=len(g["users"]), points=POINTS * len(g["best"]),
                        minutes=round(minutes), solved=sorted(g["best"])), g["users"]))
    out.sort(key=lambda x: (-x[0].points, x[0].minutes, x[0].name))
    for i, (row, _) in enumerate(out, 1):
        row.rank = i
    return out


def standings(session: Session, h: Hackathon, viewer: int | None = None) -> list[Row]:
    rows = []
    for row, users in _ranked(session, h):
        row.me = viewer in users
        rows.append(row)
    return rows


def settle(session: Session, h: Hackathon) -> bool:
    """Pay the XP once the event has ended (idempotent: each award has its own ref)."""
    if state(h) != "ended" or h.settled_at is not None:
        return False
    for row, users in _ranked(session, h):
        for uid in users:
            if row.points:
                engagement.award(session, uid, "hackathon", JOIN_XP, f"hackathon:{h.id}:joined", label=f"{h.title}: took part")
            if row.points and row.rank in PLACE_XP:
                engagement.award(session, uid, "hackathon", PLACE_XP[row.rank], f"hackathon:{h.id}:place",
                                 label=f"{h.title}: place {row.rank}")
    h.settled_at = utcnow()
    session.add(h)
    session.commit()
    return True


def _team_name(session: Session, team_id: int) -> str:
    t = session.get(HackathonTeam, team_id)
    return t.name if t else ""


class Badge(BaseModel):
    slug: str
    title: str
    place: int | None  # 1, 2 or 3; None: took part
    ended: datetime


def badges(session: Session, user_id: int) -> list[Badge]:
    """A badge per settled hackathon the learner scored in: their place, or 'took part'."""
    from .models import XpEvent

    out = []
    for ev in session.exec(select(XpEvent).where(XpEvent.user_id == user_id, XpEvent.kind == "hackathon")).all():
        m = re.match(r"^hackathon:(\d+):(joined|place)$", ev.ref)
        if not m:
            continue
        h = session.get(Hackathon, int(m.group(1)))
        if h is None:
            continue
        place = next((p for p, xp in PLACE_XP.items() if xp == ev.amount), None) if m.group(2) == "place" else None
        prev = next((b for b in out if b.slug == h.slug), None)
        if prev is None:
            out.append(Badge(slug=h.slug, title=h.title, place=place, ended=h.ends_at))
        elif place:
            prev.place = place
    return sorted(out, key=lambda b: b.ended, reverse=True)

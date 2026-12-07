"""Teams and the tracks board (owner, 6 December; leaderboard release 3).

Teams: any group (a class, an office team, friends, a study group) that learners make and join with an 8-character
code; one team per learner. A team is on the board once it has at least MIN_ACTIVE members with XP in the period; its
score is the average XP of its top TOP_MEMBERS members in the period, so a team of 3 friends can beat a team of 40.

Tracks: every learner with XP this week belongs to the track (AI, languages, frameworks, databases, DevOps, system
design) of the lab they earned the most XP in this week; a track's score is the average XP of its learners, so even a
learner on their own is on a side from day one.
"""
import re
import secrets

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from . import leaderboard, shared
from .leaderboard import Period
from .models import Team, TeamMember, User, XpEvent, utcnow

MIN_ACTIVE = 3
TOP_MEMBERS = 5
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
NAME = re.compile(r"^[\w .,&()'+-]{3,40}$", re.UNICODE)
TEAMS_PER_DAY = 2  # teams one learner may create in a day


class TeamMemberOut(BaseModel):
    name: str
    me: bool
    xp_week: int


class MyTeam(BaseModel):
    id: int
    name: str
    code: str
    members: list[TeamMemberOut]
    mine: bool  # the learner made it


def _new_code(session: Session) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
        if session.exec(select(Team.id).where(Team.code == code)).first() is None:
            return code


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not NAME.match(name):
        raise HTTPException(422, "A team name has 3 to 40 letters, digits, spaces or . , & ( ) ' + -")
    return name


def create(session: Session, user: User, name: str) -> MyTeam:
    assert user.id is not None
    if session.get(TeamMember, user.id) is not None:
        raise HTTPException(409, "You are in a team already. Leave it first.")
    key = f"team-create:{user.id}"
    if shared.recent(key, 86400) >= TEAMS_PER_DAY:
        raise HTTPException(429, "You made two teams today. Try again tomorrow.")
    team = Team(name=clean_name(name), code=_new_code(session), created_by=user.id)
    session.add(team)
    session.commit()
    session.refresh(team)
    session.add(TeamMember(user_id=user.id, team_id=team.id))
    session.commit()
    shared.hit(key, 86400)
    leaderboard.clear_cache()
    return my_team(session, user.id)  # type: ignore[return-value]


def join(session: Session, user: User, code: str) -> MyTeam:
    assert user.id is not None
    team = session.exec(select(Team).where(Team.code == code.strip().upper())).first()
    if team is None:
        raise HTTPException(404, "No team has that code. Check it with whoever shared it.")
    current = session.get(TeamMember, user.id)
    if current is not None:
        if current.team_id == team.id:
            return my_team(session, user.id)  # type: ignore[return-value]
        raise HTTPException(409, "You are in another team. Leave it first.")
    session.add(TeamMember(user_id=user.id, team_id=team.id))
    session.commit()
    leaderboard.clear_cache()
    return my_team(session, user.id)  # type: ignore[return-value]


def leave(session: Session, user: User) -> None:
    assert user.id is not None
    m = session.get(TeamMember, user.id)
    if m is not None:
        session.delete(m)
        session.commit()
        leaderboard.clear_cache()


def _period_xp(session: Session, ids: list[int], period: Period) -> dict[int, int]:
    if not ids:
        return {}
    starts = leaderboard.period_start(period)
    q = select(XpEvent.user_id, func.sum(XpEvent.amount)).where(col(XpEvent.user_id).in_(ids))
    if starts:
        q = q.where(XpEvent.day >= starts)
    return {uid: int(x) for uid, x in session.exec(q.group_by(XpEvent.user_id)).all()}


def my_team(session: Session, user_id: int) -> MyTeam | None:
    m = session.get(TeamMember, user_id)
    if m is None:
        return None
    team = session.get(Team, m.team_id)
    assert team is not None and team.id is not None
    ids = list(session.exec(select(TeamMember.user_id).where(TeamMember.team_id == team.id)).all())
    xp = _period_xp(session, ids, "week")
    names = leaderboard._names(session, ids)
    members = sorted((TeamMemberOut(name=names.get(uid, leaderboard.HIDDEN_NAME), me=uid == user_id, xp_week=xp.get(uid, 0))
                      for uid in ids), key=lambda r: -r.xp_week)
    return MyTeam(id=team.id, name=team.name, code=team.code, members=members, mine=team.created_by == user_id)


class GroupRow(BaseModel):
    rank: int
    name: str  # a team's name, or a track's id (ai, languages, ...)
    score: int  # average XP
    active: int  # members (or learners) with XP in the period
    mine: bool = False


def teams_board(session: Session, period: Period, viewer: int | None = None) -> list[GroupRow]:
    def build():
        out = leaderboard.excluded(session)
        members: dict[int, list[int]] = {}
        for uid, tid in session.exec(select(TeamMember.user_id, TeamMember.team_id)).all():
            if uid not in out:
                members.setdefault(tid, []).append(uid)
        xp = _period_xp(session, [u for us in members.values() for u in us], period)
        rows = []
        for tid, uids in members.items():
            active = sorted((xp[u] for u in uids if xp.get(u, 0) > 0), reverse=True)
            if len(active) >= MIN_ACTIVE:
                top = active[:TOP_MEMBERS]
                rows.append((tid, round(sum(top) / len(top)), len(active)))
        rows.sort(key=lambda r: -r[1])
        names = dict(session.exec(select(Team.id, Team.name).where(col(Team.id).in_([r[0] for r in rows] or [0]))).all())
        return [(tid, GroupRow(rank=i + 1, name=names[tid], score=score, active=n)) for i, (tid, score, n) in enumerate(rows)]

    rows = leaderboard._cached(("teams", period, leaderboard.period_start(period)), build)
    mine = session.get(TeamMember, viewer) if viewer else None
    return [r.model_copy(update={"mine": bool(mine and mine.team_id == tid)}) for tid, r in rows]


def tracks_board(session: Session) -> list[GroupRow]:
    """This week: each learner counts for the track they earned most XP in; a track's score is its learners' average."""
    from .labs import _registry

    def build():
        out = leaderboard.excluded(session)
        starts = leaderboard.period_start("week")
        q = (select(XpEvent.user_id, XpEvent.lab_id, func.sum(XpEvent.amount))
             .where(XpEvent.day >= starts, col(XpEvent.lab_id).is_not(None)).group_by(XpEvent.user_id, XpEvent.lab_id))
        per_user: dict[int, dict[str, int]] = {}
        for uid, lab_id, amount in session.exec(q).all():
            lab = _registry.get(lab_id)
            if uid in out or lab is None:
                continue
            t = per_user.setdefault(uid, {})
            t[lab.track] = t.get(lab.track, 0) + int(amount)
        totals: dict[str, list[int]] = {}
        week_xp = _period_xp(session, list(per_user), "week")
        for uid, by_track in per_user.items():
            track = max(by_track.items(), key=lambda kv: (kv[1], kv[0]))[0]
            totals.setdefault(track, []).append(week_xp.get(uid, 0))
        rows = sorted(((t, round(sum(v) / len(v)), len(v)) for t, v in totals.items()), key=lambda r: -r[1])
        return [GroupRow(rank=i + 1, name=t, score=score, active=n) for i, (t, score, n) in enumerate(rows)]

    return leaderboard._cached(("tracks", leaderboard.period_start("week"), utcnow().date()), build)

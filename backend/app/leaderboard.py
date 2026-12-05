"""The leaderboards (owner, 6 December). Everything comes from the XP ledger (xp_event), where every reward is paid once
per learner, so a board cannot be farmed by re-running checks:

- overall: XP earned this week (Monday to Sunday, India time), this month, or all time; ties go to whoever got there
  first. Shown with tasks passed, the current streak and labs finished.
- accuracy: tasks solved on the first try (no hint used, no failed check while it was the task being worked on) out of
  the tasks solved in the period, for learners with at least MIN_SOLVED.
- course: per lab, the most XP in it this month, and the fastest to finish it.

Names are opt-in (UserProfile.leaderboard_name); everyone else is ranked as "A learner". Admins, Jarvis's guest visitors
and browser-test accounts are left out. Rankings are cached for CACHE_SECONDS per worker.
"""
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import case, func
from sqlmodel import Session, col, select

from .engagement import compute_streak, local_day
from .models import TaskProgress, User, UserIdentity, UserProfile, XpEvent, utcnow

Period = Literal["week", "month", "all"]
BOARD_TZ = ZoneInfo("Asia/Kolkata")  # the board's week and month: India time, for everyone
TOP = 50
MIN_SOLVED = {"week": 5, "month": 10, "all": 20}
CACHE_SECONDS = 30
GUEST_PREFIX = "guest-"  # Jarvis's home page visitors (app/jarvis_live/usage.py)
TEST_NAME = re.compile(r"^[a-z][a-z0-9]*\d{6,}$")  # browser-test accounts (tools/labbox_cli.py TEST_ACCOUNT_RE)
HIDDEN_NAME = "A learner"

_cache: dict[tuple, tuple[float, object]] = {}


class Row(BaseModel):
    rank: int
    name: str
    me: bool = False
    xp: int = 0
    tasks: int = 0
    streak: int = 0
    labs: int = 0
    first_try: int = 0
    solved: int = 0
    accuracy: int = 0  # percent
    hours: float | None = None  # course board: hours from first step to the lab's end


class Board(BaseModel):
    kind: str
    period: str
    starts: date | None
    rows: list[Row]
    me: Row | None = None  # the viewer's own row when it is not among rows
    total: int  # how many learners are ranked
    min_solved: int | None = None


def period_start(period: Period, now: datetime | None = None) -> date | None:
    today = (now or utcnow()).replace(tzinfo=timezone.utc).astimezone(BOARD_TZ).date()
    if period == "week":
        return today - timedelta(days=today.weekday())
    if period == "month":
        return today.replace(day=1)
    return None


def _cached(key: tuple, build):
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    value = build()
    _cache[key] = (time.monotonic(), value)
    return value


def clear_cache() -> None:
    _cache.clear()


def excluded(session: Session) -> set[int]:
    """Admins, guests and test accounts. A name that looks like a test account counts as one only without a Google or
    GitHub sign-in (every real learner on the live site has one)."""
    linked = set(session.exec(select(UserIdentity.user_id)).all())
    out = set()
    for uid, username, is_admin in session.exec(select(User.id, User.username, User.is_admin)).all():
        if is_admin or username.startswith(GUEST_PREFIX) or (TEST_NAME.match(username) and uid not in linked):
            out.add(uid)
    return out


def _names(session: Session, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    users = dict(session.exec(select(User.id, User.username).where(col(User.id).in_(ids))).all())
    shown = {p.user_id: p for p in session.exec(select(UserProfile).where(col(UserProfile.user_id).in_(ids))).all()}
    out = {}
    for uid in ids:
        p = shown.get(uid)
        out[uid] = ((p.display_name or users.get(uid) or HIDDEN_NAME) if p and p.leaderboard_name else HIDDEN_NAME)
    return out


def _streaks(session: Session, ids: list[int], now: datetime) -> dict[int, int]:
    """The current streak of each, worked out now (the profile's copy goes stale when someone stops)."""
    if not ids:
        return {}
    since = now.date() - timedelta(days=400)
    days: dict[int, dict[date, int]] = {}
    q = (select(XpEvent.user_id, XpEvent.day, func.sum(XpEvent.amount))
         .where(col(XpEvent.user_id).in_(ids), XpEvent.day >= since).group_by(XpEvent.user_id, XpEvent.day))
    for uid, day, amount in session.exec(q).all():
        days.setdefault(uid, {})[day] = int(amount)
    zones = dict(session.exec(select(UserProfile.user_id, UserProfile.timezone).where(col(UserProfile.user_id).in_(ids))).all())
    return {uid: compute_streak(days.get(uid, {}), local_day(now, zones.get(uid))).current for uid in ids}


def _with_me(kind: str, period: str, starts, ranking: list[dict], viewer: int | None, decorate, session: Session,
             min_solved: int | None = None) -> Board:
    top = ranking[:TOP]
    mine = next((r for r in ranking if r["uid"] == viewer), None) if viewer else None
    shown_ids = [r["uid"] for r in top] + ([mine["uid"]] if mine and mine not in top else [])
    names = _names(session, shown_ids)
    extra = decorate(shown_ids)

    def row(r: dict) -> Row:
        return Row(**{k: v for k, v in r.items() if k != "uid"}, name=names.get(r["uid"], HIDDEN_NAME),
                   me=r["uid"] == viewer, **extra.get(r["uid"], {}))

    return Board(kind=kind, period=period, starts=starts, rows=[row(r) for r in top],
                 me=row(mine) if mine and mine not in top else None, total=len(ranking), min_solved=min_solved)


def overall(session: Session, period: Period, viewer: int | None = None, now: datetime | None = None) -> Board:
    now = now or utcnow()
    starts = period_start(period, now)

    def build() -> list[dict]:
        out = excluded(session)
        q = select(XpEvent.user_id, func.sum(XpEvent.amount), func.max(XpEvent.created_at),
                   func.sum(case((XpEvent.kind == "task", 1), else_=0)),
                   func.sum(case((XpEvent.kind == "lab", 1), else_=0)))
        if starts:
            q = q.where(XpEvent.day >= starts)
        rows = [r for r in session.exec(q.group_by(XpEvent.user_id)).all() if r[0] not in out and (r[1] or 0) > 0]
        rows.sort(key=lambda r: (-int(r[1]), r[2] or now))
        return [{"uid": r[0], "rank": i + 1, "xp": int(r[1]), "tasks": int(r[3] or 0), "labs": int(r[4] or 0)}
                for i, r in enumerate(rows)]

    ranking = _cached(("overall", period, starts), build)
    return _with_me("overall", period, starts, ranking, viewer,
                    lambda ids: {uid: {"streak": s} for uid, s in _streaks(session, ids, now).items()}, session)


def accuracy(session: Session, period: Period, viewer: int | None = None, now: datetime | None = None) -> Board:
    now = now or utcnow()
    starts = period_start(period, now)
    floor = MIN_SOLVED[period]

    def build() -> list[dict]:
        out = excluded(session)
        q = select(TaskProgress.user_id, TaskProgress.hints_used, TaskProgress.failed_checks).where(
            col(TaskProgress.first_passed_at).is_not(None))
        if starts:
            # first_passed_at is UTC; the period starts at midnight India time
            begin = datetime.combine(starts, datetime.min.time(), BOARD_TZ).astimezone(timezone.utc).replace(tzinfo=None)
            q = q.where(TaskProgress.first_passed_at >= begin)
        tally: dict[int, list[int]] = {}
        for uid, hints, fails in session.exec(q).all():
            if uid in out:
                continue
            t = tally.setdefault(uid, [0, 0])
            t[1] += 1
            if not hints and not fails:
                t[0] += 1
        rows = [(uid, ft, n) for uid, (ft, n) in tally.items() if n >= floor]
        rows.sort(key=lambda r: (-(r[1] / r[2]), -r[1]))
        return [{"uid": uid, "rank": i + 1, "first_try": ft, "solved": n, "accuracy": round(100 * ft / n)}
                for i, (uid, ft, n) in enumerate(rows)]

    ranking = _cached(("accuracy", period, starts), build)
    return _with_me("accuracy", period, starts, ranking, viewer, lambda ids: {}, session, min_solved=floor)


class CourseBoards(BaseModel):
    lab_id: str
    month: Board  # the most XP in this lab this month
    fastest: Board  # the fastest to finish it (all time)


def course(session: Session, lab_id: str, viewer: int | None = None, now: datetime | None = None) -> CourseBoards:
    now = now or utcnow()
    starts = period_start("month", now)

    def build_month() -> list[dict]:
        out = excluded(session)
        q = (select(XpEvent.user_id, func.sum(XpEvent.amount), func.max(XpEvent.created_at))
             .where(XpEvent.lab_id == lab_id, XpEvent.day >= starts).group_by(XpEvent.user_id))
        rows = [r for r in session.exec(q).all() if r[0] not in out and (r[1] or 0) > 0]
        rows.sort(key=lambda r: (-int(r[1]), r[2] or now))
        return [{"uid": r[0], "rank": i + 1, "xp": int(r[1])} for i, r in enumerate(rows)]

    def build_fastest() -> list[dict]:
        out = excluded(session)
        done = dict(session.exec(select(XpEvent.user_id, XpEvent.created_at)
                                 .where(XpEvent.lab_id == lab_id, XpEvent.kind == "lab")).all())
        if not done:
            return []
        began = dict(session.exec(select(XpEvent.user_id, func.min(XpEvent.created_at))
                                  .where(XpEvent.lab_id == lab_id, col(XpEvent.user_id).in_(list(done)))
                                  .group_by(XpEvent.user_id)).all())
        rows = [(uid, (end - began.get(uid, end)).total_seconds() / 3600) for uid, end in done.items() if uid not in out]
        rows.sort(key=lambda r: r[1])
        return [{"uid": uid, "rank": i + 1, "hours": round(h, 1)} for i, (uid, h) in enumerate(rows)]

    month = _cached(("course-month", lab_id, starts), build_month)
    fastest = _cached(("course-fastest", lab_id), build_fastest)
    return CourseBoards(lab_id=lab_id,
                        month=_with_me("course-month", "month", starts, month, viewer, lambda ids: {}, session),
                        fastest=_with_me("course-fastest", "all", None, fastest, viewer, lambda ids: {}, session))

"""Challenges (owner, 6 December): a short coding problem every day and a bigger one every week, in the hidden lab
`challenges` (one chapter and one task each, checked on a real machine like any lab task, with the task's XP).

The schedule turns from SCHEDULE_START: today's daily challenge is the daily chapters in order, one per day (India
time); this week's is the weekly chapters, one per week (Monday to Sunday). Every challenge stays open in the archive.
The board of a challenge: the fastest correct solves, from opening the challenge to its first pass.
"""
from datetime import date, datetime, timezone

from pydantic import BaseModel
from sqlmodel import Session, col, select

from . import leaderboard
from .labs import get_lab
from .models import ChapterProgress, TaskProgress, utcnow

LAB = "challenges"
SCHEDULE_START = date(2026, 12, 7)  # a Monday
TOP = 10


class Solve(BaseModel):
    rank: int
    name: str
    me: bool
    seconds: int


class Challenge(BaseModel):
    chapter_id: str
    title: str
    kind: str  # daily | weekly
    minutes: int | None
    xp: int
    solved: bool = False
    board: list[Solve] = []
    my_solve: Solve | None = None
    solvers: int = 0


class Today(BaseModel):
    daily: Challenge
    weekly: Challenge
    day: date
    archive: list[Challenge]


def _today(now: datetime | None = None) -> date:
    return (now or utcnow()).replace(tzinfo=timezone.utc).astimezone(leaderboard.BOARD_TZ).date()


def scheduled(now: datetime | None = None) -> tuple[str, str]:
    """(today's daily chapter, this week's weekly chapter)."""
    lab = get_lab(LAB)
    daily = [c.id for c in lab.chapters if c.id.startswith("d")]
    weekly = [c.id for c in lab.chapters if c.id.startswith("w")]
    day = _today(now)
    days = (day - SCHEDULE_START).days
    return daily[days % len(daily)], weekly[(days // 7) % len(weekly)]


def board(session: Session, chapter_id: str, viewer: int | None) -> tuple[list[Solve], Solve | None, int]:
    lab = get_lab(LAB)
    task = lab.chapter(chapter_id).tasks[0].id
    out = leaderboard.excluded(session)
    starts = dict(session.exec(select(ChapterProgress.user_id, ChapterProgress.started_at).where(
        ChapterProgress.lab_id == LAB, ChapterProgress.chapter_id == chapter_id)).all())
    rows = []
    for uid, passed_at in session.exec(select(TaskProgress.user_id, TaskProgress.first_passed_at).where(
            TaskProgress.lab_id == LAB, TaskProgress.task_id == task, col(TaskProgress.first_passed_at).is_not(None))).all():
        began = starts.get(uid)
        if uid in out or began is None or passed_at < began:
            continue
        rows.append((uid, int((passed_at - began).total_seconds())))
    rows.sort(key=lambda r: (r[1], r[0]))
    names = leaderboard._names(session, [uid for uid, _ in rows[:TOP]] + ([viewer] if viewer else []))
    ranked = [Solve(rank=i + 1, name=names.get(uid, leaderboard.HIDDEN_NAME), me=uid == viewer, seconds=s)
              for i, (uid, s) in enumerate(rows)]
    mine = next((r for r in ranked if r.me), None)
    return ranked[:TOP], mine, len(ranked)


def _challenge(session: Session, chapter_id: str, viewer: int | None, with_board: bool) -> Challenge:
    lab = get_lab(LAB)
    ch = lab.chapter(chapter_id)
    t = ch.tasks[0]
    solved = False
    if viewer:
        tp = session.get(TaskProgress, {"user_id": viewer, "lab_id": LAB, "task_id": t.id})
        solved = bool(tp and tp.first_passed_at)
    c = Challenge(chapter_id=ch.id, title=ch.title.split(": ", 1)[-1], kind="daily" if ch.id.startswith("d") else "weekly",
                  minutes=ch.minutes, xp=t.xp, solved=solved)
    if with_board:
        c.board, c.my_solve, c.solvers = board(session, ch.id, viewer)
    return c


def today(session: Session, viewer: int | None, now: datetime | None = None) -> Today:
    daily, weekly = scheduled(now)
    lab = get_lab(LAB)
    return Today(daily=_challenge(session, daily, viewer, True), weekly=_challenge(session, weekly, viewer, True),
                 day=_today(now), archive=[_challenge(session, c.id, viewer, False) for c in lab.chapters])


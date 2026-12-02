"""Time on LabBox (owner, 2 December: "how many minutes one person has logged in or stayed active").

The page sends `POST /api/me/active` once a minute while its tab is in front and the learner moved, typed or scrolled
in the last two minutes. Each signal adds one minute to today's row, at most once a minute per learner whatever the
number of tabs or workers: the add is one conditional UPDATE, so two signals at the same moment cannot both count.
"""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from .models import LearnerActivity, utcnow
from .slots import IST

MINUTE = 60
GAP = timedelta(seconds=50)  # signals closer together than this are the same minute (a timer a little early, a second tab)


def today(now: datetime | None = None) -> date:
    """Today in Indian time (rows are per Indian day)."""
    now = now or utcnow()
    return now.replace(tzinfo=timezone.utc).astimezone(IST).date()


def ping(session: Session, user_id: int, now: datetime | None = None) -> bool:
    """Count one active minute for this learner now. False when a minute was already counted within the last 50 s."""
    now = now or utcnow()
    day = today(now)
    res = session.execute(update(LearnerActivity)
                          .where(LearnerActivity.user_id == user_id, LearnerActivity.day == day, LearnerActivity.last_at <= now - GAP)
                       .values(seconds=LearnerActivity.seconds + MINUTE, last_at=now)
                          .execution_options(synchronize_session=False))
    if res.rowcount:
        session.commit()
        return True
    if session.exec(select(LearnerActivity.id).where(LearnerActivity.user_id == user_id, LearnerActivity.day == day)).first():
        session.rollback()
        return False  # today's row exists and its last minute is too recent
    session.add(LearnerActivity(user_id=user_id, day=day, seconds=MINUTE, last_at=now))
    try:
        session.commit()
        return True
    except IntegrityError:  # another worker made today's row a moment ago: that signal counted this minute
        session.rollback()
        return False


def totals(session: Session, ids: list[int], now: datetime | None = None) -> dict[int, tuple[int, int, int]]:
    """Seconds today, in the last 7 days (today included) and in all, per learner."""
    if not ids:
        return {}
    day = today(now)
    week = day - timedelta(days=6)
    rows = session.exec(select(LearnerActivity.user_id,
                               func.sum(LearnerActivity.seconds),
                               func.sum(LearnerActivity.seconds).filter(LearnerActivity.day >= week),
                               func.sum(LearnerActivity.seconds).filter(LearnerActivity.day == day))
                        .where(col(LearnerActivity.user_id).in_(ids)).group_by(LearnerActivity.user_id)).all()
    return {u: (int(t or 0), int(w or 0), int(a or 0)) for u, a, w, t in rows}

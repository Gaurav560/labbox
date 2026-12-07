"""Weekly leagues, rivals and the activity feed (owner, 6 December; release 2 of the leaderboard).

Leagues: six, from Hello World (1) to Mainframe (6); everyone starts in Hello World. A learner's league for a week is
the one their last finished week sent them to (LeagueWeek.next_tier), else 1. Each week, the learners with XP that week
are put in groups of up to GROUP_SIZE inside their league, in the order they earned their first XP of the week (so a
group is people who started the week around the same time; a group never changes once someone is in it, newcomers go
to the end). The week ends Monday 00:00 India time: in each group the top 7 move up and the bottom 5 move down (only in
groups of 15 or more; groups under 10 move up their top 3, move no one down). A week without XP keeps the league.
finish_weeks() writes the results; the worker runs it after midnight, and the league page runs it too if it was missed.

Rivals: on a learner's first look at their league in a week, the group member whose all-time XP is nearest theirs.

Feed: recent milestones of learners who chose to show their name: chapters and labs finished, incidents fixed in time,
moving up a league, 7, 30 and 100 day streaks.
"""
import logging
from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from . import leaderboard, shared
from .engagement import compute_streak, local_day
from .models import LeagueRival, LeagueWeek, UserProfile, XpEvent, utcnow

log = logging.getLogger(__name__)

TIERS = ["Hello World", "Script", "Compiler", "Kernel", "Cluster", "Mainframe"]
GROUP_SIZE = 30
UP, DOWN = 7, 5
SMALL, SMALL_UP, DOWN_MIN = 10, 3, 15
STREAK_MARKS = (7, 30, 100)


def tier_name(tier: int) -> str:
    return TIERS[max(1, min(len(TIERS), tier)) - 1]


def week_of(now: datetime | None = None) -> date:
    return leaderboard.period_start("week", now)  # Monday, India time


def week_end_utc(week: date) -> datetime:
    """The moment the week ends (next Monday 00:00 India time), naive UTC."""
    end = datetime.combine(week + timedelta(days=7), datetime.min.time(), leaderboard.BOARD_TZ)
    return end.astimezone(timezone.utc).replace(tzinfo=None)


def moves(size: int) -> tuple[int, int]:
    """(how many move up, how many move down) in a group of this size."""
    if size < SMALL:
        return min(SMALL_UP, size), 0
    return UP, (DOWN if size >= DOWN_MIN else 0)


# ---------- seasons (release 3): three months each, from 1 December 2026 (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov) ----------

SEASON_ONE = date(2026, 12, 1)
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def season_of(day: date) -> int:
    """The season a league week belongs to (by its Monday)."""
    return max(1, ((day.year - SEASON_ONE.year) * 12 + day.month - SEASON_ONE.month) // 3 + 1)


def season_range(n: int) -> tuple[date, date]:
    """(first day, last day) of season n."""
    m = SEASON_ONE.month - 1 + (n - 1) * 3
    start = date(SEASON_ONE.year + m // 12, m % 12 + 1, 1)
    m2 = m + 3
    end = date(SEASON_ONE.year + m2 // 12, m2 % 12 + 1, 1) - timedelta(days=1)
    return start, end


def season_label(n: int) -> str:
    start, end = season_range(n)
    return f"Season {n} ({MONTHS[start.month - 1][:3]} {start.year} to {MONTHS[end.month - 1][:3]} {end.year})"


def tiers_for(session: Session, week: date, user_ids: list[int]) -> dict[int, int]:
    """Each learner's league in this week: where their last finished week before it sent them, else Hello World; and
    Hello World again when a new season begins (the leagues reset every three months)."""
    if not user_ids:
        return {}
    out = {uid: 1 for uid in user_ids}
    q = (select(LeagueWeek.user_id, LeagueWeek.next_tier, LeagueWeek.week_start)
         .where(col(LeagueWeek.user_id).in_(user_ids), LeagueWeek.week_start < week)
         .order_by(col(LeagueWeek.week_start)))
    season = season_of(week)
    for uid, nxt, start in session.exec(q).all():
        out[uid] = nxt if season_of(start) == season else 1  # later weeks overwrite earlier ones
    return out


class Badge(BaseModel):
    season: int
    label: str  # "Season 1 (Dec 2026 to Feb 2027)"
    tier: int
    tier_name: str  # the highest league reached that season


def badges(session: Session, user_id: int, now: datetime | None = None) -> list[Badge]:
    """A permanent badge per finished season the learner played in: the highest league they reached."""
    current = season_of(week_of(now))
    best: dict[int, int] = {}
    for start, tier, nxt in session.exec(select(LeagueWeek.week_start, LeagueWeek.tier, LeagueWeek.next_tier)
                                         .where(LeagueWeek.user_id == user_id)).all():
        n = season_of(start)
        if n < current:
            best[n] = max(best.get(n, 1), tier, nxt)
    return [Badge(season=n, label=season_label(n), tier=t, tier_name=tier_name(t)) for n, t in sorted(best.items())]


class Member(BaseModel):
    user_id: int
    tier: int
    group_no: int
    xp: int
    reached: datetime  # last XP of the week (ties: whoever got there first)
    rank: int = 0


def groups(session: Session, week: date) -> dict[tuple[int, int], list[Member]]:
    """(tier, group_no) -> members ranked, for one week (finished or under way)."""
    out_ids = leaderboard.excluded(session)
    q = (select(XpEvent.user_id, func.sum(XpEvent.amount), func.min(XpEvent.created_at), func.max(XpEvent.created_at))
         .where(XpEvent.day >= week, XpEvent.day < week + timedelta(days=7)).group_by(XpEvent.user_id))
    rows = [r for r in session.exec(q).all() if r[0] not in out_ids and (r[1] or 0) > 0]
    tiers = tiers_for(session, week, [r[0] for r in rows])
    by_tier: dict[int, list] = {}
    for r in sorted(rows, key=lambda r: (r[2], r[0])):  # in the order they started the week
        by_tier.setdefault(tiers[r[0]], []).append(r)
    result: dict[tuple[int, int], list[Member]] = {}
    for tier, members in by_tier.items():
        for i in range(0, len(members), GROUP_SIZE):
            g = [Member(user_id=r[0], tier=tier, group_no=i // GROUP_SIZE + 1, xp=int(r[1]), reached=r[3])
                 for r in members[i:i + GROUP_SIZE]]
            g.sort(key=lambda m: (-m.xp, m.reached))
            for n, m in enumerate(g):
                m.rank = n + 1
            result[(tier, g[0].group_no)] = g
    return result


def finish_week(session: Session, week: date) -> int:
    """Write the results of a finished week (once). Returns how many learners were placed."""
    if session.exec(select(LeagueWeek.id).where(LeagueWeek.week_start == week)).first() is not None:
        return 0
    placed = 0
    for (tier, group_no), members in groups(session, week).items():
        up, down = moves(len(members))
        for m in members:
            if m.rank <= up and tier < len(TIERS):
                outcome, nxt = "up", tier + 1
            elif down and m.rank > len(members) - down and tier > 1:
                outcome, nxt = "down", tier - 1
            else:
                outcome, nxt = "stay", tier
            session.add(LeagueWeek(user_id=m.user_id, week_start=week, tier=tier, group_no=group_no, rank=m.rank,
                                   group_size=len(members), xp=m.xp, outcome=outcome, next_tier=nxt))
            placed += 1
    session.commit()
    return placed


def finish_weeks(session: Session, now: datetime | None = None) -> str:
    """Finish every week that has ended and has no results yet, oldest first (a missed run is caught up here)."""
    current = week_of(now)
    last = session.exec(select(func.max(LeagueWeek.week_start))).one()
    if last is not None:
        start = last + timedelta(days=7)
    else:
        first_day = session.exec(select(func.min(XpEvent.day))).one()
        if first_day is None:
            return "no XP yet"
        start = first_day - timedelta(days=first_day.weekday())
    done = []
    with shared.lock("leagues-finish", wait=60):
        week = start
        while week < current:
            n = finish_week(session, week)
            if n:
                done.append(f"{week}: {n}")
            week += timedelta(days=7)
    return "finished " + (", ".join(done) if done else "nothing new")


def leagues_job() -> tuple[bool, str]:
    from .db import engine

    with Session(engine) as session:
        return True, finish_weeks(session)


# ---------- the learner's own league ----------


class LeagueRow(BaseModel):
    rank: int
    name: str
    me: bool
    xp: int
    zone: str  # up | down | stay


class Rival(BaseModel):
    name: str
    xp: int  # their XP this week
    gap: int  # theirs minus mine (positive: I am behind)


class MyLeague(BaseModel):
    tier: int
    tier_name: str
    tiers: list[str]
    week_start: date
    ends_at: datetime  # UTC
    in_group: bool  # False until the learner earns XP this week
    rank: int | None = None
    group: list[LeagueRow] = []
    up: int = 0
    down: int = 0
    rival: Rival | None = None
    last_week: str | None = None  # "up" | "down" | "stay": how their last finished week ended
    last_tier: int | None = None
    season: str = ""  # "Season 1 (Dec 2026 to Feb 2027)"
    season_ends: date | None = None
    badges: list["Badge"] = []


def _rival(session: Session, user_id: int, week: date, group: list[Member]) -> int | None:
    got = session.exec(select(LeagueRival.rival_id).where(LeagueRival.user_id == user_id, LeagueRival.week_start == week)).first()
    if got is not None:
        return got
    others = [m.user_id for m in group if m.user_id != user_id]
    if not others:
        return None
    totals = dict(session.exec(select(XpEvent.user_id, func.sum(XpEvent.amount))
                               .where(col(XpEvent.user_id).in_([user_id, *others])).group_by(XpEvent.user_id)).all())
    mine = totals.get(user_id, 0)
    pick = min(others, key=lambda o: (abs(totals.get(o, 0) - mine), o))
    session.add(LeagueRival(user_id=user_id, week_start=week, rival_id=pick))
    session.commit()
    return pick


def my_league(session: Session, user_id: int, now: datetime | None = None) -> MyLeague:
    now = now or utcnow()
    finish_weeks(session, now)
    week = week_of(now)
    tier = tiers_for(session, week, [user_id])[user_id]
    last = session.exec(select(LeagueWeek).where(LeagueWeek.user_id == user_id, LeagueWeek.week_start < week)
                        .order_by(col(LeagueWeek.week_start).desc())).first()
    out = MyLeague(tier=tier, tier_name=tier_name(tier), tiers=TIERS, week_start=week, ends_at=week_end_utc(week),
                   in_group=False, last_week=last.outcome if last else None, last_tier=last.tier if last else None,
                   season=season_label(season_of(week)), season_ends=season_range(season_of(week))[1],
                   badges=badges(session, user_id, now))
    if last and season_of(last.week_start) != season_of(week):
        out.last_week = "season"  # a new season began: everyone starts again in Hello World
    group = next((g for g in groups(session, week).values() if any(m.user_id == user_id for m in g)), None)
    if group is None:
        return out
    up, down = moves(len(group))
    names = leaderboard._names(session, [m.user_id for m in group])
    rows = []
    for m in group:
        zone = "up" if m.rank <= up and tier < len(TIERS) else (
            "down" if down and m.rank > len(group) - down and tier > 1 else "stay")
        rows.append(LeagueRow(rank=m.rank, name=names.get(m.user_id, leaderboard.HIDDEN_NAME), me=m.user_id == user_id,
                              xp=m.xp, zone=zone))
    me = next(m for m in group if m.user_id == user_id)
    out.in_group, out.rank, out.group, out.up, out.down = True, me.rank, rows, up, down
    rid = _rival(session, user_id, week, group)
    if rid is not None:
        theirs = next((m.xp for m in group if m.user_id == rid), 0)
        out.rival = Rival(name=names.get(rid) or leaderboard._names(session, [rid]).get(rid, leaderboard.HIDDEN_NAME),
                          xp=theirs, gap=theirs - me.xp)
    return out


# ---------- the activity feed ----------


class FeedItem(BaseModel):
    kind: str  # chapter | lab | incident | league | streak
    text: str
    at: datetime


def feed(session: Session, limit: int = 20, now: datetime | None = None) -> list[FeedItem]:
    """Recent milestones of learners who chose to show their name (nobody else is ever named here)."""
    now = now or utcnow()
    since = now - timedelta(days=7)
    shown = list(session.exec(select(UserProfile.user_id).where(UserProfile.leaderboard_name)).all())
    shown = [uid for uid in shown if uid not in leaderboard.excluded(session)]
    if not shown:
        return []
    names = leaderboard._names(session, shown)
    from .labs import _registry  # the loaded labs (titles); a lab that is gone is skipped

    items: list[FeedItem] = []
    q = (select(XpEvent).where(col(XpEvent.user_id).in_(shown), col(XpEvent.kind).in_(["chapter", "lab", "incident"]),
                               XpEvent.created_at >= since).order_by(col(XpEvent.created_at).desc()).limit(limit * 2))
    for e in session.exec(q).all():
        lab = _registry.get(e.lab_id or "")
        if lab is None:
            continue
        who = names[e.user_id]
        if e.kind == "lab":
            text = f"{who} finished {lab.title}"
        elif e.kind == "chapter":
            title = next((c.title for c in lab.chapters if c.id == e.chapter_id), "a chapter")
            text = f"{who} finished “{title}” in {lab.title}"
        else:
            text = f"{who} fixed an incident in time in {lab.title}"
        items.append(FeedItem(kind=e.kind, text=text, at=e.created_at))
    for w in session.exec(select(LeagueWeek).where(col(LeagueWeek.user_id).in_(shown), LeagueWeek.outcome == "up",
                                                   LeagueWeek.created_at >= since)).all():
        items.append(FeedItem(kind="league", text=f"{names[w.user_id]} moved up to {tier_name(w.next_tier)}", at=w.created_at))
    # Streaks that reached a mark today (worked out from the ledger, like the leaderboard's streak column).
    today_ids = list(session.exec(select(XpEvent.user_id).where(
        col(XpEvent.user_id).in_(shown), XpEvent.created_at >= now - timedelta(days=1)).distinct()).all())
    for uid in today_ids:
        days: dict[date, int] = {}
        for day, amount in session.exec(select(XpEvent.day, func.sum(XpEvent.amount)).where(
                XpEvent.user_id == uid, XpEvent.day >= now.date() - timedelta(days=120)).group_by(XpEvent.day)).all():
            days[day] = int(amount)
        profile = session.get(UserProfile, uid)
        tz = profile.timezone if profile else None
        streak = compute_streak(days, local_day(now, tz)).current
        if streak in STREAK_MARKS:
            items.append(FeedItem(kind="streak", text=f"{names[uid]} reached a {streak}-day streak", at=now))
    items.sort(key=lambda i: i.at, reverse=True)
    return items[:limit]

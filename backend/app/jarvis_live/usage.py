"""Usage and limits for Jarvis live (specs/jarvis.md, Parts 7 and 8), all enforced on the server.

- One proactive greeting per login: the login is identified by a key derived from the learner's sign-in token, so a
  refresh, a remount, a retry or a second tab of the same login never greets twice (a unique row per login_key).
- At most `jarvis_daily_initiations` greetings a day (default 5), counted by the learner's day in IST (or their zone).
- At most `jarvis_daily_voice_minutes` of voice a day (default 20; admins `jarvis_admin_voice_minutes`, default 60): the learner's speech plus Jarvis's, measured from
  the audio itself on the server, never from a browser timer.
"""
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, func, select

from .. import jarvis
from ..models import JarvisInitiation, JarvisPreference, JarvisTurn, User, utcnow
from .context import learner_zone


def login_key(token: str) -> str:
    """A stable id for one sign-in: the same token (refresh, other tabs) gives the same key. Never the token itself."""
    return hashlib.sha256(token.encode()).hexdigest()[:32]


def preference(session: Session, user_id: int) -> JarvisPreference:
    return session.get(JarvisPreference, user_id) or JarvisPreference(user_id=user_id)


def day_start(session: Session, user: User, now: datetime | None = None) -> datetime:
    """Midnight of the learner's current day (IST unless they chose a zone), as naive UTC like the rest of the app."""
    now = now or utcnow()
    zone = learner_zone(None, preference(session, user.id).timezone)
    local = now.replace(tzinfo=timezone.utc).astimezone(zone)
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(timezone.utc).replace(tzinfo=None)


def initiations_today(session: Session, user: User, now: datetime | None = None) -> int:
    since = day_start(session, user, now)
    return session.exec(select(func.count()).select_from(JarvisInitiation)
                        .where(JarvisInitiation.user_id == user.id, JarvisInitiation.created_at >= since)).one()


def voice_seconds_today(session: Session, user: User, now: datetime | None = None) -> float:
    since = day_start(session, user, now)
    return float(session.exec(select(func.coalesce(func.sum(JarvisTurn.audio_seconds), 0.0))
                              .where(JarvisTurn.user_id == user.id, JarvisTurn.created_at >= since)).one())


GUEST_PREFIX = "guest-"  # a home page visitor with no account (owner, 1 December): one per address a day


def is_guest(user: User | None) -> bool:
    return user is not None and user.username.startswith(GUEST_PREFIX)


def voice_limit_seconds(session: Session, user: User | None = None) -> float:
    """Voice a day: admins get their own allowance (owner, 30 November: admins 60 minutes, everyone else 20); a visitor
    with no account 2 minutes (owner, 1 December)."""
    key = ("jarvis_guest_voice_minutes" if is_guest(user) else
           "jarvis_admin_voice_minutes" if user is not None and user.is_admin else "jarvis_daily_voice_minutes")
    return jarvis.setting(session, key) * 60


@dataclass
class Today:
    voice_seconds: float
    voice_limit_seconds: float
    initiations: int
    initiation_limit: int

    @property
    def voice_left(self) -> float:
        return max(0.0, self.voice_limit_seconds - self.voice_seconds)


def today(session: Session, user: User, now: datetime | None = None) -> Today:
    return Today(voice_seconds_today(session, user, now), voice_limit_seconds(session, user),
                 initiations_today(session, user, now), int(jarvis.setting(session, "jarvis_daily_initiations")))


@dataclass
class GreetDecision:
    greet: bool
    reason: str  # "new login", "already greeted", "daily limit", "turned off", "no voice left"


def claim_greeting(session: Session, user: User, key: str, now: datetime | None = None) -> GreetDecision:
    """Decides, once per login and race-free, whether Jarvis greets now. Only the first caller for a login_key can
    win: a second request (another tab, a retry) hits the unique row and is told it was already greeted."""
    now = now or utcnow()
    if not preference(session, user.id).proactive:
        return GreetDecision(False, "turned off")
    exists = session.exec(select(JarvisInitiation).where(JarvisInitiation.user_id == user.id,
                                                         JarvisInitiation.login_key == key)).first()
    if exists:
        return GreetDecision(False, "already greeted")
    t = today(session, user, now)
    if t.initiations >= t.initiation_limit:
        return GreetDecision(False, "daily limit")
    if t.voice_left <= 0:
        return GreetDecision(False, "no voice left")
    session.add(JarvisInitiation(user_id=user.id, login_key=key, created_at=now))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return GreetDecision(False, "already greeted")
    return GreetDecision(True, "new login")


def record_turn(session: Session, turn: JarvisTurn) -> JarvisTurn:
    session.add(turn)
    session.commit()
    session.refresh(turn)
    return turn


PCM_BYTES_PER_SECOND = 24_000 * 2  # 16-bit mono at 24 kHz, the format both directions use


def pcm_seconds(nbytes: int) -> float:
    return nbytes / PCM_BYTES_PER_SECOND


def end_of_today(session: Session, user: User, now: datetime | None = None) -> datetime:
    return day_start(session, user, now) + timedelta(days=1)

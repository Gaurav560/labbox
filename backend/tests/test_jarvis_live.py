"""Jarvis live (specs/jarvis.md): the context engine and the greeting rules. No test calls OpenAI or Fish Audio."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session

from app import engagement
from app.db import engine
from app.jarvis_live import context, greeting
from app.models import User


def ist(h: int, m: int = 0) -> datetime:
    """A naive UTC time that is h:m in India on 28 November 2026."""
    return datetime(2026, 11, 28, h, m) - timedelta(hours=5, minutes=30)


def test_greeting_periods_follow_the_specification():
    z = ZoneInfo("Asia/Kolkata")
    cases = {(4, 59): "late night", (5, 0): "morning", (11, 59): "morning", (12, 0): "afternoon", (16, 59): "afternoon",
             (17, 0): "evening", (20, 59): "evening", (21, 0): "late night", (23, 30): "late night", (0, 30): "late night"}
    for (h, m), want in cases.items():
        assert context.greeting_period(datetime(2026, 11, 28, h, m, tzinfo=z)) == want, (h, m)


def _user(session: Session, name: str, display: str | None) -> User:
    u = User(username=name, password_hash="x")
    session.add(u)
    session.commit()
    session.refresh(u)
    if display:
        p = engagement.get_profile(session, u.id)
        p.display_name = display
        session.add(p)
        session.commit()
    return u


def test_context_uses_ist_and_never_a_username(make_user=None):
    with Session(engine) as s:
        u = _user(s, "e2e123456789", None)
        ctx = context.build(s, u, now=ist(23, 15))
        assert ctx.period == "late night" and ctx.local_time.hour == 23
        assert ctx.address is None and "use no name" in ctx.text and "e2e123456789" not in ctx.text
        named = _user(s, "jarvis-ctx-named", "meera joshi")
        ctx = context.build(s, named, now=ist(8, 10))
        assert ctx.address == "Meera" and "Address them as: Meera." in ctx.text and ctx.period == "morning"
        assert context.build(s, named, now=ist(8, 10), address="Sir").address == "Sir"


def test_a_chosen_timezone_wins_over_ist():
    with Session(engine) as s:
        u = _user(s, "jarvis-ctx-tz", "Asha")
        ctx = context.build(s, u, now=ist(8, 10), chosen_tz="Europe/London")
        assert ctx.local_time.utcoffset() == timedelta(0) and ctx.period == "late night"  # 02:40 in London


def test_greeting_instructions_carry_the_rules_and_the_last_greetings():
    with Session(engine) as s:
        u = _user(s, "jarvis-ctx-greet", "Rahul")
        text = greeting.instructions(context.build(s, u, now=ist(20)), recent=["Good evening, Rahul. Shall we?"])
        assert "Never copy them" in text and "Good evening, Rahul. Shall we?" in text and "greeting period: evening" in text

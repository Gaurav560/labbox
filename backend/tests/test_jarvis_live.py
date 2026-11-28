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


# ---------------------------------------------------------------- usage and limits (Parts 7 and 8)

from app.jarvis_live import memory, usage  # noqa: E402
from app.models import JarvisPreference, JarvisSession, JarvisTurn  # noqa: E402


def test_one_greeting_per_login_even_with_many_tabs():
    with Session(engine) as s:
        u = _user(s, "jarvis-greet-once", "Rahul")
        key = usage.login_key("token-of-one-sign-in")
        assert usage.claim_greeting(s, u, key, now=ist(9)).greet
        for _ in range(3):  # a refresh, a remount, a second tab: the same sign-in
            d = usage.claim_greeting(s, u, key, now=ist(9, 1))
            assert not d.greet and d.reason == "already greeted"
        assert usage.initiations_today(s, u, now=ist(9, 2)) == 1


def test_at_most_five_greetings_a_day_counted_by_the_ist_day():
    with Session(engine) as s:
        u = _user(s, "jarvis-greet-five", "Rahul")
        for i in range(5):
            assert usage.claim_greeting(s, u, usage.login_key(f"t{i}"), now=ist(10, i)).greet
        d = usage.claim_greeting(s, u, usage.login_key("t5"), now=ist(10, 30))
        assert not d.greet and d.reason == "daily limit"
        # 00:10 IST the next day is a new day (it is still 28 November in UTC: the IST day decides).
        tomorrow_0010 = datetime(2026, 11, 29, 0, 10) - timedelta(hours=5, minutes=30)
        assert usage.claim_greeting(s, u, usage.login_key("t6"), now=tomorrow_0010).greet


def test_greetings_can_be_switched_off():
    with Session(engine) as s:
        u = _user(s, "jarvis-greet-off", "Rahul")
        s.add(JarvisPreference(user_id=u.id, proactive=False))
        s.commit()
        assert usage.claim_greeting(s, u, usage.login_key("x"), now=ist(9)).reason == "turned off"


def test_voice_minutes_are_summed_from_turns_on_the_server():
    with Session(engine) as s:
        u = _user(s, "jarvis-voice-limit", "Rahul")
        js = JarvisSession(user_id=u.id, kind="live")
        s.add(js)
        s.commit()
        s.refresh(js)
        for i in range(3):
            usage.record_turn(s, JarvisTurn(session_id=js.id, user_id=u.id, turn_id=f"t{i}", role="jarvis",
                                            audio_seconds=300.0, created_at=ist(11, i)))
        t = usage.today(s, u, now=ist(11, 30))
        assert t.voice_seconds == 900.0 and t.voice_limit_seconds == 900.0 and t.voice_left == 0
        d = usage.claim_greeting(s, u, usage.login_key("y"), now=ist(11, 31))
        assert not d.greet and d.reason == "no voice left"
        assert usage.pcm_seconds(48_000) == 1.0


# ---------------------------------------------------------------- memory (Part 5.2)

class FakeLlm:
    """Stands in for OpenAI in tests only: gives back a fixed answer and records what it was asked."""

    def __init__(self, answer: str):
        self.answer, self.asked = answer, []

    async def stream(self, instructions, messages, max_output_tokens=None):
        self.asked.append(messages[-1]["content"])
        yield self.answer


def test_memory_keeps_a_few_facts_and_skips_duplicates():
    import asyncio
    with Session(engine) as s:
        u = _user(s, "jarvis-memory", "Rahul")
        llm = FakeLlm('{"facts": [{"kind": "difficulty", "text": "Finds JWT signatures confusing."}, '
                      '{"kind": "weird", "text": "Prefers short answers."}, {"kind": "goal", "text": ""}]}')
        turns = [("user", "I don't get how a JWT is signed"), ("jarvis", "Let's take it slowly.")]
        assert asyncio.run(memory.extract(s, u, turns, None, llm)) == 2
        assert sorted(m.kind for m in memory.list_for(s, u)) == ["difficulty", "note"]  # an unknown kind becomes "note"
        assert asyncio.run(memory.extract(s, u, turns, None, llm)) == 0  # the same facts again: nothing new
        assert "Finds JWT signatures confusing." in llm.asked[-1]  # what is kept is shown to the model
        assert memory.parse("not json at all") == []


def test_one_learner_cannot_touch_anothers_memory():
    with Session(engine) as s:
        a, b = _user(s, "jarvis-mem-a", "Asha"), _user(s, "jarvis-mem-b", "Bala")
        memory.save(s, a, [("goal", "Wants a backend job.")], None)
        fact = memory.list_for(s, a)[0]
        assert memory.edit(s, b, fact.id, "hacked") is None and memory.delete(s, b, fact.id) is False
        assert memory.list_for(s, a)[0].text == "Wants a backend job." and memory.list_for(s, b) == []
        assert memory.edit(s, a, fact.id, "  Wants a backend job in Pune. ").text == "Wants a backend job in Pune."


def test_memory_switched_off_keeps_nothing_and_shows_nothing():
    import asyncio
    with Session(engine) as s:
        u = _user(s, "jarvis-mem-off", "Rahul")
        memory.save(s, u, [("goal", "Wants to learn Rust.")], None)
        s.add(JarvisPreference(user_id=u.id, memory=False))
        s.commit()
        assert memory.for_context(s, u) == []
        assert asyncio.run(memory.extract(s, u, [("user", "hi")], None, FakeLlm('{"facts": [{"kind": "note", "text": "x"}]}'))) == 0

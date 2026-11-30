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
        for i in range(4):  # 20 minutes, the learners' daily allowance since 30 November
            usage.record_turn(s, JarvisTurn(session_id=js.id, user_id=u.id, turn_id=f"t{i}", role="jarvis",
                                            audio_seconds=300.0, created_at=ist(11, i)))
        t = usage.today(s, u, now=ist(11, 30))
        assert t.voice_seconds == 1200.0 and t.voice_limit_seconds == 1200.0 and t.voice_left == 0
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


# ---------------------------------------------------------------- speaking: sentences and Fish Audio (Part 3.4, 2.2)

import asyncio  # noqa: E402

import msgpack  # noqa: E402
import pytest  # noqa: E402
import websockets  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.jarvis_live import tts  # noqa: E402
from app.jarvis_live.speech_chunks import SentenceChunker  # noqa: E402


def test_sentences_are_cut_at_their_ends_never_inside_words():
    c = SentenceChunker()
    out = []
    for delta in ["Good eve", "ning, Rahul. You left off with Spring Security, e.g. the filter cha", "in. It costs 3.5 se",
                  "conds! Shall we go on?"]:
        out += c.feed(delta)
    out += c.flush()
    assert out == ["Good evening, Rahul.", "You left off with Spring Security, e.g. the filter chain.",
                   "It costs 3.5 seconds!", "Shall we go on?"]


def test_a_very_long_sentence_is_cut_at_a_comma_and_short_ones_wait():
    c = SentenceChunker()
    assert c.feed("Yes. ") == []  # too short alone: it waits for the next sentence
    long = "a" * 50 + ", " + "b" * 200
    pieces = c.feed(long)
    assert pieces and pieces[0].startswith("Yes.") and pieces[0].endswith(",") and len(pieces[0]) <= 220


@pytest.fixture
def fish_server(monkeypatch):
    """A local stand-in for wss://api.fish.audio/v1/tts/live, speaking the documented MessagePack protocol."""
    seen = {"messages": [], "headers": None}
    behaviour = {"mode": "ok"}

    async def handler(ws):
        seen["headers"] = dict(ws.request.headers)
        async for raw in ws:
            msg = msgpack.unpackb(raw, raw=False)
            seen["messages"].append(msg)
            if msg["event"] == "flush":
                if behaviour["mode"] == "error":
                    await ws.send(msgpack.packb({"event": "finish", "reason": "error"}))
                    return
                await ws.send(msgpack.packb({"event": "audio", "audio": b"\x01\x00" * 2400}, use_bin_type=True))
            if msg["event"] == "stop":
                await ws.send(msgpack.packb({"event": "finish", "reason": "stop"}))
                return

    async def start():
        return await websockets.serve(handler, "127.0.0.1", 0)

    s = get_settings()
    monkeypatch.setattr(s, "FISH_API_KEY", "test-key")
    monkeypatch.setattr(s, "FISH_VOICE_ID", "voice-123")
    return start, seen, behaviour


def test_fish_voice_speaks_the_documented_protocol(fish_server):
    start, seen, _ = fish_server

    async def run():
        server = await start()
        port = server.sockets[0].getsockname()[1]
        v = tts.FishVoice(url=f"ws://127.0.0.1:{port}")
        await v.open()
        await v.say("Good evening, Rahul.")
        await v.say("Shall we go on?")
        await v.end()
        chunks = [c async for c in v.audio()]
        await v.close()
        server.close()
        return chunks, v.bytes_sent

    chunks, sent = asyncio.run(run())
    assert len(chunks) == 2 and all(len(c) == 4800 for c in chunks)
    assert seen["headers"]["authorization"] == "Bearer test-key" and seen["headers"]["model"] == get_settings().FISH_TTS_MODEL
    events = [m["event"] for m in seen["messages"]]
    assert events == ["start", "text", "flush", "text", "flush", "stop"]
    req = seen["messages"][0]["request"]
    assert req["reference_id"] == "voice-123" and req["format"] == "pcm" and req["sample_rate"] == 24000
    assert sent == len("Good evening, Rahul. ".encode()) + len("Shall we go on? ".encode())


def test_fish_errors_are_reported_never_replaced_by_another_voice(fish_server, monkeypatch):
    start, _, behaviour = fish_server
    behaviour["mode"] = "error"

    async def run():
        server = await start()
        port = server.sockets[0].getsockname()[1]
        v = tts.FishVoice(url=f"ws://127.0.0.1:{port}")
        await v.open()
        await v.say("Hello there, Rahul.")
        try:
            return [c async for c in v.audio()]
        finally:
            await v.close()
            server.close()

    with pytest.raises(tts.TtsError) as e:
        asyncio.run(run())
    assert e.value.code == "voice"
    monkeypatch.setattr(get_settings(), "FISH_API_KEY", "")
    with pytest.raises(tts.TtsError) as e:
        asyncio.run(tts.FishVoice().open())
    assert e.value.code == "not_configured"


# ---------------------------------------------------------------- listening: OpenAI transcription (Part 3.5)

from app.jarvis_live import stt  # noqa: E402


def test_transcriber_speaks_the_documented_realtime_protocol(monkeypatch):
    import base64
    import json as _json
    seen = []

    async def handler(ws):
        buffered = 0
        async for raw in ws:
            ev = _json.loads(raw)
            seen.append(ev["type"])
            if ev["type"] == "session.update":
                assert ev["session"]["type"] == "transcription"
                assert ev["session"]["audio"]["input"]["format"] == {"type": "audio/pcm", "rate": 24000}
                assert ev["session"]["audio"]["input"]["turn_detection"] is None
            elif ev["type"] == "input_audio_buffer.append":
                buffered += len(base64.b64decode(ev["audio"]))
            elif ev["type"] == "input_audio_buffer.commit":
                if buffered:
                    await ws.send(_json.dumps({"type": "conversation.item.input_audio_transcription.completed",
                                               "transcript": " Wait, I have a question. "}))
                else:
                    await ws.send(_json.dumps({"type": "error", "error": {"code": "input_audio_buffer_commit_empty"}}))
                buffered = 0

    monkeypatch.setattr(get_settings(), "OPENAI_API_KEY", "test-key")

    async def run():
        server = await websockets.serve(handler, "127.0.0.1", 0)
        t = stt.OpenAiTranscriber(url=f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}")
        await t.open()
        await t.append(b"\x00\x00" * 24000)  # one second of PCM
        first = await t.commit()
        silence = await t.commit()
        await t.close()
        server.close()
        return first, silence, t.seconds

    first, silence, seconds = asyncio.run(run())
    assert first == "Wait, I have a question." and silence == "" and seconds == 1.0
    assert seen[:3] == ["session.update", "input_audio_buffer.append", "input_audio_buffer.commit"]


def test_the_voice_speed_is_one_setting(monkeypatch):
    from app.jarvis_live import tts

    monkeypatch.setattr(get_settings(), "FISH_SPEED", 1.2)
    monkeypatch.setattr(get_settings(), "FISH_VOLUME", 5.0)
    assert tts._start_request("v")["prosody"] == {"speed": 1.2, "volume": 5.0}
    monkeypatch.setattr(get_settings(), "FISH_SPEED", 9)
    assert tts._start_request("v")["prosody"]["speed"] == 2.0  # kept within what Fish Audio accepts


def test_a_chosen_form_of_address_is_used_now_and_then_not_in_every_reply():
    with Session(engine) as s:
        u = _user(s, "jarvis-ctx-sir", "Gaurav")
        text = context.build(s, u, now=ist(19, 0), address="Sir").text
    assert 'They asked to be addressed as "Sir": use it in your greeting' in text and "Address them as" not in text
    assert "Never open a reply with it" in text and "every reply" not in text  # owner: "Sir" every turn grew awkward
    assert "Certainly" not in text  # a sample phrase here was copied into every reply (owner, 28 November)
    from app.jarvis_live.persona import PERSONA
    assert "never to open a reply" in PERSONA and "every reply" not in PERSONA


def test_he_never_asks_a_voice_learner_to_paste_or_send_anything():
    """Owner, 29 November: he asked a learner to paste a task's wording, in a voice-only conversation."""
    from app.jarvis_live.persona import PERSONA
    assert "Never ask them to paste, copy, share, upload, type out, read out or send a picture" in PERSONA
    assert "you look up yourself" in PERSONA
    assert "paste the wording" not in PERSONA  # no sample phrases in the prompt: the model copies them


def test_marks_are_read_leniently_and_never_lose_words():
    """Owner's tests, 29 November: a mark the model wrote its own way was dropped with its words ("Look at the and ...")."""
    from app.jarvis_live.pointing import MarkReader, take

    def say(text):
        r = MarkReader()
        return take(r.feed(text) + r.flush(), r.targets)
    assert say("Look at [[line 2]], then press [[check]].") == (
        "Look at line 2, then press Check.", [{"kind": "line", "from": 2, "to": 2}, {"kind": "ui", "name": "check"}])
    assert say("Press the [[check button]] now.") == ("Press the Check button now.", [{"kind": "ui", "name": "check"}])
    assert say("See [[point at line 3]] first.") == ("See line 3 first.", [{"kind": "line", "from": 3, "to": 3}])
    assert say("Look at the [[note on the screen]] first.") == ("Look at the note on the screen first.", [])


def test_an_unprompted_line_keeps_his_point_and_his_question():
    from app.jarvis_live.initiative import trim
    assert trim("This chapter is loops. Shall I sketch it?") == ["This chapter is loops.", "Shall I sketch it?"]
    assert trim("Loops repeat work. They save typing. Look at line 4. Shall I sketch one?") == ["Loops repeat work.", "Shall I sketch one?"]
    assert trim("Loops repeat work. They save typing. I can show you one.") == ["Loops repeat work.", "I can show you one."]


def test_the_laser_follows_line_numbers_said_in_words():
    """Owner's test, 30 November: he said "Line six" and the laser, which read only digits, never moved."""
    from app.jarvis_live import pointing
    assert pointing.auto("Line six is the println.") == [{"kind": "line", "from": 6, "to": 6}]
    assert pointing.auto("Look at lines four to six in hello_windwatch.rs") == [
        {"kind": "line", "from": 4, "to": 6, "file": "hello_windwatch.rs"}]
    assert pointing.auto("Then line twenty-one.") == [{"kind": "line", "from": 21, "to": 21}]
    assert pointing.auto("I have one line here, and lines of text.") == []

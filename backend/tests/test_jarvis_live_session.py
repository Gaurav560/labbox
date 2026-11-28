"""Jarvis live, the conversation itself (specs/jarvis.md, Parts 3, 7, 8, 12 and 13). The three outside services are
replaced through the get_providers dependency: no test calls OpenAI or Fish Audio."""
import asyncio
import json
import random
import struct
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from starlette.websockets import WebSocketDisconnect

from app import jarvis
from app.config import get_settings
from app.db import engine
from app.jarvis_live import session as live
from app.jarvis_live.llm import LlmResult, LlmUsage
from app.jarvis_live.tts import TtsError
from app.models import JarvisMemory, JarvisSession, JarvisTurn, SiteSetting, User

FRAME = b"\x01\x00" * 2400  # 0.1 s of PCM at 24 kHz


class Script:
    """What the fakes do in one test."""

    def __init__(self):
        self.replies: list[str] = []
        self.word_delay = 0.0
        self.transcripts: list[str] = []
        self.voice_fails = False
        self.voices: list["FakeVoice"] = []
        self.stt_audio = 0
        self.prompts: list[str] = []
        self.close_delay = 0.0  # Fish Audio taking a moment to close its socket
        self.stt_fail_once = False  # the recognition connection dies once (OpenAI ends idle sessions)
        self.stt_opens = 0
        self.stt_appended = 0


SCRIPT = Script()


class FakeLlm:
    def __init__(self):
        self.last = LlmResult()

    async def stream(self, instructions, messages, max_output_tokens=None):
        SCRIPT.prompts.append(instructions)
        if instructions.startswith("You keep a short memory"):
            text = '{"facts": [{"kind": "preference", "text": "Likes short answers."}]}'
        else:
            text = SCRIPT.replies.pop(0) if SCRIPT.replies else "Of course. Here is a short answer for you."
        self.last = LlmResult(usage=LlmUsage(100, 0, 20))
        for word in text.split(" "):
            piece = word + " "
            self.last.text += piece
            if SCRIPT.word_delay:
                await asyncio.sleep(SCRIPT.word_delay)
            yield piece


class FakeVoice:
    def __init__(self):
        self.queue: asyncio.Queue = asyncio.Queue()
        self.said: list[str] = []
        self.bytes_sent = 0
        self.closed = False
        SCRIPT.voices.append(self)

    async def open(self):
        if SCRIPT.voice_fails:
            raise TtsError("no_credit", "Fish Audio refused the connection (402)")

    async def say(self, text):
        self.said.append(text)
        self.bytes_sent += len(text.encode())
        for _ in range(3):
            await self.queue.put(FRAME)

    async def end(self):
        await self.queue.put(None)

    async def audio(self):
        while not self.closed:
            chunk = await self.queue.get()
            if chunk is None:
                return
            await asyncio.sleep(0.01)
            yield chunk

    async def close(self):
        self.closed = True
        await self.queue.put(None)
        if SCRIPT.close_delay:
            await asyncio.sleep(SCRIPT.close_delay)


class FakeStt:
    async def open(self):
        SCRIPT.stt_opens += 1

    async def append(self, pcm):
        SCRIPT.stt_audio += len(pcm)
        SCRIPT.stt_appended += len(pcm)

    async def clear(self):
        pass

    async def commit(self):
        if SCRIPT.stt_fail_once:
            SCRIPT.stt_fail_once = False
            from app.jarvis_live.stt import SttError
            raise SttError("speech recognition connection closed")
        return SCRIPT.transcripts.pop(0) if SCRIPT.transcripts else ""

    async def close(self):
        pass


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    app.dependency_overrides[live.get_providers] = lambda: live.Providers(llm=FakeLlm, tts=FakeVoice, stt=FakeStt)
    with TestClient(app) as c:
        with Session(engine) as s:
            before = {k: s.get(SiteSetting, k).value if s.get(SiteSetting, k) else None for k in jarvis.SETTING_KEYS}
            jarvis.set_settings(s, {"jarvis_daily_usd": 1e6, "jarvis_monthly_usd": 1e6}, None)
        yield c
        with Session(engine) as s:
            for k, v in before.items():
                row = s.get(SiteSetting, k)
                if v is None and row is not None:
                    s.delete(row)
                elif v is not None:
                    row.value = v
                    s.add(row)
            s.commit()
    app.dependency_overrides.pop(live.get_providers, None)
    from app import shared

    shared.forget_hits()


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    global SCRIPT
    from app import shared

    shared.forget_hits()  # sign-ups and ticket counts per address: every test starts clean, and leaves room for others
    SCRIPT = Script()
    s = get_settings()
    monkeypatch.setattr(s, "OPENAI_API_KEY", "test-openai")
    monkeypatch.setattr(s, "FISH_API_KEY", "test-fish")
    monkeypatch.setattr(s, "FISH_VOICE_ID", "voice-test")
    monkeypatch.setattr(s, "JARVIS_ENABLED", True)


def signup(api: TestClient, plan: str = "pro") -> tuple[dict, int]:
    r = api.post("/api/auth/signup", json={"username": f"jl{random.randint(0, 10**9)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["id"]
    with Session(engine) as s:
        u = s.get(User, uid)
        u.plan = plan
        s.add(u)
        s.commit()
    return {"Authorization": f"Bearer {r.json()['token']}"}, uid


def _js(s: Session, uid: int) -> int:
    js = JarvisSession(user_id=uid, kind="live")
    s.add(js)
    s.commit()
    s.refresh(js)
    return js.id


def ticket(api, h) -> str:
    r = api.post("/api/jarvis/live/ticket", headers=h)
    assert r.status_code == 200, r.text
    return r.json()["ticket"]


def read(ws, until, limit=400) -> list:
    """Messages until one matches: dicts for events, (turn, seq, nbytes) for audio frames."""
    seen = []
    for _ in range(limit):
        m = ws.receive()
        if m.get("type") == "websocket.close":
            raise WebSocketDisconnect(m.get("code", 1000))
        if m.get("bytes") is not None:
            turn, seq = struct.unpack("<II", m["bytes"][:8])
            seen.append((turn, seq, len(m["bytes"]) - 8))
        else:
            seen.append(json.loads(m["text"]))
        if isinstance(seen[-1], dict) and until(seen[-1]):
            return seen
    raise AssertionError(f"never saw the event; last: {seen[-5:]}")


def _one(ws):
    m = ws.receive()
    if m.get("bytes") is not None:
        turn, seq = struct.unpack("<II", m["bytes"][:8])
        return (turn, seq, len(m["bytes"]) - 8)
    return json.loads(m["text"])


def is_state(name):
    return lambda e: e.get("type") == "state" and e.get("name") == name


def hello(ws, t, greet=False, page=None):
    ws.send_json({"type": "hello", "ticket": t, "tab_id": "tab-1", "greet": greet, "page": page or {}})


# ---------------------------------------------------------------- access


def test_tickets_need_a_signed_in_pro_learner_and_work_once(api):
    assert api.post("/api/jarvis/live/ticket").status_code == 401
    free, _ = signup(api, "free")
    r = api.post("/api/jarvis/live/ticket", headers=free)
    assert r.status_code == 403 and "Pro" in r.json()["detail"]
    h, _ = signup(api)
    t = ticket(api, h)
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, t)
        read(ws, lambda e: e["type"] == "ready")
    with api.websocket_connect("/api/jarvis/live/ws") as ws:  # the same ticket again
        hello(ws, t)
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_text()
        assert e.value.code == 4401
    for bad in ("", "not-a-ticket", h["Authorization"].split()[1]):  # a login token is not a ticket either
        with api.websocket_connect("/api/jarvis/live/ws") as ws:
            hello(ws, bad)
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_text()
            assert e.value.code == 4401


def test_tickets_are_rate_limited(api):
    h, _ = signup(api)
    codes = [api.post("/api/jarvis/live/ticket", headers=h).status_code for _ in range(live_rate() + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}


def live_rate() -> int:
    from app.routers.jarvis_live_routes import TICKETS_PER_MINUTE
    return TICKETS_PER_MINUTE


# ---------------------------------------------------------------- greeting


def test_the_login_greeting_is_spoken_once_per_login(api):
    h, uid = signup(api)
    SCRIPT.replies = ["Good evening. You stopped at step two of chapter one. Shall we go on?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), greet=True)
        got = read(ws, lambda e: e["type"] == "turn_end")
    events = [m for m in got if isinstance(m, dict)]
    frames = [m for m in got if isinstance(m, tuple)]
    assert events[0]["type"] == "ready" and events[0]["voice"] is True
    assert {"type": "greeting", "spoken": True, "reason": "new login"} in events
    assert "".join(e["text"] + " " for e in events if e["type"] == "reply_text").startswith("Good evening.")
    assert frames and {f[0] for f in frames} == {1} and [f[1] for f in frames] == list(range(len(frames)))
    assert "IST" in SCRIPT.prompts[0] or "Asia/Kolkata" in SCRIPT.prompts[0]  # the context package went in
    # A refresh, a second tab, a remount: the same login never greets again.
    for _ in range(2):
        with api.websocket_connect("/api/jarvis/live/ws") as ws:
            hello(ws, ticket(api, h), greet=True)
            got = read(ws, lambda e: e["type"] == "greeting")
            assert got[-1] == {"type": "greeting", "spoken": False, "reason": "already greeted"}
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid)).all()
        assert len(rows) == 1 and rows[0].turn_id.startswith(live.GREETING_PREFIX) and rows[0].audio_seconds > 0


# ---------------------------------------------------------------- conversation


def test_a_spoken_question_gets_a_spoken_answer_and_is_counted(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["What is a JWT?"]
    SCRIPT.replies = ["A JWT is a signed token. The server can check it without a database. Want an example?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        for _ in range(10):
            ws.send_bytes(FRAME)  # one second of speech
        ws.send_json({"type": "speech_end"})
        got = read(ws, lambda e: e["type"] == "turn_end")
        usage_event = read(ws, lambda e: e["type"] == "usage")[-1]
    events = [m for m in got if isinstance(m, dict)]
    assert {"type": "transcript", "text": "What is a JWT?", "final": True} in events
    pieces = [e["text"] for e in events if e["type"] == "reply_text"]
    assert pieces == ["A JWT is a signed token.", "The server can check it without a database.", "Want an example?"]
    assert SCRIPT.voices[-1].said == pieces  # Fish Audio got exactly the sentences, one at a time
    assert SCRIPT.stt_audio == len(FRAME) * 10
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid).order_by(JarvisTurn.id)).all()
        assert [r.role for r in rows] == ["user", "jarvis"]
        assert abs(rows[0].audio_seconds - 1.0) < 0.01 and abs(rows[1].audio_seconds - 0.9) < 0.01  # 9 frames spoken
        assert rows[1].llm_in_tokens == 100 and rows[1].tts_bytes > 0 and rows[1].cost_usd > 0
    assert abs(usage_event["voice_seconds"] - 1.9) < 0.11


def test_interrupting_stops_the_reply_and_no_stale_audio_follows(api):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.03
    SCRIPT.close_delay = 0.4  # the interruption's cancel lands while the reply closes its voice (seen on a real call)
    SCRIPT.replies = [" ".join(f"Sentence number {i} is here and it goes on." for i in range(30)), "Yes, of course."]
    SCRIPT.transcripts = ["Tell me everything.", "Wait, one question."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        ws.send_bytes(FRAME)
        ws.send_json({"type": "speech_end"})
        before = []
        while not any(isinstance(m, tuple) for m in before):  # Jarvis is speaking: audio has started
            before.append(_one(ws))
        ws.send_json({"type": "speech_start"})  # the learner talks over him (barge-in)
        before += read(ws, is_state("interrupted"))
        ws.send_bytes(FRAME)
        ws.send_json({"type": "speech_end"})
        after = read(ws, lambda e: e["type"] == "turn_end")
    turn1 = [e for e in before if isinstance(e, dict) and e["type"] == "turn_start"][0]["turn"]
    assert all(not (isinstance(m, dict) and m.get("turn") == turn1) and not (isinstance(m, tuple) and m[0] == turn1)
               for m in after), "nothing from the interrupted turn may arrive after the interruption"
    assert [e["text"] for e in after if isinstance(e, dict) and e["type"] == "reply_text"] == ["Yes, of course."]
    with Session(engine) as s:
        jarvis_rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "jarvis")
                             .order_by(JarvisTurn.id)).all()
        assert [r.interrupted for r in jarvis_rows] == [True, False]
        assert len(jarvis_rows[0].text) < 200  # only what was said before the interruption is kept


def test_a_newer_tab_takes_over_and_the_old_one_steps_aside(api, monkeypatch):
    monkeypatch.setattr(live, "OWNER_REFRESH", 0.1)
    h, _ = signup(api)
    with api.websocket_connect("/api/jarvis/live/ws") as old:
        hello(old, ticket(api, h))
        read(old, is_state("listening"))
        with api.websocket_connect("/api/jarvis/live/ws") as new:
            hello(new, ticket(api, h))
            read(new, is_state("listening"))
            moved = read(old, lambda e: e["type"] == "moved")
            assert moved[-1] == {"type": "moved"}
            new.send_json({"type": "ping"})
            assert read(new, lambda e: e["type"] == "pong")


# ---------------------------------------------------------------- limits and failures


def test_the_daily_voice_limit_ends_gracefully_and_stops_listening(api):
    h, uid = signup(api)
    with Session(engine) as s:
        s.add(JarvisTurn(session_id=_js(s, uid), user_id=uid, turn_id="old", role="jarvis", text="", audio_seconds=15 * 60))
        s.commit()
    SCRIPT.replies = ["That is all the time we have today; I will be glad to continue tomorrow."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), greet=True)
        got = read(ws, lambda e: e["type"] == "greeting")
        assert got[-1]["spoken"] is False and got[-1]["reason"] == "no voice left"
        read(ws, is_state("limit"))
        ws.send_json({"type": "speech_start"})  # ignored: nothing goes to speech recognition
        ws.send_bytes(FRAME)
        ws.send_json({"type": "ping"})
        read(ws, lambda e: e["type"] == "pong")
    assert SCRIPT.stt_audio == 0


def test_the_limit_reached_mid_conversation_says_goodbye_in_one_sentence(api):
    h, uid = signup(api)
    with Session(engine) as s:
        s.add(JarvisTurn(session_id=_js(s, uid), user_id=uid, turn_id="old", role="jarvis", text="", audio_seconds=15 * 60 - 0.5))
        s.commit()
    SCRIPT.transcripts = ["One more thing."]
    SCRIPT.replies = ["That is all for today; let us continue tomorrow."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        ws.send_bytes(FRAME * 10)  # one second: over the limit now
        ws.send_json({"type": "speech_end"})
        got = read(ws, is_state("limit"))
    assert {"type": "limit", "reason": "voice_minutes"} in got
    assert "used up" in SCRIPT.prompts[-1]


def test_without_fish_audio_jarvis_answers_in_text_and_never_in_another_voice(api, monkeypatch):
    h, _ = signup(api)
    SCRIPT.voice_fails = True
    SCRIPT.transcripts = ["Hello?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        ws.send_bytes(FRAME)
        ws.send_json({"type": "speech_end"})
        got = read(ws, lambda e: e["type"] == "turn_end")
    assert any(isinstance(m, dict) and m.get("code") == "voice_unavailable" for m in got)
    assert any(isinstance(m, dict) and m["type"] == "reply_text" for m in got)
    assert not any(isinstance(m, tuple) for m in got)  # no audio at all
    monkeypatch.setattr(get_settings(), "FISH_VOICE_ID", "")
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        assert read(ws, lambda e: e["type"] == "ready")[-1]["voice"] is False


def test_switching_greetings_off_is_respected(api):
    h, _ = signup(api)
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"proactive": False}).json()["proactive"] is False
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), greet=True)
        assert read(ws, lambda e: e["type"] == "greeting")[-1]["reason"] == "turned off"


# ---------------------------------------------------------------- the learner's own data


def test_preferences_memory_and_history_belong_to_the_learner_alone(api):
    h, uid = signup(api)
    other, other_id = signup(api)
    r = api.put("/api/jarvis/live/preferences", headers=h, json={"address": "  Sir ", "timezone": "Europe/London"})
    assert r.json()["address"] == "Sir" and r.json()["timezone"] == "Europe/London"
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"timezone": "Mars/Base"}).status_code == 422
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"address": "<script>"}).status_code == 422
    with Session(engine) as s:
        mine = JarvisMemory(user_id=uid, kind="goal", text="Wants to finish Spring before the interview.")
        theirs = JarvisMemory(user_id=other_id, kind="note", text="Someone else's fact.")
        s.add(mine)
        s.add(theirs)
        s.add(JarvisTurn(session_id=_js(s, uid), user_id=uid, turn_id="t1", role="user", text="hello", audio_seconds=2))
        s.commit()
        s.refresh(mine)
        s.refresh(theirs)
    assert [m["text"] for m in api.get("/api/jarvis/live/memory", headers=h).json()] == [mine.text]
    assert api.put(f"/api/jarvis/live/memory/{theirs.id}", headers=h, json={"text": "x"}).status_code == 404
    assert api.delete(f"/api/jarvis/live/memory/{theirs.id}", headers=h).status_code == 404
    assert api.put(f"/api/jarvis/live/memory/{mine.id}", headers=h, json={"text": "Interview on 10 December."}).json()["text"] \
        == "Interview on 10 December."
    assert api.delete(f"/api/jarvis/live/memory/{mine.id}", headers=h).json() == {"deleted": 1}
    assert api.get("/api/jarvis/live/memory", headers=other).json()[0]["text"] == "Someone else's fact."
    assert [t["text"] for t in api.get("/api/jarvis/live/history", headers=h).json()] == ["hello"]
    assert api.get("/api/jarvis/live/history", headers=other).json() == []
    assert api.delete("/api/jarvis/live/history", headers=h).json() == {"deleted": 1}
    u = api.get("/api/jarvis/live/usage", headers=h).json()
    assert u["voice_seconds"] == 2 and u["voice_limit_seconds"] == 15 * 60  # clearing words never refunds minutes


def test_memory_is_kept_after_a_conversation(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["Keep it short please."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        ws.send_bytes(FRAME)
        ws.send_json({"type": "speech_end"})
        read(ws, lambda e: e["type"] == "turn_end")
        ws.send_json({"type": "end"})
    for _ in range(50):
        with Session(engine) as s:
            facts = s.exec(select(JarvisMemory).where(JarvisMemory.user_id == uid)).all()
            js = s.exec(select(JarvisSession).where(JarvisSession.user_id == uid)).first()
        if facts:
            break
        time.sleep(0.05)
    assert [f.text for f in facts] == ["Likes short answers."]
    assert js.kind == "live" and js.ended_at is not None and js.cost_usd > 0


def test_admin_can_change_the_daily_limits(api):
    with Session(engine) as s:
        admin = User(username=f"jladmin{random.randint(0, 10**9)}", password_hash="x", is_admin=True)
        s.add(admin)
        s.commit()
        s.refresh(admin)
    from app.auth import create_token
    h = {"Authorization": f"Bearer {create_token(admin)}"}
    try:
        r = api.put("/api/admin/jarvis", headers=h, json={"jarvis_daily_voice_minutes": 20, "jarvis_daily_initiations": 3})
        assert r.status_code == 200 and r.json()["settings"]["jarvis_daily_voice_minutes"] == 20
        learner, _ = signup(api)
        u = api.get("/api/jarvis/live/usage", headers=learner).json()
        assert u["voice_limit_seconds"] == 20 * 60 and u["initiation_limit"] == 3
        assert api.put("/api/admin/jarvis", headers=h, json={"jarvis_daily_voice_minutes": 10_000}).status_code == 422
    finally:
        with Session(engine) as s:
            for k in ("jarvis_daily_voice_minutes", "jarvis_daily_initiations"):
                row = s.get(SiteSetting, k)
                if row:
                    s.delete(row)
            a = s.get(User, admin.id)
            a.is_admin = False
            s.add(a)
            s.commit()



# ---------------------------------------------------------------- he leads, and hears reliably (owner, 28 November)


def test_when_they_open_him_he_speaks_first_and_not_again_at_once(api):
    h, uid = signup(api)
    SCRIPT.replies = ["Good evening. How has your day been?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        ws.send_json({"type": "hello", "ticket": ticket(api, h), "tab_id": "t", "greet": False, "open": True, "page": {}})
        got = read(ws, lambda e: e["type"] == "turn_end")
        assert " ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text") == "Good evening. How has your day been?"
        assert "ask how they are" in SCRIPT.prompts[-1]
        ws.send_json({"type": "open"})  # the panel opened again a moment later: no second opener
        ws.send_json({"type": "ping"})
        later = read(ws, lambda e: e["type"] == "pong")
        assert not any(isinstance(e, dict) and e["type"] == "turn_start" for e in later)
    assert "lead it" in live.CONVERSATION_TASK and "follow-up question" in live.CONVERSATION_TASK


def test_a_failed_recognition_is_retried_with_the_same_words(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["What is a list?"]
    SCRIPT.stt_fail_once = True
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        for _ in range(5):
            ws.send_bytes(FRAME)
        ws.send_json({"type": "speech_end"})
        got = read(ws, lambda e: e["type"] == "turn_end")
    assert {"type": "transcript", "text": "What is a list?", "final": True} in got  # understood the first time they said it
    assert SCRIPT.stt_opens == 2 and SCRIPT.stt_appended == len(FRAME) * 10  # a new connection, given the same half second
    assert not any(isinstance(e, dict) and e.get("code") == "stt_failed" for e in got)


def test_speech_without_words_is_reported_as_unclear(api):
    h, uid = signup(api)
    SCRIPT.transcripts = [""]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        ws.send_json({"type": "speech_start"})
        for _ in range(10):
            ws.send_bytes(FRAME)  # one second
        ws.send_json({"type": "speech_end"})
        assert read(ws, lambda e: e["type"] == "unclear")[-1] == {"type": "unclear"}

"""Jarvis live, the conversation itself (specs/jarvis.md, Parts 3, 7, 8, 12 and 13; owner, 28 November, night: OpenAI
Realtime listens and answers in text, Fish Audio speaks). The outside services are replaced through the get_providers
dependency: no test calls OpenAI or Fish Audio."""
import asyncio
import json
import random
import struct
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from starlette.websockets import WebSocketDisconnect

from app import jarvis
from app.config import get_settings
from app.db import engine
from app.jarvis_live import history as jhistory
from app.jarvis_live import navigate as jnavigate
from app.jarvis_live import screen as jscreen
from app.jarvis_live import session as live
from app.jarvis_live.llm import LlmResult, LlmUsage
from app.jarvis_live.tts import TtsError
from app.models import JarvisMemory, JarvisSession, JarvisTurn, SiteSetting, User

FRAME = b"\x01\x00" * 2400  # 0.1 s of PCM at 24 kHz (speech, for the fake)
USAGE = {"input_token_details": {"text_tokens": 100, "audio_tokens": 50}, "output_token_details": {"text_tokens": 20}}


class Script:
    """What the fakes do in one test."""

    def __init__(self):
        self.replies: list[str] = []
        self.word_delay = 0.0
        self.transcripts: list[str] = []
        self.voice_fails = False
        self.voices: list["FakeVoice"] = []
        self.brains: list["FakeBrain"] = []
        self.appended = 0
        self.prompts: list[str] = []  # instructions of each reply asked for ("" = the session's own)
        self.close_delay = 0.0  # Fish Audio taking a moment to close its socket
        self.tool_calls: list[str] = []  # tools the next reply calls
        self.tool_outputs: list[tuple[str, str]] = []
        self.user_texts: list[str] = []
        self.deleted: list[str] = []
        self.notes: list[str] = []  # quiet notes added to the conversation (things that happened on the page)
        self.preamble = ""  # words the model writes before a tool call in the same reply ("Let me take a quick look.")
        self.instruction_updates: list[str] = []
        self.busy = 0  # replies refused with "conversation_already_has_active_response" before one is accepted


SCRIPT = Script()


class FakeLlm:
    """Only memory extraction uses the text model now."""

    def __init__(self):
        self.last = LlmResult()

    async def stream(self, instructions, messages, max_output_tokens=None):
        text = '{"facts": [{"kind": "preference", "text": "Likes short answers."}]}'
        if instructions == live.LATIN_TASK:  # a caption in another script, rewritten in Latin letters
            text = {"ଓପେନ୍ ପାଇଥନ୍": "Open Python", "mujhe loop samajh nahi aaya": "I did not understand the loop."}.get(
                messages[0]["content"], messages[0]["content"])
        self.last = LlmResult(text=text, usage=LlmUsage(100, 0, 20))
        yield text


class FakeBrain:
    """Speaks OpenAI Realtime's event language: speech frames start a turn, a short silence ends it (committed, then
    the transcription), and respond() streams a reply as text deltas, then response.done with usage."""

    SILENCE_TO_END = 5

    def __init__(self):
        self.q: asyncio.Queue = asyncio.Queue()
        self.speaking = False
        self.silence = 0
        self.items = 0
        self.responses = 0
        self.active: str | None = None
        self.cancelled: set[str] = set()
        self.history: list = []
        self.pos_ms = 0  # like OpenAI: positions in the input audio, for speech_started and speech_stopped
        self.voiced_end_ms = 0
        SCRIPT.brains.append(self)

    @property
    def alive(self):
        return True

    async def open(self, instructions, tools, history=None):
        self.instructions, self.tools, self.history = instructions, tools, list(history or [])

    async def events(self):
        while True:
            ev = await self.q.get()
            yield ev
            if ev["type"] == "brain.closed":
                return

    async def append(self, pcm):
        SCRIPT.appended += len(pcm)
        voiced = any(pcm[:8])
        start = self.pos_ms
        self.pos_ms += len(pcm) // 48  # 24 kHz, 16-bit: 48 bytes a millisecond
        if voiced:
            self.silence = 0
            self.voiced_end_ms = self.pos_ms
            if not self.speaking:
                self.speaking = True
                # Like OpenAI: the sound's span starts a little before it (prefix padding) and ends after the pause.
                await self.q.put({"type": "input_audio_buffer.speech_started", "audio_start_ms": max(0, start - 300)})
        elif self.speaking:
            self.silence += 1
            if self.silence >= self.SILENCE_TO_END:
                self.speaking = False
                self.items += 1
                item = f"item_{self.items}"
                await self.q.put({"type": "input_audio_buffer.speech_stopped", "audio_end_ms": self.pos_ms})
                await self.q.put({"type": "input_audio_buffer.committed", "item_id": item})
                text = SCRIPT.transcripts.pop(0) if SCRIPT.transcripts else ""
                await self.q.put({"type": "conversation.item.input_audio_transcription.completed", "item_id": item,
                                  "transcript": text, "usage": {"type": "tokens", "input_tokens": 40, "output_tokens": 10}})

    async def respond(self, instructions=None):
        SCRIPT.prompts.append(instructions or "")
        if SCRIPT.busy:  # like OpenAI when a reply was still starting: an error event, no reply
            SCRIPT.busy -= 1
            await self.q.put({"type": "error", "error": {"type": "invalid_request_error",
                              "code": "conversation_already_has_active_response",
                              "message": "Conversation already has an active response in progress"}})
            return
        self.responses += 1
        rid = f"resp_{self.responses}"
        self.active = rid
        asyncio.get_running_loop().create_task(self._reply(rid))

    async def _reply(self, rid):
        await self.q.put({"type": "response.created", "response": {"id": rid}})
        calls = SCRIPT.tool_calls[:]
        SCRIPT.tool_calls.clear()
        text = (SCRIPT.preamble if calls else (SCRIPT.replies.pop(0) if SCRIPT.replies else "Of course. Here is a short answer for you."))
        for word in text.split(" ") if text else []:
            if rid in self.cancelled:
                break
            if SCRIPT.word_delay:
                await asyncio.sleep(SCRIPT.word_delay)
            await self.q.put({"type": "response.output_text.delta", "response_id": rid, "delta": word + " "})
        for n in calls:  # like OpenAI: the call's item is announced after the text before it
            await self.q.put({"type": "response.output_item.added", "response_id": rid,
                              "item": {"type": "function_call", "name": n if isinstance(n, str) else n[0]}})
        status = "cancelled" if rid in self.cancelled else "completed"
        # a call is a tool name, or (name, arguments) for a tool that takes some
        output = [{"type": "function_call", "name": n if isinstance(n, str) else n[0], "call_id": f"call_{n if isinstance(n, str) else n[0]}",
                   **({} if isinstance(n, str) else {"arguments": json.dumps(n[1])})} for n in calls]
        await self.q.put({"type": "response.done", "response": {"id": rid, "status": status, "usage": USAGE, "output": output}})

    async def say_note(self, text):
        SCRIPT.notes.append(text)

    async def delete_item(self, item_id):
        SCRIPT.deleted.append(item_id)

    async def cancel(self):
        if self.active:
            self.cancelled.add(self.active)

    async def say_user_text(self, text):
        SCRIPT.user_texts.append(text)

    async def tool_output(self, call_id, output):
        SCRIPT.tool_outputs.append((call_id, output))

    async def update_instructions(self, instructions):
        SCRIPT.instruction_updates.append(instructions)

    async def close(self):
        await self.q.put({"type": "brain.closed"})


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


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    app.dependency_overrides[live.get_providers] = lambda: live.Providers(brain=FakeBrain, tts=FakeVoice, llm=FakeLlm)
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
    monkeypatch.setattr(s, "JARVIS_LISTEN", "guarded")  # most tests here describe the guarded layer; see the "openai" ones at the end
    monkeypatch.setattr(s, "JARVIS_DEFAULT_ADDRESS", "")  # no default title, so replies are compared word for word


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


def hello(ws, t, greet=False, page=None, open_=False, phone=False):
    ws.send_json({"type": "hello", "ticket": t, "tab_id": "tab-1", "greet": greet, "open": open_, "page": page or {}, "phone": phone})


SILENCE = b"\x00\x00" * 2400  # 0.1 s of silence


def speak(ws, tenths: int = 10) -> None:
    """The learner talks for tenths x 0.1 s, then is quiet: the fake Realtime connection decides the turn is over."""
    for _ in range(tenths):
        ws.send_bytes(FRAME)
    for _ in range(FakeBrain.SILENCE_TO_END):
        ws.send_bytes(SILENCE)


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


def live_rate() -> int:
    from app.routers.jarvis_live_routes import TICKETS_PER_MINUTE
    return TICKETS_PER_MINUTE


# ---------------------------------------------------------------- greeting and opener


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
    assert " ".join(e["text"] for e in events if e["type"] == "reply_text").startswith("Good evening.")
    assert frames and {f[0] for f in frames} == {1} and [f[1] for f in frames] == list(range(len(frames)))
    assert "signed in" in SCRIPT.prompts[0]  # the greeting's own instructions, with the context package
    assert SCRIPT.brains[0].tools == jarvis.TOOLS + jhistory.TOOLS + jnavigate.TOOLS + jscreen.TOOLS  # LabBox's, history, open, screen
    for _ in range(2):  # a refresh, a second tab, a remount: the same login never greets again
        with api.websocket_connect("/api/jarvis/live/ws") as ws:
            hello(ws, ticket(api, h), greet=True)
            assert read(ws, lambda e: e["type"] == "greeting")[-1] == {"type": "greeting", "spoken": False, "reason": "already greeted"}
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid)).all()
        assert len(rows) == 1 and rows[0].turn_id.startswith(live.GREETING_PREFIX) and rows[0].audio_seconds > 0


def test_when_they_open_him_he_speaks_first_and_not_again_at_once(api):
    h, uid = signup(api)
    SCRIPT.replies = ["Good evening. How has your day been?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), open_=True)
        got = read(ws, lambda e: e["type"] == "turn_end")
        assert " ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text") == "Good evening. How has your day been?"
        assert "first time you meet this person" in SCRIPT.prompts[-1]  # a new learner: the intro (1 December)
        ws.send_json({"type": "open"})  # the panel opened again a moment later: no second opener
        ws.send_json({"type": "ping"})
        later = read(ws, lambda e: e["type"] == "pong")
        assert not any(isinstance(e, dict) and e["type"] == "turn_start" for e in later)
    assert "lead it" in live.CONVERSATION_TASK and "follow-up question" in live.CONVERSATION_TASK


def test_switching_greetings_off_is_respected(api):
    h, _ = signup(api)
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"proactive": False}).json()["proactive"] is False
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), greet=True)
        assert read(ws, lambda e: e["type"] == "greeting")[-1]["reason"] == "turned off"


# ---------------------------------------------------------------- the conversation


def test_openai_hears_the_turn_and_fish_speaks_the_answer(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["What is a JWT?"]
    SCRIPT.replies = ["A JWT is a signed token. The server can check it without a database. Want an example?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 10)  # one second of speech, then quiet: no button, OpenAI decides the turn is over
        got = read(ws, lambda e: e["type"] == "turn_end")
        got += read(ws, lambda e: e["type"] == "usage")
    events = [m for m in got if isinstance(m, dict)]
    assert is_state("processing")(next(e for e in events if e["type"] == "state" and e["name"] == "processing"))
    assert any(e["type"] == "transcript" and e["text"] == "What is a JWT?" for e in events)
    pieces = [e["text"] for e in events if e["type"] == "reply_text"]
    assert pieces == ["A JWT is a signed token.", "The server can check it without a database.", "Want an example?"]
    assert SCRIPT.voices[-1].said == pieces  # Fish Audio got exactly the sentences, one at a time
    heard = next(i for i, e in enumerate(events) if e["type"] == "heard")
    first_reply = next(i for i, e in enumerate(events) if e["type"] == "turn_start")
    assert heard < first_reply  # their line is placed before his answer, the words fill in when they come
    assert SCRIPT.appended == len(FRAME) * 10 + len(SILENCE) * FakeBrain.SILENCE_TO_END  # every frame went to OpenAI
    assert len(SCRIPT.prompts) == 1 and live.SHORT_REPLY in SCRIPT.prompts[0]  # a short reply, asked for this turn alone
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid).order_by(JarvisTurn.id)).all()
        by_role = {r.role: r for r in rows}
        assert 1.0 <= by_role["user"].audio_seconds <= 1.6 and by_role["user"].text == "What is a JWT?"  # speech plus the pause that ended it
        assert abs(by_role["jarvis"].audio_seconds - 0.9) < 0.01 and by_role["jarvis"].tts_bytes > 0
        assert by_role["jarvis"].cost_usd > 0 and by_role["user"].cost_usd > 0  # OpenAI's reply and the captions both cost


def test_talking_over_him_stops_him_at_once_and_no_stale_audio_follows(api):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.03
    SCRIPT.close_delay = 0.4  # the cancel can land while the reply closes its voice (seen on a real call)
    SCRIPT.replies = [" ".join(f"Sentence number {i} is here and it goes on." for i in range(30)), "Yes, of course."]
    SCRIPT.transcripts = ["Tell me everything.", "Wait, one question."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 5)
        before = []
        while not any(isinstance(m, tuple) for m in before):  # he is speaking: audio has started
            before.append(_one(ws))
        for _ in range(3):
            ws.send_bytes(FRAME)  # the learner talks over him, and keeps talking
        before += read(ws, lambda e: e["type"] == "duck")
        _voice(ws, 0.5)  # the page hears half a second of a human voice
        before += read(ws, lambda e: e["type"] == "barge_in")
        for _ in range(FakeBrain.SILENCE_TO_END):
            ws.send_bytes(SILENCE)
        after = read(ws, lambda e: e["type"] == "turn_end")
    turn1 = [e for e in before if isinstance(e, dict) and e["type"] == "turn_start"][0]["turn"]
    assert all(not (isinstance(m, dict) and m.get("turn") == turn1) and not (isinstance(m, tuple) and m[0] == turn1)
               for m in after), "nothing from the interrupted turn may arrive after the interruption"
    assert [e["text"] for e in after if isinstance(e, dict) and e["type"] == "reply_text"] == ["Yes, of course."]
    assert "resp_1" in SCRIPT.brains[0].cancelled  # OpenAI's reply was cancelled too
    kinds = [e["type"] for e in before if isinstance(e, dict)]
    assert kinds.index("duck") < kinds.index("barge_in")  # his voice dipped at the first sound, then he stopped
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "jarvis").order_by(JarvisTurn.id)).all()
        assert [r.interrupted for r in rows] == [True, False]
        assert len(rows[0].text) < 200  # only what was said before the interruption is kept


def test_his_own_voice_from_the_speakers_is_not_taken_for_the_learner(api):
    h, uid = signup(api)
    SCRIPT.replies = ["The loop stops when the list is empty. Shall we try one?", "Should not be spoken."]
    SCRIPT.transcripts = ["What stops the loop?", "the loop stops when the list is empty"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 5)
        read(ws, lambda e: e["type"] == "turn_end")
        speak(ws, 5)  # the microphone picks up his last sentence from the speakers
        ws.send_json({"type": "ping"})
        later = read(ws, lambda e: e["type"] == "pong")
    assert not any(isinstance(e, dict) and e.get("type") == "transcript" and "list is empty" in e["text"] for e in later)
    assert live.is_echo("the loop stops when the list is empty", "The loop stops when the list is empty. Shall we try one?")
    assert not live.is_echo("what is a list", "The loop stops when the list is empty.")
    # A real reply from the owner's conversation: their own short questions share his words, not his word order.
    long_reply = ("Sir, since you're not inside a lab right now, the easiest on-ramp is a small, low-pressure warm-up: open "
                  "JavaScript from zero and pick the chapter again, then try the mini exercise on what you can do now. If "
                  "you want, start by writing one tiny program. Do you want to start with that, Sir?")
    for theirs in ["What do you say?", "What do you suggest?", "Okay, what is the easiest one?", "Can you explain it?"]:
        assert not live.is_echo(theirs, long_reply), theirs
    assert live.is_echo("the easiest on ramp is a small low pressure warm up", long_reply)


def _talk_over_him(ws, reply_words: int = 0):
    """Starts a long reply and waits until his voice is playing."""
    read(ws, is_state("listening"))
    speak(ws, 8)
    got = []
    while not any(isinstance(m, tuple) for m in got):
        got.append(_one(ws))
    return got


def _voice(ws, seconds: float) -> None:
    """What the page reports: slices of 20 ms that sounded like a human voice (pitch), five to a message."""
    for _ in range(round(seconds / 0.1)):
        ws.send_json({"type": "voice", "n": 5})


def _quick_sound(ws, tenths: int = 2):
    """A short sound (a chair, hair on the microphone): a moment of noise, then quiet."""
    for _ in range(tenths):
        ws.send_bytes(FRAME)
    for _ in range(FakeBrain.SILENCE_TO_END):
        ws.send_bytes(SILENCE)


def test_a_noise_over_his_voice_only_dips_it_and_he_goes_on(api):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.06
    SCRIPT.replies = [" ".join(f"Part {i} of a long answer goes here." for i in range(3))]  # within an ordinary reply's length
    SCRIPT.transcripts = ["Loops, please.", ""]  # the chair: no words
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        _talk_over_him(ws)
        _quick_sound(ws)
        got = read(ws, lambda e: e["type"] == "turn_end")
    kinds = [e["type"] for e in got if isinstance(e, dict)]
    assert "duck" in kinds and "unduck" in kinds and "barge_in" not in kinds and "unclear" not in kinds
    assert SCRIPT.deleted == ["item_2"]  # the noise left the conversation
    assert len(SCRIPT.prompts) == 1  # and nobody asked him to answer it
    with Session(engine) as s:
        row = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "jarvis")).one()
        assert not row.interrupted and row.text.endswith("Part 2 of a long answer goes here.")


def test_a_long_rustle_without_a_voice_does_not_stop_him(api):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.02
    SCRIPT.replies = [" ".join(f"Line {i} of the answer." for i in range(20))]
    SCRIPT.transcripts = ["Go on.", ""]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        _talk_over_him(ws)
        _quick_sound(ws, 9)  # almost a second of hair on the microphone: loud, but no pitch, so no voice reports
        got = read(ws, lambda e: e["type"] == "turn_end")
    kinds = [e["type"] for e in got if isinstance(e, dict)]
    assert "duck" in kinds and "unduck" in kinds and "barge_in" not in kinds


def test_a_short_okay_while_he_talks_does_not_stop_him(api):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.02
    SCRIPT.replies = [" ".join(f"Step {i} of the plan comes now." for i in range(12))]
    SCRIPT.transcripts = ["What is the plan?", "Okay."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        _talk_over_him(ws)
        _quick_sound(ws, 3)
        got = read(ws, lambda e: e["type"] == "turn_end")
    kinds = [e["type"] for e in got if isinstance(e, dict)]
    assert "unduck" in kinds and "barge_in" not in kinds
    assert SCRIPT.deleted == [] and len(SCRIPT.prompts) == 1  # kept in the conversation, but no reply to it
    with Session(engine) as s:
        assert [r.text for r in s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "user")
                                       .order_by(JarvisTurn.id)).all()] == ["What is the plan?", "Okay."]


def test_a_short_word_over_him_that_is_speech_stops_him(api):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.02
    SCRIPT.replies = [" ".join(f"Point {i} is here." for i in range(30)), "Sure, stopping."]
    SCRIPT.transcripts = ["Go on.", "Stop."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        _talk_over_him(ws)
        _quick_sound(ws, 3)  # too short for the timer: the word itself decides
        got = read(ws, lambda e: e["type"] == "barge_in")
        got += read(ws, lambda e: e["type"] == "reply_text" and e["text"] == "Sure, stopping.")
    assert any(isinstance(e, dict) and e["type"] == "transcript" and e["text"] == "Stop." for e in got)


def test_words_too_many_for_the_sound_are_taken_for_noise(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["Hey Jarvis, main Python mein ek project shuru karna chahta hoon. Tumhare paas koi resource hai?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        _quick_sound(ws, 1)  # a tenth of a second of sound (with the pause after it, 0.6 s): not 16 words
        got = read(ws, lambda e: e["type"] == "heard_none")
        got += read(ws, is_state("listening"))
    assert "item_1" in SCRIPT.deleted and "resp_1" in SCRIPT.brains[0].cancelled
    assert not any(isinstance(e, dict) and e["type"] in ("transcript", "turn_start") for e in got)
    assert live.is_invented("let's start with Python, Java, and JavaScript, then Spring Boot", 1.6)
    assert not live.is_invented("What do you suggest for tonight?", 2.0)


def test_a_short_noise_while_he_is_quiet_gets_no_reply(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["you"]  # what speech recognition often writes for a creak
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        _quick_sound(ws)
        got = read(ws, lambda e: e["type"] == "heard_none")  # the words came back: noise
        got += read(ws, is_state("listening"))
        ws.send_json({"type": "ping"})
        got += read(ws, lambda e: e["type"] == "pong")
    # His reply was asked for at once (no delay for real speech), then cancelled before a word of it reached them.
    assert "item_1" in SCRIPT.deleted and "resp_1" in SCRIPT.brains[0].cancelled
    assert not any(isinstance(e, dict) and e["type"] in ("transcript", "turn_start", "reply_text") for e in got)
    assert not any(isinstance(e, tuple) for e in got)  # not a sound of his voice


def test_talking_while_the_browser_still_plays_him_stops_him(api):
    h, uid = signup(api)
    SCRIPT.replies = ["A short answer.", "Yes?"]
    SCRIPT.transcripts = ["Hello.", "Wait, I have a question about that."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        read(ws, lambda e: e["type"] == "turn_end")  # done here, but his audio arrived faster than it plays
        ws.send_json({"type": "playing", "on": True})
        for _ in range(3):
            ws.send_bytes(FRAME)
        got = read(ws, lambda e: e["type"] == "duck")
        _voice(ws, 0.6)
        got += read(ws, lambda e: e["type"] == "barge_in")  # the browser is told to silence him
    assert any(isinstance(e, dict) and e["type"] == "duck" for e in got)


def test_he_says_sir_in_the_greeting_then_in_every_second_reply_never_opening_one(api):
    h, uid = signup(api)
    api.put("/api/jarvis/live/preferences", headers=h, json={"address": "Sir"})
    SCRIPT.replies = ["Good evening, Sir. How has your day been?", "That's fair, Sir. Shall we keep it light?",
                      "Sir, I would start with arrays.", "It takes ten minutes, Sir, at most.", "Good choice, Sir.",
                      "Happy to help, Sir. Anything else, Sir?"]
    SCRIPT.transcripts = ["Hi.", "Tired.", "What next?", "How long?", "Okay.", "Thanks."]
    said = []
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        for _ in range(6):
            speak(ws, 8)
            got = read(ws, lambda e: e["type"] == "turn_end")
            said.append(" ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"))
    assert said == ["Good evening, Sir. How has your day been?", "That's fair. Shall we keep it light?",
                    "I would start with arrays, Sir.", "It takes ten minutes, at most.", "Good choice, Sir.",
                    "Happy to help. Anything else?"]
    assert live.without_title("Given your plan, Sir, start small.", "Sir") == "Given your plan, start small."
    assert live.without_title("And there it begins. Sir.", "Sir") == "And there it begins."  # "Sir." alone
    assert live.without_title("Shall we? Sir.", "Sir") == "Shall we?"


def test_maam_follows_the_same_rules_as_sir(api):
    """Owner, 2 December: Jarvis asks "Sir or Ma'am?" once. Ma'am, in any of the model's spellings, is paced like Sir."""
    h, uid = signup(api)
    api.put("/api/jarvis/live/preferences", headers=h, json={"address": "Ma'am"})
    SCRIPT.replies = ["Good evening, Ma\u2019am. How has your day been?", "That's fair, ma'am. Shall we keep it light?",
                      "Maam, I would start with arrays.", "It takes ten minutes, Ma'am, at most."]
    SCRIPT.transcripts = ["Hi.", "Tired.", "What next?", "How long?"]
    said = []
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        for _ in range(4):
            speak(ws, 8)
            got = read(ws, lambda e: e["type"] == "turn_end")
            said.append(" ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"))
    assert said == ["Good evening, Ma'am. How has your day been?", "That's fair. Shall we keep it light?",
                    "I would start with arrays, Ma'am.", "It takes ten minutes, at most."]
    assert live.without_title("Shall we? Ma'am.", "Ma'am") == "Shall we?"
    assert live.with_title("Ready?", "Ma'am") == "Ready, Ma'am?"
    assert live.same_title("Thanks, sir.", "Sir") == "Thanks, sir."  # only Ma'am's spellings are touched


def test_how_to_address_them_is_asked_once(api):
    """The one-time "Sir or Ma'am?" card: not asked yet for a new account; any answer, "Not now", or setting "Call me"
    in his settings, and it is never asked again. The greeting's examples follow the choice (he copies them)."""
    from app.jarvis_live import greeting
    from app.jarvis_live.context import ContextPackage

    for answer, address in (({"address": "Ma'am"}, "Ma'am"), ({"address": "Sir"}, "Sir"), ({"address": "Meera"}, "Meera"),
                            ({"address_asked": True}, None), ({"clear_address": True}, None)):
        h, _ = signup(api)
        first = api.get("/api/jarvis/live/status", headers=h).json()["preferences"]
        assert first["address"] is None and first["address_asked"] is False
        r = api.put("/api/jarvis/live/preferences", headers=h, json=answer).json()
        assert r["address"] == address and r["address_asked"] is True
        assert api.get("/api/jarvis/live/preferences", headers=h).json()["address_asked"] is True
    # Changing other settings later does not count as an answer
    h, _ = signup(api)
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"chattiness": "quiet"}).json()["address_asked"] is False

    ctx = ContextPackage(name="", address="Ma'am", local_time=None, period="evening", text="")
    said = greeting.instructions(ctx)
    assert ", Sir." not in said and "Good evening, Ma'am." in said
    assert ", Sir." in greeting.instructions(ContextPackage(name="", address="Sir", local_time=None, period="evening", text=""))


def test_a_request_for_an_explanation_gets_a_long_reply_and_small_talk_a_short_one(api):
    h, uid = signup(api)
    SCRIPT.replies = ["The short one, never heard.", "A JWT is a signed token. The server checks the signature. It needs no lookup.",
                      "Glad it helped. Shall we try one?"]
    SCRIPT.transcripts = ["Explain what a JWT is, in detail.", "Thanks."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        first = read(ws, lambda e: e["type"] == "turn_end")
        speak(ws, 8)
        second = read(ws, lambda e: e["type"] == "turn_end")
    spoken = lambda got: [e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"]
    assert " ".join(spoken(first)) == "A JWT is a signed token. The server checks the signature. It needs no lookup."
    assert " ".join(spoken(second)) == "Glad it helped. Shall we try one?"
    assert live.SHORT_REPLY in SCRIPT.prompts[0] and live.LONG_REPLY in SCRIPT.prompts[1]  # asked short, then swapped
    assert live.SHORT_REPLY in SCRIPT.prompts[2]
    assert "resp_1" in SCRIPT.brains[0].cancelled  # the short one was cancelled before a word of it was spoken
    assert live.wants_detail("Why do we need variables?") and live.wants_detail("isko samjhao")
    assert not live.wants_detail("I'm a bit tired today.") and not live.wants_detail("Okay.")


SCREEN = {
    "page": {"path": "/labs/python-basics", "view": "lab"},
    "lab": {"lab": "Python from zero", "chapter": "Chapter 3: Loops", "step": "Step 2 of 6: A first loop", "mode": "action"},
    "editor": {"path": "ch03/loop.py", "unsaved": True, "cursor": {"line": 4, "column": 9},
               "content": "for n in range(3):\n    prnt(n)\nAPI_KEY = 'sk-abcdefghijklmnopqrstuvwx'\n"},
    "files": [{"path": ".env", "content": "OPENAI_API_KEY=sk-zyxwvutsrqponmlkjihgfedc"}],
    "terminals": [{"active": True, "lines": ["$ python ch03/loop.py", "NameError: name 'prnt' is not defined",
                                             "$ export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123"]}],
}


def test_he_looks_at_their_screen_and_secrets_never_reach_him(api):
    h, uid = signup(api)
    SCRIPT.tool_calls = ["get_screen"]
    SCRIPT.replies = ["Line two says prnt instead of print."]
    SCRIPT.transcripts = ["What is wrong with this?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        asked = read(ws, lambda e: e["type"] == "screen_request")[-1]
        assert asked["what"] == "screen"
        ws.send_json({"type": "screen", "id": asked["id"], "data": SCREEN})
        got = read(ws, lambda e: e["type"] == "reply_text")
    names = {t["name"] for t in SCRIPT.brains[0].tools}
    assert {"get_screen", "get_terminal"} <= names  # offered: they allow it (the default)
    call_id, out = SCRIPT.tool_outputs[0]
    assert call_id == "call_get_screen"
    assert "ch03/loop.py" in out and "prnt(n)" in out and "NameError" in out and '"line": 4' in out
    for secret in ("sk-abcdefghijklmnopqrstuvwx", "sk-zyxwvutsrqponmlkjihgfedc", "ghp_abcdefghijklmnopqrstuvwxyz0123"):
        assert secret not in out
    assert "[hidden]" in out and "hidden: this file usually holds secrets" in out
    assert got[-1]["text"] == "Line two says prnt instead of print."
    assert live.SHORT_REPLY in SCRIPT.prompts[-1]  # the reply after the look keeps the reply's length


def test_with_the_screen_switched_off_he_cannot_see_it(api):
    h, uid = signup(api)
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"screen": False}).json()["screen"] is False
    SCRIPT.tool_calls = ["get_screen"]  # even if the model asks anyway
    SCRIPT.replies = ["I cannot see your screen, but tell me what it says."]
    SCRIPT.transcripts = ["What is on my screen?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "reply_text")
    assert not {"get_screen", "get_terminal"} & {t["name"] for t in SCRIPT.brains[0].tools}
    assert not any(isinstance(e, dict) and e["type"] == "screen_request" for e in got)
    assert "switched off" in SCRIPT.tool_outputs[0][1]
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"screen": True}).json()["screen"] is True


def test_a_page_that_does_not_answer_leaves_him_without_the_screen(api, monkeypatch):
    monkeypatch.setattr(live, "PAGE_WAIT", 0.2)
    h, uid = signup(api)
    SCRIPT.tool_calls = ["get_terminal"]
    SCRIPT.replies = ["I could not see your terminal just now. What did it print?"]
    SCRIPT.transcripts = ["What does my terminal say?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        asked = read(ws, lambda e: e["type"] == "screen_request")[-1]
        assert asked["what"] == "terminal"
        got = read(ws, lambda e: e["type"] == "reply_text")  # no answer from the page: he goes on without it
    assert "did not answer" in SCRIPT.tool_outputs[0][1]
    assert got[-1]["text"].startswith("I could not see your terminal")


def test_secrets_are_hidden_from_everything_he_sees():
    r = jscreen.redact
    assert r("OPENAI_API_KEY=sk-abcdefghijklmnop1234") == "OPENAI_API_KEY=[hidden]"
    assert r('password: "hunter2hunter2"') == 'password: "[hidden]"'
    assert r("Authorization: Bearer abcdefghijklmnopqrstuvwxyz123") == "Authorization: Bearer [hidden]"
    assert r("token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTYifQ.abcdefghijklmnop") == "token [hidden]"
    assert r("aws AKIAABCDEFGHIJKLMNOP done") == "aws [hidden] done"
    assert r("print(total)  # the token count is 5") == "print(total)  # the token count is 5"  # prose stays
    assert jscreen.secret_file(".env") and jscreen.secret_file("app/.env.local") and not jscreen.secret_file("main.py")
    huge = {"editor": {"path": "a.py", "content": "x = 1\n" * 10_000}}
    assert len(jscreen.describe(huge, "get_screen")) < jscreen.MAX_CHARS + 400


def test_he_looks_up_what_they_did_and_answers_from_it(api):
    h, uid = signup(api)
    SCRIPT.tool_calls = ["get_activity", "get_lab_history"]
    SCRIPT.replies = ["Nothing yet this week. Shall we start with chapter one?"]
    SCRIPT.transcripts = ["What did I do this week?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "reply_text")
    (c1, out1), (c2, out2) = SCRIPT.tool_outputs
    assert c1 == "call_get_activity" and out1.startswith("Nothing recorded on LabBox in the last 7 days")
    assert c2 == "call_get_lab_history" and out2 == "They have not started a lab yet."
    assert got[-1]["text"].startswith("Nothing yet this week.")


def _note(ws, kind, text, failing=None):
    ws.send_json({"type": "note", "kind": kind, "text": text, **({"failing": failing} if failing is not None else {})})


def _settle(ws):
    ws.send_json({"type": "ping"})
    return read(ws, lambda e: e["type"] == "pong")


def test_live_notes_reach_him_quietly_and_without_secrets(api, monkeypatch):
    monkeypatch.setattr(live, "NOTE_GAP", 0.0)
    h, uid = signup(api)
    api.put("/api/jarvis/live/preferences", headers=h, json={"chattiness": "quiet"})  # notes alone: he only listens
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        _note(ws, "command", "In the terminal, `export OPENAI_API_KEY=sk-abcdefghijklmnopqrstuv && python app.py` failed: NameError: name 'prnt' is not defined")
        _note(ws, "chapter", "They opened Python from zero, chapter 3 of 19: \"Loops\".")
        _note(ws, "gossip", "not a kind of note")
        got = _settle(ws)
    assert len(SCRIPT.notes) == 2 and SCRIPT.notes[0].startswith("[LabBox, ")
    assert "NameError" in SCRIPT.notes[0] and "sk-abcdefghijklmnopqrstuv" not in SCRIPT.notes[0] and "[hidden]" in SCRIPT.notes[0]
    assert "chapter 3 of 19" in SCRIPT.notes[1]
    assert SCRIPT.prompts == [] and not any(isinstance(e, dict) and e["type"] == "turn_start" for e in got)  # quiet


def test_after_a_second_failed_check_on_a_task_he_offers_help_once(api, monkeypatch, lead):
    monkeypatch.setattr(live, "NOTE_GAP", 0.0)
    h, uid = signup(api)
    SCRIPT.replies = ["That one again. Want a hint?"]
    fail = 'They pressed Check in Python from zero, chapter 2: 0 of 1 tasks passing. "loop.py: count to three" failed: Expected 3 lines, got 2.'
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        _note(ws, "check", fail, ["count_to_three"])
        _settle(ws)
        assert SCRIPT.prompts == []  # once is just a try
        _note(ws, "check", fail, ["count_to_three"])
        got = read(ws, lambda e: e["type"] == "turn_end")
        _note(ws, "check", fail, ["count_to_three"])  # a third time: he has offered already
        _settle(ws)
    assert len(SCRIPT.prompts) == 1 and 'failed again on the same task ("loop.py: count to three")' in SCRIPT.prompts[0]
    assert " ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text") == "That one again. Want a hint?"
    assert len(SCRIPT.notes) == 3


def test_a_pass_in_between_starts_the_count_over_and_the_switches_are_respected(api, monkeypatch, lead):
    monkeypatch.setattr(live, "NOTE_GAP", 0.0)
    h, uid = signup(api)
    SCRIPT.replies = ["Nicely done. On to the next one?"]
    fail = 'They pressed Check: 0 of 2 tasks passing. "a.py: add" failed: wrong sum.'
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        _note(ws, "check", fail, ["add"])
        _note(ws, "check", "They pressed Check: 1 of 2 tasks passing.", [])  # passed in between: he says so
        read(ws, lambda e: e["type"] == "turn_end")
        _note(ws, "check", fail, ["add"])
        _settle(ws)
        assert len(SCRIPT.prompts) == 1 and "Check has just passed" in SCRIPT.prompts[0]  # no "failed again": it started over
        api.put("/api/jarvis/live/preferences", headers=h, json={"chattiness": "quiet"})
        import time as _t
        _t.sleep(0.3)
        _note(ws, "check", fail, ["add"])  # the second failure in a row, but they asked him to speak only when spoken to
        _settle(ws)
        assert len(SCRIPT.prompts) == 1 and len(SCRIPT.notes) == 4
        api.put("/api/jarvis/live/preferences", headers=h, json={"screen": False})
        _note(ws, "check", fail, ["add"])  # notes are part of what he sees of their page: off means off
        _settle(ws)
    assert len(SCRIPT.notes) == 4


@pytest.fixture
def lead(monkeypatch):
    """Jarvis leads, on a short clock: he considers speaking up every 50 ms, right after the last words; the quiet-time
    moments are far away unless a test brings one close."""
    monkeypatch.setattr(live, "INITIATIVE_TICK", 0.05)
    s = get_settings()
    for name, value in (("JARVIS_MOMENT_GAP", 0), ("JARVIS_STUCK_SECONDS", 9999), ("JARVIS_TIP_SECONDS", 9999),
                        ("JARVIS_BREAK_MINUTES", 9999)):
        monkeypatch.setattr(s, name, value)
    monkeypatch.setattr(live.LiveSession, "chattiness_at", 0.0)
    return s


def _lead_ws(api, h, page=None):
    ws_cm = api.websocket_connect("/api/jarvis/live/ws")
    ws = ws_cm.__enter__()
    hello(ws, ticket(api, h), page=page)
    read(ws, is_state("listening"))
    return ws_cm, ws


def test_a_reply_in_several_text_parts_is_spoken_whole_and_a_repeat_is_not():
    """Owner's tests, 29 November: once the model wrote a greeting twice (two text parts), and once a reply went on in a
    second part, which a first filter cut ("... so it can reuse instructions")."""
    t = live.Turn(number=1, turn_id="t")
    said = []
    for out, content, delta in [(0, 0, "Good evening, Meera. "), (0, 0, "Shall we go on?"), (1, 0, "Good evening, Meera. "),
                                (1, 0, "Shall we carry on with the chapter?"), (2, 0, "And one more thing to see.")]:
        piece = live.LiveSession._text_part(t, {"delta": delta, "output_index": out, "content_index": content})
        if piece is not None:
            said.append(piece)
            t.full += piece
    assert "".join(said) == "Good evening, Meera. Shall we go on? And one more thing to see."


def test_the_chapter_they_were_in_when_he_connected_gets_no_intro_but_a_new_one_does(api, lead, monkeypatch):
    monkeypatch.setattr(live, "NOTE_GAP", 0.0)
    h, uid = signup(api)
    SCRIPT.replies = ["Chapter two is decisions: if and else. Shall I sketch it?"]
    cm, ws = _lead_ws(api, h, page={"lab": "python-basics", "chapter": "01-first-program", "step": 0})
    ws.send_json({"type": "note", "kind": "chapter", "lab": "python-basics", "chapter": "01-first-program",
                  "text": 'They opened Python from zero, chapter 1 of 19: "Your first program", at step 1 of 17.'})
    import time as _t
    _t.sleep(0.4)
    _settle(ws)
    assert SCRIPT.prompts == []  # where they were: the greeting covers it
    ws.send_json({"type": "note", "kind": "chapter", "lab": "python-basics", "chapter": "02-making-decisions",
                  "text": 'They opened Python from zero, chapter 2 of 19: "Making decisions", at step 1 of 15.'})
    read(ws, lambda e: e["type"] == "turn_end")
    cm.__exit__(None, None, None)
    assert len(SCRIPT.prompts) == 1 and 'chapter 2 of 19: "Making decisions"' in SCRIPT.prompts[0]


def test_he_introduces_a_chapter_they_open_without_being_asked(api, lead, monkeypatch):
    monkeypatch.setattr(live, "NOTE_GAP", 0.0)
    h, uid = signup(api)
    SCRIPT.replies = ["Chapter three is loops: doing a thing many times without writing it many times. Shall I sketch it first?"]
    cm, ws = _lead_ws(api, h)
    _note(ws, "chapter", 'They opened Python from zero, chapter 2 of 19: "Making decisions".')  # the page settling: no intro
    _note(ws, "chapter", 'They opened Python from zero, chapter 3 of 19: "Loops".')
    got = read(ws, lambda e: e["type"] == "turn_end")
    cm.__exit__(None, None, None)
    assert len(SCRIPT.prompts) == 1 and 'they have just opened Python from zero, chapter 3 of 19: "Loops"' in SCRIPT.prompts[0]
    spoken = [e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"]
    assert spoken == ["Chapter three is loops: doing a thing many times without writing it many times.", "Shall I sketch it first?"]
    assert live.SHORT_REPLY in SCRIPT.prompts[0]
    assert any(isinstance(e, dict) and e["type"] == "turn_start" and e["turn_id"].startswith("i-") for e in got)


def test_when_they_seem_stuck_he_checks_in_once_until_they_move_again(api, lead):
    lead.JARVIS_STUCK_SECONDS = 0.3
    h, uid = signup(api)
    SCRIPT.replies = ["Still on step three, I see. Want a hint on the loop?", "Here again. Shall I explain the step?"]
    cm, ws = _lead_ws(api, h, page={"lab": "python-basics", "chapter": "02-making-decisions", "step": 2})
    read(ws, lambda e: e["type"] == "turn_end")
    import time as _t
    _t.sleep(0.8)
    _settle(ws)
    assert len(SCRIPT.prompts) == 1 and "without typing, moving on or" in SCRIPT.prompts[0]  # once per quiet stretch
    ws.send_json({"type": "activity", "kind": "click"})  # they move again: a new stretch may get a new check-in
    read(ws, lambda e: e["type"] == "turn_end")
    cm.__exit__(None, None, None)
    assert len(SCRIPT.prompts) == 2


def test_never_while_typing_or_with_the_page_hidden_and_welcome_back_after_being_away(api, lead, monkeypatch):
    monkeypatch.setattr(live, "AWAY_RETURN", 0.3)
    h, uid = signup(api)
    SCRIPT.replies = ["Welcome back. You were on chapter two, shall we carry on?"]
    cm, ws = _lead_ws(api, h)
    ws.send_json({"type": "activity", "kind": "typing"})
    _note(ws, "chapter", 'They opened Python from zero, chapter 2 of 19: "Making decisions".')
    import time as _t
    _t.sleep(0.4)
    _settle(ws)
    assert SCRIPT.prompts == []  # they are typing: he waits (the moment is kept for a while)
    ws.send_json({"type": "presence", "visible": False, "focused": False})
    _t.sleep(16)  # typing quiet has passed, but the page is hidden
    _settle(ws)
    assert SCRIPT.prompts == []
    ws.send_json({"type": "presence", "visible": True, "focused": True})  # back after "a while" (0.3 s here)
    read(ws, lambda e: e["type"] == "turn_end")
    cm.__exit__(None, None, None)
    assert "come back to LabBox after being away" in SCRIPT.prompts[0]


def test_tips_and_breaks_only_when_leading(api, lead):
    lead.JARVIS_TIP_SECONDS = 0.3
    lead.JARVIS_BREAK_MINUTES = 0.02  # 1.2 s
    h, uid = signup(api)
    SCRIPT.replies = ["A quick tip: print inside the loop to watch it run. Want to try?", "Ninety minutes in, Sir. A short break?"]
    cm, ws = _lead_ws(api, h)
    ws.send_json({"type": "activity", "kind": "click"})  # working
    read(ws, lambda e: e["type"] == "turn_end")
    import time as _t
    read(ws, lambda e: e["type"] == "turn_end")  # the break, once he has been at it "long enough" (1.2 s here)
    cm.__exit__(None, None, None)
    assert "Say something" in SCRIPT.prompts[0] and "genuinely useful" in SCRIPT.prompts[0]
    assert "suggest a short break" in SCRIPT.prompts[1]
    h2, _ = signup(api)
    api.put("/api/jarvis/live/preferences", headers=h2, json={"chattiness": "normal"})
    SCRIPT.prompts.clear()
    cm, ws = _lead_ws(api, h2)
    ws.send_json({"type": "activity", "kind": "click"})
    _t.sleep(1.6)
    _settle(ws)
    cm.__exit__(None, None, None)
    assert SCRIPT.prompts == []  # normal: events only, no tips, no break talk


def test_he_opens_the_chapter_they_ask_for_and_says_where(api):
    from app.labs import get_lab
    lab = get_lab("python-basics")
    h, uid = signup(api)
    SCRIPT.tool_calls = [("open_in_labbox", {"chapter": "2", "step": "1"})]
    SCRIPT.replies = ["Done, you are at the start of chapter two."]
    SCRIPT.transcripts = ["Open chapter two."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), page={"lab": lab.id, "chapter": lab.chapters[0].id, "step": 4})
        read(ws, is_state("listening"))
        speak(ws, 8)
        go = read(ws, lambda e: e["type"] == "navigate")[-1]
        assert (go["lab"], go["chapter"], go["step"]) == (lab.id, lab.chapters[1].id, 0)
        ws.send_json({"type": "navigated", "id": go["id"], "ok": True})
        ws.send_json({"type": "page", "page": {"lab": lab.id, "chapter": lab.chapters[1].id, "step": 0}})  # it has loaded
        got = read(ws, lambda e: e["type"] == "reply_text")
    out = SCRIPT.tool_outputs[0][1]
    assert out.startswith(f'Opened: Python from zero, chapter 2 "{lab.chapters[1].title}", step 1')
    assert "It is on their screen now." in out  # he waited for the page to say so before going on
    assert any("Their screen now shows Python from zero, chapter 2" in n for n in SCRIPT.notes)  # and he was told
    assert got[-1]["text"] == "Done, you are at the start of chapter two."


def test_he_points_at_lines_and_buttons_and_the_marks_are_never_spoken(api):
    h, uid = signup(api)
    SCRIPT.replies = ["Look at [[line 2]] of your file, it says prnt instead of print. "
                      "Then press [[check]] and tell me what it says."]
    SCRIPT.transcripts = ["What is wrong?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "turn_end")
    pieces = [e for e in got if isinstance(e, dict) and e["type"] == "reply_text"]
    # each mark is said as its words ("line 2", "Check") and pointed at with its sentence
    assert [p["text"] for p in pieces] == ["Look at line 2 of your file, it says prnt instead of print.", "Then press Check and tell me what it says."]
    assert pieces[0]["points"] == [{"kind": "line", "from": 2, "to": 2}] and pieces[1]["points"] == [{"kind": "ui", "name": "check"}]
    assert not any("[[" in said for said in SCRIPT.voices[-1].said)  # Fish never hears a mark
    assert live.pointing.INSTRUCTIONS in SCRIPT.prompts[0]  # he is told how to point (they let him see their page)
    with Session(engine) as s:
        row = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "jarvis")).one()
        assert "[[" not in row.text and row.text.startswith("Look at line 2 of your file")


def test_without_the_screen_switch_there_is_no_pointing(api):
    h, uid = signup(api)
    api.put("/api/jarvis/live/preferences", headers=h, json={"screen": False})
    SCRIPT.replies = ["I think [[line 2]] has a typo in it."]
    SCRIPT.transcripts = ["What is wrong?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "turn_end")
    pieces = [e for e in got if isinstance(e, dict) and e["type"] == "reply_text"]
    assert [p["text"] for p in pieces] == ["I think line 2 has a typo in it."] and "points" not in pieces[0]  # said, not pointed at
    assert live.pointing.INSTRUCTIONS not in SCRIPT.prompts[0]


def test_he_never_says_let_me_check_before_looking_something_up(api):
    h, uid = signup(api)
    SCRIPT.preamble = "Let me take a quick look at your progress first. "
    SCRIPT.tool_calls = ["get_progress"]
    SCRIPT.replies = ["You have not started a lab yet. Shall we pick one together?"]
    SCRIPT.transcripts = ["How far am I?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "reply_text" and e["text"].startswith("You have not started"))
    said = [e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"]
    assert not any("quick look" in t for t in said)  # the narration before the lookup was never spoken
    assert not any("quick look" in t for t in SCRIPT.voices[0].said) if SCRIPT.voices else True


def test_a_plain_reply_still_speaks_its_first_sentence(api):
    h, uid = signup(api)
    SCRIPT.replies = ["Yes."]
    SCRIPT.transcripts = ["Is that right?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "turn_end")
    assert [e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"] == ["Yes."]


def test_his_tools_are_answered_by_labbox_and_he_then_replies(api):
    h, uid = signup(api)
    SCRIPT.tool_calls = ["get_progress"]
    SCRIPT.replies = ["You have not started a lab yet. Shall I suggest one?"]
    SCRIPT.transcripts = ["How far am I?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 5)
        got = read(ws, lambda e: e["type"] == "reply_text")
    assert SCRIPT.tool_outputs and SCRIPT.tool_outputs[0][0] == "call_get_progress" and "Labs" in SCRIPT.tool_outputs[0][1]
    assert got[-1]["text"].startswith("You have not started a lab yet.")


def test_a_dropped_openai_connection_comes_back_with_the_conversation(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["What is a loop?", "And a list?"]
    SCRIPT.replies = ["A loop repeats code. Want an example?", "A list holds items in order."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 5)
        read(ws, lambda e: e["type"] == "turn_end")
        ws.portal.call(SCRIPT.brains[0].close)  # OpenAI ends the connection (it does, after a while)
        import time
        deadline = time.monotonic() + 5  # the session waits half a second, then opens a new connection
        while len(SCRIPT.brains) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert len(SCRIPT.brains) == 2, "the session did not reconnect"
        speak(ws, 5)  # the conversation goes on, on the new connection
        got = read(ws, lambda e: e["type"] == "turn_end")
    assert len(SCRIPT.brains) == 2
    assert SCRIPT.brains[1].history[:2] == [("user", "What is a loop?"), ("jarvis", "A loop repeats code. Want an example?")]
    assert any(isinstance(e, dict) and e["type"] == "transcript" and e["text"] == "And a list?" for e in got)


def test_a_caption_in_another_script_is_rewritten_in_english_letters(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["ଓପେନ୍ ପାଇଥନ୍"]  # "Open Python", as the speech recognition once wrote it (Odia script)
    SCRIPT.replies = ["Opening it now."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "turn_end")
    assert any(isinstance(e, dict) and e["type"] == "transcript" and e["text"] == "Open Python" for e in got)
    with Session(engine) as s:
        assert s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "user")).one().text == "Open Python"


def test_hinglish_captions_are_translated_and_english_ones_left_alone(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["mujhe loop samajh nahi aaya", "What is a loop?"]
    SCRIPT.replies = ["Let us take it slowly.", "A loop repeats code."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "turn_end")
        speak(ws, 8)
        got += read(ws, lambda e: e["type"] == "turn_end")
    captions = [e["text"] for e in got if isinstance(e, dict) and e["type"] == "transcript"]
    assert captions == ["I did not understand the loop.", "What is a loop?"]


def test_speech_without_words_is_reported_as_unclear(api):
    h, uid = signup(api)
    SCRIPT.transcripts = [""]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 25)  # a long sound with no words (a short one is taken for noise and passes quietly)
        assert read(ws, lambda e: e["type"] == "unclear")[-1] == {"type": "unclear"}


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
        s.add(JarvisTurn(session_id=_js(s, uid), user_id=uid, turn_id="old", role="jarvis", text="", audio_seconds=get_settings().JARVIS_DAILY_VOICE_MINUTES * 60))
        s.commit()
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), greet=True)
        got = read(ws, lambda e: e["type"] == "greeting")
        assert got[-1]["spoken"] is False and got[-1]["reason"] == "no voice left"
        read(ws, is_state("limit"))
        speak(ws, 3)  # nothing goes to OpenAI after the limit
        ws.send_json({"type": "ping"})
        read(ws, lambda e: e["type"] == "pong")
    assert SCRIPT.appended == 0


def test_the_limit_reached_mid_conversation_says_goodbye_in_one_sentence(api):
    h, uid = signup(api)
    with Session(engine) as s:
        s.add(JarvisTurn(session_id=_js(s, uid), user_id=uid, turn_id="old", role="jarvis", text="", audio_seconds=get_settings().JARVIS_DAILY_VOICE_MINUTES * 60 - 0.5))
        s.commit()
    SCRIPT.transcripts = ["One more thing."]
    SCRIPT.replies = ["That is all for today; let us continue tomorrow."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        with Session(engine) as s:  # their speech pushes them over the limit before the reply is asked for
            s.add(JarvisTurn(session_id=_js(s, uid), user_id=uid, turn_id="more", role="user", text="", audio_seconds=1))
            s.commit()
        speak(ws, 5)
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
        speak(ws, 3)
        got = read(ws, lambda e: e["type"] == "turn_end")
    assert any(isinstance(m, dict) and m.get("code") == "voice_unavailable" for m in got)
    assert any(isinstance(m, dict) and m["type"] == "reply_text" for m in got)
    assert not any(isinstance(m, tuple) for m in got)  # no audio at all
    monkeypatch.setattr(get_settings(), "FISH_VOICE_ID", "")
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        assert read(ws, lambda e: e["type"] == "ready")[-1]["voice"] is False


# ---------------------------------------------------------------- the learner's own data


def test_preferences_memory_and_history_belong_to_the_learner_alone(api):
    h, uid = signup(api)
    other, other_id = signup(api)
    r = api.put("/api/jarvis/live/preferences", headers=h, json={"address": "  Sir ", "timezone": "Europe/London"})
    assert r.json()["address"] == "Sir" and r.json()["timezone"] == "Europe/London"
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"timezone": "Mars/Base"}).status_code == 422
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"address": "<script>"}).status_code == 422
    assert api.get("/api/jarvis/live/preferences", headers=h).json()["chattiness"] == "leading"  # he leads by default
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"chattiness": "chatterbox"}).status_code == 422
    assert api.put("/api/jarvis/live/preferences", headers=h, json={"chattiness": "normal"}).json()["chattiness"] == "normal"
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
    assert u["voice_seconds"] == 2 and u["voice_limit_seconds"] == get_settings().JARVIS_DAILY_VOICE_MINUTES * 60  # clearing words never refunds minutes


def test_memory_is_kept_after_a_conversation(api):
    h, uid = signup(api)
    SCRIPT.transcripts = ["Keep it short please."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 3)
        read(ws, lambda e: e["type"] == "turn_end")
        ws.send_json({"type": "end"})
    import time
    for _ in range(50):
        with Session(engine) as s:
            facts = s.exec(select(JarvisMemory).where(JarvisMemory.user_id == uid)).all()
            js = s.exec(select(JarvisSession).where(JarvisSession.user_id == uid)).first()
        if facts:
            break
        time.sleep(0.05)
    assert [f.text for f in facts] == ["Likes short answers."]
    assert js.kind == "live" and js.ended_at is not None and js.cost_usd > 0 and js.voice == "fish"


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


# ---------------------------------------------------------------- OpenAI decides (owner, 30 November)


@pytest.fixture
def openai_mode(monkeypatch):
    """JARVIS_LISTEN "openai", the default: OpenAI's turn detection decides, Fish only speaks."""
    monkeypatch.setattr(get_settings(), "JARVIS_LISTEN", "openai")


def test_openai_decides_every_turn_it_hears_gets_a_reply_even_a_short_word(api, openai_mode):
    h, uid = signup(api)
    SCRIPT.transcripts = ["um", "What is a JWT?"]  # the guarded layer dropped "um" as noise; OpenAI said it was a turn
    SCRIPT.replies = ["Yes? I am listening.", "A JWT is a signed token. The server checks it without a database."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 3)
        first = read(ws, lambda e: e["type"] == "turn_end")
        speak(ws, 10)
        second = read(ws, lambda e: e["type"] == "turn_end")
    said = [e["text"] for e in first + second if isinstance(e, dict) and e["type"] == "reply_text"]
    assert " ".join(said) == "Yes? I am listening. A JWT is a signed token. The server checks it without a database."
    assert not any(isinstance(e, dict) and e["type"] == "heard_none" for e in first + second)
    assert len(SCRIPT.prompts) == 2  # one reply per turn, asked for as soon as OpenAI said the turn was over
    with Session(engine) as s:
        users = s.exec(select(JarvisTurn.text).where(JarvisTurn.user_id == uid, JarvisTurn.role == "user").order_by(JarvisTurn.id)).all()
    assert users == ["um", "What is a JWT?"]


def test_openai_decides_speech_over_him_stops_him_at_once_without_voice_reports(api, openai_mode):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.03
    SCRIPT.replies = [" ".join(f"Sentence number {i} is here and it goes on." for i in range(30)), "Yes, go on."]
    SCRIPT.transcripts = ["Tell me everything.", "Wait, a question."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        got = _talk_over_him(ws)
        ws.send_bytes(FRAME)  # OpenAI hears them start: no "voice" messages from the page are needed
        got += read(ws, lambda e: e["type"] == "barge_in")
        for _ in range(4):
            ws.send_bytes(FRAME)
        for _ in range(FakeBrain.SILENCE_TO_END):
            ws.send_bytes(SILENCE)
        after = read(ws, lambda e: e["type"] == "turn_end")
    assert "resp_1" in SCRIPT.brains[0].cancelled
    assert not any(isinstance(e, dict) and e["type"] == "duck" for e in got)  # no dipping and waiting: he stops
    assert [e["text"] for e in after if isinstance(e, dict) and e["type"] == "reply_text"] == ["Yes, go on."]
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "jarvis").order_by(JarvisTurn.id)).all()
    assert [r.interrupted for r in rows] == [True, False]


def test_openai_decides_his_own_voice_from_the_speakers_is_dropped_and_its_reply_stopped(api, openai_mode):
    h, uid = signup(api)
    SCRIPT.word_delay = 0.05
    SCRIPT.replies = ["The loop stops when the list is empty. Shall we try one?",
                      "This reply answers an echo and must stop early, before all of these words are spoken aloud."]
    SCRIPT.transcripts = ["What stops the loop?", "the loop stops when the list is empty"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 5)
        read(ws, lambda e: e["type"] == "turn_end")
        speak(ws, 5)  # the microphone picks up his last sentence from the speakers
        later = read(ws, lambda e: e["type"] == "heard_none")
        ws.send_json({"type": "ping"})
        later += read(ws, lambda e: e["type"] == "pong")
    assert not any(isinstance(e, dict) and e.get("type") == "transcript" and "list is empty" in e["text"] for e in later)
    assert "item_2" in SCRIPT.deleted  # the echo left the conversation
    spoken = " ".join(e["text"] for e in later if isinstance(e, dict) and e["type"] == "reply_text")
    assert "spoken aloud" not in spoken  # the reply to the echo was stopped


def test_a_chapter_named_wins_over_the_course_page(api):
    """Owner's test, 30 November: on the Rust course page, "open chapter one" came with place "course"; the course page
    stayed and he said he had opened the chapter. A chapter or step named now always opens the chapter."""
    from app.jarvis_live import navigate
    from app.labs import get_lab
    lab = get_lab("python-basics")
    h, uid = signup(api)
    with Session(engine) as s:
        user = s.get(User, uid)
        target, where = navigate.resolve(s, user, {"lab": lab.title, "place": "course", "chapter": "1", "mode": "action"},
                                         {"lab": lab.id})
        assert target == {"lab": lab.id, "chapter": lab.chapters[0].id, "step": None, "mode": "action"}, where
        course, _ = navigate.resolve(s, user, {"lab": lab.title, "place": "course"}, {})
        # A lab named wins over "dashboard" (owner's test, 1 December: "open LangChain4j" took them home)
        named, _ = navigate.resolve(s, user, {"lab": lab.title, "place": "dashboard"}, {})
        assert named and named.get("lab") == lab.id
        assert navigate.resolve(s, user, {"lab": "home", "place": "dashboard"}, {})[0] == {"path": "/labs"}
        assert course == {"path": f"/courses/{lab.id}"}  # the overview, when that is all they asked for


def test_sir_by_default_in_every_second_reply(api, monkeypatch):
    """Owner, 30 November: "he should say at least 1 time sir to me. keep it by default hardcoded"; 1 December, late:
    "1 with sir 1 without sir": Sir in replies 1, 3, 5, 7..."""
    monkeypatch.setattr(get_settings(), "JARVIS_DEFAULT_ADDRESS", "Sir")  # the site's default
    h, uid = signup(api)  # no "Call me" set: Sir by default
    SCRIPT.replies = ["Good evening. How has your day been?", "That's fair.", "I would start with arrays.",
                      "It takes ten minutes.", "Good choice.", "Happy to help.", "Go on.", "Right.", "Done.", "Yes.", "Good."]
    SCRIPT.transcripts = ["Hi.", "Tired.", "What next?", "How long?", "Okay.", "Thanks.", "What about loops?",
                          "Show me the task.", "Run my code.", "Is it right now?", "See you tomorrow."]
    said = []
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        for _ in range(11):
            speak(ws, 8)
            got = read(ws, lambda e: e["type"] == "turn_end")
            said.append(" ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"))
    with_sir = [i + 1 for i, t in enumerate(said) if "Sir" in t]
    assert with_sir == [1, 3, 5, 7, 9, 11]
    assert said[:6] == ["Good evening, Sir. How has your day been?", "That's fair.", "I would start with arrays, Sir.",
                        "It takes ten minutes.", "Good choice, Sir.", "Happy to help."]
    assert live.with_title("Ready?", "Sir") == "Ready, Sir?"
    assert live.with_title("It costs 3.5 rupees.", "Sir") == "It costs 3.5 rupees, Sir."


def test_with_sir_he_never_calls_them_by_name_but_knows_it(api, monkeypatch):
    """Owner, 30 November: "it keeps me calling by name. tell him to call me sir only. no Gaurav Sir, no Gaurav";
    1 December: "it does not know my name"."""
    from app import engagement
    from app.jarvis_live import context as jcontext
    monkeypatch.setattr(get_settings(), "JARVIS_DEFAULT_ADDRESS", "Sir")
    h, uid = signup(api)
    with Session(engine) as s:
        prof = engagement.get_profile(s, uid)
        prof.display_name = "Gaurav Sh"
        s.add(prof)
        s.add(JarvisMemory(user_id=uid, kind="preference", text="Gaurav likes short answers."))
        s.commit()
    SCRIPT.replies = ["Good evening, Gaurav Sir. Ready?", "Thanks, Gaurav.", "Gaurav, look at line four.",
                      "That works, Gaurav Sh.", "Nice one, gaurav sir.", "Your name is Gaurav Sh."]
    SCRIPT.transcripts = ["Hi.", "Done.", "Where?", "Like this?", "Okay.", "What is my name?"]
    said = []
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        for _ in range(6):
            speak(ws, 8)
            got = read(ws, lambda e: e["type"] == "turn_end")
            said.append(" ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"))
    assert said == ["Good evening, Sir. Ready?", "Thanks.", "Look at line four, Sir.", "That works.", "Nice one, Sir.",
                    "Your name is Gaurav Sh."]  # the name as a fact, asked for; never to address them
    brain = SCRIPT.brains[-1]
    assert "Their name is Gaurav Sh" in brain.instructions and "only \"Sir\"" in brain.instructions
    assert "address them as Gaurav" not in brain.instructions  # the old context's own name line is left out
    assert jcontext.name_forms("Will Smith") == ["Will Smith"]  # a first name that is an everyday word is left alone


def test_admins_get_60_voice_minutes_a_day_and_everyone_else_20(api):
    """Owner, 30 November: "admin should have Jarvis access for 60 mins, rest all for 20 mins"."""
    from app.jarvis_live import usage
    h1, learner_id = signup(api)
    h2, admin_id = signup(api)
    with Session(engine) as s:
        admin = s.get(User, admin_id)
        admin.is_admin = True
        s.add(admin)
        s.commit()
        try:
            assert usage.today(s, s.get(User, learner_id)).voice_limit_seconds == 20 * 60
            assert usage.today(s, s.get(User, admin_id)).voice_limit_seconds == 60 * 60
        finally:
            admin.is_admin = False  # no test account stays admin
            s.add(admin)
            s.commit()


def test_a_reply_refused_as_already_active_is_asked_for_again_without_an_error(api, openai_mode):
    """Owner's iPhone test (30 November): a sentence heard as two turns a moment apart made OpenAI refuse the second
    reply ("already has an active response") and he showed "could not think of an answer". Now he asks again."""
    h, uid = signup(api)
    SCRIPT.busy = 1
    SCRIPT.transcripts = ["What is a JWT?"]
    SCRIPT.replies = ["A JWT is a signed token."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 10)
        events = read(ws, lambda e: e["type"] == "turn_end")
    said = [e["text"] for e in events if isinstance(e, dict) and e["type"] == "reply_text"]
    assert " ".join(said) == "A JWT is a signed token."
    assert not any(isinstance(e, dict) and e["type"] == "error" for e in events)
    assert len(SCRIPT.prompts) == 2  # refused once, asked again once


def test_a_breath_with_no_words_gets_no_reply_and_speech_after_it_does(api, openai_mode):
    """Owner, 1 December: "i took breathe a little close to my mouth phone, it sensed and listened"."""
    h, uid = signup(api)
    SCRIPT.word_delay = 0.03
    SCRIPT.transcripts = ["", "What is a JWT?"]
    SCRIPT.replies = [" ".join(["Sorry, I did not catch that, could you say it again please?"] * 3), "A JWT is a signed token."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), phone=True)
        read(ws, is_state("listening"))
        speak(ws, 3)
        first = read(ws, lambda e: e["type"] == "heard_none")
        speak(ws, 10)
        second = read(ws, lambda e: e["type"] == "turn_end")
    assert not any(isinstance(e, dict) and e["type"] == "reply_text" and "catch" in e["text"] for e in first + second)
    said = [e["text"] for e in second if isinstance(e, dict) and e["type"] == "reply_text"]
    assert " ".join(said) == "A JWT is a signed token."
    assert SCRIPT.brains[-1].noise == "near_field"  # a phone held close: near-field noise reduction


def test_no_dashes_and_talking_about_the_title_keeps_it(api, monkeypatch, openai_mode):
    """Owner, 1 December: "remove em dashes from text shown from Jarvis"; and "I address you as Sir" lost its Sir to the
    pacing and came out as "I address you as otherwise"."""
    monkeypatch.setattr(get_settings(), "JARVIS_DEFAULT_ADDRESS", "Sir")
    h, uid = signup(api)
    SCRIPT.replies = ["Good evening. Welcome back\u2014your chapter is waiting.", "I address you as Sir otherwise, out of habit."]
    SCRIPT.transcripts = ["Hi.", "Why Sir?"]
    said = []
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        for _ in range(2):
            speak(ws, 8)
            got = read(ws, lambda e: e["type"] == "turn_end")
            said.append(" ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"))
    assert said == ["Good evening, Sir. Welcome back, your chapter is waiting.", "I address you as Sir otherwise, out of habit."]
    spoken = " ".join(v for voice in SCRIPT.voices for v in voice.said)
    assert "\u2014" not in spoken and "\u2013" not in spoken
    assert live.without_dashes("It costs 3\u20135 rupees.") == "It costs 3 to 5 rupees."


def test_a_new_conversation_soon_after_the_last_one_starts_without_a_greeting(api):
    """Owner, 1 December: he said "keep quiet", the page reloaded, and he greeted again half a minute later."""
    h, uid = signup(api)
    SCRIPT.replies = ["Good evening. How has your day been?", "Should not be said."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), open_=True)
        read(ws, lambda e: e["type"] == "turn_end")
    with api.websocket_connect("/api/jarvis/live/ws") as ws:  # a reload: a new conversation
        hello(ws, ticket(api, h), open_=True)
        read(ws, is_state("listening"))
        ws.send_json({"type": "ping"})
        later = read(ws, lambda e: e["type"] == "pong")
    assert not any(isinstance(e, dict) and e["type"] == "turn_start" for e in later)
    assert len(SCRIPT.prompts) == 1  # only the first conversation's opener


def test_the_persona_understands_no_in_hinglish_and_puts_feelings_first():
    from app.jarvis_live import brain, persona
    p = persona.PERSONA
    assert '"Na"' in p and "nahi" in p and "mean no" in p
    assert "Feelings first" in p and "never answer with a lecture about being an" in p
    assert "\u2014" not in p and "no em dash" in p
    hint = brain.caption_hint()
    assert "Hinglish" in hint and "LabBox" in hint and len(hint) <= 1000


def test_opening_a_lab_or_a_chapter_goes_to_where_they_left_off(api):
    """Owner's test, 1 December: "open Python lab", then "open lesson 1", took them to step 1 of chapter 1 while they
    had been at scene 7 or 8 of it."""
    from app.jarvis_live import navigate
    from app.labs import get_lab
    from app.models import ChapterProgress
    lab = get_lab("python-basics")
    first = lab.chapters[0]
    h, uid = signup(api)
    with Session(engine) as s:
        s.add(ChapterProgress(user_id=uid, lab_id=lab.id, chapter_id=first.id, current_step=6))
        s.commit()
        user = s.get(User, uid)
        whole, where = navigate.resolve(s, user, {"lab": lab.title}, {})
        assert (whole["chapter"], whole["step"]) == (first.id, 6) and "step 7" in where
        chapter, _ = navigate.resolve(s, user, {"lab": lab.title, "chapter": "1"}, {})
        assert (chapter["chapter"], chapter["step"]) == (first.id, 6)
        on_screen, _ = navigate.resolve(s, user, {"chapter": "1"}, {"lab": lab.id, "chapter": first.id, "step": 8})
        assert on_screen["step"] == 8  # the step on their screen is newer than the saved one
        asked, _ = navigate.resolve(s, user, {"lab": lab.title, "chapter": "1", "step": "first"}, {})
        assert asked["step"] == 0  # a step they name is still opened
        fresh, _ = navigate.resolve(s, user, {"lab": lab.title, "chapter": "2"}, {})
        assert fresh["step"] is None  # a chapter never opened: its start
    step_help = next(t for t in navigate.TOOLS if t["name"] == "open_in_labbox")["parameters"]["properties"]["step"]["description"]
    assert "open lesson one" in step_help


def test_sir_never_goes_inside_quotes():
    """Owner's test, 1 December: step 1, "What happens when you press Enter, Sir?"."""
    said = live.with_title("You are at step 1, “What happens when you press Enter?” in Read mode.", "Sir")
    assert said == "You are at step 1, “What happens when you press Enter?” in Read mode, Sir."
    assert live.with_title("Ready?", "Sir") == "Ready, Sir?"
    assert live.with_title("Good evening. How was your day?", "Sir") == "Good evening, Sir. How was your day?"


def test_he_minimises_his_own_panel_when_asked_and_keeps_talking(api, openai_mode):
    """Owner's test, 1 December: "Minimize the Jarvis screen" got a talk about browser window controls."""
    h, uid = signup(api)
    SCRIPT.tool_calls = [("jarvis_panel", {"action": "minimise"})]
    SCRIPT.replies = ["Done."]
    SCRIPT.transcripts = ["Minimise the Jarvis screen."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 8)
        got = read(ws, lambda e: e["type"] == "panel")
        assert got[-1]["open"] is False
        after = read(ws, lambda e: e["type"] == "reply_text")
    assert after[-1]["text"] == "Done."
    assert "minimised" in SCRIPT.tool_outputs[0][1]


def test_a_reply_is_held_to_its_length_and_an_explanation_gets_more(api, openai_mode):
    """Owner, 1 December: "why were you answering so much long, like four lines, five lines, ten lines?"."""
    h, uid = signup(api)
    rambling = " ".join(f"This is sentence number {i} of a reply that goes on and on." for i in range(10))
    SCRIPT.replies = [rambling, rambling]
    SCRIPT.transcripts = ["What do you think?", "Summarise this lesson."]
    said = []
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        for _ in range(2):
            speak(ws, 8)
            got = read(ws, lambda e: e["type"] == "turn_end")
            said.append(" ".join(e["text"] for e in got if isinstance(e, dict) and e["type"] == "reply_text"))
    assert said[0].count("sentence number") == 3 and len(said[0]) < 220  # an ordinary reply: about 10 seconds at most
    assert said[1].count("sentence number") == 7  # a summary they asked for
    with Session(engine) as s:
        rows = s.exec(select(JarvisTurn.text).where(JarvisTurn.user_id == uid, JarvisTurn.role == "jarvis").order_by(JarvisTurn.id)).all()
    assert rows[0] == said[0]  # what is remembered is what was said


def test_a_visitor_with_no_account_talks_for_two_minutes_with_no_tools_or_memory(api, monkeypatch):
    """Owner, 1 December: "enable Jarvis on the homepage, 2 min talk any user can do, without login"."""
    monkeypatch.setattr(get_settings(), "OPENAI_API_KEY", "sk-test")
    st = api.get("/api/jarvis/live/guest").json()
    assert st["available"] is True and st["voice_limit_seconds"] == 120
    t = api.post("/api/jarvis/live/guest-ticket")
    assert t.status_code == 200
    SCRIPT.transcripts = ["What is LabBox?"]
    SCRIPT.replies = ["Hands-on AI labs, each on a real machine in your browser."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, t.json()["ticket"])
        ready = read(ws, lambda e: e["type"] == "ready")
        assert ready[-1]["usage"]["voice_limit_seconds"] == 120
        read(ws, is_state("listening"))
        speak(ws, 8)
        read(ws, lambda e: e["type"] == "turn_end")
    brain = SCRIPT.brains[-1]
    assert brain.tools == [] and "visitor on LabBox's home page" in brain.instructions
    with Session(engine) as s:
        guest = s.exec(select(User).where(User.username.startswith("guest-"))).all()
        assert len(guest) == 1 and not guest[0].is_admin
        assert s.exec(select(JarvisMemory).where(JarvisMemory.user_id == guest[0].id)).all() == []
    # the same address again: the same visitor, not a new one
    assert api.post("/api/jarvis/live/guest-ticket").status_code == 200
    with Session(engine) as s:
        assert len(s.exec(select(User).where(User.username.startswith("guest-"))).all()) == 1


def test_visitors_are_capped_per_day_site_wide(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(get_settings(), "JARVIS_GUESTS_PER_DAY", 0)
    from app.routers import jarvis_live_routes
    monkeypatch.setattr(jarvis_live_routes, "client_ip", lambda request: f"203.0.113.{random.randint(1, 250)}")  # a new address
    r = api.post("/api/jarvis/live/guest-ticket")
    assert r.status_code == 403 and "many visitors" in r.json()["detail"]
    assert api.get("/api/jarvis/live/guest").json()["available"] is False


def test_a_first_meeting_gets_the_intro_and_later_ones_the_usual_opener(api, monkeypatch):
    """Owner, 1 December: an intro for new learners: who he is, a greeting for the time of day, a question to match."""
    h, uid = signup(api)
    SCRIPT.replies = ["Good evening, I'm Jarvis. How did your day go?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), open_=True)
        read(ws, lambda e: e["type"] == "turn_end")
    assert "first time you meet this person" in SCRIPT.prompts[-1]
    with Session(engine) as s:  # a day later, as far as "spoke recently" goes
        for t in s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid)).all():
            t.created_at = t.created_at.replace(year=t.created_at.year - 1)
            s.add(t)
        s.commit()
    SCRIPT.replies = ["Welcome back. How are you?"]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h), open_=True)
        read(ws, lambda e: e["type"] == "turn_end")
    assert "first time you meet" not in SCRIPT.prompts[-1] and "ask how they are" in SCRIPT.prompts[-1]


def test_a_visitor_knows_the_time_of_day(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "OPENAI_API_KEY", "sk-test")
    from app.routers import jarvis_live_routes
    monkeypatch.setattr(jarvis_live_routes, "client_ip", lambda request: f"198.51.100.{random.randint(1, 250)}")
    t = api.post("/api/jarvis/live/guest-ticket").json()["ticket"]
    SCRIPT.replies = ["Good evening. I'm Jarvis."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, t, open_=True)
        read(ws, lambda e: e["type"] == "turn_end")
    assert "Their time now:" in SCRIPT.brains[-1].instructions and "first time you meet" in SCRIPT.prompts[-1]


def test_words_nobody_said_are_not_shown_kept_or_answered(api, openai_mode):
    """Owner, 2 December: "I haven't said these words to him": a second of sound came back as "Hello ChatGPT, I'm ChatGPT,
    an AI language model developed by OpenAI..." and as "Hello, Jarvis! How are you doing today?"."""
    h, uid = signup(api)
    SCRIPT.word_delay = 0.03
    SCRIPT.transcripts = ["Hello ChatGPT, I'm ChatGPT, an AI language model developed by OpenAI. How can I assist you today?",
                          "Hello, Jarvis! How are you doing today?", "What is a JWT?"]
    SCRIPT.replies = [" ".join(["That should never be said out loud, it answers nothing."] * 3),
                      " ".join(["Nor this one, it answers a noise."] * 3), "A JWT is a signed token."]
    with api.websocket_connect("/api/jarvis/live/ws") as ws:
        hello(ws, ticket(api, h))
        read(ws, is_state("listening"))
        speak(ws, 10)  # one second
        first = read(ws, lambda e: e["type"] == "heard_none")
        speak(ws, 5)  # half a second, about 1 s received with the silence after it (as in the owner's case, 1.1 s)
        second = read(ws, lambda e: e["type"] == "heard_none")
        speak(ws, 15)
        third = read(ws, lambda e: e["type"] == "turn_end")
    events = [e for e in first + second + third if isinstance(e, dict)]
    assert not any(e["type"] == "transcript" and ("ChatGPT" in e["text"] or "How are you" in e["text"]) for e in events)
    assert [e["text"] for e in third if isinstance(e, dict) and e["type"] == "transcript"] == ["What is a JWT?"]
    assert live.is_invented("I'm ChatGPT, an AI language model.", 10.0)  # a known made-up line, whatever its length
    assert not live.is_invented("Can you explain what a language model is?", 3.0)
    with Session(engine) as s:
        said = [t.text for t in s.exec(select(JarvisTurn).where(JarvisTurn.user_id == uid, JarvisTurn.role == "user")).all()]
    assert not any("ChatGPT" in t or "How are you" in t for t in said)

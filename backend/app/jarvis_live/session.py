"""The live conversation (specs/jarvis.md, Parts 3, 7, 8 and 13): one WebSocket per tab, one live Jarvis per learner.

Browser to server: the first message is {"type": "hello", "ticket", "tab_id", "greet", "page"}; then JSON control
messages ("speech_start", "speech_end", "speech_cancel", "interrupt", "text", "page", "end", "ping") and binary
frames of 16-bit mono PCM at 24 kHz, sent only while the browser's voice activity detection hears the learner.

Server to browser: JSON events ("ready", "state", "transcript", "reply_text", "turn_start", "turn_end", "limit",
"error", "moved", "usage") and binary audio frames: an 8-byte header (turn number and chunk number, both unsigned
32-bit little-endian) followed by PCM. The browser plays only the current turn's frames.

Interruption: when the learner starts speaking while Jarvis speaks, the browser stops playback at once and sends
"speech_start"; the server cancels the reply task (the model stream and the Fish Audio socket), records the turn as
interrupted, and moves to a new turn number, so any late frame is dropped on both sides.
"""
import asyncio
import json
import secrets
import struct
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable

from fastapi import WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlmodel import Session, col, select

from .. import shared
from ..auth import ALGORITHM
from ..config import get_settings
from ..db import engine
from ..models import JarvisSession, JarvisTurn, User, utcnow
from . import context, greeting, memory, usage
from .llm import LlmError, OpenAiText
from .persona import PERSONA
from .speech_chunks import SentenceChunker
from .stt import OpenAiTranscriber, SttError
from .tts import FishVoice, TtsError

TICKET_SCOPE = "jarvis-live"
TICKET_SECONDS = 60
HELLO_TIMEOUT = 10.0
OWNER_TTL = 30.0  # the "one live Jarvis per learner" key; refreshed every OWNER_REFRESH seconds
OWNER_REFRESH = 5.0
IDLE_END = 10 * 60  # a session with no speech for this long ends itself
SHORT_TERM_TURNS = 12  # what the model sees of the current conversation
MAX_UTTERANCE_SECONDS = 60.0
MAX_TEXT = 1500
GREETING_PREFIX = "g-"  # turn ids of greetings start with this, so the next greeting can avoid repeating them

CONVERSATION_TASK = """You are in a spoken conversation with them, and you lead it, the way a good human mentor does (owner,
28 November: "Jarvis should always lead the conversation ... like a human talk").
- Answer what they actually said, in one to three short sentences.
- Then keep the conversation going: end with one natural follow-up question or one concrete suggestion. Never leave it
  hanging, never end on "let me know".
- Early on, a little human talk is right: if they told you how they are or how their day went, respond to that like a
  person would before anything else. Then move gently to their learning: where they left off, what comes next, a quick
  check of what they understood.
- Follow them when they change the subject. One question per turn, never an interrogation. Keep to what you know; say
  so when you do not know."""

OPENER_TASK = """They have just opened you to talk. You speak first, like a person who is glad to see them: greet them
(as stated above) and ask how they are or how their day is going, in your own words, varied every time. One or two short
sentences, ending with that one question. Not about lessons yet: that comes after they answer."""
OPENER_GAP = 90.0  # seconds: opening the panel again soon after does not make him start over

LIMIT_TASK = """Their daily voice time with you is used up. In one short, gracious sentence, tell them so and that you
will be glad to continue tomorrow; nothing else."""


# ---------------------------------------------------------------- tickets


def make_ticket(user: User, login_key: str) -> str:
    """A one-minute, single-use pass for the live WebSocket; it carries the login key for the greeting rules."""
    exp = int(time.time()) + TICKET_SECONDS
    return jwt.encode({"sub": str(user.id), "scope": TICKET_SCOPE, "lk": login_key, "exp": exp, "jti": secrets.token_hex(8)},
                      get_settings().JWT_SECRET, algorithm=ALGORITHM)


def redeem_ticket(ticket: str) -> tuple[int, str] | None:
    """(user id, login key) for a valid, unused ticket; None otherwise. A ticket works once."""
    try:
        p = jwt.decode(ticket, get_settings().JWT_SECRET, algorithms=[ALGORITHM])
        if p.get("scope") != TICKET_SCOPE:
            return None
        user_id, key, jti = int(p["sub"]), str(p["lk"]), str(p["jti"])
    except (JWTError, KeyError, ValueError, TypeError):
        return None
    if shared.claim(f"jarvis-ticket:{jti}", TICKET_SECONDS * 2) is None:
        return None  # already used
    return user_id, key


# ---------------------------------------------------------------- providers


@dataclass
class Providers:
    """The three outside services. The app uses the real ones; tests give fakes through a FastAPI dependency."""

    llm: Callable[[], OpenAiText] = OpenAiText
    tts: Callable[[], FishVoice] = FishVoice
    stt: Callable[[], OpenAiTranscriber] = OpenAiTranscriber


def get_providers() -> Providers:
    return Providers()


# ---------------------------------------------------------------- the session


@dataclass
class Turn:
    number: int
    turn_id: str
    task: asyncio.Task | None = None
    tts: FishVoice | None = None
    text: str = ""
    pcm_bytes: int = 0
    llm: OpenAiText | None = None
    interrupted: bool = False


@dataclass
class LiveSession:
    ws: WebSocket
    providers: Providers
    user_id: int = 0
    login_key: str = ""
    tab_id: str = ""
    owner_token: str = field(default_factory=lambda: secrets.token_hex(8))
    session_id: int | None = None
    page: dict = field(default_factory=dict)
    history: list[tuple[str, str]] = field(default_factory=list)  # (role, text), short-term memory
    turn_no: int = 0
    current: Turn | None = None
    stt: OpenAiTranscriber | None = None
    utterance_bytes: int = 0
    utterance: bytearray = field(default_factory=bytearray)  # kept until transcribed, so a failed attempt can be replayed
    last_spoken: float = 0.0  # when he last began a reply (the opener waits OPENER_GAP after any of them)
    listening: bool = False
    last_activity: float = field(default_factory=time.monotonic)
    closed: bool = False
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    voice_ok: bool = True
    limited: bool = False  # the daily voice time is used up: no more listening today

    # ------------------------------------------------ sending

    async def event(self, kind: str, **fields) -> None:
        if self.closed:
            return
        async with self.send_lock:
            try:
                await self.ws.send_text(json.dumps({"type": kind, **fields}))
            except (RuntimeError, WebSocketDisconnect):
                self.closed = True

    async def audio(self, turn: Turn, seq: int, pcm: bytes) -> None:
        async with self.send_lock:
            if self.closed or self.current is not turn:  # stale: interrupted, or a newer turn has started
                return
            try:
                await self.ws.send_bytes(struct.pack("<II", turn.number, seq) + pcm)
            except (RuntimeError, WebSocketDisconnect):
                self.closed = True

    async def state(self, name: str) -> None:
        await self.event("state", name=name)

    # ------------------------------------------------ data

    def _user(self, db: Session) -> User:
        return db.get(User, self.user_id)

    def _usage_event(self, db: Session) -> dict:
        t = usage.today(db, self._user(db))
        return {"voice_seconds": round(t.voice_seconds, 1), "voice_limit_seconds": t.voice_limit_seconds,
                "initiations": t.initiations, "initiation_limit": t.initiation_limit}

    def _context(self, db: Session) -> context.ContextPackage:
        user = self._user(db)
        pref = usage.preference(db, user.id)
        return context.build(db, user, lab_id=self.page.get("lab"), chapter_id=self.page.get("chapter"),
                             step=self.page.get("step"), address=pref.address, chosen_tz=pref.timezone,
                             memories=memory.for_context(db, user))

    def _record(self, role: str, text: str, *, turn_id: str, audio_seconds: float = 0.0, stt_seconds: float = 0.0,
                llm: OpenAiText | None = None, tts_bytes: int = 0, interrupted: bool = False) -> None:
        s = get_settings()
        u = llm.last.usage if llm else None
        cost = (u.cost_usd() if u else 0.0) + stt_seconds / 60 * s.JARVIS_PRICE_STT_MINUTE \
            + tts_bytes / 1_000_000 * s.FISH_PRICE_PER_MILLION_BYTES
        with Session(engine) as db:
            usage.record_turn(db, JarvisTurn(
                session_id=self.session_id, user_id=self.user_id, turn_id=turn_id, role=role, text=text[:MAX_TEXT],
                audio_seconds=round(audio_seconds, 2), stt_seconds=round(stt_seconds, 2),
                llm_in_tokens=u.input_tokens if u else 0, llm_cached_tokens=u.cached_tokens if u else 0,
                llm_out_tokens=u.output_tokens if u else 0, tts_bytes=tts_bytes, cost_usd=round(cost, 6),
                interrupted=interrupted))
            js = db.get(JarvisSession, self.session_id)
            if js:
                js.cost_usd = round(js.cost_usd + cost, 6)
                js.seconds = int(js.seconds + audio_seconds)
                js.last_seen_at = utcnow()
                db.add(js)
                db.commit()

    # ------------------------------------------------ the conversation

    async def run(self) -> None:
        await self.ws.accept()
        try:
            hello = json.loads(await asyncio.wait_for(self.ws.receive_text(), HELLO_TIMEOUT))
        except (asyncio.TimeoutError, WebSocketDisconnect, ValueError, KeyError):
            await self.ws.close(code=4401)
            return
        who = redeem_ticket(str(hello.get("ticket", ""))) if hello.get("type") == "hello" else None
        if who is None:
            await self.ws.close(code=4401)  # unauthenticated, expired or reused ticket
            return
        self.user_id, self.login_key = who
        self.tab_id = str(hello.get("tab_id", ""))[:64]
        self.page = _clean_page(hello.get("page"))
        with Session(engine) as db:
            user = self._user(db)
            if user is None:
                await self.ws.close(code=4401)
                return
            js = JarvisSession(user_id=user.id, kind="live", lab_id=self.page.get("lab"), chapter_id=self.page.get("chapter"))
            db.add(js)
            db.commit()
            db.refresh(js)
            self.session_id = js.id
            today = self._usage_event(db)
        shared.put(f"jarvis-live:{self.user_id}", self.owner_token, OWNER_TTL)  # this tab now owns Jarvis
        s = get_settings()
        self.voice_ok = bool(s.FISH_API_KEY and s.FISH_VOICE_ID)
        await self.event("ready", session_id=self.session_id, usage=today, voice=self.voice_ok)
        watcher = asyncio.create_task(self._watch())
        try:
            greeted = await self._maybe_greet() if hello.get("greet") else False
            opened = False
            if not greeted and hello.get("open"):
                opened = await self._open()  # they opened him: he speaks first
            if not greeted and not opened:
                await self.state("limit" if self.limited else "listening")
            await self._loop()
        finally:
            watcher.cancel()
            await self._shutdown()

    async def _loop(self) -> None:
        while not self.closed:
            try:
                msg = await self.ws.receive()
            except (WebSocketDisconnect, RuntimeError):
                return
            if msg.get("type") == "websocket.disconnect":
                return
            if msg.get("bytes") is not None:
                await self._on_audio(msg["bytes"])
                continue
            try:
                ev = json.loads(msg.get("text") or "{}")
            except ValueError:
                continue
            kind = ev.get("type")
            self.last_activity = time.monotonic()
            if kind == "speech_start":
                await self._on_speech_start()
            elif kind == "speech_end":
                await self._on_speech_end()
            elif kind == "speech_cancel":
                await self._discard_utterance()
            elif kind == "interrupt":
                await self._interrupt()
            elif kind == "text":
                text = " ".join(str(ev.get("text", "")).split())[:MAX_TEXT]
                if text:
                    await self._interrupt()
                    self._record("user", text, turn_id=uuid.uuid4().hex[:12])
                    await self._reply_to(text, typed=True)
            elif kind == "open":
                await self._open()
            elif kind == "page":
                self.page = _clean_page(ev.get("page"))
            elif kind == "end":
                return
            elif kind == "ping":
                await self.event("pong")

    async def _watch(self) -> None:
        """Keeps this tab's claim on Jarvis; a newer tab takes it, and this one steps aside. Ends idle sessions."""
        while not self.closed:
            await asyncio.sleep(OWNER_REFRESH)
            owner = shared.get(f"jarvis-live:{self.user_id}")
            if owner not in (None, self.owner_token):
                await self._interrupt()
                await self.event("moved")
                self.closed = True
                try:
                    await self.ws.close(code=4409)
                except RuntimeError:
                    pass
                return
            shared.put(f"jarvis-live:{self.user_id}", self.owner_token, OWNER_TTL)
            if time.monotonic() - self.last_activity > IDLE_END and not self.listening:
                await self.event("ended", reason="idle")
                self.closed = True
                try:
                    await self.ws.close(code=1000)
                except RuntimeError:
                    pass
                return

    # ------------------------------------------------ listening

    async def _drop_stt(self) -> None:
        if self.stt is not None:
            try:
                await self.stt.close()
            except Exception:
                pass
        self.stt = None

    async def _ensure_stt(self, quiet: bool = False) -> bool:
        """An open speech recognition connection; a closed one (OpenAI ends idle sessions) is replaced first, so the
        learner never has to say something twice because of it."""
        if self.stt is not None and getattr(self.stt, "alive", True):
            return True
        await self._drop_stt()
        try:
            self.stt = self.providers.stt()
            await self.stt.open()
            return True
        except SttError as e:
            self.stt = None
            if not quiet:
                await self.event("error", code="stt_unavailable", message=str(e), retry=True)
            return False

    async def _on_speech_start(self) -> None:
        if self.limited:
            return  # nothing is sent to speech recognition after the daily limit
        if self.current and self.current.task and not self.current.task.done():
            await self._interrupt()  # barge-in: the browser has already stopped the sound
            await self.state("interrupted")
        self.listening = True
        self.utterance_bytes = 0
        self.utterance = bytearray()
        if await self._ensure_stt(quiet=True):
            if hasattr(self.stt, "reset"):
                self.stt.reset()
        await self.state("listening")

    async def _on_audio(self, pcm: bytes) -> None:
        if not self.listening:
            return
        if self.utterance_bytes + len(pcm) > usage.PCM_BYTES_PER_SECOND * MAX_UTTERANCE_SECONDS:
            await self._on_speech_end()  # a very long utterance is ended for them
            return
        self.utterance_bytes += len(pcm)
        self.utterance += pcm  # kept: if recognition fails, the same words are tried again on a new connection
        if self.stt is None:
            return
        try:
            await self.stt.append(pcm)
        except Exception:
            await self._drop_stt()  # the end of the utterance replays it on a fresh connection

    async def _transcribe(self, audio: bytes) -> str | None:
        """The utterance's words: from the live connection, or, if that failed, from a fresh one given the same audio."""
        if self.stt is not None and getattr(self.stt, "alive", True):
            try:
                return await self.stt.commit()
            except SttError:
                pass
        await self._drop_stt()
        if not audio or not await self._ensure_stt(quiet=True):
            return None
        try:
            for i in range(0, len(audio), usage.PCM_BYTES_PER_SECOND):
                await self.stt.append(bytes(audio[i:i + usage.PCM_BYTES_PER_SECOND]))
            return await self.stt.commit()
        except Exception:
            await self._drop_stt()
            return None

    async def _discard_utterance(self) -> None:
        self.listening = False
        self.utterance_bytes = 0
        self.utterance = bytearray()
        if self.stt:
            try:
                await self.stt.clear()
            except Exception:
                self.stt = None

    async def _on_speech_end(self) -> None:
        if not self.listening:
            return
        self.listening = False
        heard = usage.pcm_seconds(self.utterance_bytes)
        audio, self.utterance = bytes(self.utterance), bytearray()
        self.utterance_bytes = 0
        await self.state("processing")
        text = await self._transcribe(audio)
        if text is None:
            await self.event("error", code="stt_failed", message="speech recognition failed twice", retry=True)
            await self.state("listening")
            return
        if not text:
            if heard >= 0.8:  # they said something, but no words came out of it
                await self.event("unclear")
            await self.state("listening")  # otherwise: noise, or nothing they meant to say
            return
        await self.event("transcript", text=text, final=True)
        tid = uuid.uuid4().hex[:12]
        self._record("user", text, turn_id=tid, audio_seconds=heard, stt_seconds=heard)
        await self._reply_to(text)

    # ------------------------------------------------ speaking

    async def _interrupt(self) -> None:
        turn = self.current
        if not turn:
            return
        self.current = None  # from now on, every frame of that turn is stale
        turn.interrupted = True
        if turn.tts:
            await turn.tts.close()
        if turn.task and not turn.task.done():
            turn.task.cancel()
            try:
                await turn.task
            except (asyncio.CancelledError, Exception):
                pass

    async def _maybe_greet(self) -> bool:
        """The login greeting, at most once per login (usage.claim_greeting). It runs as an ordinary turn, so the
        learner can interrupt it like any other reply."""
        with Session(engine) as db:
            decision = usage.claim_greeting(db, self._user(db), self.login_key)
            if decision.reason == "no voice left":
                self.limited = True
            if not decision.greet:
                await self.event("greeting", spoken=False, reason=decision.reason)
                return False
            ctx = self._context(db)
            recent = list(db.exec(select(JarvisTurn.text).where(JarvisTurn.user_id == self.user_id,
                                                                col(JarvisTurn.turn_id).startswith(GREETING_PREFIX))
                                  .order_by(col(JarvisTurn.created_at).desc()).limit(3)).all())
        await self.event("greeting", spoken=True, reason=decision.reason)
        await self.state("greeting")
        await self._speak(greeting.instructions(ctx, recent), [{"role": "user", "content": "(they have just signed in)"}],
                          prefix=GREETING_PREFIX)
        return True

    async def _open(self) -> bool:
        """They opened him (the panel, or the first connection they asked for): he starts the conversation, like a
        person (owner, 28 November). Not a proactive initiation: they asked for him. Not again within OPENER_GAP."""
        if self.limited or (self.current and self.current.task and not self.current.task.done()) or self.listening:
            return False
        if self.last_spoken and time.monotonic() - self.last_spoken < OPENER_GAP:
            return False  # he has just spoken (a greeting, an answer): no starting over
        with Session(engine) as db:
            if usage.today(db, self._user(db)).voice_left <= 0:
                return False
            ctx = self._context(db)
        await self._speak(f"{PERSONA}\n\nWhat you know about this learner right now:\n{ctx.text}\n\n{OPENER_TASK}",
                          [{"role": "user", "content": "(they have just opened Jarvis to talk)"}])
        return True

    async def _reply_to(self, text: str, typed: bool = False) -> None:
        """typed: the learner wrote instead of speaking (a muted microphone); the answer is text only."""
        self.history.append(("user", text))
        with Session(engine) as db:
            left = usage.today(db, self._user(db)).voice_left
            ctx = self._context(db)
        if left <= 0 and not typed:
            # The limit is checked between turns, so a reply in progress always finishes its sentences; this one
            # short sentence says goodbye for the day, and listening stops.
            self.limited = True
            await self.event("limit", reason="voice_minutes")
            await self._speak(f"{PERSONA}\n\n{LIMIT_TASK}", [{"role": "user", "content": text}], count_history=False)
            return
        instructions = f"{PERSONA}\n\nWhat you know about this learner right now:\n{ctx.text}\n\n{CONVERSATION_TASK}"
        messages = [{"role": "user" if r == "user" else "assistant", "content": t} for r, t in self.history[-SHORT_TERM_TURNS:]]
        await self._speak(instructions, messages, speak_aloud=not typed)

    async def _speak(self, instructions: str, messages: list[dict], *, count_history: bool = True,
                     speak_aloud: bool = True, prefix: str = "") -> None:
        await self._interrupt()  # only one reply at a time: a newer one replaces an older one
        self.last_spoken = time.monotonic()
        self.turn_no += 1
        turn = Turn(number=self.turn_no, turn_id=prefix + uuid.uuid4().hex[:12])
        self.current = turn
        turn.task = asyncio.create_task(self._turn(turn, instructions, messages, count_history, speak_aloud))

    async def _turn(self, turn: Turn, instructions: str, messages: list[dict], count_history: bool, speak_aloud: bool) -> None:
        await self.event("turn_start", turn=turn.number, turn_id=turn.turn_id)
        turn.llm = self.providers.llm()
        chunker = SentenceChunker()
        voice: FishVoice | None = None
        pump: asyncio.Task | None = None
        if speak_aloud and self.voice_ok:
            try:
                voice = self.providers.tts()
                await voice.open()
                turn.tts = voice
                pump = asyncio.create_task(self._pump(turn, voice))
            except TtsError as e:
                voice = None
                await self.event("error", code="voice_unavailable", message=str(e), retry=True)
        elif speak_aloud:
            await self.event("error", code="voice_unavailable", message="Jarvis's voice is not configured yet", retry=False)
        await self.state("speaking" if voice else "processing")
        try:
            async for delta in turn.llm.stream(instructions, messages):
                for piece in chunker.feed(delta):
                    await self._piece(turn, voice, piece)
            for piece in chunker.flush():
                await self._piece(turn, voice, piece)
            if voice:
                await voice.end()
                await pump
        except LlmError as e:
            await self.event("error", code="thinking_unavailable", message=str(e)[:200], retry=True)
        except TtsError as e:
            await self.event("error", code="voice_unavailable", message=str(e), retry=True)
        finally:
            # Recorded first, before any await: an interruption can cancel this task again while it closes, and the
            # turn (its words, its seconds against the daily limit, its cost) must never be lost.
            if pump and not pump.done():
                pump.cancel()
            # What was actually said: an interrupted reply keeps only the sentences already handed to the voice.
            text = turn.text if turn.interrupted else (turn.llm.last.text.strip() if turn.llm else turn.text)
            if count_history and text:
                self.history.append(("jarvis", text))
            self._record("jarvis", text, turn_id=turn.turn_id, audio_seconds=usage.pcm_seconds(turn.pcm_bytes),
                         llm=turn.llm, tts_bytes=voice.bytes_sent if voice else 0, interrupted=turn.interrupted)
            if voice:
                try:
                    await voice.close()
                except asyncio.CancelledError:
                    pass
            if self.current is turn:
                self.current = None
                await self.event("turn_end", turn=turn.number)
                with Session(engine) as db:
                    await self.event("usage", **self._usage_event(db))
                if self.limited:
                    await self.state("limit")
                elif not self.listening:
                    await self.state("listening")

    async def _piece(self, turn: Turn, voice: FishVoice | None, piece: str) -> None:
        if self.current is not turn:
            raise asyncio.CancelledError  # interrupted between sentences
        turn.text += (" " if turn.text else "") + piece
        await self.event("reply_text", turn=turn.number, text=piece)
        if voice:
            await voice.say(piece)

    async def _pump(self, turn: Turn, voice: FishVoice) -> None:
        seq = 0
        async for pcm in voice.audio():
            if self.current is not turn:
                return
            turn.pcm_bytes += len(pcm)
            await self.audio(turn, seq, pcm)
            seq += 1

    # ------------------------------------------------ ending

    async def _shutdown(self) -> None:
        self.closed = True
        await self._interrupt()
        if self.stt:
            await self.stt.close()
        if shared.get(f"jarvis-live:{self.user_id}") == self.owner_token:
            shared.delete(f"jarvis-live:{self.user_id}")
        if self.session_id is None:
            return
        with Session(engine) as db:
            js = db.get(JarvisSession, self.session_id)
            if js:
                js.ended_at = utcnow()
                db.add(js)
                db.commit()
        turns = [(r, t) for r, t in self.history]
        if len(turns) >= 2:
            asyncio.create_task(_remember(self.user_id, self.session_id, turns, self.providers))


async def _remember(user_id: int, session_id: int, turns: list[tuple[str, str]], providers: Providers) -> None:
    """After the conversation: keep a few facts (memory.py). Failures here never reach the learner."""
    try:
        with Session(engine) as db:
            user = db.get(User, user_id)
            if user:
                await memory.extract(db, user, turns, session_id, providers.llm())
    except Exception:
        pass


def _clean_page(page) -> dict:
    if not isinstance(page, dict):
        return {}
    out = {}
    for k in ("lab", "chapter"):
        v = page.get(k)
        if isinstance(v, str) and len(v) <= 80:
            out[k] = v
    step = page.get("step")
    if isinstance(step, int) and 0 <= step < 1000:
        out["step"] = step
    return out

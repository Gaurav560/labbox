"""The live conversation (specs/jarvis.md, Parts 3, 7, 8 and 13): one WebSocket per tab, one live Jarvis per learner.

Owner, 28 November, night: "use open ai real time to answer and listen and fish audio to just speak". So:
- the browser streams the microphone continuously (16-bit mono PCM at 24 kHz, binary frames);
- the server passes it to one OpenAI Realtime connection (brain.py) that hears it, decides when the learner has
  finished (semantic turn detection), and answers in TEXT;
- each sentence of that text goes to Fish Audio, whose voice comes back to the browser as binary frames with an
  8-byte header (turn number and chunk number, unsigned 32-bit little-endian). The browser plays only the current turn.

Browser to server: {"type": "hello", "ticket", "tab_id", "greet", "open", "page"} first; then audio frames and JSON
("interrupt", "text", "open", "page", "end", "ping"). Server to browser: "ready", "state", "barge_in", "transcript",
"turn_start", "reply_text", "turn_end", "usage", "limit", "unclear", "greeting", "error", "moved", "ended", "pong".

Interruption: when OpenAI hears the learner start speaking while Jarvis speaks, the server cancels the reply (OpenAI's
response, the Fish Audio socket), records the turn as interrupted, and tells the browser ("barge_in"), which empties
its playback queue at once; frames of that turn are dropped on both sides by turn number.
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
from .. import jarvis
from . import context, greeting, memory, usage
from .brain import BrainError, RealtimeBrain
from .llm import OpenAiText
from .persona import PERSONA
from .speech_chunks import SentenceChunker
from .tts import FishVoice, TtsError

TICKET_SCOPE = "jarvis-live"
TICKET_SECONDS = 60
HELLO_TIMEOUT = 10.0
OWNER_TTL = 30.0  # the "one live Jarvis per learner" key; refreshed every OWNER_REFRESH seconds
OWNER_REFRESH = 5.0
IDLE_END = 10 * 60  # a session with no speech for this long ends itself
SHORT_TERM_TURNS = 12  # what the model sees of the current conversation
ECHO_OVERLAP = 0.7  # a "learner" utterance made mostly of the words he just said is his own voice from the speakers
MAX_TEXT = 1500
GREETING_PREFIX = "g-"  # turn ids of greetings start with this, so the next greeting can avoid repeating them

CONVERSATION_TASK = """You are in a spoken conversation with them, and you lead it, the way a good human mentor does (owner,
28 November: "Jarvis should always lead the conversation ... like a human talk").
- Answer what they actually said, in one to three short sentences: about 40 words at most, because every word is spoken
  aloud. Go longer only when they ask for detail, and even then give the first part and offer the rest.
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
    """The outside services. The app uses the real ones; tests give fakes through a FastAPI dependency."""

    brain: Callable[[], RealtimeBrain] = RealtimeBrain  # OpenAI Realtime: listens and thinks, answers in text
    tts: Callable[[], FishVoice] = FishVoice  # Fish Audio: speaks
    llm: Callable[[], OpenAiText] = OpenAiText  # memory extraction after the conversation


def get_providers() -> Providers:
    return Providers()


# ---------------------------------------------------------------- the session


@dataclass
class Turn:
    number: int
    turn_id: str
    response_id: str | None = None
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)  # text deltas from OpenAI; None ends the reply
    task: asyncio.Task | None = None
    tts: FishVoice | None = None
    text: str = ""  # the sentences handed to the voice (what was said)
    full: str = ""  # everything OpenAI wrote
    pcm_bytes: int = 0
    cost: float = 0.0
    tokens: tuple[int, int, int] = (0, 0, 0)
    interrupted: bool = False
    count_history: bool = True
    speak_aloud: bool = True


def _words(text: str) -> list[str]:
    return [w for w in "".join(ch.lower() if ch.isalnum() or ch.isspace() else " " for ch in text).split() if w]


def is_echo(heard: str, said: str) -> bool:
    """True when what the microphone "heard" is mostly what Jarvis was saying: his voice from the speakers."""
    h, s = _words(heard), set(_words(said))
    return len(h) >= 3 and bool(s) and sum(w in s for w in h) / len(h) >= ECHO_OVERLAP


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
    turns: dict = field(default_factory=dict)  # OpenAI response id -> Turn
    pending: dict | None = None  # how the next reply should run (greeting prefix, spoken or not)
    brain: RealtimeBrain | None = None
    brain_task: asyncio.Task | None = None
    user_speaking: bool = False
    user_bytes: int = 0
    heard_seconds: dict = field(default_factory=dict)  # OpenAI item id -> seconds of the learner's speech
    last_said: str = ""  # his last reply, for the echo check
    last_spoken: float = 0.0  # when he last began a reply (the opener waits OPENER_GAP after any of them)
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

    def _instructions(self, task: str = CONVERSATION_TASK) -> str:
        with Session(engine) as db:
            ctx = self._context(db)
        return f"{PERSONA}\n\nWhat you know about this learner right now:\n{ctx.text}\n\n{task}"

    def _record(self, role: str, text: str, *, turn_id: str, audio_seconds: float = 0.0, cost: float = 0.0,
                tokens: tuple[int, int, int] = (0, 0, 0), tts_bytes: int = 0, interrupted: bool = False) -> None:
        cost += tts_bytes / 1_000_000 * get_settings().FISH_PRICE_PER_MILLION_BYTES
        with Session(engine) as db:
            usage.record_turn(db, JarvisTurn(
                session_id=self.session_id, user_id=self.user_id, turn_id=turn_id, role=role, text=text[:MAX_TEXT],
                audio_seconds=round(audio_seconds, 2), stt_seconds=round(audio_seconds, 2) if role == "user" else 0.0,
                llm_in_tokens=tokens[0], llm_cached_tokens=tokens[1], llm_out_tokens=tokens[2], tts_bytes=tts_bytes,
                cost_usd=round(cost, 6), interrupted=interrupted))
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
            js = JarvisSession(user_id=user.id, kind="live", lab_id=self.page.get("lab"), chapter_id=self.page.get("chapter"),
                               model=get_settings().JARVIS_MODEL, voice="fish")
            db.add(js)
            db.commit()
            db.refresh(js)
            self.session_id = js.id
            today = self._usage_event(db)
            self.limited = usage.today(db, user).voice_left <= 0
        shared.put(f"jarvis-live:{self.user_id}", self.owner_token, OWNER_TTL)  # this tab now owns Jarvis
        s = get_settings()
        self.voice_ok = bool(s.FISH_API_KEY and s.FISH_VOICE_ID)
        await self.event("ready", session_id=self.session_id, usage=today, voice=self.voice_ok)
        watcher = asyncio.create_task(self._watch())
        try:
            await self._start_brain()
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

    async def _start_brain(self) -> bool:
        """Opens (or reopens, keeping the conversation so far) the OpenAI Realtime connection."""
        if self.brain is not None:
            await self.brain.close()
        self.brain = self.providers.brain()
        try:
            await self.brain.open(self._instructions(), jarvis.TOOLS, self.history)
        except BrainError as e:
            self.brain = None
            await self.event("error", code="thinking_unavailable", message=str(e)[:200], retry=True)
            return False
        self.brain_task = asyncio.create_task(self._brain_loop(self.brain))
        return True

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
            if kind == "interrupt":
                await self._interrupt()
                await self.state("listening")
            elif kind == "text":
                text = " ".join(str(ev.get("text", "")).split())[:MAX_TEXT]
                if text and self.brain:
                    await self._interrupt()
                    self.history.append(("user", text))
                    self._record("user", text, turn_id=uuid.uuid4().hex[:12])
                    await self.brain.say_user_text(text)
                    await self._ask(speak_aloud=False)
            elif kind == "open":
                await self._open()
            elif kind == "page":
                self.page = _clean_page(ev.get("page"))
                if self.brain:
                    try:
                        await self.brain.update_instructions(self._instructions())
                    except BrainError:
                        pass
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
            if time.monotonic() - self.last_activity > IDLE_END and not self.user_speaking:
                await self.event("ended", reason="idle")
                self.closed = True
                try:
                    await self.ws.close(code=1000)
                except RuntimeError:
                    pass
                return

    # ------------------------------------------------ listening (OpenAI hears)

    async def _on_audio(self, pcm: bytes) -> None:
        if self.limited or self.brain is None:
            return  # nothing goes to OpenAI after the daily limit
        if self.user_speaking:
            self.user_bytes += len(pcm)
        try:
            await self.brain.append(pcm)
        except BrainError:
            pass  # the brain loop reconnects

    async def _brain_loop(self, brain: RealtimeBrain) -> None:
        async for ev in brain.events():
            kind = ev.get("type", "")
            try:
                if kind == "input_audio_buffer.speech_started":
                    self.user_speaking, self.user_bytes = True, 0
                    self.last_activity = time.monotonic()
                    if self.current and self.current.task and not self.current.task.done():
                        await self._interrupt()  # barge-in
                        await self.event("barge_in")
                    await self.state("listening")
                elif kind == "input_audio_buffer.speech_stopped":
                    self.user_speaking = False
                    await self.state("processing")
                elif kind == "input_audio_buffer.committed":
                    self.heard_seconds[ev.get("item_id")] = usage.pcm_seconds(self.user_bytes)
                    await self.event("heard", item=ev.get("item_id"))  # their line goes in the transcript now, words later
                    await self._on_learner_turn()
                elif kind == "conversation.item.input_audio_transcription.completed":
                    await self._on_transcript(ev)
                elif kind == "response.created":
                    self._begin_turn(ev.get("response") or {})
                elif kind == "response.output_text.delta":
                    turn = self.turns.get(ev.get("response_id"))
                    if turn and not turn.interrupted:
                        turn.full += ev.get("delta", "")
                        await turn.queue.put(ev.get("delta", ""))
                elif kind == "response.done":
                    await self._on_response_done(ev.get("response") or {})
                elif kind == "error":
                    err = ev.get("error") or {}
                    if "cancel" not in str(err.get("code", "")):
                        await self.event("error", code="thinking_unavailable", message=str(err.get("message", ""))[:200], retry=True)
                elif kind == "brain.closed" and not self.closed and brain is self.brain:
                    await asyncio.sleep(0.5)
                    await self._start_brain()  # OpenAI ended the connection: a new one, with the conversation so far
                    return
            except Exception:  # one bad event must never stop him listening
                continue

    async def _on_learner_turn(self) -> None:
        """They finished speaking: check the day's limit, then ask for his reply."""
        with Session(engine) as db:
            left = usage.today(db, self._user(db)).voice_left
        if left <= 0:
            self.limited = True
            await self.event("limit", reason="voice_minutes")
            await self._ask(f"{PERSONA}\n\n{LIMIT_TASK}", count_history=False)
            return
        await self._ask()

    async def _on_transcript(self, ev: dict) -> None:
        text = (ev.get("transcript") or "").strip()
        seconds = self.heard_seconds.pop(ev.get("item_id"), 0.0)
        u = ev.get("usage") or {}
        s = get_settings()
        if u.get("type") == "duration":
            cost = float(u.get("seconds") or 0) / 60 * s.JARVIS_PRICE_STT_MINUTE
        else:
            cost = (int(u.get("input_tokens") or 0) * s.JARVIS_PRICE_CAPTION_AUDIO_IN
                    + int(u.get("output_tokens") or 0) * s.JARVIS_PRICE_CAPTION_TEXT_OUT) / 1_000_000
        if not text:
            await self.event("heard_none", item=ev.get("item_id"))
            if seconds >= 0.8:
                await self.event("unclear")
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=seconds, cost=cost)
            return
        if is_echo(text, self.last_said):
            await self.event("heard_none", item=ev.get("item_id"))
            await self._interrupt()  # his own voice came back through the speakers: not an answer
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=0.0, cost=cost)
            return
        self.history.append(("user", text))
        await self.event("transcript", text=text, final=True, item=ev.get("item_id"))
        self._record("user", text, turn_id=uuid.uuid4().hex[:12], audio_seconds=seconds, cost=cost)

    async def _maybe_greet(self) -> bool:
        """The login greeting, at most once per login (usage.claim_greeting). It runs as an ordinary turn, so the
        learner can interrupt it like any other reply."""
        if self.brain is None:
            return False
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
        await self._ask(greeting.instructions(ctx, recent), prefix=GREETING_PREFIX)
        return True

    async def _open(self) -> bool:
        """They opened him (the panel, or the first connection they asked for): he starts the conversation, like a
        person (owner, 28 November). Not a proactive initiation: they asked for him. Not again within OPENER_GAP."""
        if self.brain is None or self.limited or self.user_speaking or (self.current and self.current.task and not self.current.task.done()):
            return False
        if self.last_spoken and time.monotonic() - self.last_spoken < OPENER_GAP:
            return False  # he has just spoken (a greeting, an answer): no starting over
        with Session(engine) as db:
            if usage.today(db, self._user(db)).voice_left <= 0:
                return False
        await self._ask(self._instructions(OPENER_TASK))
        return True

    # ------------------------------------------------ speaking (Fish Audio)

    async def _ask(self, instructions: str | None = None, *, prefix: str = "", count_history: bool = True,
                   speak_aloud: bool = True) -> None:
        """Asks OpenAI for his next reply; it becomes a turn when OpenAI starts it (response.created)."""
        if self.brain is None:
            return
        await self._interrupt()  # one reply at a time
        self.last_spoken = time.monotonic()
        self.pending = {"prefix": prefix, "count_history": count_history, "speak_aloud": speak_aloud}
        try:
            await self.brain.respond(instructions)
        except BrainError as e:
            await self.event("error", code="thinking_unavailable", message=str(e)[:200], retry=True)

    def _begin_turn(self, response: dict) -> None:
        how = self.pending or {"prefix": "", "count_history": True, "speak_aloud": True}
        self.pending = None
        self.turn_no += 1
        turn = Turn(number=self.turn_no, turn_id=how["prefix"] + uuid.uuid4().hex[:12], response_id=response.get("id"),
                    count_history=how["count_history"], speak_aloud=how["speak_aloud"])
        self.turns[turn.response_id] = turn
        self.current = turn
        turn.task = asyncio.create_task(self._turn(turn))

    async def _on_response_done(self, response: dict) -> None:
        turn = self.turns.pop(response.get("id"), None)
        u = response.get("usage") or {}
        if u:
            used = jarvis.usage_from_event(u)
            cost = jarvis.cost(used)
            if turn:
                turn.cost += cost
                turn.tokens = (used.text_in + used.audio_in + used.text_cached + used.audio_cached,
                               used.text_cached + used.audio_cached, used.text_out + used.audio_out)
        calls = [o for o in response.get("output") or [] if o.get("type") == "function_call"]
        if turn:
            await turn.queue.put(None)
        if calls and response.get("status") == "completed" and self.brain:
            for c in calls:  # his read-only tools (the lesson step, the task, their code, the last check, progress)
                with Session(engine) as db:
                    user = self._user(db)
                    probe = JarvisSession(user_id=self.user_id, lab_id=self.page.get("lab"), chapter_id=self.page.get("chapter"))
                    try:
                        out = jarvis.run_tool(db, user, probe, str(c.get("name", "")), self.page.get("step"))[:12_000]
                    except Exception as e:
                        out = f"The tool failed: {type(e).__name__}"
                await self.brain.tool_output(str(c.get("call_id", "")), out)
            await self._ask()

    async def _interrupt(self) -> None:
        turn = self.current
        if not turn:
            return
        self.current = None  # from now on, every frame of that turn is stale
        turn.interrupted = True
        if self.brain and turn.response_id in self.turns:
            try:
                await self.brain.cancel()
            except BrainError:
                pass
        await turn.queue.put(None)
        if turn.tts:
            await turn.tts.close()
        if turn.task and not turn.task.done():
            turn.task.cancel()
            try:
                await turn.task
            except (asyncio.CancelledError, Exception):
                pass

    async def _turn(self, turn: Turn) -> None:
        await self.event("turn_start", turn=turn.number, turn_id=turn.turn_id)
        chunker = SentenceChunker()
        voice: FishVoice | None = None
        pump: asyncio.Task | None = None
        if turn.speak_aloud and self.voice_ok:
            try:
                voice = self.providers.tts()
                await voice.open()
                turn.tts = voice
                pump = asyncio.create_task(self._pump(turn, voice))
            except TtsError as e:
                voice = None
                await self.event("error", code="voice_unavailable", message=str(e), retry=True)
        elif turn.speak_aloud:
            await self.event("error", code="voice_unavailable", message="Jarvis's voice is not configured yet", retry=False)
        await self.state("speaking" if voice else "processing")
        try:
            while True:
                delta = await turn.queue.get()
                if delta is None:
                    break
                for piece in chunker.feed(delta):
                    await self._piece(turn, voice, piece)
            if not turn.interrupted:
                for piece in chunker.flush():
                    await self._piece(turn, voice, piece)
            if voice:
                await voice.end()
                await pump
        except TtsError as e:
            await self.event("error", code="voice_unavailable", message=str(e), retry=True)
        finally:
            # Recorded first, before any await: an interruption can cancel this task again while it closes, and the
            # turn (its words, its seconds against the daily limit, its cost) must never be lost.
            if pump and not pump.done():
                pump.cancel()
            # What was actually said: an interrupted reply keeps only the sentences already handed to the voice.
            text = turn.text if turn.interrupted else (turn.full.strip() or turn.text)
            if turn.count_history and text:
                self.history.append(("jarvis", text))
            if text:
                self.last_said = text
            if text or turn.pcm_bytes or turn.cost:
                self._record("jarvis", text, turn_id=turn.turn_id, audio_seconds=usage.pcm_seconds(turn.pcm_bytes),
                             cost=turn.cost, tokens=turn.tokens, tts_bytes=voice.bytes_sent if voice else 0,
                             interrupted=turn.interrupted)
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
                elif not self.user_speaking:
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
        if self.brain_task:
            self.brain_task.cancel()
        if self.brain:
            await self.brain.close()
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

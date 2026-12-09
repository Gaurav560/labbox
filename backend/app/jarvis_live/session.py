"""The live conversation (specs/jarvis.md, Parts 3, 7, 8 and 13): one WebSocket per tab, one live Jarvis per learner.

Owner, 28 November, night: "use open ai real time to answer and listen and fish audio to just speak". So:
- the browser streams the microphone continuously (16-bit mono PCM at 24 kHz, binary frames);
- the server passes it to one OpenAI Realtime connection (brain.py) that hears it, decides when the learner has
  finished (semantic turn detection), and answers in TEXT;
- each sentence of that text goes to Fish Audio, whose voice comes back to the browser as binary frames with an
  8-byte header (turn number and chunk number, unsigned 32-bit little-endian). The browser plays only the current turn.

Browser to server: {"type": "hello", "ticket", "tab_id", "greet", "open", "page"} first; then audio frames and JSON
("interrupt", "text", "open", "page", "playing", "voice", "end", "ping"). Server to browser: "ready", "state", "duck", "unduck",
"barge_in", "heard", "heard_none", "transcript",
"turn_start", "reply_text", "turn_end", "usage", "limit", "unclear", "greeting", "error", "moved", "ended", "pong".

Interruption, like OpenAI's own voice (owner, 28 November: "when I moved my hair ... my chair's sound cut off the talk"):
when OpenAI hears a sound start while Jarvis is audible, the browser lowers his voice at once ("duck") and he goes on.
Only real speech stops him: BARGE_VOICED seconds of voice (the browser reports 20 ms slices with a human pitch,
"voice"; rustles and creaks have none), or words that are not noise or a short "okay" (BACKCHANNEL). Then the server cancels the reply (OpenAI's response, the Fish Audio socket), records the
turn as interrupted, and tells the browser ("barge_in"), which empties its playback queue; frames of that turn are
dropped on both sides by turn number. Otherwise his voice comes back up ("unduck") and noise is removed from the
conversation. "He is audible" includes the browser still playing (it reports "playing"), because his audio arrives
faster than it is spoken. While he is quiet, his reply is asked for at once but waits for the words before it is
spoken (a Gate; the words take about a third of a second, while he is thinking anyway): noise cancels it unheard.

That guarded layer is now JARVIS_LISTEN = "guarded". The default, "openai" (owner, 30 November: "do all the work via
gpt real time, just tts to fish audio"), leaves the decisions to OpenAI: the browser cancels his voice from the
microphone (echo cancellation, his voice played through a WebRTC loopback), OpenAI's turn detection says when they
started and finished, speech over him stops him at once ("barge_in"), every finished turn gets a reply, and the captions
only fill in the transcript; a caption that repeats his own last words (an echo) is dropped. Every step is logged.
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone
import logging
import re
import secrets
import struct
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable

from fastapi import WebSocket, WebSocketDisconnect
import jwt
from jwt import PyJWTError as JWTError
from sqlmodel import Session, col, select

from .. import shared
from ..auth import ALGORITHM
from ..config import get_settings
from ..db import engine
from ..models import JarvisSession, JarvisTurn, User, utcnow
from .. import engagement, jarvis
import random

from . import context, greeting, history, initiative, memory, navigate, pointing, screen, usage
from .brain import BrainError, RealtimeBrain
from .. import ai_resting
from .llm import OpenAiText
from .persona import PERSONA
from .speech_chunks import SentenceChunker
from .tts import FishVoice, TtsError

log = logging.getLogger("labbox.jarvis_live")

TICKET_SCOPE = "jarvis-live"
TICKET_SECONDS = 60
HELLO_TIMEOUT = 10.0
OWNER_TTL = 30.0  # the "one live Jarvis per learner" key; refreshed every OWNER_REFRESH seconds
OWNER_REFRESH = 5.0
IDLE_END = None  # minutes from JARVIS_IDLE_END_MINUTES (no activity at all, or a hidden tab): the conversation ends
INITIATIVE_TICK = 2.0  # how often he considers speaking up by himself (initiative.py)
AWAY_RETURN = 600.0  # a tab hidden this long, then shown again: he welcomes them back
SHORT_TERM_TURNS = 12  # what the model sees of the current conversation
ECHO_OVERLAP = 0.7  # a "learner" utterance made mostly of word pairs he just said is his own voice from the speakers
MAX_TEXT = 1500
NOTE_KINDS = {"check", "chapter", "command", "tutor"}  # live notes from the page (step 3 of "Jarvis knows LabBox")
NOTE_GAP = 1.0  # seconds between two notes of one kind (a page cannot flood the conversation)
MAX_NOTES = 120  # per conversation
OFFER_AFTER = 2  # failed Checks in a row on one task before he offers help, once
FIRST_WAIT = 0.7  # seconds a reply's first sentence waits for the next (or for a tool call that makes it narration)
PAGE_WAIT = 2.5  # seconds the page has to answer "what is on your screen" before he does without it
MAX_PAGE_MESSAGE = 400_000  # characters: a screen report larger than this is not read
TITLE_GAPS = (1,)  # replies without "Sir" between two that have it: one with, one without (owner, 1 December, late:
# "sir after 1 reply ... 1 with sir 1 without sir"), so replies 1, 3, 5, 7 and so on
REPLY_CAP = (150, 3)  # an ordinary reply: no new sentence once 150 characters or 3 sentences are said (owner,
# 1 December: "why were you answering so much long, like four lines, five lines, ten lines?")
DETAIL_CAP = (600, 7)  # when they asked for an explanation or a summary
RECENT_TALK = 600.0  # seconds: a new conversation this soon after the last thing he said starts without a greeting
NO_WORDS_MAX = 3.0  # a sound this short with no words in it (a breath into a phone) gets no reply
BARGE_VOICED = 0.4  # seconds of voice (slices with a human pitch) over him that make a real interruption
BARGE_LOOKBACK = 0.8  # OpenAI reports a sound a little after it starts: voice this far back counts
BARGE_FALLBACK = 2.5  # without voice reports (an older page), still talking this long after the sound began stops him
HOLD_WAIT = 3.0  # how long a sound waits for its words (they come in about a third of a second)
BUSY_RETRIES = 3  # "already has an active response": asked again at most this many times in a row
BUSY_WAIT = 0.35  # seconds between cancelling the reply that was starting and asking again
MAX_WORDS_PER_SECOND = 6.0  # more words than this for the sound's length: invented by speech recognition
UNCLEAR_SECONDS = 2.5  # a sound this long (with OpenAI's pause after it) that had no words: "I didn't catch that"
# What speech recognition writes for a creak, a breath, a cough or a rustle.
# What speech recognition writes for a sound it could not make out: lines from its training data, never a learner's
# (owner, 2 December: "Hello ChatGPT, I'm ChatGPT, an AI language model developed by OpenAI" from one second of sound).
INVENTED_LINES = ("chatgpt", "ai language model", "developed by openai", "thanks for watching", "thank you for watching",
                  "like and subscribe", "subscribe to", "subtitles by", "transcribed by", "amara org")
NOISE_WORDS = {"you", "uh", "um", "ah", "oh", "huh", "hm", "so", "the", "i", "a", "mm"}
# A listener's "I am following" while he talks: not a request to stop.
BACKCHANNEL = {"ok", "okay", "yeah", "yes", "yep", "right", "mhm", "mm hmm", "uh huh", "hmm", "sure", "cool", "nice",
               "i see", "got it", "alright", "all right", "achha", "acha", "haan", "han", "hmm hmm", "great", "good",
               "thank you", "thanks", "thank you very much"}
GREETING_PREFIX = "g-"  # turn ids of greetings start with this, so the next greeting can avoid repeating them

CONVERSATION_TASK = """You are in a spoken conversation with them, and you lead it, the way a good human mentor does (owner,
28 November: "Jarvis should always lead the conversation ... like a human talk").
- Answer what they actually said. Fit the length to the question, like a person talking (owner, 28 November, night:
  "long is okay when necessary, but not every time; short answers should make sense"):
  - small talk, a feeling, a yes or no, a quick choice: one or two sentences, about 15 to 35 words;
  - "explain", "how does", "why", "step by step", or a request for detail: the short version first, about 60 words at
    most, in a few plain spoken sentences; then stop, and say more only if they ask for more;
  - anything else: one to three short sentences.
- Short must still be complete: the first sentence answers the question on its own, with the actual point (not "Good
  question" or a promise to explain). Never pad, never repeat what they said, never list options they did not ask for.
- The SHAPE of good short replies (only the shape: never reuse these words or topics):
  learner: "The rain kept me up." -> "Rain on the roof all night is hard to sleep through. Shall we keep tonight to
  something small?"
  learner: "Fine." -> "Then open the chapter on maps and read its first step. Tell me what you expect it to print."
  learner: "Is a tuple faster than a list?" -> "A little, because a tuple cannot change, so Python can store it more
  simply. For everyday code the difference rarely matters."
- Talk the way a person does across a desk (owner, 30 November: "overexplaining too much, talk more like a human"):
  contractions, everyday words, no lists, no numbered steps, no summary of what you just said. You still lead: a short
  follow-up question or one next step when a person naturally would, not after every reply; many replies simply end.
  Never offer alternatives or "if you want" add-ons.
  Never end on "let me know".
- Early on, a little human talk is right: if they told you how they are or how their day went, respond to that like a
  person would before anything else. Then move gently to their learning: where they left off, what comes next, a quick
  check of what they understood.
- Follow them when they change the subject. One question per turn, never an interrogation. Keep to what you know; say
  so when you do not know.
- When you need to look something up (their screen, the step, their history), call the tool straight away, before
  saying anything: never announce that you are checking, looking or taking a moment.
- For anything about what they did before (yesterday, this week, a lab's story, a past struggle), look it up
  (get_activity, get_lab_history) instead of guessing; "Today so far" above already covers today.
- When they ask you to open, go to or show a lab, chapter or step ("open chapter one", "next step"), do it with
  open_in_labbox, then say in a few words where you took them. Never open anything they did not ask for.
- You can look at their LabBox screen (get_screen) and terminal (get_terminal) when the tools are offered. When they
  say "this", "here", "my code", "this error", or ask what is wrong or what to do, look first, then answer from what
  you saw: name the file and line, never read code aloud beyond a few words. Do not say you looked; just know it."""

LATIN_TASK = """Translate this speech transcript into plain English. If it is English written in another script, write
those English words. If it is Hindi, Hinglish or any other language, translate it into natural English. Keep names and
technical words as they are. Output only the English text, nothing else."""
# Hindi words that, two or more together, mark a caption as Hinglish (Hindi in Latin letters): it is translated too.
HINGLISH = {"hai", "hain", "nahi", "nahin", "kya", "kyun", "kyon", "kaise", "mujhe", "mera", "meri", "tum", "aap", "karo",
            "karna", "samjhao", "samajh", "aaya", "thoda", "mein", "acha", "achha", "haan", "bhai", "batao", "kaha", "kar",
            "raha", "rahi", "ho", "gaya", "chahiye", "abhi", "phir", "wala", "kuch", "bahut", "yeh", "woh", "isko", "usko"}

SHORT_REPLY = """This reply: short, warm, never curt. One or two sentences, about 15 to 35 words: meet what they said, then the point, complete on its own,
then at most one short question. Nothing more: no second suggestion, no "if you'd like"."""
LONG_REPLY = """This reply: they asked for an explanation. Give the short version clearly in plain spoken sentences, about
60 words at most, each sentence doing work. Then stop: they will ask if they want more."""
# The length rule for a reply asked for before their words are known (JARVIS_LISTEN "openai"): the model hears them
# and judges (owner's rig, 30 November: without it, "keep it short" still got five sentences).
AUTO_REPLY = """This reply: talk like a person, not a lecturer, warm and caring, never curt. Usually one or two short
sentences, under 30 words: first meet how they are or what they said, then the point. If they asked you to explain something, give the short version, about 60 words at most, then stop: they
will ask if they want more. No lists, no steps, no recap, no add-on offers; a question only if a person would ask one."""
# What makes a reply long: they asked for an explanation (English or Hinglish).
DETAIL = re.compile(r"\b(explain|explanation|why|how (do|does|did|can|could|would|should|is|are|to)|step by step|in detail|"
                    r"detail(ed|s)?|elaborate|walk me through|tell me (more|about)|difference between|compare|summar(y|ise|ize)|"
                    r"samjha(o|na|iye)?|kaise|kyun|kyon|batao)\b", re.I)


def wants_detail(text: str) -> bool:
    return bool(DETAIL.search(text or ""))


GUEST_NOTE = """Who you are talking to: a visitor on LabBox's home page, with no account yet, trying you for two minutes. You
know nothing about them and cannot see their screen or open anything for them. Be warm and brief: answer what they ask,
tell them what LabBox is when it helps (hands-on AI labs, each on a real machine in the browser: the Forward Deployed
Engineer course, AI security, Spring AI, evals, LangChain, RAG and more; you, Jarvis, beside every lab; an AI code
assistant; API keys from LabBox's own Token Factory), and when it fits, that signing up with Google or GitHub opens
the labs. Never claim they have progress, labs or history."""

OPENER_TASK = """They have just opened you to talk. You speak first, like a person who is glad to see them: greet them
(as stated above) and ask how they are or how their day is going, in your own words, varied every time. One or two short
sentences, ending with that one question. Not about lessons yet: that comes after they answer."""
# The first meeting (owner, 1 December: "design an intro for Jarvis for new learners: how to greet, what time of day it
# is, a question based on that ... like a cool Jarvis would talk"). For a visitor and for a learner he has never spoken
# with. No sample sentences here: the model copies them (the "Certainly, Sir" lesson of 28 November).
INTRO_TASK = """This is the first time you meet this person. You speak first, three short sentences at most:
1. Greet them for their time of day (the greeting period above), and say in a few words who you are: Jarvis, their
   personal AI agent on LabBox. Plain and confident, a little dry, never gushing.
2. Then the question a thoughtful person would ask at that hour. Morning: what the day has in store for them, or what
   they are setting out to do. Afternoon: how the day is treating them so far. Evening: how their day went. Late night:
   note lightly that it is late and ask what keeps them up, or whether this is the quiet hour they like to work in.
   Never assume they are tired or have just woken up.
3. Only if it fits in one breath: one concrete thing you do (talk out loud, follow the lesson with them, point at a line
   on their screen, open the lab for them). Never a list of features.
End with that one question and stop. Never "How can I help you"."""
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



def _brain_error(e: Exception) -> dict:
    """The error event for a failed reply: OpenAI out of credit (or its key gone) gets one calm line and no retry
    (owner, 9 December); anything else keeps its own text and may be retried."""
    if ai_resting.kind_of(0, str(e)) == "resting":
        ai_resting.mark()
        return {"code": "ai_resting", "message": "Jarvis is resting for a while: LabBox's AI credit has run out. Your labs still work.", "retry": False}
    return {"code": "thinking_unavailable", "message": str(e)[:200], "retry": True}

class PlaceWait:
    """Waits until the page reports the place Jarvis opened (its own "page" message)."""

    def __init__(self, target: dict):
        self.target = target
        self.done = asyncio.Event()

    def check(self, page: dict) -> None:
        t = self.target
        if t.get("path"):  # the dashboard or a course page: arrived once no lab is open
            if not page.get("lab"):
                self.done.set()
            return
        if page.get("lab") == t.get("lab") and (t.get("chapter") is None or page.get("chapter") == t.get("chapter")) \
                and (t.get("step") is None or page.get("step") == t.get("step")):
            self.done.set()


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
    gate: "Gate | None" = None
    title_used: bool = False  # this reply already said their title (once is enough)
    output_ids: list = field(default_factory=list)  # OpenAI's items of this reply, once it is done
    marks: "pointing.MarkReader | None" = None  # his [[marks]] in this reply: where the laser points
    text_part: tuple | None = None  # (output, content) index of the text being spoken
    new_part: tuple | None = None  # another text part, waiting to show whether it goes on or repeats
    new_buf: str = ""
    repeat_parts: set = field(default_factory=set)
    item: str = ""  # the learner's OpenAI item this reply answers ("" for greetings and his own lines)
    looked: bool = False  # this reply asked for a tool
    pointed: list = field(default_factory=list)  # what the laser has shown in this reply (no repeats)
    sentences: int = 0  # sentences said so far in this reply
    capped: bool = False  # the reply reached its length: the rest is neither said nor shown


def _words(text: str) -> list[str]:
    return [w for w in "".join(ch.lower() if ch.isalnum() or ch.isspace() else " " for ch in text).split() if w]


def is_noise(text: str) -> bool:
    """True for what a non-speech sound turns into: nothing, or one of NOISE_WORDS."""
    words = " ".join(_words(text))
    return not words or words in NOISE_WORDS


@dataclass
class Gate:
    """His reply to a sound waits here until its words show it was speech (open) or noise (noise)."""
    open: asyncio.Event = field(default_factory=asyncio.Event)
    noise: bool = False  # its reply is not to be spoken (noise, or replaced by a longer one)
    then: str | None = None  # instructions of the reply that replaces it, once OpenAI has started (and dropped) it


def _caption_cost(ev: dict) -> float:
    """What the words of one utterance cost (OpenAI's transcription usage)."""
    u = ev.get("usage") or {}
    s = get_settings()
    if u.get("type") == "duration":
        return float(u.get("seconds") or 0) / 60 * s.JARVIS_PRICE_STT_MINUTE
    return (int(u.get("input_tokens") or 0) * s.JARVIS_PRICE_CAPTION_AUDIO_IN
            + int(u.get("output_tokens") or 0) * s.JARVIS_PRICE_CAPTION_TEXT_OUT) / 1_000_000


def is_invented(text: str, seconds: float) -> bool:
    """True when the words could not have been said in the sound they came from: speech recognition made them up from
    a noise (seen: 16 words from 0.6 s, 10 a second; 17 from 1.0 s, 2 December). People say 3 or 4 words a second at
    most; the seconds here are the longer of OpenAI's span for the sound and the audio received while it lasted. Lines
    speech recognition is known to make up (INVENTED_LINES) are invented whatever their length."""
    words = _words(text)
    joined = " ".join(words)
    if any(line in joined for line in INVENTED_LINES):
        return True
    return len(words) > 3 and len(words) / max(seconds, 0.3) > MAX_WORDS_PER_SECOND


def without_title(text: str, title: str) -> str:
    """The text with every use of their title or name taken out, punctuation kept tidy: "Hello, Sir." -> "Hello.",
    "Sir, I can't see it" -> "I can't see it", "Given your plan, Sir, start small" -> "Given your plan, start small"."""
    t = re.escape(title)
    out = re.sub(rf"([.!?])\s+{t}\s*[.!?]", r"\1", text)  # a sentence of its own: "... begins. Sir."
    out = re.sub(rf"^(\s*){t}\b\s*[,.!]?\s*", r"\1", out)  # opening the sentence
    out = re.sub(rf"([.!?]\s+){t}\b\s*,?\s*", r"\1", out)  # opening a later sentence
    out = re.sub(rf"\s*,\s*{t}\b", "", out)  # ", Sir" anywhere (the commas around it close up)
    out = re.sub(rf"\s*\b{t}\b,?", "", out)  # anything left
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)
    out = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), out)  # a sentence starts capitalised
    return re.sub(r"\s{2,}", " ", out)


def same_title(text: str, title: str) -> str:
    """The model's spellings of "Ma'am" (a curly apostrophe, "maam", lower case) written as the title is, so the title
    rules (every second reply, never opening one) see it (owner, 2 December: "sir or ma'am?")."""
    if title == "Ma'am":
        return re.sub(r"\bma[\u2019']?am\b", "Ma'am", text, flags=re.I)
    return text


def without_name(text: str, names: list[str], title: str) -> str:
    """Their name used to address them becomes the title: "Gaurav Sir" -> "Sir", "Thanks, Gaurav." -> "Thanks, Sir.",
    "Gaurav, look" -> "Sir, look" (owner, 30 November: "call me sir only. no Gaurav Sir, no Gaurav"); the title's own
    pacing then decides whether it stays. The name as a fact stays ("Your name is Gaurav Sh."): he knows it (owner,
    1 December: "it does not know my name")."""
    t = re.escape(title)
    for n in names:
        nm = re.escape(n)
        text = re.sub(rf"\b{t}\s+{nm}\b|\b{nm}\s+{t}\b", title, text, flags=re.I)  # with the title, anywhere
        text = re.sub(rf"(^|[,.!?;:]\s*){nm}\b(?=\s*([,.!?;:]|$))", rf"\g<1>{title}", text, flags=re.I)  # alone, addressing
    return text


def without_dashes(text: str) -> str:
    """No em or en dashes in what he says or shows (owner, 1 December: "remove em dashes from text shown from Jarvis"):
    "back(em dash)your chapter" -> "back, your chapter"; a dash between numbers ("3(en dash)5") becomes "3 to 5"."""
    text = re.sub(r"(\d)\s*[\u2013\u2014]\s*(\d)", r"\1 to \2", text)
    text = re.sub(r"\s*[\u2014\u2013]\s*([.!?,;:]|$)", r"\1", text)  # a dash that ends a sentence
    text = re.sub(r"\s*[\u2014\u2013]+\s*", ", ", text)
    return re.sub(r",\s*,", ",", text)


def openai_decides() -> bool:
    """JARVIS_LISTEN: OpenAI's turn detection alone decides (owner, 30 November), or the earlier guarded layer."""
    return get_settings().JARVIS_LISTEN != "guarded"


def with_title(text: str, title: str) -> str:
    """The title added at the end of the first sentence: "That's right." -> "That's right, Sir.", "Ready?" -> "Ready,
    Sir?", "Good evening. How was your day?" -> "Good evening, Sir. How was your day?". A sentence end inside quotes is
    part of a title, not the sentence (owner's test, 1 December: step 1, "What happens when you press Enter, Sir?")."""
    quoted = False
    for i, ch in enumerate(text):
        if ch in "\u201c\u201d\"":
            quoted = ch == "\u201c" or (ch == '"' and not quoted)
            continue
        if ch in ".!?" and not quoted and (i + 1 == len(text) or text[i + 1] in " \n"):
            if ch == "." and i > 0 and text[i - 1].isdigit() and i + 1 < len(text) and text[i + 1].isdigit():
                continue
            head = text[:i].rstrip().rstrip(",")
            return f"{head}, {title}{text[i:]}"
    return f"{text.rstrip()}, {title}"


def is_backchannel(text: str) -> bool:
    return " ".join(_words(text)) in BACKCHANNEL


def is_echo(heard: str, said: str) -> bool:
    """True when what the microphone "heard" is mostly what Jarvis was saying: his voice from the speakers.

    Compared by pairs of neighbouring words, not single words (owner, 28 November, night: "What do you say?" was
    ignored twice, because his long reply happened to contain "what", "do", "you" and "say" in other places). An
    echo is his own sentence coming back in order, so its word pairs are his; a learner's question rarely is."""
    h, s = _words(heard), _words(said)
    if len(h) < 3 or len(s) < 2:
        return False
    his = set(zip(s, s[1:]))
    pairs = list(zip(h, h[1:]))
    return sum(p in his for p in pairs) / len(pairs) >= ECHO_OVERLAP


@dataclass
class LiveSession:
    ws: WebSocket
    providers: Providers
    user_id: int = 0
    login_key: str = ""
    tab_id: str = ""
    guest: bool = False  # a home page visitor with no account: two minutes, no screen, no memory, no lab tools
    phone: bool = False  # the page said it is a phone (a touch screen)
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
    sound_start_ms: int | None = None  # OpenAI's position of the current sound (speech_started), for its length
    span_seconds: dict = field(default_factory=dict)  # OpenAI item id -> how long the sound lasted (is_invented)
    sound_span: float = 0.0  # OpenAI's length of the last sound (speech_started to speech_stopped)
    title: str | None = None  # what he calls them ("Sir", or their first name), from the context
    title_gap: int = TITLE_GAPS[0]  # replies since he last said it; he says it once it reaches the gap due
    titles_said: int = 0  # how many replies have said it (which of TITLE_GAPS is due next)
    names: list = field(default_factory=list)  # their name's forms, never said when a title is set
    audible: bool = False  # the browser is playing his voice (it may play on after his turn has ended here)
    barge: dict | None = None  # a sound over his voice, not yet known to be speech: {"timer": task}
    voiced: list = field(default_factory=list)  # (monotonic time, seconds of voice) from the browser, the last few seconds
    note_at: dict = field(default_factory=dict)  # kind -> when the last note of that kind came
    notes: int = 0
    fails: dict = field(default_factory=dict)  # task id -> failed Checks in a row (from the page's check notes)
    offered: set = field(default_factory=set)  # tasks he has offered help on (once each)
    page_waits: dict = field(default_factory=dict)  # request id -> future: the page's answer to "what is on your screen"
    # Leading the conversation (initiative.py): what the page says about them, and what he has already spoken up about.
    visible: bool = True
    focused: bool = True
    hidden_at: float | None = None
    last_action: float = field(default_factory=time.monotonic)  # typing, a click, a step, a Check
    last_typing: float = 0.0
    last_exchange: float = 0.0  # when anyone last spoke
    started: float = field(default_factory=time.monotonic)
    moments: list = field(default_factory=list)  # events waiting for a good moment (initiative.Moment)
    stuck_done: bool = False  # the stuck check-in, once per quiet stretch
    tip_done: bool = False
    break_done: bool = False
    tip_after: float = 0.0
    chattiness: str = "leading"
    chattiness_at: float = 0.0
    start_place: tuple = ("", "")  # (lab, chapter) they were in when he connected: the greeting covers it
    chapter_seen: bool = False  # a chapter note has come in this conversation
    reply_size: str = ""  # the length instruction of the current reply
    ask_with: tuple = (None, "", True)  # (instructions, prefix, spoken) of the last reply asked for: the one after a tool keeps them
    held: dict = field(default_factory=dict)  # OpenAI item id -> True: a sound over his voice, waiting for its words
    gates: dict = field(default_factory=dict)  # OpenAI item id -> the Gate of the reply to it
    heard_seconds: dict = field(default_factory=dict)  # OpenAI item id -> seconds of the learner's speech
    last_said: str = ""  # his last reply, for the echo check
    last_spoken: float = 0.0  # when he last began a reply (the opener waits OPENER_GAP after any of them)
    last_activity: float = field(default_factory=time.monotonic)
    closed: bool = False
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    voice_ok: bool = True
    limited: bool = False  # the daily voice time is used up: no more listening today
    busy_retries: int = 0  # replies asked for again after "already has an active response" (reset by each reply)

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
        ctx = context.build(db, user, lab_id=self.page.get("lab"), chapter_id=self.page.get("chapter"),
                            step=self.page.get("step"), address=pref.address or get_settings().JARVIS_DEFAULT_ADDRESS or None,
                            chosen_tz=pref.timezone,
                            memories=memory.for_context(db, user))
        self.title = ctx.address
        forms = context.name_forms(ctx.name)
        self.names = [] if not ctx.address or ctx.address in forms else forms  # a title such as "Sir": the name is never said
        return ctx

    def _within_length(self, turn: Turn, piece: str) -> str:
        """The part of this piece that fits the reply's length (REPLY_CAP, or DETAIL_CAP when they asked for an
        explanation). The model is asked to be brief too, but went on for 12 to 25 seconds; the length is held here."""
        if turn.capped:
            return ""
        asked = next((t for who, t in reversed(self.history) if who == "user"), "")
        chars, most = DETAIL_CAP if wants_detail(asked) else REPLY_CAP
        out = []
        for sentence in re.split(r"(?<=[.!?])\s+", piece.strip()):
            if not sentence:
                continue
            if turn.sentences and (turn.sentences >= most or len(turn.text) + len(" ".join(out)) >= chars):
                turn.capped = True
                break
            out.append(sentence)
            turn.sentences += 1
        return " ".join(out)

    def _gap_due(self) -> int:
        """Replies without the title before the next one has it: 2, then 1, then 2... The greeting (the first) has it."""
        return 0 if self.titles_said == 0 else TITLE_GAPS[(self.titles_said - 1) % len(TITLE_GAPS)]

    def _tame_title(self, turn: Turn, piece: str) -> str:
        """Their title on the replies TITLE_GAPS gives, and never opening a reply (owner, 28 November,
        night: "it starts with sir at every turn ... after 5 or 6 turns it becomes awkward"). The model is asked for
        this too, but did not keep to it (6 replies in 7), so the words are checked here, before they are spoken."""
        title = self.title
        if title:
            piece = same_title(piece, title)
        if title and self.names:
            piece = without_name(piece, self.names, title)
        if not title or not re.search(rf"\b{re.escape(title)}\b", piece):
            return piece
        if re.search(rf"(\b(as|call you|calling you|called|address you)\s+|[\"\u201c\u2018']){re.escape(title)}\b", piece, re.I):
            return piece  # talking about the title ("I call you Sir"), not addressing them: taking it out garbles it
        if turn.title_used or self.title_gap < self._gap_due():
            return without_title(piece, title)
        opening = not turn.text and re.match(rf"\s*{re.escape(title)}\b", piece)
        if opening:  # "Sir, ..." to open a reply: not that way
            return without_title(piece, title)
        turn.title_used = True
        m = re.search(rf"\b{re.escape(title)}\b", piece)
        return piece[:m.end()] + without_title(piece[m.end():], title)

    def _instructions(self, task: str = CONVERSATION_TASK) -> str:
        with Session(engine) as db:
            ctx = self._context(db)
            sees = usage.preference(db, self.user_id).screen
        point = f"\n\n{pointing.INSTRUCTIONS}" if sees else ""  # the laser needs their page: only with "see my screen"
        if self.guest:  # a visitor: no profile, but their time of day (IST, the site's zone) so he can greet and answer it
            local = utcnow().replace(tzinfo=timezone.utc).astimezone(context.learner_zone(None))
            clock = f"Their time now: {local:%A %d %B %Y, %H:%M} (greeting period: {context.greeting_period(local)})."
            return f"{PERSONA}\n\n{GUEST_NOTE}\n{clock}\n\n{task}"
        return f"{PERSONA}\n\nWhat you know about this learner right now:\n{ctx.text}\n\n{task}{point}"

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
        with Session(engine) as db:
            self.guest = usage.is_guest(db.get(User, self.user_id))
        self.tab_id = str(hello.get("tab_id", ""))[:64]
        self.phone = bool(hello.get("phone"))  # a phone held close: near-field noise reduction (breaths are not speech)
        self.page = _clean_page(hello.get("page"))
        self.start_place = (str(self.page.get("lab") or ""), str(self.page.get("chapter") or ""))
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
        log.info("Jarvis live: conversation %s of learner %s started (listening: %s, voice: %s)", self.session_id,
                 self.user_id, get_settings().JARVIS_LISTEN, "fish" if self.voice_ok else "none")
        await self.event("ready", session_id=self.session_id, usage=today, voice=self.voice_ok)
        watcher = asyncio.create_task(self._watch())
        leader = asyncio.create_task(self._initiative_loop())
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
            leader.cancel()
            await self._shutdown()

    async def _start_brain(self) -> bool:
        """Opens (or reopens, keeping the conversation so far) the OpenAI Realtime connection."""
        if self.brain is not None:
            await self.brain.close()
        self.brain = self.providers.brain()
        if self.phone:
            self.brain.noise = "near_field"
        with Session(engine) as db:
            sees = usage.preference(db, self.user_id).screen
        try:
            tools = [] if self.guest else jarvis.TOOLS + history.TOOLS + navigate.TOOLS + (screen.TOOLS if sees else [])
            await self.brain.open(self._instructions(), tools, self.history)
        except BrainError as e:
            self.brain = None
            await self.event("error", **_brain_error(e))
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
            raw = msg.get("text") or "{}"
            if len(raw) > MAX_PAGE_MESSAGE:
                continue  # far larger than any message the page sends
            try:
                ev = json.loads(raw)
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
            elif kind == "playing":
                self.audible = bool(ev.get("on"))
            elif kind == "voice":
                await self._on_voice(ev.get("n"))
            elif kind == "presence":  # the page is visible and focused, or not
                await self._on_presence(bool(ev.get("visible", True)), bool(ev.get("focused", True)))
            elif kind == "activity":  # they are doing something (typing, clicking): never what
                self.last_action = time.monotonic()
                self.stuck_done = False
                if ev.get("kind") == "typing":
                    self.last_typing = self.last_action
            elif kind == "note":  # something happened on their page: a Check, a chapter, a failed command, the tutor
                await self._on_note(ev)
            elif kind == "navigated":  # the page's answer to a navigate request
                wait = self.page_waits.get(str(ev.get("id") or ""))
                if wait and not wait.done():
                    wait.set_result(ev)
            elif kind == "screen":  # the page's answer to a screen_request
                wait = self.page_waits.get(str(ev.get("id") or ""))
                if wait and not wait.done():
                    wait.set_result(ev.get("data") if not ev.get("refused") else None)
            elif kind == "open":
                await self._open()
            elif kind == "page":
                before = (self.page.get("lab"), self.page.get("chapter"))
                self.page = _clean_page(ev.get("page"))
                for wait in [w for w in self.page_waits.values() if isinstance(w, PlaceWait)]:
                    wait.check(self.page)
                if self.brain:
                    try:
                        await self.brain.update_instructions(self._instructions())
                        if (self.page.get("lab"), self.page.get("chapter")) != before and self.page.get("lab"):
                            # owner's test, 29 November: after opening FastAPI he still talked as if they were in Python
                            await self.brain.say_note(f"[LabBox] Their screen now shows {self._where()}. Earlier pages are history.")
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
            idle_end = (IDLE_END or get_settings().JARVIS_IDLE_END_MINUTES) * 60
            if time.monotonic() - self.last_activity > idle_end and not self.user_speaking:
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
                    self.last_exchange = self.last_action = time.monotonic()
                    self.tip_done = self.stuck_done = False
                    self.sound_start_ms = ev.get("audio_start_ms")
                    self.last_activity = time.monotonic()
                    if openai_decides():
                        # OpenAI heard them start: like ChatGPT's voice, he stops at once and listens.
                        if self._audible():
                            log.info("Jarvis live: learner %s spoke over him: stopped", self.user_id)
                            await self._interrupt()
                            await self.event("barge_in")
                        await self.state("listening")
                    elif self.barge is not None:  # another sound while the last one is still being checked
                        if self.barge["timer"].done():
                            self.barge["timer"] = asyncio.create_task(self._confirm_barge_later())
                    elif self._audible():
                        # Maybe them, maybe a chair: lower his voice now, stop him only for real speech.
                        self.barge = {"timer": asyncio.create_task(self._confirm_barge_later()),
                                      "since": time.monotonic() - BARGE_LOOKBACK}
                        await self.event("duck")
                        await self._on_voice(0)  # the voice so far may already be enough
                    else:
                        await self.state("listening")
                elif kind == "input_audio_buffer.speech_stopped":
                    self.user_speaking = False
                    start, end = self.sound_start_ms, ev.get("audio_end_ms")
                    self.sound_span = (end - start) / 1000 if isinstance(start, int) and isinstance(end, int) else 0.0
                    if self.barge is None:
                        await self.state("processing")
                elif kind == "input_audio_buffer.committed":
                    await self._on_committed(str(ev.get("item_id") or ""))
                elif kind == "conversation.item.input_audio_transcription.completed":
                    await self._on_transcript(ev)
                elif kind == "conversation.item.input_audio_transcription.failed":
                    log.warning("Jarvis live: captions failed for learner %s: %s", self.user_id, str(ev.get("error"))[:300])
                    await self._on_transcript({**ev, "transcript": ""})
                elif kind == "response.created":
                    self._begin_turn(ev.get("response") or {})
                elif kind == "response.output_text.delta":
                    turn = self.turns.get(ev.get("response_id"))
                    delta = self._text_part(turn, ev) if turn else None
                    if delta is None:
                        continue
                    ev = {**ev, "delta": delta}
                    if turn and not turn.interrupted:
                        turn.full += ev.get("delta", "")
                        await turn.queue.put(ev.get("delta", ""))
                elif kind == "response.output_item.added" and (ev.get("item") or {}).get("type") == "function_call":
                    turn = self.turns.get(ev.get("response_id"))
                    if turn:
                        turn.looked = True  # a lookup is coming: words before it were narration
                elif kind == "response.done":
                    await self._on_response_done(ev.get("response") or {})
                elif kind == "error":
                    err = ev.get("error") or {}
                    log.warning("Jarvis live: OpenAI error for learner %s: %s %s: %s", self.user_id, err.get("type"),
                                err.get("code"), str(err.get("message", ""))[:300])
                    if err.get("code") == "conversation_already_has_active_response":
                        # A sentence heard as two turns a moment apart (owner's iPhone test, 30 November): the second
                        # asked for a reply while the first was starting. Stop that one and answer once, for all of it.
                        if self.busy_retries < BUSY_RETRIES:
                            self.busy_retries += 1
                            asyncio.create_task(self._answer_again())
                    elif "cancel" not in str(err.get("code", "")):
                        await self.event("error", code="thinking_unavailable", message=str(err.get("message", ""))[:200], retry=True)
                elif kind == "brain.closed" and not self.closed and brain is self.brain:
                    log.warning("Jarvis live: OpenAI closed the connection for learner %s; reconnecting", self.user_id)
                    await asyncio.sleep(0.5)
                    await self._start_brain()  # OpenAI ended the connection: a new one, with the conversation so far
                    return
            except Exception:  # one bad event must never stop him listening
                log.exception("Jarvis live: handling %s failed", kind)
                continue

    @staticmethod
    def _text_part(turn: Turn, ev: dict) -> str | None:
        """The text to speak from one delta, or None. A reply can come in more than one text part: usually the next part
        goes on where the last stopped (spoken), but once the model wrote the whole greeting twice, so a part that
        starts the way the reply started is a repeat (dropped). A new part's first words wait until that is clear."""
        delta = ev.get("delta", "")
        part = (ev.get("output_index"), ev.get("content_index"))
        if turn.text_part is None:
            turn.text_part = part
        if part == turn.text_part:
            return delta
        if part in turn.repeat_parts:
            return None
        if part != turn.new_part:
            turn.new_part, turn.new_buf = part, ""
        turn.new_buf += delta
        head = " ".join(turn.new_buf.lower().split())
        if len(head) < 24:
            return None  # not clear yet (response.done settles what is left)
        if " ".join(turn.full.lower().split()).startswith(head[:24]):
            turn.repeat_parts.add(part)
            return None
        turn.text_part, text, turn.new_buf, turn.new_part = part, turn.new_buf, "", None  # a continuation: spoken
        return text if not turn.full or turn.full.endswith((" ", "\n")) or text.startswith((" ", "\n")) else " " + text

    def _audible(self) -> bool:
        """He can be heard: a reply is under way here, or the browser is still playing one."""
        return self.audible or bool(self.current and self.current.task and not self.current.task.done())

    async def _on_voice(self, n) -> None:
        """The browser heard voice-like sound (n slices of 20 ms in the last 100 ms). Enough of it over him: it is them."""
        if openai_decides():
            return  # OpenAI's turn detection decides; the page's voice reports are not needed
        now = time.monotonic()
        try:
            seconds = max(0, min(5, int(n or 0))) * 0.02
        except (TypeError, ValueError):
            return
        if seconds:
            self.voiced = [v for v in self.voiced if now - v[0] < 3.0] + [(now, seconds)]
        if self.barge is not None and sum(sec for t, sec in self.voiced if t >= self.barge["since"]) >= BARGE_VOICED:
            await self._confirm_barge()

    async def _confirm_barge_later(self) -> None:
        await asyncio.sleep(BARGE_FALLBACK)
        if self.user_speaking:
            await self._confirm_barge()  # still talking after all this time: a real interruption

    async def _confirm_barge(self) -> None:
        """It was them: stop him (here and in the browser) and listen."""
        barge, self.barge = self.barge, None
        if barge is None:
            return
        timer = barge["timer"]
        if timer is not asyncio.current_task():
            timer.cancel()
        await self._interrupt()
        await self.event("barge_in")
        await self.state("listening" if self.user_speaking else "processing")

    async def _resume(self) -> None:
        """It was noise (or a short "okay"): his voice comes back up and he goes on."""
        barge, self.barge = self.barge, None
        if barge:
            barge["timer"].cancel()
        await self.event("unduck")
        await self.state("speaking" if self._audible() else "listening")

    async def _on_committed(self, item: str) -> None:
        """OpenAI decided a sound is over. Over his voice, it is held until its words say whether it was them. While
        he is quiet, his reply is asked for at once but gated: it is spoken only once the words show it was speech."""
        self.heard_seconds[item] = usage.pcm_seconds(self.user_bytes)
        self.span_seconds[item] = max(self.heard_seconds[item], self.sound_span)
        if openai_decides():
            # OpenAI decided they said something and finished: he answers. The model hears the audio itself, so the
            # reply never waits for the captions (which only fill in the transcript, the history and the echo check).
            log.info("Jarvis live: learner %s finished a turn of %.1f s", self.user_id, self.span_seconds[item])
            await self.event("heard", item=item)
            await self._on_learner_turn(item=item)
            return
        captions = bool(get_settings().JARVIS_CAPTION_MODEL)
        if self.barge is not None:
            if captions:
                self.held[item] = True
                asyncio.create_task(self._release_after(item))
                return
            await self._confirm_barge()  # no words to check: take it as speech
        gate = None
        if captions:
            gate = self.gates[item] = Gate()
            asyncio.create_task(self._release_after(item))
        await self.event("heard", item=item)  # their line goes in the transcript now, words later
        await self._on_learner_turn(gate)

    async def _release_after(self, item: str) -> None:
        """Words that never come: over his voice, he goes on; while he was quiet, he answers anyway."""
        await asyncio.sleep(HOLD_WAIT)
        if self.held.pop(item, None):
            await self._resume()
        gate = self.gates.pop(item, None)
        if gate:
            gate.open.set()

    async def _drop(self, item: str) -> None:
        """Noise leaves the conversation, so he never answers a chair."""
        if self.brain:
            try:
                await self.brain.delete_item(item)
            except BrainError:
                pass

    async def _answer_again(self) -> None:
        """OpenAI was still starting a reply: cancel it, give it a moment, then ask once more (the conversation holds
        everything they said, so one reply covers both parts)."""
        if self.brain:
            try:
                await self.brain.cancel()
            except BrainError:
                pass
        await asyncio.sleep(BUSY_WAIT)
        instructions, prefix, speak_aloud = self.ask_with
        await self._ask(instructions, prefix=prefix, speak_aloud=speak_aloud, item=self.pending.get("item", "") if self.pending else "")

    async def _on_learner_turn(self, gate: Gate | None = None, text: str | None = None, item: str = "") -> None:
        """They finished speaking: check the day's limit, then ask for his reply. Its length is set for this reply alone
        (the model keeps to that far better than to a general rule): long when they asked for an explanation, short
        otherwise. Before their words are known (a gated reply), short; _redo_long swaps it if the words ask for more."""
        with Session(engine) as db:
            left = usage.today(db, self._user(db)).voice_left
        if left <= 0:
            self.limited = True
            await self.event("limit", reason="voice_minutes")
            await self._ask(f"{PERSONA}\n\n{LIMIT_TASK}", count_history=False)
            return
        if text is None and gate is None:
            # No words to go by yet: OpenAI decides (the model hears them and judges the length), or no captions at all.
            await self._ask(self._instructions(f"{CONVERSATION_TASK}\n\n{AUTO_REPLY}") if openai_decides() else None, item=item)
            return
        size = LONG_REPLY if text is not None and wants_detail(text) else SHORT_REPLY
        self.reply_size = size
        await self._ask(self._instructions(f"{CONVERSATION_TASK}\n\n{size}"), gate=gate)

    async def _redo_long(self, gate: Gate) -> None:
        """They asked for an explanation, but the gated reply was asked for as a short one: replace it, unheard. If
        OpenAI has not started the short one yet, it is skipped when it starts, and the long one is asked for then
        (one reply at a time; nothing here may wait, or the events that would end the wait could not arrive)."""
        long = self._instructions(f"{CONVERSATION_TASK}\n\n{LONG_REPLY}")
        self.reply_size = LONG_REPLY
        if self.pending and self.pending.get("gate") is gate:
            gate.then = long
            gate.noise = True
            gate.open.set()
            return
        await self._cancel_gated(gate)
        await self._ask(long)

    async def _english_letters(self, text: str) -> str:
        """Captions in English only (owner, 29 November: "Open Python" came back as Odia script, then "no Hindi text, only
        English transcript"; the language setting is only a hint to the speech recognition). A caption in another script,
        or Hinglish (two or more Hindi words in Latin letters), is translated into English by the text model."""
        letters = [ch for ch in text if ch.isalpha()]
        foreign = sum(1 for ch in letters if ord(ch) > 0x24F)
        hindi_words = sum(1 for w in re.findall(r"[a-z]+", text.lower()) if w in HINGLISH)
        if not letters or (foreign / len(letters) < 0.3 and hindi_words < 2):
            return text
        try:
            llm = self.providers.llm()
            out = "".join([d async for d in llm.stream(LATIN_TASK, [{"role": "user", "content": text}], 120)]).strip()
        except Exception:
            log.exception("Jarvis live: rewriting a caption in English letters failed")
            return text
        return out if out and sum(1 for ch in out if ch.isalpha() and ord(ch) > 0x24F) == 0 else text

    async def _on_transcript(self, ev: dict) -> None:
        if not ev.get("latin"):  # once per caption (a held one comes through here twice)
            ev = {**ev, "latin": True, "transcript": await self._english_letters((ev.get("transcript") or "").strip())}
        text = (ev.get("transcript") or "").strip()
        item = str(ev.get("item_id") or "")
        if openai_decides():
            await self._caption(item, text, ev)
            return
        if self.held.pop(item, None):
            await self._on_held(item, text, ev)
            return
        gate = self.gates.pop(item, None)
        seconds = self.heard_seconds.pop(ev.get("item_id"), 0.0)
        cost = _caption_cost(ev)
        if is_noise(text) or is_echo(text, self.last_said) or is_invented(text, self.span_seconds.pop(item, seconds)):
            # A creak, a rustle, or his own voice from the speakers: not them. His reply to it is cancelled unheard.
            await self.event("heard_none", item=ev.get("item_id"))
            await self._drop(item)
            if gate:
                await self._cancel_gated(gate)
            elif is_echo(text, self.last_said):
                await self._interrupt()
            if not text and seconds >= UNCLEAR_SECONDS:
                await self.event("unclear")
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=0.0 if text else seconds, cost=cost)
            return
        if gate and wants_detail(text):
            await self._redo_long(gate)  # it was them, asking for an explanation: a long reply instead
        elif gate:
            gate.open.set()  # it was them: he may speak
        self.history.append(("user", text))
        await self.event("transcript", text=text, final=True, item=ev.get("item_id"))
        self._record("user", text, turn_id=uuid.uuid4().hex[:12], audio_seconds=seconds, cost=cost)

    async def _caption(self, item: str, text: str, ev: dict) -> None:
        """OpenAI decides (JARVIS_LISTEN "openai"): the words of a turn he is already answering. They go into the
        transcript and the history; only his own voice coming back from the speakers (an echo) is taken out, and the
        reply to it stopped. Everything is logged, so a problem shows in the server log (owner, 30 November)."""
        seconds = self.heard_seconds.pop(item, 0.0)
        # The audio received during the sound (its trailing silence included), not OpenAI's padded span: the made-up
        # "Hello, Jarvis! How are you doing today?" was 7 words in 1.1 s received, but within a span long enough to pass.
        span = seconds or self.span_seconds.get(item, 0.0)
        self.span_seconds.pop(item, None)
        cost = _caption_cost(ev)
        if text and is_invented(text, span):
            # Words nobody said (owner, 2 December: "I haven't said these words to him"): a second of sound that came
            # back as a whole sentence, or a line speech recognition makes up. Not shown, not kept, and the reply to it
            # is stopped, like a sound with no words.
            log.info("Jarvis live: learner %s: %r from %.1f s is made up by speech recognition: not answered", self.user_id, text[:120], span)
            await self.event("heard_none", item=item)
            await self._drop(item)
            if self.current and self.current.item == item:
                await self._interrupt()
                await self.state("listening")
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=0.0, cost=cost)
            return
        if text and is_echo(text, self.last_said):
            log.info("Jarvis live: learner %s: his own voice came back from the speakers, dropped: %r", self.user_id, text[:120])
            await self.event("heard_none", item=item)
            await self._drop(item)
            if self.current and self.current.item == item:
                await self._interrupt()
                await self.state("listening")
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=0.0, cost=cost)
            return
        if not text and seconds < NO_WORDS_MAX:
            # A breath close to a phone, a cough, a tap (owner, 1 December: "i took breathe ... it sensed and listened"):
            # no words, so no reply; the one already started for it is stopped before it is heard.
            log.info("Jarvis live: learner %s: %.1f s heard, no words: not answered", self.user_id, seconds)
            await self.event("heard_none", item=item)
            await self._drop(item)
            if self.current and self.current.item == item:
                await self._interrupt()
                await self.state("listening")
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=0.0, cost=cost)
            return
        if not text:
            log.info("Jarvis live: learner %s: %.1f s heard, no caption (he still heard the audio)", self.user_id, seconds)
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=seconds, cost=cost)
            return
        log.info("Jarvis live: learner %s said (%.1f s): %r", self.user_id, seconds, text[:160])
        self.history.append(("user", text))
        await self.event("transcript", text=text, final=True, item=item)
        self._record("user", text, turn_id=uuid.uuid4().hex[:12], audio_seconds=seconds, cost=cost)

    async def _on_held(self, item: str, text: str, ev: dict) -> None:
        """The words of a sound over his voice: noise is dropped, a short "okay" lets him go on, speech stops him."""
        if is_noise(text) or is_echo(text, self.last_said) or is_invented(text, self.span_seconds.pop(item, 0.0)):
            await self._drop(item)
            self.heard_seconds.pop(item, None)
            self._record("user", "", turn_id=uuid.uuid4().hex[:12], audio_seconds=0.0, cost=_caption_cost(ev))
            await self._resume()
            return
        if is_backchannel(text):
            await self._resume()  # "okay", "right": they are following; he goes on, and the words stay in the talk
            self.history.append(("user", text))
            self._record("user", text, turn_id=uuid.uuid4().hex[:12], audio_seconds=self.heard_seconds.pop(item, 0.0),
                         cost=_caption_cost(ev))
            return
        await self._confirm_barge()
        await self.event("heard", item=item)
        await self._on_transcript(ev)  # recorded like any other turn (no longer held)
        await self._on_learner_turn(text=text)

    async def _skip_started(self, gate: Gate) -> None:
        """OpenAI has just started a reply that is not to be spoken: stop it, then ask for its replacement, if any."""
        if self.brain:
            try:
                await self.brain.cancel()
            except BrainError:
                pass
        if gate.then:
            await self._ask(gate.then)

    async def _cancel_gated(self, gate: Gate) -> None:
        """The sound was noise: the reply waiting behind its gate is cancelled before it says a word."""
        gate.noise = True
        gate.open.set()
        turn = self.current
        if turn and turn.gate is gate:
            await self._interrupt()  # nothing of it reached the browser: turn_start waits for the gate
            for item in turn.output_ids:  # OpenAI may have finished it already: its words leave the conversation
                await self._drop(item)
        elif self.pending and self.pending.get("gate") is gate and self.brain:
            try:
                await self.brain.cancel()  # OpenAI has not started it yet
            except BrainError:
                pass
        await self.state("speaking" if self._audible() else "listening")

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
        if self._talked_recently():  # this login counts as greeted: they spoke with him minutes ago
            await self.event("greeting", spoken=False, reason="spoke recently")
            return False
        with Session(engine) as db:
            ctx = self._context(db)
            recent = list(db.exec(select(JarvisTurn.text).where(JarvisTurn.user_id == self.user_id,
                                                                col(JarvisTurn.turn_id).startswith(GREETING_PREFIX))
                                  .order_by(col(JarvisTurn.created_at).desc()).limit(3)).all())
        await self.event("greeting", spoken=True, reason=decision.reason)
        await self.state("greeting")
        await self._ask(greeting.instructions(ctx, recent), prefix=GREETING_PREFIX)
        return True

    def _talked_recently(self) -> bool:
        """He spoke with them in the last RECENT_TALK seconds, in an earlier conversation (a reload, a new tab): no
        greeting and no opener, he just listens (owner, 1 December: "keep quiet", then a page reload brought "Good
        evening, Sir" again)."""
        since = utcnow() - timedelta(seconds=RECENT_TALK)
        with Session(engine) as db:
            row = db.exec(select(JarvisTurn.id).where(JarvisTurn.user_id == self.user_id, JarvisTurn.role == "jarvis",
                                                      JarvisTurn.session_id != (self.session_id or 0),
                                                      col(JarvisTurn.created_at) > since).limit(1)).first()
        return row is not None

    async def _open(self) -> bool:
        """They opened him (the panel, or the first connection they asked for): he starts the conversation, like a
        person (owner, 28 November). Not a proactive initiation: they asked for him. Not again within OPENER_GAP."""
        if self.brain is None or self.limited or self.user_speaking or (self.current and self.current.task and not self.current.task.done()):
            return False
        if self.last_spoken and time.monotonic() - self.last_spoken < OPENER_GAP:
            return False  # he has just spoken (a greeting, an answer): no starting over
        if self._talked_recently():
            return False
        with Session(engine) as db:
            if usage.today(db, self._user(db)).voice_left <= 0:
                return False
        await self._ask(self._instructions(INTRO_TASK if self._first_meeting() else OPENER_TASK))
        return True

    def _first_meeting(self) -> bool:
        """A visitor, or a learner he has never said a word to before this conversation."""
        if self.guest:
            return True
        with Session(engine) as db:
            said = db.exec(select(JarvisTurn.id).where(JarvisTurn.user_id == self.user_id, JarvisTurn.role == "jarvis",
                                                      JarvisTurn.session_id != (self.session_id or 0)).limit(1)).first()
        return said is None

    # ------------------------------------------------ speaking (Fish Audio)

    async def _ask(self, instructions: str | None = None, *, prefix: str = "", count_history: bool = True,
                   speak_aloud: bool = True, gate: Gate | None = None, item: str = "") -> None:
        """Asks OpenAI for his next reply; it becomes a turn when OpenAI starts it (response.created)."""
        if self.brain is None:
            return
        await self._interrupt()  # one reply at a time
        self.last_spoken = time.monotonic()
        self.pending = {"prefix": prefix, "count_history": count_history, "speak_aloud": speak_aloud, "gate": gate, "item": item}
        # The reply after a tool keeps these exact instructions (owner's test, 29 November: an unprompted line that looked
        # at the screen first lost its "one or two sentences" and ran on for 35 seconds).
        self.ask_with = (instructions, prefix, speak_aloud)
        try:
            await self.brain.respond(instructions)
        except BrainError as e:
            await self.event("error", **_brain_error(e))

    def _begin_turn(self, response: dict) -> None:
        self.busy_retries = 0
        how = self.pending or {"prefix": "", "count_history": True, "speak_aloud": True}
        self.pending = None
        self.turn_no += 1
        turn = Turn(number=self.turn_no, turn_id=how["prefix"] + uuid.uuid4().hex[:12], response_id=response.get("id"),
                    count_history=how["count_history"], speak_aloud=how["speak_aloud"], gate=how.get("gate"),
                    item=how.get("item") or "")
        self.turns[turn.response_id] = turn
        if turn.gate and turn.gate.noise:  # noise, or replaced, before OpenAI even started it: never spoken
            turn.interrupted = True
            asyncio.create_task(self._skip_started(turn.gate))
            return
        self.current = turn
        self.last_exchange = time.monotonic()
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
        if turn and calls:
            turn.looked = True  # he looked something up: what he wrote before it ("let me check ...") is not said
        if turn:
            turn.output_ids = [str(o["id"]) for o in response.get("output") or [] if o.get("id")]
            rest = " ".join(turn.new_buf.split())
            if rest and not " ".join(turn.full.lower().split()).startswith(rest.lower()) and not turn.interrupted:
                turn.full += " " + rest  # a short last part that was not a repeat
                await turn.queue.put(" " + rest)
            await turn.queue.put(None)
            if turn.gate and turn.gate.noise:  # a reply to noise leaves the conversation too
                for o in response.get("output") or []:
                    if o.get("id"):
                        await self._drop(str(o["id"]))
                return
        if calls and response.get("status") == "completed" and self.brain:
            # In a task: a look at the screen waits for the page, and OpenAI's events must keep flowing meanwhile.
            asyncio.create_task(self._run_tools(calls, self.turn_no, self.ask_with))

    async def _run_tools(self, calls: list[dict], asked_at: int, ask_with: tuple = (None, "", True)) -> None:
        """His tools: read-only answers from LabBox (the lesson step, the task, their code, the last check, progress)
        or from their page (the screen, the terminal). Then his reply, unless they have started a new turn since."""
        brain = self.brain
        for c in calls:
            name = str(c.get("name", ""))
            if name in screen.NAMES:
                out = await self._look(name)
            elif name == navigate.PANEL:
                out = await self._panel(c.get("arguments"))
            elif name in navigate.NAMES:
                out = await self._go(c.get("arguments"))
            elif name in history.NAMES:
                with Session(engine) as db:
                    user = self._user(db)
                    zone = context.learner_zone(engagement.get_profile(db, user.id).timezone, usage.preference(db, user.id).timezone)
                    try:
                        out = history.run(db, user, name, c.get("arguments"), zone, self.page.get("lab"))
                    except Exception as e:
                        out = f"The tool failed: {type(e).__name__}"
            else:
                with Session(engine) as db:
                    user = self._user(db)
                    probe = JarvisSession(user_id=self.user_id, lab_id=self.page.get("lab"), chapter_id=self.page.get("chapter"))
                    try:
                        out = jarvis.run_tool(db, user, probe, name, self.page.get("step"))[:12_000]
                    except Exception as e:
                        out = f"The tool failed: {type(e).__name__}"
            if brain is not self.brain or self.closed:
                return  # the connection was replaced meanwhile
            try:
                await brain.tool_output(str(c.get("call_id", "")), out)
            except BrainError:
                return
        if self.turn_no == asked_at and not self.user_speaking:
            instructions, prefix, spoken = ask_with  # the same instructions (an unprompted line stays one, and short)
            await self._ask(instructions, prefix=prefix, speak_aloud=spoken)

    async def _on_note(self, ev: dict) -> None:
        """A live note: added to the conversation quietly (he knows it the next time he speaks). After OFFER_AFTER failed
        Checks in a row on one task, he offers help once, if they let him speak first and nobody is talking."""
        kind = str(ev.get("kind") or "")
        now = time.monotonic()
        if kind not in NOTE_KINDS or self.brain is None or self.notes >= MAX_NOTES or now - self.note_at.get(kind, 0) < NOTE_GAP:
            return
        text = screen.redact(" ".join(str(ev.get("text") or "").split())[:1500])
        if not text:
            return
        with Session(engine) as db:
            pref = usage.preference(db, self.user_id)
            if not pref.screen:
                return  # notes are part of what he sees of their page
            zone = context.learner_zone(engagement.get_profile(db, self.user_id).timezone, pref.timezone)
        self.note_at[kind] = now
        self.last_action = now
        self.stuck_done = False
        self.notes += 1
        try:
            await self.brain.say_note(f"[LabBox, {datetime.now(zone):%H:%M}] {text}")
        except BrainError:
            return
        if kind == "chapter":  # a moment to speak up about (initiative.py), unless it is where they were when he connected
            place = (str(ev.get("lab") or ""), str(ev.get("chapter") or ""))
            first = not self.chapter_seen and now - self.started < 30  # the page settling on where they already were
            self.chapter_seen = True
            if (place[1] and place == self.start_place) or first:
                self.start_place = ("", "")  # coming back to it later counts as opening it
            else:
                opened = re.search(r"opened (.+?)\.?$", text)
                self.moments.append(initiative.Moment("chapter", now, opened.group(1) if opened else text[:200]))
        if kind != "check":
            return
        failing = [str(t)[:80] for t in (ev.get("failing") or [])][:20]
        self.fails = {t: self.fails.get(t, 0) + 1 for t in failing}  # a task that passed (or was not run) starts over
        due = [t for t in failing if self.fails[t] >= OFFER_AFTER and t not in self.offered]
        counts = re.search(r"(\d+) of (\d+) tasks passing", text)
        if due:
            self.offered.add(due[0])
            title = re.search(r'"([^"]+)" failed', text)
            self.moments.append(initiative.Moment("failed_twice", now, f'"{title.group(1)}"' if title else due[0]))
        elif not failing and counts and counts.group(1) == counts.group(2) and int(counts.group(2)) > 0:
            self.moments.append(initiative.Moment("chapter_done", now, text[:240]))
        elif not failing and counts and int(counts.group(1)) > 0:
            self.moments.append(initiative.Moment("check_passed", now, text[:240]))

    async def _panel(self, arguments: str | None) -> str:
        """Minimises or opens his own panel on their page (owner, 1 December: "Minimize the Jarvis screen" got a talk
        about browser window controls). The conversation goes on either way."""
        try:
            args = json.loads(arguments or "{}") or {}
        except ValueError:
            args = {}
        show = str(args.get("action") if isinstance(args, dict) else "").lower() == "open"
        await self.event("panel", open=show)
        log.info("Jarvis live: learner %s: panel %s", self.user_id, "opened" if show else "minimised")
        return ("Done: your panel is open." if show else
                "Done: your panel is minimised. You still listen and speak; your words show beside the small orb.")

    async def _go(self, arguments: str | None) -> str:
        """Opens a lab, chapter or step on their page (navigate.py works out where, and whether it may)."""
        try:
            args = json.loads(arguments or "{}") or {}
        except ValueError:
            args = {}
        with Session(engine) as db:
            target, where = navigate.resolve(db, self._user(db), args if isinstance(args, dict) else {}, self.page)
        log.info("Jarvis live: learner %s: open %s -> %s", self.user_id, json.dumps(args)[:200], json.dumps(target) if target else f"refused: {where}")
        if target is None:
            return f"Not opened: {where}"
        rid = uuid.uuid4().hex[:12]
        wait = asyncio.get_running_loop().create_future()
        self.page_waits[rid] = wait
        try:
            await self.event("navigate", id=rid, **target)
            answer = await asyncio.wait_for(wait, PAGE_WAIT + 1.5)
        except asyncio.TimeoutError:
            return "Their page did not answer in time; it may not have moved. Ask them to check."
        finally:
            self.page_waits.pop(rid, None)
        if not answer.get("ok"):
            return f"Their page could not open it ({str(answer.get('reason') or 'no reason given')[:200]})."
        # Wait until the page itself says it is there (a lab takes a moment to load; looking earlier saw the old one).
        arrived = PlaceWait(target)
        self.page_waits[rid + "-place"] = arrived
        arrived.check(self.page)
        try:
            await asyncio.wait_for(arrived.done.wait(), 8.0)
            there = "It is on their screen now."
        except asyncio.TimeoutError:
            there = "Their page is still loading it; give it a moment before looking at their screen."
        finally:
            self.page_waits.pop(rid + "-place", None)
        mode = {"read": " in Read mode", "action": " in Action mode"}.get(str(target.get("mode") or ""), "")
        log.info("Jarvis live: learner %s: page opened %s (%s)", self.user_id, where, there)
        return (f"Opened{mode}: {where}. {there} Tell them in a few words where you took them: exactly this place, "
                f"never a place you meant to open.")

    async def _on_presence(self, visible: bool, focused: bool) -> None:
        now = time.monotonic()
        if not visible and self.visible:
            self.hidden_at = now
        if visible and not self.visible and self.hidden_at and now - self.hidden_at >= AWAY_RETURN:
            self.moments.append(initiative.Moment("welcome_back", now, str(round((now - self.hidden_at) / 60))))
            self.started = now  # a fresh stretch of work: the break suggestion counts from here
            self.break_done = False
        if visible:
            self.hidden_at = None
        self.visible, self.focused = visible, focused

    def _titles(self) -> list[str]:
        """The titles on their screen now (the step's, the chapter's), so the laser finds them when he says them."""
        lab = jarvis._safe_lab(self.page.get("lab"))
        ch = next((c for c in lab.chapters if c.id == self.page.get("chapter")), None) if lab else None
        if not ch:
            return []
        steps = lab.chapter_steps(ch.id)
        step = self.page.get("step")
        title = steps[step].title if isinstance(step, int) and 0 <= step < len(steps) else None
        return [t for t in (title, ch.title) if t]

    def _where(self) -> str:
        """Where they are, in words, for his unprompted lines."""
        lab = jarvis._safe_lab(self.page.get("lab"))
        if not lab:
            return "LabBox (no lab open)"
        ch = next((c for c in lab.chapters if c.id == self.page.get("chapter")), None)
        out = lab.title + (f", chapter {jarvis._chapter_number(lab, ch.id)} \"{ch.title}\"" if ch else "")
        step = self.page.get("step")
        return out + (f", step {step + 1}" if isinstance(step, int) else "")

    def _may_lead(self, now: float) -> bool:
        """Whether he may speak up by himself right now: nobody talking or about to, the page in front of them, they are
        not typing, and a little time has passed since the last words."""
        return (self.brain is not None and not self.closed and not self.limited and self.voice_ok
                and not self.user_speaking and not self._audible() and self.current is None and self.pending is None
                and self.barge is None and not self.held and not self.gates and self.visible and self.focused
                and now - self.last_typing >= initiative.TYPING_QUIET
                and now - self.last_exchange >= get_settings().JARVIS_MOMENT_GAP)

    async def _initiative_loop(self) -> None:
        """He leads the conversation (initiative.py): every INITIATIVE_TICK, if it is a good moment, he speaks up about
        the freshest event, or, in a quiet stretch, checks in, offers a tip, or suggests a break."""
        s = get_settings()
        self.tip_after = s.JARVIS_TIP_SECONDS * random.uniform(0.85, 1.15)
        while not self.closed:
            await asyncio.sleep(INITIATIVE_TICK)
            now = time.monotonic()
            if now - self.chattiness_at > 15:
                with Session(engine) as db:
                    self.chattiness = usage.preference(db, self.user_id).chattiness or "leading"
                self.chattiness_at = now
            self.moments = [m for m in self.moments if now - m.at <= initiative.MOMENT_TTL]
            if self.chattiness == "quiet" or not self._may_lead(now):
                continue
            moment = next((m for m in reversed(self.moments) if initiative.allowed(self.chattiness, m.kind)), None)
            if moment is None:
                quiet = now - max(self.last_exchange, self.started)
                if (self.page.get("lab") and not self.stuck_done and now - self.last_action >= s.JARVIS_STUCK_SECONDS
                        and quiet >= s.JARVIS_STUCK_SECONDS and initiative.allowed(self.chattiness, "stuck")):
                    moment, self.stuck_done = initiative.Moment("stuck", now, self._where()), True
                elif (not self.break_done and now - self.started >= s.JARVIS_BREAK_MINUTES * 60
                      and initiative.allowed(self.chattiness, "break")):
                    moment, self.break_done = initiative.Moment("break", now, str(round((now - self.started) / 60))), True
                elif (not self.tip_done and quiet >= self.tip_after and now - self.last_action <= 180
                      and initiative.allowed(self.chattiness, "tip")):
                    moment, self.tip_done = initiative.Moment("tip", now, self._where()), True
                    self.tip_after = s.JARVIS_TIP_SECONDS * random.uniform(0.85, 1.15)
            if moment is None:
                continue
            log.info("Jarvis leads: %s (learner %s)", moment.kind, self.user_id)
            if moment in self.moments:
                self.moments.remove(moment)
            self.moments = [m for m in self.moments if m.kind not in ("chapter", "check_passed")]  # older news: let go
            self.last_exchange = now
            try:
                await self._ask(self._instructions(f"{CONVERSATION_TASK}\n\n{initiative.task(moment)}\n\n{SHORT_REPLY}"),
                                prefix="i-")
            except Exception:
                log.exception("Jarvis live: speaking up failed")

    async def _look(self, name: str) -> str:
        """Asks their page what it shows (get_screen, get_terminal), if they allow it."""
        with Session(engine) as db:
            if not usage.preference(db, self.user_id).screen:
                return "They have switched off letting you see their screen and terminal (Jarvis settings)."
        rid = uuid.uuid4().hex[:12]
        wait = asyncio.get_running_loop().create_future()
        self.page_waits[rid] = wait
        try:
            await self.event("screen_request", id=rid, what="terminal" if name == "get_terminal" else "screen")
            data = await asyncio.wait_for(wait, PAGE_WAIT)
        except asyncio.TimeoutError:
            return "Their page did not answer in time (it may be closed or busy): you cannot see their screen right now."
        finally:
            self.page_waits.pop(rid, None)
        if data is None:
            return "Their page declined to share the screen (they switched it off)."
        return screen.describe(data, name)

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
        if turn.gate:  # his voice is ready and the words are being written; he speaks once the sound proved to be speech
            try:
                await asyncio.wait_for(turn.gate.open.wait(), HOLD_WAIT)
            except asyncio.TimeoutError:
                pass
            if turn.gate.noise:  # it was noise: close his voice unheard
                if pump:
                    pump.cancel()
                if voice:
                    await voice.close()
                return
        await self.event("turn_start", turn=turn.number, turn_id=turn.turn_id)
        await self.state("speaking" if voice else "processing")
        with Session(engine) as db:
            turn.marks = pointing.MarkReader(enabled=usage.preference(db, self.user_id).screen)
        unprompted = turn.turn_id.startswith("i-")  # his own initiative: written whole first, then kept short
        whole: list[str] = []
        first: str | None = None  # a reply's first sentence waits a moment: if he then looks something up, it was
        spoken_any = False  # only "let me take a quick look ..." (owner's tests, 29 November), and it is not said
        try:
            while True:
                try:
                    delta = await (asyncio.wait_for(turn.queue.get(), FIRST_WAIT) if first is not None else turn.queue.get())
                except asyncio.TimeoutError:
                    delta = ""  # no second sentence yet: the first may go now (unless he is looking something up)
                if first is not None and (delta != "" or not turn.looked) and (delta is not None or not turn.looked):
                    if not turn.looked:
                        await self._piece(turn, voice, first)
                        spoken_any = True
                    first = None
                if delta is None:
                    break
                text = turn.marks.feed(delta)  # his [[marks]] out first: never spoken
                if unprompted:
                    whole.append(text)
                    continue
                for piece in chunker.feed(text):
                    if not spoken_any and first is None:
                        first = piece
                        continue
                    if not turn.looked or spoken_any:
                        await self._piece(turn, voice, piece)
                        spoken_any = True
            if not turn.interrupted:
                rest = turn.marks.flush()
                if unprompted:  # written whole: words before a look ("I'll take a quick look ...") are dropped
                    pieces = [] if turn.looked else initiative.trim("".join(whole) + rest)
                else:
                    pieces = chunker.feed(rest) + chunker.flush()
                    if turn.looked and not spoken_any:
                        pieces = []  # all of it came before a look: narration
                for piece in pieces:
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
            # What was actually said: the sentences handed to the voice (their title already tamed); OpenAI's own text
            # only when nothing was spoken.
            text = turn.text if (turn.interrupted or turn.text) else pointing.strip_all(turn.full.strip())
            if text and turn.speak_aloud:
                if turn.title_used:
                    self.titles_said += 1
                self.title_gap = 0 if turn.title_used else self.title_gap + 1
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
        piece, points = pointing.take(piece, turn.marks.targets if turn.marks else [])
        if not piece:
            return
        if turn.marks and turn.marks.enabled:  # the laser also follows what he names, marks or not
            for t in pointing.auto(piece, self._titles()):
                if len(turn.pointed) < pointing.MAX_POINTS and t not in points and t not in turn.pointed:
                    points.append(t)
            turn.pointed += [p for p in points if p not in turn.pointed]
        piece = self._within_length(turn, without_dashes(piece))
        if not piece:
            return
        piece = self._tame_title(turn, piece)
        if (self.title and turn.speak_aloud and not turn.text and not turn.title_used and self.title_gap >= self._gap_due()
                and not re.search(rf"\b{re.escape(self.title)}\b", piece)):
            # On every reply TITLE_GAPS makes due (owner, 30 November: "at least 1 time sir"; 1 December: "2 then 1"): the
            # model forgot, so the first sentence of this reply ends with it.
            piece = with_title(piece, self.title)
            turn.title_used = True
        turn.text += (" " if turn.text else "") + piece
        await self.event("reply_text", turn=turn.number, text=piece, **({"points": points} if points else {}))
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
        log.info("Jarvis live: conversation %s of learner %s ended (%.0f s)", self.session_id, self.user_id,
                 time.monotonic() - self.started)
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
        if len(turns) >= 2 and not self.guest:  # a visitor's talk leaves no memory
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

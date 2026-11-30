"""A rigorous real check of the live Jarvis (owner, 30 November: "test rigorously").

It plays the part of a browser tab: it signs a test account in on the DEVELOPMENT backend, opens the Jarvis WebSocket,
streams a microphone at real speed (24 kHz 16-bit mono, 20 ms frames), plays his Fish Audio voice on a simulated
speaker (a playback clock like the browser's), and can leak that speaker back into the microphone (echo, as on a laptop
whose echo cancellation fails or leaves a residue). Every event is timestamped; each scenario prints what was heard,
what he said, and the delays: end of speech -> turn detected -> first words -> first sound.

Real OpenAI (Realtime, captions) and Fish Audio (its free model) are used: a few cents a run. Dev only: the backend
must run with the licensed test voice in its environment (FISH_VOICE_ID of Fish Official "Adrian"), never the owner's.

    backend/.venv/bin/python tools/jarvis_rig.py [scenario ...]
"""
import asyncio
import json
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field

import httpx
import websockets

BASE = os.environ.get("RIG_BASE", "http://localhost:8000")
if any(x in BASE for x in ("gauravships", "telusko.com", ":8100", ":8180")):
    raise SystemExit("never against a live site")
RATE = 24000
FRAME = 480  # samples in 20 ms
TMP = tempfile.mkdtemp(prefix="jarvis-rig-")


# ------------------------------------------------------------------ audio


def speech(text: str, voice: str = "en-us", speed: int = 160, gain_db: float = 0.0) -> list[int]:
    """espeak-ng speech as 24 kHz samples."""
    wav = os.path.join(TMP, f"s{random.randint(0, 10**9)}.wav")
    subprocess.run(["espeak-ng", "-v", voice, "-s", str(speed), "-w", wav, text], check=True)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav, "-ar", str(RATE), "-ac", "1", "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    g = 10 ** (gain_db / 20)
    return [int(v * g) for v in struct.unpack(f"<{len(raw) // 2}h", raw)]


def noise(seconds: float, kind: str, gain_db: float) -> list[int]:
    src = {"pink": "anoisesrc=color=pink:amplitude=0.5", "fan": "anoisesrc=color=brown:amplitude=0.6",
           "clicks": "aevalsrc='if(lt(mod(t,0.18),0.012),0.7*sin(2*PI*2500*t)*random(0),0)'"}[kind]
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-t", str(seconds), "-i", f"{src}:r={RATE}" if kind != "clicks" else src,
                          "-ar", str(RATE), "-ac", "1", "-af", f"volume={gain_db}dB", "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    return list(struct.unpack(f"<{len(raw) // 2}h", raw))


def rms_db(samples: list[int]) -> float:
    if not samples:
        return -120.0
    return 20 * math.log10(max(1e-9, math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768))


# ------------------------------------------------------------------ one scenario


@dataclass
class Scenario:
    name: str
    what: str
    segments: list  # (start second, samples, label)
    seconds: float
    expect: str
    echo_db: float | None = None  # his voice leaking into the microphone at this level (None: no leak)
    barge_after_audio: tuple | None = None  # (seconds after his first sound, samples, label): speak over him


@dataclass
class Run:
    events: list = field(default_factory=list)  # (t, dict)
    first_audio: dict = field(default_factory=dict)  # turn -> t of first frame
    audio_bytes: dict = field(default_factory=dict)
    said_at: list = field(default_factory=list)  # (start, end, label) of what the "learner" said


async def run(sc: Scenario, token: str) -> Run:
    async with httpx.AsyncClient(base_url=BASE, timeout=20) as api:
        t = await api.post("/api/jarvis/live/ticket", headers={"Authorization": f"Bearer {token}"})
        t.raise_for_status()
        ticket = t.json()["ticket"]
    url = BASE.replace("http", "ws") + "/api/jarvis/live/ws"
    r = Run()
    total = int(sc.seconds * RATE)
    mic = [0] * total
    for start, samples, label in sc.segments:
        i = int(start * RATE)
        for k, v in enumerate(samples):
            if i + k < total:
                mic[i + k] += v
        r.said_at.append((start, start + len(samples) / RATE, label))
    playback: list[int] = []  # what the "speakers" will play, in order
    current_turn = {"n": None}
    barge_plan = {"due": None, "done": False}
    t0 = time.monotonic()
    async with websockets.connect(url, max_size=None) as ws:
        await ws.send(json.dumps({"type": "hello", "ticket": ticket, "tab_id": f"rig-{sc.name}", "greet": False, "open": False,
                                  "page": {"lab": "python-basics", "chapter": "first-program", "step": 0, "mode": "action"}}))

        async def receive():
            async for m in ws:
                now = time.monotonic() - t0
                if isinstance(m, bytes):
                    turn, seq = struct.unpack("<II", m[:8])
                    if current_turn["n"] is not None and turn != current_turn["n"]:
                        continue  # stale frames of an interrupted turn: the browser drops them too
                    r.first_audio.setdefault(turn, now)
                    r.audio_bytes[turn] = r.audio_bytes.get(turn, 0) + len(m) - 8
                    playback.extend(struct.unpack(f"<{(len(m) - 8) // 2}h", m[8:]))
                    if sc.barge_after_audio and barge_plan["due"] is None:
                        barge_plan["due"] = now + sc.barge_after_audio[0]
                    continue
                ev = json.loads(m)
                r.events.append((now, ev))
                if ev["type"] == "turn_start":
                    current_turn["n"] = ev["turn"]
                elif ev["type"] == "barge_in":
                    playback.clear()  # the browser empties its queue

        async def microphone():
            i = 0
            playing = False
            extra: list[int] = []
            while i < total:
                now = time.monotonic() - t0
                if barge_plan["due"] is not None and not barge_plan["done"] and now >= barge_plan["due"]:
                    barge_plan["done"] = True
                    extra = list(sc.barge_after_audio[1])
                    r.said_at.append((now, now + len(extra) / RATE, sc.barge_after_audio[2]))
                frame = mic[i:i + FRAME]
                spoken = playback[:FRAME]
                del playback[:FRAME]
                if extra:
                    frame = [a + b for a, b in zip(frame, extra[:FRAME] + [0] * (FRAME - len(extra[:FRAME])))]
                    del extra[:FRAME]
                if sc.echo_db is not None and spoken:
                    g = 10 ** (sc.echo_db / 20)
                    frame = [a + int(b * g) for a, b in zip(frame, spoken + [0] * (FRAME - len(spoken)))]
                if bool(spoken) != playing:
                    playing = bool(spoken)
                    await ws.send(json.dumps({"type": "playing", "on": playing}))
                frame = [max(-32768, min(32767, v)) for v in frame]
                await ws.send(struct.pack(f"<{len(frame)}h", *frame))
                i += FRAME
                await asyncio.sleep(max(0.0, (i / RATE) - (time.monotonic() - t0)))
            await ws.send(json.dumps({"type": "end"}))

        rx = asyncio.create_task(receive())
        try:
            await microphone()
            await asyncio.sleep(1.0)
        finally:
            rx.cancel()
    return r


# ------------------------------------------------------------------ report


def report(sc: Scenario, r: Run) -> dict:
    ev = r.events
    heard = [t for t, e in ev if e["type"] == "heard"]
    transcripts = [(t, e["text"]) for t, e in ev if e["type"] == "transcript"]
    barges = [t for t, e in ev if e["type"] == "barge_in"]
    replies: dict = {}
    for t, e in ev:
        if e["type"] == "reply_text":
            replies.setdefault(e["turn"], []).append((t, e["text"]))
    errors = [e for _, e in ev if e["type"] == "error"]
    print(f"\n=== {sc.name}: {sc.what}")
    print(f"    expected: {sc.expect}")
    for s, e, label in r.said_at:
        print(f"    learner  {s:5.1f}-{e:5.1f}s  {label}")
    for t, text in transcripts:
        print(f"    caption  {t:5.1f}s  {text!r}")
    print(f"    turns detected at: {', '.join(f'{t:.1f}s' for t in heard) or 'none'}")
    if barges:
        print(f"    stopped him (barge_in) at: {', '.join(f'{t:.1f}s' for t in barges)}")
    for n, parts in replies.items():
        sound = r.first_audio.get(n)
        print(f"    jarvis   turn {n} {parts[0][0]:5.1f}s (sound {sound:.1f}s): {' '.join(p for _, p in parts)[:300]}"
              if sound else f"    jarvis   turn {n} {parts[0][0]:5.1f}s (no sound): {' '.join(p for _, p in parts)[:300]}")
    for e in errors:
        print(f"    ERROR    {e}")
    # delays for each thing the learner said that was answered
    delays = []
    for s, e, label in r.said_at:
        h = next((t for t in heard if t >= e - 0.3), None)
        if h is None or h - e > 6:
            continue
        first = min((parts[0][0] for parts in replies.values() if parts[0][0] >= h), default=None)
        sound = min((v for v in r.first_audio.values() if v >= h), default=None)
        delays.append((label, h - e, (first - e) if first else None, (sound - e) if sound else None))
    for label, d_turn, d_words, d_sound in delays:
        print(f"    delay    {label[:40]!r}: turn +{d_turn:.2f}s, words +{d_words:.2f}s, sound "
              + (f"+{d_sound:.2f}s" if d_sound else "none"))
    return {"name": sc.name, "turns": len(heard), "barges": len(barges), "errors": len(errors),
            "captions": [t for _, t in transcripts], "replies": len(replies), "delays": delays}


def scenarios() -> list[Scenario]:
    q = lambda text, **k: speech(text, **k)  # noqa: E731
    return [
        Scenario("english", "a clear English question", [(2, q("What is a variable in Python? Keep it short please."), "What is a variable in Python?")],
                 22, "one turn, a short answer about variables"),
        Scenario("hindi", "Hindi in Hindi script", [(2, q("पायथन में लिस्ट क्या होती है? छोटे में बताओ।", voice="hi"), "Python mein list kya hoti hai (Hindi)")],
                 22, "one turn, an answer about lists; caption in English letters"),
        Scenario("hinglish", "Hinglish read aloud", [(2, q("Python mein list kya hoti hai? Thoda samjhao."), "Python mein list kya hoti hai? (Hinglish)")],
                 22, "one turn, an answer about lists"),
        Scenario("short", "one-word answers", [(2, q("Yes."), "Yes."), (14, q("Okay."), "Okay.")],
                 26, "two turns, each answered"),
        Scenario("pause", "a 1.2 s pause inside one thought",
                 [(2, q("I want to learn about loops"), "I want to learn about loops"), (2 + 1.9 + 1.2, q("and also about functions."), "...and also about functions.")],
                 24, "ideally one turn (a split into two is tolerable)"),
        Scenario("barge", "talking over his long answer",
                 [(2, q("Explain step by step how a for loop works in Python."), "Explain step by step how a for loop works")],
                 40, "he stops within a second of 'Wait, stop', then answers it",
                 barge_after_audio=(3.0, speech("Wait, stop. Just say yes or no."), "Wait, stop. Just say yes or no.")),
        Scenario("noise", "room noise, no speech", [(2, noise(3, "pink", -30), "pink noise -30 dB"), (7, noise(4, "clicks", -22), "keyboard clicks"),
                                                    (13, noise(6, "fan", -28), "fan hum -28 dB")], 22, "no turns at all"),
        Scenario("tv", "a TV talking quietly in the room, no learner",
                 [(2, q("And now the weather. Tomorrow will be cloudy with light rain in the evening.", voice="en-gb", gain_db=-22), "TV at -22 dB"),
                  (9, q("Prices of vegetables went up again this week in the city markets.", voice="en-gb", gain_db=-22), "TV at -22 dB")],
                 20, "no turns (a TV this quiet should not count as the learner)"),
        Scenario("quiet", "the learner far from the microphone", [(2, q("How do I print a message in Python?", gain_db=-24), "How do I print a message? (-24 dB)")],
                 22, "one turn, answered"),
        Scenario("echo-residual", "his voice leaking at -30 dB (what echo cancellation usually leaves)",
                 [(2, q("Explain what a function is in Python, in detail."), "Explain what a function is")], 40,
                 "he finishes his answer without stopping himself", echo_db=-30),
        Scenario("echo-raw", "his voice leaking at -10 dB (no echo cancellation at all)",
                 [(2, q("Explain what a function is in Python, in detail."), "Explain what a function is")], 40,
                 "worst case: shows whether he cuts himself off", echo_db=-10),
    ]


async def main(names: list[str]) -> None:
    pick = [s for s in scenarios() if not names or s.name in names]
    async with httpx.AsyncClient(base_url=BASE, timeout=20) as api:
        user = f"rig{random.randint(10**7, 10**8)}"
        r = await api.post("/api/auth/signup", json={"username": user, "password": "rigtest123"})
        r.raise_for_status()
        token, uid = r.json()["token"], r.json()["user"]["id"]
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
    from sqlmodel import Session
    from app.db import engine
    from app.models import User
    with Session(engine) as s:  # Jarvis's voice is for Pro learners
        u = s.get(User, uid)
        u.plan = "pro"
        s.add(u)
        s.commit()
    print(f"test account {user} (id {uid}) on {BASE}")
    results = []
    for sc in pick:
        results.append(report(sc, await run(sc, token)))
        await asyncio.sleep(2)
    print("\n=== summary")
    for x in results:
        print(f"    {x['name']:14} turns {x['turns']}  barge_in {x['barges']}  replies {x['replies']}  errors {x['errors']}")
    print(f"\n(test account id {uid}: remove with scripts/labbox test-accounts cleanup --since-id {uid})")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))

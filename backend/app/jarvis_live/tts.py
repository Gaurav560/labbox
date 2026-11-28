"""Fish Audio speaks every word Jarvis says (specs/jarvis.md, Part 2.2). There is no other voice and no fallback.

The documented real-time protocol (docs.fish.audio, "WebSocket TTS", read 28 November 2026):
- connect to wss://api.fish.audio/v1/tts/live with the headers `Authorization: Bearer <key>` and `model: <model>`;
- every message is MessagePack;
- the client sends {"event": "start", "request": {...}} once (the same fields as the HTTP TTS body), then
  {"event": "text", "text": "..."} for each piece, {"event": "flush"} to make it speak what it has, and finally
  {"event": "stop"} (not "close");
- the server sends {"event": "audio", "audio": <bytes>} many times, then {"event": "finish", "reason": "stop" | "error"}.

Fish Audio documents no cancel message. When the learner interrupts, `close()` ends the socket: the documented
protocol leaves that as the only way to stop generation early, and the session drops any late audio anyway.
"""
import asyncio
from collections.abc import AsyncIterator

import msgpack
import websockets

from ..config import get_settings

LIVE_URL = "wss://api.fish.audio/v1/tts/live"
SAMPLE_RATE = 24_000  # PCM, 16-bit, mono: the browser plays it at once and can stop it exactly
CONNECT_TIMEOUT = 10.0
FIRST_AUDIO_TIMEOUT = 15.0


class TtsError(Exception):
    """code: "not_configured", "auth", "no_credit", "voice", "unavailable", "protocol"."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _start_request(voice_id: str) -> dict:
    # prosody.speed: Fish Audio's own speaking rate (1 is the voice's natural pace); it changes the pace without
    # changing the pitch. Measured 28 November: 1.0 gave 2.5 words a second, 1.15 gave 2.9, 1.3 gave 3.2.
    # prosody.volume: decibels. Measured 28 November: at 0 his speech averages -20 dBFS with peaks at -5.6; +6 gave
    # -14.6 but peaks at 0 dBFS, and the owner heard the boost as distortion, so the default is 0.
    s = get_settings()
    speed = max(0.5, min(2.0, s.FISH_SPEED))
    volume = max(-10.0, min(10.0, s.FISH_VOLUME))
    return {"text": "", "reference_id": voice_id, "format": "pcm", "sample_rate": SAMPLE_RATE,
            "latency": "balanced", "normalize": True, "chunk_length": 200, "prosody": {"speed": speed, "volume": volume}}


class FishVoice:
    """One spoken reply. Feed it text pieces with say(), call end() after the last one, and read audio() until it
    finishes; close() stops it at once (an interruption)."""

    def __init__(self, url: str = LIVE_URL):
        self.url = url
        self.ws = None
        self.bytes_sent = 0  # UTF-8 bytes of text: what Fish Audio bills
        self.closed = False

    async def open(self) -> None:
        s = get_settings()
        if not s.FISH_API_KEY or not s.FISH_VOICE_ID:
            raise TtsError("not_configured", "Fish Audio is not configured (FISH_API_KEY and FISH_VOICE_ID in backend/.env)")
        try:
            self.ws = await asyncio.wait_for(websockets.connect(
                self.url, additional_headers={"Authorization": f"Bearer {s.FISH_API_KEY}", "model": s.FISH_TTS_MODEL},
                max_size=None, open_timeout=CONNECT_TIMEOUT), CONNECT_TIMEOUT + 1)
        except websockets.InvalidStatus as e:
            status = e.response.status_code
            raise TtsError("auth" if status in (401, 403) else "no_credit" if status == 402 else "unavailable",
                           f"Fish Audio refused the connection ({status})") from e
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException) as e:
            raise TtsError("unavailable", f"Fish Audio could not be reached ({type(e).__name__})") from e
        await self._send({"event": "start", "request": _start_request(s.FISH_VOICE_ID)})

    async def _send(self, msg: dict) -> None:
        if self.ws is None or self.closed:
            return
        try:
            await self.ws.send(msgpack.packb(msg, use_bin_type=True))
        except websockets.WebSocketException as e:
            raise TtsError("unavailable", f"Fish Audio connection lost ({type(e).__name__})") from e

    async def say(self, text: str) -> None:
        """One piece (usually a sentence), spoken as soon as Fish Audio has it."""
        if not text.strip():
            return
        piece = text if text.endswith(" ") else text + " "
        self.bytes_sent += len(piece.encode())
        await self._send({"event": "text", "text": piece})
        await self._send({"event": "flush"})

    async def end(self) -> None:
        await self._send({"event": "stop"})

    async def audio(self) -> AsyncIterator[bytes]:
        """PCM chunks until Fish Audio finishes; raises TtsError if it reports an error."""
        if self.ws is None:
            return
        first = True
        while not self.closed:
            try:
                raw = await asyncio.wait_for(self.ws.recv(), FIRST_AUDIO_TIMEOUT if first else 30.0)
            except websockets.ConnectionClosed:
                return
            except asyncio.TimeoutError as e:
                raise TtsError("unavailable", "Fish Audio stopped sending audio") from e
            if isinstance(raw, str):
                continue  # the protocol is binary MessagePack; anything else is not ours to read
            msg = msgpack.unpackb(raw, raw=False)
            event = msg.get("event")
            if event == "audio":
                first = False
                chunk = msg.get("audio") or b""
                if chunk:
                    yield bytes(chunk)
            elif event == "finish":
                if msg.get("reason") == "error":
                    raise TtsError("voice", "Fish Audio could not speak this (check FISH_VOICE_ID and the model)")
                return
            # other events: ignored, as the documentation advises

    async def close(self) -> None:
        self.closed = True
        if self.ws is not None:
            try:
                await self.ws.close()
            except websockets.WebSocketException:
                pass

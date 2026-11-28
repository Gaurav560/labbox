"""Speech recognition for Jarvis (specs/jarvis.md, Part 3.5): OpenAI gpt-transcribe over the Realtime WebSocket, in
a transcription session (developers.openai.com/api/docs/guides/realtime-transcription, read 28 November 2026).

- connect to wss://api.openai.com/v1/realtime?intent=transcription with the server's API key (never the browser);
- configure with session.update: type "transcription", PCM 24 kHz input, the transcription model, turn_detection null
  (the browser's voice activity detection decides when an utterance ends; the model documents no server VAD);
- send audio with input_audio_buffer.append (base64), end the utterance with input_audio_buffer.commit;
- the transcript arrives as conversation.item.input_audio_transcription.delta events, then ...completed
  (field "transcript"), or ...failed.

It is independent of the voice provider: recognition is OpenAI's, speech is Fish Audio's.
"""
import asyncio
import base64
import json

import websockets

from ..config import get_settings

REALTIME_URL = "wss://api.openai.com/v1/realtime?intent=transcription"
SAMPLE_RATE = 24_000
TRANSCRIPT_TIMEOUT = 15.0


class SttError(Exception):
    pass


class OpenAiTranscriber:
    """One connection for a whole live session; each utterance is append()... then commit()."""

    def __init__(self, url: str = REALTIME_URL):
        self.url = url
        self.ws = None
        self.seconds = 0.0  # audio sent, for the cost record
        self._pending: asyncio.Queue = asyncio.Queue()
        self._reader: asyncio.Task | None = None

    async def open(self) -> None:
        s = get_settings()
        if not s.OPENAI_API_KEY:
            raise SttError("speech recognition is not configured (OPENAI_API_KEY in backend/.env)")
        try:
            self.ws = await websockets.connect(self.url, additional_headers={"Authorization": f"Bearer {s.OPENAI_API_KEY}"},
                                               max_size=None, open_timeout=10)
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException) as e:
            raise SttError(f"speech recognition could not be reached ({type(e).__name__})") from e
        await self.ws.send(json.dumps({"type": "session.update", "session": {
            "type": "transcription",
            "audio": {"input": {"format": {"type": "audio/pcm", "rate": SAMPLE_RATE},
                                "transcription": {"model": s.JARVIS_STT_MODEL},
                                "turn_detection": None}}}}))
        self._reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        try:
            async for raw in self.ws:
                ev = json.loads(raw)
                kind = ev.get("type", "")
                if kind == "conversation.item.input_audio_transcription.completed":
                    await self._pending.put(("text", ev.get("transcript", "")))
                elif kind == "conversation.item.input_audio_transcription.failed":
                    await self._pending.put(("error", json.dumps(ev.get("error") or ev)[:300]))
                elif kind == "error":
                    err = ev.get("error") or {}
                    # An empty buffer at commit is not a failure: the utterance was silence.
                    if err.get("code") == "input_audio_buffer_commit_empty":
                        await self._pending.put(("text", ""))
                    else:
                        await self._pending.put(("error", str(err.get("message") or err)[:300]))
        except websockets.ConnectionClosed:
            await self._pending.put(("error", "speech recognition connection closed"))

    @property
    def alive(self) -> bool:
        """False once the connection has closed or failed (OpenAI ends idle sessions): the session opens a new one."""
        return self.ws is not None and self._reader is not None and not self._reader.done()

    def reset(self) -> None:
        """Forgets results nobody waits for any more (a new utterance starts clean)."""
        while not self._pending.empty():
            self._pending.get_nowait()

    async def append(self, pcm: bytes) -> None:
        if not pcm or self.ws is None:
            return
        self.seconds += len(pcm) / (SAMPLE_RATE * 2)
        await self.ws.send(json.dumps({"type": "input_audio_buffer.append", "audio": base64.b64encode(pcm).decode()}))

    async def clear(self) -> None:
        """Throws away audio not yet committed (an utterance that turned out to be noise)."""
        if self.ws is not None:
            await self.ws.send(json.dumps({"type": "input_audio_buffer.clear"}))

    async def commit(self) -> str:
        """Ends the utterance; gives back its transcript ("" for silence)."""
        if self.ws is None:
            raise SttError("speech recognition is not open")
        await self.ws.send(json.dumps({"type": "input_audio_buffer.commit"}))
        try:
            kind, value = await asyncio.wait_for(self._pending.get(), TRANSCRIPT_TIMEOUT)
        except asyncio.TimeoutError as e:
            raise SttError("speech recognition did not answer in time") from e
        if kind == "error":
            raise SttError(value)
        return value.strip()

    async def close(self) -> None:
        if self._reader:
            self._reader.cancel()
        if self.ws is not None:
            try:
                await self.ws.close()
            except websockets.WebSocketException:
                pass

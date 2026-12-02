"""Jarvis's ears and mind: one OpenAI Realtime connection per conversation, answering in TEXT (owner, 28 November,
night: "use open ai real time to answer and listen and fish audio to just speak").

The model hears the learner's audio itself (no separate transcription step), decides when they have finished with
semantic turn detection (the same that made the realtime Jarvis feel human), and writes its reply as text, which the
session streams sentence by sentence to Fish Audio. OpenAI never speaks: output_modalities is ["text"].

Documented protocol (developers.openai.com/api/docs/guides/realtime-conversations and the server events reference):
- connect to wss://api.openai.com/v1/realtime?model=<model> with the server's key (never the browser);
- session.update {type: "realtime", output_modalities: ["text"], instructions, tools, audio.input: PCM 24 kHz,
  transcription (for captions), noise_reduction, turn_detection: semantic_vad};
- input_audio_buffer.append (base64 PCM) continuously; the server sends input_audio_buffer.speech_started,
  speech_stopped and committed;
- response.create (the session asks for each reply itself: create_response is off, so limits are checked first);
  response.created, response.output_text.delta, response.done (with usage and any function calls);
- conversation.item.input_audio_transcription.completed: what the learner said (captions, history, memory).
"""
import asyncio
import base64
import json
from collections.abc import AsyncIterator

import websockets

from ..config import get_settings

REALTIME_URL = "wss://api.openai.com/v1/realtime?model={model}"
# No vocabulary hint for the caption model (owner, 28 November, night: it "typed words I didn't speak"): a hint listing
# the labs and Hindi made it invent whole sentences from a short noise ("main Python seekhna chahta hoon", "let's start
# with Python, Java, and JavaScript").


def caption_hint() -> str:
    """What the caption model should expect (owner's test, 1 December: "keep quiet" came out as "Keyword", "Rust" as
    "Rest" and "Draft", Hindi words as Turkish): the speaker and the names they say."""
    from ..labs import all_labs
    names = ", ".join(["LabBox", "Jarvis", *sorted({lab.title for lab in all_labs()})])
    # No "talking to Jarvis" framing (2 December): with it, a one-second noise came back as "Hello, Jarvis! How are you
    # doing today?". The language and the names only.
    return ("Indian English or Hinglish (Hindi written in Latin letters, never another script or language). "
            f"Names that may come up: {names}.")[:1000]


class BrainError(Exception):
    pass


class RealtimeBrain:
    """One connection. Events come out of events(); the session decides what to do with them."""

    def __init__(self, url: str | None = None):
        self.url = url
        self.ws = None
        self._reader: asyncio.Task | None = None
        self._events: asyncio.Queue = asyncio.Queue()
        self.noise: str | None = None  # noise reduction for this connection ("near_field" on phones); None: the setting

    @property
    def alive(self) -> bool:
        return self.ws is not None and self._reader is not None and not self._reader.done()

    async def open(self, instructions: str, tools: list[dict], history: list[tuple[str, str]] | None = None) -> None:
        s = get_settings()
        if not s.OPENAI_API_KEY:
            raise BrainError("OpenAI is not configured (OPENAI_API_KEY in backend/.env)")
        url = self.url or REALTIME_URL.format(model=s.JARVIS_MODEL)
        try:
            self.ws = await websockets.connect(url, additional_headers={"Authorization": f"Bearer {s.OPENAI_API_KEY}"},
                                               max_size=None, open_timeout=10)
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException) as e:
            raise BrainError(f"OpenAI Realtime could not be reached ({type(e).__name__})") from e
        audio_in: dict = {
            "format": {"type": "audio/pcm", "rate": 24000},
            "turn_detection": {"type": "semantic_vad", "eagerness": s.JARVIS_EAGERNESS,
                               "create_response": False, "interrupt_response": False},  # the session decides (noise must not stop him)
        }
        noise = s.JARVIS_NOISE_REDUCTION if self.noise is None else self.noise
        if noise:  # "far_field" for laptop microphones and speakers, "near_field" for headsets and phones held close
            audio_in["noise_reduction"] = {"type": noise}
        if s.JARVIS_CAPTION_MODEL:
            audio_in["transcription"] = {"model": s.JARVIS_CAPTION_MODEL}
            if s.JARVIS_CAPTION_LANGUAGE:
                audio_in["transcription"]["language"] = s.JARVIS_CAPTION_LANGUAGE
            audio_in["transcription"]["prompt"] = caption_hint()
        await self._send({"type": "session.update", "session": {
            "type": "realtime", "output_modalities": ["text"], "instructions": instructions, "tools": tools,
            "tool_choice": "auto", "max_output_tokens": s.JARVIS_TEXT_MAX_OUTPUT_TOKENS, "audio": {"input": audio_in}}})
        for role, text in (history or [])[-12:]:  # a reconnection keeps the conversation so far
            await self._send({"type": "conversation.item.create", "item": {
                "type": "message", "role": "user" if role == "user" else "assistant",
                "content": [{"type": "input_text" if role == "user" else "output_text", "text": text}]}})
        self._reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        try:
            async for raw in self.ws:
                if isinstance(raw, str):
                    await self._events.put(json.loads(raw))
        except websockets.ConnectionClosed:
            pass
        finally:
            await self._events.put({"type": "brain.closed"})

    async def _send(self, msg: dict) -> None:
        if self.ws is None:
            raise BrainError("not open")
        try:
            await self.ws.send(json.dumps(msg))
        except websockets.WebSocketException as e:
            raise BrainError(f"OpenAI Realtime connection lost ({type(e).__name__})") from e

    async def events(self) -> AsyncIterator[dict]:
        while True:
            ev = await self._events.get()
            yield ev
            if ev.get("type") == "brain.closed":
                return

    async def append(self, pcm: bytes) -> None:
        await self._send({"type": "input_audio_buffer.append", "audio": base64.b64encode(pcm).decode()})

    async def respond(self, instructions: str | None = None) -> None:
        """Asks for a reply (to what is in the conversation), optionally with instructions for this reply only."""
        await self._send({"type": "response.create", "response": {"instructions": instructions} if instructions else {}})

    async def delete_item(self, item_id: str) -> None:
        """Removes an item (a noise the learner did not mean) from the conversation, so no reply ever answers it."""
        await self._send({"type": "conversation.item.delete", "item_id": item_id})

    async def cancel(self) -> None:
        await self._send({"type": "response.cancel"})

    async def say_user_text(self, text: str) -> None:
        await self._send({"type": "conversation.item.create", "item": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}})

    async def say_note(self, text: str) -> None:
        """A quiet note in the conversation (a system message): something that happened on their LabBox page. It does
        not ask for a reply; he knows it the next time he speaks."""
        await self._send({"type": "conversation.item.create", "item": {
            "type": "message", "role": "system", "content": [{"type": "input_text", "text": text}]}})

    async def tool_output(self, call_id: str, output: str) -> None:
        await self._send({"type": "conversation.item.create", "item": {"type": "function_call_output", "call_id": call_id, "output": output}})

    async def update_instructions(self, instructions: str) -> None:
        await self._send({"type": "session.update", "session": {"type": "realtime", "instructions": instructions}})

    async def close(self) -> None:
        if self._reader:
            self._reader.cancel()
        if self.ws is not None:
            try:
                await self.ws.close()
            except websockets.WebSocketException:
                pass

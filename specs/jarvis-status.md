# Jarvis: status against the specification (29 November 2026, 06:00 IST)

The owner's specifications stay word for word: `specs/jarvis.md` (the active one: OpenAI understands, Fish Audio
speaks) and `specs/jarvis-realtime.md` (paused: OpenAI's own voice). This file says what of `specs/jarvis.md` is built,
what differs on purpose, what was added beyond it, and what is left. The detail and the history are in `JARVIS.md`.

## Part 18, definition of done

| Item | Status | Evidence |
|---|---|---|
| Greets on login | Done | once per login (`usage.claim_greeting`); tests and real calls |
| Greeting time-aware, IST | Done | `context.greeting_period`; tests |
| Greeting personalised | Done | context engine (name, where they left off, the page they are on); real calls |
| Previous conversations remembered | Done | memory facts after each conversation, editable and deletable; history tools |
| Learning progress accessible | Done | context, `get_progress`, `get_activity`, `get_lab_history`, live notes |
| OpenAI generates the intelligence | Done | OpenAI Realtime (`gpt-realtime-2.1-mini`, text out) |
| Fish Audio speaks every response | Done | `tts.py`; without Fish he answers in text, never another voice |
| Voice identity consistent | Done | one `FISH_VOICE_ID`; steady level in the player |
| Audio streamed | Done | sentence by sentence to Fish, PCM frames to the page |
| Speech recognition works | Done | OpenAI Realtime hears; captions by `gpt-4o-mini-transcribe`, English only |
| Continuous listening | Done | microphone streams while connected; semantic turn detection "high" |
| The student can interrupt | Done | a voice (pitch check) or words stop him; noise and "okay" only dip him |
| Interrupted audio cancelled | Done | turn numbers, the page flushes; tests reproduce the races |
| No overlapping audio | Done | one reply at a time; stale frames dropped |
| Available throughout the session | Done | app-level panel, reconnects by itself, wakes on a click after an idle end |
| Daily limits server-side | Done | voice minutes and greetings per IST day, Admin settings |
| Privacy and isolation | Done | own memory and history only (tests); secrets hidden on screen looks |
| Errors handled gracefully | Done | dropped connections, no voice, noise, a page that does not answer |
| Automated tests pass | Done | 383 backend tests on Postgres and Redis; the browser suite (crash-failed tests pass when rerun singly) |
| Documentation complete | Mostly | `JARVIS.md`, this file; the final report (Part 19) is not written yet |
| Existing LabBox intact | Done | full backend and browser suites |

## Part 15, tests the specification asks for

- Functional: done (greeting, IST, title, context, memory, duplicates, limits, interruption, stale audio, reconnection).
- Security: memory and history isolation done; unauthenticated WebSocket refused (single-use tickets); **left:** an
  explicit test that provider keys never reach the page, and one that a refresh cannot get around the daily limit.
- Performance: measured by hand (turn end about 0.8 s, Fish about 2.2 times faster than real time, steady level, no
  dropouts); **left:** many conversations at once, many Fish streams at once, memory cleanup after a conversation.
- Manual acceptance: the owner has tested on 5174 with speakers (Bluetooth) through the night of 28 to 29 November.

## Different from the specification, on purpose

- Listening: the spec's own voice detection in the browser was built, then replaced by OpenAI's semantic turn
  detection (it failed in a real room); the browser now only checks for a voice's pitch to confirm an interruption.
- Speech recognition: the spec's separate transcription step became OpenAI Realtime hearing the audio itself; a
  caption model only writes the text the learner sees.
- Voice: the owner's clone of the film voice was declined; the voice is a Fish Audio voice in `backend/.env`.
- "Sir": not every reply (owner: awkward); the greeting and then at most one reply in four.

## Added beyond the specification (owner's requests, 28 and 29 November)

Seeing the LabBox screen and terminals; the learner's full LabBox history; live notes; opening labs, chapters, steps,
modes, the dashboard and course pages; a laser that points at what he names; leading the conversation ("How chatty");
the holographic sphere; the learner's own laser pen; English-only captions.

## Left

1. The final report (Part 19).
2. The tests listed above as left.
3. Launch: Fish Audio's paid model, the daily limit back to 15 minutes, Firefox, Safari and phones, and a deploy of
   these changes to the live site (migrations 0021 and 0022).

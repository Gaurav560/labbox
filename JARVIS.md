# Jarvis: implementation record

The owner's specification is `specs/jarvis.md` (28 November 2026); this file is how it is being built. It starts as the
Phase 2 plan and grows into the implementation document the specification asks for (its Part 16, Phase 5).

## Phase 1: what exists today (inspected 28 November)

| Area | What the repository has |
|---|---|
| Backend | FastAPI + SQLModel on PostgreSQL (SQLite in quick tests), Alembic migrations (head `0018`), Redis for locks and limits |
| Frontend | React + Vite + TypeScript, two designs (master and the Ukiyo branch), shared `api.ts` |
| Auth | Google and GitHub sign-in, a bearer token (JWT) in `localStorage`; `get_current_user` dependency |
| WebSockets | the lab terminal (`/ws/terminal/{lab_id}`, token in the query string) and the preview and IDE proxies |
| Learning data | `UserProfile` (name, timezone, goal, level, streak), progress and check results per lab, chapter and task, XP events, certificates |
| Jarvis now | `app/jarvis.py` (774 lines): an OpenAI **realtime voice** session over WebRTC, opened from the browser with an ephemeral secret; persona, learner context, tools, nudges, welcome, cheers, memory summaries, budgets; table `jarvis_session`, `User.jarvis_mode` and `jarvis_note_seen`; `Jarvis.tsx` mounted separately on the dashboard and the lab page |

Conflicts with the specification: the realtime session speaks with OpenAI's voice (forbidden: Fish Audio for every
word); Jarvis is remounted on every page (he must stay available across the whole session); the talk button model
(the specification wants a continuous, hands-free conversation with interruption).

## Phase 2: the plan

### Architecture

```text
browser                                   LabBox backend (FastAPI)                         providers
-------                                   -----------------------                          ---------
mic (echo cancellation, noise suppression)
  -> VAD (Silero, in an AudioWorklet)
  -> 16-bit PCM 24 kHz frames  ==== one WebSocket per tab ====>  live session
                                                                   -> speech recognition  -> OpenAI gpt-transcribe
                                                                      (Realtime WS, intent=transcription,
                                                                       client commits each turn)
                                                                   -> conversation engine -> OpenAI text model
                                                                      (context package, short-term turns,          (Responses API, streamed)
                                                                       long-term memory, tools)
                                                                   -> sentence chunker
                                                                   -> voice              -> Fish Audio tts/live
                                                                                             (WebSocket, msgpack,
                                                                                              PCM 24 kHz, one voice)
playback queue (AudioWorklet)  <==== audio frames tagged turn_id ====
  stops at once on barge-in, drops stale turn_ids
```

- **Voice: Fish Audio only.** Model `s2.1-pro` (paid, $15 per million UTF-8 bytes) in production, `s2.1-pro-free`
  for development, both chosen by a setting. Streaming over `wss://api.fish.audio/v1/tts/live` (MessagePack:
  `start`, `text`, `flush`, `stop`; the server sends `audio` and `finish`). Format `pcm`, 24 kHz, 16-bit mono, so the
  browser can play the first chunk at once and stop it exactly. Voice: `reference_id` from the setting
  `FISH_VOICE_ID`. There is no fallback voice: if Fish Audio fails, Jarvis says so in text and offers a retry.
- **Speech recognition: OpenAI `gpt-transcribe`** ($0.0045 a minute) over the Realtime WebSocket
  (`?intent=transcription`, session type `transcription`, PCM 24 kHz, `turn_detection: null`); the backend appends
  audio while the student speaks and commits when the browser's VAD says the utterance ended. Fish Audio's streaming
  recognizer is still in preview, so it is not used; recognition stays independent of the voice provider either way.
- **Voice activity detection in the browser:** Silero VAD (an open model, MIT licence, run with onnxruntime-web).
  Settings for threshold, silence before a turn ends, minimum speech and maximum utterance. Detecting speech locally
  is what makes interruption instant: playback stops before any server round trip.
- **Intelligence: an OpenAI text model through the Responses API, streamed.** Default `gpt-6-luna` ($0.10 input,
  $0.50 output per million tokens, the docs' choice for "cost-sensitive, high-volume workloads"), set by
  `JARVIS_TEXT_MODEL`; replies kept short by the persona and a token cap. Text arrives in deltas, is cut at sentence
  ends, and each sentence goes to Fish Audio as soon as it is complete.
- **Interruption:** every reply has a `turn_id`. When the browser hears the student while Jarvis speaks, it stops
  playback at once, discards queued audio, and sends `interrupt`. The backend cancels the model stream and closes the
  Fish Audio socket for that turn (Fish documents no cancel message; closing the socket is the only way). Any frame
  that still arrives for an old `turn_id` is dropped by both sides.
- **Always there:** one `JarvisLive` provider mounted once in the app layout, above the routes, so navigation does not
  touch it. One live session per tab; a second tab gets "Jarvis is open in another tab" instead of a second voice.

### Backend modules (new, beside the old `jarvis.py`)

| Module | Job |
|---|---|
| `jarvis_live/session.py` | the WebSocket session: tickets, state machine, turn ids, cancellation, clean-up |
| `jarvis_live/context.py` | the context package: identity, IST time and greeting period, progress, last lesson, pending work, memory |
| `jarvis_live/memory.py` | long-term memory items: extraction after a conversation, view, edit, delete |
| `jarvis_live/greeting.py` | the login greeting: idempotency per login session, daily initiation count |
| `jarvis_live/usage.py` | daily voice seconds and initiations, server-side limits, cost records |
| `jarvis_live/llm.py` | OpenAI Responses API streaming |
| `jarvis_live/stt.py` | OpenAI Realtime transcription client |
| `jarvis_live/tts.py` | Fish Audio WebSocket client |

Tests swap the three provider clients for fakes through dependency injection; production code has no fake path.

### Database (one additive migration, `0019`)

- `jarvis_preference`: form of address ("Sir", a first name, ...), timezone override, proactive greetings on or off,
  memory on or off.
- `jarvis_memory`: one row per remembered fact (kind, text, source session, updated), editable and deletable by the
  student.
- `jarvis_turn`: one row per spoken turn (session, turn id, role, text capped, audio seconds, tokens, characters,
  cost, interrupted). Old rows are summarised into memory and deleted after a retention period; no audio is stored.
- `jarvis_session` gets a `kind` (greeting, conversation) and a `login_key` for greeting idempotency.

### WebSocket contract (`/api/jarvis/live`, first message must carry a fresh single-use ticket)

Client to server: `hello {ticket, tab_id, page}`, `audio {turn_id, pcm}` (binary), `speech_start`, `speech_end`,
`interrupt {turn_id}`, `mute`, `unmute`, `page {lab, chapter, step}`, `end`.
Server to client: `ready {session_id, state, usage}`, `state {name}`, `transcript {text, final}`,
`reply_text {turn_id, text}`, `audio {turn_id, seq}` (binary), `turn_end {turn_id}`, `limit {reason}`,
`error {code, message, retry}`.

### Limits (the specification's defaults, all changeable in Admin)

5 proactive initiations a day; 15 minutes of voice conversation a day (the student's speech plus Jarvis's speech,
measured on the server from the audio itself); a sentence in progress is finished before the limit stops the
conversation.

### Risks

1. Browsers block sound until the person has clicked or tapped the page once. A greeting right after sign-in can
   play only if the sign-in click counts; after a page refresh it cannot, so Jarvis shows "tap to hear Jarvis" first.
2. Fish Audio's documented concurrency is 5 simultaneous requests on the first paid tier, 15 after $100 of credit,
   50 after $1,000: hundreds of simultaneous students need a higher tier.
3. Interruption cancels by closing the Fish socket; any extra billing for text already sent is undocumented.
4. Echo: if a student uses speakers instead of headphones, the browser's echo cancellation must remove Jarvis's
   voice from the microphone, or he may "interrupt himself". The VAD threshold and a short guard while he speaks help.

## Progress

- 28 November, step 1 (context and greeting): `app/jarvis_live/` with `persona.py` (the specification's Part 6
  rules), `context.py` (IST greeting periods, form of address, where they left off, last completed chapter, last
  activity, plus the existing learner context), `greeting.py` (the login greeting prompt, the specification's four
  examples as tone references only, the last greetings to avoid repeating) and `llm.py` (Responses API, streamed).
  Found while sampling: `gpt-6-luna` reasons by default, which once used the whole token cap and said nothing, and
  delays the first word; `reasoning.effort` is now `none` (`minimal` is refused by this model), first word in 0.6 to
  1.1 s. Usernames are never used as names (some are machine-made). Five sample greetings cost $0.0006.
- 28 November, step 2 (data, limits, memory): migration `0019` (tables `jarvis_preference`, `jarvis_memory`,
  `jarvis_initiation` with a unique row per login, `jarvis_turn`); `usage.py` (one greeting per login key, the daily
  initiation and voice limits by the learner's IST day, both changeable in Admin); `memory.py` (at most five facts per
  conversation, extracted by the model as JSON, deduplicated, capped at 30 per learner, editable, deletable, off
  switch, relative dates turned into real ones). On the specification's example conversation the real model kept
  three facts (a preference for short explanations, the authentication and authorisation confusion, the interview
  goal) for $0.00007.
- 28 November, step 3 (speaking): `speech_chunks.py` cuts streamed text at sentence ends (never inside a word; "e.g."
  and "3.5" survive; very long sentences cut at a comma); `tts.py` speaks Fish Audio's documented WebSocket protocol
  (MessagePack `start`, `text` + `flush` per sentence, `stop`; `audio` and `finish` back; PCM 24 kHz; the voice from
  `FISH_VOICE_ID`; errors raised, never another voice). Tested against a local server that speaks the same protocol;
  **not yet run against Fish Audio itself: waiting for the owner's `FISH_API_KEY`.** New dependency: `msgpack==1.2.4`.
- 28 November, step 4 (listening): `stt.py`, OpenAI `gpt-transcribe` in a Realtime transcription session (PCM 24 kHz,
  no server VAD, one commit per utterance). **Verified against OpenAI:** a 3.8 s test sentence made with the offline
  `espeak-ng` came back word for word ("Wait, I have a question about JWT tokens.") 1.23 s after the commit; an
  empty commit gives "" in 0.29 s; connecting takes about 1.4 s, so the session opens it once and keeps it. Cost of
  the test: $0.0003.
- 28 November, step 5 (the live session): `session.py` and `routers/jarvis_live_routes.py`. The browser asks for a
  one-minute, single-use ticket (`POST /api/jarvis/live/ticket`, Pro and admins, at most 20 a minute, refused when
  the site's daily or monthly budget is spent), opens `/api/jarvis/live/ws` and sends `hello`. One live Jarvis per
  learner: a newer tab takes over within 5 s and the old one gets `moved`. Each reply is a task with a turn number;
  barge-in (`speech_start` while he speaks) cancels the model stream, closes the Fish socket, records the turn as
  interrupted with only the sentences already spoken, and drops every later frame of that turn (checked inside the
  send lock, so none slips through). The greeting is an ordinary turn, so it can be interrupted too. At the daily voice
  limit he says one goodbye sentence and listening stops (no more audio reaches speech recognition). Without Fish
  Audio he answers in text with `error voice_unavailable`, never another voice. After the conversation, memory
  extraction runs. Learner routes: `status`, `usage`, `preferences` (form of address, time zone, greetings and memory
  on or off), `memory` (list, edit, delete one, delete all), `history` (list, clear the words; the seconds stay
  counted). Admin, Jarvis gained the two daily limits. 13 tests with fake providers (access, single-use tickets, rate
  limit, one greeting per login, a spoken exchange with exact sentences and seconds, barge-in with no stale audio, tab
  takeover, both limit paths, no voice, greetings off, isolation of memory and history, memory after a conversation,
  admin limits); green on SQLite and on Postgres with Redis.
- 28 November: specification saved; Phase 1 inspection; Fish Audio and OpenAI documentation read; this plan.

# Jarvis: implementation record

## Current state (29 November 2026, 06:00 IST): read this first

**Architecture (engine "fish", `JARVIS_ENGINE=fish`):** the page (`frontend/src/components/JarvisLive.tsx`, mounted
once in `App.tsx`) streams the microphone as 24 kHz PCM over one authenticated WebSocket (`/api/jarvis/live/ws`). The
server (`backend/app/jarvis_live/session.py`) holds one OpenAI Realtime connection per conversation (`brain.py`,
`gpt-realtime-2.1-mini`, text out only, semantic turn detection "high", far-field noise reduction, captions by
`gpt-4o-mini-transcribe`) and speaks each sentence of the reply through Fish Audio (`tts.py`, model `s2.1-pro-free`,
voice from `FISH_VOICE_ID` in `backend/.env`, speed 1.08). His voice plays through a local WebRTC loop so Chrome's
echo cancellation works on speakers.

**What he can do now:** talk and listen like a person (barge-in with a voice-pitch check, noise and short "okay"s do
not stop him); see the learner's LabBox page and terminals (`screen.py`); know their history (`history.py`, "Today so
far"); get live notes of Checks, chapters, failed commands and tutor answers; open a lab, chapter, step, Read or Action
mode, the dashboard or a course page (`navigate.py`); point with a red laser at what he names (`pointing.py`,
`components/jarvisLaser.ts`); lead the conversation (`initiative.py`: chapter intros, passed Checks, repeated failures,
stuck check-ins, tips, breaks; "How chatty": Leading by default). Learners also have their own laser pen (Alt+L).

**Best version so far:** tag `jarvis-best-2026-11-29-v8` (master 2ea6633, Ukiyo 1fd8996), plus the lesson-laser and
dashboard fix after it (master ef9cbd6, Ukiyo ebdd254). Earlier best versions v1 to v7 are tagged too
(`git tag -l 'jarvis-best*'`). To compare: `git diff jarvis-best-2026-11-29-v8 -- backend/app/jarvis_live frontend/src/components`.

**Settings that matter** (`backend/app/config.py`): `FISH_SPEED` 1.08, `FISH_VOLUME` 0, `JARVIS_EAGERNESS` "high",
`JARVIS_NOISE_REDUCTION` "far_field", `JARVIS_CAPTION_MODEL` "gpt-4o-mini-transcribe", `JARVIS_CAPTION_LANGUAGE`
"en", `JARVIS_STUCK_SECONDS` 240, `JARVIS_TIP_SECONDS` 420, `JARVIS_BREAK_MINUTES` 90, `JARVIS_MOMENT_GAP` 20,
`JARVIS_IDLE_END_MINUTES` 30. Not in git: the voice id (`backend/.env`), the dev database's daily limits (raised to
120 minutes for testing; put back to 15 before launch).

**How to check by hand:** `frontend/scripts/jarvis-fish-check.mjs` (a spoken conversation; `Q1`, `Q2`, `NOISE=1`,
`OPENER=1`), `jarvis-lead-check.mjs` (he leads, with short timings in the backend's environment),
`jarvis-resilience-check.mjs` (reconnects, idle end, wake on click). They use the licensed test voice through the
backend's environment for that run only, never the owner's `.env` voice.

### The 16 hours from 28 November 14:00 to 29 November 06:00 IST: what was tried, what worked, what did not

| What | Tried | Outcome |
|---|---|---|
| Engine | Fish spec build (steps 1 to 5), reverted; OpenAI Realtime with "verse" and browser voice processing; back to Fish | Kept: OpenAI Realtime listens and thinks, Fish speaks (owner: "use OpenAI Realtime to answer and listen and Fish Audio to just speak") |
| Voice | A clone of the film voice offered by the owner | Declined (a real person's voice); the voice is whatever `FISH_VOICE_ID` names |
| Listening | Our own voice detection in the browser (thresholds, syllable gaps) | Did not work in a real room ("keeps on listening ... rubbish"); replaced by OpenAI's semantic turn detection |
| Turn end | Semantic "medium" | Too slow (1.6 to 2.1 s) and merged short answers in a room with hum; "high" measured 0.8 s, no merges, no sentence cut at a 1.2 s pause: kept |
| Speed | 1.15, 1.2, 1.1, 1.05, 1.08 | 1.08 kept |
| Loudness | +5 dB, +2 dB with compressor | Distorted; removed. A look-ahead limiter riding each syllable made him waver ("high and low"); kept: one steady gain from his loudest moment, remembered, ceiling -4 dBFS |
| Bluetooth speaker | Constant -60 dBFS hiss to keep it awake | Fixed the cut first words but was heard as "a CPU over working"; kept: a soft low rumble only around his speech |
| Interruptions | Stop on any sound | A chair or hair cut him off; kept: dip his voice, stop only for a voice (pitch check on the page) or real words |
| Echo guard | Single-word overlap with his reply | Ignored "What do you say?" twice; kept: word-pair overlap |
| Captions | A vocabulary hint (labs, Hindi) | Invented sentences from noise ("main Python seekhna chahta hoon"); removed; impossibly fast words count as noise |
| Captions | Language "en" only | Odia script once ("Open Python"); kept: anything non-Latin or Hinglish is translated into English by the text model |
| Manner | A sample phrase in the address line | Copied into every reply ("Certainly, Sir"); never put sample phrases in prompts |
| "Sir" | Every reply | Awkward after five or six turns; kept: the greeting and then at most one reply in four, enforced on the server |
| Length | A 40-word rule in the instructions | Ignored; kept: length per reply (short, long when asked to explain), a short draft swapped unheard |
| Narration | "Let me take a quick look" before tools | Removed: a reply's first sentence waits up to 0.7 s and is dropped if a lookup follows; unprompted lines are written whole |
| Screen | Seeing the LabBox page (not screenshots) | Works: editor, VS Code lines, Check, tutor, terminals; secrets hidden twice |
| History | Activity and lab history tools, "Today so far" | Works; "yesterday" needs at least two days of activity (fixed) |
| Live notes | Checks, chapters, failed commands, tutor | Works; a help offer after a second failed Check |
| Opening places | open_in_labbox | Works; he once described the old lab while the new one loaded (fixed: he waits for the page, and is told when the lab or chapter changes); dashboard and course page added |
| Laser | Marks in his text ([[line 12]]) | He never wrote them and said he could not point; kept: the server points at what he names (line numbers, quoted lesson text, the step title, Check, terminal, hint, Output tab), files opened first; loose text matching on the page |
| Leading | Moments (chapter, Check, stuck, tip, break, welcome back) | Works; first runs talked about the wrong chapter and ran long; fixed (notes after the chapter loads, lines kept to two sentences) |
| Connection | One retry after a drop | After a backend restart he stayed silent; kept: retries with growing pauses, a click wakes him after an idle end, "Click anywhere to hear Jarvis" after a refresh |
| UI | A holographic sphere (original canvas drawing), bigger and orange | Kept; what he says shows beside the orb; a red dot while the microphone is on |
| Tests | Browser suite on 4 workers | Chrome tabs crash when the laptop's memory is short (swap full); failed tests pass when rerun one at a time |

### Open issues (29 November)

- Before launch: Fish Audio's paid model (`s2.1-pro`, needs credit); the dev daily limit back to 15 minutes;
  Firefox, Safari and phones untested; the live site still runs the version from before these changes (deploy with
  `deploy/laptop/prod`, migrations 0021 and 0022).
- Captions: technical words ("strptime") and some names are misheard; Hinglish is translated, so the learner's own
  words in Hindi are not shown as said (the owner asked for English only).
- The laser cannot point inside VS Code's own terminal (drawn as a picture); in VS Code it points only at visible lines.
- An interrupted reply counts the audio Fish generated, not only what was heard, against the daily minutes.
- The spec's remaining items: the final report, performance tests with many conversations, credential and refresh
  security tests (see `specs/jarvis-status.md`).

## Realtime (paused since 28 November, evening): `specs/jarvis-realtime.md`

### Phase A: audit of the existing realtime Jarvis

1. **Works:** the backend mints a 2-minute client secret (`POST /v1/realtime/client_secrets`) with instructions, voice,
   tools and `semantic_vad` baked in; the browser joins over WebRTC (`POST /v1/realtime/calls` with SDP), so audio never
   passes through LabBox and the key never reaches the browser. Five read-only tools through `POST
   /api/jarvis/session/{id}/tool` (owner-checked); stuck offers, welcome and cheers by rules (no model cost); live
   captions of his speech; tap, talk-first and off; Pro memory notes and Forget; daily and monthly budgets; per-learner
   minutes; the server hangs up a call at a limit (`/v1/realtime/calls/{id}/hangup`).
2. **Broken or wrong against the specification:** the context gives the username and falls back to it as the spoken
   name (4.1); the evening ends at 10 PM instead of 9 PM (4.2); no preferred form of address; the voice (below).
3. **Incomplete:** usage is reported by the browser every 15 s and trusted for cost (11.1: must be reconciled on the
   server); no record of model, voice or end reason per session; captions show only Jarvis, not the learner (8.4);
   states are three moods, not the specification's fourteen (14); no mute control, no reconnect (13); the limit ends
   the call from the browser timer or a heartbeat, not with a spoken goodbye (11); memory notes do not ask for the
   specification's fields (4.5).
4. **Why the voice sounds wrong:** `cedar` is, by measurement, the liveliest and fastest of the lower voices (pitch
   moving 12 to 16 semitones, 2.6 to 2.9 words a second) and sits higher (about 145 Hz) than `ash` or `echo` (about
   125 Hz); the persona mixes manner and voice direction and asks for a "deadpan, same level tone", which flattens
   delivery without changing timbre; no `speed` was set. Instructions shape accent, pace and emotion; the timbre is the
   voice id's alone.
5. **Configuration:** model `gpt-realtime-2.1-mini`, voice `cedar` (`JARVIS_MODEL`, `JARVIS_VOICE` in config), output
   tokens capped at 600, `semantic_vad` eagerness medium, no speed.
6. **Connection:** WebRTC, browser to OpenAI, with an ephemeral client secret from the backend.
7. **Usage accounting:** the browser collects `response.done` usage and posts it with its own seconds count; the server
   turns tokens into dollars (prices in config, matching developers.openai.com on 28 November: audio $10 in, $20 out,
   text $0.60 in, $2.40 out per million tokens), caps seconds by the wall clock, and stops calls at a limit. The
   official way to see events server-side is a second, server-held connection to the same call (to be verified in the
   docs and built in Phase C).
8. **Files to change:** `backend/app/jarvis.py`, `backend/app/routers/jarvis_routes.py`, `backend/app/config.py`,
   `frontend/src/components/Jarvis.tsx` (both designs), the Jarvis styles, `backend/tests/test_jarvis.py`, and
   `tools/jarvis_voices.py` (the audition).

### Phase B: voice audition record

Voices (developers.openai.com/api/docs/guides/realtime-conversations, read 28 November): alloy, ash, ballad, coral,
echo, sage, shimmer, verse, marin, cedar ("For best quality, we recommend using marin or cedar"); a voice cannot change
after the session has spoken. `session.audio.output.speed` is accepted (0.92 tried, pace fell measurably).

Method (`tools/jarvis_voices.py`, repeatable): the specification's Tests A to F, word for word (the transcript is
compared; a clip that adds a word is made again, up to 3 tries), model `gpt-realtime-2.1-mini`, PCM 24 kHz, one session
per voice and variant. Measured by `tools/jarvis_voice_measure.py`: median pitch, pitch range (10th to 90th
percentile, semitones), words a second. Listening page with blind mode and 1-to-5 scores on the ten criteria:
`.authoring-scratch/jarvis-audition/index.html` (served at http://127.0.0.1:8766/ while testing).

Round 1, every voice, delivery "cinematic" (60 clips, all word for word):

| Voice | Pitch | Range | Pace |
|---|---|---|---|
| ash | 126 Hz | 11.9 st | 2.41 w/s |
| echo | 131 Hz | 12.2 st | 2.34 w/s |
| cedar | 142 Hz | 12.2 st | 2.64 w/s |
| alloy | 143 Hz | 7.9 st | 2.44 w/s |
| verse | 151 Hz | 10.6 st | 2.29 w/s |
| shimmer | 153 Hz | 9.0 st | 2.56 w/s |
| marin | 190 Hz | 8.8 st | 2.52 w/s |
| ballad | 191 Hz | 10.2 st | 2.43 w/s |
| coral | 198 Hz | 9.1 st | 2.50 w/s |
| sage | 198 Hz | 9.4 st | 2.31 w/s |

Round 2, ash, echo and cedar with "plain" (no instructions), "accent" (accent only) and "cinematic-slow" (full
direction plus a slower pace, speed 0.92), 54 clips:

| Voice | plain | accent | cinematic | cinematic-slow |
|---|---|---|---|---|
| ash | 130 Hz, 2.55 w/s | 109 Hz, 2.36 w/s | 126 Hz, 2.41 w/s | 122 Hz, 2.18 w/s |
| echo | 125 Hz, 2.51 w/s | 125 Hz, 2.52 w/s | 131 Hz, 2.34 w/s | 126 Hz, 2.26 w/s |
| cedar | 150 Hz, 2.93 w/s | 139 Hz, 2.82 w/s | 142 Hz, 2.64 w/s | 154 Hz, 2.59 w/s |

Owner's verdict on rounds 1 and 2 (28 November): "nothing feels close to what i want". Next tried: processing the
built-in voices (`tools/jarvis_voice_fx.py`, ffmpeg: a film-style mix, 1.5 to 2 semitones lower with rubberband,
a large quiet room, a faint doubling; `fx.html`, no API cost).

OpenAI's own ways to a voice of our own (developers.openai.com/api/docs/guides/custom-voices, read 28 November):
- **Prompt-to-voice** (a voice designed from a written description, free to create, all API customers, up to 100 per
  organisation, no imitating named people) works **only with GPT-Live** (OpenAI's newer full-duplex voice product,
  model `gpt-live-1.1`), "not supported by the Text to Speech, Realtime, or Chat Completions APIs". Moving Jarvis
  there would still be OpenAI only, but it is a different product from the Realtime API the specification names.
- **A voice from a recording** works with `gpt-realtime-2.1-mini` (`session.audio.output.voice = {"id": ...}`), but is
  "limited to eligible customers" (through OpenAI sales) and needs the speaker's consent recording: a real, consenting
  voice actor.

Cost: $0.65 for every take (114 clips kept, some made twice), about $0.004 a clip. **Not yet judged by ear: the owner
listens and scores; no configuration is called successful before that.**

### Owner's pick (28 November, evening)

"i like the verse cinematic and verse ai system": voice `verse`, delivery "cinematic" (the text now in
`app/jarvis.py`, `VOICE_ACCENT` and `VOICE_DELIVERY`), processed in the browser: **cinematic** (default: 1.5 semitones
lower with the formants, a film mix, a large quiet room) or **AI system** (2 semitones lower, the mix, a doubling, a
faint metallic edge, room speakers). The browser chain (`frontend/src/components/jarvisVoice.ts`, pitch worklet
`frontend/public/jarvis-pitch.worklet.js`) was rendered offline in Chrome (`frontend/scripts/jarvis-voice-render.mjs`)
and matches the ffmpeg audition within about 1 Hz of median pitch and 1 dB of level.

### Phase C: what changed

- One place for the voice: `JARVIS_VOICE=verse`, `JARVIS_VOICE_SPEED`, `JARVIS_VOICE_FX`, `JARVIS_TRANSCRIBE_MODEL`
  (config, `.env.example`); `voice_settings()` builds `session.audio`. A learner can pick Cinematic, AI system or
  Natural in his settings or during a call (kept in that browser).
- Persona rewritten from the specification (2.4, 6, 9): the auditioned voice direction word for word, the personality,
  about 30 words a turn unless they ask for more, Hindi and Hinglish answered in kind, learner text never an
  instruction. Names: the real name only, never the username; evening ends at 9 PM; the specification's welcome lines.
- Sessions record model, voice, end reason and usage source (migration `0019`, additive). One conversation per
  learner: a new one ends the other tab's (its call is hung up; that tab hears "Jarvis moved to your other tab").
  Starting is limited to 6 a minute.
- **Usage from OpenAI, not the browser:** when the page reports the call id (at once on connecting), the server opens
  its own connection to the call (`wss://api.openai.com/v1/realtime?call_id=...`, the server key) and counts each
  `response.done` usage and each transcription's duration; the browser's reports carry reply ids, so nothing is counted
  twice. The server also measures the time by the wall clock and hangs up 20 s after a limit whatever the page does.
- At a limit he says one gracious sentence (a reply asked for by the page), then the call ends.
- The page: the specification's states (initialising, connecting, ready, greeting, listening, processing, speaking,
  interrupted, muted, disconnected, reconnecting, permission denied, daily limit, error), a microphone indicator that
  shows on only when it is, Mute and End, Reconnect after a dropped connection, the learner's own words as captions,
  a "Tap to hear Jarvis" button when the browser blocks sound, clear messages for a blocked or missing microphone, an
  unsupported browser and an expired pass. His memory note follows 4.5 and is written from the conversation itself.

### Phase D: tests

- Backend (`tests/test_jarvis.py`, 28): the voice from one place and the audition using the same words; a real name and
  never a username; 9 PM; a new conversation ends the other tab's; the start limit; a reply counted once whoever
  reports it; goodbye then the server hang-up at a limit; the server's own connection (a local stand-in speaking the
  same events) counting usage and transcription and ending the call; memory notes kept without labels, empty ones not.
- **A real call** (`frontend/scripts/jarvis-live-check.mjs`: Chrome's fake microphone plays a spoken question, the
  page talks to OpenAI): states connecting, greeting, listening, processing, speaking, listening; the learner's words
  captioned ("Sorry to interrupt. What is a for loop in one sentence?"); a second question in the middle of his
  answer cut that reply short (`cancelled`) and he answered the new one; his voice played through the cinematic chain;
  the server counted usage itself (`usage_source: server`, 5 replies, $0.0185 for 37 s); voice `verse` recorded; the
  memory note written from the conversation. Each such call costs about 2 cents.
- Not tested by a machine: how it sounds through speakers instead of headphones (Chrome's echo cancellation may not
  remove a voice played through Web Audio; if he hears himself, Natural plays through the media element instead),
  Hindi and Hinglish by ear, Firefox and Safari.

---

## Fish Audio (active again, 28 November, night)

### Step 6: the browser side (28 November, night)

- `JARVIS_ENGINE=fish` (config): the app-level `JarvisLive` (frontend `components/JarvisLive.tsx`, mounted once in
  `App.tsx`, so navigation never touches it) replaces the per-page realtime Jarvis, which stands down entirely.
- Audio (`components/liveAudio.ts`, worklets in `public/jarvis-live.worklet.js`): the microphone with echo
  cancellation and noise suppression, resampled to 24 kHz; voice activity detection against an adaptive noise floor
  with the specification's settings (threshold 14 dB over the floor, 800 ms of silence ends a turn, 300 ms minimum
  speech, 30 s maximum, 120 ms to start, 300 ms kept from before the start) and a 10 dB guard while he speaks; frames go
  up only while the learner speaks. His Fish Audio PCM plays from a queue; an interruption flushes it at once, drops
  the rest of that turn by turn number, then tells the server.
- The login greeting is fetched on sign-in (greetings on) and plays on the learner's first click anywhere (browsers
  allow sound only then), or on "Tap to hear Jarvis"; the microphone opens then.
- States: idle, connecting, greeting, listening, processing, speaking, interrupted, muted, disconnected (with Reconnect,
  or "Talk here instead" when another tab took over), daily limit, microphone blocked, error. The microphone indicator
  shows on only when the track is live and not muted. Controls: Mute, End, Interrupt, Reconnect; settings: today's
  usage, greetings on or off, memory on or off, how he addresses them, what he remembers (forget one or all), history
  (clear the words), turn him off.
- Fixed after a real call: an interruption could land while the reply was closing its Fish socket, and the reply was
  then never recorded (its words, its seconds against the limit, its cost). It is now recorded before any await; the
  interruption test reproduces the race (a slow close) and failed before the fix.
- Real calls (`frontend/scripts/jarvis-fish-check.mjs`, Chrome's fake microphone; on :5173 and :5174; the voice for
  the test run only: Fish Official "Adrian", licensed, passed in the backend's environment, never written to `.env`):
  "Good evening, Meera. Welcome to LabBox; what would you like to explore first?" in Fish Audio's voice; the question
  recognised word for word; his answer streamed sentence by sentence into Fish Audio, first sound about 2.4 s after
  the learner stopped; a second question cut him off (recorded as interrupted) and he answered "Yes."; memory kept
  "Prefers concise answers...". A whole conversation cost about $0.001 (Fish's free model).
- "Speaking slow" (owner, 28 November): measured, nothing in LabBox slows him. Fish made the speech about twice as
  fast as real time with no gaps; our stream came out as long as Fish's own TTS request (14.4 s against 15.4 s for
  the same line); the browser played 3.0 s of audio in 3.1 s. The pace is the voice's and the model's own. Fish's
  `prosody.speed` now comes from `FISH_SPEED` (default 1.15: 2.9 words a second instead of 2.5, pitch unchanged).
- Owner, 28 November: "it doesnt catch my voice too often ... Jarvis should always lead the conversation ... make a
  cool ui". Causes found: the detector ignored anything under -48 dBFS (laptop microphones give normal speech at about
  -45 to -50), needed 120 ms above the line without one dip (syllable gaps reset it), and dropped utterances under
  300 ms ("yes"); and the speech recognition connection, once OpenAI closed it for idling, failed the next utterance.
  Fixed: threshold 9 dB over the room's floor, never above -62 dBFS; speech starts when 4 of the last 8 frames are
  voiced; 150 ms minimum; 500 ms kept from before the start; 900 ms of silence ends a turn. The server reopens a dead
  recognition connection before the learner speaks and, if a commit fails, replays the same utterance into a fresh
  one (the learner never repeats themselves for it). Speech without words over 0.8 s is reported ("I didn't catch
  that"). He leads: opening him (the orb, or a new connection the learner asks for) makes him speak first, asking how
  they are, not again within 90 s of anything he said; the conversation task makes him answer, then keep it going
  with a follow-up question or a suggestion, small talk first, then learning. The console: a live visual (amber with
  his voice, teal with theirs), the conversation as a short transcript, one control bar (microphone, interrupt,
  volume, end). Real calls with the learner speaking at about -45 dBFS on :5173 and :5174: every utterance caught the
  first time; "Good evening, Meera. How's your day going?" ... "Glad to hear it, Meera. A for loop repeats ...".
- Owner, 28 November, late: "it keeps on listening and listening ... i am talking over speaker ... make it exactly
  like open ai real time ... use open ai real time to answer and listen and fish audio to just speak". Rebuilt: one
  server-side OpenAI Realtime connection per conversation (`brain.py`: `gpt-realtime-2.1-mini`, output text only,
  semantic turn detection "medium", far-field noise reduction, `gpt-4o-mini-transcribe` for captions, the five
  read-only tools). The browser streams the microphone continuously; OpenAI decides when the learner starts
  (barge-in: the server cancels the reply, closes Fish, tells the browser) and finishes (the server checks the daily
  limit, then asks for the reply); the reply's text goes sentence by sentence to Fish Audio. His voice plays through a
  local WebRTC loop in the page, so Chrome's echo cancellation removes it from the microphone on speakers; a transcript
  that is mostly his own last words is ignored. A dropped Realtime connection is reopened with the conversation so far.
  Measured: OpenAI decided the turn 10 ms after the speech ended and wrote the first words 0.3 s later. Real calls on
  :5173 and :5174 (quiet speech): "Meera, good evening. I'm glad you dropped in. How is your day going so far?" ...
  "Ah, splendid. Meera, a for loop is basically ..."; talking over him stopped him at once. About $0.004 for 40 s.
- Noise (owner, 28 November, night: "when I moved my hair ... my chair's sound cut off the talk"): a sound over his
  voice now only lowers it ("duck"); he stops after 0.4 s of voice, which the page detects per 20 ms slice by pitch
  (a repeat at 70 to 400 Hz in the band under 800 Hz; measured: 70 to 80% of speech slices pass, 1% or less of hiss,
  rumble, rustle and creak), or when the words come back as speech. Noise, an echo, or a short "okay" brings his voice
  back up and he goes on; noise is deleted from the conversation. While he is quiet, his reply is asked for at once but
  spoken only after the words arrive (about a third of a second, overlapping his thinking): noise cancels it unheard.
  The page reports when it is still playing him (his audio arrives about twice as fast as it plays), so talking over
  the end of a reply stops him too. Real call: a creak-like noise passed unnoticed; "Okay." dipped him and he went on;
  "Wait, stop. Just say yes or no." stopped him and he said "Yes."
- First words cut on a Bluetooth speaker (owner, 28 November, night: "the first one or two words automatically cut";
  the laptop plays through a TRIBIT XSound Go): such speakers mute on digital silence and open a moment after sound
  returns. The page now keeps a faint hiss under his output while connected (-60 dBFS average, measured), so the
  speaker never sees silence. The server's records showed no noise at those moments: it was the speaker, not the app.
- Ignored questions (owner, 28 November, night: "it finally replied the third time"): the echo guard compared single
  words, so "What do you say?" after an 89-word reply full of "what", "do", "you" and "say" counted as his own voice and
  was dropped twice ("Jarvis, what do you say?" passed). It now compares pairs of neighbouring words: an echo is his
  sentence in order; a question that only shares his words is theirs.
- Silent replies after reconnecting (owner, 28 November, night: "..." and "why aren't you speaking?"): each
  conversation numbers its replies from 1, but the page kept the last conversation's numbers and dropped every new
  reply until the count caught up. The page now resets them when a conversation starts ("ready").
- Words they never said (owner: it "typed main Python seekhna chahta hoon"): the caption hint listing the labs and
  Hindi made the speech recognition invent sentences from short noises (16 words from 0.6 s), which also cut his
  greeting. The hint is gone, and words faster than 6 a second for the sound's length (OpenAI's span) count as noise.
- "Sir" every turn (owner, 28 November, night: "after 5 or 6 turns it becomes awkward"): he now says their title (or
  name) in the greeting and then at most once in every four replies, never to open a reply. Asked in his instructions,
  and enforced on the server as each sentence goes to his voice (the model alone still said it in 6 replies of 7).
- Reply length (owner, 28 November, night: "long is okay when necessary, but not every time; short answers should
  make sense"): each reply is asked for with its own length: short (one or two complete sentences, the point first)
  unless their words ask for an explanation (explain, how, why, step by step, in detail, compare; samjhao, kaise,
  kyun), then long (up to about 150 words). A reply asked for before the words arrived starts short; if the words ask
  for detail, it is dropped unheard and the long one asked for (real call: the explanation began 0.8 s after the
  words). The output cap rose from 220 to 450 tokens so a long answer never stops mid-sentence. Measured with the
  real model: small talk 20 to 41 words, explanations about 150 to 160.
- Step A1, he sees the LabBox screen and terminal (owner, 29 November: "let him see my screen and terminal ...
  Jarvis should feel like a personal assistant who knows everything happening in LabBox"; "do one by one, full
  fledged"). Not a picture of the screen: each part of the page reports what it shows (`components/jarvisScreen.ts`):
  the lab page (lab, chapter, step, task and hints seen, the chapter's tasks, Read or Action mode, which editor, the
  machine, the open tabs, the last Check with messages, expected and actual values and output), the Lite editor (the
  open file with unsaved code around the cursor, cursor, selection), VS Code (same address as the app, so the page
  reads it: the active file and its folder, the lines on screen with numbers, the cursor line, problems,
  notifications; its own terminal is drawn as a picture and cannot be read), each LabBox terminal (its last 150
  lines, the one in view first) and the tutor (the last question and answer). Two new tools, `get_screen` and
  `get_terminal` (`jarvis_live/screen.py`): the server asks the page ("screen_request"), waits up to 2.5 s, and hands
  the model at most 14,000 characters. Secrets are hidden twice: on the page before anything leaves it, and on the
  server (keys, tokens, passwords, JWTs, private keys; `.env` and similar files whole). Only LabBox, only when he
  looks, never stored. A learner's switch (migration 0021, `jarvis_preference.screen`, on by default) in his settings,
  with "What Jarvis can see"; switched off, the tools are not offered and the page refuses. Tools now run in a task
  (a look waits for the page while OpenAI's events keep flowing); the reply after a tool keeps the reply's length.
  Tests: three session tests (a look with secrets in it, the switch off, a page that does not answer), the secret
  filter, and two browser tests on a real lab (unsaved code, cursor, a terminal command and a fake key, in the Lite
  editor; VS Code's file and lines). Real model: asked "Why is my check failing?", he looked and named the cause.
- Step A2, his full history in LabBox (owner, 29 November: "go ahead with step 2"). `jarvis_live/history.py`, built
  only from what LabBox already records (lesson steps visited, every Check and its results, tasks and hints, chapters,
  predictions, drills, design answers, certificates, tutor questions as counts): a "Today so far" line in every
  conversation's context (active time, the labs, Checks and the last result, chapters completed, the drill); tool
  `get_activity` (the recent timeline, day by day in their zone, newest first; reading grouped into stretches with
  times and steps; at least two days, so "yesterday" is never missed); tool `get_lab_history` (one lab chapter by
  chapter: done or where they are, time spent, each task passed with when and after how many failed Checks, or not
  yet with the last reason, hints, predictions right first time; a loose name finds the lab, else the one they are
  in or used last). Active time counts gaps up to 10 minutes, longer ones as one minute. Real model on the owner's
  data: "What did I do yesterday?" gave the JavaScript, Go and Forward Deployed Engineer reading; "How am I doing in
  JavaScript?" looked up the lab and answered honestly (many chapters open, no Checks passed yet).
- Step A3, live notes as things happen (owner, 29 November: "go ahead with step 3"). While a conversation is open,
  the page tells Jarvis what happens (`noteToJarvis` in `components/jarvisScreen.ts`): a Check (what passed, each
  failing task with its message and expected and actual values, and how many tasks are still on steps not reached,
  which are not failures), a chapter opened, a command that failed in the LabBox terminal (read from the terminal's
  own buffer: the command from its prompt line and up to six error lines, tracebacks, "command not found", compiler
  errors and the like; one note per command, none for a command that worked), and a tutor answer (question and
  answer, which LabBox does not store). The server adds each as a quiet system message ("[LabBox, 21:40] ...";
  `brain.say_note`), with secrets hidden, at most one a second per kind and 120 per conversation; no reply is asked
  for. One exception: after a second failed Check in a row on the same task, he offers help once, in one sentence,
  if "Greet me" (speak first) is on and nobody is talking. Notes follow the "see my screen" switch. Real model: the
  notes were accepted; unprompted after the second failure: "The first check still fails on hello.py, Sir; the hint
  is the very first line, and I can look at it with you now if you want."; asked about the terminal error, he named
  the NameError from `prnt`.
- "Voice distorts a bit, frequently" (owner, 29 November). Measured the whole playback chain in Chrome (Fish PCM
  through the player, volume, ducker, limiter and WebRTC loop, recorded after the loop): Fish delivers about 2.2 times
  faster than real time (no underruns), no dropouts and no timing drift even with a busy page; but a voice 5 dB louder
  than the test voice reached full scale and was hard-clipped (45 samples in 24 s at the default volume, 190 at the
  top), which the DynamicsCompressor did not prevent. Now the player itself applies the volume through a look-ahead
  limiter (`public/jarvis-live.worklet.js`): the queue holds his voice ahead, so the gain is already down when a loud
  syllable arrives, ramped smoothly, rising again over about half a second; ceiling -4 dBFS (the WebRTC loop adds
  about 2 dB on peaks). After: no clipping in any case, even 8 dB louder at the top volume on a busy page.
- "The voice keeps going high and low" (owner, 29 November, after the limiter): the look-ahead limiter rode every
  loud syllable (down before it, back up over half a second), which wavers. Now one steady level: the player learns
  his voice's loudest moment as chunks are queued (they arrive about twice as fast as they play) and holds the one gain
  that keeps it under -4 dBFS; a louder moment steps it down once, smoothly, before it plays; it never pumps back up;
  the loudest moment is remembered in the browser, so later conversations are steady from the first word. Measured
  (output against Fish's PCM, aligned): a normal voice 0.02 dB of variation; a voice 5 dB louder 0 dB once learned;
  no clipping. The owner's conversation records showed one dropped sound (no echo trouble); "wait wait wait" stopped
  him but was transcribed "Right, right, right".
- Recognition and sensitivity, measured (owner, 29 November: "check for recognition accuracy, sensitivity and
  others"). 18 phrases he would hear ("Wait, wait, wait", "Stop", "Yes", "What do you suggest?", "Explain what a for
  loop is", Hinglish, "strptime") in Fish Audio's free test voice, through a real Realtime session with his settings,
  at normal level, quietly (laptop microphone) and quietly with a room's hum, then fan, keyboard and creak sounds
  alone. With turn detection "medium": turns ended 1.6 to 2.1 s after the speech, and short answers 2.5 s apart were
  merged into one turn ("Yes. No. Right. Hello, Jarvis.") in a room with hum: most of the "wrong words" were merges.
  With "high": about 0.8 s, nothing merged, a 1.2 s pause inside one thought kept whole, 5 to 6% of words wrong (only
  "strptime" and Hinglish). No noise was ever taken for speech; quiet speech was always caught. The larger caption
  model (`gpt-4o-transcribe`) was barely better (4 to 5%) at twice the price, so captions stay on the mini model.
  `JARVIS_EAGERNESS` is now "high". (espeak's robotic voices were mostly not taken for speech at all, so they were
  left out of the comparison; OpenAI's speech voices with an Indian accent were not used: a paid API not yet approved.)
- "Paste the wording" (owner, 29 November: in a voice-only conversation he asked a learner to paste a task's text,
  and another time for an image). His persona now says it is a voice conversation and nothing else: never ask them to
  paste, copy, share, upload, type out, read out or send a picture; what is in LabBox he looks up himself with his
  tools; only for things outside LabBox may he ask them to say it in a few words. Real model, same situation: "I have
  opened chapter one" made him look at the screen and the lesson step and answer from them; "What does the task say?"
  made him look up the task.
- "A constant machine voice, like a CPU over working, until I log out ... winter night, everything still" (owner,
  29 November): the keep-awake hiss ran the whole time Jarvis was connected. Now a soft low rumble (120 to 400 Hz),
  only around his speech: on when they stop talking or a reply or greeting starts, off 3 s after his voice ends.
  Measured after the WebRTC loop: complete silence while off, -59.5 dBFS while on (it survives the codec, so the
  speaker still wakes before his first word).
- He opens places in LabBox (owner, 29 November: "Can you jump, Jarvis? ... open chapter one", then "build it").
  Tool `open_in_labbox` (`jarvis_live/navigate.py`): a lab (loose name; the one they are in or used last), a chapter
  (number, title, next, previous) and a step (number, next, previous, first, last, title). The server works out the
  place and refuses what cannot be opened with a reason he can say (a locked lab: "do not open it"; no such chapter or
  step), then sends "navigate"; the page opens it (`openPlace` in `JarvisLive.tsx`: the lab page takes it at once if it
  shows that lab, else after moving there, without a reload, so the conversation goes on; `peekPendingOpen` because
  React's development mode loads the page twice) and answers "navigated". Only when they ask (instructions). Real
  model: "open chapter one", "next step please", "take me to the Python lab, chapter two" each opened the right place;
  "what is this step about?" did not open anything. Also fixed: a "Sir." left as a sentence of its own lost its
  punctuation ("begins.."); now "begins.".
- His laser (owner, 29 November: "a laser should point out which topic or line he is discussing ... like Excalidraw's").
  He writes marks in place of words, and each is said as those words: [[line 12]] ("line 12"), [[line 12-14]],
  [[check]] ("Check"), [[terminal]], [[task]], [[hint]], [[editor]], [[output]], [[lesson: exact words]]
  (`jarvis_live/pointing.py`: the marks become an invisible placeholder per sentence, so the voice and the transcript
  get only words, and "reply_text" carries the sentence's "points"; at most two a reply; only with "see my screen").
  The page (`components/jarvisLaser.ts`, `findTarget` in `jarvisScreen.ts`) finds the target (the Lite editor scrolls
  to the line and gives its span; VS Code's visible line by number; the lesson's words, scrolled into view; the parts
  of the page by selector), keeps it on screen, and draws a glowing red stroke from Jarvis's orb (or the last target)
  that underlines a line or words, or circles a part, its tail fading within about a second; reduce motion gives a
  still highlight. Timed to his voice: a sentence's laser fires when that sentence starts, estimated from where the
  reply began to play, the characters before the sentence and his speaking rate (measured, remembered). An
  interruption cancels lasers not yet fired. First tries showed silent marks lost words ("Look at [[line 2]] and change
  it" spoken "Look at and change it"), hence marks said as words; and "the [[check]] button" doubled, hence page parts
  said by name with doubled words collapsed. Real model: "What's wrong with my code?" pointed at line 2 ("prnt at line
  2"); "where do I press to check?" pointed at Check. Browser tests: the laser lands on the editor line, lesson words,
  the Check button and the terminal (Lite) and a VS Code line.
- He leads the conversation (owner, 29 November: "I want Jarvis to lead ... keep asking and talking with me from time
  to time, not like now where I have to start it ... like an Iron Man type Jarvis"; "test full and rigorous"). A
  learner's "How chatty" (migration 0022, `jarvis_preference.chattiness`): Leading (default), Normal, Quiet. Unless
  Quiet, the page connects by itself on every page load (the login greeting only with "Greet me"), keeps coming back
  after a drop (also when the connection pass cannot be fetched: growing pauses), ends after
  `JARVIS_IDLE_END_MINUTES` (30) with no activity, and a click or a key brings him back. The page reports presence
  (visible, focused) and activity (typing, clicks, VS Code's keys too; never what). `jarvis_live/initiative.py` and
  `_initiative_loop`: every 2 s, when nobody is speaking or about to, the page is in front of them, they have not typed
  for 15 s and `JARVIS_MOMENT_GAP` (20 s) has passed, he speaks up about the freshest event (a chapter opened, not the
  one they were in when he connected; a Check passed; a chapter finished; the same task failing twice; back after
  10 minutes away) or, in quiet time, checks in when they seem stuck (`JARVIS_STUCK_SECONDS`, 240, once per quiet
  stretch), offers a tip (`JARVIS_TIP_SECONDS`, about 420, Leading) or suggests a break (`JARVIS_BREAK_MINUTES`, 90,
  Leading). Unprompted lines are written whole first and kept to his point and his closing sentence; words he wrote
  before a lookup ("let me check ...") are not said; the reply after a tool keeps the same instructions (an unprompted
  line once lost them and ran 35 s). His persona gained how an assistant leads: anticipate, report facts first,
  understated, mind their time, offer and never push. The page shows what he says beside the orb when the panel is
  closed, and a red dot while the microphone is on. Also fixed on the way: a reply the model wrote twice (only the
  first copy is said, a real continuation still is), marks written loosely ("[[check button]]", "[[point at line 3]]",
  unknown ones said as words), the greeting's page on a lab page. Real checks (test voice, short timings): connects by
  itself; a new chapter introduced in two sentences; a stuck check-in and a tip; a question still answered at length,
  "okay" still only dips him, "wait, stop" still stops him; after a backend restart back within a second of it being
  up; ended when idle; a click brings him back (`frontend/scripts/jarvis-lead-check.mjs`,
  `jarvis-resilience-check.mjs`).
- Owner's test, 29 November, night ("commit first, this looks good"; saved as v7), then four fixes and a tool:
  captions in English only (a caption in another script, "Open Python" came back in Odia, or Hinglish with two or
  more Hindi words, is translated into English by the text model; English passes untouched; "no Hindi text, only
  English"); where they are (after "open FastAPI" he looked at the screen while Python was still showing: the open
  action now waits until the page reports the new place, a quiet note tells him whenever the lab or chapter changes,
  and his context starts with "On their screen right now"; real voice test: "You're now in the FastAPI lab, chapter 1
  ... step 1", then "Which lab am I in now?" answered FastAPI); a laser that does not depend on marks (he never wrote
  one and said he could not point): the server points at what he names, "line 15 in main.py" (the Lite editor opens
  main.py first), a quoted lesson sentence, Check, the terminal, the hint, the Output tab, up to three a reply, and his
  instructions say plainly he has a real laser (the mark syntax confused him and was taken out of them); no
  "let me take a quick look" (a reply's first sentence waits up to 0.7 s and is dropped if a lookup follows);
  open_in_labbox also switches Read and Action mode. After a refresh the microphone starts if allowed, and "Click
  anywhere to hear Jarvis" shows beside the orb until sound is allowed ("voice is silent now": after a refresh Chrome
  waited for a click). The learner's own laser pen (`components/LaserPen.tsx`, the top bar's Laser button or Alt+L):
  drag to draw a fading red line, Esc to stop, the wheel still scrolls.
- Owner's test, 29 November, morning ("the laser on the lesson does not work ... he could not go to the dashboard"):
  lesson words are now matched the way a person reads them (`findText` in `jarvisScreen.ts`: letters and numbers only,
  any case or quotes, "Harsh’s" matches "Harsh's", across bold and code; the longest run of four or more words if not
  all are there); a passage over lines is circled; "the title" / "the heading" points at the step title; quotes of two
  or more words count; and when he says the current step's or chapter's title, quoted or not, the laser finds it. The
  open action also goes to the dashboard ("go home", "close this lab") or a lab's course page; the panel tells the
  server when no lab is open. Real voice test: "Open the Python lab" then "close this lab and go to the dashboard":
  "You're back on the dashboard."
- Known: an interrupted reply counts the audio Fish generated, not only what was heard, against the daily minutes.
  The voice is whatever `FISH_VOICE_ID` in `backend/.env` names; a community clone of the film's voice was declined
  (the specification asks for an original voice).



**Parked (owner, 28 November, evening).** The Fish Audio build (steps 1 to 5: context and greeting, migration 0019,
limits and memory, the Fish Audio client, `gpt-transcribe` recognition, the live WebSocket session) was reverted
before it was pushed; the owner is improving the OpenAI realtime voice (`app/jarvis.py`) instead. The specification
`specs/jarvis.md` and this plan stay for later, if the realtime voice does not work out. The reverted code is in git:
commits `aa4f124`, `49912b2`, `f63563d`, `3a9b894` and `e02d131` (cherry-pick them in that order to bring it back;
the migration would then need a new number if others were added since).

Findings worth keeping from that build: `gpt-6-luna` reasons by default, which once used the whole token cap and said
nothing (set `reasoning.effort` to `none`; `minimal` is refused), first word then in 0.6 to 1.1 s; `gpt-transcribe`
returned a test sentence word for word 1.23 s after the commit, connecting takes about 1.4 s; never use usernames as
names (some are machine-made). Fish Audio's dashboard answered 503 on 28 November, so the voice was never tried.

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

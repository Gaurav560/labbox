<!-- The owner's specification for Jarvis on OpenAI Realtime (28 November 2026, evening), kept word for word (em
dashes replaced by colons, per the project rule). It is the ACTIVE Jarvis specification; `specs/jarvis.md` (Fish
Audio) is parked and is built only if this one does not work out. Build record: JARVIS.md, "Realtime" section. -->

# MASTER IMPLEMENTATION PROMPT: LABBOX JARVIS
## OpenAI Realtime Audio | Cinematic British Voice | Production-Quality Prototype

You are working inside my existing LabBox codebase as a senior full-stack engineer, real-time audio engineer, AI engineer and product architect.

Your task is to refine and complete the existing JARVIS voice assistant implementation.

This is NOT a request to build an entirely new application. JARVIS is already partially implemented. Inspect the existing implementation, understand what is working, identify what is incomplete or incorrect, and improve it without breaking existing LabBox functionality.

# 1. THE PRIMARY OBJECTIVE

I want JARVIS to become a sophisticated, real-time, voice-first AI assistant inside LabBox.

The student should be able to speak naturally to JARVIS, and JARVIS should respond naturally using OpenAI's Realtime Audio API.

The entire voice experience must initially use OpenAI only.

**Strict technology requirements:**

- OpenAI Realtime API for speech-to-speech interaction.
- Starting model: `gpt-realtime-2.1-mini`.
- Starting voice: `cedar`, but do not assume this is the best voice.
- Browser microphone for speech input.
- OpenAI-generated audio for speech output.
- WebRTC for browser-to-OpenAI real-time audio wherever appropriate.
- Existing LabBox backend for authentication, permissions, student context, session authorization, usage accounting and tool execution.

Do NOT introduce:

- Fish Audio.
- ElevenLabs.
- Kokoro.
- Piper.
- Browser SpeechSynthesis.
- External TTS providers.
- A separate speech-generation pipeline.
- Any other paid audio provider.

Do not introduce another audio provider as a fallback.

The purpose of this phase is to determine how good a cinematic JARVIS experience can become using OpenAI Realtime alone.

If the voice is satisfactory, I want to continue with this architecture and avoid external voice providers entirely.

# 2. MOST IMPORTANT: JARVIS VOICE IDENTITY

This is the highest-priority part of the project.

The existing implementation technically works, but the voice sounds wrong. Previous attempts to improve it by repeatedly changing the system prompt did not produce the desired result.

Do not repeat that mistake.

I do not want a generic AI assistant voice.

I want an original, sophisticated, cinematic British male AI voice.

I am NOT asking you to clone, impersonate or reproduce the exact voice of a copyrighted fictional character or actor.

I am describing a set of vocal characteristics and a cinematic sound aesthetic.

## 2.1 Target acoustic identity

JARVIS should sound like:

- A mature adult male.
- Naturally deep, but not excessively bass-heavy.
- Rich, full-bodied and resonant.
- Smooth, refined and slightly textured.
- A warm, controlled lower vocal register.
- Clear, precise and articulate.
- Sophisticated contemporary Southern British English.
- Polished Received Pronunciation influence.
- Calm, confident and composed.
- Quietly authoritative.
- Intellectually sophisticated.
- Naturally conversational.

The voice should have a strong and distinctive presence.

It should feel like a sophisticated intelligence speaking through a premium cinematic sound system.

It must NOT sound like:

- A young male assistant.
- A thin or high-pitched voice.
- A generic American AI assistant.
- A cheerful customer-support representative.
- A robotic narrator.
- An exaggerated aristocratic British character.
- A movie-trailer narrator.
- An artificially deep voice with exaggerated bass.
- A theatrical actor deliberately performing a dramatic role.

## 2.2 Cinematic delivery

The word CINEMATIC is important.

I want the following qualities:

**Presence:** The voice should command attention naturally without sounding aggressive.

**Depth:** The lower register should feel rich, rounded and substantial.

**Resonance:** The voice should feel full and well-supported, not thin or nasal.

**Articulation:** Every word should be exceptionally clear.

**Pacing:** Measured, deliberate and conversational. Never rushed.

**Intonation:** Subtle, sophisticated variations. Avoid flat or repetitive delivery.

**Warmth:** A slight human warmth beneath the composed exterior.

**Authority:** JARVIS should sound confident without shouting, exaggerating or overemphasising words.

**Emotion:** Restrained and intelligent. Avoid excessive excitement.

**Pauses:** Natural pauses between meaningful thoughts, without artificial dramatic silence.

Do not make every sentence sound like a movie trailer.

Cinematic should describe the voice's presence and quality, not theatrical narration.

## 2.3 British pronunciation

Use contemporary, educated Southern British English.

Requirements:

- British vowel pronunciation.
- Refined, natural British intonation.
- No American accent.
- No exaggerated aristocratic pronunciation.
- No old-fashioned theatrical English.
- No forced accent.
- Consistent pronunciation of technical terms, programming languages, names and numbers.

The voice should sound naturally British, not like someone imitating a British accent.

## 2.4 Speech personality

JARVIS should communicate like an exceptionally intelligent, composed and well-mannered personal AI assistant.

Personality:

- Intelligent without arrogance.
- Confident without aggression.
- Polite without excessive formality.
- Warm without being sentimental.
- Witty without becoming comedic.
- Professional without being cold.
- Direct without being rude.

Use understated dry wit occasionally.

Do not force jokes.

Do not use exaggerated enthusiasm.

Do not sound like a typical chatbot.

Do not repeatedly say "How can I help you today?"

Do not repeatedly announce that you are an AI.

## 2.5 Voice audition: MANDATORY BEFORE FINAL SELECTION

Do not simply retain `cedar` because it is already configured.

First inspect the official OpenAI Realtime documentation and identify every voice currently supported by the selected model.

Do not invent voice IDs or assume that voices supported by another model are supported here.

Create a repeatable voice audition process.

Where the API allows it, test every relevant available voice using identical text, identical model settings and identical voice instructions.

Use the following test scripts.

### Test A: Cinematic greeting

"Good evening. Welcome back. I've reviewed your progress since our last session. You've made some rather interesting progress. Shall we continue where we left off?"

### Test B: Intelligent conversation

"An interesting question. The important distinction is not what the system can do, but how intelligently it decides when to do it. Allow me to explain."

### Test C: Technical explanation

"Let's examine the problem. Your application receives a request, validates the input, processes the business logic and returns a response. The important part is understanding where the bottleneck actually occurs."

### Test D: Short acknowledgement

"Certainly. Allow me a moment."

### Test E: Subtle dry wit

"Well, that was rather unexpected. Fortunately, we have a solution."

### Test F: Hindi and Hinglish

"Bilkul. Let's take a closer look at the problem. I think we can solve this quite elegantly."

Evaluate each voice against:

1. Perceived vocal maturity.
2. Natural depth.
3. Resonance.
4. British pronunciation.
5. Masculine vocal character.
6. Smoothness.
7. Clarity.
8. Conversational naturalness.
9. Cinematic presence.
10. Suitability for extended conversations.

Do not select a voice based on its name.

Actually generate and listen to the samples.

If direct audio evaluation is not possible in your development environment, build an audition interface that lets me listen to each sample and select the best voice.

Keep the selected voice configurable in one central location.

## 2.6 Voice instruction optimisation

After selecting the best underlying voice, refine the instructions.

Do not assume that a system prompt can change the physical timbre of the selected voice.

Understand the distinction between:

- Underlying voice identity.
- Accent and pronunciation.
- Speaking pace.
- Emotional delivery.
- Conversational personality.

The selected voice determines much of the underlying sound. Instructions should refine how it speaks, not pretend to change its vocal anatomy.

Test multiple instruction variations and compare the actual audio.

Keep a record of:

- Voice ID.
- Model ID.
- Instructions.
- Test sample.
- Observed results.
- Selected configuration.

Do not claim that a configuration is successful until the generated audio has been auditioned.

# 3. EXISTING PRODUCT ARCHITECTURE

## 3.1 Where JARVIS appears

JARVIS appears on:

- LabBox dashboard: `/labs`.
- Every lab page: `/labs/<lab>`.

There is a JARVIS orb on these pages.

The orb opens a conversation panel containing:

- Live captions of what JARVIS is saying.
- Conversation status.
- Remaining session time.
- Settings gear.
- Close button.
- Microphone status.

Phones currently get reading mode only. Do not introduce mobile voice functionality in this phase unless the existing implementation already supports it.

The current implementation mounts JARVIS separately on each page.

Moving to another page currently ends the conversation.

Preserve this behaviour unless there is a clear reason to change it. Do not redesign the application-wide navigation or session architecture without first documenting the implications.

## 3.2 Audio architecture

The browser should connect directly to OpenAI Realtime using the supported browser connection mechanism, preferably WebRTC.

The LabBox backend must never proxy the actual audio stream.

The backend is responsible for:

1. Authenticating the student.
2. Checking subscription and permissions.
3. Enforcing usage limits.
4. Constructing JARVIS instructions.
5. Gathering student context.
6. Creating the short-lived client credential or session authorization using the official OpenAI mechanism.
7. Returning only the temporary authorization to the browser.
8. Handling authenticated tool requests.
9. Recording usage and cost.
10. Ending or denying sessions when limits are reached.

The permanent OpenAI API key must never reach the browser.

Use the official current Realtime API documentation. Do not rely on outdated SDK examples or deprecated endpoints.

# 4. STUDENT CONTEXT

When a conversation begins, JARVIS should receive relevant information about the student.

Use the existing LabBox database and existing services.

Do not create duplicate student, course, lab, task or progress models.

## 4.1 Personal context

JARVIS should know:

- Student's actual name.
- Preferred form of address, if configured.
- Username only as an internal identifier, not automatically as the spoken name.
- Subscription plan: Pro or free trial.
- Membership duration.
- Learning goal from registration.
- Learning level.
- XP.
- Current streak.
- Best streak.

Never use a machine-generated username as a spoken name unless the student explicitly chose it.

Never automatically address the student as "Sir".

## 4.2 Time awareness

Use the student's configured timezone.

Default timezone: `Asia/Kolkata`.

Time boundaries:

- Morning: 5 AM to 12 PM.
- Afternoon: 12 PM to 5 PM.
- Evening: 5 PM to 9 PM.
- Night: after 9 PM.

Use the actual local date and time.

Greetings should be natural and context-aware.

Do not repeat the same greeting every time.

## 4.3 Learning context

JARVIS should know:

- Up to six labs the student has started, newest first.
- Tasks passed versus total tasks.
- Last chapter opened and its date.
- Certificates earned.
- Tasks where the student struggled during the current week.
- Tasks that failed two or more checks and remain incomplete, up to five.
- Current learning goal.
- Learning level.

## 4.4 Current location inside LabBox

When the student is inside a lab, JARVIS should know:

- Lab name.
- Chapter number.
- Chapter title.
- Total steps.
- Current step number.
- Step type.
- Step title.
- Task title, if present.
- Whether the task passed.
- Number of hints already used.

On the dashboard, JARVIS should know that the student is not currently inside a lab.

## 4.5 Conversation memory

For Pro students, JARVIS may receive concise notes from the previous three conversations.

Memory should be useful and contextual.

Do not permanently store every spoken sentence.

At the end of a conversation, create a short summary containing relevant information such as:

- What the student was working on.
- What they understood.
- What they struggled with.
- Important unresolved questions.
- Suggested next learning step.

Do not store sensitive or unnecessary information.

Students must be able to forget their JARVIS memory.

# 5. MID-CONVERSATION TOOLS

JARVIS can use five read-only tools.

All tools must use the existing LabBox backend and authorization rules.

### Tool 1: Current lesson step

Retrieve the complete text of the current lesson step.

### Tool 2: Current task

Retrieve:

- Task description.
- What the task asks the student to implement.
- Only hints the student has already opened.

Never reveal unopened hints.

### Tool 3: Student code

Retrieve the student's files for the current chapter.

Never retrieve or expose the reference solution.

JARVIS should identify relevant files and line numbers rather than reading entire files aloud.

### Tool 4: Last task check

Retrieve:

- Whether the task passed.
- Error or feedback message.
- Expected result.
- Actual result.
- Execution output.

### Tool 5: Student progress

Retrieve:

- Every lab the student has started.
- Overall LabBox lab catalogue.

All tools are read-only.

JARVIS must never:

- Modify student code.
- Submit a task.
- Mark a task as complete.
- Change progress.
- Reveal reference solutions.
- Bypass LabBox permissions.

# 6. TEACHING BEHAVIOUR

JARVIS is a learning companion, not a solution generator.

When a student is struggling:

- Understand the current task.
- Identify what they have already attempted.
- Ask useful questions.
- Give hints progressively.
- Point to relevant files and line numbers.
- Explain concepts in simple language.
- Encourage the student to reason through the problem.

Never immediately provide the complete task solution.

Never expose reference solutions.

Avoid reading code aloud.

For programming questions, refer to filenames, methods, classes and line numbers where available.

Use short conversational explanations.

The default response should be concise, with a maximum of approximately 30 words per turn. This is a guideline, not a reason to truncate important explanations.

Longer explanations are permitted when the student explicitly requests them.

# 7. PROACTIVE CONVERSATION RULES

JARVIS should not constantly interrupt students.

He should speak proactively only when a meaningful event occurs.

These triggers must not consume OpenAI API audio usage simply to check whether a trigger occurred.

Use application events and backend rules.

## 7.1 Student appears stuck

When the student is on a task that has not passed, JARVIS may offer help if:

- The same task fails three checks consecutively.
- The student has used every available hint.
- The student has spent eight minutes on the task without pressing Check.

Check after every Check action and once per minute.

Offer assistance only once per task every six hours.

## 7.2 Welcome

For a new student who has not opened any lab:

"Welcome to LabBox. Shall I help you choose your first lab?"

For a returning student who has been away for six or more hours:

"Welcome back. You were working on X, Chapter N. Shall we pick up where you left off?"

Include a Continue action when relevant.

This should happen once per browser session.

## 7.3 Celebrations

Recognise:

- First task ever completed.
- Chapter completion.
- Lab completion.

Each celebration should happen only once.

For chapter completion, provide a link to the next chapter.

For lab completion, provide a link to the certificate.

Avoid exaggerated excitement. Celebrate with understated warmth.

# 8. CONVERSATION EXPERIENCE

## 8.1 Starting a conversation

The student can start a conversation by:

- Clicking "Talk to JARVIS".
- Accepting a proactive offer.

The first time, display "What JARVIS can see" before enabling the microphone.

After permission is granted, establish the Realtime session.

JARVIS should speak first with:

- One short contextual sentence.
- One relevant question.

Do not deliver a long introductory speech.

## 8.2 Natural conversation

The student should be able to speak naturally.

Avoid requiring a button press for every sentence.

Use supported automatic turn detection and semantic VAD.

Configure microphone and audio handling for natural conversational interaction.

## 8.3 Interruption

Interruption is mandatory.

When the student speaks while JARVIS is talking:

- Detect the interruption.
- Stop or truncate the current assistant audio appropriately.
- Do not play stale audio after interruption.
- Let the student complete the new utterance.
- Generate a response to the new utterance.
- Continue using the same selected voice.

Do not allow overlapping speech.

Test this with repeated interruptions and different network conditions.

## 8.4 Captions

Show live captions for JARVIS's speech.

Where supported, display the student's recognised speech as well.

Keep the interface minimal and elegant.

Do not clutter the screen with technical debug information.

# 9. LANGUAGE

JARVIS should understand and respond in the language the student uses.

If the student speaks English, respond in English.

If the student speaks Hindi, respond naturally in Hindi.

If the student speaks Hinglish, respond naturally in Hinglish.

Do not force English when the student prefers Hindi.

Keep the same underlying voice identity and composed personality across languages.

Do not assume that British English pronunciation applies to Hindi speech.

# 10. PROACTIVE VOICE SETTINGS

Settings are available in the profile menu and the JARVIS panel gear.

### Tap mode

JARVIS waits for the student to initiate a conversation.

This is the default.

### Talk first mode: Pro only

When a meaningful event occurs, JARVIS can initiate a conversation.

This only works after the student has granted microphone permission and interacted with the page as required by browser autoplay policies.

Never attempt to bypass browser microphone or autoplay permissions.

### Off mode

No orb and no proactive offers.

### What JARVIS can see

Explains the student context available to JARVIS.

### Forget

Deletes the student's stored JARVIS conversation notes.

# 11. DAILY LIMITS AND COST CONTROL

These are initial defaults, configurable in Admin → Jarvis.

| Category | Default |
|---|---:|
| Pro learners and admins | 20 minutes per day |
| Free learners | One 3-minute trial per account |
| Free trial site-wide limit | 10 trials per day |
| Site budget | $1.50 per day |
| Monthly hard limit | $40 |

Enforce limits on the backend.

Never rely exclusively on frontend timers.

The server must be able to deny new sessions and terminate an active session when a hard limit is reached.

Do not abruptly cut off the student in the middle of a sentence if a graceful ending is possible.

Before ending, JARVIS should communicate that the daily voice allowance has been reached.

## 11.1 Usage accounting

The existing implementation reports OpenAI usage from the browser every 15 seconds.

Inspect this carefully.

Do not blindly trust client-reported usage for billing enforcement.

Use authoritative usage information available from OpenAI session and usage events wherever possible.

Reconcile usage server-side.

Track:

- Student ID.
- Session ID.
- Model.
- Voice.
- Session start and end.
- Input audio usage.
- Output audio usage.
- Text input and output usage.
- Estimated cost.
- Termination reason.

Avoid recording actual microphone audio.

The student should be able to see remaining time.

## 11.2 Cost optimisation

The initial model is `gpt-realtime-2.1-mini`.

Do not automatically upgrade to a more expensive model.

Keep the model configurable.

Use the current official OpenAI pricing rather than hardcoding assumed rates.

Track actual cost per session.

The current observed reference is approximately $0.03 for a 20-second conversation, but verify actual costs instead of treating this as a guaranteed rate.

# 12. PRIVACY AND SECURITY

The microphone stream goes to OpenAI for the active conversation.

LabBox does not record or persist raw microphone audio.

Only session duration, usage and permitted conversation memory should be stored.

Requirements:

- Permanent API keys remain server-side.
- Temporary credentials are short-lived.
- Authenticated students only.
- Every tool call must validate student ownership.
- Students cannot access another student's progress or code.
- Rate limiting.
- Session expiration.
- Secure WebRTC session setup.
- Secure backend tool endpoints.
- No sensitive audio or API credentials in logs.
- Proper cleanup when a session ends.

# 13. ERROR HANDLING

Handle:

- Microphone permission denied.
- OpenAI session creation failure.
- Expired temporary credentials.
- WebRTC connection failure.
- Network disconnection.
- OpenAI API errors.
- Usage limit reached.
- Daily budget exhausted.
- Unsupported browser.
- Duplicate sessions.
- Empty speech input.
- Audio playback failure.
- Tool execution failure.
- Unexpected page navigation.

Give the student clear, simple feedback.

Provide a reconnect option where appropriate.

Never silently pretend that a conversation is still active when the connection has failed.

# 14. VISUAL AND PRODUCT DESIGN

Preserve the existing LabBox design system.

Do not redesign the entire product.

JARVIS should feel like a premium, minimal personal assistant.

The orb and conversation panel should communicate the current state clearly.

Required states:

- Initialising.
- Connecting.
- Ready.
- Greeting.
- Listening.
- Processing.
- Speaking.
- Interrupted.
- Muted.
- Disconnected.
- Reconnecting.
- Permission denied.
- Daily limit reached.
- Error.

The microphone must never appear active when it is not.

The student must always have a clear way to mute or end the conversation.

# 15. ENGINEERING WORKFLOW: DO NOT SKIP

Before modifying anything, inspect the complete relevant codebase.

Identify:

- Frontend framework and structure.
- Backend framework and structure.
- Authentication.
- Student and subscription models.
- Lab, chapter, step and task models.
- Progress tracking.
- Database migrations.
- Existing JARVIS services.
- Existing Realtime API implementation.
- WebRTC implementation.
- Session authorization.
- Usage tracking.
- Admin settings.
- Existing UI components.
- Existing tests.
- Deployment configuration.

Do not assume the architecture from this prompt is more accurate than the actual code.

## Phase A: Audit

Produce a concise audit containing:

1. What already works.
2. What is broken.
3. What is incomplete.
4. Why the current voice sounds wrong.
5. Current model and voice configuration.
6. Current Realtime API connection method.
7. Current usage-accounting implementation.
8. Files that need modification.

## Phase B: Voice refinement

This is the first implementation priority.

1. Verify official model and voice support.
2. Build the voice audition mechanism.
3. Generate identical audio samples.
4. Allow me to listen and compare.
5. Select the strongest underlying voice.
6. Refine the cinematic British delivery instructions.
7. Test the actual audio.
8. Keep the chosen configuration centralised and editable.

Do not spend time polishing unrelated UI while the voice identity remains unresolved.

## Phase C: Implementation

Improve the existing implementation.

Do not rewrite working services unnecessarily.

Do not introduce duplicate database models.

Do not create mock functionality and claim it is production-ready.

Do not introduce unrelated refactoring.

Do not make irreversible database or infrastructure changes without approval.

## Phase D: Testing

Test:

- Login and greeting.
- New student greeting.
- Returning student greeting.
- Timezone-aware greeting.
- Correct name and preferred form of address.
- Correct current lesson context.
- Correct progress information.
- Tool authorization.
- Task assistance.
- No reference solution exposure.
- Voice consistency.
- British pronunciation.
- Hindi and Hinglish conversations.
- Natural turn detection.
- Interruption.
- No overlapping or stale audio.
- Session expiration.
- Usage limits.
- Cost tracking.
- Duplicate sessions.
- Page navigation.
- Reconnection.
- Student data isolation.
- Unauthorized tool access.

Where a test requires real microphone hardware or actual OpenAI credentials, document it clearly and do not pretend it passed.

# 16. DEFINITION OF DONE

This phase is complete only when:

1. JARVIS works using OpenAI Realtime alone.
2. The browser connects securely.
3. The backend controls session authorization.
4. The student receives relevant LabBox context.
5. JARVIS can speak and listen naturally.
6. The student can interrupt JARVIS.
7. Captions work.
8. Daily limits are enforced.
9. Usage and costs are recorded.
10. The existing five read-only tools work securely.
11. The chosen voice has been auditioned.
12. The cinematic British voice instructions have been tested against actual audio.
13. The selected configuration is easy to change.
14. No external TTS provider is required.
15. Existing LabBox functionality remains intact.

# 17. FINAL REPORT

When finished, provide:

- Summary of the existing implementation.
- Files changed.
- Architecture changes.
- Exact OpenAI model ID.
- Exact selected voice ID.
- Final voice instructions.
- Voice audition results.
- Actual limitations of the selected voice.
- Realtime connection method.
- Usage-accounting approach.
- Tests performed and results.
- Any remaining manual testing.
- Estimated cost based on current OpenAI pricing.
- Instructions for running and demonstrating JARVIS locally.

Do not declare the voice successful simply because the instructions look good.

The final judgement must be based on listening to the actual generated speech.

# FINAL PRIORITY

My immediate goal is to get the best possible cinematic British male AI assistant voice from OpenAI Realtime.

I want JARVIS to sound mature, rich, resonant, refined, composed, articulate and naturally authoritative.

Voice quality is not a cosmetic afterthought. It is central to the identity of this product.

Do not keep telling me that you cannot replicate JARVIS. I am not requesting an exact character or actor imitation.

I am requesting an original cinematic British AI voice with clearly defined acoustic and delivery characteristics.

First make the voice sound as good as the selected OpenAI voice realistically allows. Then refine the rest of the experience.

Do not stop after producing a plan. Audit, implement, test and report.

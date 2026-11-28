# MASTER ENGINEERING PROMPT: BUILD JARVIS: LABBOX REAL-TIME PERSONAL AI VOICE ASSISTANT

<!-- The owner's specification for Jarvis, given on 28 November 2026, kept word for word (the only change: every em dash
     became a colon, or "..." inside a sentence, because the repository has none). It overrides the earlier Jarvis plans in
     ROADMAP.md section B 2e. -->

**Role:** Act as a Principal Software Architect, Senior Full-Stack Engineer, AI Engineer and Voice Systems Engineer.

**Coding model:** Claude Code Opus 5.5.

**Project:** LabBox.

**Objective:** Design and implement a production-quality, real-time, context-aware personal AI voice assistant called JARVIS, integrated into the existing LabBox application.

---

# PART 1: UNDERSTAND THE PRODUCT BEFORE WRITING CODE

I want to build a personal AI assistant that behaves like JARVIS from Iron Man in terms of conversational experience, situational awareness, composure and voice characteristics.

This is NOT a conventional chatbot.

This is NOT a simple text-to-speech application.

This is NOT a voice-enabled chatbot that waits for users to press a microphone button every time they want to speak.

It must behave like a real-time conversational personal assistant.

The student should feel that they have a personal AI assistant who:
- Knows who they are.
- Understands their learning journey.
- Remembers previous conversations.
- Knows what they are currently studying.
- Understands the time of day.
- Initiates meaningful conversations.
- Listens naturally.
- Responds intelligently.
- Can be interrupted.
- Remains available throughout the student's active LabBox session.

The assistant must maintain one consistent personality and one consistent voice identity.

**The most important objective is to make JARVIS feel like a real intelligent companion, not an AI chatbot reading information from a database.**

# PART 2: MANDATORY TECHNOLOGY ARCHITECTURE

Use the following architecture.

## 2.1 AI Intelligence: OpenAI

OpenAI will be responsible for:
- Understanding student queries.
- Reasoning and generating responses.
- Maintaining conversational context.
- Understanding follow-up questions.
- Deciding when to ask questions.
- Generating contextual greetings.
- Using student learning information.
- Deciding what the student should study next.
- Generating natural conversational responses.

Use an appropriate current OpenAI text model for conversational intelligence.

Do not use OpenAI's native generated voice for this implementation.

OpenAI must generate text responses only.

## 2.2 Voice Generation: Fish Audio

Fish Audio is responsible for ALL outgoing spoken audio.

This is a mandatory requirement.

Every single spoken response must use Fish Audio, including:
- Greetings.
- Good morning / Good afternoon messages.
- Short acknowledgements.
- "Certainly, Sir."
- "Understood."
- "Of course."
- Long explanations.
- Follow-up questions.
- Conversational responses.
- Closing statements.

NEVER switch between OpenAI's native voice and Fish Audio.

NEVER use browser-generated speech.

NEVER use operating-system TTS.

NEVER use another voice provider as an automatic fallback.

There must be one consistent voice throughout the entire experience.

### Voice characteristics

I want an original, sophisticated cinematic British male voice with these characteristics:

- Deep, rich baritone.
- Mature and composed.
- Refined British pronunciation.
- Smooth and natural vocal texture.
- Calm, authoritative delivery.
- Intelligent and articulate.
- Slightly dry humour.
- Subtle warmth.
- Natural pauses.
- Professional conversational pacing.

Avoid:
- Robotic speech.
- Excessive enthusiasm.
- Exaggerated emotions.
- High-pitched delivery.
- Artificially dramatic acting.
- Overly slow speech.

The voice must remain consistent across every response and every session.

Use a Fish Audio voice that I own or am authorised to use. Do not attempt to clone an unauthorised person's voice or reproduce a protected character's exact voice.

### Fish Audio implementation requirements

Before implementation:

1. Examine Fish Audio's current official developer documentation.
2. Identify the appropriate text-to-speech model.
3. Check whether streaming generation is supported.
4. Identify the correct streaming protocol.
5. Understand authentication requirements.
6. Understand voice ID configuration.
7. Understand audio format requirements.
8. Understand connection limits and pricing.
9. Identify supported interruption and cancellation behaviour.

Do not invent endpoints, SDK methods, request parameters or model names.

Use the current officially documented API.

Keep the voice ID configurable through environment variables.

# PART 3: REAL-TIME CONVERSATIONAL EXPERIENCE

This is one of the most important requirements.

I want a natural, continuous, full-duplex voice conversation.

The student must NOT have to press a button every time they want to speak.

The microphone should remain available while the assistant is active, subject to microphone permission and the student's mute control.

## 3.1 Natural conversation

The interaction should work like this:

1. JARVIS speaks.
2. The student listens.
3. The student responds naturally.
4. JARVIS understands the response.
5. JARVIS generates an intelligent reply.
6. Fish Audio generates the spoken response.
7. The conversation continues naturally.

There should be no requirement to submit each individual sentence manually.

## 3.2 Barge-in / Interruption

This is mandatory.

The student must be able to interrupt JARVIS at ANY point.

Example:

JARVIS: "Today, I suggest we continue with Spring Security because..."

Student: "Wait, I have a question."

Expected behaviour:

1. Detect the student's speech while JARVIS is speaking.
2. Immediately stop current audio playback.
3. Cancel or discard pending audio generation for the interrupted response.
4. Do not play any remaining audio from the previous response.
5. Capture the student's complete new utterance.
6. Send it to the intelligence layer.
7. Generate an appropriate response.
8. Speak the new response using the SAME Fish Audio voice.

Do not allow overlapping audio.

Do not allow old audio chunks to continue playing after an interruption.

Do not let a previously generated response overwrite a newer conversation turn.

Implement proper cancellation, session IDs, turn IDs and stale-response protection.

## 3.3 Voice Activity Detection

Implement Voice Activity Detection (VAD).

It must distinguish between:
- The student speaking.
- The student pausing.
- Background noise.
- JARVIS speaking.
- The student interrupting JARVIS.

Support configurable:
- Speech detection threshold.
- Silence duration.
- Minimum speech duration.
- Maximum utterance duration.

Avoid cutting off the student's sentences prematurely.

Use acoustic echo cancellation where supported to prevent JARVIS's own speaker output from being mistaken for student speech.

## 3.4 Low-latency streaming

Do not generate an entire response as a single audio file before playback.

Implement streaming:

1. OpenAI generates response text incrementally.
2. Text is collected into appropriate speech chunks.
3. Completed chunks are sent to Fish Audio.
4. Fish Audio generates audio progressively.
5. The frontend plays audio as soon as usable audio arrives.

Do not split text randomly in the middle of words or sentences.

Maintain sentence boundaries where practical.

Preserve punctuation and conversational flow.

Handle audio buffering, playback queues and backpressure correctly.

The architecture must support concurrent listening and speaking.

## 3.5 Speech recognition

Evaluate the appropriate current speech recognition solution.

Options may include:
- OpenAI transcription services.
- Fish Audio ASR, if suitable.
- Another documented speech recognition provider, if technically justified.

Select the option that offers the best balance of:
- Accuracy.
- Latency.
- Cost.
- Reliability.
- Language support.

Keep speech recognition independent of the TTS provider.

Do not assume Fish Audio TTS automatically provides speech recognition.

# PART 4: CONTEXT-AWARE GREETING SYSTEM

JARVIS must initiate a conversation when a student logs in.

The first greeting must be based on:
- Current Indian Standard Time (IST).
- Student's preferred form of address.
- Student's learning progress.
- Last completed lesson.
- Previous conversations.
- Current learning objectives.

Do not use the same fixed greeting every time.

## 4.1 Time-aware greetings

Use IST as the default timezone. If the student has explicitly configured another timezone, respect that setting.

Suggested greeting periods:

| Time | Greeting category |
|---|---|
| 5 AM – 11:59 AM | Morning |
| 12 PM – 4:59 PM | Afternoon |
| 5 PM – 8:59 PM | Evening |
| 9 PM – 4:59 AM | Late night |

These are suggested periods, not mandatory scripts.

### Morning example

"Good morning, Sir. Hope you've had a refreshing start to the day. Where shall we begin this morning?"

### Afternoon example

"Good afternoon, Sir. Welcome back. Shall we continue where we left off, or is there something particular you'd like to explore today?"

### Evening example

"Good evening, Sir. How has your day been? Are we continuing with our previous topic today?"

### Night example

"Good evening, Sir. Burning the midnight oil, I see. How has your day been? Shall we pick up where we left off?"

These are examples of the desired personality.

Do not reproduce them verbatim every time.

Generate contextually appropriate and varied greetings.

Do not assume that someone studying at night is tired or that someone studying in the morning has just woken up.

## 4.2 Personalised conversation initiation

JARVIS must know the student's learning context before speaking.

Example student information:

- Name: Rahul.
- Current course: Java Backend Development.
- Last completed chapter: Spring Boot Fundamentals.
- Current chapter: Spring Security.
- Last activity: Yesterday at 10:30 PM.
- Progress: 65%.
- Pending assignment: Authentication implementation.
- Previous conversation: Student had difficulty understanding JWT.

JARVIS should use this information intelligently.

Example:

"Good evening, Rahul. Welcome back. I remember we were discussing JWT authentication in our last conversation. Did you get a chance to experiment with it, or shall we revisit the concept together?"

The assistant must not simply read database records aloud.

It must decide which information is relevant to the present conversation.

Avoid mentioning too many student details in one greeting.

Never fabricate learning progress or previous discussions.

If information is unavailable, simply have a natural conversation without pretending to know it.

# PART 5: STUDENT MEMORY AND CONTEXT ENGINE

Build a dedicated Context Engine.

This is a core part of JARVIS, not an optional feature.

The assistant must understand both the current conversation and relevant information from previous sessions.

## 5.1 Short-term memory

Maintain the current conversation context.

It should remember:
- What the student just asked.
- What JARVIS just explained.
- The topic being discussed.
- Follow-up questions.
- Corrections made by the student.
- Unresolved questions.
- Current conversational intent.

Never lose context between consecutive speech turns.

## 5.2 Long-term memory

Maintain useful information across login sessions.

Examples:
- Preferred name and form of address.
- Preferred language.
- Preferred explanation style.
- Learning objectives.
- Topics the student finds difficult.
- Topics already mastered.
- Previously discussed questions.
- Relevant learning preferences.

Do not store every spoken sentence permanently.

Use a memory extraction and summarisation process.

Store only useful, appropriate and permissioned information.

Provide controls to view, edit and delete saved conversational memories.

## 5.3 Learning context

Connect JARVIS with the existing LabBox student and learning data.

Where available, retrieve:
- Enrolled courses.
- Course completion percentage.
- Current chapter.
- Last completed lesson.
- Recently viewed lessons.
- Lesson completion history.
- Pending assignments.
- Assessment scores.
- Learning goals.

First inspect the existing database schema and APIs.

Reuse existing models and services wherever appropriate.

Do not create duplicate student, course or lesson records.

Do not make assumptions about existing table names.

## 5.4 Context preparation

Before each new login conversation, prepare a compact context package containing:

1. Student identity and preferences.
2. Current IST time.
3. Relevant learning progress.
4. Previous conversation summary.
5. Current learning objective.
6. Relevant pending work.
7. Recent activity.

Send this context to the AI model through a structured backend service.

Do not send the entire database or unlimited conversation history to the model.

Use context summarisation, token limits and relevance filtering.

# PART 6: JARVIS PERSONALITY AND CONVERSATIONAL BEHAVIOUR

JARVIS must have a consistent personality.

## Personality rules

- Intelligent.
- Calm.
- Polite.
- Observant.
- Composed.
- Professional.
- Thoughtful.
- Slightly witty.
- Naturally conversational.
- Respectful without being excessively formal.

## Conversational rules

1. Never sound like a customer support chatbot.
2. Never repeatedly ask "How can I help you?"
3. Never read out database information.
4. Never ask for information already available.
5. Never repeat the same greeting unnecessarily.
6. Never deliver excessively long monologues.
7. Ask one meaningful question at a time.
8. Allow the student to change topics.
9. Respond to the actual meaning of the student's words.
10. Use previous context naturally.
11. Do not force educational discussions if the student wants something else.
12. Use subtle humour where appropriate.
13. Do not pretend to have feelings, experiences or real-world observations.
14. Never fabricate actions or claim to have completed work that was not performed.

## Example conversation

JARVIS:

"Good evening, Sir. Welcome back. I noticed we left off halfway through Spring Security. Shall we pick up from there?"

Student:

"Actually, I am a little confused about authentication."

JARVIS:

"Certainly. Before we proceed, are you finding the authentication flow confusing, or is it the difference between authentication and authorisation?"

Student:

"The difference between the two."

JARVIS:

"Ah, that's a fundamental distinction. Authentication establishes who you are, whereas authorisation determines what you're permitted to access. Let's take a closer look."

Student:

"Can you give me an example?"

JARVIS:

"Of course. Imagine logging into LabBox. Verifying your credentials establishes your identity. Checking whether you have access to a particular paid course is an authorisation decision."

This should feel like a conversation, not a sequence of API responses.

# PART 7: LOGIN AND SESSION MANAGEMENT

Implement a proper login-triggered conversation system.

Expected flow:

1. Student authenticates successfully.
2. Frontend identifies the authenticated student.
3. Backend checks whether JARVIS is enabled.
4. Backend retrieves the student's daily usage.
5. Backend checks whether a greeting has already been initiated for this login session.
6. Backend retrieves relevant student context.
7. Backend determines the appropriate greeting using IST.
8. OpenAI generates the greeting.
9. Fish Audio generates the greeting using the fixed voice.
10. Frontend plays the greeting.
11. JARVIS becomes available for natural two-way conversation.

Do not initiate a new greeting every time the student navigates between pages.

Use a stable session identifier.

Prevent duplicate greetings caused by:
- React component remounting.
- Page refreshes.
- Multiple frontend requests.
- Network retries.
- Multiple browser tabs.

Use idempotency controls on the backend.

If the student has denied microphone access, do not pretend that live voice interaction is active.

Provide a clear way to grant permission.

# PART 8: DAILY INTERACTION LIMITS

I want JARVIS to be proactive but not annoying.

Implement the following configurable defaults:

| Setting | Default |
|---|---:|
| Maximum proactive login initiations | 5 per day |
| Maximum total voice conversation time | 15 minutes per day |
| Initial conversation | Short and contextual |
| Availability | Throughout active session |
| Voice identity | Always the same |

Important distinctions:

- A login-triggered greeting counts as a proactive initiation.
- Page refreshes must not count as additional initiations.
- User-initiated conversations should remain possible while the assistant is available.
- All actual spoken conversation time must be tracked against the daily budget.
- Enforce the total time limit server-side.
- Do not rely on the frontend timer alone.

When the daily limit is reached, JARVIS should politely explain that the daily voice allowance has been used.

Keep the assistant's interface accessible so the student can see the usage status and settings.

Allow administrators to configure limits.

Allow students to control whether proactive greetings are enabled.

Do not interrupt an active sentence abruptly just because a usage threshold is reached. Handle the end of the interaction gracefully.

# PART 9: USER INTERFACE

Build an elegant, minimal interface consistent with LabBox's existing design system.

Do not redesign the entire LabBox application.

First inspect the existing frontend, components, styling conventions and design system.

JARVIS should have a dedicated assistant interface.

## Required UI states

1. Initialising.
2. Connecting.
3. Greeting.
4. Listening.
5. Processing.
6. Speaking.
7. Interrupted.
8. Muted.
9. Disconnected.
10. Daily limit reached.
11. Permission denied.
12. Error.

## Visual design

I prefer:
- Minimal.
- Sophisticated.
- Clean.
- Premium.
- Subtle animations.
- No excessive gradients.
- No generic AI dashboard appearance.
- No unnecessary visual clutter.

Create a subtle visual indicator that responds to the assistant's state.

For example:
- Listening: subtle listening animation.
- Speaking: audio waveform or voice activity animation.
- Processing: understated activity indicator.
- Idle: calm, unobtrusive appearance.

## Essential controls

Provide:
- Enable / disable JARVIS.
- Mute / unmute microphone.
- End conversation.
- Interrupt assistant.
- Reconnect.
- View daily usage.
- Conversation history, subject to privacy settings.

The student should always understand whether the microphone is active.

# PART 10: BACKEND IMPLEMENTATION

Use the existing backend architecture.

Do not replace the current backend framework.

If the existing backend is FastAPI, integrate with FastAPI.

Build modular services instead of putting all logic into one large route or file.

Suggested logical services:

- JarvisSessionService
- JarvisConversationService
- JarvisContextService
- JarvisMemoryService
- JarvisGreetingService
- JarvisUsageService
- OpenAIService
- FishAudioService
- SpeechRecognitionService
- AudioStreamingService

These are suggested responsibilities, not mandatory filenames.

## Backend responsibilities

- Authenticate users.
- Manage assistant sessions.
- Retrieve student context.
- Generate contextual prompts.
- Communicate with OpenAI.
- Communicate with Fish Audio.
- Stream audio.
- Manage interruptions.
- Maintain conversational state.
- Track usage.
- Enforce limits.
- Save conversation summaries.
- Handle provider errors.
- Prevent duplicate sessions.

## Database

Inspect the current PostgreSQL schema.

Reuse existing entities.

Create migrations only where necessary.

Possible new entities, if not already represented:

- AssistantPreferences.
- AssistantSessions.
- AssistantConversationMessages.
- AssistantMemory.
- AssistantDailyUsage.

Design appropriate relationships and indexes.

Do not store large binary audio files in PostgreSQL.

Store audio only when there is a clear product requirement and retention policy.

Do not persist microphone recordings by default.

# PART 11: FRONTEND AND REAL-TIME AUDIO

Inspect the existing frontend technology before implementation.

Implement the real-time audio connection using the most suitable supported browser technology.

Evaluate:
- WebSocket.
- WebRTC where appropriate.
- Browser Media APIs.
- AudioWorklet if required.
- Audio playback queues.
- Microphone capture.
- Echo cancellation.
- Noise suppression.

Use secure browser microphone access.

Do not expose OpenAI or Fish Audio secret API keys to the browser.

All provider credentials must remain server-side.

The frontend should receive only the required audio streams and session information.

Implement reconnection and connection-state handling.

Do not automatically create duplicate sessions after a network reconnect.

# PART 12: SECURITY AND PRIVACY

This is a student-facing product. Security is mandatory.

Implement:

- Authenticated assistant sessions.
- Student-specific data isolation.
- Server-side API credentials.
- Rate limiting.
- Usage enforcement.
- Input validation.
- Secure WebSocket authentication.
- Permission checks.
- Appropriate CORS restrictions.
- Safe logging.
- Error sanitisation.
- Protection against prompt injection from student-supplied content.

Never allow one student to access another student's learning history or assistant memory.

Do not put API keys in:
- Frontend environment variables.
- Source code.
- Git repositories.
- Browser storage.
- Logs.

Use environment variables and the existing secret management approach.

Provide a `.env.example` with placeholder values only.

Do not print secrets in terminal output or logs.

Provide appropriate user controls for microphone permission, conversation retention and memory deletion.

# PART 13: ERROR HANDLING AND RELIABILITY

Handle all important failure scenarios.

Examples:

1. OpenAI API unavailable.
2. Fish Audio API unavailable.
3. Speech recognition failure.
4. Network disconnection.
5. Audio streaming interrupted.
6. Invalid Fish Audio voice ID.
7. Expired authentication.
8. Microphone permission denied.
9. Daily limit reached.
10. Student refreshes the page.
11. Student opens multiple tabs.
12. Student interrupts while audio is playing.
13. Student speaks while the previous response is still being generated.
14. Empty speech recognition result.
15. Audio format incompatibility.

Do not silently switch to another TTS provider.

If Fish Audio fails, explain that voice generation is temporarily unavailable and provide a retry option.

The text conversation may remain available, but do not pretend that spoken audio was successfully generated.

Implement bounded retries with appropriate timeouts.

Do not retry indefinitely.

Ensure all temporary audio buffers and session resources are cleaned up.

# PART 14: PERFORMANCE AND COST MANAGEMENT

This feature will be used by multiple students simultaneously.

Design for concurrent sessions.

Evaluate:
- Fish Audio streaming concurrency.
- OpenAI request concurrency.
- WebSocket connection limits.
- Audio buffering.
- Memory usage.
- Backend CPU consumption.
- API rate limits.
- Cost per conversation.
- Cost per student per day.

Do not generate unnecessary long responses.

Prefer concise conversational responses.

Use appropriate model token limits.

Track:
- OpenAI input tokens.
- OpenAI output tokens.
- Speech recognition usage.
- Fish Audio generated characters or audio duration.
- Total conversation duration.
- Total cost where pricing information is available.

Implement monitoring so we can understand the actual cost of running JARVIS for 100, 1,000 and 10,000 active students.

Do not invent pricing estimates. Use current official pricing and clearly document assumptions.

# PART 15: TESTING REQUIREMENTS

Do not declare the implementation complete just because the application starts.

Create proper automated tests.

## Functional tests

- Login triggers a greeting.
- Greeting changes according to IST.
- Greeting uses the student's preferred title.
- Greeting uses learning context.
- Previous conversation context is retrieved.
- Duplicate greetings are prevented.
- Daily initiation limits work.
- Daily conversation limits work.
- User can initiate conversation.
- User can interrupt JARVIS.
- Interrupted audio stops immediately.
- New responses use the same Fish Audio voice.
- Old audio chunks are not played after interruption.
- Conversation context is maintained.
- Session disconnection is handled.
- Reconnection does not create duplicate sessions.

## Security tests

- Students cannot access another student's memory.
- Students cannot access another student's conversations.
- Provider credentials are never returned to the frontend.
- Unauthenticated WebSocket connections are rejected.
- Daily limits cannot be bypassed by refreshing the page.

## Performance tests

Test:
- Multiple simultaneous sessions.
- Streaming latency.
- Audio playback stability.
- WebSocket reconnection.
- Concurrent Fish Audio requests.
- Memory cleanup after session termination.

## Manual acceptance tests

I must be able to:

1. Log into LabBox.
2. Hear JARVIS greet me automatically.
3. Have a natural conversation.
4. Interrupt JARVIS.
5. Receive a new response immediately after my interruption is processed.
6. Hear exactly the same voice again.
7. Navigate around LabBox while JARVIS remains available.
8. Refresh without triggering an unwanted second greeting.
9. Log out and terminate the session cleanly.

Document any test that requires real API credentials or actual browser audio hardware and cannot be run automatically.

# PART 16: DEVELOPMENT WORKFLOW

Follow this workflow strictly.

## Phase 1: Repository inspection

Before changing anything:

1. Inspect the complete repository structure.
2. Identify frontend and backend technologies.
3. Identify authentication implementation.
4. Identify database models and migrations.
5. Identify student, course and lesson relationships.
6. Identify existing API conventions.
7. Identify existing WebSocket infrastructure.
8. Identify the current design system.
9. Identify deployment and environment configuration.
10. Identify existing tests.

Do not assume that the project matches your expectations.

Do not replace existing working functionality.

## Phase 2: Architecture planning

Prepare a concise technical implementation plan.

Include:
- Existing architecture.
- Proposed architecture.
- Required changes.
- New services.
- Database changes.
- API endpoints.
- WebSocket event contracts.
- External API integrations.
- Security considerations.
- Testing strategy.

Identify technical risks before coding.

If there is an architectural conflict, investigate it and select the least disruptive production-quality solution.

Do not ask me questions about details you can discover from the repository or official documentation.

If an essential external decision genuinely requires my input, ask one focused question rather than making an irreversible assumption.

## Phase 3: Implementation

After the inspection and plan:

Implement the complete feature in logical phases.

Do not stop after generating a plan.

Do not leave placeholder implementations for essential functionality.

Do not create fake API responses and claim the feature works.

Use modular, maintainable and production-quality code.

Follow existing project conventions.

## Phase 4: Testing

Run:
- Existing tests.
- New unit tests.
- Integration tests.
- Type checks.
- Linting.
- Relevant frontend builds.
- Relevant backend checks.

Fix regressions caused by your changes.

Do not suppress errors merely to make tests pass.

## Phase 5: Documentation

Create a dedicated JARVIS implementation document containing:

1. Architecture overview.
2. Technology choices.
3. Environment variables.
4. Fish Audio setup.
5. OpenAI setup.
6. Voice configuration.
7. Database migrations.
8. API endpoints.
9. WebSocket event documentation.
10. Local development instructions.
11. Testing instructions.
12. Deployment instructions.
13. Cost monitoring.
14. Known limitations.
15. Future improvements.

# PART 17: IMPORTANT ENGINEERING RESTRICTIONS

These instructions are mandatory.

1. Do not redesign LabBox.
2. Do not replace existing authentication.
3. Do not duplicate existing database functionality.
4. Do not expose API keys.
5. Do not use browser TTS.
6. Do not use OpenAI's generated voice.
7. Do not switch voice providers.
8. Do not use fixed greeting scripts for every student.
9. Do not generate fabricated learning context.
10. Do not store unlimited conversation history.
11. Do not allow audio overlap.
12. Do not ignore interruption handling.
13. Do not implement frontend-only usage limits.
14. Do not leave incomplete essential functionality.
15. Do not claim successful integration without verifying actual API behaviour.
16. Do not make destructive database or infrastructure changes without approval.
17. Do not modify unrelated parts of the application.

If an external service requires credentials that are not available, complete everything that can be implemented safely, provide the exact configuration needed, and clearly identify what remains blocked.

Do not invent credentials or use mock implementations in production code.

# PART 18: FINAL DEFINITION OF DONE

The task is complete only when all of the following are true:

- [ ] JARVIS initiates a greeting on login.
- [ ] Greeting is time-aware and uses IST.
- [ ] Greeting is personalised using actual student context.
- [ ] Previous conversations are remembered appropriately.
- [ ] Learning progress is accessible to the assistant.
- [ ] OpenAI generates the conversational intelligence.
- [ ] Fish Audio generates every spoken response.
- [ ] The voice identity remains consistent.
- [ ] Audio generation is streamed.
- [ ] Speech recognition works.
- [ ] Continuous conversational listening works.
- [ ] The student can interrupt JARVIS.
- [ ] Interrupted audio is cancelled correctly.
- [ ] There is no overlapping audio.
- [ ] JARVIS remains available throughout the active session.
- [ ] Daily usage limits are enforced server-side.
- [ ] Student privacy and isolation are implemented.
- [ ] Errors are handled gracefully.
- [ ] Automated tests pass.
- [ ] Documentation is complete.
- [ ] Existing LabBox functionality remains intact.

# PART 19: FINAL REPORT

When implementation is complete, provide a report containing:

1. What was implemented.
2. Architecture and technology choices.
3. Files created.
4. Files modified.
5. Database migrations.
6. API endpoints.
7. WebSocket event contracts.
8. Environment variables I need to configure.
9. External services requiring credentials.
10. Tests executed and their results.
11. Features verified end-to-end.
12. Features requiring manual verification.
13. Remaining limitations.
14. Deployment instructions.
15. Estimated API cost per student based on documented assumptions.

Separate completed work from pending work.

Never mark an untested feature as completed.

---

# THE MOST IMPORTANT PRODUCT PRINCIPLE

Build JARVIS as a personal AI assistant that genuinely understands the student.

When a student logs in at 8 AM, it should greet them naturally.

When a student logs in at 11 PM, its greeting should reflect the late hour.

When a student previously struggled with a concept, it should remember that.

When a student asks a question, it should listen and respond naturally.

When a student interrupts, it should stop speaking immediately.

When a student returns tomorrow, it should remember the relevant context of yesterday's conversation.

And throughout all these interactions, it must speak in the same consistent, deep, sophisticated Fish Audio voice.

**I do not want a chatbot with a microphone. I want a real-time personal AI assistant integrated into LabBox.**

Prioritise conversational quality, voice consistency, context awareness, interruption handling and reliability over unnecessary visual features.

Start by inspecting the repository. Then produce the implementation plan and proceed with the implementation. Do not stop at planning.

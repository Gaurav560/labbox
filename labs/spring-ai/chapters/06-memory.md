:::step{type=story title="What was my name again?"}
Ria, nine years old, is talking to the lobby screen. "Hi! My name is Ria and I am nine." Atlas greets her warmly.
Then she asks, "What would you show someone my age first?", and Atlas has no idea how old she is. It has forgotten
her completely, between one sentence and the next.

That is not a bug in Atlas: it is how every language model works. **A model remembers nothing between calls.** Each
request is read from scratch. What feels like memory in ChatGPT is the application sending the earlier messages again,
every time. This chapter gives Atlas that memory, keeps each visitor's conversation separate, and stops long
conversations from growing without limit.

People have always kept memory outside their heads. In 1817 an eleven-year-old called Samuel Parris began a journal
"wherein I intend to record every thing material that happens near me ... that by looking on this I may remember
them". A session is Atlas's journal: one per visitor, read again before every answer.

:::photo{src="/lesson-images/spring-ai/diary.webp" alt="The first page of a handwritten journal from 1817, in brown ink, headed Journal B. First Volume, by Samuel B. Parris, aged 11" credit="Samuel Bartlett Parris" license="Public domain" source="https://commons.wikimedia.org/wiki/File:The_first_page_of_Samuel_Bartlett_Parris’s_1817_diary_(Volume_I).jpg"}
The first page of Samuel Parris's journal, 1817.
:::

:::mission
Give every visitor their own conversation with Atlas, and keep only its most recent messages.
:::
:::

:::step{type=concept title="Memory is just the history, sent again"}
To hold a conversation, the application keeps the messages so far and sends them with every new question:

| Request | Messages sent |
|---|---|
| first | system, user "My name is Ria and I am 9." |
| second | system, user "My name is Ria and I am 9.", assistant "Hi Ria! ...", user "What would you show someone my age?" |
| third | all of that, plus the second answer, plus the new question |

The model reads the whole history each time, so it "remembers". Three things follow:

1. **Someone has to store the history.** In Spring AI 2.1 that is **session memory**: each conversation is a
   **session**, kept as a log of **events** (every message, in order).
2. **Each visitor needs their own session**, found by a **session id**.
3. **The history grows**, and every token of it is sent and paid for again with every question (chapter 3). So a
   session is **compacted**: once it gets long, only the recent part stays in the **view** the model sees, while the
   full log is kept.

:::diagram{name="ai-memory"}
What the tenth question of a conversation carries when Atlas keeps only the last four turns in view.
:::

A **turn** is one question and everything up to the next question: the answer, and any tool calls in between. Turns
are the unit sessions count and keep, so a window never cuts an answer away from its question.

**Check yourself:** a conversation has ten long exchanges. Does the eleventh question cost the same as the first?
(No: it carries the whole history as input tokens, so it costs much more. That is why sessions are compacted.)
:::

:::step{type=example title="Worked example: the session service and the session advisors" file="06-memory/src/main/java/com/atlas/SessionConfig.java" line="13"}
Two pieces work together. Both are libraries of their own, `spring-ai-session` and `spring-ai-session-advisor`; this
chapter's `pom.xml` has them beside the model starter.

**The `SessionService`** stores sessions. Atlas keeps them in memory, configured in `SessionConfig.java`:

```java
@Bean
SessionService sessionService() {
    return DefaultSessionService.builder()
            .sessionRepository(InMemorySessionRepository.builder().build())
            .build();
}
```

**The session advisors** connect it to the `ChatClient`. An **advisor** is a piece of code that runs around every call:
it can change the request before it is sent and look at the answer afterwards. `SessionAdvisors` builds two of them:
one loads the visitor's session into the prompt and stores the new question and answer; the other creates the session
on first use and compacts it when it grows.

Here is how a helper for the museum's own staff would use them, with one conversation for each desk:

```java
ChatClient deskHelper = builder
        .defaultAdvisors(SessionAdvisors.builder(sessions).build())     // every call has memory
        .build();

String answer = deskHelper.prompt()
        .user("What did I ask you before lunch?")
        .advisors(SessionAdvisors.session("desk-3"))                     // whose session
        .call()
        .content();
```

1. `defaultAdvisors(...)` stands on the builder and adds the session advisors to every call this `ChatClient` makes.
   `sessions` is the `SessionService` from above.
2. `SessionAdvisors.session("desk-3")` names the session for this one call. The id is any text that you choose. It is
   **required**: a call without it throws an error, on purpose. We tried: `IllegalStateException: No session ID found in
   advisor context.` A shared default session would silently mix the conversations of all desks together.
3. `sessions.delete("desk-3")` forgets a session completely.

Advisors are Spring AI's main extension point: logging, guardrails and retrieval (chapters 9, 14 and 17) are advisors too.

Spring AI 1.x and 2.0 did this with `MessageChatMemoryAdvisor` and `ChatMemory`; you will still see them in older
code and tutorials. Since 2.1 they are deprecated in favour of sessions, which keep the full log and never split a turn,
and Spring AI 3.0 will remove them.
:::

:::step{type=task task=session_memory title="Your turn: one session per visitor" file="06-memory/src/main/java/com/atlas/ChatController.java" line="39"}
In `06-memory`, give Atlas memory. Two places in `ChatController` need a change:

- **The constructor.** Every call of this `ChatClient` gets the session advisors, built on the session service that the
  constructor receives (`sessions`).
- **The method `chat(...)`.** Every call runs in the session of the visitor who asks. The visitor's id arrives in the
  parameter `visitor`, and it is the name of the session too: the method `forget` below deletes the session under this name
  when the visitor leaves.

The staff helper above has both parts. Replace its fixed desk by the visitor.

The usual slips:

- Only the first of the two changes: every call then fails. The visitor sees a status 500, and the reason, the "No session
  ID found" line above, stands in Terminal 1.
- `"visitor"` in quotes: that is one fixed name. All visitors share it, and Sam would see Ria's name.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/06-memory && mvn -q -o spring-boot:run
```

Then let Ria say two things, and Sam one, in Terminal 2:

```bash run
curl -sS -G localhost:8080/chat --data-urlencode visitor=ria --data-urlencode "q=Hi! My name is Ria and I am 9."; echo
curl -sS -G localhost:8080/chat --data-urlencode visitor=ria --data-urlencode "q=What is my name, and what would you show someone my age first?"; echo
curl -sS -G localhost:8080/chat --data-urlencode visitor=sam --data-urlencode "q=What is my name?"; echo
```

Press **Check**.
:::

:::step{type=try title="Ria and Sam"}
Our three answers with session memory:

```text
Hi, Ria! I’m Atlas, your friendly guide at the Deccan Science Museum in Pune. What science topic or museum exhibit would you like to explore?
Your name is Ria. I don’t know the museum’s exhibits, but I can start with a fun science topic like space or dinosaurs!
I don’t know your name. I’m the Deccan Science Museum’s guide, so I can help with the museum and science questions.
```

Atlas knew Ria's name in her second question, because her first one travelled with it. Sam's session is empty. (And Atlas
is honest about the exhibits: this chapter's app has no list of them. Chapter 14 gives it the real cards.)

When Ria leaves the screen, `DELETE /chat/ria` deletes her session. Try it, and ask again:

```bash run
curl -sS -X DELETE localhost:8080/chat/ria -o /dev/null -w "%{http_code}\n"
curl -sS -G localhost:8080/chat --data-urlencode visitor=ria --data-urlencode "q=Do you remember my name?"; echo
```

(`-X DELETE` sends a DELETE request instead of a GET, and `-w "%{http_code}\n"` prints the status code.) We got:

```text
200
I don’t know your name yet. I’m the Deccan Science Museum’s guide, and I’m happy to help with the museum or science questions.
```

Forgotten, as it should be: a public screen must not show the next visitor what the last one said.
:::

:::step{type=concept title="Compaction: keeping long sessions short"}
A visitor who chats for half an hour builds a long session, and every question then carries all of it. **Compaction**
keeps the view the model sees short. You give the session advisors two things:

- a **trigger**: when to compact. A `TurnCountTrigger` fires when the view holds **more than** a number of turns; a
  `TokenCountTrigger` fires on an estimated number of tokens.
- a **strategy**: what to keep. A `WindowCompactionStrategy` keeps the last turns in the view and lets the older ones go; a
  summarising strategy replaces the older turns with a short summary written by the model.

The museum's staff talk longer than visitors do. Their helper cuts a conversation when it has more than 20 turns, and keeps
the last 10:

```java
SessionAdvisors.builder(sessions)
        .compaction(new TurnCountTrigger(20), WindowCompactionStrategy.builder().lastTurns(10).build())
        .build()
```

The advisor looks at the trigger after every answer, before it hands the answer on. Cutting a window is a matter of
milliseconds. A summary is one more model call, and the visitor who set it off waits for that call too. (The "Go deeper"
step shows how to move it into the background.)

Compaction never deletes anything: the older events stay in the session's log (for audits, or for search with Spring
AI's recall tool); they just leave the view that is sent to the model.
:::

:::step{type=predict title="Guess first"}
:::question
With a trigger of 8 turns and a window of the last 4, a visitor has asked nine questions. They ask a tenth. What goes
to the model, besides the system prompt?
:::
- [ ] All nine earlier questions with their answers, and the new one
- [ ] Only the new question: the rest stays in the session's log
- [x] Questions 6 to 9 with their answers, and the new question
:::explain
After the ninth turn the view held more than 8 turns, so the session was compacted to its last 4. The tenth request
carries those 4 turns and the new question. Then the view grows again, up to 8 turns, and is cut again. So a request never
carries more than 8 earlier turns, however long the conversation runs.
:::
:::

:::step{type=task task=memory_window title="Your turn: compact long sessions" file="06-memory/src/main/java/com/atlas/ChatController.java" line="32"}
Visitors ask short things and leave. Give the session advisors a compaction for them: once a session holds **more than 8
turns**, keep only its **last 4** in the view.

It belongs to the `SessionAdvisors` builder that already stands in the constructor, like the one for the staff above, with
the museum's numbers for visitors. (A second `defaultAdvisors` line would keep and send every message twice.)

The usual slip: swapping the two numbers. A trigger of 4 with a window of 8 keeps 8 turns in the view instead of 4, twice
the tokens. Check holds a ten-question conversation and counts what the ninth and the tenth request carry.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/06-memory && mvn -q -o spring-boot:run
```

Hold ten questions yourself in Terminal 2, and look at the `in` column of the last ten calls:

```bash run
for i in $(seq 10); do curl -sS -G localhost:8080/chat --data-urlencode visitor=long --data-urlencode "q=Question $i: name one planet, in two words."; echo; done
lab requests
```

Press **Check**.
:::

:::step{type=try title="The conversation that stops growing"}
`lab requests` lists your last calls. Our ten questions (three of the columns are left out here):

```text
time (UTC)           model              in    out
2026-12-23 22:09:24  ai-chat           105      8
2026-12-23 22:09:25  ai-chat           132      5
2026-12-23 22:09:26  ai-chat           156      5
2026-12-23 22:09:27  ai-chat           180      5
2026-12-23 22:09:28  ai-chat           204      5
2026-12-23 22:09:30  ai-chat           228      5
2026-12-23 22:09:31  ai-chat           252      5
2026-12-23 22:09:32  ai-chat           276      6
2026-12-23 22:09:34  ai-chat           301      5
2026-12-23 22:09:35  ai-chat           202      5
```

Every question carried about 24 tokens more than the one before, although all of them are equally long: that is the history.
After the ninth answer the view held more than 8 turns, and the tenth request dropped from 301 tokens to 202. `lab requests
--last` shows that request in full: the system message, questions 6 to 9 with their answers, and question 10. Nothing else.
:::

:::step{type=concept title="Where sessions live"}
`InMemorySessionRepository` keeps sessions in the application's own memory, which suits tests and demos: a restart
forgets every conversation, and two copies of the app behind a load balancer do not
share them. For production there is a JDBC repository:

| Repository | Keeps sessions | Use when |
|---|---|---|
| in memory | in this app's RAM, until restart | one server, demos, tests |
| JDBC (`spring-ai-starter-model-session-jdbc`) | in PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, H2 or HSQLDB | several servers, history that must survive restarts |

With the JDBC starter on the class path, Spring Boot creates the `SessionService` for you on the application's
database. The bean in `SessionConfig` goes, and the rest of your code stays the same.

There is no database in your lab machine, so this part is for a project on your own computer. Besides the starter you need the
driver of your database. For PostgreSQL:

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
<dependency>
  <groupId>org.postgresql</groupId>
  <artifactId>postgresql</artifactId>
  <scope>runtime</scope>
</dependency>
```

The starter reads the usual `spring.datasource.*` settings. It creates its tables by itself only in an embedded database such as
H2. For PostgreSQL or MySQL add one line to `application.properties`, or run the script that lies in the library
(`schema-postgresql.sql` and its sisters) with your migration tool:

```properties
spring.ai.session.repository.jdbc.initialize-schema=always
```

We tried it with this chapter's app, PostgreSQL 19 and a small model on our own computer. Ria introduced herself. Then we
stopped the app, started it again, and she asked for her name. This time it was still there. The conversation is now a table
that any SQL tool can read:

```text
 session_id | message_type |                   text
------------+--------------+------------------------------------------
 ria        | USER         | Hi, I am Ria, and I love dinosaurs.
 ria        | ASSISTANT    | Hi Ria! I'm glad you love dinosaurs. The
 ria        | USER         | What is my name, and what do I love?
```

**Privacy.** Conversations can contain names, ages, worries. A session expires, by default after 60 days, but expired does
not mean deleted: nothing removes old sessions by itself. Your app has to call
`sessions.deleteExpiredSessions(Instant.now())`, for example every night from a scheduled job. Better still, delete a session
as soon as its visitor is gone, as Atlas does. And never log conversations carelessly (chapter 18).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You add the session advisors but forget `SessionAdvisors.session(visitor)` on the call. What happens?
:::
- [ ] Every visitor shares one conversation, and sees what the others said
- [x] The call fails with an error, because a session id is required
- [ ] Atlas answers, and forgets every question as soon as it is answered
:::explain
Spring AI 2.1 refuses to guess, because a shared default session would be a privacy bug: one visitor reading another's
conversation. The error points you to the missing id.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the model "remember" Ria's name in her second question?
:::
- [x] The app sent her first question and its answer along with the second
- [ ] The model stored her name after the first call and looked it up again
- [ ] OpenAI keeps a profile of every person who talks to one of its models
:::explain
The model itself is stateless. Your application keeps the history and sends it back; the model reads it like any other
part of the prompt.
:::
:::

:::step{type=deep-dive title="Go deeper: summaries, token windows and long memory"}
**Summarise instead of dropping.** A window forgets. We told Atlas "My name is Ria and I am 9." and "I like space.", asked
seven questions about science, and then "What is my name, and how old am I?" The answer: "I don’t know your name or age."
A **summariser** asks the model to sum up the turns that leave the view, and puts the summary in front of the last turns:

```java
.compaction(new TurnCountTrigger(8), WindowCompactionStrategy.builder()
        .lastTurns(4)
        .summarizer(ChatModelSummarizer.builder(chatModel).build())   // the ChatModel comes through the constructor
        .build())
```

Know two things before you use it:

- **Somebody waits.** Our answers took about 1.4 seconds. The ninth, which set off the summary, took 2.7 to 3. With
  `.asyncCompaction(true)` on the `SessionAdvisors` builder the summary is written after the answer has gone out, and the
  ninth took 1.4 seconds like the others. The price: the summary was not ready for the tenth question, which still carried
  the whole conversation.
- **A summary is a weak memory for facts.** Ours all said that Ria is 9 and likes space. Yet asked for her name, Atlas gave
  it in only three of six conversations. What must not be lost, a name or an allergy, belongs in a field of your own, and
  your code writes it into the system prompt. With the line "The visitor is called Ria and is 9 years old." there, the
  answer was right 10 times out of 10.

**Count tokens, not turns.** Ten one-word turns and ten long ones cost very different amounts. A
`TokenCountTrigger.builder().threshold(4000).build()` and a window with `tokenBudget(4000)` keep the view within a token
budget instead.

**Memory across sessions.** Some assistants remember facts about a person for weeks ("you visited the dinosaur gallery
last month"). That is usually stored as separate facts, retrieved when relevant (the technique of chapter 14), with
the user's clear consent.

**Stateless servers.** Keeping conversations in a shared store means any server can answer any request: the
application itself stays stateless, which is what makes it easy to run many copies of it.
:::

:::step{type=recap}
You can now:

- explain why a model remembers nothing, and how memory works: the history, sent again with every request;
- add session memory with a `SessionService` and `SessionAdvisors`, one session per visitor;
- compact long sessions with a trigger and a window, and delete a session when its visitor leaves;
- choose where sessions live: in memory for demos, JDBC for production.

Next, chapter 7: tools, so Atlas can look up real opening hours and show times instead of saying "I do not know".

:::photo{src="/lesson-images/spring-ai/springai-06-notes.webp" alt="Sketchnote, Conversations that remember (sessions and compaction): The model remembers nothing. The app keeps each visitor's session and sends the recent part again with every question. The flow: Visitor's question, Session advisor adds the history, Model, Answer saved to the session. What we found: every call needs a session id, or it fails; the 10th request sent only turns 6 to 9; old turns stay in the log, out of the view; delete a session when the visitor leaves." ai="true"}
One page of notes for this chapter.
:::
:::

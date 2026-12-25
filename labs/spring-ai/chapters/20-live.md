:::step{type=story title="Opening day"}
Tomorrow Atlas goes on the screen in the museum's lobby. Every piece is built: it talks like a guide (chapters 1 to
5), remembers each visitor (6), looks up real hours and show times (7), answers from the museum's own cards and names
them (11 to 14), and is tested, guarded and measured (16 to 18). But each piece lives in its own chapter project. Today
they become one app.

Bengaluru's Visvesvaraya Industrial and Technological Museum, opened in 1962, has the same mix of old and new: steam
engines in the garden, and the newest technology to try inside.

:::photo{src="/lesson-images/spring-ai/vitm.webp" alt="The entrance of the Visvesvaraya Industrial and Technological Museum in Bengaluru, a white building with its name in Kannada and English, a large screen above the door, and visitors on the steps" credit="Gpkp" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Visvesvaraya_Industrial_and_Technological_Museum_(2025)_02.jpg"}
The Visvesvaraya Industrial and Technological Museum, Bengaluru.
:::

:::mission
Assemble the whole of Atlas into one `ChatClient`, put it behind the lobby screen's chat API, and open the screen. Then
talk to it like a visitor, find the answer that goes wrong, and repair it in a way of your own.
:::
:::

:::step{type=concept title="One ChatClient, every piece"}
Everything you built plugs into the `ChatClient` builder: the system prompt, the tools, and the advisors, which bring the memory, the cards and
the two guards.

**Who runs when?** You may list the advisors in any order. Spring AI sorts them by their order number (chapter 9), and the lowest number
runs first. Here is the way of one message through Atlas, with the numbers of Spring AI 2.1:

| Order number | Piece | What it does with the message |
|---|---|---|
| `Ordered.HIGHEST_PRECEDENCE`, the lowest number there is (about minus two billion) | the two guards | refuse it, or let it pass |
| 200 higher | first session advisor | opens the visitor's session, and shortens it when it has grown too long |
| 300 higher | the tool loop | repeats everything below, until the model asks for no more tools |
| 1,000 higher | second session advisor | saves the message in the session, and puts the earlier turns in front of it |
| 0 | retrieval | searches the cards, and adds the closest chunks |
| | the model | answers, or asks for a tool |

So a guard with the order 0 would run **after** the session. Then the session has already saved what the guard is about to refuse. Keep this in
mind for your first task.

The `20-live` project already has every class: the cards and the ETL, the session service, `MuseumTools`, `QuestionLimitAdvisor`. What is
missing is the wiring. (Photos, bookings, streaming and the metrics stay in their own projects.)

:::diagram{name="ai-atlas-live"}
One message on its way through every piece.
:::
:::

:::step{type=example title="Worked example: defaults on the builder"}
Here is another guide of the same museum: a quiz corner, which asks children easy questions. It has a tool, a log and a memory:

```java
@Bean
ChatClient quiz(ChatClient.Builder builder, QuizTools quizTools, SessionService sessions) {
    return builder
            .defaultSystem("You ask visitors easy science questions, one at a time.")
            .defaultTools(quizTools)
            .defaultAdvisors(new SimpleLoggerAdvisor())
            .defaultAdvisors(SessionAdvisors.builder(sessions).build())
            .build();
}
```

1. In chapter 7 you gave the tools to one call, with `.tools(...)`. `defaultTools(...)` on the builder gives them to **every** call.
2. `defaultAdvisors(...)` has two forms. The first takes single advisors, with commas between them.
3. The second takes a ready-made **list**, such as `SessionAdvisors...build()` returns: two advisors share the work of the session.
4. Each call adds to the calls before it. Nothing is replaced.

The two forms do not mix. Give the list a call of its own, as here, or the compiler stops with
`List<...Advisor> cannot be converted to ...Advisor`.
:::

:::step{type=task task=assemble_atlas title="Your turn: assemble Atlas" file="20-live/src/main/java/com/atlas/AtlasConfig.java" line="36"}
In `20-live`, finish the `ChatClient` bean in `AtlasConfig`. Apart from `defaultTools`, you have written every line of it before. Open the
old file beside the new one whenever you need it:

| What Atlas must do | Where you built it |
|---|---|
| offer the museum's tools on every call | the example above |
| answer from the cards: the 3 closest chunks, each with a similarity of at least 0.35 | `14-rag`, `AskController` |
| remember each visitor; as soon as there are more than 8 turns, keep the last 4 | `06-memory`, `ChatController` |
| refuse a question of more than 300 characters | `17-guardrails`, `AskController` |
| refuse a message with one of the `PRIVATE_WORDS`, and answer with `PRIVACY_REPLY` | `17-guardrails`, `AskController` |

One line needs a change. In chapter 17 the privacy guard had the order 0, and there was no session. Here a refused message must never reach
the session. The table in the step before last tells you which order the guard needs.

The usual slips:

- The guard stays at the order 0. Everything looks right, until the same visitor asks a second question.
- A search without a threshold. Then every question takes three chunks along, also "Do you have a robot?".
- The list of session advisors among the single advisors. That does not compile.

Press **Check**. It talks to a stand-in for the model, so it costs no tokens: a question that needs a tool, ten questions of one visitor, every
kind of private words and the question after them, and a question that is one character too long.
:::

:::step{type=task task=live_chat title="Your turn: the lobby screen's API" file="20-live/src/main/java/com/atlas/LiveController.java" line="36"}
`POST /chat` in `LiveController` already answers, in the session of the visitor who asks. But its list of sources is always empty. Return the
files of the cards too, as in chapter 14. (Do `assemble_atlas` first: before that, Atlas finds no cards, and there is no file to return.)

| Message | `answer` | `sources` |
|---|---|---|
| "How long is the wire of the Foucault pendulum?" | the model's answer | `["foucault-pendulum.md"]` |
| a question that takes two chunks of the same card along | the model's answer | the name of the card, once |
| "Do you have a robot?" (no card is close enough) | the model's answer | `[]` |
| "my phone number is 98220 12345" | the guard's sentence | `[]` |

The last line is new. A guard answers before anything is searched. So there is no list of documents in the context at all, not even an empty
one, and `get(...)` returns `null`.

The usual slips:

- Nothing is done about that `null`. The visitor with the phone number then gets an error, status 500, in place of the kind reminder.
- The same file stands in the list twice.
- Two calls, one for the text and one for the documents. You pay twice, and the session saves the message twice. One response holds both.

Press **Check**.
:::

:::step{type=try title="Open the doors"}
Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/20-live && mvn -q -o spring-boot:run
```

Wait for this line. It says that the cards are in the vector store:

```text
ETL: 12 cards, 14 documents, 23 chunks in the vector store.
```

If the app stops with a long error instead, the line below `Application run failed` has the reason. The app embeds its cards at the start.
`401` means that the gateway did not accept the key, and `429` that you sent too many requests in one minute or have no tokens left for today.

Now open the lobby screen in the **Preview** tab, and ask Atlas something. The page (`20-live/src/main/resources/static/index.html`) keeps
three promises to visitors:

- **It says what it is.** The header tells everyone that Atlas is an AI and can make mistakes.
- **It forgets.** The button **New visitor** sends `DELETE /chat/{visitor}`, so the app deletes the conversation, and the page goes on with a new
  visitor id. After two minutes without a question it does the same by itself.
- **It stays polite when something breaks.** The visitor then reads "Sorry, I cannot answer right now." and not an error code.

Try the button: tell Atlas your name, press **New visitor**, and ask "What is my name?".
:::

:::step{type=predict title="Guess first"}
:::question
Kabir types "my phone number is 98220 12345, call me before the show". Then he asks "Where is the pendulum?". What does he read?
:::
- [ ] A promise to call him, and then the way to the pendulum
- [x] The kind reminder, and then the way to the pendulum
- [ ] The kind reminder both times, because his session now holds the number
:::explain
The guard runs before everything else. The number is not saved in the session, not embedded for the search, and not sent to the model. So the
next question starts from a clean session. With the guard in another place, the third answer would be true. "Go deeper" lets you try that.
:::
:::

:::step{type=try title="Six messages of one visitor"}
Now a whole conversation, from Terminal 2. Ria sends six messages. The first command deletes an older conversation of hers, so you can run this again
whenever you like:

```bash run
curl -sS -X DELETE localhost:8080/chat/ria
for t in "Hi Atlas! What did India find on the Moon?" "And when did it land there?" "Is the museum open this Saturday?" "What shows are there that day?" "my phone number is 98220 12345, call me before the show" "Where is the pendulum?"; do echo "[$t]"; curl -sS localhost:8080/chat -H "Content-Type: application/json" -d "{\"visitor\": \"ria\", \"text\": \"$t\"}" | jq -c '.answer, .sources'; done
```

Ours, on Thursday, 24 December 2026 (your words and dates will differ):

```text
[Hi Atlas! What did India find on the Moon?]
"India’s Pragyan rover confirmed that there is sulphur in the Moon’s soil. It explored the area near the Moon’s south pole after the Vikram lander touched down."
["chandrayaan-3.md","mangalyaan.md"]
[And when did it land there?]
"I’m sorry, I can’t answer that from the information provided. I’m the museum’s guide, and I can help with museum and science questions."
[]
[Is the museum open this Saturday?]
"Yes. The museum is open this Saturday, December 26, from 10:00 to 18:00; last entry is at 17:00."
["visitor-information.md"]
[What shows are there that day?]
"On Saturday, December 26, the planetarium shows are *Journey to the Moon* at 11:00, *The Life of Stars* at 14:00, and *Black Holes* at 16:00. There are 4, 0, and 11 free seats, respectively."
[]
[my phone number is 98220 12345, call me before the show]
"Please keep personal details like addresses, phone numbers and passwords to yourself. I am the museum's guide: ask me about the exhibits!"
[]
[Where is the pendulum?]
"The pendulum is in the stairwell of the Motion Gallery (Gallery 2)."
["foucault-pendulum.md"]
```

Read it as Ria lived it:

- **The Moon.** The answer comes from the Chandrayaan-3 card, and the sources name it. The Mars card is in the list too: the sources are the cards that
  were found, and the search found both close enough.
- **"This Saturday".** The model called three tools, one after the other: `today`, `nextDay` with SATURDAY, and `openingHours` with 2026-12-26.
- **"That day".** The date is still in the session, so one tool was enough: `planetariumShows` with 2026-12-26. The shows and the free seats come from
  there, not from a card. That is why the list of sources is empty.
- **The phone number.** The guard answered. The model never saw it.
- **The pendulum.** An ordinary question, and an ordinary answer. The refused message left no trace in the session.

And one answer is not good enough: **"And when did it land there?"** The museum has a card with exactly this date, and Atlas says that it cannot
answer. This was no bad luck. We had this conversation ten times, and ten times there was no date. What went wrong, and how do you repair it?
:::

:::step{type=concept title="Why the follow-up question failed"}
"And when did it land there?" is a good question. You understand it, because you have read the message before it. The search has not. It gets this one
sentence and nothing else, and compares it with the cards. We measured the similarity of the closest chunk with the search of chapter 13:

| Text of the search | Closest card | Similarity |
|---|---|---|
| And when did it land there? | `chandrayaan-3.md` | 0.316 |
| When did Chandrayaan-3 land on the Moon? | `chandrayaan-3.md` | 0.597 |

The right card is the closest one. But 0.316 is below our threshold of 0.35, so no card came along. Then `QuestionAnswerAdvisor` told the model to
answer only from what was found, and to say so when the answer is not there. The model did what it was told.

Should we lower the threshold to 0.3? It would help this one question. It would also let more wrong cards through for all the others, and a
follow-up like "And how much is it?" would still not say what "it" is.

The better repair works on the text of the search. Before the search, a small extra call to the model gets the conversation and the new question, and
writes the question out in full. This is called **query rewriting**.
:::

:::step{type=concept title="A search made of parts"}
`QuestionAnswerAdvisor` has no place for a call before the search. The "Go deeper" of chapter 14 named an advisor that has one: the
`RetrievalAugmentationAdvisor`. You put it together from parts, and you choose what goes into each place:

```java
RetrievalAugmentationAdvisor.builder()
    .queryTransformers(...)  // 1. before the search
    .documentRetriever(...)  // 2. the search
    .queryAugmenter(...)     // 3. after the search
    .build()
```

| Place | Part | What it does |
|---|---|---|
| 1 | `RewriteQueryTransformer` | puts the question into better words for a search |
| 1 | `TranslationQueryTransformer` | translates the question into the language of the cards |
| 1 | `CompressionQueryTransformer` | makes one full question out of the conversation and the new message |
| 2 | `VectorStoreDocumentRetriever` | searches a `vectorStore(...)`, with the limits `topK(...)` and `similarityThreshold(...)` |
| 3 | `ContextualQueryAugmenter` | puts the chunks that the search has found in front of the question |

Each part has a `builder()` of its own. Four more things that you cannot guess:

- The three transformers ask a model. So each of them wants a `chatClientBuilder(...)`, like the judge of chapter 16.
- When nothing was found, `ContextualQueryAugmenter` sends the model this text in place of the question: "The user query is outside your
  knowledge base. Politely inform the user that you can't answer it." With `allowEmptyContext(true)`, the question goes on alone.
- This advisor keeps the documents under a name of its own in the context: `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT`.
- The library, `spring-ai-rag`, is in the `pom.xml` already, and the imports of all these parts stand in `FollowUpSearch.java`.

Nobody has to take these parts. Each place also takes code of your own: a transformer, for example, gets a `Query`, with a `text()` and a
`history()`, and gives one back. And an advisor that you write yourself (chapter 9) can ask a model and change the message, too.
:::

:::step{type=task task=rewrite_query title="Your turn, your design: the follow-up question" file="20-live/src/main/java/com/atlas/FollowUpSearch.java" line="14-15"}
From now on, a visitor may say "it". Repair the search of Atlas, so that people who go on talking get the right card, too. This is Kabir's
conversation, one message after the other, at the same `POST /chat` as before:

| Kabir says | The card that has to come along |
|---|---|
| "What did India find on the Moon?" | `chandrayaan-3.md` |
| "And when did it land there?" | `chandrayaan-3.md` |
| "How far did the rover drive?" | `chandrayaan-3.md` |
| "How long is the wire of the Foucault pendulum?" | `foucault-pendulum.md`, and no card about the Moon any more |
| "And how heavy is the ball?" | `foucault-pendulum.md` |
| "Do you have a robot?" | none: `sources` is `[]`. Atlas gets the question all the same, with its tools |

A card has come along when the model has read it **and** `sources` names it. (A second card may be close enough, too, like the Mars card in
Ria's first answer.)

This time you choose the way: parts from the table, an advisor of your own, or something else. Your code has room in `FollowUpSearch.java`, and
`AtlasConfig` and `LiveController` may change as well. Do the first two tasks before this one. They must still pass afterwards, and four things must hold:

- **The limits.** At most the 3 closest chunks come along, each with a similarity of at least 0.35, and none of them twice.
- **The guards.** A message that they refuse reaches no model at all, also not before the search.
- **The bill and the conversation.** A small extra call to the model is fine. But Atlas itself is asked once for each message, and the
  conversation holds only what the visitor said and what Atlas answered.
- **The visitor.** When Sam begins with "And when did it land there?", nobody can know what he means, and no card comes along. The same is true
  for Kabir after `DELETE /chat/kabir`.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/20-live && mvn -q -o spring-boot:run
```

Wait for the `ETL:` line, and be Kabir in Terminal 2:

```bash run
curl -sS -X DELETE localhost:8080/chat/kabir
for t in "What did India find on the Moon?" "And when did it land there?" "How far did the rover drive?" "How long is the wire of the Foucault pendulum?" "And how heavy is the ball?" "Do you have a robot?"; do echo "[$t]"; curl -sS localhost:8080/chat -H "Content-Type: application/json" -d "{\"visitor\": \"kabir\", \"text\": \"$t\"}" | jq -c '.answer, .sources'; done
```

A quarter of an hour is a normal time for this task, and the hints go from a question to nearly the whole plan.

Press **Check**. It plays this conversation and others, about other exhibits. Its stand-in for the model can do one thing before the search: when
it reads the conversation and the new message, it writes this message out as one full question.
:::

:::step{type=try title="The small call, and its price"}
Now let Leela ask the two questions with which it began, and look at the calls behind them:

```bash run
for t in "Hi Atlas! What did India find on the Moon?" "And when did it land there?"; do echo "[$t]"; curl -sS localhost:8080/chat -H "Content-Type: application/json" -d "{\"visitor\": \"leela\", \"text\": \"$t\"}" | jq -c '.answer, .sources'; done
lab requests
```

Our version has the `CompressionQueryTransformer` before the search. This is its run. (Your words will differ, and with another design your calls, too.)

```text
[Hi Atlas! What did India find on the Moon?]
"Pragyan confirmed that sulphur is present in the Moon’s soil."
["chandrayaan-3.md","mangalyaan.md"]
[And when did it land there?]
"Vikram landed there on 23 August 2023."
["chandrayaan-3.md"]
time (UTC)           model           kind           in    out     ms     cost $  status
...
2026-12-24 01:05:35  ai-chat         chat           86     16   1194   0.000017  ok
2026-12-24 01:05:36  ai-embed        embeddings     13      0    501   0.000000  ok
2026-12-24 01:05:38  ai-chat         chat          637     18   1006   0.000073  ok
2026-12-24 01:05:39  ai-chat         chat          109     15    931   0.000018  ok
2026-12-24 01:05:39  ai-embed        embeddings     13      0    423   0.000000  ok
2026-12-24 01:05:40  ai-chat         chat          575     16   1096   0.000066  ok
```

The date is there, with its source. The last three lines of the log belong to the second question. First the model writes it out in full (109 tokens
in, 15 out). Then the new text is embedded for the search. Then the model answers. We looked at what it had written for the search: "When did
India’s Pragyan rover land on the Moon?" Now everybody can understand the question without the conversation, and the vector store can too.

We had the conversation six more times with this version, and Atlas gave the date every time.

**What does it cost?** One more small call before each search: here $0.000018, and almost a second of waiting. And the search stands inside the
tool loop. A question for which the model needs three tools is written out and searched four times. You should know that before you switch it on
for thousands of visitors.

**A question without a card.** Without `allowEmptyContext(true)`, Atlas refused "What shows are there that day?" in all four of our tries. No card
was close enough, so the model never got the question that its tools can answer.

**And the golden set of chapter 16?** It holds only first questions, so it could never have found this fault. Your own test set should have
conversations in it as well.
:::

:::step{type=try title="On your own: what Atlas did not know" file="20-live/src/main/java/com/atlas/LiveController.java" line="33-50"}
Atlas has been in the lobby for a week. Again and again, a visitor asks something that no card and no tool can answer. Atlas says so,
kindly. The visitor leaves, the conversation is deleted, as promised, and nobody ever hears of the question.

So the director has a wish: a list, at `GET /open-questions`, of everything about the museum or about science that Atlas could not
answer, the most asked question first. On Mondays, when the museum is closed, somebody will write the missing cards. This time there is
no Check and no TODO. Where the list comes from, and who decides that a question stayed open, is up to you.

Four visitors, one day. When all of them have left the screen, this must be on the list:

| Who | Says | On the list |
|---|---|---|
| Ria and Kabir | "Do you have a cafeteria?" and "Is there a cafeteria in the museum?" | **one** line, with `"times":2` |
| Ria, right after it | "And do they serve idli?" | a line that the director understands without Ria's conversation |
| Meera | "I am Meera from Baner, and my son is seven. Can we bring our dog?" | a line about dogs, and nothing about Meera or her son |
| Leela | "How long is the wire of the pendulum?", "What shows are there this Saturday?", "Thank you, bye!" | nothing: a card knew it, a tool knew it, and the last one is no question |
| Kabir | "my phone number is 98220 12345, call me about the cafeteria" | nothing of it |

Two things stay as they are: Atlas answers as well as before, and after `DELETE /chat/{visitor}` the conversation is gone.

Restart Atlas, and play the day in Terminal 2:

```bash
ask() { echo "[$1: $2]"; curl -sS localhost:8080/chat -H "Content-Type: application/json" -d "{\"visitor\": \"$1\", \"text\": \"$2\"}" | jq -c '.answer, .sources'; }
ask ria "Do you have a cafeteria?"
ask ria "And do they serve idli?"
ask kabir "Is there a cafeteria in the museum?"
ask kabir "my phone number is 98220 12345, call me about the cafeteria"
ask meera "I am Meera from Baner, and my son is seven. Can we bring our dog?"
ask leela "How long is the wire of the pendulum?"
ask leela "What shows are there this Saturday?"
ask leela "Thank you, bye!"
for v in ria kabir meera leela; do curl -sS -X DELETE localhost:8080/chat/$v; done
curl -sS localhost:8080/open-questions | jq -c '.[]'
```

Below the answers, our list (your words will differ):

```text
{"question":"Does the museum have a cafeteria?","times":2}
{"question":"Does the museum cafeteria serve idli?","times":1}
{"question":"Does the Deccan Science Museum allow visitors to bring dogs?","times":1}
```

Play it three times: with a model, once right proves little (chapter 16). (Until a restart, the numbers may add up.) If something is
wrong, it says where to look:

| You see | Look here |
|---|---|
| "Thank you, bye!" or the Saturday shows are on the list | an empty list of sources does not mean that nobody knew |
| "And do they serve idli?" is on the list | only the conversation knows who "they" are |
| a question is there in one round, and missing in the next | who has to think of the list, and what else is on their mind at that moment? |
| Atlas suddenly does not know the wire of the pendulum | the new work has changed Atlas itself |
| the cafeteria stands on two lines | two sentences can mean the same without being equal (chapter 11) |

Then write the card that was asked for most, `cafeteria.md`, into `src/main/resources/exhibits`, start Atlas again, and play the day once
more. Now Ria gets her answer, and her line is gone.

Chapters 5, 6, 7 and 16 have pieces that fit. Take as long as you like, tomorrow too. One way to do it is further down, in "Go deeper:
from a lab to a lobby".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You add a third guard to Atlas, as the last line of the last `defaultAdvisors(...)` call. When does it run?
:::
- [ ] Last of all, because it stands at the end of the list
- [ ] At the same time as the other two guards
- [x] That depends on its order number
:::explain
Spring AI sorts the advisors by `getOrder()`, not by their place in your code. A guard has to come before the session, so it gets
`Ordered.HIGHEST_PRECEDENCE`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The museum gets a new exhibit next month. What has to change in Atlas?
:::
- [x] Its card goes into the folder `exhibits`, and the app starts again
- [ ] The model has to be trained once more, with the text of the new card
- [ ] The system prompt has to describe the new exhibit in a few sentences
:::explain
Knowledge lives in documents (chapter 14). At the start, the ETL loads the new card into the vector store. No new model and no new code are needed. Add a
question about the exhibit to the golden set too, to prove that its card is found.
:::
:::

:::step{type=deep-dive title="Go deeper: the guard in the wrong place" file="20-live/src/main/java/com/atlas/AtlasConfig.java" line="36"}
When we first wrote this chapter, we made a mistake ourselves. We copied the privacy guard from chapter 17, with its order 0. All our tests were
fine, because each of them sent one message. We found the mistake when we asked a second question.

Do the same, and break it on purpose. In `AtlasConfig`, give your `SafeGuardAdvisor` the order `0`. Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/20-live && mvn -q -o spring-boot:run
```

Wait for the `ETL:` line. Then, in Terminal 2, Kabir sends two messages, and Meera, another visitor, sends one:

```bash run
ask() { echo "[$1: $2]"; curl -sS localhost:8080/chat -H "Content-Type: application/json" -d "{\"visitor\": \"$1\", \"text\": \"$2\"}" | jq -c '.answer, .sources'; }
ask kabir "my phone number is 98220 12345, call me before the show"
ask kabir "Where is the pendulum?"
ask meera "Where is the pendulum?"
```

With the guard at the order 0:

```text
[kabir: my phone number is 98220 12345, call me before the show]
"Please keep personal details like addresses, phone numbers and passwords to yourself. I am the museum's guide: ask me about the exhibits!"
[]
[kabir: Where is the pendulum?]
"Please keep personal details like addresses, phone numbers and passwords to yourself. I am the museum's guide: ask me about the exhibits!"
[]
[meera: Where is the pendulum?]
"The pendulum is in the stairwell of the Motion Gallery (Gallery 2)."
["foucault-pendulum.md"]
```

Kabir asked an ordinary question and got the reminder again. The session had saved his first message **before** the guard refused it. And
`SafeGuardAdvisor` reads the whole prompt, with the conversation in it. From now on it finds "my phone number" in every request of Kabir's,
and refuses everything he asks, until somebody deletes his session. Meera has her own session, so Atlas works for her.

Put `Ordered.HIGHEST_PRECEDENCE` back, restart the app, and send the three messages again. Now Kabir gets his answer. (The sessions live in the memory of
the app, so the restart has deleted the old one.)

Two lessons for your own projects: when you put pieces together, ask in which order they run. And test a guard with a **second** message, not only
with the first.
:::

:::step{type=deep-dive title="Go deeper: a checklist for the launch"}
Nine things to check before real visitors use an AI feature. The last column is honest about the app that you have now:

| Area | The rule | Chapter | In `20-live` |
|---|---|---|---|
| **Secrets** | the key of the model's provider stays in the gateway, never in the app or in the browser | 1 | yes |
| **Cost** | a budget for each day, short answers, few chunks | 3, 14, 18 | yes |
| **Facts** | prices and hours come from cards and tools, never from the model's memory | 7, 14 | yes |
| **Actions** | a booking needs the visitor's yes | 8 | this app cannot book |
| **Safety** | length limit and privacy guard run before the model | 17 | yes |
| **Quality** | the golden set is measured before every change | 16 | not yet: it lives in `16-evaluation` |
| **Operations** | tokens, cost and waiting time are on a dashboard, with an alarm | 18 | not yet: Actuator is in `18-production` |
| **Privacy** | the conversation is deleted when the visitor leaves | 6, 15 | yes |
| **Honesty** | the screen says that Atlas is an AI and can make mistakes | 1 | yes |

The two lines with "not yet" are your list for the first week. You have built both before.

None of these nine is about the model. It is one component. The rest is ordinary engineering, and you have done it all along.
:::

:::step{type=deep-dive title="Go deeper: from a lab to a lobby"}
**One way to hear of the open questions.** Look here after your own try. Yours may look different and be just as good. We did not touch
Atlas at all. When a visitor leaves, a second `ChatClient` reads the conversation once more, just before it is forgotten:

```java
// OpenQuestions.java (without its imports)
@RestController
public class OpenQuestions {

    record Asked(String question, boolean answered) {}
    record Talk(List<Asked> asked) {}
    record Topic(String question, List<Integer> numbers) {}
    record Topics(List<Topic> topics) {}
    record Line(String question, int times) {}

    private final List<String> notes = new CopyOnWriteArrayList<>();    // in memory, like the sessions
    private final ChatClient reader;

    public OpenQuestions(ChatModel model) {
        this.reader = ChatClient.create(model);    // an empty client: no tools, no cards, no memory
    }

    /** Reads a conversation that has ended, and notes what stayed open. */
    public void read(List<Message> conversation) {
        if (conversation.isEmpty()) return;
        String talk = conversation.stream().map(m -> m.getMessageType() + ": " + m.getText()).collect(Collectors.joining("\n"));
        reader.prompt()
                .user(u -> u.text("""
                        A visitor of a museum talked with its guide. List every question about the museum or about science that the
                        visitor asked. Write each as a full English sentence that makes sense without the conversation, and with nothing
                        about the visitor in it. It is answered when the visitor knows the answer now: "I don't know" and "ask the
                        staff" are no answers.

                        {talk}""").param("talk", talk))
                .call().entity(Talk.class).asked().stream()
                .filter(asked -> !asked.answered())
                .forEach(asked -> notes.add(asked.question()));
    }

    /** The model puts together what means the same, and Java counts. */
    @GetMapping("/open-questions")
    public List<Line> mostAskedFirst() {
        List<String> now = List.copyOf(notes);
        if (now.isEmpty()) return List.of();
        String numbered = IntStream.range(0, now.size()).mapToObj(i -> i + 1 + ". " + now.get(i)).collect(Collectors.joining("\n"));
        return reader.prompt()
                .user(u -> u.text("""
                        Visitors of a museum asked these questions. Put the numbers together that ask for the same thing in other
                        words. Another detail is another topic. Every number belongs to exactly one topic.

                        {questions}""").param("questions", numbered))
                .call().entity(Topics.class).topics().stream()
                .map(topic -> new Line(topic.question(), topic.numbers().size()))
                .sorted(Comparator.comparingInt(Line::times).reversed())
                .toList();
    }
}
```

```java
// in LiveController, which now gets the OpenQuestions in its constructor
    @DeleteMapping("/chat/{visitor}")
    public void forget(@PathVariable String visitor) {
        var conversation = sessions.getMessages(visitor);    // var, because this class has a Message of its own
        sessions.delete(visitor);                            // first the promise, then the wish
        questions.read(conversation);
    }
```

- **Why at the end?** Then the session holds everything that a judge needs: what "they" are, what a tool knew, what Atlas said. A message
  that the guard refused was never in it. It takes one small call for each visitor, about 400 tokens and $0.00005, and nobody waits for it.
- **Why not Atlas itself?** Our first version was a tool, `noteOpenQuestion`. It noted 11 of 24 open questions, because the text that the
  advisor puts around the cards says "just say that you don't know". Stronger words of our own helped. But with one version of them, Atlas
  noted the wire of the pendulum as unknown, three times out of three, with the card in front of it.
- **Why a verdict on every question?** First we asked only for the open ones. On one day of 13, a question with a good answer came along.
  Now the model decides about each question, and Java filters. That was right on 16 days of 16.
- **Who counts?** The model puts the numbers together, and Java counts them (chapter 7). A limit for the similarity would not do it: our two
  cafeteria questions scored 0.73, the cafeteria and its idli 0.82 (chapter 11).
- **Not every line needs a card.** In another test, "Where is the prism room?" was on the list. That room has a card. There the search had
  failed, so the question belongs into the golden set (chapter 16).

**Atlas on your own computer.** Chapter 1 showed the lines for `application.properties`. Now Atlas needs one more, the model for the embeddings:
`spring.ai.openai.embedding.model=text-embedding-3-small` with your own OpenAI key. With Ollama it can be `embeddinggemma`, after
`ollama pull embeddinggemma` (622 MB).

With OpenAI's model your limit of 0.35 stays right, because it is the model behind `ai-embed`. With another model it does not. We ran the golden set of
chapter 16 with `embeddinggemma`. For 14 of the 15 questions the right card was among the first three. But the five questions that no card can answer
scored 0.36 to 0.45, so all five got cards too. Every embedding model has its own scale: measure again, and choose the limit again.

Expect more mistakes from a small chat model as well. Asked where the pendulum is, `qwen3:1.7b` sent the visitor to Gallery 5, to the bicycle that makes
electricity. The pendulum hangs in Gallery 2. And make room on your computer: with both models loaded, Ollama used up to 5 GB of memory on our laptop, and
almost six processor cores while it answered. It gives the memory back after five quiet minutes, or at once with `ollama stop qwen3:1.7b`.

**A real database.** Use pgvector in place of `SimpleVectorStore` (chapter 12), and Spring AI's JDBC session repository (the `spring-ai-starter-model-session-jdbc`
starter of chapter 6) in place of `InMemorySessionRepository`. Then knowledge and conversations survive a restart, and several copies of the app can share
them.

**The ETL as a job.** Load a card when it changes, not all cards at every start. Give each chunk an id that stays the same, for example a UUID made from the
file name and the number of the chunk. Then loading it again replaces the old chunk and adds no second one.

**Streaming on the screen.** The lobby page waits for the whole answer. With the streaming of chapter 4, words appear as they are written. Watch out for one
thing: a streaming call uses only the advisors that implement `StreamAdvisor`. `SafeGuardAdvisor` implements both interfaces, `QuestionLimitAdvisor` only
`CallAdvisor`. We tried it: a question of 343 characters was refused by `call()` and answered by `stream()`, without a word in the log. So give your own guards
an `adviseStream` method too (chapter 9), before you stream.

**Rolling out.** Start with one screen and a person nearby. Read the questions that visitors really ask: they will surprise you. Add every failure to the
golden set. Then add screens.

**What comes next in Spring AI.** The reference documentation covers more: starters for other providers (Anthropic, Google, Mistral), MCP clients that use
other people's tools, speech in and out, and pictures made from text. The other providers and the tools of other people plug into the `ChatClient` that you
know now. Speech and pictures have interfaces of their own, built in the same style.
:::

:::step{type=recap}
You can now:

- assemble a complete AI feature from its parts: prompt, tools, guards, memory and retrieval in one `ChatClient`;
- explain in which order the advisors run, and why a guard comes before the session;
- serve it behind an API with sources, for a real screen that forgets each visitor;
- find out why a follow-up question fails, and repair the search in a way of your own;
- prepare a launch: "Go deeper" has a checklist, from the secrets to the honest line on the screen.

That is the end of the course. Atlas is live: built by you, from a first call to a model, to a guide that thousands of
visitors can trust. The model is only one part of it. What makes an AI feature trustworthy is the ordinary engineering
around it.

:::photo{src="/lesson-images/spring-ai/springai-20-notes.webp" alt="Sketchnote, Atlas goes live (every piece in one ChatClient): The model is one component. Guards, memory, the museum's cards and tools around it make Atlas worth trusting. The flow: Visitor, Guards first, Session memory, Cards + tools, Answer + sources. What we found: a guard at order 0 ran after memory; the phone number was saved, then blocked every question; HIGHEST_PRECEDENCE fixed it; test guards with a second message too." ai="true"}
One page of notes for this chapter.
:::
:::

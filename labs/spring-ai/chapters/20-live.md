:::step{type=story title="Opening day"}
Tomorrow Atlas goes on the screen in the museum's lobby. Every piece is built: it talks like a guide (chapters 1 to
5), remembers each visitor (6), looks up real hours and show times (7), answers from the museum's own cards and names
them (11 to 14), and is tested, guarded and measured (16 to 18). But each piece lives in its own chapter project. Today
they become one app.

Real science museums have the same mix of old and new. Bengaluru's Visvesvaraya Industrial and Technological Museum,
opened in 1962 and named after the engineer Sir M. Visvesvaraya, keeps steam engines in its garden and lets visitors
try the newest technology inside.

:::photo{src="/lesson-images/spring-ai/vitm.webp" alt="The entrance of the Visvesvaraya Industrial and Technological Museum in Bengaluru, a white building with its name in Kannada and English, a large screen above the door, and visitors on the steps" credit="Gpkp" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Visvesvaraya_Industrial_and_Technological_Museum_(2025)_02.jpg"}
The Visvesvaraya Industrial and Technological Museum, Bengaluru.
:::

:::mission
Assemble the whole of Atlas into one `ChatClient`, put it behind the lobby screen's chat API, and open the screen. Then
talk to it like a visitor, find the answer that goes wrong, and repair it.
:::
:::

:::step{type=concept title="One ChatClient, every piece"}
Everything you built plugs into the `ChatClient` builder:

| Piece | Chapter | How it plugs in |
|---|---|---|
| system prompt | 2 | `defaultSystem(...)`, already there |
| tools | 7 | the museum's tools, offered on every call |
| memory | 6 | the two session advisors |
| knowledge | 14 | `QuestionAnswerAdvisor` on the vector store |
| length limit | 17 | `QuestionLimitAdvisor` |
| privacy guard | 17 | `SafeGuardAdvisor` |

**Who runs when?** You may list the advisors in any order. Spring AI sorts them by their order number (chapter 9), and the lowest number
runs first. Here is the way of one message through Atlas, with the numbers of Spring AI 2.1:

| Order number | Piece | What it does with the message |
|---|---|---|
| `Ordered.HIGHEST_PRECEDENCE`, the lowest number there is (about minus two billion) | the two guards | refuse it, or let it pass |
| 200 higher | first session advisor | creates the visitor's session, and shortens it at the end when it has grown too long |
| 300 higher | the tool loop | repeats everything below, until the model asks for no more tools |
| 1,000 higher | second session advisor | saves the message in the session, and puts the earlier turns in front of it |
| 0 | retrieval | searches the cards, and adds the closest chunks |
| | the model | answers, or asks for a tool |

Two things follow from this table:

- A guard with the order 0 would run **after** the session. Then the session has already saved what the guard is about to refuse. Keep this
  in mind for your first task.
- Retrieval is inside the tool loop. A question for which the model needs three tools is searched four times. An embedding costs next to
  nothing, but you will see these calls in `lab requests`.

The `20-live` project already has every class: the cards and the ETL, the session service, `MuseumTools`, `QuestionLimitAdvisor`. What is
missing is the wiring. Photos, bookings, streaming and the metrics stay in their own projects. The lobby screen can open without them, and
each of them fits into this app later in the same way.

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

1. In chapter 7 you gave the tools to one call, with `.tools(...)`. `defaultTools(...)` on the builder gives them to **every** call of this
   `ChatClient`.
2. `defaultAdvisors(...)` has two forms. The first takes single advisors, with commas between them.
3. The second takes a ready-made **list**. `SessionAdvisors...build()` returns a list, because two advisors share the work of the session.
4. Each call adds to the calls before it. Nothing is replaced.

The two forms do not mix. When the list stands among single advisors, the compiler stops, and its message ends with
`List<...Advisor> cannot be converted to ...Advisor`. Then give the list a `defaultAdvisors(...)` call of its own, as here.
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
files of the cards too, as in chapter 14:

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

If the app stops with a long error instead, look at the line below `Application run failed`. The app loads its cards at the start, and for
that it has to call the embedding model. `401` in that line means that the gateway did not accept the key. `429` means that you sent too many
requests in one minute, or that your tokens for today are used up. The line says which one it is.

Now open the lobby screen in the **Preview** tab, and ask Atlas something. The page is the file
`20-live/src/main/resources/static/index.html`. It is small, and it keeps three promises to visitors:

- **It says what it is.** The header tells everyone that Atlas is an AI and can make mistakes.
- **It forgets.** The button **New visitor** sends `DELETE /chat/{visitor}`, so the app deletes the conversation. Then the page empties the
  screen and continues with a new visitor id. After two minutes without a question it does the same by itself, because most visitors just
  walk away.
- **It stays polite when something breaks.** If the app does not answer, the visitor reads "Sorry, I cannot answer right now." and not an error
  code.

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
next question starts from a clean session. With the guard in another place, the third answer would be true. You will see that in two steps.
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
answer. This was no bad luck. We had this conversation ten times, and ten times there was no date. We will repair that, after the next step.
:::

:::step{type=try title="Break it on purpose: the guard in the wrong place" file="20-live/src/main/java/com/atlas/AtlasConfig.java" line="36"}
When we first wrote this chapter, we made a mistake ourselves. We copied the privacy guard from chapter 17, with its order 0. All our tests were
fine, because each of them sent one message. We found the mistake when we asked a second question.

Do the same. In `AtlasConfig`, give your `SafeGuardAdvisor` the order `0`. Restart the app: **Ctrl+C** in Terminal 1, then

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

:::step{type=try title="Repair it: write the question out first" file="20-live/src/main/java/com/atlas/AtlasConfig.java" line="26"}
`QuestionAnswerAdvisor` has no place for such a call. The bigger `RetrievalAugmentationAdvisor` from the "Go deeper" of chapter 14 has one. It is
put together from parts. Its dependency, `spring-ai-rag`, is in the `pom.xml` already. Change three places in `AtlasConfig`.

**1.** Add these imports:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
```

**2.** Give the bean method one more parameter, the model itself:

```java
ChatClient atlas(ChatClient.Builder builder, ChatModel model, MuseumTools tools, VectorStore store, SessionService sessions) {
```

**3.** Take out the `QuestionAnswerAdvisor`, from its name to the end of its own `.build()`, and put this in its place. The comma or the bracket behind
it stays:

```java
RetrievalAugmentationAdvisor.builder()
        .queryTransformers(CompressionQueryTransformer.builder()
                .chatClientBuilder(ChatClient.builder(model))
                .build())
        .documentRetriever(VectorStoreDocumentRetriever.builder()
                .vectorStore(store)
                .topK(3)
                .similarityThreshold(0.35)
                .build())
        .queryAugmenter(ContextualQueryAugmenter.builder()
                .allowEmptyContext(true)
                .build())
        .build()
```

What the parts do:

1. `CompressionQueryTransformer` makes one full question out of the conversation and the follow-up. It gets a new, empty `ChatClient`, and not Atlas:
   the rewriting needs no tools, no guards and no memory of its own.
2. `VectorStoreDocumentRetriever` searches as before: the 3 closest chunks, with a similarity of at least 0.35.
3. `ContextualQueryAugmenter` adds the chunks to the question. When no card was found, it normally tells the model not to answer. That is wrong for Atlas,
   which has tools as well: in all four of our tries it then refused "What shows are there that day?". `allowEmptyContext(true)` switches this off.

This advisor keeps the documents under another name in the context. So in `LiveController`, import
`org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor`, and read `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` in place of
`QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/20-live && mvn -q -o spring-boot:run
```

Wait for the `ETL:` line, and ask the first two questions again in Terminal 2. The last command shows the calls to the gateway:

```bash run
for t in "Hi Atlas! What did India find on the Moon?" "And when did it land there?"; do echo "[$t]"; curl -sS localhost:8080/chat -H "Content-Type: application/json" -d "{\"visitor\": \"leela\", \"text\": \"$t\"}" | jq -c '.answer, .sources'; done
lab requests
```

With the repair:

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

The date is there, with its source. The last three lines of the log belong to the second question. First the model rewrites it (109 tokens in, 15 out).
Then the new text is embedded for the search. Then the model answers. We looked at what it had written for the search: "When did India’s Pragyan rover land
on the Moon?" Now everybody can understand the question without the conversation, and the vector store can too.

We had the conversation six more times with this version, and Atlas gave the date every time.

**What does it cost?** One more small call before each search: here $0.000018, and almost a second of waiting. That is the price of this repair, and you should know
it before you switch it on for thousands of visitors.

If you like, press **Check** once more: it accepts both versions. And one thought for the golden set of chapter 16: it holds only first questions, so it could
never have found this fault. Your own test set should have conversations in it as well.
:::

:::step{type=concept title="Before the doors open: a launch checklist"}
Nine things to check before real visitors use an AI feature. The last column is honest about the app that you have now:

| Area | The rule | Chapter | In `20-live` |
|---|---|---|---|
| **Secrets** | the key of the model's provider stays in the gateway, never in the app or in the browser | 1 | yes |
| **Cost** | a budget for each day, short answers, few chunks | 3, 14, 18 | yes: the gateway's daily limit, three sentences, 3 chunks |
| **Facts** | prices and hours come from cards and tools, never from the model's memory | 7, 14 | yes |
| **Actions** | a booking needs the visitor's yes, and who is asking comes from the app, not from the model | 8 | this app cannot book |
| **Safety** | length limit and privacy guard run before the model, and no secret stands in a prompt | 17 | yes |
| **Quality** | the golden set is measured before every change | 16 | not yet: it lives in `16-evaluation` |
| **Operations** | tokens, cost and waiting time are on a dashboard, with an alarm | 18 | not yet: Actuator is in `18-production` |
| **Privacy** | the conversation is deleted when the visitor leaves, and photos are never stored | 6, 15 | yes, and it takes no photos |
| **Honesty** | the screen says that Atlas is an AI and can make mistakes | 1 | yes |

The two lines with "not yet" are your list for the first week. You have built both before.

None of these nine is about the model. That is the lesson of the whole course: the model is one component. What makes an AI feature trustworthy is the
ordinary engineering around it.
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

:::step{type=deep-dive title="Go deeper: from a lab to a lobby"}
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
- find out why a follow-up question fails, and repair it with query rewriting;
- check a launch with the list that matters: secrets, cost, facts, actions, safety, quality, operations, privacy and
  honesty.

That is the end of the course. Atlas is live: built by you, from a first call to a model, to a guide that thousands of
visitors can trust.

:::photo{src="/lesson-images/spring-ai/springai-20-notes.webp" alt="Sketchnote, Atlas goes live (every piece in one ChatClient): The model is one component. Guards, memory, the museum's cards and tools around it make Atlas worth trusting. The flow: Visitor, Guards first, Session memory, Cards + tools, Answer + sources. What we found: a guard at order 0 ran after memory; the phone number was saved, then blocked every question; HIGHEST_PRECEDENCE fixed it; test guards with a second message too." ai="true"}
One page of notes for this chapter.
:::
:::

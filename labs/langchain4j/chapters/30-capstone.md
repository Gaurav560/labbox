:::step{type=story title="Setu goes live"}
Twenty-nine chapters ago, Setu was an idea: a help desk for Sahyadri Rail that answers passengers kindly and never
invents a train. Since then you have given it every piece: a model behind a gateway, a system message, memory,
tools for fares and dates, the railway's rule book, guardrails on the way in and out, and a listener that counts
every token.

Now they become one application. The railway's website will call one endpoint, `POST /chat`, and every answer will
say which rule-book files it came from, so the staff can check it. This is the app the operations team will run.

A real train on the Konkan Railway, the coastal line that reaches Ratnagiri, where Setu's fictional Sahyadri Rail ends.

:::photo{src="/lesson-images/langchain4j/konkan-railway.webp" alt="The blue coaches of the Matsyagandha Express at a small station on the Konkan Railway, passengers on the platform under a cloudy sky" credit="Saurabh Shetty" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3AView_of_a_Train_%22_Matsyagandha_Express%22_on_Konkan_Railway_-_panoramio.jpg"}
The Matsyagandha Express on the Konkan Railway.
:::

:::mission
Index the rule book when the app starts, and return every answer with its sources, in a Spring Boot app that wires
everything else by itself.
:::
:::

:::step{type=history title="The ideas inside Setu"}
:::before{title="A chatbot in 2016"}
A help-desk bot in 2016 was a decision tree: buttons, keywords, and "Sorry, I did not understand" for everything
else.
:::

Every part of Setu comes from the last few years, and you have met each one:

| Year | Idea | Where Setu uses it |
|---|---|---|
| 2017 | The transformer | The model itself (chapter 6) |
| 2020 | Retrieval-augmented generation | The rule book (chapter 23) |
| 2022 | Prompt injection named; ReAct | Guardrails (25), agents (27) |
| 2023 | Function calling in OpenAI's API (June); LangChain4j begins | Tools (19), the whole course |
| 2024 | The Model Context Protocol (November) | MCP clients and servers (20, 21) |
| 2025 | LangChain4j 1.0; its agentic module | AI Services, workflows, supervisors |

:::solved
**Ordinary engineering around a model.** None of these ideas makes the model smarter. Each one puts the model inside
Java code that supplies facts, limits what it can do, and checks what it says. That is what makes it safe to run.
:::

:::timeline
- **2017** Attention Is All You Need.
- **2020** RAG.
- **2023** Function calling; LangChain4j.
- **2024** MCP.
- **2025** LangChain4j 1.0 and agents.
:::
:::

:::step{type=concept title="What the starter wires for you" file="30-capstone/src/main/java/com/setu/SetuAssistant.java" line="15-23"}
`SetuAssistant` is an `@AiService` (chapter 18). With automatic wiring, the Spring Boot starter looks through the
application's beans and connects each one it finds:

| Bean | Made by | Becomes |
|---|---|---|
| `ChatModel` | the OpenAI starter, from `application.properties` | the model, with every `ChatModelListener` bean attached |
| `UsageLog` | `@Component` | the listener behind `GET /usage` (chapter 26) |
| `ChatMemoryProvider` | `MemoryConfig` | one memory per passenger (chapter 17) |
| `RailTools` | `@Component` | the `fare` and `nextDate` tools (chapter 19) |
| two error handlers | `ToolConfig` | what the model may read when a tool fails |
| `ContentRetriever` | `KnowledgeConfig` | the rule book, searched on every question (chapter 23) |
| `EmbeddingModel` | the OpenAI starter, `ai-embed` | embeddings for indexing and search (chapter 22) |

The guardrails are named on the interface with `@InputGuardrails(QuestionLimit.class)` and
`@OutputGuardrails(NoPhoneNumbers.class)` (chapter 25). And the method returns `Result<String>`: the answer together
with the `sources()` that retrieval found.

Nothing in the controller knows about tools, memory or retrieval. It calls one method.

One class is not wired into the AI Service, but stands around the whole app: `ModelErrors` from chapter 18. When the model does not
answer, the passenger gets one kind sentence with the status 503, after two tries of 10 seconds at most (the two limits are in
`application.properties`).

Two of these pieces are a little different from the chapters where you met them:

- **The error handlers.** The message of a Java exception is written for programmers. It can hold a file path, a query, even a
  password. So this app lets the model read only errors that were written for it. Open `RailTools`: for a wrong station it
  throws `ToolErrorVisibleToLlm.from("Sahyadri Rail does not go to ...")`. Any other exception stops the request.
- **The threshold of the retriever** is 0.65, not chapter 23's 0.7. "Can I bring my dog?" scores 0.687 with the pets rules,
  and "Can I take my bicycle?" 0.688 with the luggage rules: with 0.7 Setu answered both with "I don’t know". The price is
  that a question may bring a piece it does not need. No threshold is right for every question.
:::

:::step{type=task task=rules_store title="Your turn: index the rule book at start-up" file="30-capstone/src/main/java/com/setu/KnowledgeConfig.java" line="24-31"}
The `rulesStore` bean returns an empty store. Fill it with the rule book, once, when the app starts:

- pieces of at most 300 characters, with up to 30 characters of overlap, as in chapter 23;
- each piece embedded with the `embeddingModel` that Spring hands to the method;
- the store that you return is the full one. "Can I take my bicycle?" then finds `luggage.txt` first.

One thing is new. The five files are in `src/main/resources/rules`, so they travel inside the app, and after a build there is
no folder on the disk to read. `ClassPathDocumentLoader` reads them from inside. For a folder `letters` in the resources
it would be (only to read):

```java
List<Document> letters = ClassPathDocumentLoader.loadDocuments("letters", new TextDocumentParser());
```

The usual slip is chapter 23's: leaving out the splitter. Nothing fails, but each whole file becomes one piece, five instead
of twelve. A question about a guitar then brings the whole luggage page.

Do not worry about pieces that are only a heading, like "Luggage". They are embedded too, as in chapter 23. A heading rarely
answers a question, but it can take one of the three places. In a real rule book, drop pieces that short.

Press **Check**.
:::

:::step{type=concept title="Answers with sources" file="30-capstone/src/main/java/com/setu/SetuController.java" line="36-38"}
`Result<String>` carries more than the text:

```java
Result<String> result = setu.chat(passenger, message);
result.content();          // the answer
result.sources();          // List<Content>: the rule-book pieces sent with the question
result.tokenUsage();       // the tokens of this call, tools included
result.toolExecutions();   // which tools ran, with their arguments and results
```

Such a list often needs three steps: take one value from each element, keep each value once, make a list again. Java's streams
do that. Here with the names of the tools that ran (only to read):

```java
List<String> tools = result.toolExecutions().stream()
        .map(execution -> execution.request().name())    // "fare", "fare", "nextDate"
        .distinct()                                      // "fare", "nextDate"
        .toList();
```

For the sources, the way to the name is a little longer. A `Content` has a `textSegment()`, the segment has `metadata()`, and
there the loader stored the file's name under `file_name`: `metadata().getString("file_name")`.

A source list turns "trust me" into "according to `luggage.txt`". Staff can check an answer in seconds. But read it exactly: it
names the files that were **sent** with the question, not the ones the model used. An empty list says that no rule was found,
so the answer came from the facts or the tools.
:::

:::step{type=task task=answer_with_sources title="Your turn: POST /chat with sources" file="30-capstone/src/main/java/com/setu/SetuController.java" line="36-38"}
`SetuController` has no `POST /chat` yet. Add it, like the one you wrote in chapter 18, with one field more in the answer:

| | As JSON | In Java |
|---|---|---|
| comes in | `{"passenger": "meera", "message": "Can I bring my guitar?"}` | a `ChatRequest`, from the body of the request |
| goes out | `{"passenger": "meera", "answer": "...", "sources": ["luggage.txt"]}` | a `ChatReply`: the passenger, the text of the result, and the file of each piece, **each file once** |

`setu.chat(...)` now returns a `Result<String>`, so its text is one method call further away.

Write the method for a good day only. The bad days have their answers already: `refused`, at the end of the class, answers a
message that is too long, and `ModelErrors` answers when the model fails. Both need the exception, so do not catch it.

The usual slip: forgetting that several pieces can come from one file. For the guitar question of the next step the list was
then `["luggage.txt","luggage.txt","pets.txt"]`.

Press **Check**. Then go on: the next step starts the app.
:::

:::step{type=try title="Careful: the guardrail that refused short questions"}
**Start the app** in one terminal:

```bash run
cd /workspace/30-capstone && mvn -q spring-boot:run
```

Wait for the line with `Started SetuApplication`. The app embeds the rule book first, so this takes a few seconds longer than in
chapter 18. Then open a **second terminal** (the **+** next to the terminal's tab) and ask:

```bash run
curl -sS localhost:8080/chat -H 'Content-Type: application/json' -d '{"passenger": "meera", "message": "Can I bring my guitar to Karjat, and how much is my ticket?"}' | jq .
```

```json
{
  "passenger": "meera",
  "answer": "Yes, a guitar up to 1.5 metres travels free with you. Your adult ticket from Pune to Karjat is Rs 140.",
  "sources": [
    "luggage.txt",
    "pets.txt"
  ]
}
```

(Your words will differ.) That looks easy. But the first version of this app had chapter 25's `QuestionLimit`, and it gave
the same question, only 59 characters long, this answer:

```json
{
  "error": "That question is too long for me. Please ask it in at most 300 characters."
}
```

Meanwhile "And for my son, he is 4?" went through. To find out why, we printed what the guardrail received. It was a text of
629 characters:

```text
Can I bring my guitar to Karjat, and how much is my ticket?

Answer using the following information:
Luggage
Each passenger may carry 40 kg of luggage free of charge. Extra luggage costs Rs 10 per kg, paid at the luggage office
before boarding. Bicycles travel in the guard's van for Rs 60 each; fold-up bicycles travel free as luggage.

Musical instruments up to 1.5 metres travel free with their owner.

Pets

Small pets travel in the guard's van in a closed carrier, with a pet ticket of Rs 120. Guide dogs and other assistance
dogs travel with their owner in any coach, free of charge. Pets are not allowed in the pantry car.
```

:::diagram{name="l4j-capstone-guard"}
Two questions of the same length, 59 characters, and two guards.
:::

**Input guardrails run after retrieval.** The message they check is the augmented one: the question plus the
rule-book pieces found for it. Questions that matched the rule book grew past 300 characters. Questions that matched
nothing stayed short and passed. A guard that worked perfectly in chapter 25 broke silently when the rule book was added.

The capstone's `QuestionLimit` (already in your project) measures `request.requestParams().userMessageTemplate()`
instead: the message as the method received it, before anything was added.

**Break it yourself.** In `QuestionLimit.java`, let line 17 measure what the old guard measured:

```java
String question = request.userMessage().singleText();
```

Stop the app with Ctrl+C, start it again, and ask about the guitar: refused. Then put the line back as it was, and start the
app once more.

The lesson is bigger than this one guardrail: **when you combine features, test them together**. Each one passing alone
proves little about the whole.

**If something goes wrong:**

| You see | What it means |
|---|---|
| a long error at the start, with `dev.langchain4j.exception.HttpException` | The app embeds the rule book while it starts, and the gateway refused. Read the last line that begins with `Caused by`: there the gateway says why, for example a used-up daily budget. It is not your code |
| `curl: (7) Failed to connect to localhost port 8080` | The app is not running, or not ready yet |
| `Port 8080 was already in use` | The app of chapter 18 or 30 still runs in another terminal. Stop it there first |
| "Setu cannot answer at the moment" | The model did not answer. The app's own terminal says why, in the line with `ModelErrors`: a used-up daily budget, for example |
:::

:::step{type=try title="Setu, live"}
The app is still running. (If you restarted it for the experiment, send Meera's guitar question once more first: with the
restart, Setu's memory was lost, as in chapter 17.) Meera has a second question, and does not say what she means:

```bash run
curl -sS localhost:8080/chat -H 'Content-Type: application/json' -d '{"passenger": "meera", "message": "And for my son, he is 4?"}' | jq .
```

```json
{
  "passenger": "meera",
  "answer": "Children under 5 travel free, so your 4-year-old son does not need a ticket.",
  "sources": []
}
```

Ravi needs a wheelchair space, and types his number:

```bash run
curl -sS localhost:8080/chat -H 'Content-Type: application/json' -d '{"passenger": "ravi", "message": "Please note my mobile, 98220 12345, for the wheelchair booking at Karjat."}' | jq .
```

```json
{
  "passenger": "ravi",
  "answer": "I can’t record your mobile number or make a wheelchair booking. Wheelchair spaces on the Ghat Express are free to book at any ticket counter or on the website; for help at Karjat, contact the station office.",
  "sources": [
    "accessibility.txt",
    "refunds.txt",
    "monsoon.txt"
  ]
}
```

Now a message of 400 characters. `printf` writes the same words twenty times; `-w` prints the HTTP status at the end:

```bash run
long=$(printf 'Tell me everything. %.0s' $(seq 20)); curl -sS -w '\nHTTP %{http_code}\n' localhost:8080/chat -H 'Content-Type: application/json' -d "{\"passenger\": \"x\", \"message\": \"$long\"}"
```

```text
{"error":"That question is too long for me. Please ask it in at most 300 characters."}
HTTP 400
```

And what did it all cost?

```bash run
curl -sS localhost:8080/usage | jq .
```

```json
{
  "calls": 4,
  "inputTokens": 2461,
  "outputTokens": 120
}
```

(The three numbers may come in another order, and `calls` counts everything since the last start.) Every part of the course
is in these requests:

1. **Tools and RAG together.** The guitar rule came from `luggage.txt`; the Rs 140 came from the `fare` tool. That one answer
   took two model calls: one that asked for the tool, one that wrote the answer.
2. **Memory.** "And for my son?" means nothing alone. Meera's memory supplied the trip. No rule was needed, and the empty
   source list says so.
3. **Grounding.** Ravi's answer uses the accessibility rules, and does not claim a booking that Setu cannot make. Had the model
   repeated the number, `NoPhoneNumbers` would have removed it.
4. **Guardrails.** The long message was refused with HTTP 400. `calls` did not go up: it never reached the chat model. (It was
   still embedded first, because retrieval runs before the guardrail.)

**A prompt that names every source.** Open `setu-system.txt`. In chapter 25 it said: *If the answer is not in the facts below,
say "I don't know"*. That was fine as long as there were only facts. With the rule book added, Setu answered "Can I bring my
guitar?" with "I don’t know" in two runs of three, although the right rule had been sent with the question: it was not in the
facts **below**. The capstone's message names all three places: the facts, the tools, and the rule book information that comes
with a question. Then 13 test questions got good answers in three runs of three, and "I don’t know" only where the
railway has no rule. When you add a feature, read your prompt again.

**The bill.** 2,461 input tokens and 120 output tokens for three answers cost about $0.0003 at gpt-6-luna's prices ($0.10 and
$0.50 a million), or $0.0001 an answer. At 10,000 questions a day that is about one dollar a day.

**Stop the app** at the end: click into its terminal and press Ctrl+C.
:::

:::step{type=predict title="Guess first"}
:::question
The refund rules change next month. What has to change in Setu?
:::
- [x] The file `rules/refunds.txt`, and then a restart
- [ ] The Java code and the system message
- [ ] The model, which must be trained again
:::explain
Knowledge lives in documents, behaviour in code. The rule book is indexed when the app starts, so a restart is enough. With a
store that stays (pgvector, chapter 22) you would index only the changed file again.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the controller never mention tools, memory or retrieval?
:::
- [ ] A controller in Spring Boot may not call them
- [ ] They run only when the model has no answer
- [x] The starter wires them into the AI Service
:::explain
Each concern lives in one bean, tested on its own. The AI Service brings them together, and the controller calls one method.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What did the guardrail bug teach?
:::
- [ ] Guardrails do not work together with RAG
- [x] Features must be tested together
- [ ] Questions must stay under 60 characters
:::explain
The guard and the retrieval each worked alone. Only the combination failed: the guard received the question **plus** the
rule-book pieces. A test of the whole app shows that; tests of the single parts do not.
:::
:::

:::step{type=deep-dive title="Go deeper: before real passengers"}
**Who is asking?** The name is still a word in the request, so anyone can write "meera" and read on in her conversation. Before real
passengers come, take the name from the login (chapter 18).

**An index that stays.** Setu embeds the whole rule book at every start. For five files that is fine. With PostgreSQL and pgvector
(chapter 22 shows the lines) the index lives in a database: the app starts faster, several copies of it can share one index, and
when a rule changes you replace the pieces of one file.

**Follow-up questions.** The rule book is searched with the newest message only. We asked about heavy rain, and then "How will I hear
about it?". The second answer was right, but its list of sources was empty: the search had found nothing, and Setu used the rules of
the first question, which were still in its memory. That is luck. Chapter 23 ("Go deeper") shows the cure: a model writes the
question out in full before the search. With a bean of the type `RetrievalAugmentor` in the place of the `ContentRetriever`, the
same question named its sources, `monsoon.txt` and `refunds.txt`.

**Conversations that stay.** After a restart Setu has forgotten Meera. Chapter 17's `FileChatMemoryStore` changes that for one copy
of the app. When several copies run behind one address, they need a store that all of them can reach, such as Redis or a database.

**Take Setu home.** `ai-chat` and `ai-embed` are names of the LabBox gateway. On your own computer you need your own key from OpenAI.
Put it into the variable `OPENAI_API_KEY`, put `https://api.openai.com/v1` into `OPENAI_BASE_URL`, and write these three lines in
`application.properties`:

```properties
langchain4j.open-ai.chat-model.model-name=gpt-6-luna
langchain4j.open-ai.chat-model.reasoning-effort=none
langchain4j.open-ai.embedding-model.model-name=text-embedding-3-small
```

The second line is new, and Setu needs it. The gateway switches the model's thinking off for you; OpenAI itself does not. We tried
Setu with a little thinking, `low`, and OpenAI refused the question: "function tools conflict with the requested
'reasoning_effort' in Chat Completions". A model that thinks also takes no temperature. Chapters 10 and 19 say more about both.

**Streaming.** Return `TokenStream` or `Flux<String>` (chapter 16) so passengers see the answer as it is written.

**The checklist.** An eval of real questions before every deploy (26); rate limits and a daily budget per user;
guardrails tested together with RAG (this chapter); logs that leave out what passengers typed; and chapter 29's lesson:
follow the trace, because a confident answer can hide a tool that said no.
:::

:::step{type=recap}
You can now:

- build a complete LangChain4j application in Spring Boot: model, memory, tools, RAG, guardrails and a listener;
- let `@AiService` wire beans automatically, and know which bean becomes which feature;
- return answers with their sources using `Result<String>`;
- test features together, and read the cost of a whole conversation.

That is the end of the course. You started with a single neuron in chapter 2; Setu now answers passengers from the
railway's own rules, with tools, memory and guardrails, and can tell you what every answer cost. Well done.

:::photo{src="/lesson-images/langchain4j/l4j-30-notes.webp" alt="Handwritten notes titled Setu goes live, one Spring Boot app with every piece of the course: an AiService joins the model, memory, tools, the rule book and guardrails, and POST /chat returns the answer and the rule-book files it came from; question, rule book pieces added, input guardrail, model and tools, answer and sources; 4 model calls for 3 answers at 1,968 tokens in; about 1.30 dollars a day for 10,000 questions; the old guard refused a 59-character question; test features together, not only alone" ai="true"}
One page of notes for this chapter. (Its tokens and its bill are from an older model; today's are in "Setu, live".)
:::
:::

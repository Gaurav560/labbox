:::step{type=story title="The same twenty questions, every day"}
The **Deccan Science Museum** in Pune has five galleries, a planetarium dome, a Foucault pendulum that proves the
Earth turns, and about forty thousand visitors a month. Most of them, at some point, walk up to the front desk and
ask a question. When does the planetarium show start? Where is the pendulum? Is it open on Monday? Can you explain
this to my seven-year-old?

The two people at the desk are brilliant, and exhausted: they answer the same twenty questions all day, and the
interesting ones ("why does the pendulum turn?") get the least time. The museum wants a guide on its website and on
a screen in the lobby, one that never gets tired, explains science at any level, and knows the museum.

You are going to build it. Its name is **Atlas**, and it is a Spring Boot application that talks to a **large
language model**, the kind of AI behind ChatGPT. By the end of this course Atlas will answer from the museum's own
exhibit cards, call your Java code to check opening hours and show times, remember a visitor's conversation, refuse
to be tricked, stream its answers, and tell you what every answer cost.

The Deccan Science Museum is imaginary, but places like it are real: this is the garden of the Nehru Science Centre in
Mumbai, where a bust of Yuri Gagarin stands among banners about space travel. Places like this are exactly where a
patient, knowledgeable guide turns a visit into an adventure.

:::photo{src="/lesson-images/spring-ai/science-centre.webp" alt="A bust of Yuri Gagarin on a black plinth in a garden, between tall banners about space travel, at the Nehru Science Centre in Mumbai" credit="Viraj" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Nehru_Science_Centre16.JPG"}
At the Nehru Science Centre, Mumbai.
:::

:::mission
Connect Atlas to a language model: one Spring endpoint that sends a visitor's question to the model and returns its
answer.
:::
:::

:::step{type=concept title="What a language model is, in plain words"}
A **large language model** (LLM) is a program that has read an enormous amount of text and learned one skill
extremely well: **given some text, predict what comes next**. Ask "The capital of France is" and it continues
"Paris". Ask a whole question, and it continues with an answer, one small piece at a time.

Those small pieces are called **tokens**. A token is a word or a part of a word, and the program that cuts text into
tokens is called a **tokenizer**. We asked this course's model to repeat a few words and to list the tokens it used:
"planetarium" is two tokens, `planet` and `arium`; "the" is one; "Foucault pendulum" is five. In ordinary English text,
100 words come to about 125 tokens. Tokens matter because they are how models are **measured and priced**: you pay for
the tokens you send and the tokens you get back.

Four facts about LLMs shape everything in this course:

| Fact | What it means for Atlas |
|---|---|
| It predicts likely text, it does not look things up | It can sound sure and be wrong. It does not know your museum unless you tell it. |
| It has no memory between calls | Every call starts from nothing. To hold a conversation, you send the history again (chapter 6). |
| Its answers vary | The same question can get a different answer each time (chapter 3 controls this). |
| It costs money and time per token | Long questions and long answers are slower and dearer (chapters 3 and 18). |

The model does not run on your lab machine: it runs on big servers at a company like **OpenAI**, and you use it the
way you use any web service, by sending an HTTP request and reading the JSON that comes back. Atlas will be a normal
Spring Boot app that, inside some of its endpoints, calls that service.

**Check yourself:** why can Atlas not answer "When does the planetarium show start?" correctly yet? (The model has
never seen the museum's timetable. It predicts text; it cannot know facts nobody gave it.)
:::

:::step{type=history title="From ELIZA to Spring AI"}
People have wanted to talk to computers in plain language for as long as there have been computers.

:::before{title="Before language models"}
In **1966** Joseph Weizenbaum at MIT wrote **ELIZA**, a program that imitated a therapist by turning your sentences
back into questions ("I feel tired." "Why do you feel tired?"). It understood nothing, yet people confided in it, which
alarmed its own author. For fifty years, chatbots worked the same way underneath: hand-written rules, keywords and
decision trees. Every question nobody had planned for got "Sorry, I did not understand that."
:::

This is Joseph Weizenbaum, ELIZA's creator, who spent the rest of his life asking what computers should and should not
be trusted to do.

:::photo{src="/lesson-images/spring-ai/weizenbaum.webp" alt="Joseph Weizenbaum in 1982, with grey hair, glasses and a moustache, in a dark jacket" credit="Rochester Institute of Technology" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Weizenbaum_1982.jpg"}
Joseph Weizenbaum, who wrote ELIZA in 1966.
:::

Here is ELIZA at work, in a modern re-creation of the program. Notice how every answer is built from the visitor's own
words: "my boyfriend made me come here" becomes "your boyfriend made you come here".

:::photo{src="/lesson-images/spring-ai/eliza.webp" alt="A black terminal screen showing a conversation with ELIZA, which answers each sentence with a question built from the user's words" credit="Unknown author (re-creation by Norbert Landsteiner)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:ELIZA_conversation.png"}
A conversation with ELIZA, re-created.
:::

In **2017** eight researchers at Google published a paper with a confident title, **"Attention Is All You Need"**. It
described the **transformer**, a way for a neural network to look at every word of a text at once and weigh how
much each one matters to the others. Transformers trained on huge amounts of text turned out to be astonishingly good
at continuing it. OpenAI's **GPT-3** (2020) wrote whole essays; on **30 November 2022** OpenAI opened **ChatGPT** to the
public, and it reached a hundred million users in about two months, faster than any app before it.

:::solved
**Language as an API.** Today a model that can explain, summarise, translate and plan is one HTTP call away. Every
company suddenly wanted it inside its own applications, and most of those applications are written in Java. In 2023
Mark Pollack and Christian Tzolov at the Spring team started **Spring AI**: the same idea Spring applied to databases
(JDBC, Spring Data) applied to AI. One Java API, `ChatClient`, works with OpenAI, Anthropic, Google, Mistral, local
models and more, so your code does not depend on one company.
:::

:::timeline
- **1966** ELIZA, the first famous chatbot, built from hand-written rules.
- **2017** Google's transformer paper, "Attention Is All You Need".
- **2020** GPT-3 shows that a big enough transformer can write almost anything.
- **2022** ChatGPT opens to the public on 30 November.
- **2023** Spring AI begins, as an experiment in the Spring team.
- **2025** Spring AI 1.0, the first stable release, in May.
- **2026** Spring AI 2.0 on Spring Boot 4, in June; in November Spring AI 2.1, the version this course uses.
:::

:::usedby{title="Used for"}
- Customer and visitor help desks
- Search that understands questions
- Summaries of long documents
- Assistants inside existing apps
- Turning text into structured data
:::

:::usedby{title="Used by"}
- Banks and insurers on the JVM
- Retail and travel booking sites
- Internal tools at large companies
- Startups building AI features
:::

:::funfact
ELIZA's most famous script, DOCTOR, was so convincing that Weizenbaum's own secretary asked him to leave the room
while she "talked" to it, although she had watched him write the program.
:::
:::

:::step{type=concept title="How Atlas reaches the model"}
Here is the journey of one question, which you will build in this chapter:

:::diagram{name="ai-request-flow"}
One real question from this chapter's app, step by step, with the numbers from the gateway's log.
:::

1. A visitor's browser calls Atlas: `GET /ask?q=When is the show?`.
2. Atlas's controller uses Spring AI's **`ChatClient`** to build a **prompt** (the text sent to the model).
3. Spring AI turns it into an HTTP request in OpenAI's format and sends it.
4. In LabBox, it goes to the **LabBox gateway**, which holds the real OpenAI key, checks your daily budget and logs
   the call, then forwards it to OpenAI. (In a company, the same job is done by an "AI gateway" or by putting the key
   in a secret store. The rule is the same: **an API key never goes into your code.**)
5. The answer comes back as JSON; Spring AI reads it; your controller returns the text.

Open `01-why-ai/src/main/resources/application.properties`. Three lines connect Spring AI to the gateway:

```properties
spring.ai.openai.base-url=${OPENAI_BASE_URL}
spring.ai.openai.api-key=${OPENAI_API_KEY}
spring.ai.openai.chat.model=gpt-4o
```

`${OPENAI_BASE_URL}` means "the value of the environment variable OPENAI_BASE_URL". Your lab machine already has
both variables set: the gateway's address, and a key that works only at the gateway, only for you, only in this
course. The third line names the **model**. Hold that thought: it is not right yet.

(In older projects, and in many articles, this property is called `spring.ai.openai.chat.options.model`. Since Spring AI
2.0 that longer name is marked as deprecated: it still works today, and it will be removed one day, so new code uses the
short one.)
:::

:::step{type=example title="Worked example: one call, line by line" file="01-why-ai/src/main/java/com/atlas/AskController.java" line="14"}
Open `AskController.java`. Spring Boot has already created a `ChatClient.Builder` for you (the starter
`spring-ai-starter-model-openai` in the `pom.xml` did that), and the constructor builds a `ChatClient` from it:

```java
public AskController(ChatClient.Builder builder) {
    this.chat = builder.build();
}
```

Asking the model something is one fluent chain. Read it aloud, as a sentence:

```java
String answer = chat.prompt()        // start a new prompt
        .user("What is a comet?")    // the visitor's message
        .call()                      // the whole answer at once, please
        .content();                  // send it, wait, and give me the text
```

1. `prompt()` starts building a request.
2. `.user(...)` adds a **user message**: what the person asked. (Chapter 2 adds a second kind, the system message.)
3. `.call()` chooses the **blocking** way: one request, one complete answer. (Chapter 4 streams instead.)
4. `.content()` asks for the text. Only now does Spring AI send the request; your code waits here until the model has
   finished, and gets the answer as a `String`. (Chapter 3 shows what else comes back.)

Nothing here mentions OpenAI. Switch the starter in the `pom.xml` to another provider, and this code stays exactly the
same.
:::

:::step{type=task task=first_call title="Your turn: connect /ask to the model" file="01-why-ai/src/main/java/com/atlas/AskController.java" line="20"}
In `AskController.java`, make `GET /ask?q=...` pass the visitor's question to the model and give back the model's
answer, instead of the placeholder text.

- The question is in the parameter `q`. It has to reach the model word for word, as the user message, and only once: every
  call costs money.
- Use the `ChatClient` that the constructor keeps in the field `chat`.
- The method returns a `String`: the text of the answer and nothing around it.

The chain of the worked example does almost all of this. Decide what changes in it when the question is no longer
fixed, and how the answer gets back to the visitor.

The usual slips:

- A word in quotes where the variable belongs: the model then receives the letter q, not the visitor's question.
- Leaving out `.call()`: the code does not compile. `.content()` exists only after you have chosen how to call the
  model.

Then start the app in Terminal 1:

```bash run
cd /workspace/01-why-ai && mvn -q -o spring-boot:run
```

`mvn spring-boot:run` compiles the project and starts it. (`-q` prints less. `-o` means offline: every library is
already in your lab machine.) The app is ready when the log ends with `Started AtlasApplication`, and it keeps
running, so leave this terminal open. Open a second one with the **+**, and ask Atlas something there:

```bash run
curl -sS "localhost:8080/ask?q=Hello%2C%20who%20are%20you%3F"; echo
```

`curl` sends the request and prints the answer. (`-sS` hides its progress meter and still shows errors: "Failed to connect
to localhost port 8080" always means that the app is not running yet. Spaces and some signs cannot travel in a web address
as they are: `%2C` stands for the comma, `%20` for a space and `%3F` for the question mark.)

You will see a 500 error for now: read the app's log in Terminal 1, and the next step explains it. Press **Check**: it tests your
code with a pretend model, so it does not need the next step.
:::

:::step{type=try title="The model's name"}
When you run `/ask` with the starter's settings, the app's log shows why it failed:

```text
Request processing failed: com.openai.errors.BadRequestException: 400: Unknown model 'gpt-4o'.
Labs use model aliases: ai-chat, ai-embed, lab-chat, lab-chat-smart, lab-code, lab-embed.
```

(The log prints it on one long line.) The gateway refused the request. It gives the labs a short list of **aliases**,
names that it maps to a real model. This course's chat model is **`ai-chat`** (behind it is OpenAI's `gpt-6-luna`: fast,
cheap and capable), and its embedding model, which you will meet in chapter 11, is `ai-embed`. The `lab-...` names
belong to other parts of LabBox.

Aliases are a good habit in real companies too: the code says what it needs ("the chat model"), and one setting
decides which real model that is today. This course is an example. It was written with an older model, `gpt-4o-mini`,
which OpenAI switches off in January 2027. The new model came in behind the same alias, and not one line of Atlas had to
change for that. The answers did change, and some prompts had to be tested and improved: you will meet such places in
the coming chapters.
:::

:::step{type=task task=model_alias title="Your turn: the right model" file="01-why-ai/src/main/resources/application.properties" line="8"}
In `application.properties`, give Atlas a model that the gateway knows: this course's alias for its chat model. The
gateway's message lists the names, and the step before this one says which of them is yours.

The usual slip: the real model's name, `gpt-6-luna`. We tried it: the gateway refuses that too ("Unknown model
'gpt-6-luna'. Labs use model aliases: ..."). Only an alias works. Quotes around the name and a space after it count as
part of the name, so leave them out.

A running app does not notice a changed file. In Terminal 1, stop it with **Ctrl+C** and start it again (the arrow-up
key brings the command back):

```bash run
cd /workspace/01-why-ai && mvn -q -o spring-boot:run
```

Then ask again in Terminal 2:

```bash run
curl -sS "localhost:8080/ask?q=Hello%2C%20who%20are%20you%3F"; echo
```

This time a real model answers. Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
You ask Atlas "What is a black hole?" twice in a row. What do you get?
:::
- [ ] The same answer, word for word: the same input always gives a computer the same output
- [ ] An error the second time, because the model remembers that it has already answered this
- [x] Two answers that say similar things in different words
:::explain
The model picks each next token with a little randomness, so the wording changes from call to call. And it remembers
nothing between calls: the second call is as new to it as the first. The next step tries it.
:::
:::

:::step{type=try title="Atlas's first words"}
Here is what Atlas said when we asked who it is:

```text
$ curl -sS "localhost:8080/ask?q=Hello%2C%20who%20are%20you%3F"; echo
Hello! I’m ChatGPT, an AI assistant. How can I help you today?
```

It works, and it is not Atlas yet: it introduces itself as ChatGPT, because nobody told it otherwise. Now ask it a
science question, twice:

```bash run
for i in 1 2; do curl -sS "localhost:8080/ask?q=What%20is%20a%20black%20hole%3F"; echo; echo "----"; done
```

In our run both answers began with the same sentence, which says what a black hole is. Then they went on like this:

```text
Black holes can form when very massive stars collapse at the end of their lives. They can also grow by pulling in gas, stars, and other matter. We can’t see a black hole directly, but astronomers detect it through its effects on nearby matter and light.
----
Most black holes form when very massive stars collapse at the end of their lives. They can also grow by pulling in gas, dust, and other objects. Although black holes themselves don’t emit light, astronomers detect them by observing how they affect nearby stars and gas, or by measuring gravitational waves from collisions.
```

Both are good answers, and they are not yet right for the lobby. They know nothing about the museum. They are never
quite the same. And a few words more in the question change the length completely: asked "Explain black holes in
detail", the model wrote headings, lists and even formulas for more than eight seconds, until it reached 1,024 tokens,
the most that the LabBox gateway allows for one answer, and stopped in the middle of a sentence.

Chapters 2 and 3 fix all of this. Your own answers will be worded differently from these: that is the nature of the
model.
:::

:::step{type=concept title="What it costs, how long it takes, and where it runs"}
Every answer costs money and time, so engineers estimate both before they ship. The price list for this course's model
(`gpt-6-luna`, in December 2026) is **$0.10 per million input tokens** and **$0.50 per million output tokens**.

| Example | Tokens | Cost |
|---|---|---|
| A black hole answer like the ones above (measured) | 12 in, 98 out | $0.00005 |
| "Explain black holes in detail" (measured) | 11 in, 1,024 out | $0.00051 |
| A short answer from the finished guide of chapter 2 | about 100 in, 60 out | $0.00004 |
| 40,000 visitors a month, 3 short answers each | 12 million in, 7.2 million out | about $5 a month |
| The same visitors, with detailed answers of 1,024 tokens | 1.3 million in, 123 million out | about $62 a month |

In the third row the question is short too. The 100 tokens in are mostly the rules that chapter 2 sends along with every
question.

The arithmetic for that row: 100 tokens x $0.10 per million is $0.00001, and 60 x $0.50 per million is $0.00003;
together $0.00004. The monthly rows are 40,000 x 3 = 120,000 answers.

Cheap, and yet the length of the answers alone changes the bill twelve times over. Larger models often cost ten times as
much per token or more, so the same choices matter far more there.

**Time** matters even more to a person waiting at a screen. The black hole answers took about 2 seconds each, the
detailed one 8.3 seconds (speeds vary with the model and the load). Short answers (chapter 2), a cap on length
(chapter 3) and streaming (chapter 4) are how Atlas stays quick.

**The same app on your own computer.** Your lab machine reaches only the LabBox gateway. At home you decide where the
model runs. No line of Java changes, only `application.properties`:

| Property | OpenAI, with your own key | An open model on your own computer |
|---|---|---|
| `spring.ai.openai.base-url` | leave the line out | `http://localhost:11434/v1` |
| `spring.ai.openai.api-key` | `${OPENAI_API_KEY}`, set in your environment | any word, nobody checks it |
| `spring.ai.openai.chat.model` | `gpt-6-luna` | `qwen3:1.7b` |
| `spring.ai.openai.chat.reasoning-effort` | `none` | `none` |
| What you pay | the prices above, to OpenAI | nothing for a token: your computer does the work |

(The gateway adds `none` for you in this lab. It means: answer at once, without thinking first. Chapter 3 explains it.)
Take the chapter's `pom.xml` and its folder `src` with you. You need Java 25 and Maven. Start with `mvn spring-boot:run`,
without the `-o`, because at home Maven has to download the libraries once.

For the last column you also need **Ollama**, a free program that runs open models (models whose files anybody may
download) and answers in OpenAI's format. Install it from ollama.com/download, then fetch a small model of 1.4 GB:

```bash
ollama pull qwen3:1.7b
```

From then on, nothing that you ask leaves your computer. We ran this chapter's app that way in December 2026 (Ollama
0.12.6, a laptop, no graphics card). The greeting took 3.4 seconds, and an answer about black holes 21, with the
processor busy all the time. A small model also invents more. We asked what a ticket for the Deccan Science Museum
costs. It wrote a whole price list that it cannot know, with "₹200 (for adults)" at the top. The real price is 120
rupees.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Atlas read the API key from the environment variable `OPENAI_API_KEY` instead of having it written in
`application.properties`?
:::
- [x] A key in a file ends up in Git, in logs and in other people's hands
- [ ] Spring AI reads keys from environment variables only, never from a properties file
- [ ] The calls are faster, because Spring does not have to open a file for each of them
:::explain
Leaked API keys are found by bots within minutes of being pushed to a public repository, and someone else's usage
lands on your bill. Keep keys in the environment or a secret store, never in the code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In `chat.prompt().user(q).call().content()`, what does `.call()` choose?
:::
- [ ] The cheaper way: an answer that costs fewer tokens than usual
- [x] The blocking way: your code waits for the complete answer
- [ ] The quick way: the first words come back while the rest is written
:::explain
`.call()` means one request and one complete answer; `.content()` then sends it, waits, and returns the text. Chapter
4's `.stream()` is the other choice: it hands over the words as they are written, for the same price.
:::
:::

:::step{type=deep-dive title="Go deeper: what really travels over the wire"}
Spring AI hides the HTTP, but it is worth seeing once. For `/ask?q=Hello`, the request Spring AI sends looks like
this (OpenAI's "chat completions" format, which most providers and gateways now accept):

```json
{"messages":[{"content":"Hello","role":"user"}],"model":"ai-chat"}
```

The answer comes back as JSON too, with the text in `choices[0].message.content`, plus a `usage` block that counts the
tokens. Spring AI 2 uses OpenAI's own Java library underneath to send the request.

You can look at both. `lab requests` in a terminal lists your last calls with their tokens, time and cost, and
`lab requests --last` shows the whole last request and its answer. The request there has one more field,
`"max_tokens": 1024`: the LabBox gateway adds this cap when the app sets none of its own.

**Why a framework at all?** You could send that JSON yourself with `RestClient`. Spring AI earns its place when you
need more than one call: switching providers, conversation memory, tools, retrieval, structured output, retries,
metrics. Each is a few lines with Spring AI and a small project without it.

**Open models in a company.** Models such as Qwen, Gemma, Llama and Mistral can also run on a company's own servers. That
costs hardware instead of tokens, and the data stays in the house. Larger ones answer much better than the small one
above, and they need a graphics card with a lot of memory.
:::

:::step{type=recap}
You can now:

- explain what a large language model is (it predicts the next token), and its four big limits: no knowledge of
  your data, no memory, varying answers, cost per token;
- tell the story from ELIZA (1966) and the transformer (2017) to ChatGPT (2022) and Spring AI;
- configure Spring AI with a base URL, a key from the environment, and a model alias;
- call a model with `chat.prompt().user(q).call().content()`, and estimate what answers cost;
- run the same app on your own computer, with your own OpenAI key or with an open model in Ollama.

Next, chapter 2: a system prompt that turns a general model into Atlas, the museum's guide.

:::photo{src="/lesson-images/spring-ai/springai-01-notes.webp" alt="Sketchnote, Your first AI call (Spring AI and a language model): A language model predicts the next token. Atlas sends it the visitor's question and returns the answer. The flow: GET /ask?q=..., ChatClient prompt, LabBox gateway, Model: ai-chat, Answer text. What we measured: planetarium = 2 tokens, planet + arium; 449 tokens took 6.7 seconds; long answers made the bill 5 times bigger; keys live in the environment, never in code." ai="true"}
One page of notes for this chapter. (The seconds and the "5 times" on it were measured with the older model; the lesson
above has today's numbers.)
:::
:::

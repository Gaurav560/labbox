:::step{type=story title="A model in the station office"}
Two requests reach Setu's team in the same week. Legal asks whether passenger messages could stay on Sahyadri Rail's
own servers instead of going to a provider abroad. Finance asks why a "Hi!" costs the same model as a two-paragraph
complaint about a missed connection.

Both have answers in LangChain4j. **Open-weight models** (chapter 11) can run on your own machine with **Ollama**,
behind the same `ChatModel` interface. And a **routing model** can send each request to the model that fits it: a
small, cheap one for greetings, a capable one for the hard questions. Both are just more `ChatModel`s, so nothing else
in Setu changes.

:::mission
Build a chat model for a local Ollama server, then a routing model that sends short messages to a small model and long
ones to a large one.
:::
:::

:::step{type=history title="Large language models on a laptop"}
:::before{title="Data-centre only"}
In early 2023 running a large language model meant renting graphics cards with tens of gigabytes of memory. The
largest of Meta's LLaMA models, released to researchers in **February 2023**, had 65 billion parameters: about 130 GB of
memory for the weights alone, at 16 bits each.
:::

In **March 2023** Georgi Gerganov released **llama.cpp**, which ran LLaMA on an ordinary computer's CPU by
**quantising** the weights: storing each parameter in 4 bits instead of 16, at a small cost in quality. Within months
people ran capable models on laptops and phones. **Ollama**, launched in **2023**, wrapped the same idea in a simple
tool: `ollama pull`, `ollama run`, and a local API on port 11434. Open-weight model families followed fast, from Meta
(Llama), Mistral, Alibaba (Qwen), Google (Gemma) and DeepSeek, many in sizes from half a billion parameters to hundreds
of billions.

:::solved
**Your machine, your data.** A local model sends nothing outside your network and has no per-token bill. The costs
move elsewhere: hardware, memory, and answers that are noticeably weaker for small models.
:::

:::timeline
- **2023** LLaMA (February), llama.cpp (March), Ollama.
- **2024** Llama 3, Qwen 2.5, Gemma 2: strong small open models.
- **2025** Reasoning models with open weights.
:::
:::

:::step{type=concept title="Same interface, different engine" file="24-local-models/src/main/java/com/setu/Local.java" line="14-18"}
`OllamaChatModel` lives in its own module, `langchain4j-ollama`, and is built like every other model:

```java
ChatModel local = OllamaChatModel.builder()
        .baseUrl("http://localhost:11434")   // where Ollama listens
        .modelName("qwen2.5:0.5b")            // a model pulled with: ollama pull qwen2.5:0.5b
        .temperature(0.0)
        .build();
```

There is no API key: the server is yours. It speaks Ollama's own API (`/api/chat`), not OpenAI's, which is why it has
its own LangChain4j module; your code sees only `ChatModel`, so AI Services, memory, tools and RAG all work the same.

Choosing a local model is a trade-off you measure, not guess:

| Model size | Memory needed (4-bit, roughly) | Typical use |
|---|---|---|
| 0.5 to 3 billion parameters | 0.5 to 2.5 GB | Classification, routing, short extraction; weak at explanations |
| 7 to 14 billion | 5 to 10 GB | Decent chat and RAG on one good machine |
| 70 billion and more | 40 GB and more | Close to hosted models, on serious hardware |

Your lab machine has no Ollama server (models need gigabytes of memory per learner). So `Setu.java` skips the local
part unless the environment variable `OLLAMA_URL` is set, and Check uses a stand-in for Ollama's API. What a local model
answered is shown further down; that part was captured on a laptop with Ollama 0.12.6 and Qwen 2.5 0.5B, a download of
397 MB.
:::

:::step{type=task task=ollama_model title="Your turn: a local model" file="24-local-models/src/main/java/com/setu/Local.java" line="14-18"}
`Local.ollama(baseUrl, modelName)` returns `null`. Make it return a chat model that

- talks to the Ollama server at `baseUrl`,
- uses the model named `modelName`,
- answers as steadily as possible: temperature zero.

Use the two parameters, not fixed texts: Setu may move to another server or another model without a change in this class.

The usual slip, if you run Ollama yourself: an address in the style of OpenAI, such as `http://localhost:11434/v1`. Under
`/v1`, Ollama offers a copy of OpenAI's API, but `OllamaChatModel` speaks Ollama's own API from the server's root. The call
then ends with `404 page not found`. Give the root, `http://localhost:11434`.

Press **Check**. (Nothing of this can be run in the lab machine: it has no Ollama server.)
:::

:::step{type=concept title="Routing: the right model for each request" file="24-local-models/src/main/java/com/setu/Local.java" line="20-27"}
A `RoutingChatModel` is a `ChatModel` that forwards each request to one of several **routes**, as decided by a **router**.
(It is marked `@Experimental` in LangChain4j 1.25, so its methods may still change.) Here is one of another team, only to
read. Their passengers write in English, Hindi and Marathi, and one of their two models is better at the last two:

```java
ChatModel desk = RoutingChatModel.builder()
        .route("english", "messages in English", englishModel)
        .route("devanagari", "messages in Hindi or Marathi", indianLanguagesModel)
        .router(request -> ChatModelRoutingResult.route(
                hasDevanagari(request.chatRequest()) ? "devanagari" : "english"))
        .defaultRoute("devanagari")
        .build();
```

1. Each **route** has a name, a description and a model.
2. The **router** is a small function. It gets the request and returns the name of a route. This one is a plain rule:
   `hasDevanagari` is a method of that team, which looks for a letter of the Devanagari script in the message.
3. The **default route** is used when a router returns `ChatModelRoutingResult.defaultRoute()`, its way of saying "I
   cannot decide". Make it the safe one, the more capable model. It is not a safety net for mistakes: a router that throws an
   exception, or names a route that does not exist, stops the call with an error.

A rule is free and predictable. LangChain4j also has `DecisionModelChatModelRouter`, which asks a small, cheap
**decision model** to choose the route from the descriptions. That is useful when "hard" cannot be seen from the outside.
Because a `RoutingChatModel` is itself a `ChatModel`, you can pass it to `AiServices`, and nothing else in Setu knows that
routing exists.
:::

:::step{type=task task=routing_model title="Your turn: route by length" file="24-local-models/src/main/java/com/setu/Local.java" line="20-27"}
`Local.routing(small, large)` sends every message to the large model. Return a model that chooses:

| Route | For | Model | When |
|---|---|---|---|
| `simple` | greetings and short questions | `small` | up to 120 characters |
| `complex` | long questions and complaints | `large` | more than 120 characters |

- Exactly 120 characters is still simple.
- When a router cannot decide, the complex route answers.
- `lastLength(...)` below counts the characters of the passenger's last message. It wants the chat request, which the router's
  `request` holds.

The usual slip: a name in the router that differs from the name of the route, such as `"Complex"`. The names are compared
exactly. "Hi!" still works, and the complaint stops the program with
`The router selected the unknown route 'Complex'. Available routes: [simple, complex]`.

Now run it:

```bash run
cd /workspace/24-local-models && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="A small local model, and two routes"}
The run in your lab skips the local model and shows the two routes. One real run (your words will differ; the long answer is
shortened here, `[...]` marks what is left out):

```text
No OLLAMA_URL: skipping the local model (no Ollama server in this lab).

> Hi!
(simple route) Hi! How can I help?

> Last Sunday the Konkan Breeze stopped for two hours near Karjat in heavy rain, nobody told us why, and we missed our connection to Ratnagiri. What should we have done, and can we get anything back?
(complex route) [...] What you should do, and whether you can recover any money, depends on whether the Konkan Breeze and your Ratnagiri train were on one through ticket or on separate tickets.
[...]
- If these were **separate tickets**, Indian Railways generally does not automatically refund the missed onward ticket just because the first train was delayed. [...]
```

:::diagram{name="l4j-routing"}
The limits each route really sent, and the tokens it used, from the gateway's log.
:::

`Setu.java` prints the name of the route from its own length test. The gateway's log is the proof that the router agreed:

| Message | Limit sent | Tokens in | Tokens out, four runs |
|---|---|---|---|
| "Hi!" (3 characters) | 60 | 8 | 12, 12, 12, 12 |
| the complaint (196 characters) | 400 | 51 | 375, 367, 400, 391 |

The run with 400 tokens out was cut in the middle of a sentence: it had reached the limit (chapter 10). In a real
deployment the simple route would go to a cheaper model, or to a local one, and most greetings would never touch the
expensive model.

Now read the long answer with a passenger's eyes. It speaks of **Indian Railways**. So did every other run: they named that
railway's help line, its complaint app or its booking site. Nobody had mentioned Indian Railways, and Sahyadri Rail has its own
rules. The model had no rules to read, so it guessed the most likely railway. **Routing chooses a model; it does not give it
knowledge.** That is what chapter 23 was for.

And the local model? On a laptop with Ollama you start the same program with the server's address in front:
`OLLAMA_URL=http://localhost:11434 mvn -q compile exec:java`. Its first line there was:

```text
Local model: A hill railway is a type of railway that runs along hills or mountains, connecting different parts of the country.
```

It answered on the laptop's own processor and sent nothing to anyone. But the sentence is vague, and its last part is
not true of hill railways in general. A model with half a billion parameters is fine for sorting messages or for picking a
route. For explaining rules to passengers it is too weak; try one with 7 billion parameters or more.
:::

:::step{type=predict title="Guess first"}
:::question
You switch Setu from OpenAI to a local Ollama model. Which code changes?
:::
- [x] Only the place where the `ChatModel` is built
- [ ] Every AI Service and every tool
- [ ] The prompts, which must be written in Ollama's own format
:::explain
Everything depends on the `ChatModel` interface. Test the quality again, though: a prompt that works well with one model
may need another wording for a smaller one.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does quantisation do?
:::
- [ ] It removes some layers, so the model has fewer weights
- [ ] It makes the model answer with fewer tokens
- [x] It stores each weight with fewer bits
:::explain
Weights of 4 bits need a quarter of the memory of weights of 16 bits, at a small cost in quality. That is what put large
language models on laptops. The number of weights and the length of the answers stay as they are.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is the default route the complex one?
:::
- [ ] A default route must be the last one that was added to the builder
- [x] When the router cannot decide, the capable model is the safer choice
- [ ] The complex route is cheaper for messages that nobody can classify
:::explain
A wrong answer to a hard question costs more than a few extra tokens on an easy one.
:::
:::

:::step{type=deep-dive title="Go deeper: running models yourself"}
**OpenAI-compatible servers.** Ollama, vLLM and others also offer an OpenAI-compatible endpoint, so `OpenAiChatModel`
with a different base URL works too; the dedicated `OllamaChatModel` exposes Ollama-specific options.

**Serving many users.** Ollama suits one machine. For many concurrent users, servers like vLLM batch requests on GPUs
far more efficiently.

**Decision models.** `DecisionModelChatModelRouter` asks a small decision model to pick the route. Its
`minProbability(...)` sets how sure it must be, and `fallbackStrategy(FallbackStrategy.DEFAULT_ROUTE)` sends unsure
cases to the default route (`FAIL` throws an exception instead).

**Measure before you route.** Log which route each request took and compare quality and cost per route with a golden
set of questions (chapter 26); a router that sends hard questions to a weak model saves money and loses passengers.
:::

:::step{type=recap}
You can now:

- explain open-weight models, quantisation and Ollama, and their trade-offs;
- build an `OllamaChatModel` behind the same `ChatModel` interface;
- route requests between models with `RoutingChatModel`, a router and a default route;
- judge a model's quality from its real answers, not its name.

That is the end of Part 4. Next, chapter 25: guardrails. Checks before and after the model that keep Setu safe.

:::photo{src="/lesson-images/langchain4j/l4j-24-notes.webp" alt="Handwritten notes titled Local models and routing: Ollama runs an open model on your own machine behind the same ChatModel, and a RoutingChatModel sends each message to one of several models chosen by a router; message, router counts its characters, picks simple or complex, that route model answers, the caller sees one ChatModel; Qwen 2.5 0.5B is 397 MB and gives vague answers; Hi used 9 tokens in and 9 out; the complaint used 274 tokens out and guessed a railway; an unknown route name is an error, not the default" ai="true"}
One page of notes for this chapter. (Its token counts are from an older model. Today "Hi!" takes 8 tokens in and 12 out.)
:::
:::

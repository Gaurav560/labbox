:::step{type=story title="The first bill"}
Atlas has been on the lobby screen for a week, in a trial. Then the museum's accountant forwards the first invoice from
the AI provider and asks two questions: "What does one answer cost? And what will it cost in May, when the schools
come?" The director adds a third: "Some children said it was slow. Is it?"

Nobody could answer. Atlas worked, but nobody was measuring it. Every service in production needs three numbers you
can see at any time: **how much** it costs, **how fast** it is, and **how often** it fails. For AI features the first
one matters more than usual, because every answer has a price.

Electricity has the same problem, and the answer has turned in every house for over a century: a meter, counting
every unit as it is used.

:::photo{src="/lesson-images/spring-ai/kwh-meter.webp" alt="The opened mechanism of an old electricity meter: coils, an aluminium disc and a row of small dials counting kilowatt-hours, with numbered labels" credit="Ali@gwc.org.uk" license="CC BY-SA 2.5" source="https://commons.wikimedia.org/wiki/File:ElectricityMeterMechanism.jpg"}
Inside an electricity meter: a spinning disc turns the dials that count every kilowatt-hour.
:::

:::mission
Put a meter on Atlas: the tokens and price of every answer, and the AI metrics Spring AI records, on a web endpoint.
:::
:::

:::step{type=concept title="Where the money goes"}
You have seen the pieces of an answer's cost in chapters 3, 7, 14 and 15. Together:

| Part of the request | Tokens (measured in this course) | Grows with |
|---|---|---|
| system prompt | 83 | your instructions |
| retrieved chunks (RAG) | up to 100 per chunk, and about 60 for the advisor's instructions | `topK` and chunk size |
| conversation history | everything kept by the session | the window (chapter 6) |
| tool descriptions | about 60 per tool (chapter 7: four tools added 253) | how many tools you offer |
| a photo | about 920 at 1024 x 768 pixels | its size (chapter 15) |
| the question | 5 to 30 | the visitor |
| **the answer** (output) | 30 to 180 | the prompt, the question, and `maxTokens` |

Input tokens are cheap: 0.10 dollars for a million with gpt-6-luna. Output tokens cost five times as much, 0.50 dollars for a million. So the
levers are: fewer chunks, a shorter window, fewer tools per call, smaller photos, and above all short answers. "At most three
short sentences" in Atlas's system prompt is a cost control too.
:::

:::step{type=example title="Worked example: from tokens to dollars" file="18-production/src/main/java/com/atlas/MeterController.java" line="18"}
You know the receipt from chapter 3. End the chain with `chatResponse()` instead of `content()`, and the metadata of the response holds the
**usage**: how many tokens the model read, and how many it wrote. The provider itself counts them, so they are exactly what you are billed
for.

New here is the price. Providers give it **for a million tokens**. An example with a single price: in chapter 14 every question was embedded
before the search. The embedding model costs 0.02 dollars for a million tokens, and the question "How much is a ticket for an adult?" has 7:

```java
static final double EMBEDDING_PER_MILLION = 0.02;

int tokens = 7;
double cost = tokens * EMBEDDING_PER_MILLION / 1_000_000;   // 0.00000014 dollars
```

1. `1_000_000` is one million. Java ignores the underscores. They are there for your eyes.
2. First the price, then the division. `tokens * EMBEDDING_PER_MILLION` is a `double`, because the price is one, and a `double` keeps the
   digits after the point.
3. The other way round, `tokens / 1_000_000 * EMBEDDING_PER_MILLION`, gives 0. In the first division both numbers are whole numbers, and
   there Java cuts off everything after the point: `7 / 1_000_000` is 0.
:::

:::step{type=task task=answer_cost title="Your turn: the price of an answer" file="18-production/src/main/java/com/atlas/MeterController.java" line="43"}
In `18-production`, finish `GET /ask/metered?q=...`. It asks the model **once** and returns a `MeteredAnswer`:

- `answer` is the model's text;
- `promptTokens` and `completionTokens` are the two counts of the receipt;
- `costUsd` is the price of this answer in US dollars: the tokens in at their price, plus the tokens out at theirs. Both prices stand
  at the top of the class, `INPUT_PER_MILLION` and `OUTPUT_PER_MILLION`.

For 98 tokens in and 33 out, the cost is 0.0000263 dollars.

The usual slips:

- A cost of 0. Look at the third point of the example.
- Two calls for one question. The starter gets its text from `ask(q)`. If that call stays beside your new one, the visitor waits twice, you
  pay twice, and the tokens belong to another answer than the text.

(Does your file say 0.15 and 0.60? Then it is from before December 2026, and holds the prices of an older model. Change them to 0.10 and
0.50.)

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/18-production && mvn -q -o spring-boot:run
```

Then ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask/metered --data-urlencode "q=When are you open?" | jq .
```

Press **Check**.
:::

:::step{type=try title="What Atlas costs"}
Three questions, each with its meter:

```bash run
for q in "When are you open?" "Why is the sky blue?" "Tell me everything about the Moon, in as much detail as you can."; do echo "[$q]"; curl -sS -G localhost:8080/ask/metered --data-urlencode "q=$q" | jq .; done
```

Ours (your words and numbers will differ):

```text
[When are you open?]
{
  "answer": "I’m not sure of the museum’s current opening hours. Please check with the Deccan Science Museum directly before visiting.",
  "promptTokens": 98,
  "completionTokens": 27,
  "costUsd": 0.0000233
}
[Why is the sky blue?]
{
  "answer": "The sky looks blue because air scatters blue sunlight more than most other colors. That scattered blue light reaches our eyes from all across the sky.",
  "promptTokens": 99,
  "completionTokens": 32,
  "costUsd": 0.0000259
}
[Tell me everything about the Moon, in as much detail as you can.]
{
  "answer": "The Moon is Earth’s only natural satellite, about 3,475 km wide and roughly 384,000 km away on average. Its gravity drives much of Earth’s ocean tides, and its phases happen as we see changing amounts of its sunlit half.\n\nIts surface has dusty plains, mountains, craters, and ancient lava flows; it has almost no air or liquid water on the surface. The Moon formed about 4.5 billion years ago, likely after a huge impact with early Earth. People first walked on it during NASA’s Apollo 11 mission in 1969. As your museum guide, I can also explain a Moon topic in more detail.",
  "promptTokens": 108,
  "completionTokens": 137,
  "costUsd": 0.0000793
}
```

(A price may end in a long tail, such as `0.000023800000000000003`. That is no mistake of yours: a `double` cannot hold every decimal
fraction exactly. Round it when you show it to people. For real bills Java has `BigDecimal`.)

**The first two** cost about the same: some 100 tokens in, almost all of them the system prompt, and 30 out. That is about 0.0025 US
cents for an answer. (This Atlas has no cards and no tools, so "I'm not sure" is the honest answer to "When are you open?".)

**The third** cost three times as much. The number of tokens in hardly changed. The long answer made the difference. And look at it again: the system
prompt says "at most three short sentences", and these are six. We asked both ways, six times each. "Tell me about the Moon." took 31 to
59 tokens, and "everything about the Moon, in as much detail as you can" took 78 to 183. The visitor's wish weighed more than the rule in the
prompt. A rule in the prompt is a request, here too. The hard limit is `maxTokens` (chapter 3).

**For the accountant.** The average of the three answers is 0.0000428 dollars. In May the museum expects 2,000 visitors a day. If each of them
asks three questions, that is 6,000 answers and 26 cents a day: under 7 dollars for the 26 open days of the month. With three chunks from
chapter 14, each answer reads up to 360 tokens more, and the month costs about 12 dollars.

Language models are cheap for each answer. They become expensive through volume, long contexts, long answers, and loops.
:::

:::step{type=concept title="Speed"}
Visitors feel two different times:

| Time | Depends on | Levers |
|---|---|---|
| **until the first word** | the input size, the provider's load, the network | fewer input tokens, a nearby region |
| **until the last word** | mostly the output length: models write tokens one by one | shorter answers, `maxTokens`, a smaller model |

Streaming (chapter 4) does not make the answer faster, but it shows the first words early, and that is what people notice. In chapter 4
the first words came after 0.8 seconds, and the last after 1.8. Every extra step adds a whole model call: a question that needs a tool
takes two calls or more, a judge (chapter 16) is one more, and the agent workflows of chapter 19 are several.

The cheapest and fastest call is the one you do not make. If a hundred visitors a day ask "When are you open?", keep the first answer
and send the stored one again. That is **caching**. It suits answers that are the same for everybody, and you must throw them away when a card
changes. Compare the text of the questions, not only their meaning: chapter 11 showed how a semantic cache gives an adult the child's price. Better
still, the screen can show the opening hours without asking the model at all.
:::

:::step{type=concept title="Metrics: watching Atlas all day"}
The meter on one answer is useful. The director needs the totals, all day, every day. Spring Boot's way is **metrics**: numbers that
the app counts while it runs. A library called Micrometer records them, and **Spring Boot Actuator** shows them on web addresses, its
**endpoints**. Spring AI records metrics for every model call by itself. The names that start with `gen_ai` come from OpenTelemetry, a common
standard, so other tools know them too:

| Metric | Counts |
|---|---|
| `gen_ai.client.token.usage` | tokens, by model and by type (input, output) |
| `gen_ai.client.operation` | model calls: how many, how long they took, and which failed |
| `spring.ai.chat.client` | calls through `ChatClient` |
| `spring.ai.advisor` | each advisor's work, for example retrieval |

Actuator has many endpoints. Over the web it shows only `health`, unless you say otherwise in `application.properties`. This line, for example,
would open the endpoint `beans`, a list of all parts of the app:

```properties
management.endpoints.web.exposure.include=beans
```

The line names **every** endpoint that should be open, with commas between them. What it does not name is closed, even `health`.

In production the same numbers go to a monitoring system such as Prometheus, with a dashboard in Grafana, and an alert when the tokens per
hour jump.

:::diagram{name="ai-cost-meter"}
From one answer to the whole day: the usage, the price, and the metrics.
:::
:::

:::step{type=task task=ai_metrics title="Your turn: expose the metrics" file="18-production/src/main/resources/application.properties" line="11"}
Actuator is already in the `pom.xml` of `18-production`. In `application.properties`, open two of its endpoints to the web: `health` and
`metrics`.

Open only these two. There is a short form for all of them, `*`, but then anybody who finds the address can read how your app is built.

The usual slip: `management.endpoint.web...`, without the "s". Spring Boot does not know that name and does not complain. Only `health`
stays open, and `/actuator/metrics` answers 404.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/18-production && mvn -q -o spring-boot:run
```

Then ask one question, and read the first metric:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Why is the sky blue?"; echo; curl -sS localhost:8080/actuator/metrics/gen_ai.client.token.usage | jq .
```

Press **Check**.
:::

:::step{type=try title="The meter, all day"}
These are our numbers right after a start and the three questions from "What Atlas costs". Yours will differ: the counters begin at zero with every
start of the app, and count every question since then.

```bash run
curl -sS localhost:8080/actuator/metrics/gen_ai.client.token.usage | jq .
```

```text
{
  "availableTags": [
    {
      "tag": "gen_ai.operation.name",
      "values": [
        "chat"
      ]
    },
    {
      "tag": "gen_ai.response.model",
      "values": [
        "ai-chat"
      ]
    },
    {
      "tag": "gen_ai.request.model",
      "values": [
        "ai-chat"
      ]
    },
    {
      "tag": "gen_ai.token.type",
      "values": [
        "output",
        "input",
        "total"
      ]
    },
    {
      "tag": "gen_ai.system",
      "values": [
        "openai"
      ]
    }
  ],
  "description": "Measures number of input and output tokens used",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 1002.0
    }
  ],
  "name": "gen_ai.client.token.usage"
}
```

The `availableTags` say how the number can be split. Look at `gen_ai.token.type`: it has the values `input`, `output` and `total`. Ask for each of
them:

```bash run
for t in input output total; do echo "$t"; curl -sS "localhost:8080/actuator/metrics/gen_ai.client.token.usage?tag=gen_ai.token.type:$t" | jq -c .measurements; done
```

```text
input
[{"statistic":"COUNT","value":305.0}]
output
[{"statistic":"COUNT","value":196.0}]
total
[{"statistic":"COUNT","value":501.0}]
```

305 in (98 + 99 + 108), 196 out, 501 together. And the first command said 1002! Without a tag the endpoint adds up all three values, so every
token is counted twice. Always pick a type.

Now the director's question: is Atlas slow?

```bash run
curl -sS localhost:8080/actuator/metrics/gen_ai.client.operation | jq -c .measurements
```

```text
[{"statistic":"COUNT","value":3.0},{"statistic":"TOTAL_TIME","value":6.618282974},{"statistic":"MAX","value":2.791124186}]
```

Three calls took 6.6 seconds together. That is 2.2 seconds on average, and the slowest took 2.8. For a child in front of a screen that
is long. With the streaming of chapter 4 the first words would come after about one second.
:::

:::step{type=try title="Break it on purpose"}
The third number is how often Atlas **fails**. Its model runs on somebody else's computer. Sometimes that computer is busy, or the network is
down, or an answer takes too long. See what a failure looks like. Stop the app with **Ctrl+C**, and start it with a patience of only
0.3 seconds, too short for any answer:

```bash run
cd /workspace/18-production && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--spring.ai.openai.chat.timeout=300ms
```

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Why is the sky blue?"; echo
```

```text
{"timestamp":"2026-12-24T00:25:09.174Z","status":500,"error":"Internal Server Error","path":"/ask"}
```

The visitor gets no answer. And the metric knows. It has a tag named `error`:

```bash run
curl -sS localhost:8080/actuator/metrics/gen_ai.client.operation | jq -c '.availableTags[] | select(.tag == "error")'
```

```text
{"tag":"error","values":["OpenAIIoException"]}
```

As long as all is well, this tag has the single value `none`. An alert on it tells you about trouble before a visitor does.

Now wait a few seconds, and ask the gateway what happened on the other side:

```bash run
lab requests
```

The last four lines of our list (the first two columns are left out):

```text
kind           in    out     ms     cost $  status
chat           99     31   1124   0.000025  ok
chat           99     30   1113   0.000025  ok
chat           99     28   1042   0.000024  ok
chat           99     32   1221   0.000026  ok
```

One question, **four** calls. All four were answered, all four are on the bill, and the visitor saw none of them. Two settings work together
here:

- `spring.ai.openai.chat.timeout`: how long Atlas waits for one answer. Without a line of your own it is 60 seconds.
- `spring.ai.openai.chat.max-retries`: how often it tries again after a failure. Without a line of your own it is 3.

One try and three more are four calls. When Atlas stops waiting, the model does not stop writing. So choose a timeout well above your
slowest normal answer. Ours took 2.8 seconds, so `15s` is a sensible value for the lobby screen. With the 60 seconds of the default, a child could
stand there for more than four minutes before the error comes.

Stop the app with **Ctrl+C**.
:::

:::step{type=try title="A second model, and a kind sentence" file="18-production/src/main/java/com/atlas/SafeController.java" line="48"}
So Atlas needs a plan for the minute when its model fails. Two given classes let you try one:

- `BrokenProvider` plays a provider in trouble. Every call to it fails, with the status that stands in the address.
- `SafeController` has the address `GET /ask/safe`. It asks the first model. If that fails, it asks a second one. If both fail, the
  visitor gets a kind sentence.

Start the app with the broken provider as its model. It answers 429, "too many requests":

```bash run
cd /workspace/18-production && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--spring.ai.openai.base-url=http://localhost:8080/broken/429/v1
```

First ask without a plan:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Why is the sky blue?" -w '\nstatus %{http_code}, after %{time_total} seconds\n'
```

```text
{"timestamp":"2026-12-24T04:08:29.243Z","status":500,"error":"Internal Server Error","path":"/ask"}
status 500, after 3.818816 seconds
```

An error page, and only after four seconds. Terminal 1 shows where they went:

```text
  provider: call, answer 429
  provider: call, 479 ms after the last one, answer 429
  provider: call, 850 ms after the last one, answer 429
  provider: call, 1714 ms after the last one, answer 429
```

These are the three retries again. Each pause is about twice as long as the one before. This is called **exponential backoff**: a provider
that has too much to do gets more and more time to recover. (The library also takes a random bit off every pause. Otherwise all the apps in the
world would knock again at the same moment.)

Is a retry always right? We started the app with other numbers in the address:

| The provider answers | It means | Calls | The visitor waits |
|---|---|---|---|
| 429 | too many requests | 4 | 4 to 5 seconds |
| 500 or 503 | trouble on its side | 4 | 4 seconds |
| 400 | your request is wrong | 1 | 0.7 seconds |
| 401 | your key is wrong | 1 | 0.6 seconds |

A wrong request stays wrong, however often you send it. The library knows that, and gives up at once.

Now ask with the plan:

```bash run
curl -sS -G localhost:8080/ask/safe --data-urlencode "q=Why is the sky blue?" -w '\nstatus %{http_code}, after %{time_total} seconds\n'
```

```text
Air scatters sunlight, and it scatters blue light more than most other colors. That scattered blue light reaches your eyes from all across the sky.
status 200, after 4.258608 seconds
```

The first model failed four times, and then the second one answered. Its `ChatClient` is like any other. Only its model does not come from
`application.properties`. You build it yourself, with its own address, key and name:

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
        .baseUrl(baseUrl)
        .apiKey(apiKey)
        .model(model)
        .maxRetries(1)
        .build();
ChatClient second = ChatClient.builder(OpenAiChatModel.builder().options(options).build())
        .defaultSystem(RULES)
        .build();
```

Give it the same rules as the first, or your visitors meet another Atlas on bad days. In this way one app can always work with several models: a
small one for most questions and a large one for the hard ones, or two providers. (In this lab, both names lead to the same model.
`lab requests` shows the second as `lab-chat`.)

Four seconds is still a long time. With a second model behind it, the first one needs less patience. With
`--spring.ai.openai.chat.max-retries=1` the same question took us 1.7 seconds.

And if both fail? Break the second one, too:

```bash run
cd /workspace/18-production && mvn -q -o spring-boot:run -Dspring-boot.run.arguments="--spring.ai.openai.base-url=http://localhost:8080/broken/429/v1 --atlas.second.base-url=http://localhost:8080/broken/500/v1"
```

```bash run
curl -sS -G localhost:8080/ask/safe --data-urlencode "q=Why is the sky blue?" -w '\nstatus %{http_code}, after %{time_total} seconds\n'
```

```text
I cannot answer just now. Please ask at the front desk, or try again in a few minutes.
status 503, after 4.583820 seconds
```

A sentence for people, and the status 503, "service unavailable", for programs.

**The plan must not hide the trouble from you.** The visitors are content, and nobody notices that the key of the first provider is wrong. So write
every failure to the log, as `SafeController` does, and watch the `error` tag of the metric.

**A model can also stop for good.** In October 2026 OpenAI announced that `gpt-4o-mini` ends on 14 January 2027, and named `gpt-6-luna` as its
successor. From that day on, a request for the old name fails. No retry helps, but a second model does, until you have changed the name and asked your
golden set again (chapter 16).

Stop the app with **Ctrl+C** when you are done.
:::

:::step{type=predict title="Guess first"}
:::question
Atlas sends 3 RAG chunks of about 100 tokens with every question. You change `topK` from 3 to 10. What happens to the
cost of an answer?
:::
- [ ] Nothing: searching in the vector store does not use the chat model
- [x] Every question reads about 700 tokens more
- [ ] Only the answer gets longer, because the model has more to tell
:::explain
Every retrieved chunk is input, and it is paid for with every question. Here the input grows from about 460 tokens to about 1,160. More
chunks can help with hard questions. Measure it with the golden set (chapter 16) before you pay for it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Atlas's system prompt say "at most three short sentences"?
:::
- [ ] The model cannot write more than three sentences in one answer
- [ ] A longer answer would need a longer system prompt
- [x] Short answers cost less, come sooner, and suit children
:::explain
Output tokens cost the most and take the longest. The length of the answer is the biggest lever on both. The prompt asks for short answers,
and `maxTokens` is the limit that holds.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where do the token numbers in `getUsage()` come from?
:::
- [x] The provider counts them and sends them with the answer
- [ ] Spring AI counts the words of the question and of the answer
- [ ] Actuator counts them, as soon as its metrics endpoint is open
:::explain
OpenAI reports the usage in every response, and it is what you are billed for. Spring AI passes it on to you, and adds it to the metric
`gen_ai.client.token.usage`.
:::
:::

:::step{type=deep-dive title="Go deeper: running AI in production"}
**Budgets.** Put limits in front of the provider: per user, per day, per feature. The LabBox gateway that you have used all along does exactly that.
Every request goes through it, it counts the tokens of each account, and it stops at the daily limit. (You may have met its message:
"Your AI budget for today is used up".)

**Logs.** Spring AI can write every prompt and every answer into the log: `spring.ai.chat.observations.log-prompt=true` and
`spring.ai.chat.observations.log-completion=true`. Both are off, for a good reason. What visitors type can hold names, phone numbers and
worries, and a log is copied, kept for months, and read by many people. Switch them on while you look for a fault, with questions of
your own, and then off again. What you can always log are numbers: tokens, times, the name of the model.

**Tracing.** With Micrometer Tracing every model call, advisor and tool call becomes a *span*, a piece of time with a name. So a slow answer
shows where its time went: into retrieval, the model, or a tool.

**Prompt caching.** The provider can keep the beginning of a prompt for a while. If the next request begins with exactly the same text, these
tokens are read from the cache, and cost a tenth: 0.01 dollars for a million instead of 0.10. (Storing them costs a quarter more, once.) With
gpt-6-luna it happens by itself, from 1,024 tokens on. Atlas's prompts are shorter, so nothing is cached here. With many tools, a long
document or a long conversation you get there quickly. Then put the parts that never change at the start, and the question at the end.

**Choosing the model.** A smaller model for simple steps (routing, classifying, judging) and a stronger one for hard
answers is the most common big saving. Measure quality with your golden set before you switch.
:::

:::step{type=recap}
You can now:

- list where an answer's tokens come from, and the levers that reduce them;
- read an answer's usage from the response, and put a price on it;
- explain the two times visitors feel, and what streaming and shorter answers do for each;
- open Actuator's metrics, and read from them how much Atlas costs, how fast it is, and how often it fails;
- choose a timeout, and say why one question can be paid for four times;
- tell failures that deserve a retry from those that do not;
- let a second model answer when the first one fails, and give the visitor a kind sentence when both do.

Next, chapter 19: workflows and agents, where one question becomes several model calls.

:::photo{src="/lesson-images/spring-ai/springai-18-notes.webp" alt="Sketchnote, What Atlas costs (usage, price and metrics): Every answer reports how many tokens it read and wrote. Price each answer, and count them all day with metrics. The flow: Answer, Usage: 95 in, 27 out, Price: $0.00003, Metrics on /actuator. What we measured: about 95 tokens in, mostly the system prompt; output costs 4 times as much as input; 6,000 answers a day: about 25 cents; no tag on the metric: every token counted twice." ai="true"}
One page of notes for this chapter. It was drawn with an older model. With today's an answer costs less, and output costs five times as much as
input.
:::
:::

:::step{type=story title="Steady, short, and paid for"}
The museum's finance officer, Mr. Kulkarni, has one question about Atlas, and it is a fair one: "What will this cost
us?" The lobby team has another: "Why does it answer the same question differently every time?" A school teacher
asked Atlas the same thing on two days and got two different explanations, and wondered which one was right.

Both questions have the same answer: **options**. Every request to a model can carry settings that control how
random the answer is, how long it may be, and which model writes it. And every answer comes back with a receipt: the
number of tokens it used. This chapter is about both.

An electricity meter counts every unit you use, and the bill follows the count. Tokens are a model's units: every
answer turns the dial, and every answer tells you by how much, if you know where to look.

:::photo{src="/lesson-images/spring-ai/electricity-meter.webp" alt="An old mechanical electricity meter from 1965, with five small dials counting kilowatt hours" credit="Mike1024" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Mechanical_electricity_meter_1965_(1).jpg"}
An electricity meter: every unit counted.
:::

:::mission
Make Atlas's answers steadier and capped in length, and report the tokens every answer used.
:::
:::

:::step{type=try title="Ten times the same question"}
First look at the problem with your own eyes. Start this chapter's app in Terminal 1. (If the app of the chapter before
still runs there, stop it with **Ctrl+C** first.)

```bash run
cd /workspace/03-options && mvn -q -o spring-boot:run
```

When the log says `Started AtlasApplication`, ask the same question ten times in Terminal 2, and count the answers that
are equal, word for word:

```bash run
for i in $(seq 10); do curl -sS "localhost:8080/ask?q=What%20is%20gravity%3F"; echo; done | grep . | sort | uniq -c | sort -rn
```

(`sort | uniq -c` puts equal lines together and counts them, `sort -rn` shows the most frequent one first, and `grep .`
drops empty lines.) Nothing appears until all ten answers are there, after about 15 seconds. We got this:

```text
      3 Gravity is the force that pulls objects toward one another. On Earth, it keeps us and other things on the ground.
      1 Gravity is the force that pulls things with mass toward each other. On Earth, it pulls us toward the ground and keeps the Moon in orbit.
      1 Gravity is the force that pulls objects toward one another. On Earth, it pulls things toward the ground and keeps us from floating away.
      1 Gravity is the force that pulls objects toward one another. On Earth, it keeps us on the ground and makes dropped things fall.
      1 Gravity is the force that pulls objects toward one another. On Earth, it keeps us and other things from floating away.
      1 Gravity is the force that pulls objects toward each other. On Earth, it keeps us on the ground and makes things fall when dropped.
      1 Gravity is the force that pulls objects toward each other. On Earth, it keeps us and things around us from floating away.
      1 Gravity is a force that pulls objects toward each other. On Earth, it pulls things toward the ground and keeps us from floating away.
```

Ten tries, eight different answers. None of them is wrong. But two visitors who compare their answers will wonder which
one is right, and a test that expects one exact sentence will fail. The next step shows where the variety comes from.
:::

:::step{type=concept title="Temperature: how adventurous the model is"}
For every next token, a model has a list of candidates with probabilities. We asked for the real list (OpenAI's option
`logprobs` shows it) at the moment when the model begins a name for a museum robot: `M` 51.6%, `Muse` 43.8%, `Cur` 3.3%,
and many more below that. `M` is the beginning of "Muzeo", `Muse` of "MuseoBot" and `Cur` of "CurioGuide".
**Temperature** decides how the model picks from that list:

| Temperature | Behaviour | Good for |
|---|---|---|
| 0 | almost always the most likely token | facts, data extraction, answers that should hardly vary |
| 0.2 to 0.5 | mostly the likely tokens, a little variety | help desks like Atlas |
| 0.7 to 1 | balanced (OpenAI's default is 1) | general chat |
| above 1 | surprising, sometimes odd | brainstorming names and ideas |

Here are the names from the request "Invent a name for a robot that guides museum visitors", sent straight to the
gateway three times at temperature 0 and three times at 1.5:

```text
temperature 0:    Muzeo | Muzeo | Muzeo
temperature 1.5:  MuseoBot | Muzeo | CurioGuide
```

At 0 the most likely name came every time, also in six more tries. At 1.5 the less likely ones got their turn.

:::diagram{name="ai-temperature"}
One question at two temperatures: at 0 the likeliest candidate wins, at 1.5 the others get their turn.
:::

Does 0 mean "always exactly the same"? Almost, but not quite. A longer answer has many places where two candidates are
nearly equally likely, and a tiny rounding difference on the provider's computers can tip the choice. We asked "What is
gravity?" ten times at temperature 0 and still got four different wordings. So expect **steady** answers from a low
temperature, never identical ones.

For a museum guide that should say the same true thing every day, low is right.

**Check yourself:** you want Atlas to suggest five fun names for a new gallery. Low or high temperature? (Higher, about
0.9: you want variety.)
:::

:::step{type=concept title="maxTokens: a ceiling on length and cost"}
**maxTokens** caps how many tokens the answer may have. It is a ceiling, not a target: the model does not try to fill
it. If the answer reaches the ceiling, it simply stops, mid-sentence if need be. Here is the answer to "What is a black
hole?" with a ceiling of 12 tokens (shortened to the parts that matter):

```text
{"content":"A black hole is a region of space where","finish_reason":"length","usage":{"prompt_tokens":12,"completion_tokens":12}}
```

Cut off after "where", and the answer says why: `finish_reason` is `length`, where a complete answer says `stop`. So the
system prompt asks for short answers ("three short sentences"), and maxTokens is the safety net: generous enough never
to cut a normal answer, low enough that no single answer can run away with the budget or the visitor's patience.

**The model has a ceiling of its own, too.** To see where it comes from, look at how a model reads. For every token it writes,
it looks back at all the text before it and weighs which parts matter for the next word. This looking back is called
**attention**, and you can watch it work. These two questions differ in one word:

```bash run
for word in heavy thin; do curl -sS -G localhost:8080/ask --data-urlencode "q=The ball broke the wire because it was too $word. What was too $word? Answer in one word."; echo; done
```

```text
The ball
The wire
```

"It" stands at the same place both times. Only another word tells what it means: `heavy` goes with the ball, `thin` with the
wire. We asked each question twelve times, and the model always found the right one. (It is a strong habit from much reading,
and no proof. "The ball did not fit through the ring because it was too small. What was too small?" It said "the ball" nine
times out of ten, and you know that it must be the ring.)

How far a model can look back is fixed when it is built. This is its **context window**. Everything of one request must fit in
there together, what you send and what the model writes. For the model behind `ai-chat` that is 1,050,000 tokens, roughly eight
long novels, and at most 128,000 of them may be the answer. A larger request is refused with an error. Atlas uses about a
hundred tokens, so the window is no worry here. But all of it is read, and paid for, with every question. That is why chapters
6 and 14 send only what the question needs.

**One ceiling, two names.** OpenAI's newer models, the GPT-5 and GPT-6 families, know this option only as
`maxCompletionTokens`. The LabBox gateway translates for you, so this course uses the short name, which Spring AI has for
every provider. With your own OpenAI key, write `maxCompletionTokens(300)`.
:::

:::step{type=example title="Worked example: options on a request"}
In Spring AI, options travel with the prompt, and the provider's options builder makes them. Here the museum asks for
ideas, so the temperature is high, and the list may not get long:

```java
String ideas = chat.prompt()
        .user("Suggest five names for our new gallery about sound.")
        .options(OpenAiChatOptions.builder()
                .temperature(0.9)
                .maxTokens(100))
        .call()
        .content();
```

1. `.options(...)` is one more link of the chain. It belongs before `.call()`, like everything that describes the request.
2. `OpenAiChatOptions.builder()` starts the settings, and each setting is a method: `temperature`, `maxTokens`, `model`
   and more.
3. You pass the **builder** itself, without `.build()` at the end: Spring AI 2 merges it with the defaults for you. (With
   `.build()` the code does not compile: "method options ... cannot be applied to given types".)

These options hold for this one request. For the whole app, the same settings go into `application.properties`, for
example `spring.ai.openai.chat.temperature=0.9`. If both are there, the options on the prompt win.
:::

:::step{type=task task=chat_options title="Your turn: steady and short" file="03-options/src/main/java/com/atlas/AskController.java" line="34"}
Give the requests of `GET /ask` two options:

- a **temperature of 0.2**, so that the answers get steadier;
- **at most 300 tokens**, a ceiling that a normal answer of three short sentences never reaches.

The question, the system prompt and the returned text stay as they are, and one question stays one call: every call costs
money. The gallery example above shows where options go in the chain.

The usual slip: only one of the two. Check looks at the request that really leaves your app, and tells you which one is
missing.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/03-options && mvn -q -o spring-boot:run
```

Ask the ten questions again in Terminal 2, and compare with your first run:

```bash run
for i in $(seq 10); do curl -sS "localhost:8080/ask?q=What%20is%20gravity%3F"; echo; done | grep . | sort | uniq -c | sort -rn
```

Press **Check**.
:::

:::step{type=try title="Steadier, not identical"}
The same ten questions with temperature 0.2:

```text
      6 Gravity is the force that pulls objects toward each other. On Earth, it keeps us and other things on the ground.
      4 Gravity is the force that pulls objects toward each other. On Earth, it keeps us and things around us from floating away.
```

Two different answers instead of eight, and the first sentence is the same in all ten. In a longer test, 20 tries each,
we counted 14 different answers at the default temperature and 6 at 0.2. Your counts will differ a little, and the
direction will be the same.

If you need exactly the same answer every time, a temperature cannot promise that. Store the first answer and send the
stored one again: that is called **caching**, and chapter 18 comes back to it.
:::

:::step{type=example title="Worked example: reading the receipt" file="03-options/src/main/java/com/atlas/AskController.java" line="41"}
`.content()` gives you only the text. `.chatResponse()` gives you the whole answer, receipt included:

```java
ChatResponse response = chat.prompt()
        .user("What is a comet?")
        .call()
        .chatResponse();

String text = response.getResult().getOutput().getText();   // the answer
Usage usage = response.getMetadata().getUsage();             // the receipt
usage.getPromptTokens();       // tokens you sent: system prompt + question
usage.getCompletionTokens();   // tokens the model wrote
usage.getTotalTokens();        // both
```

1. `getResult()` is the generated answer; `getOutput()` is the assistant's message; `getText()` its text.
2. `getMetadata()` holds facts about the call, and `getUsage()` the token counts.

Prompt tokens include **everything** you sent, not just the visitor's words: the whole system prompt travels with
every request.
:::

:::step{type=task task=token_usage title="Your turn: what did that answer cost?" file="03-options/src/main/java/com/atlas/AskController.java" line="44"}
Finish `GET /ask/costed?q=...`. It asks the model the visitor's question and returns the answer together with its
receipt.

- The method returns a `CostedAnswer`. This record stands at the top of the class and has four parts: `answer`,
  `promptTokens`, `completionTokens` and `totalTokens`.
- The text and the three numbers come from one and the same response, so the model is called once.
- Spring turns the record into JSON by itself.

The usual slip: ending the chain with `.content()`. That gives you a `String`, and the token counts are not in it. The
receipt comes only with the whole response, as in the example above.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/03-options && mvn -q -o spring-boot:run
```

and ask for a costed answer in Terminal 2:

```bash run
curl -sS "localhost:8080/ask/costed?q=What%20is%20a%20black%20hole%3F" | jq .
```

(`jq .` prints JSON neatly.) Press **Check**.
:::

:::step{type=try title="One answer's receipt"}
```text
$ curl -sS "localhost:8080/ask/costed?q=What%20is%20a%20black%20hole%3F" | jq .
{
  "answer": "A black hole is a place in space where gravity is so strong that not even light can escape. It can form when a very large star collapses.",
  "promptTokens": 99,
  "completionTokens": 34,
  "totalTokens": 133
}
```

**99 tokens in**, although the question is only six words. The system prompt is 83 tokens and the question 6. The other 10
are the format that marks where each message starts and ends.

**34 tokens out**: two short sentences. In chapter 1 the same question, without a system prompt, got answers of about 100
tokens, three times as long.

Now the money, at this model's prices ($0.10 per million tokens in, $0.50 per million out):

| | Tokens | Price each | Cost |
|---|---|---|---|
| In | 99 | $0.10 / 1,000,000 | $0.0000099 |
| Out | 34 | $0.50 / 1,000,000 | $0.0000170 |
| Together | 133 | | **$0.0000269** |

That is about a quarter of one paisa. A thousand such answers cost less than three cents, and Mr. Kulkarni can relax. He
should still watch the length: an output token costs five times as much as an input token.
:::

:::step{type=try title="A model that thinks first" file="03-options/src/main/java/com/atlas/ThinkController.java" line="39"}
A family stands at the ticket counter: two adults and three children, aged 14, 6 and 3. They want to see the museum and the
planetarium. What do they pay? On paper: 2 x 120 for the adults, 2 x 60 for the older children, nothing for the youngest, and
5 x 80 for the planetarium. Together **760 rupees**.

Can the model do that? `ThinkController.java` is already in your folder. It sends the prices and this question, and its only
option is a new one, `reasoningEffort`. Ask five times with `none`, which is how Atlas works all the time, and five times
with `low`:

```bash run
for effort in none low; do echo "effort: $effort"; for i in 1 2 3 4 5; do curl -sS "localhost:8080/ask/think?effort=$effort"; echo; done; done
```

We got this:

```text
effort: none
{"answer":"900","completionTokens":4,"hiddenTokens":0,"millis":2406}
{"answer":"840","completionTokens":4,"hiddenTokens":0,"millis":1544}
{"answer":"860","completionTokens":4,"hiddenTokens":0,"millis":1126}
{"answer":"880","completionTokens":4,"hiddenTokens":0,"millis":1098}
{"answer":"780","completionTokens":4,"hiddenTokens":0,"millis":1346}
effort: low
{"answer":"760","completionTokens":56,"hiddenTokens":46,"millis":1453}
{"answer":"760","completionTokens":52,"hiddenTokens":42,"millis":1388}
{"answer":"760","completionTokens":50,"hiddenTokens":40,"millis":1520}
{"answer":"760","completionTokens":51,"hiddenTokens":41,"millis":1243}
{"answer":"760","completionTokens":56,"hiddenTokens":46,"millis":1473}
```

Five wrong answers, each a different one. Then five right ones, from the same model. (Is one of yours right with `none`? That is
luck. We asked sixty times in all, and got 22 different numbers, from 600 to 1,120.)

**Why.** A model writes token by token, and every token builds on the text before it. The question ends with "Answer with the
number only". So the very first token has to be the total already, although nothing has been added up yet. The model can only
guess. With reasoning switched on, it first writes thoughts that you never see, something like: 240, then 120, then 400. When the
answer begins, the parts of the sum stand in front of it.

**What it costs.** Hidden thoughts are billed like the answer, as output tokens. We asked sixty times with `none`, and twenty times
in each of the other ways:

| | Right | Tokens out | Of them hidden | Time | 1,000 answers cost |
|---|---|---|---|---|---|
| `none` | 6 of 60 | 4 | 0 | 1.3 s | 1.0 cents |
| `low` | 20 of 20 | 54 | 44 | 1.5 s | 3.5 cents |
| `medium` | 20 of 20 | 70 | 60 | 1.5 s | 4.3 cents |
| `high` | 19 of 20 | 74 | 64 | 1.8 s | 4.5 cents |
| `none`, but "step by step" | 20 of 20 | 77 | 0 | 1.5 s | 4.7 cents |

`low` is enough here. More effort costs more, and it is still no promise: one of the answers with `high` was 640.

The last line needs no option at all. You ask in plain words for the way to the answer, and then you can read the thoughts:

```bash run
curl -sS --get localhost:8080/ask/think --data-urlencode "form=Write the sum step by step, then the total alone on the last line." | jq -r .answer
```

```text
Adults: 2 × 120 = 240 rupees
Children aged 14 and 6: 2 × 60 = 120 rupees
Child aged 3: 0 rupees
Planetarium: 5 × 80 = 400 rupees
Together: 240 + 120 + 0 + 400 = 760 rupees

760 rupees
```

This is called a **chain of thought**. It is older than the option, and it also helps models that cannot think in secret.

**When to use it.** Short facts and friendly answers need no thinking: `none` is quicker and cheaper. For a sum, a plan or a
question with several conditions, try `low` first, and measure before you pay for more. A sum that must always be right
belongs in your own Java code. Chapter 7 shows how the model can call it.

**Three things to know before you switch it on:**

- **No temperature.** With `temperature(0.2)` in the same request, the model refuses: "Unsupported value: 'temperature' does
  not support 0.2 with this model. Only the default (1) value is supported."
- **The ceiling counts the thoughts, too.** We allowed 30 tokens in all, and got an empty answer, three times out of three.
  The finish reason was `length`, and all 30 tokens were hidden ones.
- **Elsewhere it is on by default.** OpenAI's own default for this model is `medium`. The LabBox gateway sends `none` for you.
  With your own key, `spring.ai.openai.chat.reasoning-effort=none` in `application.properties` does the same. Otherwise your
  temperature fails, and so do the tools of chapter 7: over this interface the model takes tools only with `none`.
:::

:::step{type=predict title="Guess first"}
:::question
The system prompt grows from 80 tokens to 850 tokens (you added long rules and examples). Visitors ask 100,000 short
questions a month. Roughly what happens to the monthly input tokens?
:::
- [ ] Nothing: the system prompt is sent once, when the app starts
- [ ] They grow by 770: the longer prompt is counted once a month
- [x] They grow by 77 million: it travels with every question
:::explain
Every request carries the whole system prompt: 770 extra tokens times 100,000 requests is 77 million tokens. That is
$7.70 more a month with this course's model (77 x $0.10), and hundreds of dollars more with a large one. Short prompts are
not just tidy; they are cheaper.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A model may think before it answers, and its ceiling is 30 tokens. The answer comes back empty, and its finish reason is
`length`. What happened?
:::
- [x] Its hidden thoughts used up the whole ceiling
- [ ] The model found no answer to the question
- [ ] The network lost the answer on the way back
:::explain
`length` means that the ceiling cut it. Hidden thoughts count as output, and here they took everything, so nothing was left
for the answer. Raise the ceiling, or ask for less effort. (Without thinking, the same finish reason comes with an answer that
ends in the middle of a sentence.) `stop` means that the model finished by itself.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which tokens does `getPromptTokens()` count?
:::
- [ ] Only the visitor's question, because the rules are the same every time
- [x] Everything sent: the system prompt, earlier messages and the question
- [ ] The question and the answer, because the visitor pays for both of them
:::explain
The model reads the whole request every time, so all of it is counted and paid for. That is why conversation
history (chapter 6) and retrieved documents (chapter 14) make requests more expensive, and why they are trimmed. The
answer has its own count, `getCompletionTokens()`.
:::
:::

:::step{type=deep-dive title="Go deeper: choosing a model"}
**Bigger is not always better.** Providers sell several sizes. Small models, like the `gpt-6-luna` behind `ai-chat`, are
fast and cheap, and they handle help-desk questions well. Large models reason better on hard problems, and they cost far
more: in December 2026 OpenAI's `gpt-6.3-astra` costs $8 per million tokens in and $40 per million out, which is 80 times
the price of this course's model. Many teams start with the smallest model that passes their test questions, and route
only the hard requests to a big one.

**Speed has three parts.** Time to the **first token** (how soon anything appears), tokens per second (how fast the
rest arrives), and the answer's length. Streaming (chapter 4) hides the second; short answers cut the third.

**Other options.** `topP` is another way to limit randomness (use temperature or topP, not both). `stop` sequences end
the answer at a chosen text. `presencePenalty` and `frequencyPenalty` discourage repeating words; not every model takes
them, and this course's model does not. Each provider has its own options class (`OpenAiChatOptions`,
`AnthropicChatOptions`, ...); the common ones also exist on the portable `ChatOptions`.

**Budgets in production.** Limit tokens per user per day (LabBox's gateway does exactly this to your requests), alert
on unusual spending, and log the usage of every call. Chapter 18 builds a small cost meter into Atlas.
:::

:::step{type=recap}
You can now:

- explain temperature, and choose it for facts (low) or ideas (high);
- cap answers with maxTokens, and recognise a cut answer by `finish_reason` = `length`;
- set options per request with `.options(OpenAiChatOptions.builder()...)` or for the whole app in properties;
- read the answer and its token usage from a `ChatResponse`, and turn tokens into money;
- let a model think first with `reasoningEffort`, or ask for the steps in plain words, and say what both cost.

Next, chapter 4: streaming, so visitors see the answer as it is written instead of waiting for all of it.

:::photo{src="/lesson-images/spring-ai/springai-03-notes.webp" alt="Sketchnote, Options and the receipt (temperature, maxTokens, usage): Options shape each answer: temperature sets how adventurous it is, maxTokens how long it may be. Every answer comes back with a token count. The flow: Question, Options: 0.2, 300 tokens, Model, Answer + usage. What we measured: temperature 0: MuseBot, three times; 12-token cap: cut off, finish_reason length; 96 tokens in: 79 of them the system prompt; short answers: 48 tokens, not 449." ai="true"}
One page of notes for this chapter. (The name and the token counts on it come from the older model.)
:::
:::

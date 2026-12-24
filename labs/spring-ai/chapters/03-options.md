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

The question, the system prompt and the returned text stay as they are. The gallery example above shows where options go
in the chain.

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
An answer ends in the middle of a sentence, and its finish reason is `length`. What happened?
:::
- [x] It reached the maxTokens ceiling and was stopped
- [ ] The model had nothing more to say about the question
- [ ] The network dropped the last part of it on the way
:::explain
`length` means the ceiling cut it. Raise maxTokens, or ask for shorter answers in the prompt. `stop` means the model
finished by itself.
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

**Models that think first.** Many newer models can **reason**: they write hidden thoughts before the answer, and you pay
for those tokens too. In Spring AI the option is `reasoningEffort`. While a model of OpenAI reasons, a temperature in the
same request can make it fail with an error. The LabBox gateway switches the reasoning of `ai-chat` off, which keeps the
answers quick and cheap, and lets your temperature work.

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
- read the answer and its token usage from a `ChatResponse`, and turn tokens into money.

Next, chapter 4: streaming, so visitors see the answer as it is written instead of waiting for all of it.

:::photo{src="/lesson-images/spring-ai/springai-03-notes.webp" alt="Sketchnote, Options and the receipt (temperature, maxTokens, usage): Options shape each answer: temperature sets how adventurous it is, maxTokens how long it may be. Every answer comes back with a token count. The flow: Question, Options: 0.2, 300 tokens, Model, Answer + usage. What we measured: temperature 0: MuseBot, three times; 12-token cap: cut off, finish_reason length; 96 tokens in: 79 of them the system prompt; short answers: 48 tokens, not 449." ai="true"}
One page of notes for this chapter. (The name and the token counts on it come from the older model.)
:::
:::

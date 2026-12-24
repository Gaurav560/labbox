:::step{type=story title="The finance team's question"}
Before Sahyadri Rail approves Setu for the monsoon season, the finance team asks the question every AI project gets
eventually: **what will it cost?** "Cheap" is not an answer. They want a number per question, per day and per year, and
a way to see it every month.

You do not have to guess. Every response from a model comes with a receipt: how many tokens went in, how many came out,
which model answered and why it stopped. LangChain4j puts that receipt in the `ChatResponse`, next to the answer.

:::mission
Read the token usage of every answer, turn it into dollars, and work out Setu's bill for a season.
:::
:::

:::step{type=concept title="The receipt: ChatResponse metadata"}
A `ChatResponse` has two parts: the `aiMessage()` (the answer) and the `metadata()`, a `ChatResponseMetadata` with:

| Method | What it tells you |
|---|---|
| `tokenUsage()` | A `TokenUsage`: `inputTokenCount()`, `outputTokenCount()`, `totalTokenCount()` |
| `finishReason()` | Why the model stopped: `STOP` (it finished), `LENGTH` (it hit the limit), `TOOL_EXECUTION` (it wants a tool, chapter 19), `CONTENT_FILTER` |
| `modelName()` | The model the server says answered (OpenAI gives the model's own name, `gpt-6-luna`; the LabBox gateway gives the alias, `ai-chat`) |
| `id()` | The provider's id for this call, useful when you report a problem |

You ask for them step by step, from the outside in. Two lines from a program that has just received the answer to "Hi!":

```java
System.out.println(response.metadata().finishReason());   // STOP
System.out.println(response.metadata().modelName());      // ai-chat
```

These numbers come from the model's server, so they are what you are billed for. **Input tokens** are everything you sent:
the system message, any facts, the history and the question. **Output tokens** are everything the model wrote. That is the answer,
and with a reasoning model also the hidden thinking before it (chapter 10).

In this course the gateway switches the thinking off, so output tokens and answer are the same. In a project of your own they are
not. There gpt-6-luna thinks at effort `medium` unless you say something else, and you pay for text that you never see: the
question of the two trains got an answer of five characters, and the bill said 98 output tokens. OpenAI's receipt has a line
for it. The token usage of an `OpenAiChatModel` is an `OpenAiTokenUsage`, which knows the details:

```java
OpenAiTokenUsage usage = (OpenAiTokenUsage) response.metadata().tokenUsage();
System.out.println(usage.outputTokensDetails().reasoningTokens());   // 0 in this course
```

gpt-6-luna costs **$0.10 per million input tokens** and **$0.50 per million output tokens** (OpenAI's price list, December
2026): output is five times dearer, because every output token needs its own pass through the model (chapter 6).

**Check yourself:** this chapter's system message is 24 tokens (counted with the model's tokenizer, chapter 4). Over 400
questions, how many tokens is that? (9,600 input tokens a day, just for the instructions: small, but it is why long
system prompts and long fact lists matter.)
:::

:::step{type=example title="Worked example: a cost formula" file="12-usage/src/main/java/com/setu/Bill.java" line="10-11"}
The prices sit at the top of `Bill.java`:

```java
static final double INPUT_PER_MILLION = 0.10;
static final double OUTPUT_PER_MILLION = 0.50;
```

One answer with 180 input tokens and 60 output tokens costs:

| Part | Tokens | Price per million | Cost |
|---|---|---|---|
| Input | 180 | $0.10 | $0.000018 |
| Output | 60 | $0.50 | $0.000030 |
| **Total** | | | **$0.000048** |

In Java, watch the arithmetic: `180 * 0.10 / 1_000_000` works because `0.10` makes it a `double` calculation. Writing
`180 / 1_000_000 * 0.10` gives 0, because `180 / 1_000_000` comes first, and with two whole numbers Java throws the
fraction away.
:::

:::step{type=task task=token_usage title="Your turn: read the receipt" file="12-usage/src/main/java/com/setu/Bill.java" line="20-24"}
Finish `Bill.usage(response)`: return the two counts of this answer as a `Usage`, first the input tokens, then the output tokens.
(`Usage` is the small record at the top of the class.) The table above says where the counts are: in the response's metadata
there is a `TokenUsage`, with one method for each count.

For an answer that read 36 tokens and wrote 17, the result is `Usage[inputTokens=36, outputTokens=17]`.

The usual slip: `totalTokenCount()` for one of the two. The bill then prices the whole call at one rate.

Press **Check**.
:::

:::step{type=task task=answer_cost title="Your turn: tokens to dollars" file="12-usage/src/main/java/com/setu/Bill.java" line="26-30"}
Finish `Bill.dollars(usage)`: what did this usage cost, in US dollars? Every input token costs the price in
`INPUT_PER_MILLION`, every output token the price in `OUTPUT_PER_MILLION`, and both prices are for a **million** tokens. Return the sum
of the two parts. For 180 tokens in and 60 out it must be 0.000048, as in the table above.

The usual slip is the one from the worked example: dividing the token count by `1_000_000` first, which gives 0.

Now run it. The program asks two questions and prints each answer with its receipt, then the bill of a season:

```bash run
cd /workspace/12-usage && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="A season of Setu"}
One real run. The counts of the answers will differ a little for you:

```text
$ mvn -q compile exec:java
Q: Hi!
A: Hi! How can I help you with Sahyadri Rail?
   model ai-chat, finish STOP, 36 in, 17 out, $0.000012
Q: Explain in detail how a train climbs a steep ghat section.
A: On a steep ghat, the locomotive uses high tractive effort at low speed, with its motors supplying strong pulling force to overcome gravity and rolling resistance. Extra locomotives may be added at the front, rear, or within the train to share the load and help prevent wheel slip; crews also manage speed carefully and use braking systems to control the train on the climb. The exact arrangement depends on the route, train weight, and operating rules.
   model ai-chat, finish STOP, 47 in, 93 out, $0.000051

400 questions a day, about 180 tokens in and 60 out each: $0.0192 a day, $7.01 a year
```

A greeting cost 36 tokens in and 17 out: most of the 36 are Setu's instructions (24 tokens), which travel with every
question; "Hi!" is 2, and the rest is the format that marks where each message starts and ends. The short greeting on your
screen is the 17 tokens out. The detailed question cost four times as much, and nearly all of the difference is its longer answer:
93 tokens out. `modelName()` says `ai-chat` because the gateway answers with the alias.

For 400 questions a day the model costs about two cents a day and seven dollars a year: far less than the electricity of
the station's lights. That is the honest headline for most help desk assistants. What makes AI bills big is not the
price per token, it is **volume and length**: long documents pasted into every prompt, long conversations sent back in
full each time (chapter 17), and long answers. Those are the things to measure, and now Setu can.
:::

:::step{type=predict title="Guess first"}
:::question
Setu starts sending the whole 20-page rules book with every question (about 10,000 tokens). What happens to the cost per
question?
:::
- [ ] Nothing changes: the answer is as long as before
- [ ] It falls, because the answers become shorter
- [x] It rises to about 22 times the old cost
:::explain
Everything sent is billed, every time. With the chapter's typical question (180 in, 60 out), the cost goes from
$0.000048 to $0.001048: the input part alone grows about 57 times, the whole question about 22 times. (A discount for text that
repeats exists; see "Go deeper".) Chapter 23 sends only the few paragraphs that matter, which is why retrieval is
as much about cost as about quality.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which is cheaper with gpt-6-luna: 1,000 input tokens or 1,000 output tokens?
:::
- [x] The input tokens
- [ ] The output tokens
- [ ] Both cost the same
:::explain
$0.10 against $0.50 per million: an output token costs five times as much. Short answers save more than short questions.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`finishReason()` is `LENGTH`. What happened?
:::
- [ ] The answer is complete, and longer than usual
- [x] The answer was cut off at the token limit
- [ ] The question was too long for the model
:::explain
LENGTH means cut off: the answer reached `maxOutputTokens`. Log it: frequent LENGTH answers mean a limit that is too low or
answers that are too long.
:::
:::

:::step{type=deep-dive title="Go deeper: cost in production"}
**Log usage with every answer.** Store the input and output tokens and the model name for each call; monthly bills
become a database query instead of a surprise. Chapter 26 sends the same numbers to metrics.

**Budgets.** The LabBox gateway enforces a daily token budget per learner: the same idea protects a company from a
runaway loop or an attack. Set one in your own gateway or provider dashboard.

**Prompt caching.** When many calls begin with the same long text (a long system message, a rules book), OpenAI can keep
its work on that text for a while. With gpt-6-luna this happens by itself for beginnings of 1,024 tokens or more: the first call
pays a little extra for that text (1.25 times the input price), and calls in the next 30 minutes pay a tenth. Each of them starts
the 30 minutes again. The receipt shows whether it worked: `usage.inputTokensDetails().cachedTokens()`. We sent a rules text of
about 1,780 tokens three times, each time with another question behind it:

| Call | Input tokens | of them from the cache | Cost of the input |
|---|---|---|---|
| 1 | 1,784 | 0 | $0.000223 |
| 2 | 1,784 | 1,764 | $0.000020 |
| 3 | 1,784 | 1,764 | $0.000020 |

Only the **beginning** counts, up to the first difference. So put what never changes first, and the question last. The builder's
`.promptCacheKey("...")` is not a switch for this: with a model like gpt-6-luna it keeps the caches of different customers apart, so that
you can see what each of them costs.

**Choose the model per job.** A small model for routing and classifying, a stronger one only where needed (chapter 24,
model routing).
:::

:::step{type=recap}
You can now:

- read a `ChatResponse`'s metadata: token usage, finish reason, model name;
- see in the receipt how much of the bill was hidden thinking, and how much came from the cache at a tenth of the price;
- turn token usage into dollars, with separate input and output prices;
- estimate an assistant's daily and yearly cost;
- explain what really drives AI bills: volume and length.

That is the end of Part 2. Next, chapter 13: AI Services, LangChain4j's high-level API, where you describe Setu as a
Java interface and LangChain4j writes the implementation.

:::photo{src="/lesson-images/langchain4j/l4j-12-notes.webp" alt="Sketchnote, What Setu costs (every answer comes with a receipt): Every ChatResponse carries its token usage and finish reason. Input and output tokens have different prices. The flow: ChatResponse, tokenUsage(), Tokens x price, Dollars. What we measured: Hi! cost 37 tokens in, 24 of them the instructions; output costs 4 times as much as input; 400 questions a day: about 9 dollars a year; a 10,000-token rule book: 25 times dearer." ai="true"}
One page of notes for this chapter. (Its numbers are those of the course's older model, gpt-4o-mini. For gpt-6-luna the
greeting is 36 tokens in, output costs 5 times as much as input, the year is about 7 dollars, and the rule book makes a
question 22 times dearer.)
:::
:::

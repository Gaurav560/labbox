:::step{type=story title="What did the first week cost?"}
The market's association pays for Ledgerline, and its treasurer asked the first question every finance person asks about
an AI feature: what does it cost, per trader, and what will it cost when all four thousand shops use it? The second
question came from the traders themselves: "sometimes it takes forever". Nobody on the team could answer either with a
number.

Both answers are already in the spans. Every chat span carries the tokens the model read and wrote, and every span has a
start and an end. In chapter 3 the Collector's file exporter wrote spans to a file; the image holds the whole first week
written that way, `/opt/ledgerline/traces/week_traces.jsonl`: 300 conversations, replayed with the recorded latencies, as
OTLP JSON. In this chapter you turn it into the two numbers people actually ask for.

:::mission
Price every model call of the week from its token counts, and find the cost per trader message and the most expensive
ones; then find how long traders waited (the median and the 95th percentile), and what the slowest turns have in common.
:::
:::

:::step{type=history title="Paid by the word"}
A telegram was the first message that people paid for by its length. The clerk counted the words and charged by the word,
so senders learned to write "ARRIVING TUESDAY STOP" instead of a polite sentence, and telegraph companies argued for
decades about what counted as one word.

:::photo{src="/lesson-images/evals-and-observability/telegram-form-nsw.webp" alt="An old printed telegram form from New South Wales Post and Telegraph, with boxes for each word numbered in fives down the side, and fields for the number of words and the amount" credit="Government of New South Wales" license="Public domain" source="https://commons.wikimedia.org/wiki/File:One_shilling_New_South_Wales_telegram_form.JPG"}
An unused New South Wales telegram form: one box per word, counted in fives, a field for the number of words and one for the amount. Model calls are priced the same way, in tokens.
:::

A language model's bill works the same way, with **tokens** (pieces of words, about four characters of English on
average) instead of words, and two prices: one for the tokens the model reads (input), one, usually higher, for the
tokens it writes (output).
:::

:::step{type=concept title="Where the money goes" file="04-tokens-and-money/spans.py" line="1-25"}
The cost of one model call is:

```text
cost = input_tokens x input_price + output_tokens x output_price      (prices per million tokens)
```

`prices.json` holds the prices of the model that gave the recorded answers, gpt-4o-mini: 0.15 US dollars per million input
tokens and 0.60 per million output tokens. They stand under the name Ledgerline asks for, `lab-chat`. You own this table: a
tool that does not know your prices shows "Total Cost: $0", as Phoenix did in chapter 3. And you keep it up to date: when
another model answers behind the same name, its prices belong here.

Two facts from chapter 2 decide most of the bill. **Input dominates**: every model call reads the whole system prompt,
the six tool descriptions and the conversation so far, while writing only a short reply. And **every round reads
everything again**: a turn with two model calls pays for the system prompt twice. A trader message that needed three model
calls this week cost about three times one that needed a single call (0.00031 dollars against 0.00011).

`spans.py` reads the Collector's OTLP JSON into plain dicts: trace id, span id, parent, name, duration in milliseconds,
and attributes as plain values (`{"intValue": "431"}` becomes `431`). Start there whenever you read exported spans.

Check yourself: a new system prompt is 300 tokens longer. Roughly what does that add per trader message, at about two
model calls per message? (300 x 2 = 600 input tokens, 600 x 0.15 / 1,000,000 = 0.00009 dollars: almost half the current
cost of a message, for one paragraph.)
:::

:::step{type=example title="Worked example: one span's cost by hand"}
Only to read. The first chat span of c012 (chapter 2) read 431 tokens and wrote 22:

```text
431 x 0.15 / 1,000,000 = 0.00006465
 22 x 0.60 / 1,000,000 = 0.00001320
                 total = 0.00007785 dollars
```

1. The input side is five times the output side here, even though output tokens cost four times as much.
2. Its second chat span (483 in, 18 out) costs 0.00008325; the whole message, about 0.00016 dollars.
3. Fractions of a cent, until you multiply: 4,000 traders asking 10 questions a day is 40,000 messages a day.
:::

:::step{type=task task=cost_per_conversation title="Your turn: the week's bill" file="04-tokens-and-money/costs.py" line="13-22"}
Write the treasurer's bill for the week in `costs.py`:

1. `span_cost(attrs)` returns what **one** chat span cost, in US dollars. `attrs` are the span's attributes, with the names
   you gave them in chapter 2: they say which model was asked for, and both token counts. `PRICES` holds that model's two
   prices, per **million** tokens.
2. `main(path)` reads the week's spans and prices every model call in it. Only the `chat ...` spans carry tokens. One trace
   is one trader message, so the calls of one message are the chat spans with the same `trace_id`.
3. `main` returns the result, and writes it to `costs.json`:

| Key | What it holds |
|---|---|
| `turns` | the number of trader messages |
| `total_usd` | what the whole week cost, rounded to 8 places |
| `mean_usd_per_turn` | what one trader message cost on average, rounded to 8 places |
| `tokens` | `{"input": ..., "output": ...}`, added up over the week |
| `top5` | the trace ids of the five most expensive messages, the most expensive first |

```bash run
cd /workspace/04-tokens-and-money && python costs.py
```

Captured in this lab with the finished code (`top5` cut):

```text
{
 "turns": 313,
 "total_usd": 0.06685575,
 "mean_usd_per_turn": 0.0002136,
 "tokens": {
  "input": 333629,
  "output": 28019
 },
 ...
```

313 trader messages (300 conversations, some with a follow-up) cost under seven cents, about 0.0002 dollars each. Input was
92% of all tokens, and three quarters of the money. At 40,000 messages a day that is about 8.5 dollars a day: small, but now
it is a number, and you can ask what a change does to it. In chapter 14 you meet the team's second system prompt. It is more
than twice as long as this one. With it, the same 300 conversations read 362,440 input tokens, 9% more, and cost 7% more,
although the model made fewer calls (579 instead of 628).

What would the same week cost today? Behind `lab-chat` the gateway has a newer model now, gpt-6-luna, at 0.10 dollars per
million input tokens and 0.50 per million output tokens. The week's tokens at those prices come to 0.047 dollars, 29% less.
That is only a rough guess: the new model would write other answers, with other token counts. Press **Check**.
:::

:::step{type=concept title="Waiting time: percentiles, not averages" file="04-tokens-and-money/latency.py" line="12-15"}
"How long does Ledgerline take?" has no single answer: some messages need one model call, some three, and the model itself
is faster at some moments than others. An **average** hides that: a few very slow messages pull it up, and it describes no
real trader's experience. Engineers use **percentiles** instead:

- **p50** (the median): half the messages were faster than this. The typical experience.
- **p95**: one message in twenty was slower than this. The experience that makes traders complain.

`percentile()` in `latency.py` uses the nearest-rank method: sort the values, take the one at position `ceil(p% x n)`.

For a streaming chat assistant there is a third number worth knowing, the **time to first token** (the conventions call
it time to first chunk): how long before the first words appear. Streaming does not make the answer arrive sooner, but a
reply that starts appearing after 0.8 seconds feels faster than one that appears whole after 3. The GenAI conventions have
a metric for it, `gen_ai.client.inference.time_to_first_chunk`. Ledgerline does not stream yet; the turn time is what
traders feel today.

Check yourself: p50 is 2.9 seconds and p95 is 5.6 seconds. A change makes p50 2.5 seconds and p95 9 seconds. Better or
worse? (Worse for the traders who complain: the typical message got faster, but one in twenty now waits nine seconds.)
:::

:::step{type=task task=slowest_turns title="Your turn: who waited longest, and why" file="04-tokens-and-money/latency.py" line="18-22"}
Now the traders' question. Finish `main(path)` in `latency.py`. What a trader waited is the duration of the whole turn: the
`invoke_agent ledgerline` span, which every trader message has exactly once. `duration_ms` is already in each span.

`main` returns the result, and writes it to `latency.json`:

| Key | What it holds |
|---|---|
| `turns` | the number of trader messages |
| `p50_ms`, `p95_ms` | the two percentiles of the waiting time, with `percentile()`, rounded to 1 place |
| `slowest` | the trace ids of the slowest 5% of the turns, the slowest first (5% of the number of turns, rounded **up**) |
| `chat_calls` | how many model calls a turn made on average: `{"slowest": ..., "others": ...}`, the slowest 5% against all the rest, rounded to 2 places |

The last one tests an idea: do slow turns make more model calls, or is the model just slow now and then?

```bash run
cd /workspace/04-tokens-and-money && python latency.py
```

Captured in this lab with the finished code (`slowest` cut):

```text
{
 "turns": 313,
 "p50_ms": 2943.2,
 "p95_ms": 5605.4,
 ...
 "chat_calls": {
  "slowest": 2.5,
  "others": 1.98
 }
}
```

Half the messages took under 2.9 seconds; one in twenty took more than 5.6. And the slowest turns made 2.5 model calls on
average, against 1.98 for the rest: the extra round trips are where the time goes, the same rounds that cost money.
Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which change cuts Ledgerline's cost the most?
:::
- [ ] Shorter replies, because an output token costs four times as much as an input token
- [ ] Sampling the traces, so that nine out of ten model calls leave no span
- [x] Fewer model calls per message, or a shorter system prompt and tool list
:::explain
Input is 92% of the tokens and three quarters of the money, and every model call reads the whole prompt again. The four
times higher price of output applies to the other 8%. Leaving out traces saves storage; the model costs the same with or
without a span.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why report p95 and not the slowest message of the week?
:::
- [x] One message can be an accident; one in twenty is something traders meet every day
- [ ] The slowest message is nearly always a measurement error, so it says nothing
- [ ] p95 is the time that most messages take, so it describes the typical trader
:::explain
The maximum moves with every unlucky request, and that request really happened. A percentile describes something stable
enough to set a target on ("p95 under 5 seconds") and to alert on, which chapter 22 does. The typical trader is p50, not p95.
:::
:::

:::step{type=deep-dive title="Go deeper: cost and latency in practice"}
- **Cached input.** Providers give a discount on the beginning of a prompt that they have read recently. OpenAI does so for
  prompts of 1,024 tokens or more, and with gpt-6-luna a cached input token costs a tenth. Only 3 of Ledgerline's 628 model
  calls this week were that long, so caching would hardly change the bill. For longer prompts, the GenAI conventions have an
  attribute for tokens read from the cache and one for tokens written to it. The price table then needs two more prices: since
  GPT-5.6, OpenAI also charges for writing to the cache, 1.25 times the input price ($0.125 a million with gpt-6-luna).
- **Cost per outcome.** "Per message" is a start; "per invoice correctly drafted" is what the business cares about, and
  needs the evaluations of the next parts.
- **Budgets.** A cost per conversation is also a guardrail: an agent stuck in a loop shows up as one conversation costing
  a hundred times the median. Chapter 22 draws the cost, and an alert on it is a rule like the two that you write there.
- **Sources:** OpenTelemetry GenAI conventions (usage attributes, client inference metrics); OpenAI pricing and prompt
  caching documentation (read in December 2026).
:::

:::step{type=recap}
You can now:

- price a model call from its token counts, and add calls up per trader message and per week;
- explain why input tokens dominate and why every tool round adds cost;
- describe latency with p50 and p95 instead of an average, and say what time to first token is for;
- connect slow turns to their causes by looking at their spans.

Next, chapter 5: knowing which conversation and which trader each span belongs to, without leaking their PAN.
:::

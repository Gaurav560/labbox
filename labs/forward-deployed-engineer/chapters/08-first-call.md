:::step{type=story title="Week three: the model arrives"}
Two weeks in, and you have not yet called a language model. That was deliberate. You know the problem (12.5 days), where
the time goes (photos, 44.6%), what the pilot is (57 claims), and Claimdesk can read the customer's export, database and
old system, and refuse bad data at the door.

Now the model. Deccan Shield's security team has one condition, and it is a good one: **no AI provider key on any
developer laptop or customer server**. Every call goes through one **gateway** that holds the key, checks who is
calling, enforces a budget, and records every request and answer.

In LabBox, your lab machine is set up exactly like that. In this chapter you make your first call through the gateway,
read the record it keeps, and then answer the question Deccan Shield's finance team will ask before anyone else: **what
does it cost?**

:::mission
Call the model through the gateway with a system message, then turn its token counts into rupees, per call and per
month.
:::
:::

:::step{type=concept title="A gateway between your code and the model" file="08-first-call/gateway.py" line="13-15"}
A **language model** here is a service you send text to over HTTP and get text back from. **gpt-6-luna**, the model
this lab uses, belongs to OpenAI.

Your code never talks to OpenAI directly. It talks to the **LabBox gateway**, which talks to OpenAI:

```text
gateway.py  ->  LabBox gateway (key, budget, log)  ->  OpenAI
```

LabBox puts two values in your machine's environment:

- `OPENAI_BASE_URL`: the gateway's address;
- `OPENAI_API_KEY`: a **lab token**, valid only at the gateway, only for you and this lab. It is not an OpenAI key.

`client()` (lines 13 to 15) builds an OpenAI client from those two values. The official `openai` library does not care
that it is talking to a gateway: the gateway speaks the same API. That is the point. The same code later runs at Deccan
Shield, pointed at their gateway.

`MODEL = "ai-chat"` (line 6) is a name the gateway maps to the real model. If Deccan Shield later chooses another
model, the gateway changes the mapping and your code does not change.

That happened to this very lab. In November 2026 `ai-chat` meant gpt-4o-mini. OpenAI announced that it will switch that
model off on 14 January 2027, so in December the gateway's name was pointed at gpt-6-luna. Not one call in these programs
had to change. The **answers** did change, and in Part 4 of this course you will see what that means for a customer.

Why does a customer insist on this? Three reasons an FDE hears in every enterprise:

| Concern | What the gateway does |
|---|---|
| Keys leak (laptops, logs, git history) | the real key lives in one place only |
| Costs run away (a loop, a bug) | a daily budget per person, and a rate limit |
| "What did the AI see and say?" | every request and answer is logged, for audits |

A gateway works like a toll plaza on an expressway: every vehicle passes the same booths, where it is checked, charged
and counted, so the road's owner always knows who used it and how much. Here every request passes the gateway in the
same way.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-toll.webp" alt="A black and white aerial view of a wide Indian expressway with heavy traffic, and a row of toll booths across the road in the distance." credit="kevin rawlings" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:India_highway_gurgaon.jpg"}
An expressway near Gurgaon, with its toll plaza across the road in the distance (top centre).
:::
:::

:::step{type=example title="Worked example: one chat completion"}
This is only to read; it is not in your project. One call has a list of **messages**, each with a **role**:

```python
completion = openai.chat.completions.create(
    model="ai-chat",
    temperature=0,
    messages=[
        {"role": "system", "content": "You are a librarian. Be brief."},
        {"role": "user", "content": "What is an ISBN?"},
    ],
)
print(completion.choices[0].message.content)
print(completion.usage.prompt_tokens, completion.usage.completion_tokens)
```

- `openai` is a client, like the one that `client()` returns. `chat.completions.create` sends one request and waits for the
  answer.
- The **system** message sets the rules for the whole conversation: who the model is, how long to answer, what not to do.
- The **user** message is the question.
- `temperature=0` makes the model pick its most likely words, so the same question gives nearly the same answer each
  time. While building and testing, you want that. It is not a promise: now and then a few words differ.
- One setting is not in the code, because LabBox's gateway adds it: `reasoning_effort="none"`. gpt-6-luna can think before it answers,
  and while it does, it refuses `temperature=0`, and in this kind of call also the tools of chapter 11. At a customer whose gateway
  does not add it, or with a key of your own, you write it yourself.
- The answer is in `choices[0].message.content` (there can be several choices; we ask for one).
- `usage` counts **tokens**, the pieces of text the model reads and writes: a token is roughly three quarters of an
  English word. `prompt_tokens` went in, `completion_tokens` came out. You pay for both.
:::

:::step{type=predict title="Guess first"}
:::question
The starter's `ask()` returns `("", None)`. What happens when you run `python gateway.py`?
:::
- [ ] It prints an empty answer and "tokens: 0 in, 0 out"
- [x] It crashes when it reads the token counts
- [ ] The gateway refuses the call, because the question is empty
:::explain
`ask()` calls nobody yet, so the gateway never hears of it. `usage` is `None`, and `None` has no `prompt_tokens`. The next
step shows the real error.
:::
:::

:::step{type=try title="No call yet"}
```bash run
cd /workspace/08-first-call && python gateway.py
```

```text

Traceback (most recent call last):
  File "/workspace/08-first-call/gateway.py", line 42, in <module>
    print(f"tokens: {usage.prompt_tokens} in, {usage.completion_tokens} out")
                     ^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'prompt_tokens'
```

The empty line is the empty answer; then the program fails reading the token counts. Write `ask()`.
:::

:::step{type=task task=ask_model title="Your turn: the first call through the gateway"}
Write `ask(question, openai=None)` in `gateway.py`. It asks the model one question and returns two things: the text of the
answer, and the `usage` object with the token counts.

- `openai` is the client to call. The check passes its own; when nobody passes one, use the gateway's, from `client()`.
- Ask for the model `MODEL`, with `temperature=0`.
- Send two messages, in this order: the rules in `SYSTEM` as the system message, then the question as the user message.

The worked example shows a call with the same parts, for a librarian.

Ask the real model something with your own function:

```bash run
cd /workspace/08-first-call && python -c "from gateway import ask; answer, usage = ask('What does a surveyor do after an accident?'); print(answer); print(usage.prompt_tokens, usage.completion_tokens)"
```

This was its answer in eight of our twelve runs. In the other four it said nearly the same in other words, and that is fine:

```text
A surveyor inspects the damaged vehicle, documents the damage, and estimates repair costs. They submit a report to the insurer to help assess the claim.
42 34
```

Press **Check**. The check uses a pretend model, so it costs nothing.
:::

:::step{type=try title="A real answer, and its record"}
Now ask the real model:

```bash run
cd /workspace/08-first-call && python gateway.py
```

This is what it printed for us:

```text
A deductible is the amount you pay toward a covered repair before your motor insurer pays the rest. For example, with a ₹5,000 deductible on a ₹20,000 covered claim, you pay ₹5,000 and the insurer pays ₹15,000, subject to policy terms.
tokens: 40 in, 61 out
```

The two cost lines below it still say 0: they are the next task. Your answer may use other words, although the temperature is
0. We ran it twelve times. Eleven answers had an example like this one (56 or 61 tokens out), and one had no example at all
(31 tokens).

Now look at what the gateway recorded. `lab requests --last` is a small program in your lab machine. It shows the last
request as the gateway took it in, and the answer as it came back:

```bash run
lab requests --last
```

```text
2026-12-23 21:01:16 UTC  ai-chat -> openai/gpt-6-luna  40 in, 61 out

--- request ---
{"model": "ai-chat", "messages": [{"role": "system", "content": "You help motor insurance adjusters at Deccan Shield Insurance in Pune. Answer in at most two short sentences."}, {"role": "user", "content": "What is a deductible in motor insurance?"}], "temperature": 0, "max_tokens": 1024}

--- response ---
{"id": "chatcmpl-...", "object": "chat.completion", "created": 1798059675, "model": "gpt-6-luna", "choices": [...], "usage": {"prompt_tokens": 40, "completion_tokens": 61, "total_tokens": 101, ...}}
```

(We shortened the response: yours also shows the whole answer.)

Three things to notice:

- `ai-chat -> openai/gpt-6-luna`: the gateway mapped the name, and the response says which model answered.
- `"max_tokens": 1024`: the gateway added a cap on the answer's length, which you did not send. Gateways enforce policy.
  (`reasoning_effort` is not in this record: the gateway adds that one later, on the way to OpenAI.)
- 40 tokens in for a question of seven words: the system message counts too, on **every** call.

When an adjuster asks "why did Claimdesk say that?", this record is your answer.

:::tip
If a call stops with `RateLimitError`, read the end of the message. Either there were more than 60 calls in one minute (wait
a minute, then run it again), or your tokens for today are used up (they come back at midnight UTC). All real calls of this
course, each run once, add up to about a quarter of one day's tokens. So you can run out only if you repeat the big batches many
times.
:::
:::

:::step{type=history title="From research demo to rupees per call"}
:::before{title="Before: models you could not rent"}
Until 2020, a large language model was something a research lab trained and wrote papers about. Using one meant hiring
researchers and buying computers to run it.
:::

In June 2020 OpenAI opened an API for GPT-3, at first only for people who asked for access: a program could send text and
get text back, and pay per token. On 30 November 2022 ChatGPT made this kind of model famous with the public. Since then
small, cheap models have become good enough for many business tasks. OpenAI's **gpt-4o-mini** (July 2024) was one of them;
**gpt-6-luna** (September 2026) replaces it, for less money. It is the one this lab uses.

Paying per token changed how software is built and sold. A feature now has a **running cost** per use, like electricity,
and an FDE is often the first person asked to estimate it.

:::solved
Rent a model per token through an API, instead of building one.
:::

:::timeline
- **June 2020** The OpenAI API opens with GPT-3.
- **30 November 2022** ChatGPT launches.
- **18 July 2024** gpt-4o-mini is released: $0.15 per million tokens in, $0.60 out.
- **22 September 2026** gpt-6-luna is released: $0.10 in, $0.50 out.
- **14 January 2027** OpenAI switches gpt-4o-mini off.
:::

:::funfact
"Token" prices are quoted per million tokens because single calls are so cheap: one call in this chapter costs about a
third of a paisa.
:::
:::

:::step{type=concept title="Tokens into rupees" file="08-first-call/gateway.py" line="26-36"}
OpenAI's price list for gpt-6-luna, December 2026 (lines 7 and 8):

- **$0.10 per million input tokens** (`prompt_tokens`);
- **$0.50 per million output tokens** (`completion_tokens`): writing costs five times as much as reading.

If your file still says 0.15 and 0.60, you started this chapter when the lab used the older model. Change the two numbers
now.

Deccan Shield thinks in rupees, so line 9 holds the rate from their finance sheet, `RS_PER_USD = 88.0` (an assumption:
write down where it came from, and update it).

Here is our call from the last step, worked out by hand:

| | Tokens | Price of a million | Cost |
|---|---|---|---|
| in | 40 | $0.10 | $0.0000040 |
| out | 61 | $0.50 | $0.0000305 |
| together | | | $0.0000345 |
| in rupees, at 88 | | | about Rs 0.0030 |

One call is nothing. The question finance asks is **per month**, and for the size Claimdesk might grow to, not just the
pilot. The Pune pilot is about 57 claims a quarter. If it works, Deccan Shield will want it in all its claims offices:
about 40 claims a day, each needing a couple of model calls. So size it at 80 calls a day: `monthly_rs(usage, 80)`
is the price of 80 such calls a day, for 30 days.

Do not round inside `cost_rs`: rounding Rs 0.0030 to two places gives Rs 0.00, and multiplying zero by 2,400 calls still
gives zero. Round once, at the end, in `monthly_rs`.
:::

:::step{type=task task=call_cost title="Your turn: what each call costs"}
Write the two functions that finance asked for:

- `cost_rs(usage)`: what one call cost, in rupees, not rounded. The table in the last step is the calculation.
- `monthly_rs(usage, calls_per_day, days=30)`: what that many calls a day cost over all the days, rounded to 2 places.

For a call with 1,000 tokens in and 500 out, `cost_rs` gives 0.0308, and 80 such calls a day for 30 days give 73.92. Try
exactly that, without calling the model. `SimpleNamespace` makes a small object with the fields you name, so it can stand in
for the model's `usage`:

```bash run
cd /workspace/08-first-call && python -c "from types import SimpleNamespace; from gateway import *; usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=500); print(cost_rs(usage), monthly_rs(usage, 80))"
```

```text
0.0308 73.92
```

Press **Check**.
:::

:::step{type=try title="The first cost estimate"}
```bash run
cd /workspace/08-first-call && python gateway.py
```

```text
...
tokens: 40 in, 61 out
this call: Rs 0.0030
80 such calls a day for 30 days: Rs 7.29
```

**Rs 7.29 a month** for 80 short questions a day. Your number may lie anywhere between about Rs 4 and Rs 8, because a shorter
answer costs less. Real Claimdesk calls will be bigger: a whole claim email and policy clauses go in, and a structured answer
comes out. So you will measure again in Part 5, on two weeks of traffic. But the shape of the answer is already clear, and
worth saying to Meera early: the model costs a few rupees a month; the adjusters' 10.8 hours a week cost far more.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Deccan Shield want every model call to go through a gateway?
:::
- [ ] The model answers more carefully behind a gateway
- [ ] The `openai` library does not work in a company's network
- [x] One place holds the real key, limits the spend and records every call
:::explain
The gateway is about control: secrets, spend and audit. The model and your code are the same with or without it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A call has 2,000 tokens in and 100 out. Which part costs more?
:::
- [x] The input: $0.0002 against $0.00005
- [ ] The output, because an output token costs five times as much
- [ ] Both parts cost the same
:::explain
2,000 tokens at $0.10 per million are $0.0002, and 100 tokens at $0.50 per million are $0.00005. Output is dearer per token,
but long inputs (emails, clauses, history) are often most of the bill. That is why chapter 10 sends only three clauses, not
the whole policy.
:::
:::

:::step{type=deep-dive title="Go deeper: gateways in production"}
**Products.** Teams use LiteLLM, Portkey, Kong AI Gateway, Azure API Management or a cloud provider's own gateway. They
add the same things as LabBox's: keys, budgets, rate limits, logs, and routing between models.

**Logs contain customer data.** Every request holds a claim email, and the gateway writes it down. Agree with the customer's security
team how long such logs are kept and who can read them. Chapter 17 replaces phone numbers and addresses before an email leaves your
program, so the gateway's log does not get them either.

**Measure, do not estimate.** Use the real token counts from a day of traffic, per step, for the monthly figure. Estimates
from one test call are usually low.

**Caching.** OpenAI remembers the beginning of a prompt by itself when at least 1,024 tokens at the start are exactly the
same as before. For gpt-6-luna such remembered tokens cost a tenth of the normal price. Our prompts are shorter than that,
so it saves nothing here; with a long rule book in the system message it would. Chapter 18 stores whole answers, where that
is safe.
:::

:::step{type=recap}
You can now:

- call a language model through a gateway that holds the key, with system and user messages;
- read the gateway's record of a request, and explain why enterprises insist on one;
- turn token counts into rupees per call and per month, rounding only at the end;
- give the customer a first cost estimate, and say what it does not include yet.

Next, chapter 9: from questions to work. Read a claim email and get the six fields an adjuster needs, in a shape code can
check.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-08-notes.webp" alt="Handwritten notes about the first model call and its cost: Every model call goes through the gateway. The gateway keeps the key, the budget and a log. Your code gets a lab token, never the real key. Output tokens cost four times input tokens. Round only the final monthly total. 80 calls a day cost about Rs 6 a month." ai="true"}
One page of notes for this chapter, drawn in November 2026 with the prices of that month's model: output four times the input,
about Rs 6 a month. With gpt-6-luna it is five times, and about Rs 7.
:::
:::

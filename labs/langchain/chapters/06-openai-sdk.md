:::step{type=story title="The same call, with less to get wrong"}
Chapter 5 built the request by hand: the URL, the header, the JSON keys, the path to the answer. Each was a chance for a
typo that only fails at run time. And it had no retries: if the gateway is busy for a second, the call just fails.

Most providers ship an official **SDK** (software development kit: a library made by the provider for its own API)
that does this for you. OpenAI's Python SDK knows every field, gives you typed objects with autocomplete, retries busy
calls, and applies timeouts. It also reads the token usage for you, which Navin needs to know what each answer costs.

:::mission
Build an OpenAI client with a timeout and retries, then ask Navin's question and read both the answer and its token
usage.
:::
:::

:::step{type=concept title="A client, then a call" file="06-openai-sdk/sdk.py" line="9-19"}
Two objects:

| Object | Made | Holds |
|---|---|---|
| the client, `OpenAI(...)` | once, at start-up | base URL, key, timeout, retries, a pool of HTTP connections |
| the completion, what `create(...)` returns | once per question | the answer, its token usage and more |

The client is where you say *how* to call: where to, with which key, and how patient to be. Here is one for an imaginary
service about train times (only to read):

```python
from openai import OpenAI

trains = OpenAI(base_url="https://trains.example/v1", api_key="abc123", timeout=10, max_retries=5)
```

- `base_url` and `api_key` say where the calls go and who is asking. Without them the SDK looks for the environment
  variables `OPENAI_BASE_URL` and `OPENAI_API_KEY` by itself. Writing them down makes it obvious where the client points.
- `timeout=10` gives up on a call after 10 seconds. The SDK's own default is 10 **minutes**, far too long for a help desk.
- `max_retries=5` tries a failed call up to five more times, and waits a little longer each time.

The client's method `chat.completions.create(...)` makes the call. It takes the parts of chapter 5's JSON body as named
arguments, `model=` and `messages=`, and the SDK adds the URL and the header. What comes back is not a dictionary but an
**object**, so names are written with a dot:

| Chapter 5 | With the SDK |
|---|---|
| `reply["model"]` | `completion.model` |
| `reply["choices"][0]["finish_reason"]` | `completion.choices[0].finish_reason` |
| `reply["usage"]["total_tokens"]` | `completion.usage.total_tokens` |

Your editor knows these names and completes them, and a wrong one fails at once with an `AttributeError`.

**Which errors are tried again?** The SDK in your lab (version 3.76.1) repeats only what may pass by itself: a lost
connection, a timeout, and the HTTP codes 408 (request timeout), 409 (conflict), 429 (too many requests) and 500 and above
(server errors). We let a small test server answer with each code: with `max_retries=2` it was called 3 times for a 429 and
once for a 401. A bad key stays bad, however often you try.
:::

:::step{type=history title="SDKs generated from the API"}
:::before{title="Hand-written clients"}
OpenAI's first Python library (2020) was written by hand, so every new API feature had to be added to it by hand too,
and responses came back as loose, dictionary-like objects with no types.
:::

In **November 2023** OpenAI released version 1.0 of `openai-python`, rewritten so that most of it is **generated** from
the API's own specification by a tool (from the company Stainless). A new API field appears in the SDK automatically,
with types. That version ran on `httpx`, the library you used in chapter 5. Releases have been frequent since; your lab
has version 3.76.1, which runs on **httpx2**, a new library that continues `httpx`. In **March 2025** OpenAI added a
second, newer endpoint, the **Responses API**; Chat Completions remains the format most other providers and gateways
speak, so this course uses it.

:::solved
**Typed, current, resilient.** Fewer typos, autocomplete in the editor, and retries and timeouts without writing them.
:::

:::timeline
- **2020** The first openai Python library.
- **2023** v1.0: generated from the API specification.
- **2025** The Responses API added.
:::
:::

:::step{type=task task=sdk_client title="Your turn: the client" file="06-openai-sdk/sdk.py" line="9-12"}
`client()` returns `None`. Make it return an OpenAI client with these settings:

| Setting | Value |
|---|---|
| where the calls go | what the environment variable `OPENAI_BASE_URL` holds |
| the key | what the environment variable `OPENAI_API_KEY` holds |
| patience | give up on a call after 60 seconds |
| second chances | try a failed call up to 2 more times |

You read both environment variables in chapter 5 (the first two lines of its `ask`), and `os` is imported here too.

The usual slips:

- Writing the 60 seconds in quotes. A text is not a number, and the SDK says so: `TypeError: Invalid timeout: expected a
  number, ...`.
- Copying the address or the key into the code. It works today, and the key then travels with your code to wherever you
  put it.

See your client before you press Check:

```bash run
cd /workspace/06-openai-sdk && python -c 'from sdk import client; c = client(); print(c.base_url, "| timeout", c.timeout, "| retries", c.max_retries)'
```

```text
http://gateway:9002/llm/v1/ | timeout 60 | retries 2
```

(The address is the lab's gateway. The number in yours may differ.)

Press **Check**.
:::

:::step{type=task task=sdk_ask title="Your turn: ask, and read the usage" file="06-openai-sdk/sdk.py" line="15-19"}
`ask(openai, question)` gets the client you just built and a member's question. It returns an empty text and `None`. Make
it do the same as chapter 5, with the SDK:

- Ask the model `ai-chat`, with the same two messages: `SYSTEM` as the system message, then the question. Ask it once for
  each question: every call costs money, and the one reply holds both the text and the usage.
- Return two things: first the text of the answer, then the usage object, whole. `main.py` reads
  `usage.prompt_tokens` and `usage.completion_tokens` from it.

The path to the text is the one from chapter 5, written with dots.

The usual slips:

- `completion["choices"]`, with square brackets and a name: `TypeError: 'ChatCompletion' object is not subscriptable`. Names
  take a dot; only the position in a list stays in square brackets.
- Returning only the text. `main.py` waits for two values, `answer, usage = ask(...)`.

```bash run
cd /workspace/06-openai-sdk && python main.py
```

Press **Check**.
:::

:::step{type=try title="One honest answer, one invented rule"}
A real run (your words will differ a little):

```text
$ python main.py
Please contact the Pimpalgaon Farmers’ Cooperative to check whether tomato cold storage is available. I don’t have current details on its storage services.

60 tokens in, 33 tokens out
```

The SDK works: the answer, and the usage as attributes. The answer is honest too. Nobody has told Navin about the cold
store, and it says so. (The co-op does store tomatoes, at Rs 2 a crate a day. Navin gets that fact in chapter 9.)

Now ask something every farmer wants to know. Ask it five times, because the words change from call to call:

```bash run
cd /workspace/06-openai-sdk && for i in 1 2 3 4 5; do python -c 'from sdk import ask, client; print("-", ask(client(), "When do I get my money after my onions are sold?")[0])'; done
```

```text
- You’ll get your money after the cooperative receives payment for your onions and finishes the sale records. Please ask the office for the expected date, as it can vary by sale.
- You’ll get your money after the sale is recorded and the payment is processed by the cooperative. Please ask our office for the expected date for your sale.
- You’ll get paid after the cooperative receives the buyer’s payment and completes the sale records. Ask the office for the expected date for your batch, as timing can vary.
- You’ll get paid after the cooperative receives the buyer’s payment and completes the sale records. Please ask the cooperative office for the expected date for your sale.
- You’ll get paid after the cooperative receives the buyer’s payment and finishes the sale records. Please ask the office for the expected date for your onion sale.
```

Read them as a member. Four of the five sound like a rule of this co-op: first the buyer pays, then the papers are done,
then you get your money. Nobody told Navin that rule, and it is wrong. The co-op's rule book promises the money **within 3
working days of the sale**, and says nothing about the buyer.

In ten more runs, five answers had the same invented condition, and none said "I do not know this co-op's rule". Your five
may name another one. In a later run we read "after the sale is confirmed and the accounts are settled", and "after the
cooperative completes the sale and checks the final weight and price". Those are invented in the same way. A farmer who
believes it may wait for weeks and never ask. This is the **hallucination** problem: a likely sentence, said with full
confidence, about something the model was never told. The same model was honest about tomatoes a minute ago, so you cannot
know in advance which kind of answer you will get. That is why chapter 9 exists.
:::

:::step{type=predict title="Guess first"}
:::question
The gateway answers 429 (too many requests) on the first try and works on the second. With `max_retries=2`, what does
your code see?
:::
- [ ] An exception, because the first try has failed
- [ ] Two results: the error first, the answer after it
- [x] The answer, a little later than usual, and no sign of the error
:::explain
The SDK waits about half a second and tries again by itself. Retries turn a short-lived error into a small delay, and your
code never hears about it. Only when all three tries fail does it raise an exception.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `completion.usage.prompt_tokens` count?
:::
- [x] Everything the model read, with the formatting
- [ ] The member's question, without the system message
- [ ] The question and the answer together
:::explain
The system message, the question and the marks around them are all input, so all of it is counted and paid for. The answer
is counted apart, in `completion_tokens`, because output has another price.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Navin said that a farmer is paid only after the buyer has paid. Where did that rule come from?
:::
- [ ] From the co-op's web page, which the model reads during the call
- [x] The model made it up from what is usual elsewhere
- [ ] From a temperature that was set too high for a help desk
:::explain
The model reads nothing but the messages you send. It knows the world in general, not your co-op, so it wrote what sounds
likely. Temperature is not the reason: at temperature 0 one of our three tries had the same invented rule. Facts must be
given to the model (chapter 9, and retrieval in Part 4).
:::
:::

:::step{type=deep-dive title="Go deeper: the SDK in production"}
**One client per program.** A client holds a pool of connections; make it once and reuse it, not once per question.

**Async.** `AsyncOpenAI` has the same methods, used with `await`, so one program can wait for many answers at once:
useful for a web server answering many members together.

**Errors.** The SDK raises typed exceptions (`openai.RateLimitError`, `openai.APITimeoutError`,
`openai.AuthenticationError`), so you can handle each case on purpose. If you ever run commands faster than the lab's 60
calls a minute, you will meet the first one: `openai.RateLimitError: Error code: 429 - Too many requests: the limit is 60
a minute. Wait a few seconds and try again.` The two retries are over in less than two seconds, so they do not help
against a limit that counts whole minutes.
:::

:::step{type=recap}
You can now:

- build an OpenAI client with a base URL, key, timeout and retries;
- call `chat.completions.create` and read typed results and token usage;
- explain which errors are retried and why;
- recognise a confident hallucination about your own business.

Next, chapter 7: LangChain. One interface for every model, and messages as objects.

:::photo{src="/lesson-images/langchain/lc-06-notes.webp" alt="Handwritten notes about the OpenAI SDK: An SDK is the provider's own library for its API. Make one client and reuse it for every call. The SDK retries errors that may pass, like 429 and 500. A bad key, 401, is never retried. Usage reports tokens in and tokens out. Navin said no about tomatoes: wrong, and sure of itself." ai="true"}
One page of notes for this chapter. (It was drawn with an earlier model, which answered the tomato question with a wrong
"no". Today's model says that it does not know, and invents a rule about payments instead.)
:::
:::

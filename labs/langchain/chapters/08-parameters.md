:::step{type=story title="Steady answers, and no staring at an empty box"}
Two complaints came back from the first members who tried Navin. One asked the same question twice and got two
differently worded answers, and wondered which was right. Another waited for an answer with nothing on the screen,
decided the app was broken, and closed it a second before the answer appeared.

Both have simple fixes. **Model parameters** (settings sent with every request) make answers steady and short:
`temperature` (chapter 4's softmax knob) and `max_tokens` (a ceiling on the answer's length, and so its cost).
**Streaming** shows the answer as it is written, one piece at a time (a **chunk** is one such piece), the way chat apps do:
the model is no faster, but the wait feels much shorter.

:::mission
Build a model with a temperature of 0 and a 120-token ceiling, then stream an answer piece by piece and time the first
piece.
:::
:::

:::step{type=concept title="The parameters that matter" file="08-parameters/params.py" line="8-10"}
`init_chat_model` passes parameters to the model class, and they travel in the request:

| Parameter | What it does | Navin uses |
|---|---|---|
| `temperature` | How adventurous the next-token choice is (chapter 4) | 0: the same question gets (nearly) the same answer |
| `top_p` | Another way to narrow that choice: only the most likely tokens stay in the draw | not set |
| `max_tokens` | The longest answer allowed; the model stops there | 120: a help desk answer, not an essay |
| `stop` | A text that ends the answer when the model writes it | not set |
| `reasoning_effort` | How long the model may think before it answers | not set, and our gateway then switches it off |
| `timeout`, `max_retries` | As in chapter 6 | defaults |

They are all named arguments. A model that writes a friendly letter to all members could be built like this:

```python
letters = init_chat_model("openai:ai-chat", temperature=0.8, max_tokens=600)
```

(OpenAI's own API now calls the ceiling `max_completion_tokens`. LangChain keeps the shorter name and translates it for
you, so you will see the long one only when you look at the raw request.)

A setting is easiest to understand on real answers. The next step shows three of them at work, before you choose Navin's.
:::

:::step{type=example title="See it: the same question, five times" file="08-parameters/try_settings.py" line="22-32"}
`try_settings.py` is ready to run. It asks the model for a slogan for the co-op's onion stall: five times at temperature 0,
five times at temperature 1, and five times at temperature 1 with a very low `top_p`.

```bash run
cd /workspace/08-parameters && python try_settings.py temperature
```

```text
{'temperature': 0}
    Co-op onions: Freshness in every layer.
    Co-op onions, grown together, loved everywhere.
    Co-op onions, grown together, loved everywhere.
    Co-op onions: Freshness in every layer.
    Co-op onions: layers of goodness!
{'temperature': 1}
    Co-op onions, fresh from the farm!
    Tear Into Freshness, Grown Together
    Rooted in flavor, grown together.
    Tears of joy, onions for all!
    Co-op onions: fresh, local, tearfully good!
{'temperature': 1, 'top_p': 0.1}
    Co-op onions: layers of goodness!
    Co-op onions, grown together, loved everywhere.
    Co-op onions: Freshness in every layer!
    Co-op onions, grown together, loved everywhere.
    Co-op onions: layers of goodness!
```

Look at the first five. That is temperature 0, and still three slogans take turns. Five calls prove little, so we asked
twenty times with each setting and counted. (A capital letter or an exclamation mark did not count as a difference.)

| Setting | Different slogans in 20 calls | The most frequent one came |
|---|---|---|
| temperature 0 | 3 | 10 times |
| temperature 1 | 15 | 3 times |
| temperature 1, `top_p` 0.1 | 5 | 9 times |

- **Temperature 0**: the most likely token wins, so the same few slogans come again and again. Why not always the same one?
  A slogan can begin in several ways that are almost equally likely. Then a tiny difference between two calls is enough, and
  another beginning wins.
- **Temperature 1**: less likely slogans get their chance too, and nearly every call brings a new one. Your list will differ
  from ours. For a slogan that is welcome. For an onion rate it is not.
- **`top_p` 0.1**: before the draw, everything is thrown away but the most likely tokens that together reach 10%. Usually
  only one token is left, so the answers are almost as steady as at temperature 0, although the temperature is 1.

Both settings narrow the same choice. OpenAI's advice is to change one of them and leave the other alone. We change the
temperature.

Now a ceiling that is too low. This asks why onion prices rise in the monsoon, and allows 20 tokens:

```bash run
python try_settings.py cut
```

```text
Onion prices often rise during the monsoon because rain disrupts both supply and storage

finish_reason: length
```

The sentence just ends. The model does not write a shorter answer because of `max_tokens`; it is cut off. The reply says so:
`finish_reason` is `length`. A finished answer says `stop`. A careful program looks at that field before it shows an answer.

Keep one thing in mind for the whole course: temperature 0 makes answers **steady, not guaranteed identical**. Providers do
not promise it. How steady an answer is depends on the question. We asked the finished Navin of chapter 9 ten times for
today's onion rate, and read the same sentence ten times. There is only one good answer, and it stands in the prompt.
:::

:::step{type=task task=steady_model title="Your turn: a steady model" file="08-parameters/params.py" line="8-10"}
`steady_model()` returns `None`. Make it return Navin's chat model from chapter 7, with one thing more:

- the same provider and model (`openai`, `ai-chat`);
- the steadiest temperature, so that the same question gets nearly the same answer;
- no answer longer than **120 tokens**.

The usual slips:

- Forgetting the ceiling. The model works, and Check then says that no limit arrived.
- Building the model without returning it.

See your model answer before you press Check. Run it twice: the two answers should be nearly the same.

```bash run
cd /workspace/08-parameters && python -c 'from params import steady_model; print(steady_model().invoke("Why do onion prices rise in the monsoon? One sentence.").content)'
```

```text
Onion prices often rise during the monsoon because heavy rains damage crops and disrupt harvesting, storage, and transport, reducing supply.
```

Press **Check**.
:::

:::step{type=concept title="Models that think before they answer" file="08-parameters/try_settings.py" line="35-41"}
In chapter 4 a model wrote its answer token by token, from the first word on. A **reasoning model** can do something else
first: it writes notes for itself, checks them, and only then writes the answer. You never see those notes, but you pay for
them, because OpenAI counts them as output tokens. `reasoning_effort` says how much of this the model should do.

The model behind Navin can reason. Our gateway switches it off unless you ask for it, because most help desk answers should
be quick and cheap. Here is a question where that hurts. A member stores 37 crates from 14 March to 9 June and takes 12 of
them out on 2 May, at Rs 2 per crate per day. The right bill is **Rs 5,526**: 12 crates for 49 days and 25 crates for 87
days.

```bash run
cd /workspace/08-parameters && python try_settings.py reasoning
```

```text
none    Rs 6,882        8 tokens out, 1.8 seconds
low     Rs 5,526      228 tokens out, 3.3 seconds
medium  Rs 5,526      699 tokens out, 7.1 seconds
none    Rs 5,526      115 tokens out, 2.1 seconds  <- step by step
```

One run proves little, so we asked ten times with each setting:

| `reasoning_effort` | Right | Tokens out | Seconds |
|---|---|---|---|
| `none` | 0 of 10 | 8 | 1.1 to 1.6 |
| `low` | 9 of 10 | 234 to 526 | 2.5 to 4.4 |
| `medium` | 9 of 10 | 350 to 862 | 3.5 to 7.8 |
| `none`, and "step by step" in the question | 9 of 10 | 102 to 170 | 1.6 to 5.1 |

Without thinking, the model wrote ten different wrong amounts, all in the same sure tone. With it, nine of ten were right,
for 30 to 100 times the output tokens and two to five times the wait.

**The last row needs no setting at all.** The first three questions end with "Answer with the amount only." The last one ends
with "Work it out step by step. Write the amount alone in the last line." Chapter 4 explains why that helps: a model writes one
token after the other, and for each new one it reads everything that stands there already. When it has written "37 × 49 =
1,813", it can go on from there. When the first thing it writes must be the final amount, there is nothing to go on from. This
way of asking is called **chain of thought**. Researchers at Google described it in 2022, and reasoning models do the same in
their hidden notes. The sentence costs nothing to try, on any model. Your program then has to pick the answer out of the text,
and that is why we ask for the amount in the last line.

And one in ten was still wrong. So all of this helps, but a bill belongs to plain Python, which is right every time. In
chapter 10 the model learns to ask your Python code.

Two surprises wait for anyone who switches reasoning on in an existing program:

- A model that reasons accepts no temperature. With `temperature=0` and `reasoning_effort="low"` together, the call stops
  with `Unsupported value: 'temperature' does not support 0.0 with this model. Only the default (1) value is supported.`
  Remove the temperature, and `top_p` too.
- The hidden notes count towards `max_tokens`. We allowed 120 tokens for the bill at `medium`: all 120 went into the notes,
  the answer came back **empty**, with `finish_reason` `length`, and the 120 tokens were paid for.

**In a project of your own, nobody switches it off for you.** With your own OpenAI key, `gpt-6-luna` thinks at `medium` unless you
say otherwise (OpenAI's page about the model, December 2026). Then `temperature=0` alone already stops with the error above. So
write both settings:

```python
init_chat_model("openai:gpt-6-luna", temperature=0, reasoning_effort="none")
```

The last chapter has the whole list of what changes when you take Navin home.
:::

:::step{type=history title="Pushing text to the browser"}
:::before{title="Ask, wait, then everything at once"}
On the early web a page asked the server for data and waited for the whole reply. A long answer meant a long blank
wait.
:::

**Server-Sent Events** (SSE), first drafted in **2004** for HTML5, a W3C Recommendation in **2015** and part of the HTML standard today, let a server keep
one HTTP response open and send small messages through it as they become ready: lines of `data: ...`, one after another.
The major model APIs (OpenAI, Anthropic, Google) stream answers this way. Each event carries the next few characters of
the answer; the last event of the API we use says `data: [DONE]`.

:::solved
**Time to first word.** The member starts reading as soon as the first token exists, instead of after the last.
:::

:::timeline
- **2004** Server-Sent Events drafted for HTML5.
- **2015** A W3C Recommendation.
- **2023** Streaming chat answers become the norm.
:::
:::

:::step{type=concept title="stream instead of invoke" file="08-parameters/params.py" line="13-16"}
Every LangChain chat model has `stream`, with the same input as `invoke`. Instead of one `AIMessage`, it **yields**
`AIMessageChunk`s: it hands them to your loop one by one, as they arrive. The poet of chapter 7 would write like this:

```python
for chunk in poet.stream("Write one line about the first rain."):
    print(chunk.content, end="", flush=True)   # a few characters at a time
```

- The loop runs once for every chunk, and waits in between until the next one comes.
- `chunk.content` is the new piece of text, not the whole text so far.
- `end=""` keeps the pieces on one line, and `flush=True` shows them at once instead of when the line is full.

**Handing on a piece.** Who should see the pieces? Today your terminal, later a web page, in a test nobody. So
`stream_answer` does not print. It is given a function, `on_piece`, and calls it with every piece. A function can be passed
like any other value, by its name without brackets:

```python
def loud(word):
    print(word.upper())

def greet(names, on_name):
    for name in names:
        on_name(name)          # calls whatever function was passed in

greet(["Asha", "Ravi"], loud)  # ASHA, then RAVI
```

At the end the caller also wants the whole answer. Many small texts in a list become one with `"".join(...)`:
`"".join(["On", "ion", " rate"])` gives `"Onion rate"`.

Near the end of a stream, one empty chunk carries the finish reason and another the token usage (we looked inside a real
stream: 38 chunks, 4 of them empty).
:::

:::step{type=task task=stream_tokens title="Your turn: stream the answer" file="08-parameters/params.py" line="13-16"}
`stream_answer(model, question, on_piece)` returns an empty text. Make it stream an answer:

- The model gets the same two messages as in chapter 7: `SYSTEM`, then the question. Ask for a stream, not for the finished
  answer. One stream is enough: its pieces are the whole answer, and a second call would cost money again.
- `on_piece` is called with the **text** of each piece, the moment that piece arrives and before the next one is waited for.
- At the end, `stream_answer` returns the whole answer as one text.

The usual slips:

- Collecting everything first and calling `on_piece` afterwards. Then nothing appears until the answer is finished, which
  is what streaming is meant to avoid.
- Handing over the chunk itself instead of its text. `main.py` would print whole message objects.

```bash run
cd /workspace/08-parameters && python main.py
```

Press **Check**.
:::

:::step{type=try title="Watching Navin write"}
```text
$ python main.py
[][On][ion][ prices][ often][ rise][ in][ the][ mon][soon][ because][ heavy][ rain][ can][ damage][ crops][ and][ make][ harvesting][ and][ transport][ harder][.][ Wet][ onions][ also][ spoil][ more][ easily][,][ so][ less][ good][-quality][ stock][ reaches][ the][ market][.][][][]

first piece after 890 ms, all 198 characters after 1334 ms
```

Each pair of brackets is one chunk, exactly as it arrived: mostly one token each (`[mon][soon]` is one word in two
tokens, as in chapter 2). In this run the **first piece of text arrived after 890 ms**, the whole answer after 1334 ms.
Times depend on the network and on how busy the provider is: in three more runs the first piece came after 0.7 to 0.9
seconds and the whole answer after 1.0 to 1.3 seconds. Either way, the member starts reading about half a second before
the answer is finished. The longer the answer, the bigger that gain.

Look at the edges too: an empty chunk `[]` first (it only says which provider answered) and three empty ones at the end.
One carries the finish reason, one the token usage, and the last one only says that it is the last. Code that shows pieces
must cope with empty ones; `main.py` starts its timer only at the first piece that has text.
:::

:::step{type=predict title="Guess first"}
:::question
Does streaming make the whole answer arrive sooner?
:::
- [ ] Yes: the model writes faster when it sends small pieces
- [x] No: only the first words come sooner
- [ ] No: sending many small pieces makes the whole answer much slower
:::explain
The model writes at the same speed. Streaming changes when you see the words: time to first token is what people feel.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An answer stops in the middle of a sentence. What is the likely cause?
:::
- [ ] Temperature 0, because the model ran out of choices
- [ ] Streaming, because the last piece was lost on the way
- [x] The answer reached its `max_tokens`
:::explain
The ceiling cuts the answer, and `finish_reason` says `length`. Raise it, or ask for shorter answers in the system message.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Navin use temperature 0?
:::
- [x] A fact should get nearly the same answer every time
- [ ] An answer at temperature 0 costs fewer tokens
- [ ] At temperature 0 the model cannot invent anything any more
:::explain
A low temperature favours the most likely tokens, so the answers are steady. Steady is not the same as true: in chapter 6
the invented rule about payments came at temperature 0 too.
:::
:::

:::step{type=deep-dive title="Go deeper: streaming in an app"}
**To a browser.** A web server (chapter 27) forwards each piece as its own Server-Sent Event, so the member's screen
fills in as Navin writes.

**Async streaming.** `astream` is the same with `async for`, so one server can stream to many members at once.

**Cost of a ceiling.** `max_tokens` is also a budget guard: one runaway answer cannot cost more than 120 output tokens
(the lab gateway adds its own ceiling of 1,024, chapter 5).

**Not every model takes every setting.** `temperature` and `top_p` come from the days when every model answered at once. If
you move Navin to another model, read its page first, and run one real question before you trust the change.
:::

:::step{type=recap}
You can now:

- set temperature and `max_tokens`, and explain what each does to answers and cost;
- say what `top_p` and `reasoning_effort` do, and what reasoning costs;
- make a model work step by step, with a setting or with one sentence in the question;
- stream an answer with `model.stream` and handle every piece;
- measure time to first piece, from a real run;
- handle empty chunks at the start and end of a stream.

Next, chapter 9: the confident wrong answers from chapters 5 and 6, and what every answer costs.

:::photo{src="/lesson-images/langchain/lc-08-notes.webp" alt="Handwritten notes about parameters and streaming: Temperature 0 gives steady answers, not always identical ones. max_tokens is a ceiling on the length of an answer. stream yields the answer chunk by chunk. In our runs the first piece came in about 0.8 to 1.3 seconds. The finish reason and token usage come in empty chunks at the end. Streaming does not make the model faster; it shows words sooner." ai="true"}
One page of notes for this chapter. (The times on it were measured with an earlier model.)
:::
:::

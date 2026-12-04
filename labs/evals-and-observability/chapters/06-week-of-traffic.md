:::step{type=story title="A week of traffic, and nobody has read it"}
Ledgerline's first week is over: 300 conversations, 313 trader messages, every one of them now a trace with its ids, its
tokens, its timings and (with the PAN masked) its words. The team's instinct is to start measuring at once: a hallucination
score, a helpfulness score, a dashboard.

The people who build evaluations for a living say: not yet. First read. A score measures what you decided to measure, and
in week one you do not know yet what goes wrong for Ledgerline's traders. In chapter 1 three assertions caught one problem
and missed another that nobody had thought of. The only way to find the problems nobody thought of is to read real
conversations, many of them, with everything the assistant saw in front of you.

Reading needs two things first: the traces in a shape a person can read (one row per conversation, not hundreds of spans),
and a choice of which conversations to read, because nobody reads all of them.

:::mission
Turn the week's traces into a dataset, one row per conversation with its messages, tools, handbook sections, tokens and
time; then choose the 100 conversations to read: 20 on purpose and 80 at random.
:::
:::

:::step{type=concept title="From spans to a conversation" file="06-week-of-traffic/to_dataset.py" line="14-22"}
The image holds the whole week as traces once more, this time recorded with chapter 5's Ledgerline: conversation and
trader ids on every span, message content captured, PAN masked by the Collector. It is
`/opt/ledgerline/traces/week_full.jsonl` (`replay_week.py` in your folder makes the same file from scratch, with your own
Collector, in about fifteen minutes; you do not need to run it).

A conversation is spread over many spans: one `invoke_agent` per trader message, several `chat` spans, some `execute_tool`
spans. To read it as a whole:

| Field | Where it comes from |
|---|---|
| `messages` | the chat span that **ended last**: its `gen_ai.input.messages` hold everything the model was given, its `gen_ai.output.messages` the final reply |
| `tools` | the `execute_tool` spans, in start order, their `gen_ai.tool.name` |
| `retrieved` | the tool messages from `search_handbook`: their JSON has `{"sections": [{"id": ...}]}` |
| `tool_errors` | tool messages whose JSON has an `"error"` key |
| `turns`, `duration_ms` | the `invoke_agent` spans, counted and their durations summed |
| `input_tokens`, `output_tokens` | summed over the chat spans |

This is the step every LLM observability tool does when it "turns traces into a dataset": the trace is the raw record,
the dataset row is what people and evaluators read. Once you have it, any later chapter can ask any question of the week
without touching the spans again.

Check yourself: why take the messages from the chat span that ended **last**? (Each model call is given the whole history
so far; the last one saw every earlier message, tool result and turn.)
:::

:::step{type=task task=traces_to_dataset title="Your turn: one row per conversation" file="06-week-of-traffic/to_dataset.py" line="14-23"}
In `to_dataset.py`, finish `rows(path)`:

1. Read the spans with `spans.read(path)` and group them by `gen_ai.conversation.id`.
2. For each conversation, build the row from the table above. `gen_ai.input.messages` and `gen_ai.output.messages` are
   JSON strings: `json.loads` them, and join the two lists.
3. Return the rows sorted by conversation id. `duration_ms` is rounded to one place.

```bash run
cd /workspace/06-week-of-traffic && python to_dataset.py
```

Captured in this lab with the finished code: `300 conversations`. The first row begins:

```text
{"conversation_id": "c001", "trader_id": "T109", "messages": [{"role": "system", "content": "You are Ledgerline, ... The trader you are helping: Jyoti Embroideries (24****1ZA), Surat."}, {"role": "user", "content": "Please draft a tax invoice for Shree Ambica Sarees, GSTIN 24****1ZB: 500 metres of polyester yarn at Rs 220 a metre ...
```

The PAN is masked even inside the trader's own question: the Collector masked every attribute on the way out. Press
**Check**.
:::

:::step{type=history title="Counting a nation by machine"}
The United States counted 50 million people in 1880, and took eight years to tabulate the results by hand. For 1890,
Herman Hollerith's electric tabulating machine read a punched card per person, and the population count was announced
in a matter of weeks. The census still counted everyone; what changed was that each answer became a record a machine
could sort and count in any way someone later asked.

:::photo{src="/lesson-images/evals-and-observability/hollerith-census-1890.webp" alt="An engraving of a census office with clerks seated at Hollerith tabulating machines, card readers in front of them and dial counters on the wall" credit="Scientific American, 1890" license="Public domain" source="https://commons.wikimedia.org/wiki/File:1890_Census_Hollerith_Electrical_Counting_Machines_Sci_Amer.jpg"}
Hollerith's electric tabulating machines at work on the 1890 United States census. One card per person, read and counted by machine: the census became data that could answer questions nobody had planned.
:::

Your `dataset.jsonl` is Ledgerline's punched cards. But counting is not reading: a machine can tell you how many
conversations used `draft_eway_bill`, not whether any of them was wrong. For that, a person still reads, and has to choose
what to read.
:::

:::step{type=concept title="Random and on purpose" file="06-week-of-traffic/review_sample.py" line="10-15"}
Practitioners' advice for the first round of reading is about 100 conversations, chosen two ways:

- **At random**, most of them. Only a random sample tells you how common a problem is: if 16 of 80 random conversations
  fail, about a fifth of all traffic fails, give or take (chapter 14 puts a number on "give or take").
- **On purpose**, a smaller part: where trouble is likely. The most expensive conversations (many tool rounds, long
  histories), the slowest, and those where a tool returned an error. These find problems faster, but they say nothing about
  how common a problem is, because they were chosen for being unusual.

Keep the two apart, and label why each conversation was chosen, so a later count never mixes them. And make the random
part **reproducible**: `random.Random(42)` gives the same sample every time, so a colleague (or a check) can reproduce your
hundred exactly.

Check yourself: 3 of your 7 slowest conversations fail. Can you say that 43% of Ledgerline's traffic fails? (No: the
slowest were chosen for being slow. Only the random part estimates the rate for all traffic.)
:::

:::step{type=example title="Worked example: a seeded sample"}
Only to read:

```python
import random
ids = sorted(["c003", "c001", "c002", "c005", "c004"])
print(random.Random(42).sample(ids, 2))     # the same two every run
```

1. Sort before sampling: a dict or a set may list the same ids in a different order, and then the same seed picks
   different conversations.
2. `random.Random(42)` is its own generator; the global `random.seed` would be changed by any other code that uses random.
3. Sampling **without** replacement (`sample`) never picks one conversation twice.
:::

:::step{type=task task=review_sample title="Your turn: the hundred to read" file="06-week-of-traffic/review_sample.py" line="10-16"}
In `review_sample.py`, finish `sample(rows)`, never choosing a conversation twice:

1. The 7 with the most `input_tokens`, labelled `"expensive"`.
2. The 7 slowest by `duration_ms` not already chosen, `"slow"`.
3. The first 6, by conversation id, with `tool_errors`, not already chosen, `"tool_error"`.
4. Then 80 with `random.Random(42).sample(rest, 80)`, where `rest` is every other conversation id, sorted: `"random"`.

Return `[{"conversation_id", "why"}]` in that order.

```bash run
cd /workspace/06-week-of-traffic && python review_sample.py
```

Captured in this lab with the finished code:

```text
100 to review: {'expensive': 7, 'slow': 7, 'tool_error': 6, 'random': 80}
```

The six tool-error conversations are an invalid GSTIN, three garments asked without a price, a reminder for a paid
invoice and an e-way bill for an invoice too small to need one: a tool error is often Ledgerline working correctly. You will see that in the next chapter, when you read them. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why not read the 100 most expensive conversations instead of a random sample?
:::
- [ ] Expensive conversations never fail
- [x] They show one kind of conversation; the failures in cheap, everyday ones would stay unseen
- [ ] Reading expensive ones takes too long
:::explain
Targeted picks find trouble quickly where trouble is likely; random picks find trouble you did not expect, and tell you how
common it is. A good first sample has both, labelled.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your colleague runs `review_sample.py` on the same dataset and gets a different hundred. What is the likely cause?
:::
- [ ] Random samples always differ
- [x] The ids were not sorted before `Random(42).sample`, so the input order differed
- [ ] Their Python version has a different random
:::explain
A seed fixes the choices only for the same input in the same order. Sort first, and the hundred is the same on every
machine.
:::
:::

:::step{type=deep-dive title="Go deeper: datasets from traces"}
- **Keep the link.** A dataset row should keep its conversation and trace ids, so you can always go back to the full trace
  in Phoenix.
- **Version the data.** The week's dataset is a fixed file; a dataset that silently changes under an evaluation makes two
  runs incomparable. Chapter 9 adds a content hash.
- **Tool platforms.** Phoenix, Langfuse and others build datasets from traces in their UI, and attach scores and labels to
  traces. The idea is the same as `to_dataset.py`; owning the code means you can read it.
- **Sources:** Hamel Husain and Shreya Shankar, LLM evals FAQ (sampling for error analysis); OpenTelemetry GenAI
  conventions (content attributes); US Census Bureau history of the 1890 census and Hollerith's machine.
:::

:::step{type=recap}
You can now:

- turn a week of traces into one readable row per conversation, with what it said, did, read, cost and took;
- explain why people read real conversations before choosing metrics;
- draw a review sample that is part random (to estimate how common problems are) and part targeted (to find them fast);
- keep a sample reproducible with a seeded generator and sorted input.

Next, chapter 7: reading the hundred, one at a time, and finding out how much two readers agree.
:::

:::step{type=story title="A week of traffic, and nobody has read it"}
Ledgerline's first week is over: 300 conversations, 313 trader messages, every one of them now a trace with its ids, its
tokens, its timings and (with the PAN masked) its words. The team's instinct is to start measuring at once: a hallucination
score, a helpfulness score, a dashboard.

The people who build evaluations for a living say: not yet. First read. A score measures what you decided to measure, and
in week one you do not know yet what goes wrong for Ledgerline's traders. In chapter 1 your three assertions caught one
problem and missed another that nobody had thought of. The only way to find the problems nobody thought of is to read real
conversations, many of them, with everything the assistant saw in front of you.

Reading needs two things first: the traces in a shape a person can read (one row per conversation, not hundreds of spans),
and a choice of which conversations to read, because nobody reads all of them.

:::mission
Turn the week's traces into a dataset, one row per conversation with its messages, tools, handbook sections, tokens and
time; then choose the 100 conversations to read: 20 on purpose and 80 at random.
:::
:::

:::step{type=concept title="From spans to a conversation" file="06-week-of-traffic/spans.py" line="16-26"}
The image holds the whole week as traces once more, this time recorded with the ids on every span, with message content
switched on, and with every PAN masked by the Collector. The file is `/opt/ledgerline/traces/week_full.jsonl`.

One conversation is spread over many spans. Look at one of them, c055. This prints its spans in the order they started, and
for every model call how many messages the model was given:

```bash run
cd /workspace/06-week-of-traffic && python - <<'EOF'
import spans
week = spans.read("/opt/ledgerline/traces/week_full.jsonl")
for s in sorted(week, key=lambda s: s["start_ns"]):
    if s["attributes"].get("gen_ai.conversation.id") == "c055":
        given = spans.messages(s["attributes"].get("gen_ai.input.messages"))
        print(f"{s['name']:28}{s['duration_ms']:7.1f} ms" + (f"  given {len(given)} messages" if given else ""))
EOF
```

Captured in this lab:

```text
invoke_agent ledgerline      4856.2 ms
chat lab-chat                1577.4 ms  given 2 messages
execute_tool draft_invoice      0.1 ms
chat lab-chat                1536.9 ms  given 4 messages
execute_tool validate_gstin     0.0 ms
chat lab-chat                1740.3 ms  given 6 messages
invoke_agent ledgerline      3513.9 ms
chat lab-chat                1293.3 ms  given 8 messages
execute_tool lookup_rate        0.0 ms
chat lab-chat                2220.3 ms  given 10 messages
```

Read it from top to bottom. There are two `invoke_agent` spans, so the trader wrote twice. A language model remembers
nothing between two calls. So Ledgerline sends the whole history with every call, and the history grows: 2 messages, 4, 6, 8,
10. That also tells you where the conversation is written down in full.

| Span | What you find on it |
|---|---|
| `invoke_agent ledgerline` | one per trader message; its duration is the time the trader waited for that reply |
| `chat lab-chat` | one per model call: `gen_ai.input.messages` is everything the model was given, `gen_ai.output.messages` is what it answered, and the token counts |
| `execute_tool ...` | one per tool call: `gen_ai.tool.name`, and when it ran |

`spans.py` in this folder reads such a file. `spans.read(path)` gives one plain dictionary per span. `spans.messages(value)`
takes the value of one of the two message attributes and returns a list of `{"role", "content"}`. It has to know several
forms. The Collector writes a list where it masked nothing, and JSON text where it masked something. And this week was
recorded in an older, flatter form, before Ledgerline wrote its messages in parts.

Every LLM observability tool does this step when it "turns traces into a dataset". The trace is the raw record; the row is
what people and evaluators read. Once you have the rows, every later chapter can ask any question about the week without
touching a span again.

Check yourself: c055 has five `chat` spans. Which one do you take to read the whole conversation, and what is missing on its
input? (The last one: it was given everything that came before. Only its own answer is missing there, the last reply, and that
is its output.)
:::

:::step{type=example title="Worked example: one row per tool"}
A dataset is the same data, grouped in another way. Before you group by conversation, here is the technique on another
question: which tools did Ledgerline use this week, how often, for how many traders, and how slow were they at worst?

```bash run
cd /workspace/06-week-of-traffic && python - <<'EOF'
import spans
by_tool = {}
for s in spans.read("/opt/ledgerline/traces/week_full.jsonl"):
    if s["name"].startswith("execute_tool"):
        by_tool.setdefault(s["attributes"]["gen_ai.tool.name"], []).append(s)
for tool in sorted(by_tool):
    group = by_tool[tool]
    slowest = max(group, key=lambda s: s["duration_ms"])
    print({"tool": tool, "calls": len(group), "traders": len({s["attributes"]["ledgerline.trader_id"] for s in group}),
           "slowest_ms": round(slowest["duration_ms"], 1)})
EOF
```

Captured in this lab:

```text
{'tool': 'draft_eway_bill', 'calls': 23, 'traders': 6, 'slowest_ms': 27.8}
{'tool': 'draft_invoice', 'calls': 53, 'traders': 10, 'slowest_ms': 39.6}
{'tool': 'lookup_rate', 'calls': 138, 'traders': 10, 'slowest_ms': 0.2}
{'tool': 'payment_reminder', 'calls': 30, 'traders': 4, 'slowest_ms': 23.1}
{'tool': 'search_handbook', 'calls': 92, 'traders': 10, 'slowest_ms': 1276.7}
{'tool': 'validate_gstin', 'calls': 20, 'traders': 9, 'slowest_ms': 0.4}
```

1. **Group first.** `setdefault(key, [])` starts an empty list the first time a key comes up. So one pass over the file puts
   every span into its group.
2. **Then one row per group.** Every value in the row is one question to the group: how many, how many different ones, the
   largest.
3. `max(group, key=...)` returns the whole span, not only the number. You can go on and read its attributes.
4. `sorted(by_tool)` gives the rows a fixed order. Without it, the order depends on which tool happened to come first.
:::

:::step{type=task task=traces_to_dataset title="Your turn: one row per conversation" file="06-week-of-traffic/to_dataset.py" line="12-16"}
Finish `rows(path)` in `to_dataset.py`. It gets the path of a trace file and returns one dictionary per conversation, sorted
by conversation id. These are the keys, and what a reader expects behind each of them:

| Key | What it says |
|---|---|
| `conversation_id`, `trader_id` | which conversation this is, and which trader it belongs to |
| `messages` | the whole conversation as `{"role", "content"}`, every message once: from the system prompt to Ledgerline's last reply |
| `tools` | the names of the tools Ledgerline used, in the order they ran |
| `retrieved` | the ids of all handbook sections it was shown, in that order |
| `tool_errors` | how many of the tools' results were an error |
| `turns` | how many messages the trader wrote |
| `input_tokens`, `output_tokens` | the tokens of all model calls together |
| `duration_ms` | how long the trader waited, all turns together, rounded to one place |

What you need to know about the tools' results: they are messages with the role `tool`, and their content is JSON text. The
handbook search returns `{"sections": [{"id": "...", ...}, ...]}`. A tool that could not do its work returns
`{"error": "..."}`.

```bash run
cd /workspace/06-week-of-traffic && python to_dataset.py
```

Captured in this lab with the finished code: `300 conversations`. Now c055, the conversation from above, is one row:

```bash run
cd /workspace/06-week-of-traffic && python - <<'EOF'
import json
row = next(r for r in map(json.loads, open("dataset.jsonl")) if r["conversation_id"] == "c055")
print({k: v for k, v in row.items() if k != "messages"})
for m in row["messages"][1:]:
    print(f"{m['role']}: {m['content'][:100]!r}")
EOF
```

```text
{'conversation_id': 'c055', 'trader_id': 'T107', 'tools': ['draft_invoice', 'validate_gstin', 'lookup_rate'], 'retrieved': [], 'tool_errors': 1, 'turns': 2, 'input_tokens': 3011, 'output_tokens': 260, 'duration_ms': 8370.1}
user: 'Please draft a tax invoice for Meghdoot Silks, GSTIN 24****1ZX: 60 bed linen at Rs 1350 each'
assistant: ''
tool: '{"error": "The buyer\'s GSTIN is not valid: The check character should be B, not X: a character was t'
assistant: ''
tool: '{"gstin": "24****1ZX", "valid": false, "reason": "The check character should be B, not X: a characte'
assistant: "The GSTIN for Meghdoot Silks (24****1ZX) is invalid. The check character should be 'B' instead of 'X"
user: 'What is the total with tax?'
assistant: ''
tool: '{"item": "bed linen", "hsn": "6302", "rate": 12}'
assistant: "The GST rate for bed linen is 12%. \n\nHere's the calculation for the total amount with tax:\n\n- **Unit"
```

Three messages from the assistant are empty: there the model asked for a tool and said nothing. The GSTIN is masked even in
the trader's own question, because the Collector masked every value on its way out. Press **Check**. It builds the same rows
from the spans and compares every conversation, key by key.
:::

:::step{type=history title="Counting a nation by machine"}
After the census of 1880, the United States had more answers on paper than its clerks could count. So in 1888 the Census
Bureau held a competition: three contestants got the same old census forms from St. Louis. Each had to turn them into
something countable, and then count people by age, sex and other questions. For the second part, two contestants needed 44.5
and 55.5 hours. The third, Herman Hollerith, needed 5.5. He had put every person on a card of their own, with a hole for each
answer. His machine pressed pins through the holes, each pin closed an electric circuit, and each circuit moved a dial one
step on. He won the contract, and the census of 1890 was counted on his machines.

:::photo{src="/lesson-images/evals-and-observability/hollerith-census-1890.webp" alt="An engraving of a census office with clerks seated at Hollerith tabulating machines, card readers in front of them and dial counters on the wall" credit="Scientific American, 1890" license="Public domain" source="https://commons.wikimedia.org/wiki/File:1890_Census_Hollerith_Electrical_Counting_Machines_Sci_Amer.jpg"}
Hollerith's electric tabulating machines at work on the 1890 United States census. One card per person: the same cards could be sorted and counted again for every new question.
:::

The machine was fast, but the lasting idea is the card: one record per person, in a form that can answer questions nobody
had planned. Your `dataset.jsonl` is Ledgerline's box of cards. But counting is not reading. A machine can tell you how many
conversations used `draft_eway_bill`, not whether one of them was wrong. For that, a person still reads, and has to choose
what to read.
:::

:::step{type=concept title="Random and on purpose"}
How many conversations does one read? Hamel Husain and Shreya Shankar, who teach this to many teams, recommend at least 100,
and to go on for as long as new ones still teach you something. Choose them in two ways:

- **At random**, most of them. Only a random sample tells you how common a problem is: if 16 of 80 random conversations
  fail, about a fifth of all traffic fails, give or take (chapter 14 puts a number on "give or take").
- **On purpose**, a smaller part: where trouble is likely. The most expensive conversations (many tool rounds, long
  histories), the slowest, and those where a tool returned an error. These find problems faster, but they say nothing about
  how common a problem is, because they were chosen for being unusual.

Keep the two apart, and write down why each conversation was chosen, so that a later count never mixes them. And make the
random part **reproducible**: somebody else must be able to draw exactly your hundred again.

Check yourself: 3 of your 7 slowest conversations fail. Can you say that 43% of Ledgerline's traffic fails? (No: the
slowest were chosen for being slow. Only the random part estimates the rate for all traffic.)
:::

:::step{type=example title="Worked example: a sample you can draw again"}
A computer's random numbers come from a formula with a starting number, the **seed**. The same seed gives the same numbers.
Here two people draw two of five handbook pages with the same seed, but their lists are in a different order:

```bash run
python - <<'EOF'
import random
pages = ["rates", "invoices", "returns", "eway-bills", "late-fees"]
print(random.Random(3).sample(pages, 2))
print(random.Random(3).sample(list(reversed(pages)), 2))
print(random.Random(3).sample(sorted(pages), 2), random.Random(3).sample(sorted(reversed(pages)), 2))
EOF
```

Captured in this lab:

```text
['invoices', 'late-fees']
['eway-bills', 'rates']
['invoices', 'returns'] ['invoices', 'returns']
```

1. The seed fixes the **positions** that are drawn, not the pages. The first two lines have the same seed and no page in
   common, because another page stands at each position.
2. Sorted first, both people get the same two pages. So sort before you draw, always.
3. `random.Random(3)` is a generator of its own. The global `random.seed(3)` would do for a small script, but any other code
   that uses `random` in between changes what comes next.
4. `sample` draws without putting back, so nothing is chosen twice.
:::

:::step{type=task task=review_sample title="Your turn: the hundred to read" file="06-week-of-traffic/review_sample.py" line="10-13"}
Finish `sample(rows)` in `review_sample.py`. It gets the rows of `dataset.jsonl` and returns the 100 conversations to read,
each as `{"conversation_id", "why"}`. No conversation may come twice, so each group takes only from those that are still
free. The groups follow each other in this order:

| How many | `why` | Which |
|---|---|---|
| 7 | `"expensive"` | the most input tokens, the largest first |
| 7 | `"slow"` | the longest duration, the slowest first |
| 6 | `"tool_error"` | the first six, by conversation id, in which a tool returned an error |
| 80 | `"random"` | drawn with `sample` from all that are left, as in the example: a generator of its own whose seed is 42, and their ids in sorted order |

The seed and the sorted order matter for the next chapter: there you compare your notes with an expert's.

```bash run
cd /workspace/06-week-of-traffic && python review_sample.py
```

Captured in this lab with the finished code:

```text
100 to review: {'expensive': 7, 'slow': 7, 'tool_error': 6, 'random': 80}
```

The six with a tool error are c003 (a buyer's GSTIN with a typing mistake), c013, c020 and c028 (a rate asked for without the
price of a piece), c018 (a reminder for an invoice that is already paid) and c027 (an e-way bill for an invoice too small to
need one). So a tool error is often Ledgerline working correctly. You will see that in the next chapter, when you read them.
Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why not simply read the 100 most expensive conversations?
:::
- [x] The cheap everyday conversations would stay unread, and so would their failures
- [ ] Expensive conversations are long ones, and long conversations seldom go wrong
- [ ] A sample has to be random, or the notes about it cannot be used for anything
:::explain
Picks on purpose find trouble quickly where trouble is likely. Random picks find trouble you did not expect, and only they
tell you how common it is. A good first sample has both, with a label that says which is which.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your colleague runs their own version of `review_sample.py` on your dataset, also with seed 42, and gets a different hundred.
What is the likely cause?
:::
- [ ] A seed makes the choice reproducible only on the same computer
- [x] Their ids were in another order when they were drawn
- [ ] Python picks a new starting number each time it starts, even with a seed
:::explain
A seed fixes which positions are drawn. The same positions in another order are other conversations. Sort first, and the
hundred is the same for everybody who has the same dataset.
:::
:::

:::step{type=deep-dive title="Go deeper: datasets from traces"}
- **Make the file yourself.** `replay_week.py` in your folder sends all 300 conversations through Ledgerline again, as chapter
  5 did with three questions. Start the replay server (`ledgerline-replay start`) and, in a terminal of its own, this
  folder's Collector (`otelcol-labbox --config collector.yaml`). Then `LEDGERLINE_CAPTURE_CONTENT=1 python replay_week.py`
  takes about three minutes, and the Collector writes `traces.jsonl`. We compared: `to_dataset.py traces.jsonl` gives the
  same 300 rows, apart from the times. No later chapter needs it.
- **Keep the link.** A dataset row should keep its conversation id (and often its trace ids too), so you can always go back
  to the full trace in Phoenix.
- **Version the data.** The week's dataset is a fixed file. A dataset that silently changes under an evaluation makes two
  runs incomparable. Chapter 9 adds a content hash.
- **Tool platforms.** Phoenix, Langfuse and others build datasets from traces in their UI, and attach scores and labels to
  traces. The idea is the same as in `to_dataset.py`; if you own the code, you can read and change it.
- **Sources:** Hamel Husain and Shreya Shankar, "AI Evals: Everything You Need to Know" (how many traces to review, how to
  sample them); OpenTelemetry GenAI conventions (content attributes); US Census Bureau, "The Hollerith Machine"; Python
  documentation, `random`.
:::

:::step{type=recap}
You can now:

- turn a week of traces into one readable row per conversation, with what it said, did, read, cost and took;
- explain why people read real conversations before choosing metrics;
- draw a review sample that is part random (to estimate how common problems are) and part on purpose (to find them fast);
- keep a sample reproducible with a generator of its own and sorted input.

Next, chapter 7: reading the hundred, one at a time, and finding out how much two readers agree.
:::

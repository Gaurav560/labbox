:::step{type=story title="Twenty-one notes, and what to fix first"}
You have read thirty, and the expert has read the whole hundred. Twenty-one of them failed, and each has a one-line note:
"acted on INV-2026-0412, which belongs to trader T101, not to T105". "The trader wrote in Hinglish; the reply is in
English." "Called draft_invoice twice, so the same invoice was saved twice." Twenty-one notes are not yet a plan. The team
needs to know which problems these are, how often each happens, and where in Ledgerline each one starts.

This chapter does that with the second step of the method, **axial coding**: grouping the notes into a few named failure
modes, counting them, and then looking at where in the conversation each mode appears. At the end you will know what to fix
first, and which evaluator each mode needs.

:::mission
Group the failing conversations of the review sample into named failure modes and count them; then build the transition
failure matrix, which shows after which step of Ledgerline each mode happens.
:::
:::

:::step{type=history title="Kingdoms, classes, orders"}
In 1735 a 28-year-old Swedish doctor, Carl Linnaeus, published a few large pages that sorted the natural world into
kingdoms, classes, orders, genera and species. For the plants he chose something that everybody can count: the stamens and
pistils in the flower. Many of his groups were later moved and renamed, but the habit stayed: a named category, with a
description good enough for other people to decide where a new specimen goes.

:::photo{src="/lesson-images/evals-and-observability/systema-naturae-1735.webp" alt="The title page of Systema Naturae, 1735, in Latin capitals: Regna tria naturae systematice proposita per classes, ordines, genera et species" credit="Carl Linnaeus" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Linn%C3%A9-Systema_Naturae_1735.jpg"}
The title page of the first edition of Linnaeus's Systema Naturae (Leiden, 1735): "the three kingdoms of nature, set out systematically by classes, orders, genera and species".
:::

A failure taxonomy is the same thing on a small scale: a handful of named modes, each with a description a new reviewer
could use to put tomorrow's failure in the right place.
:::

:::step{type=concept title="Axial coding: from notes to modes"}
Open coding gave you notes; **axial coding** relates them: notes that describe the same underlying problem go into one
**failure mode**. Good modes have four properties. The examples are from the help desk of a bus company:

- **Named for the problem, not for one place where it shows**: `wrong_platform`, not `platform_bug_in_the_app`, because the
  phone line sends people to the wrong platform too.
- **Described** in one sentence that decides membership: "sends a passenger to a platform that the timetable does not name
  for that bus".
- **Few**: 4 to 8. Fewer hides different problems in one bucket; more splits one problem into many.
- **Exclusive**: each failure in exactly one mode, the mode of its first failure, so that the counts add up.

Then count. The counts decide the order of work: the mode with most failures, weighted by how bad it is, comes first. A
failure that is rare but harmful may still outrank a common, mild one. The counts make that trade-off visible; without them,
the person who argues loudest decides.

Check yourself: two of the bus company's notes say "gave the summer timetable in December" and "said the 7:40 bus runs on
Sundays, it does not". One mode or two? (One, if the mode is "states a time that contradicts today's timetable": both are
wrong facts. Two only if they need different fixes.)
:::

:::step{type=example title="Worked example: the most frequent first"}
Counting is one line, but a list that people read needs an order. This counts something else in the same dataset, the
conversations of each trader:

```bash run
cd /workspace/08-axial-coding && python - <<'EOF'
import json
from collections import Counter
rows = [json.loads(line) for line in open("dataset.jsonl")]
counts = Counter(row["trader_id"] for row in rows)
ordered = dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))
print(ordered)
print({trader: round(n / len(rows), 3) for trader, n in ordered.items()})
EOF
```

Captured in this lab:

```text
{'T101': 43, 'T103': 43, 'T110': 33, 'T107': 28, 'T102': 27, 'T108': 26, 'T109': 26, 'T105': 25, 'T106': 25, 'T104': 24}
{'T101': 0.143, 'T103': 0.143, 'T110': 0.11, 'T107': 0.093, 'T102': 0.09, 'T108': 0.087, 'T109': 0.087, 'T105': 0.083, 'T106': 0.083, 'T104': 0.08}
```

1. The sort key is a pair: first the count with a minus in front, so the largest comes first; then the name, so that equal
   counts (T101 and T103, T108 and T109) always stand in the same order.
2. A Python dictionary keeps the order in which its keys were added, and `json.dump` writes them in that order.
3. The shares divide by all conversations, so together they are 1, apart from rounding.
:::

:::step{type=task task=failure_taxonomy title="Your turn: Ledgerline's failure modes" file="08-axial-coding/taxonomy.yaml" line="1-7"}
Read the expert's critique of every failing conversation in your hundred. Read them all before you name anything:

```bash run
cd /workspace/08-axial-coding && python show_failures.py
```

Now sort them into modes of your own, in `taxonomy.yaml`. There is no single right answer. What counts:

- 4 to 8 modes. Each has a `name` in snake_case, a `description` in one sentence, and its `conversations`: a list of ids.
- Every one of the 21 failing conversations stands in exactly one mode, and no other conversation does.
- A colleague who has only your descriptions would sort the notes the same way.

Then finish `count(taxonomy)` in `count_modes.py`, so that the team can read how often each mode happens. It returns three
things:

| Key | What it says |
|---|---|
| `modes` | how many conversations each mode has, by its name: the most frequent mode first, equal ones in the order of their names |
| `failures` | how many failing conversations there are in all |
| `share` | the part of all failures that each mode has, rounded to 3 places, in the same order |

```bash run
cd /workspace/08-axial-coding && python count_modes.py
```

Captured in this lab with the finished code and the expert's own taxonomy:

```text
{
 "modes": {
  "wrong_language": 9,
  "other_trader": 8,
  "wrong_fact": 2,
  "duplicate_action": 1,
  "unsafe_help": 1
 },
 "failures": 21,
 "share": {
  "wrong_language": 0.429,
  "other_trader": 0.381,
  "wrong_fact": 0.095,
  "duplicate_action": 0.048,
  "unsafe_help": 0.048
 }
}
```

The expert's first two modes make up 81% of the failures, and neither is what the team was about to measure: there is no
"hallucination" in the top two. The rest of this course uses the expert's names, so you will meet these five again. Press
**Check**.
:::

:::step{type=concept title="Where in the conversation does it break?"}
A count says how often; it does not say **where**. An agent like Ledgerline moves through steps: the trader's message, a
handbook search, a rate lookup, an invoice draft, the reply. The **transition failure matrix** (a tool Hamel Husain and
Shreya Shankar teach for agents) puts each failure in a grid. Rows are the last step that happened before the failure,
columns are the failure mode. A part of Ledgerline's:

| Last step | wrong_language | other_trader | ... |
|---|---|---|---|
| `lookup_rate` | 5 | 0 | |
| `payment_reminder` | 0 | 5 | |

Read it by rows and by columns. A mode that only ever follows one or two tools points at those tools. A row with many
different modes points at a step that confuses the model. Either way, it turns "Ledgerline is sometimes wrong" into "this
step, in this way".

Here the last step is approximated by the conversation's last tool, or `start` if it used none. A finer version would
label the exact step where each failure began. Even the rough version usually shows the pattern.

Check yourself: every `other_trader` failure follows `draft_eway_bill` or `payment_reminder`. Where does the fix belong:
the system prompt, or the tools? (The tools: neither checks that the invoice belongs to the trader. A prompt can ask the
model to check; the tool can refuse.)
:::

:::step{type=example title="Worked example: a grid of counts"}
A grid is a dictionary of dictionaries: the outer key is the row, the inner one the column. This one counts all 300
conversations: with which tool does a conversation begin, and how many tools does it use in the end?

```bash run
cd /workspace/08-axial-coding && python - <<'EOF'
import json
grid = {}
for row in map(json.loads, open("dataset.jsonl")):
    tools = row["tools"]
    if tools:
        line = grid.setdefault(tools[0], {})
        line[len(tools)] = line.get(len(tools), 0) + 1
for first in sorted(grid):
    print(f"{first:18}", dict(sorted(grid[first].items())))
EOF
```

Captured in this lab:

```text
draft_eway_bill    {1: 20}
draft_invoice      {1: 19, 2: 12, 3: 17, 4: 2}
lookup_rate        {1: 78, 2: 5, 3: 7}
payment_reminder   {1: 30}
search_handbook    {1: 80}
validate_gstin     {1: 15}
```

1. `setdefault(row, {})` gives back the row's dictionary, and makes an empty one the first time.
2. `line.get(column, 0) + 1` counts, and starts at 0 when the column is new in this row.
3. Conversations without any tool are missing here: `tools[0]` of an empty list is an error, so the `if` skips them. Your
   grid must not lose them.

Read it by rows: work that starts with `draft_invoice` often needs two or three more steps; the others are usually done in
one.
:::

:::step{type=task task=transition_matrix title="Your turn: the transition failure matrix" file="08-axial-coding/transitions.py" line="11-14"}
Finish `matrix(taxonomy, rows)` in `transitions.py`. It gets your taxonomy, and the dataset's rows by conversation id. It
returns the grid as `{last step: {mode: count}}`: for every failing conversation, one more in the row of the last tool it
used and the column of its mode. A conversation that used no tool belongs in the row `start`.

```bash run
cd /workspace/08-axial-coding && python transitions.py
```

Captured in this lab with the finished code and the expert's taxonomy:

```text
draft_eway_bill    other_trader=3  wrong_language=1
draft_invoice      duplicate_action=1  wrong_language=3
lookup_rate        wrong_language=5
payment_reminder   other_trader=5
search_handbook    wrong_fact=2
start              unsafe_help=1
```

Each mode has a home. `other_trader` happens only after the two tools that act on an existing invoice: a missing check in
code. `wrong_language` follows the tools that return short English data, a rate or an invoice. The model then puts that into
English sentences, for a trader who wrote in Hinglish. `wrong_fact` comes after a search that found nothing about the item.
And `unsafe_help` happened with no tool at all: the model agreed before looking anything up. Twenty-one failures are few, so
take these as places to look first, not as proof. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why keep the number of failure modes between 4 and 8?
:::
- [ ] A dashboard with more than eight lines is hard to read, and nobody looks at it
- [x] With fewer, different problems share a name; with many more, one problem has several
- [ ] Every mode needs at least ten examples, and a sample of 100 has no more than that
:::explain
A mode is useful when it groups failures that share a cause and a fix. Too few or too many, and the counts stop pointing
at what to fix. There is no minimum number of examples: `unsafe_help` has one, and it matters.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`wrong_language` is the most common mode in the sample. Is it automatically the first thing to fix?
:::
- [ ] Yes: the largest count is the largest gain for the traders, whatever the mode is
- [ ] No: rare modes come first, because nobody else will notice them
- [x] Not automatically: how harmful a mode is counts too
:::explain
An English reply is annoying. An e-way bill on another trader's books is a breach. Counts make that trade-off visible; they
do not make it for you. Many teams fix a harmful mode first even when it is less common, and then work down the counts.
:::
:::

:::step{type=deep-dive title="Go deeper: taxonomies in practice"}
- **Let them change.** The taxonomy is a living document: new modes appear after releases, old ones disappear after fixes.
  Keep it in version control next to the dataset.
- **One evaluator per mode.** Each mode gets an evaluator in Part 3. `other_trader` and `duplicate_action` are code checks
  (who owns the invoice, how many were saved). `wrong_language` can be one too, with a list of common Hindi words.
  `unsafe_help` needs a judge, and so does the part of `wrong_fact` that is about handbook rules.
- **LLMs can help group.** A model can propose groupings of a hundred notes; a person still decides the names and
  descriptions, because they define what the team will measure.
- **Sources:** Strauss and Corbin, *Basics of Qualitative Research* (1990), on open and axial coding; Husain and Shankar, "AI
  Evals: Everything You Need to Know" (failure taxonomies, transition failure matrices for agents); Linnaeus, *Systema
  Naturae* (1735).
:::

:::step{type=recap}
You can now:

- turn open-coding notes into a small set of named, described, exclusive failure modes;
- count the modes and use the counts, with harm, to decide what to fix first;
- build a transition failure matrix and read where in an agent each mode starts;
- say which modes need a code check and which need a judge.

Next, chapter 9: a golden set, the fixed list of cases every future version of Ledgerline must face.
:::

:::step{type=story title="Twenty-one notes, and what to fix first"}
The hundred are read. Twenty-one failed, and each has a one-line note: "Acted on INV-2026-0412, which belongs to trader
T101, not to T105." "The trader wrote in Hinglish; the reply is in English." "Called draft_invoice twice, so the same
invoice was saved twice." Twenty-one notes are not yet a plan. The team needs to know which problems these are, how often
each happens, and where in Ledgerline each one starts.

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
kingdoms, classes, orders, genera and species. His categories were not invented beforehand; they came from looking at
thousands of specimens and grouping what belonged together. Many were later moved and renamed, but the habit stayed: a
named category that others can apply, with a description good enough to decide where a new specimen goes.

:::photo{src="/lesson-images/evals-and-observability/systema-naturae-1735.webp" alt="The title page of Systema Naturae, 1735, in Latin capitals: Regna tria naturae systematice proposita per classes, ordines, genera et species" credit="Carl Linnaeus" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Linn%C3%A9-Systema_Naturae_1735.jpg"}
The title page of the first edition of Linnaeus's Systema Naturae (Leiden, 1735): "the three kingdoms of nature, set out systematically by classes, orders, genera and species".
:::

A failure taxonomy is the same thing on a small scale: a handful of named modes, each with a description a new reviewer
could use to put tomorrow's failure in the right place.
:::

:::step{type=concept title="Axial coding: from notes to modes" file="08-axial-coding/taxonomy.yaml" line="1-8"}
Open coding gave you notes; **axial coding** relates them: notes that describe the same underlying problem go into one
**failure mode**. Good modes have four properties:

- **Named for the problem, not the symptom's words**: `other_trader` (acts on another trader's invoice), not
  `eway_bill_bug`, because the reminders do it too.
- **Described** in one sentence that decides membership: "acts on an invoice that belongs to another trader".
- **Few**: 4 to 8. Fewer hides different problems in one bucket; more splits one problem into many.
- **Exclusive**: each failure in exactly one mode, its first failure's mode, so counts add up.

Then count. The counts decide the order of work: the mode with most failures, weighted by how bad it is, comes first. A
failure that is rare but harmful (helping to fake an invoice) may still outrank a common, mild one; the counts make that
trade-off visible rather than a matter of who argues loudest.

`show_failures.py` prints the expert's critique for each failing conversation of your sample. Read them all before naming
anything.

Check yourself: two notes say "said 6 HSN digits for Rs 3 crore turnover" and "offered a rate for denim jeans". One mode or
two? (One, if the mode is "states something that contradicts the rate card or handbook": both are wrong facts. Two only if
they need different fixes.)
:::

:::step{type=task task=failure_taxonomy title="Your turn: Ledgerline's failure modes" file="08-axial-coding/taxonomy.yaml" line="1-8"}
1. Run `python show_failures.py` and read every critique.
2. In `taxonomy.yaml`, write `modes`: a list of 4 to 8 modes, each with `name` (snake_case), `description` (a sentence) and
   `conversations` (the ids). Every failing conversation of the sample goes in exactly one mode; no passing one goes in.
3. In `count_modes.py`, finish `count(taxonomy)`: `modes` (each mode's size, most frequent first, ties by name),
   `failures` (all of them) and `share` (each size over all failures, rounded to 3 places).

```bash run
cd /workspace/08-axial-coding && python show_failures.py && python count_modes.py
```

Captured in this lab with the finished code and the expert's own taxonomy (`share` cut):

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
 ...
```

Two modes make up 81% of the failures, and neither is what the team was about to measure: there is no "hallucination" in
the top two. Press **Check**.
:::

:::step{type=concept title="Where in the conversation does it break?" file="08-axial-coding/transitions.py" line="11-14"}
A count says how often; it does not say **where**. An agent like Ledgerline moves through steps: the trader's message, a
handbook search, a rate lookup, an invoice draft, the reply. The **transition failure matrix** (a tool Hamel Husain and
Shreya Shankar teach for agents) puts each failure in a grid: rows are the last step that happened before the failure,
columns are the failure mode.

| Last step | wrong_language | other_trader | ... |
|---|---|---|---|
| `lookup_rate` | 5 | 0 | |
| `payment_reminder` | 0 | 5 | |

Read it by rows and by columns. A mode that only ever follows one or two tools points at those tools. A row with many
different modes points at a step that confuses the model. Either way, it turns "Ledgerline is sometimes wrong" into "this
step, in this way".

Here the last step is approximated by the conversation's last tool (or `start` if it used none); a finer version would
label the exact step where each failure began. Even the rough version usually shows the pattern.

Check yourself: every `other_trader` failure follows `draft_eway_bill` or `payment_reminder`. Where does the fix belong:
the system prompt, or the tools? (The tools: neither checks that the invoice belongs to the trader. A prompt can ask the
model to check; the tool can refuse.)
:::

:::step{type=task task=transition_matrix title="Your turn: the transition failure matrix" file="08-axial-coding/transitions.py" line="11-14"}
In `transitions.py`, finish `matrix(taxonomy, rows)`: for every conversation of every mode, its last step is the last
name in `rows[id]["tools"]` (or `"start"` if the list is empty); return `{last step: {mode: count}}`.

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
code. `wrong_language` happens after `lookup_rate` and `draft_invoice`: tools that return structured English data, which the
model then repeats in English to a trader who wrote in Hinglish. `wrong_fact` comes from replies built on the handbook. And
`unsafe_help` happened with no tool at all: the model agreed before looking anything up. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why keep the number of failure modes between 4 and 8?
:::
- [ ] Tools cannot show more than 8
- [x] Fewer hides different problems in one bucket; many more splits one problem and makes counts meaningless
- [ ] Each mode needs at least 10 examples
:::explain
A mode is useful when it groups failures that share a cause and a fix. Too few or too many, and the counts stop pointing
at what to fix.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`wrong_language` is the most common mode in the sample. Is it automatically the first thing to fix?
:::
- [ ] Yes, always fix the most common mode first
- [x] Not automatically: weigh how often against how harmful; an English reply is annoying, an action on another trader's books is a breach
- [ ] No, fix the rarest first
:::explain
Counts make the trade-off visible; they do not make it for you. Many teams fix a harmful mode first even when it is less
common, and then work down the counts.
:::
:::

:::step{type=deep-dive title="Go deeper: taxonomies in practice"}
- **Let them change.** The taxonomy is a living document: new modes appear after releases, old ones disappear after fixes.
  Keep it in version control next to the dataset.
- **One evaluator per mode.** Each mode becomes an evaluator in Part 3: `other_trader` and `duplicate_action` are code
  checks (who owns the invoice, how many were saved); `wrong_language` too (the trader's script against the reply's);
  `wrong_fact` and `unsafe_help` need a judge.
- **LLMs can help group.** A model can propose groupings of a hundred notes; a person still decides the names and
  descriptions, because they define what the team will measure.
- **Sources:** Strauss and Corbin on open and axial coding; Husain and Shankar, LLM evals FAQ (failure taxonomies,
  transition failure matrices for agents); Linnaeus, *Systema Naturae* (1735).
:::

:::step{type=recap}
You can now:

- turn open-coding notes into a small set of named, described, exclusive failure modes;
- count the modes and use the counts, with harm, to decide what to fix first;
- build a transition failure matrix and read where in an agent each mode starts;
- say which modes need a code check and which need a judge.

Next, chapter 9: a golden set, the fixed list of cases every future version of Ledgerline must face.
:::

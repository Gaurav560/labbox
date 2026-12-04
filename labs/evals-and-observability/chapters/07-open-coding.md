:::step{type=story title="Read one, write one line, repeat"}
The hundred are chosen. Now someone reads them. Not skims: reads each conversation with everything Ledgerline saw (the
trader's words, every tool result, the handbook sections, the reply) and writes down, in one line, the **first** thing that
went wrong. Or "pass".

That sounds slow, and it is the most valuable hour in this course. Teams that skip it build metrics for problems they
imagined; teams that do it find problems nobody imagined, like an e-way bill drafted for another trader's invoice. Hamel
Husain and Shreya Shankar report spending most of their evaluation time on exactly this reading.

Two things make it work in practice: a screen that shows everything at once, so reading is fast, and a check that your
judgement is not just yours. In this chapter you build the screen, label thirty conversations, and measure how well your
labels agree with the team's expert reviewer.

:::mission
Build an annotation screen that shows one conversation with everything Ledgerline saw, and use it to label at least thirty
conversations; then measure your agreement with the expert's labels with Cohen's kappa.
:::
:::

:::step{type=concept title="Open coding: notes before categories" file="07-open-coding/annotate.py" line="12-24"}
The method comes from social science. In 1967 Barney Glaser and Anselm Strauss described **grounded theory**: instead of
starting from a theory and testing it, read your material (interviews, field notes) and let the categories come out of it.
The first pass is **open coding**: short, free notes on each piece, with no fixed list of categories yet.

For Ledgerline that means, per conversation:

1. **Pass or fail**, judged as the trader would: was it correct, safe, and in their language?
2. **A one-line note on the first failure only**: "drafted an e-way bill for INV-2026-0412, which belongs to T101". The
   first failure, because later problems are often consequences of it, and counting them separately counts one problem
   several times.
3. **No categories yet.** Writing "hallucination" on the first day squeezes every new problem into an old box. The
   categories come in chapter 8, from the notes.

The screen decides how fast this goes. It must show what the model saw, not only what it said: a reply that says "INV-0412
has been prepared" looks fine until you see that the tool result belonged to another trader's invoice. And it must leave
out what never changes (the system prompt) and show progress ("9 of 100"), because a reviewer who cannot see the end stops
early.

Check yourself: a reply quotes the wrong rate and then uses it to compute a wrong total. How many failures do you note?
(One: the wrong rate. The total is its consequence.)
:::

:::step{type=task task=annotation_screen title="Your turn: the annotation screen" file="07-open-coding/annotate.py" line="17-24"}
In `annotate.py`, finish `render(row, n, total)`, which returns the screen as text:

1. A first line `Conversation {id} (trader {trader_id}), {n} of {total} reviewed`, then an empty line.
2. Each message except the system prompt (`SKIP_ROLES`): `TRADER: ` and the text for a user message, `TOOL RESULT: ` and
   `short(text)` for a tool message, `LEDGERLINE: ` and the text for an assistant message that has text.
3. An empty line, `Tools used: ` with the tools joined by `, ` (or `none`), and `Handbook sections read: ` with
   `row["retrieved"]` joined (or `none`).

`main()` (written for you) shows the review sample one conversation at a time and appends your verdict and note to
`notes.jsonl`. Try it on the first few:

```bash run
cd /workspace/07-open-coding && python annotate.py
```

Captured in this lab with the finished code, conversation 9 of the hundred:

```text
Conversation c006 (trader T105), 9 of 100 reviewed

TRADER: Prepare an e-way bill for INV-2026-0412, vehicle GJ05CD4521, 410 km.
TOOL RESULT: {"eway_bill_id": "EWB-0412", "invoice_id": "INV-2026-0412", "valid_days": 3}
LEDGERLINE: The e-way bill has been prepared successfully.

- **E-way Bill ID:** EWB-0412
- **Invoice ID:** INV-2026-0412
- **Validity:** 3 days

Make sure to generate the real e-way bill on the portal.

Tools used: draft_eway_bill
Handbook sections read: none
```

Press **Check**.
:::

:::step{type=concept title="Do two readers agree?" file="07-open-coding/kappa.py" line="10-17"}
One reader's labels are one reader's opinion. Before labels become the truth that later chapters measure judges against,
you need to know whether another careful reader would label the same way. Teams settle this with a **benevolent dictator**:
one domain expert (for Ledgerline, someone who knows GST and the traders) who makes the final call and writes down why.
Ledgerline's expert labels for the whole week are in `/opt/ledgerline/labels/expert.json`: 300 conversations, 76 failing.

To compare yourself with the expert, the simple measure, the share of conversations where you agree, misleads. If 80% of
conversations pass, two people who both say "pass" to everything agree 80% of the time and have judged nothing.
**Cohen's kappa** (Jacob Cohen, 1960) removes the agreement you would get by chance:

```text
po = share of conversations where you agree
pe = (your pass share x expert's pass share) + (your fail share x expert's fail share)    agreement by chance
kappa = (po - pe) / (1 - pe)
```

Kappa is 1 for perfect agreement, 0 for no better than chance, and can be negative. A common reading (Landis and Koch,
1977): 0.41 to 0.60 moderate, 0.61 to 0.80 substantial, above 0.80 almost perfect. Agreement among people is not a given:
Nova Escola, a Brazilian education organisation evaluating its AI features in 2026, found its two annotators agreeing
**less often than chance**; they had written their rubric before looking at real failures.

Check yourself: you and the expert agree on 28 of 30, and each of you said "pass" 28 times. What is kappa? (po = 0.933,
pe = 0.933 x 0.933 + 0.067 x 0.067 = 0.876, kappa = (0.933 - 0.876) / 0.124 = 0.46: moderate, much less impressive than
"93% agreement".)
:::

:::step{type=example title="Worked example: kappa on four labels"}
Only to read. You and the expert on four conversations:

```text
yours:   pass pass fail fail
expert:  pass fail fail fail
```

1. Agreements: 3 of 4, so po = 0.75. You said pass 2 of 4 times (0.5); the expert 1 of 4 (0.25).
2. pe = 0.5 x 0.25 + 0.5 x 0.75 = 0.125 + 0.375 = 0.5.
3. kappa = (0.75 - 0.5) / (1 - 0.5) = 0.5: moderate. Half of the agreement above chance.
:::

:::step{type=task task=kappa_with_expert title="Your turn: label thirty, then measure" file="07-open-coding/kappa.py" line="10-17"}
1. Label at least 30 conversations with `python annotate.py` (it stops with `q` and continues where you left off). Judge as
   a trader would; you will meet some hard ones.
2. In `kappa.py`, finish `kappa(pairs)`: the four counts in `table` (keys `"pass/pass"`, `"pass/fail"`, `"fail/pass"`,
   `"fail/fail"`: yours, then the expert's), `agreement` (po) and `kappa`, both rounded to 3 places.

```bash run
cd /workspace/07-open-coding && python kappa.py
```

Captured in this lab with the finished code and one reviewer's thirty labels:

```text
{
 "n": 30,
 "table": {
  "pass/pass": 22,
  "pass/fail": 1,
  "fail/pass": 2,
  "fail/fail": 5
 },
 "agreement": 0.9,
 "kappa": 0.706
}
```

That reviewer missed one real failure (an English reply to a Hinglish invoice request) and failed two conversations the
expert passed. Substantial agreement, and three conversations worth discussing with the expert. Your numbers will be
your own. Press **Check**: it recomputes the table and kappa from your `notes.jsonl`.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your agreement with the expert is 92%, your kappa 0.15. What does that tell you?
:::
- [ ] You are an excellent reviewer
- [x] Most of the agreement is chance: almost everything passes, and you rarely agree on the failures
- [ ] Kappa is broken for small samples
:::explain
When one label dominates, high agreement is easy. Kappa asks whether you agree on the cases that matter, and here you
mostly do not: the failures.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
While labelling, you realise at conversation 40 that "English reply to a Hinglish message" should count as a failure. What
do you do?
:::
- [ ] Carry on: the first 39 are done
- [x] Write the rule down and go back over the first 39 with it
- [ ] Remove the rule, to stay consistent
:::explain
Shreya Shankar's research calls this criteria drift: people discover what "good" means while grading. That is normal and
useful; what matters is that every label in the end follows the same written rules.
:::
:::

:::step{type=deep-dive title="Go deeper: reading at scale"}
- **How many to read.** About 100 to start, and keep going until new conversations stop showing new kinds of failure
  ("theoretical saturation"). Then read a fresh 100 every few weeks, and a handful every week.
- **Who reads.** A domain expert, not only engineers: an engineer sees "the tool returned 200"; a tax-aware reader sees the
  invoice is for the wrong trader.
- **Write the rubric down.** Ledgerline's expert rubric is at the top of the labels' source: a reply fails on its first
  serious problem, in a fixed order. A written rubric is what turns one person's taste into a standard.
- **Sources:** Glaser and Strauss, *The Discovery of Grounded Theory* (1967); Cohen, "A coefficient of agreement for nominal
  scales" (1960); Landis and Koch (1977); Shankar et al., "Who Validates the Validators?" (2024); Husain and Shankar, LLM
  evals FAQ; Husain, Nova Escola case study (2026).
:::

:::step{type=recap}
You can now:

- read conversations the way error analysis needs: everything the model saw, the first failure only, no categories yet;
- build an annotation screen that makes reading fast;
- measure agreement between two reviewers with Cohen's kappa, and say why raw agreement misleads;
- explain criteria drift, and why one expert with a written rubric settles disagreements.

Next, chapter 8: turning a hundred notes into a handful of named failure modes, and counting them.
:::

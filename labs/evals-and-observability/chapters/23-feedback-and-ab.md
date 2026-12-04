:::step{type=story title="What traders tell you, and what they do"}
Two more sources of evidence arrive only after release, from the traders themselves.

The first is **explicit feedback**: a thumbs up or down under each reply. It is free, it comes from the people who matter,
and it is tempting to put the share of thumbs-down on the dashboard as "quality". The second is an **A/B test**: send half
of the traffic to the new version and half to the old, and compare what happens. It measures the real effect on real
traders, which no offline eval can.

Both are powerful and both are easy to read wrongly. This chapter measures how much the thumbs actually tell you, and runs
a split of Ledgerline's week between v1 and the fixed v2.

:::mission
Compare the week's thumbs with the expert's labels: how often traders tap, how often a thumbs-down means a real failure,
and how many failures get one; then split the week between v1 and v2 by a salted hash, check the split, and estimate the
difference with an interval.
:::
:::

:::step{type=history title="Fields cut into plots"}
At Rothamsted, an agricultural research station in England, Ronald Fisher spent the 1920s working out how to tell whether a
new fertiliser really raised a crop's yield, when soil, drainage and weather varied from plot to plot. His answer was to
**randomise**: divide a field into plots, assign each treatment to plots at random, and measure. Randomisation makes every
other cause equal on average across the treatments, so a difference that is too large for chance is the treatment's. He
set it out in *The Design of Experiments* in 1935.

Online A/B tests are Fisher's plots with traffic instead of soil: each conversation is a plot, a hash is the random
assignment, and the significance test is the same arithmetic.
:::

:::step{type=concept title="Thumbs are a signal, not a score" file="23-feedback-and-ab/feedback.py" line="1-12"}
`/opt/ledgerline/feedback/thumbs.jsonl` holds the week's taps. They are **simulated** for this course from the expert's
labels, with two behaviours seen in real products: people tap more often after a bad answer than after a good one, and
they dislike answers they did not want, even correct ones, such as being refused. The expert's labels say what really
passed.

Treat a thumbs-down as a **detector** of failures and measure it like one (chapter 12's language):

- **Precision**: of the thumbs-down, how many were on real failures?
- **Recall**: of the real failures, how many got a thumbs-down?

Precision says whether to read the downs (yes, if most are real). Recall says whether their count can stand in for quality
(only if most failures get one). Feedback is also **self-selected**: who taps, and when, is not random, so the share of downs
says more about who taps than about Ledgerline.

Check yourself: 2% of replies get a thumbs-down this week and 3% next week. Did quality fall? (You cannot tell. More traders
may have found the button, or a change made refusals more common; compare with the judged pass rate before concluding.)
:::

:::step{type=task task=thumbs_feedback title="Your turn: what the thumbs say" file="23-feedback-and-ab/feedback.py" line="14-20"}
In `feedback.py`, write `report()`: the counts, `precision` (downs on expert failures, over all downs), `recall`
(distinct failed conversations with a down, over all expert failures), `up_on_fail`, and `down_on_pass` (a dict counting
the categories of downs on conversations the expert passed).

```bash run
cd /workspace/23-feedback-and-ab && python feedback.py
```

Captured in this lab with the finished code:

```text
{
 "conversations": 300,
 "with_feedback": 33,
 "down": 18,
 "precision": 0.722,
 "recall": 0.171,
 "up_on_fail": 5,
 "down_on_pass": {"rate": 1, "policy": 3, "reminder": 1}
}
```

Read it as two different findings:

- **Downs are worth reading**: 13 of 18 were real failures. Put them in the review queue (chapter 21), near the top.
- **The count of downs is not a quality score**: only 13 of 76 failures got one, five failures got a thumbs **up** (the
  trader believed a wrong answer), and five downs were on correct but unwelcome answers: a refusal to backdate an invoice,
  a 12% rate where the trader hoped for 5%, "this invoice is already paid, no reminder needed", and two pieces of tax
  advice. Optimise for fewer downs and you teach Ledgerline to tell traders what they want to hear.

Press **Check**.
:::

:::step{type=concept title="Splitting traffic you can trust" file="23-feedback-and-ab/ab.py" line="1-20"}
An A/B test needs an assignment that is random, stable and independent:

- **Hash, with a salt.** `sha256(EXPERIMENT + ":" + id)`: the same conversation always lands in the same arm, and a new
  experiment name gives a fresh split, unrelated to earlier ones. Without the salt, every experiment would split the same
  traders the same way, and their effects would pile up.
- **Check the split first.** You asked for 50/50. If the arms' sizes are further apart than chance allows, something is
  dropping or moving traffic: a crash in one arm that loses its logs, a cache that serves one arm more. This is a **sample
  ratio mismatch** (SRM), tested with a chi-square test on the counts. A small p-value means: stop, find the cause, do not
  read the results.
- **Then the difference, with an interval.** Each arm is a separate sample, so the interval uses each arm's own pass rate:
  diff plus or minus 1.96 x sqrt(pA(1 - pA)/nA + pB(1 - pB)/nB). The z-test uses the pooled rate under "no difference".

Here both versions really answered all 300 conversations of the week (chapters 6 and 20), so each arm's outcome is real;
only the split is simulated. That also gives you something a live test never has: the true difference over all 300.

Check yourself: arm B has 3,200 conversations and arm A 2,800, on a 50/50 split. The SRM p-value is 0.0000002. What do you
do with B's better pass rate? (Nothing yet. Find out why B has more traffic, for example A's failures not being logged,
which would also make A look better or worse than it is.)
:::

:::step{type=task task=ab_split title="Your turn: a split, checked and measured" file="23-feedback-and-ab/ab.py" line="21-33"}
In `ab.py`, write `arm(id)` (even hash for A) and `analyse()`: the sizes, `srm_p` from `stats.chisquare`, each arm's pass
rate (A's conversations from `OUTCOME["A"]`, B's from `OUTCOME["B"]`), `diff`, the unpooled `interval`, and the pooled
z-test's two-sided `p` (`2 * stats.norm.sf(abs(z))`).

```bash run
cd /workspace/23-feedback-and-ab && python ab.py
```

Captured in this lab with the finished code:

```text
"n": {"A": 151, "B": 149}, "srm_p": 0.908,
"pass_rate": {"A": 0.775, "B": 0.933}, "diff": 0.158, "interval": [0.08, 0.236], "p": 0.000109
```

The split is as asked (p 0.908). B is better: +15.8 points, somewhere between +8.0 and +23.6. The true difference over all
300 conversations is +12.3 (78.7% against 91.0%), inside the interval. Change `EXPERIMENT` to `"ab-1"` and run again: the
split changes, and the estimate becomes +10.3 (+2.5 to +18.2). Same truth, a different sample. Put `EXPERIMENT` back, and
press **Check**.
:::

:::step{type=concept title="Offline first, A/B for what only traders show"}
Compare this with chapter 14's paired comparison: there, both versions answered the **same** conversations, and the
difference was measured on every one of them. Here each conversation saw one version, so the same traffic gives a wider
interval. A/B tests need more traffic for the same certainty.

So use each for what it is good at:

- **Offline, paired** (chapters 14 and 20): correctness on known cases, before anyone sees the change.
- **A/B on live traffic**: what only real traders can show. Do they ask fewer follow-up questions, finish invoices sooner,
  tap thumbs-down less often, come back next week?
- **Decide the metric and the sample size before starting**, and do not stop the test the first time p dips below 0.05:
  checking every day and stopping at the first good result makes false wins far more likely than 5%.

Check yourself: why can an A/B test catch something a golden set cannot? (The golden set holds questions you thought of.
Live traffic holds the ones traders actually ask, and their reactions.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A product manager proposes "share of thumbs-down" as Ledgerline's main quality metric. What is the strongest objection?
:::
- [ ] Thumbs are too expensive to collect
- [x] Few failures get a thumbs-down, some correct but unwelcome answers do, and who taps is self-selected
- [ ] Traders never tap
:::explain
Recall was 17% and five downs were on correct answers, one of them a refusal to backdate an invoice. Read the downs; do not
optimise their count.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the assignment hash include the experiment's name?
:::
- [ ] To make the hash longer
- [x] So each experiment gets its own split, independent of earlier experiments
- [ ] So the arms are exactly equal in size
:::explain
An unsalted hash puts the same conversations or traders in the same arm every time, so experiments overlap and their
effects mix.
:::
:::

:::step{type=deep-dive title="Go deeper: experiments in practice"}
- **Unit of assignment.** Assign by trader, not by conversation, when one version's behaviour could change how that trader
  talks to the next one; then analyse by trader too.
- **Guardrail metrics.** Watch cost, latency and refusals in both arms, not only the main metric: a "better" version that
  costs twice as much may not be.
- **Sequential tests.** If you must look every day, use a method designed for it (sequential or always-valid tests) rather
  than repeated z-tests.
- **Sources:** Fisher, *The Design of Experiments* (1935); Kohavi, Tang and Xu, *Trustworthy Online Controlled
  Experiments* (2020); Fabijan et al., "Diagnosing Sample Ratio Mismatch in Online Controlled Experiments" (KDD 2019).
:::

:::step{type=recap}
You can now:

- measure feedback as a detector, with precision and recall, and see why its count is not a score;
- split traffic with a salted hash, and check the split before reading results;
- estimate an A/B difference with an interval, and compare it with the truth;
- choose between offline paired comparisons and live experiments.

Next, chapter 24: attacks. Evals for prompt injection, with canaries and an attack success rate.
:::

:::step{type=story title="Is v2 better, or just different?"}
After chapter 8, the team wrote a second system prompt for Ledgerline, v2: reply in the trader's language, never guess a rate
for an item not on the card, act only on the trader's own invoices, call `draft_invoice` once, refuse to fake, split or
backdate an invoice. Then they ran it on the same 300 recorded conversations (through the gateway, recorded like the first
week) and graded both versions with chapter 10's code checks.

v1 passes 236 of 300, 78.7%. v2 passes 264, 88.0%. Nine points better, and someone has already written "v2 is a big
improvement" in the team channel. Maybe. With 300 conversations, how much of nine points could be luck? And is "passes all
code checks" the same as "better"?

This chapter answers with the tools statisticians use and that most AI evaluation reports skip: intervals that are honest at
small sizes, standard errors that respect how the data is grouped, and a comparison that uses the fact that both versions
answered the same conversations.

:::mission
Put Wilson and Beta intervals and a clustered standard error on each version's pass rate; then compare v1 and v2 pair by
pair, with McNemar's test, and work out how many conversations a 3-point difference would need.
:::
:::

:::step{type=concept title="Intervals that are honest at small sizes" file="14-error-bars/intervals.py" line="22-31"}
The textbook interval for a rate is p plus or minus 1.96 standard errors, `sqrt(p(1 - p) / n)`. It relies on the normal
approximation, which is poor for small n and for rates near 0% or 100%: at 3 passes out of 3 it gives an interval of
exactly [1, 1], certainty from three answers. A 2025 study (Bowyer and others) found intervals of this kind too narrow below
a few hundred evaluation items, which is most AI evaluations.

Two better choices:

- **Wilson score interval** (Edwin Bidwell Wilson, 1927): `centre = (p + z²/2n) / (1 + z²/n)`, half-width
  `z / (1 + z²/n) x sqrt(p(1 - p)/n + z²/4n²)`, with z = 1.96 for 95%. It pulls the centre slightly towards 50% and never
  leaves 0..1. At 3 of 3 it gives 44% to 100%: honest about three answers.
- **Beta interval**: treat the unknown rate as having a Beta(1 + passes, 1 + fails) distribution (a uniform prior updated
  by the data) and take its 2.5% and 97.5% points: `scipy.stats.beta.ppf(q, 1 + k, 1 + n - k)`.

At n = 300 the two agree to three decimals, and both are close to the textbook one. Their value shows at n = 20, the size
of many golden sets.

Check yourself: 19 of 20 golden cases pass. What does the textbook interval say, and what is wrong with it? (95% ± 9.6%: up
to 104.6%, a pass rate above 100%. Wilson gives about 76% to 99%.)
:::

:::step{type=concept title="Conversations of one kind fail together" file="14-error-bars/intervals.py" line="33-37"}
The textbook standard error assumes every conversation is an independent coin toss. Ledgerline's are not: the 30 reminder
conversations share one weakness (they act on other traders' invoices), so they pass or fail **together**. Thirty
conversations that move as one are closer to one piece of evidence than to thirty.

Evan Miller's 2024 paper "Adding Error Bars to Evals" (Anthropic) makes this point for public benchmarks: when questions come
in related groups, the **clustered standard error** can be several times the naive one. Computing it: with p the overall
rate and n the count, for each cluster add up `x - p` over its members (x is 1 for pass, 0 for fail), square that sum, add the
squares over clusters, take the square root and divide by n.

For Ledgerline the natural clusters are the categories (rate, rule, invoice, e-way bill, reminder, GSTIN, policy): the code
checks fail in some and never in others.

Check yourself: if every cluster had exactly the overall pass rate, what would the clustered standard error be? (0: each
cluster's sum of x - p is 0. Clustering matters when groups differ.)
:::

:::step{type=task task=wilson_intervals title="Your turn: error bars on each version" file="14-error-bars/intervals.py" line="22-42"}
In `intervals.py` (`results(version)` is written; it grades each conversation with `grade.py` from chapter 10):

1. `wilson(k, n)` and `beta(k, n)`: the two 95% intervals, rounded to 3 places.
2. `clustered_se(passed, clusters)`: Miller's clustered standard error.
3. `summary(version)`: `n`, `passed`, `rate` (3 places), `wilson`, `beta`, `se_naive` and `se_clustered` (clustered by
   category; both 4 places).

```bash run
cd /workspace/14-error-bars && python intervals.py
```

Captured in this lab with the finished code (v1, then v2, shortened):

```text
"v1": "n": 300, "passed": 236, "rate": 0.787, "wilson": [0.737, 0.829], "beta": [0.737, 0.829], "se_naive": 0.0237, "se_clustered": 0.0752
"v2": "n": 300, "passed": 264, "rate": 0.88,  "wilson": [0.838, 0.912], "beta": [0.838, 0.912], "se_naive": 0.0188, "se_clustered": 0.0685
```

The clustered standard error is more than three times the naive one, as Miller found for public benchmarks. Taken alone,
each version's rate is far less certain than "300 conversations" suggests. Press **Check**.
:::

:::step{type=concept title="Compare pairs, not averages" file="14-error-bars/paired.py" line="13-22"}
Comparing two separate intervals throws away the most useful fact: v1 and v2 answered **the same** 300 conversations. Most
conversations are easy for both or hard for both; what matters is where they **differ**. So compare pair by pair:

| | v2 passes | v2 fails |
|---|---|---|
| **v1 passes** | both fine | **only v1** |
| **v1 fails** | **only v2** | both fail |

- The **paired difference** is v2's rate minus v1's, and its standard error comes from the per-conversation differences
  (+1, 0 or -1): their standard deviation over sqrt(n). Because the shared difficulty cancels out, it is much smaller than
  comparing two separate intervals.
- **McNemar's test** (Quinn McNemar, 1947) asks whether "only v2" and "only v1" could be the same size by chance: under no
  real difference, each disagreement is a coin toss, so `binomtest(only_v2, only_v1 + only_v2, 0.5)` gives the p-value.
- **Power**: to detect a difference d with 80% power at 95% confidence, you need about `(1.96 + 0.84)² x variance / d²`
  conversations, where variance is that of the per-conversation differences. Do this sum **before** an evaluation, to know
  whether it can answer the question at all.

Check yourself: v2 fixes 33 conversations and breaks 5. Is "v2 is 9.3 points better" the whole story? (No: it is net. Five
conversations that v1 handled are now broken, and someone should read them.)
:::

:::step{type=task task=paired_comparison title="Your turn: v1 against v2, pair by pair" file="14-error-bars/paired.py" line="13-22"}
In `paired.py`, finish `compare(a, b)`: over the conversations both have, `only_v1` and `only_v2`, `difference` (v2 minus
v1, 3 places), `se_paired` (4 places), `mcnemar_p` (three significant figures) and `items_for_3_points`, the conversations
needed to detect a 3-point difference with 80% power, rounded up.

```bash run
cd /workspace/14-error-bars && python paired.py
```

Captured in this lab with the finished code:

```text
{
 "n": 300,
 "only_v1": 5,
 "only_v2": 33,
 "difference": 0.093,
 "se_paired": 0.0198,
 "mcnemar_p": 4.26e-06,
 ...
 "items_for_3_points": 1028
}
```

v2 is better on these code checks, and not by luck: 33 fixes against 5 breaks, p about 4 in a million. Now read what the
checks say underneath (`grade.py` on v2): the wrong-language failures fell from 26 to 2 and the off-card rates from 9 to 0;
but duplicate invoices **rose** from 3 to 9, and other traders' invoices stayed at 25, because a prompt cannot add a check
the tools lack. And for a future 3-point improvement, 300 conversations would not be enough: about a thousand. Press
**Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
v1's interval is 74% to 83% and v2's is 84% to 91%. They do not overlap. Is that the right test?
:::
- [ ] Yes: no overlap means a real difference
- [x] It is a weak test: the paired comparison on the same conversations is far more sensitive, and overlapping intervals can still hide a real difference
- [ ] No: intervals cannot compare versions
:::explain
Comparing separate intervals ignores that both versions faced the same cases. The paired difference removes the shared
difficulty, so it can detect differences that separate intervals cannot.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why work out the needed sample size before running an evaluation?
:::
- [ ] To save tokens afterwards
- [x] So you know whether the evaluation can detect the difference you care about; otherwise "no significant difference" means nothing
- [ ] McNemar's test requires it
:::explain
An evaluation too small to detect a 3-point change will usually report "no difference" even when there is one. Knowing that in
advance saves a wrong conclusion.
:::
:::

:::step{type=deep-dive title="Go deeper: statistics for evals"}
- **Repeat noisy items.** When the model is sampled with temperature, run each case several times and average per case;
  Miller shows this shrinks the error bars cheaply. Chapter 18 does repeated trials.
- **Many comparisons.** Compare twenty prompts and one will look significant by luck; decide the comparison before you look.
- **Report it.** A pass rate in a report should come with n, the interval, and the golden set's hash.
- **Sources:** Wilson, "Probable inference, the law of succession, and statistical inference" (1927); McNemar (1947); Miller,
  "Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations" (arXiv 2411.00640, 2024); Bowyer and others
  on small-sample intervals for evaluations (ICML 2025).
:::

:::step{type=recap}
You can now:

- put Wilson and Beta intervals on a pass rate, and say when the textbook interval lies;
- compute a clustered standard error when cases fail in groups;
- compare two versions pair by pair, with the paired difference and McNemar's test;
- work out how many cases an evaluation needs before running it.

That ends Part 3. Next, Part 4, chapter 15: retrieval, measured separately from the answers built on it.
:::

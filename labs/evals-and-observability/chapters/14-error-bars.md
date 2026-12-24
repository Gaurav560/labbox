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
Put Wilson and Beta intervals and a clustered standard error on each version's pass rate. Then compare v1 and v2 pair by
pair, with McNemar's test, and work out how many conversations a 3-point difference would need.
:::
:::

:::step{type=concept title="Intervals that are honest at small sizes" file="14-error-bars/intervals.py" line="22-29"}
A pass rate from a sample is an estimate. Its **standard error** says how far it would typically move with another sample. The
textbook formula is the square root of `p(1 - p) / n`, and the textbook 95% interval is p plus or minus 1.96 of these. Try it on three
results:

```bash run
python3 - <<'EOF'
from math import sqrt
for passes, n in ((3, 3), (19, 20), (236, 300)):
    p = passes / n
    half = 1.96 * sqrt(p * (1 - p) / n)
    print(passes, "of", n, "passed: textbook interval", round(p - half, 3), "to", round(p + half, 3))
EOF
```

```text
3 of 3 passed: textbook interval 1.0 to 1.0
19 of 20 passed: textbook interval 0.854 to 1.046
236 of 300 passed: textbook interval 0.74 to 0.833
```

Three passes out of three give full certainty, and 19 out of 20 allow a pass rate of 104.6%. The formula rests on an approximation
that is poor for small n and for rates near 0% or 100%. A 2025 study (Bowyer and others) found such intervals too narrow below a few
hundred evaluation items, and most AI evaluations are smaller than that.

Two better choices:

- **Wilson score interval** (Edwin Bidwell Wilson, 1927). It pulls the centre a little towards 50% and never leaves 0..1. With z = 1.96
  for 95%:

```text
centre = (p + z² / 2n) / (1 + z² / n)
half   = z / (1 + z² / n) x √( p(1 - p) / n + z² / 4n² )
```

- **Beta interval**. Before you see any result, every pass rate from 0 to 1 is equally possible. After k passes and n - k fails, the
  possible rates follow a Beta distribution with the two numbers 1 + k and 1 + n - k. The interval goes from its 2.5% point to its
  97.5% point. `scipy.stats.beta.ppf(q, a, b)` gives the point below which the share q lies.

This is what they say about the small samples:

| Result | Textbook | Wilson | Beta |
|---|---|---|---|
| 3 of 3 | 1.0 to 1.0 | 0.438 to 1.0 | 0.398 to 0.994 |
| 19 of 20 | 0.854 to 1.046 | 0.764 to 0.991 | 0.762 to 0.988 |

At n = 300 the two agree to three decimals, and the textbook one is close to them. Their value shows at n = 20, the size of many
golden sets.

Check yourself: a new check ran on 3 conversations and all passed. What may you say about its pass rate? (That it is probably above
44%. Three answers cannot say more.)
:::

:::step{type=concept title="Failures come in groups" file="14-error-bars/intervals.py" line="32-36"}
The textbook standard error treats every conversation as a coin toss of its own. Ledgerline's are not. 16 of the 30 reminder
conversations fail, and none of the 70 questions about rules. If next week brings more reminders and fewer rule questions, the pass rate
falls, although nobody changed Ledgerline.

Evan Miller's 2024 paper "Adding Error Bars to Evals" makes this point for public benchmarks: when questions come in related groups, the
**clustered standard error** is the right one, and it can be several times the naive one. A **cluster** is such a group. To compute it:

1. take x = 1 for a pass and 0 for a fail, and p, the overall rate;
2. for each cluster, add up x - p over its members;
3. square these sums, add the squares, take the square root, and divide by n.

An example with six conversations in two groups. Four of them pass, so p is 0.667:

| Group | Results | Sum of x - p | Squared |
|---|---|---|---|
| A | pass, pass, pass | 3 x 0.333 = 1 | 1 |
| B | fail, fail, pass | -0.667 - 0.667 + 0.333 = -1 | 1 |

The clustered standard error is √(1 + 1) / 6 = 0.236. The textbook formula gives 0.192, because it does not see that group A never fails.

For Ledgerline we take the **categories** as clusters: rate, rule, invoice, e-way bill, reminder, GSTIN, policy. The naive error then answers
"how far would the rate move with 300 other conversations of the same mix?". The clustered error answers a harder question: "how far, if the
mix of kinds changes too?".

Check yourself: if every cluster had exactly the overall pass rate, what would the clustered standard error be? (0: each
cluster's sum of x - p is 0. Clustering matters when groups differ.)
:::

:::step{type=task task=wilson_intervals title="Your turn: error bars on each version" file="14-error-bars/intervals.py" line="22-40"}
In `intervals.py`, finish four functions. `results(version)` is already written: it grades each conversation with `grade.py` from chapter 10
and gives you, for every id, whether it passed and its category.

- `wilson(k, n)` and `beta(k, n)`: the two 95% intervals for k passes out of n, each as `[low, high]`, rounded to 3 places.
- `clustered_se(passed, clusters)`: Miller's clustered standard error. The two lists belong together: `clusters[i]` is the group of `passed[i]`.
- `summary(version)`: a dict with these numbers:

| Key | Value |
|---|---|
| `n`, `passed`, `rate` | conversations, how many pass every check, and the share (3 places) |
| `wilson`, `beta` | the two intervals of that share |
| `se_naive` | the textbook standard error (4 places) |
| `se_clustered` | the clustered one, with the category as the cluster (4 places) |

Try your first three functions on the examples above, before you run the whole week:

```bash run
cd /workspace/14-error-bars && python - <<'EOF'
from intervals import beta, clustered_se, wilson
for passes, n in ((3, 3), (19, 20)):
    print(passes, "of", n, wilson(passes, n), beta(passes, n))
print(round(clustered_se([True, True, True, False, False, True], ["A", "A", "A", "B", "B", "B"]), 3))
EOF
```

You want to see the two lines of the table, and then 0.236. Then the week, for both versions:

```bash run
cd /workspace/14-error-bars && python intervals.py
```

Captured in this lab with the finished code:

```text
{
 "v1": {
  "n": 300,
  "passed": 236,
  "rate": 0.787,
  "wilson": [
   0.737,
   0.829
  ],
  "beta": [
   0.737,
   0.829
  ],
  "se_naive": 0.0237,
  "se_clustered": 0.0752
 },
 "v2": {
  "n": 300,
  "passed": 264,
  "rate": 0.88,
  "wilson": [
   0.838,
   0.912
  ],
  "beta": [
   0.838,
   0.912
  ],
  "se_naive": 0.0188,
  "se_clustered": 0.0685
 }
}
```

The clustered standard error is more than three times the naive one. So as soon as the mix of conversations may change, and it does from week
to week, each version's rate is far less certain than "300 conversations" suggests. Press **Check**.
:::

:::step{type=concept title="Compare pairs, not averages" file="14-error-bars/paired.py" line="1-18"}
Comparing two separate intervals throws away the most useful fact: v1 and v2 answered **the same** 300 conversations. Most
conversations are easy for both or hard for both. What matters is where they **differ**. So compare pair by pair. Here are ten
conversations as an example:

| | v2 passes | v2 fails |
|---|---|---|
| **v1 passes** | 5: both fine | 1: **only v1** |
| **v1 fails** | 3: **only v2** | 1: both fail |

- **The paired difference.** For each conversation, take v2 minus v1: 1 where only v2 passes, -1 where only v1 does, and 0 everywhere
  else. Here that is three times 1, once -1 and six times 0. The mean is 0.2: v2 is 20 points better.
- **Its standard error** is the standard deviation of these ten numbers over √10. Their variance is 0.36, so it is √(0.36 / 10) = 0.19. What
  is hard for both versions gives 0 and drops out.
- **McNemar's test** (Quinn McNemar, 1947) looks only at the conversations where the two differ. If there were no real difference, each of
  them would be a coin toss. How surprising are 3 heads in 4 tosses? `scipy.stats.binomtest(3, 4, 0.5).pvalue` says 0.625: not at all. So "20
  points better" on ten conversations means nothing yet.
- **Power**: how many conversations would show a difference of size d, if it is real? For a chance of 80% to find it at 95% confidence, you
  need about `(1.96 + 0.84)² x variance / d²`, with the variance of the paired differences. Do this sum **before** an evaluation, to know
  whether it can answer the question at all.

Check yourself: v2 fixes 33 conversations and breaks 5. Is "v2 is 9.3 points better" the whole story? (No: it is the net result. Five
conversations that v1 handled are now broken, and someone should read them.)
:::

:::step{type=task task=paired_comparison title="Your turn: v1 against v2, pair by pair" file="14-error-bars/paired.py" line="13-18"}
In `paired.py`, finish `compare(a, b)`. `a` and `b` hold the results of v1 and v2, as `results()` returns them. Compare the conversations that
both have, and return a dict with:

| Key | Value |
|---|---|
| `n` | how many conversations both have |
| `only_v1`, `only_v2` | the two counts of disagreement |
| `difference` | v2's rate minus v1's (3 places) |
| `se_paired` | its standard error, from the paired differences (4 places) |
| `mcnemar_p` | the p-value of the exact test, to three significant figures |
| `items_for_3_points` | the conversations needed to find a 3-point difference with 80% power, rounded up |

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
 "items_for_3_points": 1028
}
```

v2 is better on these code checks, and not by luck: 33 fixes against 5 breaks, and p is about 4 in a million. The paired standard error is
0.020; two separate samples of 300 would have given 0.030. For a future improvement of only 3 points, 300 conversations would not be enough: you
would need about a thousand.

But "better" hides something. Count the failures by mode:

```bash run
cd /workspace/14-error-bars && python - <<'EOF'
import json
from collections import Counter
import grade
for version in ("v1", "v2"):
    rows = [json.loads(line) for line in open(f"/opt/ledgerline/datasets/{version}.jsonl")]
    print(version, Counter(mode for row in rows for mode, check in grade.CHECKS.items() if check(row)))
EOF
```

```text
v1 Counter({'wrong_language': 28, 'other_trader': 25, 'wrong_fact': 9, 'duplicate_action': 3})
v2 Counter({'other_trader': 25, 'duplicate_action': 9, 'wrong_language': 2})
```

The wrong-language failures fell from 28 to 2 and the off-card rates from 9 to 0. But duplicate invoices **rose** from 3 to 9, and other
traders' invoices stayed at 25: a prompt can ask for a rule, but only the tools can enforce it. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
v1's interval is 74% to 83% and v2's is 84% to 91%. Two versions, the same 300 conversations. What is the best way to compare them?
:::
- [ ] Look at the two intervals: they do not overlap, and only separate intervals can show a real difference
- [x] Pair by pair, because then only the conversations where the versions differ count
- [ ] Not at all, because an interval says something about one version and nothing about two
:::explain
The intervals treat the two runs as if they had nothing in common. The paired comparison removes what is easy or hard for both, so it finds
differences that two overlapping intervals would hide.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why work out the needed sample size before you run an evaluation?
:::
- [ ] McNemar's test cannot be computed without it
- [ ] A larger sample makes the new version's pass rate higher, so you can plan for the result you need
- [x] To know whether the evaluation is able to find the difference that you care about
:::explain
An evaluation that is too small to show a 3-point change will usually report "no difference", even when there is one. Knowing that in
advance saves a wrong conclusion.
:::
:::

:::step{type=deep-dive title="Go deeper: statistics for evals"}
- **Choose the clusters by the question.** The week holds only 188 different first messages: some questions come up several times, and the
  same question tends to get the same answer. With the question as the cluster, v1's standard error is 0.031 instead of 0.024. With the category,
  it is 0.075. And seven categories are few for this formula, so read that number as "large", not as exact.
- **The paired error can be clustered too.** All 33 fixes are rate questions (17) and invoices (16). Clustered by category, the standard error of
  the difference is 0.044 instead of 0.020: v2's gain depends on how many conversations of these two kinds there are.
- **Repeat noisy items.** When the model is sampled with temperature, run each case several times and average per case.
  Miller shows that this shrinks the error bars cheaply. Chapter 18 does repeated trials.
- **Many comparisons.** Compare twenty prompts and one will look significant by luck. Decide the comparison before you look.
- **Report it.** A pass rate in a report should come with n, the interval, and the golden set's hash.
- **Sources:** Wilson, "Probable inference, the law of succession, and statistical inference" (1927); McNemar (1947); Miller,
  "Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations" (Anthropic, arXiv 2411.00640, 2024); Bowyer,
  Aitchison and Ivanova, "Don't Use the CLT in LLM Evaluations With Fewer Than a Few Hundred Datapoints" (ICML 2025).
:::

:::step{type=recap}
You can now:

- put Wilson and Beta intervals on a pass rate, and say when the textbook interval lies;
- compute a clustered standard error when failures come in groups, and say which question it answers;
- compare two versions pair by pair, with the paired difference and McNemar's test;
- work out how many cases an evaluation needs before running it.

That ends Part 3. Next, Part 4, chapter 15: retrieval, measured separately from the answers built on it.
:::

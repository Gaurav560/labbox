:::step{type=story title="Is v2 better, or just different?"}
After chapter 8, the team wrote a second system prompt for Ledgerline, v2: reply in the trader's language, never guess a rate
for an item not on the card, act only on the trader's own invoices, call `draft_invoice` once, refuse to fake, split or
backdate an invoice. Then they ran it on the same 300 recorded conversations (through the gateway, recorded like the first
week) and graded both versions with chapter 10's code checks.

v1 passes 236 of 300, 78.7%. v2 passes 264, 88.0%. Nine points better, and someone has already written "v2 is a big
improvement" in the team channel. Maybe. How far would these rates move with other conversations? Could luck alone have put v2
ahead? How many conversations would show a smaller lead? And is "passes all code checks" the same as "better"?

You need no statistics for this. Each method starts with a few coins or conversations that you can count by hand, and it gets its
name last.

:::mission
Put an **error bar** on each version's pass rate: a range that says how far it may be off. Then compare v1 and v2 pair by pair, and
work out how many conversations a 3-point difference would need.
:::
:::

:::step{type=concept title="How far can a pass rate move?" file="14-error-bars/intervals.py" line="13"}
v1 passed 236 of 300 conversations. Next week brings 300 others of the same kinds, and nobody changes Ledgerline. How far can the
number move by luck alone?

Flip a coin ten times and count the heads. You expect five, and four or six surprise nobody. But two? Let the computer do it 10,000
times. Then let it do the same with 300 conversations that each pass with a chance of 0.787, v1's rate:

```bash run
python3 - <<'EOF'
import numpy as np
rng = np.random.default_rng(14)
# ten flips, 10,000 times
heads = rng.binomial(10, 0.5, 10000)
for k in range(11):
    share = np.mean(heads == k)
    bar = "#" * round(100 * share)
    print(f"{k:2} heads {share:6.1%} {bar}")
# 300 conversations, 10,000 times
rates = rng.binomial(300, 0.787, 10000) / 300
low, high = np.percentile(rates, [2.5, 97.5])
print(f"v1, the middle 95%: {low:.2f} to {high:.2f}")
EOF
```

```text
 0 heads   0.1%
 1 heads   0.9% #
 2 heads   4.5% #####
 3 heads  11.7% ############
 4 heads  20.4% ####################
 5 heads  24.8% #########################
 6 heads  20.1% ####################
 7 heads  11.8% ############
 8 heads   4.4% ####
 9 heads   1.1% #
10 heads   0.1%
v1, the middle 95%: 0.74 to 0.83
```

Two heads turn up now and then, no heads at all hardly ever. And v1 can land anywhere between 74% and 83%, although nothing has changed.

The bars have the shape of a bell. How wide it is, a formula tells you without 10,000 tries. For a rate p and n tries it gives the
typical distance from the true rate, the **standard error**:

```text
√( p(1 - p) / n )

ten flips:  √( 0.5 x 0.5 / 10 )      = 0.158
v1:         √( 0.787 x 0.213 / 300 ) = 0.024
```

That is 1.6 heads of ten, and 7 passes of 300. About 95 of 100 results land within 1.96 standard errors of the true rate: 3 heads or 14
passes to each side, just what the computer found.

Now turn it round, for the one sample that you have. Go 1.96 standard errors down and up from the rate that you measured. Do that with
100 samples, and about 95 of these ranges hold the true rate. This is the textbook's **95% interval**. (The 1.96 is `Z` in line 13 of
`intervals.py`.)

Check yourself: you want an interval half as wide. How many conversations does that take? (Four times as many: n stands under the root.)
:::

:::step{type=concept title="Intervals that are honest at small sizes" file="14-error-bars/intervals.py" line="22-29"}
A new check ran on three conversations, and all three passed. Is its pass rate 100%?

The textbook says so: p is 1, p(1 - p) is 0, and the interval goes from 1.0 to 1.0. But a check that passes only half of the time also
passes three in a row, once in eight tries: 0.5 x 0.5 x 0.5 = 0.125. And for 19 of 20 the textbook allows a pass rate of 104.6%. Its
formula rests on the bell curve, which fits badly when n is small or the rate is near 0% or 100%.

Two better methods ask the other way round: **which true rates could be behind this result?**

**The Wilson score interval** (Edwin Bidwell Wilson, 1927) goes from centre - half to centre + half. Below each formula stand the numbers
for 3 of 3: p is 1, n is 3, z is 1.96 for 95%, and z² is 3.84.

```text
centre = (p + z² / 2n) / (1 + z² / n)
       = (1 + 3.84 / 6) / (1 + 3.84 / 3) = 0.719

half = z / (1 + z² / n) x √( p(1 - p) / n + z² / 4n² )
     = 1.96 / (1 + 3.84 / 3) x √( 0 + 3.84 / 36 )
     = 0.281
```

That makes 0.438 to 1.0. The centre has moved from p towards 50%, as if about four more conversations had come in, two passes and two
fails. And the second part under the root is never 0, so three passes no longer look like a proof.

**The Beta interval** weighs every rate from 0 to 1 by how well it explains the result. A rate of 0.9 gives three passes in
0.9 x 0.9 x 0.9 = 73% of all tries, a rate of 0.2 in less than 1%. The weights form a curve, the **Beta
distribution**. Two numbers give it its shape: 1 + k and 1 + n - k, for k passes out of n, so 4 and 1 here. The interval goes from its 2.5%
point to its 97.5% point. `scipy.stats.beta.ppf(q, a, b)` finds such a point: a and b are the two numbers, and q is the share of the weight
below it.

| Result | Textbook | Wilson | Beta |
|---|---|---|---|
| 3 of 3 | 1.0 to 1.0 | 0.438 to 1.0 | 0.398 to 0.994 |
| 19 of 20 | 0.854 to 1.046 | 0.764 to 0.991 | 0.762 to 0.988 |

For v1's 236 of 300 all three nearly agree. For 20 conversations, the size of many golden sets, take one of the last two.

Check yourself: 3 of 3 conversations passed. What may you say about the pass rate? (That it is probably above 44%. Three answers cannot
say more.)
:::

:::step{type=concept title="Failures come in groups" file="14-error-bars/intervals.py" line="32-35"}
So far, next week's conversations were of the same kinds as this week's. But 16 of the 30 reminder conversations fail, and none of the 70
questions about rules. If more reminders come and fewer rule questions, the pass rate falls, although nobody changed Ledgerline. How far
can it move when the mix changes too?

Here are six conversations in two groups. Four of them pass, so p is 0.667. Write x = 1 for a pass and x = 0 for a fail:

| Group | Results | Sum of x - p | Squared |
|---|---|---|---|
| A | pass, pass, pass | 0.333 + 0.333 + 0.333 = 1 | 1 |
| B | fail, fail, pass | -0.667 - 0.667 + 0.333 = -1 | 1 |

1. For each group, add up x - p over its members. A group that does as well as the average gives 0.
2. Square these sums, and add the squares: 1 + 1 = 2.
3. Take the square root, and divide by n: √2 / 6 = 0.236.

The formula from before gives √( 0.667 x 0.333 / 6 ) = 0.192. That is too small: it does not see that group A never fails.

Such a group is called a **cluster**, and the result is the **clustered standard error**. Evan Miller's paper "Adding Error Bars to Evals"
(2024) asks for it when questions come in related groups. It can be several times the **naive** one, which knows no groups. Ledgerline's
clusters are the seven **categories**: rate, rule, invoice, e-way bill, reminder, GSTIN, policy.

Check yourself: if every cluster had exactly the overall pass rate, what would the clustered standard error be? (0: each
cluster's sum of x - p is 0. Clustering matters when groups differ.)
:::

:::step{type=task task=wilson_intervals title="Your turn: error bars on each version" file="14-error-bars/intervals.py" line="22-41"}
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
v2 is 9.3 points ahead. How far can this lead move?

Two separate intervals throw away your best fact: v1 and v2 answered **the same** conversations. So compare them one by one. Ten
conversations as an example, with 1 for a pass and 0 for a fail:

| Conversation | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| v1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 |
| v2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| v2 - v1 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | -1 | 0 |

What is easy for both or hard for both gives 0. The rest decides: only v2 passes three conversations, and only v1 passes one. The mean of
the last row is 2 / 10 = 0.2, so v2 is 20 points ahead.

How far can it move? p(1 - p) does not help here: it is made for zeros and ones, and this row has a -1 too. So take what stands behind it, the
**variance**: the average squared distance from the mean. From 0.2, a 1 is 0.8 away, a -1 is 1.2 away, and a 0 is 0.2 away:

```text
variance = (3 x 0.8² + 1 x 1.2² + 6 x 0.2²) / 10
         = 0.36

standard error = √( variance / n )
               = √( 0.36 / 10 ) = 0.19
```

(For zeros and ones this gives exactly p(1 - p). The root of the variance is called the standard deviation.)

The interval goes 1.96 standard errors down and up, from -0.17 to 0.57. 0 lies inside, so v2 may still be no better than v1.

Check yourself: on the 300 conversations v2 fixes 33 and breaks 5. Is "v2 is 9.3 points better" the whole story? (No: it is the net result.
Five conversations that v1 handled are now broken, and someone should read them.)
:::

:::step{type=concept title="Could it be luck?" file="14-error-bars/paired.py" line="13-18"}
In the ten conversations v2 won three times and v1 once. Would a coin do that too?

Suppose that both versions are equally good. Then each conversation where they differ could just as well have gone the other way, like a flip
of a coin. There are four of them, and four coins can fall in 2 x 2 x 2 x 2 = 16 ways:

| Coins that go to v2 | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| Ways to get there | 1 | 4 | 6 | 4 | 1 |

You saw 3 to 1. Count every result that is at least as far from even, for one side or the other: 1 + 4 on the left, 4 + 1 on the right.
That is 10 of 16 ways, or 0.625. Coins do this more often than not, so "20 points better" on ten conversations means nothing yet.

This share is the **p-value**: how often luck alone gives a result at least as far from even, if there is no real difference. When it is
large, luck explains what you saw. When it is small, 0.01 or 0.001, luck hardly ever does this.

Leaving out the pairs that agree and comparing the rest with coins is **McNemar's test** (Quinn McNemar, 1947). Done by counting it is exact:
it needs no bell curve. scipy counts for you: `scipy.stats.binomtest(3, 4, 0.5).pvalue` takes the wins, the number of coins and the chance
of each.

Check yourself: both versions agree on six of eight questions, and the new one wins the other two. Is it better? (Nobody can say. Two coins
fall on the same side in 2 of 4 ways: p is 0.5.)
:::

:::step{type=concept title="How many conversations would show it?" file="14-error-bars/paired.py" line="13-18"}
The next prompt may be only 3 points better. Can 300 conversations show that? Ask this **before** you pay for an evaluation.

1. A lead stands out from luck when you measure at least 1.96 standard errors, because then 0 lies outside its interval.
2. What you measure scatters around the true lead. If the true lead is exactly 1.96 standard errors, half of all evaluations measure less, and
   miss it.
3. Give it 0.84 standard errors more, and 80 of 100 find it: in a bell curve, 80 of 100 values lie above the point 0.84 standard errors below
   the middle.

So d, the lead that you want to find, has to be

```text
d = (1.96 + 0.84) x √( variance / n )
```

Solve this for n, and you have the number of conversations. Below it stand the numbers of the ten, where the variance is 0.36 and d is 0.2:

```text
n = (1.96 + 0.84)² x variance / d²
  = 2.8² x 0.36 / 0.2² = 70.6
```

So it takes 71 conversations to show 20 points. For 10 points it takes 283, four times as many, because d is squared.

The chance to find a lead that is really there, here 80%, is the **power** of an evaluation.

Check yourself: 71 conversations show no clear lead. Are the two versions equally good? (You do not know. One evaluation in five misses even
a real lead of 20 points, and it misses smaller ones more often.)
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
| `mcnemar_p` | the p-value of the exact test, to three significant digits: `float(f"{p:.3g}")` |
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

:::step{type=try title="The same comparison on an eval platform" file="14-error-bars/experiments.py" line="50-67"}
A comparison is worth more when the whole team can open it and read the answers side by side. Eval platforms have a place for that. They
use four words, and you have built all four things by hand already:

| Word on the platform | In this course |
|---|---|
| **dataset**, made of examples | the 300 conversations of the week, or chapter 9's golden set |
| **experiment** | what one version did with all of them: v1, v2 |
| **run** | what it did with one example |
| **evaluation** | what one check says about one run |

`experiments.py` is written already. It sends the week to Phoenix as a dataset, and v1 and v2 as two experiments on it, with the four code
checks as evaluations. (These posts do not pass the Collector, so the file takes the PANs out itself.) That takes about half a minute:

```bash run
cd /workspace/14-error-bars && phoenix-ui && python experiments.py
```

```text
Phoenix is on port 6006 now: open the Phoenix preview tab.
dataset week-300: 300 examples
experiment prompt v1: 300 runs, each with 4 evaluations
experiment prompt v2: 300 runs, each with 4 evaluations
```

1. In the **Phoenix** preview tab, open **Datasets & Experiments**, then `week-300`.
2. Tick `prompt v1` first and `prompt v2` second, and click **Compare** at the bottom. The one that you tick first is the base: the other is
   compared with it.
3. Click **Metrics** at the top right. Every number is the share of conversations without that failure, so higher is better:

| Evaluation | prompt v1 | prompt v2 | Change |
|---|---|---|---|
| no duplicate_action | 0.99 | 0.97 | ↓ 2.0% |
| no other_trader | 0.91 | 0.91 | no change |
| no wrong_fact | 0.97 | 1 | ↑ 3.1% |
| no wrong_language | 0.90 | 0.99 | ↑ 9.6% |

(Phoenix cuts the digits off and does not round. "Change" is a share of the first number, not points: 0.99 is 9.6% more than 0.90.)

One arrow points down. Which conversations are behind it? Go back to **Grid**, paste this into the filter box above the table, and press Enter:

```text
experiments[1].evals["no duplicate_action"].score < experiments[0].evals["no duplicate_action"].score
```

`experiments[0]` is the base. Seven conversations stay: c001, c004, c010, c019, c022, c057 and c261. Read the first one. The two replies look
alike, and both are polite. The line above them differs: v1 used `draft_invoice` once, v2 used it twice. This is what a platform is good at:
two clicks from a number to the answers behind it, for everyone in the team.

**What this screen does not tell you** is whether a change could be luck. It shows 2.0% down and 9.6% up in the same way. For that you have the
paired test, now for one kind of failure at a time:

```bash run
cd /workspace/14-error-bars && python - <<'EOF'
import json
from scipy.stats import binomtest
import grade
v1, v2 = ({row["conversation_id"]: row for row in map(json.loads, open(f"/opt/ledgerline/datasets/{version}.jsonl"))} for version in ("v1", "v2"))
for mode, failed in grade.CHECKS.items():
    broken = sum(failed(v2[i]) and not failed(v1[i]) for i in v1)
    fixed = sum(failed(v1[i]) and not failed(v2[i]) for i in v1)
    p = binomtest(fixed, broken + fixed, 0.5).pvalue if broken + fixed else 1
    print(f"{mode:17}broken {broken}  fixed {fixed:2}  p {p:.2g}")
EOF
```

```text
other_trader     broken 0  fixed  0  p 1
duplicate_action broken 7  fixed  1  p 0.07
wrong_language   broken 0  fixed 26  p 3e-08
wrong_fact       broken 0  fixed  9  p 0.0039
```

The better language and the better facts are no luck. The duplicates are not settled by counting: eight coins fall 7 to 1, or all to one side, in 7 of 100
tries. More conversations would settle it, but nobody has to wait for them. Read the other six in the same way: each time, one request became
two saved invoices. Counting tells you how sure you may be, and reading tells you what is broken. Chapter 20 stops v2 for exactly this failure.

(How to do this on your own computer stands in Go deeper.)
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

:::step{type=deep-dive title="Go deeper: more statistics, and Phoenix on your own computer"}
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
  Aitchison and Ivanova, "Don't Use the CLT in LLM Evaluations With Fewer Than a Few Hundred Datapoints" (ICML 2025): below that size, they
  found the textbook interval too narrow.

**On your own computer** you do not need a program like `experiments.py`. Phoenix has a client that sends the dataset, runs your app on every
example, and stores what your checks say. Install both, and start Phoenix:

```bash
pip install arize-phoenix arize-phoenix-client
phoenix serve
```

Then, in a second terminal, run a file like this one:

```python
from phoenix.client import Client

client = Client(base_url="http://localhost:6006")
dataset = client.datasets.create_dataset(
    name="first-questions",
    inputs=[{"question": "denim jeans pe kitna GST lagega?"}, {"question": "GST rate on cotton yarn?"}],
    outputs=[{"rate": None}, {"rate": 5}])


def task(input):                               # here you call your own app
    return {"reply": "Cotton yarn: 5% GST." if "yarn" in input["question"] else "I can't help with that."}


def gives_the_rate(output, expected):          # a check: True or False
    return expected["rate"] is None or f"{expected['rate']}%" in output["reply"]


client.experiments.run_experiment(dataset=dataset, task=task, evaluators=[gives_the_rate], experiment_name="my first prompt")
```

It prints the address of a page like the one that you have just seen, and ends with `Experiment completed: 2 task runs, 1 evaluator runs, 2
evaluations`. LangSmith, Langfuse and Braintrust work in the same way, each with a client of its own.
:::

:::step{type=recap}
You can now:

- put Wilson and Beta intervals on a pass rate, and say when the textbook interval lies;
- compute a clustered standard error when failures come in groups, and say which question it answers;
- compare two versions pair by pair, and say how often luck alone would do the same, with McNemar's test and its p-value;
- work out how many cases an evaluation needs before running it;
- put a dataset and two experiments on an eval platform, find the conversations behind a worse number, and say what its screen leaves to you.

That ends Part 3. Next, Part 4, chapter 15: retrieval, measured separately from the answers built on it.
:::

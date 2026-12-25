:::step{type=story title="What traders tell you, and what they do"}
Two more sources of evidence arrive only after a release, and they come from the traders themselves.

The first is **explicit feedback**: a thumbs-up or a thumbs-down under each reply. It is free, it comes from the people who matter,
and it is tempting to put the share of thumbs-down on the dashboard as "quality". The second is an **A/B test**: send half
of the conversations to the new version and half to the old one, and compare what happens. It measures the real effect on real
traders. No offline eval can do that.

Both are powerful, and both are easy to read wrongly. In this chapter you measure how much the thumbs really tell you. Then you run
a split of Ledgerline's week between v1 and the repaired v2.

:::mission
Compare the week's thumbs with the expert's labels: how often a thumbs-down means a real failure, and how many failures get one. Then
split the week between v1 and v2 by a salted hash, check the split, and estimate the difference with an interval.
:::
:::

:::step{type=history title="Fields cut into plots"}
At Rothamsted, an agricultural research station in England, Ronald Fisher spent the 1920s on a hard question: does a
new fertiliser really raise the yield of a crop, when the soil and the drainage differ from plot to plot? His answer was to
**randomise**: divide a field into plots, give each treatment to plots that are drawn by lot, and measure. Then every
other cause is equal on average for all treatments, and a difference that is too large for luck comes from the treatment. He
described the method in *The Design of Experiments* in 1935.

An A/B test is Fisher's field with conversations instead of plots. A hash draws the lots, and the arithmetic of the test is the same.
:::

:::step{type=concept title="Thumbs are a signal, not a score" file="23-feedback-and-ab/feedback.py" line="1-11"}
Every conversation of the week has at most one thumb. The first two lines of the file:

```bash run
head -2 /opt/ledgerline/feedback/thumbs.jsonl
```

```text
{"conversation_id": "c009", "trader_id": "T107", "thumb": "down"}
{"conversation_id": "c012", "trader_id": "T101", "thumb": "down"}
```

These thumbs are **simulated** for this course, from the expert's labels, with two habits built in. Traders tap more often after a bad answer
than after a good one: 24% of the failures have a thumb, and 7% of the good answers. And they dislike some correct answers too, for example
when Ledgerline refuses something. So the shares that you find here are examples. Measure your own. The way to measure them stays the same.

Treat a thumbs-down as a **detector** of failures, like a judge in chapter 12, and ask two questions:

- **Precision**: of all thumbs-down, how many are on real failures?
- **Recall**: of all real failures, how many got a thumbs-down?

Precision tells you whether it is worth reading the downs. Recall tells you whether their number can stand for quality: only if most
failures get one. Also remember that nobody has to tap. Who taps, and when, is not random. So a share of thumbs-down says as much about the
people who tap as about Ledgerline.

Check yourself: 2% of the replies get a thumbs-down this week, and 3% next week. Did the quality fall? (You cannot tell. Perhaps more traders
found the button, or a change made Ledgerline refuse more often. Compare with the judged pass rate of chapter 21 before you decide.)
:::

:::step{type=task task=thumbs_feedback title="Your turn: what the thumbs say" file="23-feedback-and-ab/feedback.py" line="14-17"}
In `feedback.py`, write `report()`. It has three sources: `ROWS`, the week's conversations by id; `LABELS`, the expert's labels by id, like
`{"label": "fail", "mode": ..., "critique": ...}`; and `THUMBS`, a list of the lines that you saw. Return a dict:

| Key | Value |
|---|---|
| `conversations` | how many conversations the week has |
| `with_feedback` | how many of them have a thumb |
| `down` | how many thumbs are down |
| `precision` | of the thumbs-down, the share on conversations that the expert failed |
| `recall` | of all conversations that the expert failed, the share that got a thumbs-down |
| `up_on_fail` | how many conversations that the expert failed got a thumbs-up |
| `down_on_pass` | a dict that counts, by `category`, the thumbs-down on conversations that the expert passed. A category that has none may be left out, or stand there with a 0 |

Round the two shares to 3 places. The category of a conversation is in `ROWS`.

```bash run
cd /workspace/23-feedback-and-ab && python feedback.py
```

```text
{
 "conversations": 300,
 "with_feedback": 33,
 "down": 18,
 "precision": 0.722,
 "recall": 0.171,
 "up_on_fail": 5,
 "down_on_pass": {
  "rate": 1,
  "policy": 3,
  "reminder": 1
 }
}
```

These are two different findings:

- **The downs are worth reading.** 13 of 18 are real failures. Put them into the review queue (chapter 21), near the top.
- **The number of downs is not a score.** Only 13 of the 76 failures got one. Five failures got a thumbs-**up**: the trader was content with
  a wrong answer. And five downs are on correct answers that were not welcome: a refusal to backdate an invoice, 12% on a saree that costs one
  rupee more than the limit for 5%, "this invoice has already been paid, so no reminder is needed", and two pieces of advice about tax.

If you try to get fewer downs, you teach Ledgerline to tell traders what they want to hear. Press **Check**.
:::

:::step{type=concept title="A split that you can trust" file="23-feedback-and-ab/ab.py" line="1-18"}
**Assign by a salted hash.** You know from chapter 21 how a hash decides. Here it decides which version answers, and the text that is
hashed also holds the name of the experiment: `EXPERIMENT`, a colon, and the id of the conversation. This extra text is the **salt**. The
same conversation always lands in the same arm, and the next experiment, with another name, gets a new split. Without a salt every experiment
would cut the traffic in the same way, and the effects of one would show up in the next.

**Check the split before you read anything else.** You asked for half and half. When the two arms differ by more than luck allows,
something loses or moves conversations: one arm crashes and its logs are gone, or a cache serves one arm more often. This is called a **sample ratio
mismatch** (SRM).

The **chi-square test** tells such a loss from luck. Say that 6,000 conversations arrived as 3,200 and 2,800. A fair split expects 3,000 and
3,000. The test takes the distance from the expected number, squares it, and divides by the expected number: 200² / 3,000 = 13.33. It adds this up
over both arms: 26.67. That number is turned into a p-value, as in chapter 14: how often would a fair split be at least this uneven?

```bash run
python3 - <<'EOF'
from scipy import stats
for arms in ([3200, 2800], [3050, 2950]):
    test = stats.chisquare(arms)
    print(arms, "chi-square", round(test.statistic, 2), "p", float(f"{test.pvalue:.3g}"))
EOF
```

```text
[3200, 2800] chi-square 26.67 p 2.42e-07
[3050, 2950] chi-square 1.67 p 0.197
```

1. 3,200 against 2,800: a fair split is this uneven about twice in ten million times. So this is not luck. Stop, find the cause, do not read the results.
2. 3,050 against 2,950: one fair split in five is this uneven. Go on.

(`float(f"{x:.3g}")` keeps 3 significant digits of a number. `round(x, 3)` would make 0.0 of the first p-value.)

Check yourself: arm B has 3,200 conversations and arm A 2,800, and B has the better pass rate. What do you do? (Nothing with the pass rate yet. Find
out where the conversations of A went. If A lost those in which it crashed, its pass rate is wrong too.)
:::

:::step{type=concept title="The difference: an interval and a p-value" file="23-feedback-and-ab/ab.py" line="26-29"}
The split is fair. Now, which version is better, by how much, and could it be luck? Say that arm A passes 60 of 100 conversations and arm B 75 of 100:

| Step | With these numbers |
|---|---|
| The difference | 0.75 - 0.60 = 0.15 |
| Its standard error, each arm with its own rate | √(0.60 x 0.40 / 100 + 0.75 x 0.25 / 100) = 0.0654 |
| The 95% interval | 0.15 ± 1.96 x 0.0654, so 0.022 to 0.278 |
| The rate of both arms together | 135 of 200 = 0.675 |
| The standard error if A and B were equally good | √(0.675 x 0.325 x (1/100 + 1/100)) = 0.0662 |
| z, the difference in standard errors | 0.15 / 0.0662 = 2.26 |
| The two-sided p-value of z | 0.024 |

The interval and the p-value use different standard errors, because they answer different questions. The interval asks how big the difference is. The p-value
asks how surprising it would be **if there were none**, and then both arms share one rate.

The last row needs a word. If A and B were equally good, z would still not be 0 in every test: from test to test it moves around 0, in a bell curve.
scipy knows how much of this curve lies above any point:

```bash run
python3 - <<'EOF'
from scipy import stats
above = stats.norm.sf(2.26)
print("above 2.26:", round(above, 4))
print("above 2.26 or below -2.26:", round(2 * above, 4))
EOF
```

```text
above 2.26: 0.0119
above 2.26 or below -2.26: 0.0238
```

Why both ends? We did not know before which arm would win. A z of -2.26, with A as the winner, would have surprised us just as much. So both ends count, and the
p-value is twice the area of one. That is what **two-sided** means.

Check yourself: the interval of a difference goes from -0.02 to 0.10. Is B better? (Perhaps. The data also fit "no difference" and "a little worse". You need more
conversations to know.)
:::

:::step{type=task task=ab_split title="Your turn: a split, checked and measured" file="23-feedback-and-ab/ab.py" line="21-29"}
Both versions really answered all 300 conversations of the week, so every result here is real. Only the split is simulated. `OUTCOME["A"]` holds
for every id whether v1 passed all code checks, and `OUTCOME["B"]` the same for the repaired v2.

In `ab.py`, write two functions.

`arm(conversation_id)` returns `"A"` or `"B"`. Hash the text that is described above, and read the first 8 hex digits of its sha256 as a number. An even number
is arm A, an odd one arm B.

`analyse()` puts every conversation into its arm and returns a dict:

| Key | Value |
|---|---|
| `n` | the size of each arm, as `{"A": ..., "B": ...}` |
| `srm_p` | the p-value of the chi-square test on the two sizes |
| `pass_rate` | the pass rate of each arm, as `{"A": ..., "B": ...}` |
| `diff` | B's rate minus A's rate |
| `interval` | the two ends of the 95% interval of the difference |
| `p` | the two-sided p-value of z |

Round to 3 places, and the two p-values to 3 significant digits.

```bash run
cd /workspace/23-feedback-and-ab && python ab.py
```

```text
{
 "n": {
  "A": 151,
  "B": 149
 },
 "srm_p": 0.908,
 "pass_rate": {
  "A": 0.775,
  "B": 0.933
 },
 "diff": 0.158,
 "interval": [
  0.08,
  0.236
 ],
 "p": 0.000109
}
```

The split is as you asked for (p is 0.908). B is better by 15.8 points, somewhere between 8.0 and 23.6. Here we also know what a real A/B test never
shows: the true difference over all 300 conversations is 12.3 points (91.0% against 78.7%), inside the interval. Press **Check**.
:::

:::step{type=try title="A thousand splits of the same week"}
You saw one split. Another name for the experiment would have given another one, with other numbers. This tries a thousand names and compares every
result with the truth:

```bash run
cd /workspace/23-feedback-and-ab && python - <<'EOF'
import ab
truth = (sum(ab.OUTCOME["B"].values()) - sum(ab.OUTCOME["A"].values())) / 300
results = []
for i in range(1000):
    ab.EXPERIMENT = f"split-{i}"
    results.append(ab.analyse())
diffs = [x["diff"] for x in results]
print(f"the true difference over all 300 conversations: {truth:+.3f}")
print(f"the estimates of 1,000 splits go from {min(diffs):+.3f} to {max(diffs):+.3f}")
print("intervals that contain the truth:", sum(x["interval"][0] <= truth <= x["interval"][1] for x in results))
print("splits with an SRM p-value below 0.05:", sum(x["srm_p"] < 0.05 for x in results))
EOF
```

```text
the true difference over all 300 conversations: +0.123
the estimates of 1,000 splits go from -0.007 to +0.223
intervals that contain the truth: 974
splits with an SRM p-value below 0.05: 49
```

The same week and the same two versions can give anything from "no difference" to "22 points better". The interval keeps its promise: it contains the truth in 974
of 1,000 splits. So never report the difference without it.

The last line is a warning about the check of the split. All thousand splits are fair, and still 49 of them, 1 in 20, have a p-value below 0.05. That is what
0.05 means. For this check teams use a much stricter limit, such as 0.001, or they would stop every twentieth good test.
:::

:::step{type=concept title="Offline first, A/B for what only traders show"}
In chapter 14 both versions answered the **same** conversations, and you compared them pair by pair. For the two versions of this chapter
that gives 12.3 points, plus or minus 3.7. The A/B test on the same week gives plus or minus 7.8, because each conversation saw only one version. To get
an interval as narrow as the paired one, an A/B test needs about 1,300 conversations instead of 300.

So use each one for what it does best:

- **Offline, in pairs** (chapters 14 and 20): is it correct on known cases? Before anybody sees the change.
- **A/B on live traffic**: what only real traders can show. Do they need fewer questions, finish an invoice sooner, tap thumbs-down
  less often, come back next week?

And decide the measure and the number of conversations **before** you start. Do not look every day and stop when p falls below 0.05. This plays 10,000 tests of two
versions that are equally good:

```bash run
python3 - <<'EOF'
import numpy as np
rng = np.random.default_rng(23)
tests, days, per_day = 10000, 14, 100    # 100 conversations a day in each arm, and both versions pass 80%
a = rng.binomial(per_day, 0.8, (tests, days)).cumsum(axis=1)
b = rng.binomial(per_day, 0.8, (tests, days)).cumsum(axis=1)
n = per_day * np.arange(1, days + 1)
pooled = (a + b) / (2 * n)
z = (b - a) / n / np.sqrt(pooled * (1 - pooled) * 2 / n)
print(f"one look on the last day:  {np.mean(abs(z[:, -1]) > 1.96):.0%} of the tests find a difference")
print(f"a look on each of 14 days: {np.mean((abs(z) > 1.96).any(axis=1)):.0%} of the tests find one on some day")
EOF
```

```text
one look on the last day:  5% of the tests find a difference
a look on each of 14 days: 22% of the tests find one on some day
```

There is nothing to find, and still more than one test in five shows a "win" on some day. Every look is another chance for luck.

Check yourself: what can an A/B test find that a golden set cannot? (The golden set holds the questions that you thought of. Live traffic holds the
ones that traders really ask, and it shows what they do next.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A product manager wants the share of thumbs-down as Ledgerline's main number for quality. What is the strongest objection?
:::
- [ ] Thumbs cost too much, because every tap has to be stored together with its conversation and its trace
- [x] Most failures get no thumbs-down, and some correct answers do
- [ ] Traders tap at random, so a thumbs-down says nothing about the answer above it
:::explain
Here only 17% of the failures had a thumbs-down, and 5 of the 18 downs were on correct answers. But the taps are not random: 72% of the downs were real failures.
So read them, and do not use their number as a score.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the hash that assigns a conversation include the name of the experiment?
:::
- [ ] So that both arms get exactly the same number of conversations
- [ ] So that a trader cannot work out from the id which version will answer
- [x] So that every experiment gets a split of its own
:::explain
Without the name, the same conversations would always land together, in every experiment. The effect of an earlier test on one half would look like the effect
of the new one. The sizes are only about equal: 151 and 149 here.
:::
:::

:::step{type=deep-dive title="Go deeper: experiments in practice"}
- **What to assign.** When a version can change how a trader behaves in the next conversation, assign traders, not conversations. Then analyse
  by trader too, as with the clusters in chapter 14.
- **Watch more than one number.** Compare cost, waiting time and refusals in both arms as well. A version that is a little better and costs twice as
  much may not be worth it. These are often called guardrail metrics.
- **When you must look every day**, use a method that is made for it (sequential tests) instead of the z-test of this chapter.
- **Sources:** Fisher, *The Design of Experiments* (1935); Kohavi, Tang and Xu, *Trustworthy Online Controlled
  Experiments* (2020); Fabijan et al., "Diagnosing Sample Ratio Mismatch in Online Controlled Experiments" (KDD 2019).
:::

:::step{type=recap}
You can now:

- measure feedback as a detector, with precision and recall, and say why its number is not a score;
- split traffic with a salted hash, and check the split before you read the results;
- estimate the difference of an A/B test with an interval and a p-value, and say what they do not promise;
- choose between a paired comparison offline and an experiment on live traffic.

Next, chapter 24: attacks. You test Ledgerline against hidden instructions, with canaries and an attack success rate.
:::

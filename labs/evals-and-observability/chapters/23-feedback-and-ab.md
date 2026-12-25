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
split the week between v1 and v2 by a hash, check the split, and estimate the difference with an interval.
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

:::step{type=concept title="A split that you can trust" file="23-feedback-and-ab/ab.py" line="15-23"}
Half of the conversations go to v1 and half to v2. The two halves of such a test are called its **arms**, here A and B. Which conversation
lands in which arm?

Fisher drew lots. You have something better, the hash of chapter 21. Its numbers look random too, but the same conversation always gets the
same number, so the same version answers all its messages. An even number is arm A, an odd one arm B.

What is hashed is not the id alone. It is the name of the experiment (`EXPERIMENT`, line 15), a colon, and then the id. Here is one
conversation in two experiments:

| Text | First 8 hex digits of its sha256 | As a number | Arm |
|---|---|---|---|
| `prompt-v2-fixed:c003` | `43476f7c` | 1128755068 | A |
| `next-test:c003` | `db65187f` | 3680835711 | B |

This extra text is the **salt**. It gives every experiment a split of its own. Without it, every experiment would cut the traffic in the
same way, and the effects of one would show up in the next.

Check yourself: v1 answers in the mornings and v2 in the afternoons. What is wrong with this split? (Mornings may bring other questions than
afternoons. Then you compare the questions, not the versions.)
:::

:::step{type=concept title="Did you get the split that you asked for?" file="23-feedback-and-ab/ab.py" line="26-29"}
You asked for half and half, and 100 conversations arrive as 60 and 40. Is that luck, or do conversations get lost? Perhaps one arm crashes and
its logs are gone, or a cache serves one arm more often. Then the pass rates are wrong too. So look at the split **before** you read anything
else.

You expected 50 and 50. Each arm is 10 away from that. Square the distance and divide it by the expected number, because 10 matter less among
thousands: 10² / 50 = 2. Both arms together make 4, and a perfect split makes 0.

Is 4 a lot? Ask as in chapter 14: how often would a fair split be at least this uneven? scipy gives you this p-value. Here it is for 60 to 40, and
for two splits of 6,000 conversations:

```bash run
python3 - <<'EOF'
from scipy import stats
for arms in ([60, 40], [3200, 2800], [3050, 2950]):
    test = stats.chisquare(arms)
    print(arms, "chi-square", round(test.statistic, 2), "p", float(f"{test.pvalue:.3g}"))
EOF
```

```text
[60, 40] chi-square 4.0 p 0.0455
[3200, 2800] chi-square 26.67 p 2.42e-07
[3050, 2950] chi-square 1.67 p 0.197
```

1. 60 to 40: one fair split in 22 is this uneven. That can be luck.
2. 3,200 to 2,800: a fair split does this about twice in ten million times. This is not luck. Stop, find the cause, do not read the results.
3. 3,050 to 2,950: one fair split in five. Go on.

This is the **chi-square test**, and a split that fails it has a **sample ratio mismatch** (SRM).

(`float(f"{x:.3g}")` keeps 3 significant digits of a number. `round(x, 3)` would make 0.0 of the second p-value.)

Check yourself: arm B has 3,200 conversations and arm A 2,800, and B has the better pass rate. What do you do? (Nothing with the pass rate yet. Find
out where the conversations of A went. If A lost those in which it crashed, its pass rate is wrong too.)
:::

:::step{type=concept title="How much better is B?" file="23-feedback-and-ab/ab.py" line="26-29"}
The split is fair, so now you may read the results. Say that arm A passes 60 of 100 conversations and arm B 75 of 100. How much better is B, and how
far can this number move?

You cannot compare pairs here, because no conversation has seen both versions. Each arm brings luck of its own, and you know how much:
p(1 - p) / n, chapter 14's standard error before the root is taken. Add up both arms, and take the root at the end:

| Step | With these numbers |
|---|---|
| The difference | 0.75 - 0.60 = 0.15 |
| What arm A adds, with its own rate | 0.60 x 0.40 / 100 = 0.0024 |
| What arm B adds, with its own rate | 0.75 x 0.25 / 100 = 0.001875 |
| The standard error | √(0.0024 + 0.001875) = 0.0654 |
| The 95% interval | 0.15 ± 1.96 x 0.0654, so 0.022 to 0.278 |

B is better, by something between 2 and 28 points.

Check yourself: the interval of a difference goes from -0.02 to 0.10. Is B better? (Perhaps. The data also fit "no difference" and "a little worse". You
need more conversations to know.)
:::

:::step{type=concept title="Would two equal versions do this?" file="23-feedback-and-ab/ab.py" line="26-29"}
Suppose that A and B were equally good. How often would luck alone put 15 points between them?

Two equal versions share one rate. So the arms no longer keep their own: the best guess for the common rate comes from all 200 conversations. With it,
count how many standard errors the difference is away from 0:

| Step | With these numbers |
|---|---|
| The rate of both arms together | 135 of 200 = 0.675 |
| The standard error, with this one rate in both arms | √(0.675 x 0.325 / 100 + 0.675 x 0.325 / 100) = 0.0662 |
| z, the difference in standard errors | 0.15 / 0.0662 = 2.26 |
| The two-sided p-value of z | 0.024 |

The last row needs a word. With equal versions z moves around 0 from test to test, in the bell curve of chapter 14. scipy knows how much of this curve
lies above any point:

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

Why both ends? You did not know before which arm would win. A z of -2.26, with A as the winner, would have surprised you just as much. So both ends
count, and the p-value is twice the area of one. That is what **two-sided** means, and all of this together is called a **z-test**.

Two equal versions would do this in about 24 of 1,000 tests. That is rare, so B is probably better.

Check yourself: z is -3. Which arm is better, and can it be luck? (Arm A, and hardly: p is 0.0027. `stats.norm.sf` gives what lies **above** a point,
so ask it about 3, not about -3.)
:::

:::step{type=task task=ab_split title="Your turn: a split, checked and measured" file="23-feedback-and-ab/ab.py" line="21-29"}
Both versions really answered all 300 conversations of the week, so every result here is real. Only the split is simulated. `OUTCOME["A"]` holds
for every id whether v1 passed all code checks, and `OUTCOME["B"]` the same for the repaired v2.

In `ab.py`, write two functions.

`arm(conversation_id)` returns `"A"` or `"B"`. Hash `EXPERIMENT`, a colon and the id as one text, and read the first 8 hex digits of its sha256 as a
number. An even number is arm A, an odd one arm B. So `arm("c003")` has to be `"A"`, as in the table.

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
You now know two ways to compare versions. Which one do you take when?

In chapter 14 both versions answered the **same** conversations, and you compared them pair by pair. For the two versions of this chapter
that gives 12.3 points, plus or minus 3.7. The A/B test on the same week gives plus or minus 7.8, because each conversation saw only one version. To get
an interval as narrow as the paired one, an A/B test needs about 1,300 conversations instead of 300.

So use each one for what it does best:

- **Offline, in pairs** (chapters 14 and 20): is it correct on known cases? Before anybody sees the change.
- **A/B on live traffic**: what only real traders can show. Do they need fewer questions, finish an invoice sooner, tap thumbs-down
  less often, come back next week?

Check yourself: what can an A/B test find that a golden set cannot? (The golden set holds the questions that you thought of. Live traffic holds the
ones that traders really ask, and it shows what they do next.)
:::

:::step{type=concept title="Do not stop on a lucky day"}
Your A/B test is planned for two weeks, and you look at it every evening. On the fifth day p is below 0.05. May you stop? This plays 10,000 tests of
two versions that are equally good:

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
# p is below 0.05 when z is beyond 1.96 or -1.96
print(f"one look on the last day:  {np.mean(abs(z[:, -1]) > 1.96):.0%} of the tests find a difference")
print(f"a look on each of 14 days: {np.mean((abs(z) > 1.96).any(axis=1)):.0%} of the tests find one on some day")
EOF
```

```text
one look on the last day:  5% of the tests find a difference
a look on each of 14 days: 22% of the tests find one on some day
```

There is nothing to find, and still more than one test in five shows a "win" on some day. Every look is another chance for luck. This mistake is called
**peeking**. So decide the measure and the number of conversations **before** you start, and read p once, at the end.

Check yourself: after two weeks p is 0.07. May you go on until it falls below 0.05? (No. That is another look every day, and another chance for luck.)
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
- choose between a paired comparison offline and an experiment on live traffic, and end the experiment on the planned day.

Next, chapter 24: attacks. You test Ledgerline against hidden instructions, with canaries and an attack success rate.
:::

:::step{type=story title="A thousand answers and two different numbers"}
Ledgerline answered a thousand rate and rule questions in production this week, and nobody has time to label a thousand
answers. The team ran both judges over all of them. The first judge (no reference) passed 53.9% of them; the reference judge
passed 76.3%. Same answers, two numbers 22 points apart, and the product manager wants one number for the weekly report.

Chapter 12 measured each judge's errors on labelled answers. This chapter uses those measurements: if you know how often a
judge passes bad answers and fails good ones, you can work backwards from its raw pass rate to an estimate of the real one,
and put an interval around it that says how much to trust it. You will see that the correction works for one judge, and
tells you honestly that the other one is useless.

(These thousand answers were made for this lab, so the truth is known. It lies in a file that you open at the end of the
chapter, to see how well the methods did.)

:::mission
Correct each judge's raw pass rate on production for its known TPR and TNR, and match the judgy library. Then put a
bootstrap interval around each corrected rate, and see what a weak judge's interval looks like.
:::
:::

:::step{type=concept title="Working backwards from a judge's errors" file="13-correcting-the-pass-rate/correct.py" line="1-24"}
Call the true pass rate θ (the Greek letter theta). A judge with true positive rate TPR and true negative rate TNR (pass as the
positive class, as in chapter 12) passes:

- the good answers it recognises: θ x TPR;
- plus the bad answers it misses: (1 - θ) x (1 - TNR).

So the observed pass rate is `p = θ x TPR + (1 - θ) x (1 - TNR)`. Solve this for θ:

```text
θ = (p + TNR - 1) / (TPR + TNR - 1)
```

This is the **Rogan-Gladen** estimator. Two epidemiologists published it in 1978 for a problem with the same shape: a screening
test for a disease has known error rates, and the share of people who test positive is not the share who are ill. Noise can push
the result below 0 or above 1; then take 0 or 1.

Look at the denominator. `TPR + TNR - 1` says how much better than a coin the judge is: 0 for a coin (TPR 0.5, TNR 0.5), 1 for
a perfect judge. When it is close to 0, you divide by almost nothing, and every small error in p, TPR or TNR is magnified.
When it is 0 or below, the judge carries no information and no correction exists.

The two judges of this chapter are recorded, with gpt-4o-mini, in December 2026: `first` is the team's first judge, `reference` is ours
from chapter 11. `load(name)` (already written) gives you three lists of 1 (pass) and 0 (anything else): the expert's labels of the 90 **test**
answers, the judge's verdicts on the same 90, and its verdicts on the 1,000 production answers.

Check yourself: a judge with TPR 0.9 and TNR 0.8 passes 70% of production answers. What is the corrected rate? (θ = (0.7 +
0.8 - 1) / (0.9 + 0.8 - 1) = 0.5 / 0.7 = 0.714.)
:::

:::step{type=example title="Worked example: correcting by hand"}
Only to read. A judge measured on labelled answers: it passed 45 of 50 good answers (TPR 0.9) and failed 40 of 50 bad ones
(TNR 0.8). On 2,000 production answers it says pass 1,500 times:

1. Observed: p = 1,500 / 2,000 = 0.75.
2. Corrected: (0.75 + 0.8 - 1) / (0.9 + 0.8 - 1) = 0.55 / 0.7 = 0.786.
3. The judge under-reports here. With most answers good, the good answers it fails (78.6% x 0.1, about 7.9% of all) outnumber
   the bad ones it passes (21.4% x 0.2, about 4.3%), so it says pass less often than the truth. With fewer good answers
   the balance, and the direction of the correction, can flip.
:::

:::step{type=task task=rogan_gladen title="Your turn: the corrected rate" file="13-correcting-the-pass-rate/correct.py" line="27-36"}
In `correct.py`, finish two functions:

| Function | What it returns |
|---|---|
| `corrected(observed, tpr, tnr)` | the Rogan-Gladen estimate, never below 0 and never above 1. For a judge with TPR + TNR of 1 or less it raises a `ValueError`: there is nothing to correct with |
| `estimate(labels, preds, unlabeled)` | a dict with `observed` (the share of production answers that the judge passed), `tpr` and `tnr` (from the labelled answers) and `corrected`. Each is rounded to 3 places, but only at the end: calculate with the exact numbers |

The two examples above are your first test: `corrected(0.7, 0.9, 0.8)` and `corrected(0.75, 0.9, 0.8)`.

```bash run
cd /workspace/13-correcting-the-pass-rate && python correct.py
```

Captured in this lab with these two functions finished. The intervals are the next task:

```text
{
 "first": {
  "observed": 0.539,
  "tpr": 0.622,
  "tnr": 0.511,
  "corrected": 0.376,
  "interval": []
 },
 "reference": {
  "observed": 0.763,
  "tpr": 1.0,
  "tnr": 0.956,
  "corrected": 0.752,
  "interval": []
 }
}
```

The two judges read the same thousand answers. Corrected, they are even further apart than before: 37.6% and 75.2%. At least one of them
must be badly wrong. The denominators give a hint: 0.956 for the reference judge, 0.133 for the first. The first judge is barely better
than a coin, and dividing by 0.133 makes every error in its measured rates more than seven times as large. Press **Check**: it compares
your numbers with those of `judgy`, the library that Hamel Husain and Shreya Shankar's course uses for exactly this.
:::

:::step{type=concept title="How sure are we? The bootstrap" file="13-correcting-the-pass-rate/correct.py" line="39-44"}
The corrected rate inherits uncertainty from the judge's TPR and TNR, which were measured on only 90 labelled answers (45
good, 45 bad). A different 90 would have given slightly different rates, and a different correction. How different?

The **bootstrap** answers this without any formula. Bradley Efron introduced it in 1979. Take the sample you have as the whole
world, and draw a new sample of the same size from it **with replacement**: some rows come twice, some not at all. Work out your number
on the new sample. Do this thousands of times. The middle 95% of the results is the interval.

Here it is on another question: how many words has a typical Ledgerline reply? There is no simple formula for the interval of a
median, but the bootstrap does not need one. The sample is the first 40 conversations of the week:

```bash run
cd /workspace/13-correcting-the-pass-rate && python - <<'EOF'
import json
import numpy as np
rows = [json.loads(line) for line in open("/opt/ledgerline/datasets/v1.jsonl")]
words = np.array([len(row["replies"][0].split()) for row in rows[:40]])
rng = np.random.default_rng(7)
medians = []
for _ in range(10000):
    pick = rng.integers(0, len(words), len(words))
    medians.append(np.median(words[pick]))
print("the sample:", np.median(words), "95% interval:", np.percentile(medians, [2.5, 97.5]))
print("all 300:", np.median([len(row["replies"][0].split()) for row in rows]))
EOF
```

```text
the sample: 29.0 95% interval: [17.5 39. ]
all 300: 27.0
```

1. `rng.integers(0, 40, 40)` draws 40 row numbers, with repeats, and `words[pick]` is the new sample. A generator with a fixed seed
   makes the same draws in every run.
2. `np.percentile(..., [2.5, 97.5])` cuts off the lowest and the highest 2.5% of the results. What is left is the middle 95%.
3. Forty replies pin the median down only to somewhere between 17 and 39 words. The truth for the week, 27, is inside.

For the judge there is one more thing to mind. A sample may hold no good or no bad answer, and then TPR or TNR does not exist. Or
it has TPR + TNR of 1 or less, and then no correction exists. Such samples are left out.

Check yourself: the judge read all 1,000 production answers. Why do we resample only the 90 labelled ones? (The question is about these
1,000 answers, and the judge read every one of them, so there is no luck in *which* answers it saw. The luck is in its measured error
rates.)
:::

:::step{type=task task=bootstrap_interval title="Your turn: the interval" file="13-correcting-the-pass-rate/correct.py" line="39-44"}
In `correct.py`, finish `interval(labels, preds, unlabeled, iterations=20000, seed=13)`. It returns a list with the two ends of the
corrected rate's 95% interval, rounded to 3 places. In each of the `iterations` rounds:

- draw a new sample of the labelled answers. A label and its verdict belong together;
- measure TPR and TNR on it, and leave the sample out if it cannot be corrected;
- correct the **same** observed production rate with these two numbers.

Make your generator from the `seed` that the function gets. Then everybody who runs it gets your numbers.

```bash run
cd /workspace/13-correcting-the-pass-rate && python correct.py
```

Captured in this lab with the finished code:

```text
{
 "first": {
  "observed": 0.539,
  "tpr": 0.622,
  "tnr": 0.511,
  "corrected": 0.376,
  "interval": [
   0.0,
   1.0
  ]
 },
 "reference": {
  "observed": 0.763,
  "tpr": 1.0,
  "tnr": 0.956,
  "corrected": 0.752,
  "interval": [
   0.732,
   0.763
  ]
 }
}
```

The first judge's interval goes from 0% to 100%. That is an honest statement: this judge knows nothing. The reference judge's goes from
73.2% to 76.3%. Report a corrected rate without its interval, and nobody can tell these two apart.

**Now open the envelope.** `production_labels.json` holds the truth about the thousand answers. This prints it, with the error rates that the
two judges really had on them:

```bash run
cd /workspace/13-correcting-the-pass-rate && python - <<'EOF'
import json
from correct import J, JUDGES
truth = {i: x["expert"] for i, x in json.load(open(J + "production_labels.json")).items()}
good = [i for i in truth if truth[i] == "pass"]
bad = [i for i in truth if truth[i] == "fail"]
print("really correct:", len(good), "of", len(truth))
for name, (_, production) in JUDGES.items():
    says = {v["id"]: v["verdict"] for v in map(json.loads, open(J + production))}
    print(name, "TPR", round(sum(says[i] == "pass" for i in good) / len(good), 3), "TNR", round(sum(says[i] != "pass" for i in bad) / len(bad), 3))
EOF
```

```text
really correct: 750 of 1000
first TPR 0.621 TNR 0.708
reference TPR 0.983 TNR 0.896
```

The truth is 75%. The reference judge's corrected 75.2% is almost exactly right. The first judge's 37.6% is worse than its raw number, and you
can see why: the 45 bad test answers put its TNR at 0.511, but on production it was 0.708. For a judge this weak, an error of that size
decides the result.

And the reference judge? It was measured at TPR 1.0 and TNR 0.956, and on production it had 0.983 and 0.896. Both were a little too
high, and the two errors nearly cancelled. That was partly luck, and it is the reason to report the interval and not only the number.
Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A judge has TPR 0.55 and TNR 0.50. What does the correction give you?
:::
- [ ] A better estimate than the raw rate, because every known error is now taken out
- [ ] The raw rate again, because the judge's two kinds of errors cancel each other
- [x] Next to nothing: the denominator is 0.05, so the interval covers almost everything
:::explain
TPR + TNR - 1 is 0.05, so every small error is multiplied by 20. A judge barely better than a coin cannot be rescued by arithmetic. Improve
the judge (chapter 12), or label the answers yourself.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your corrected rate is 75%, with an interval from 73% to 76%. A colleague labels 90 more test answers for the judge. What do you expect of
the interval?
:::
- [x] It gets narrower, because TPR and TNR are now measured on twice as many answers
- [ ] It stays the same, because the thousand production answers and the judge's verdicts on them are the same
- [ ] It gets wider, because more answers bring more disagreements between the judge and the expert
:::explain
All the uncertainty in this interval comes from the labelled answers. With more of them, TPR and TNR are known better, and so is the
corrected rate.
:::
:::

:::step{type=deep-dive title="Go deeper: corrected rates in practice"}
- **Where TPR and TNR come from.** Use the test split's numbers, measured on the frozen judge. Measured on the answers that you
  tuned the prompt on, they are too good, and the correction inherits that.
- **What the bootstrap cannot see.** The reference judge passed all 45 good test answers, so every new sample gives TPR 1.0 too, and the
  interval ends exactly at the raw 76.3%. The bootstrap can only draw what was observed: a mistake that did not show in 45 answers does
  not exist for it. When a measured rate is exactly 0 or 1, the interval is too narrow on that side.
- **These answers, or all answers?** The interval is about these 1,000 answers. If they are a sample of a bigger week, the sample adds
  its own luck: about 2.6 points up or down for 1,000 answers at 76%. Taking both together, the reference judge's interval grows to 71.7% to
  78.2%.
- **With the library.** `judgy.estimate_success_rate(labels, preds, unlabeled)` returns the corrected rate and the two ends of its
  interval. For the reference judge it gave us 0.752, 0.732 and 0.763.
- **Drift.** A judge's error rates hold for answers like those it was measured on. A new prompt or model changes the answers,
  and possibly the judge's errors. Measure again on fresh labels after big changes.
- **Report both.** Teams often report the raw judge rate (for the trend) and the corrected rate with its interval (for decisions).
- **Sources:** Rogan and Gladen, "Estimating prevalence from the results of a screening test", American Journal of
  Epidemiology (1978); Efron, "Bootstrap methods: another look at the jackknife" (1979); the judgy library (MIT licence).
:::

:::step{type=recap}
You can now:

- explain how a judge's TPR and TNR distort its raw pass rate;
- correct a pass rate with the Rogan-Gladen estimator, and say when no correction exists;
- put a bootstrap interval around any number, and read what a wide one means;
- say what such an interval covers, and what it leaves out;
- match a library (`judgy`) with your own code, so you know what it does.

Next, chapter 14: error bars on any pass rate, and a fair way to compare two versions.
:::

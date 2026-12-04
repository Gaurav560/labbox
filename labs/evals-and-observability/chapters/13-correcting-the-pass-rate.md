:::step{type=story title="A thousand answers and two different numbers"}
Ledgerline answered a thousand rate and rule questions in production this week, and nobody has time to label a thousand
answers. The team ran both judges over all of them. The first judge (no reference) passed 53.9% of them; the reference judge
passed 76.3%. Same answers, two numbers 22 points apart, and the product manager wants one number for the weekly report.

Chapter 12 measured each judge's errors on labelled answers. This chapter uses those measurements: if you know how often a
judge passes bad answers and fails good ones, you can work backwards from its raw pass rate to an estimate of the real one,
and put an interval around it that says how much to trust it. You will see that the correction works for one judge, and
tells you honestly that the other one is useless.

(The author built these thousand answers and knows the truth: exactly 75% are correct. You will not see that in any file;
it is here so you can judge the methods.)

:::mission
Correct each judge's raw pass rate on production for its known TPR and TNR, and match the judgy library; then put a
bootstrap interval around each corrected rate, and see what a weak judge's interval looks like.
:::
:::

:::step{type=concept title="Working backwards from a judge's errors" file="13-correcting-the-pass-rate/correct.py" line="1-25"}
Say the true pass rate is θ (theta). A judge with true positive rate TPR and true negative rate TNR (pass as the positive
class, as in chapter 12) passes:

- the good answers it recognises: θ x TPR;
- plus the bad answers it misses: (1 - θ) x (1 - TNR).

So the observed pass rate is `p = θ x TPR + (1 - θ) x (1 - TNR)`. Solve for θ:

```text
θ = (p + TNR - 1) / (TPR + TNR - 1)
```

This is the **Rogan-Gladen** estimator. Epidemiologists published it in 1978 for a problem with the same shape: a screening
test for a disease has a known sensitivity and specificity, and the share of people who test positive is not the share who
are ill. Clip the result to 0..1, because noise can push it outside.

Look at the denominator. `TPR + TNR - 1` is how much better than a coin the judge is: 0 for a coin (TPR 0.5, TNR 0.5), 1 for
a perfect judge. When it is close to 0, you divide by almost nothing, and every small error in p, TPR or TNR is magnified.
When it is 0 or below, the judge carries no information and no correction exists.

`load(name)` (written) gives you, for each judge, the human labels and its verdicts on the 90 labelled **test** answers, and
its verdicts on the 1,000 production answers, all as 1 for pass and 0 for anything else.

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

:::step{type=task task=rogan_gladen title="Your turn: the corrected rate" file="13-correcting-the-pass-rate/correct.py" line="27-37"}
In `correct.py`:

1. `corrected(observed, tpr, tnr)`: the Rogan-Gladen estimate, clipped to 0..1; raise `ValueError` when `tpr + tnr <= 1`.
2. `estimate(labels, preds, unlabeled)`: TPR and TNR from the labelled test answers (pass = 1), the observed pass rate on
   production, and the corrected rate: `{"observed", "tpr", "tnr", "corrected"}`, each rounded to 3 places.

The check compares your corrected rates with `judgy`, the library Hamel Husain and Shreya Shankar's course uses for exactly
this (`judgy.estimate_success_rate(test_labels, test_preds, unlabeled_preds)`).

```bash run
cd /workspace/13-correcting-the-pass-rate && python correct.py
```

Captured in this lab with the finished code (the intervals belong to the next task):

```text
"first":     "observed": 0.539, "tpr": 0.622, "tnr": 0.511, "corrected": 0.376
"reference": "observed": 0.763, "tpr": 1.0,   "tnr": 0.956, "corrected": 0.752
```

The reference judge: observed 76.3%, corrected 75.2%, and the truth is 75%. The first judge: observed 53.9%, corrected
37.6%: the correction made it worse. Its TPR + TNR is 1.133, barely better than a coin, and a 0.133 denominator turns small
errors in its measured rates into a big error in the estimate. Press **Check**.
:::

:::step{type=concept title="How sure are we? Bootstrap the judge's measurement" file="13-correcting-the-pass-rate/correct.py" line="39-44"}
The corrected rate inherits uncertainty from the judge's TPR and TNR, which were measured on only 90 labelled answers (45
good, 45 bad). A different 90 would have given slightly different rates, and a different correction.

The **bootstrap** estimates that uncertainty without any formula: pretend the 90 labelled answers are the whole world,
draw 90 from them **with replacement** (some appear twice, some not at all), recompute TPR, TNR and the correction, and
repeat 20,000 times. The middle 95% of those corrected rates is the interval. Bradley Efron introduced the bootstrap in
1979; it is how `judgy` computes its interval too.

Two details: skip resamples that contain no good or no bad answer (TPR or TNR is undefined), and resamples where TPR + TNR
<= 1 (no correction exists). Use a seeded generator (`np.random.default_rng(13)`), so the interval is the same every run.

Check yourself: why resample the labelled answers and not the 1,000 production verdicts? (The production rate's own sampling
error is small with 1,000 answers; the big uncertainty is in TPR and TNR, measured on 90.)
:::

:::step{type=task task=bootstrap_interval title="Your turn: the interval" file="13-correcting-the-pass-rate/correct.py" line="39-44"}
In `correct.py`, finish `interval(labels, preds, unlabeled, iterations=20000, seed=13)`: with
`rng = np.random.default_rng(seed)`, draw `rng.integers(0, n, n)` indices each time, recompute TPR and TNR on that sample,
skip samples with no pass, no fail, or TPR + TNR <= 1, correct the same observed rate, and return the 2.5th and 97.5th
percentiles (`np.percentile`), rounded to 3 places.

```bash run
cd /workspace/13-correcting-the-pass-rate && python correct.py
```

Captured in this lab with the finished code:

```text
"first":     "corrected": 0.376, "interval": [0.0, 1.0]
"reference": "corrected": 0.752, "interval": [0.732, 0.763]
```

The first judge's 95% interval is 0% to 100%: an honest statement that it knows nothing. The reference judge's is 73.2% to
76.3%, and the truth, 75%, is inside it. Report a corrected rate without its interval, and nobody can tell these two apart.
Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A judge has TPR 0.55 and TNR 0.50. What does the correction give you?
:::
- [ ] A better estimate than the raw rate
- [x] Nothing: TPR + TNR = 1.05, so the denominator is tiny and the interval spans almost everything
- [ ] The raw rate, unchanged
:::explain
A judge barely better than a coin cannot be rescued by arithmetic. Improve the judge (chapter 12) or label more answers.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your judge's correction is 75% with an interval of 73% to 76%. A colleague labels 90 more test answers. What happens to the
interval?
:::
- [ ] Nothing: the production sample is the same
- [x] It narrows: TPR and TNR are measured more precisely
- [ ] It widens: more data, more noise
:::explain
Most of the uncertainty comes from the labelled set. More labels make TPR and TNR more precise, and the correction with them.
:::
:::

:::step{type=deep-dive title="Go deeper: corrected rates in practice"}
- **Where TPR and TNR come from.** Use the test split's numbers, measured on the frozen judge. Measuring them on the same
  answers you tuned the prompt on makes the correction look better than it is.
- **Drift.** A judge's error rates hold for answers like those it was measured on. A new prompt or model changes the answers,
  and possibly the judge's errors; re-measure on fresh labels after big changes.
- **Report both.** Teams often report the raw judge rate (for trend) and the corrected rate with its interval (for decisions).
- **Sources:** Rogan and Gladen, "Estimating prevalence from the results of a screening test", American Journal of
  Epidemiology (1978); Efron, "Bootstrap methods: another look at the jackknife" (1979); the judgy library (MIT licence).
:::

:::step{type=recap}
You can now:

- explain how a judge's TPR and TNR distort its raw pass rate;
- correct a pass rate with the Rogan-Gladen estimator, and say when no correction exists;
- put a bootstrap interval around the corrected rate, and read what a wide one means;
- match a library (`judgy`) with your own code, so you know what it does.

Next, chapter 14: error bars on any pass rate, and a fair way to compare two versions.
:::

:::step{type=story title="Who checks the checker?"}
Next month the team will run a judge over thousands of Ledgerline's answers and report "92% of answers agree with the
handbook". That number is only as good as the judge. If the judge passes a third of the wrong answers, 92% might really be
70%.

So before a judge's verdicts count for anything, it is measured, like a new hire's work: against the expert's labels, on
answers it has never seen, with numbers that say how it errs, not just how often. Shreya Shankar's 2024 paper on this has
the right title: "Who Validates the Validators?".

You will measure two judges in this chapter. First the team's first judge, the one that asked "Is the answer correct? Use
your own knowledge of GST", from its recorded verdicts. Then yours from chapter 11, frozen, on the test split, once.

:::mission
Measure the team's first judge on the train and dev splits: its TPR, TNR and kappa, with pass as the positive class; then
freeze your own judge by its hash and run it once on 30 test answers with the real model.
:::
:::

:::step{type=history title="Testing the scale"}
A grocer's scale is an instrument that decides what customers pay, so cities sent inspectors with standard weights to test
it: put a known 50 kilograms on, read what the scale says. A scale that reads 48 is not thrown away; it is corrected, or its
readings are adjusted, because now its error is known.

:::photo{src="/lesson-images/evals-and-observability/testing-a-scale-1916.webp" alt="A man in a coat and hat checking a large platform scale through a window, beside a hand cart stacked with rectangular test weights" credit="Seattle Municipal Archives" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Seattle_Weights_and_Measures_inspector_testing_scale,_1916.jpg"}
A Seattle Weights and Measures inspector testing a heavy scale with a cart of standard weights, November 1916. The instrument is trusted only after it has been measured against known answers.
:::

A judge is an instrument too. The labelled judge set is its standard weights; the test is to compare what it says with
what you know.
:::

:::step{type=concept title="Two error rates, not one accuracy" file="12-judging-the-judge/metrics.py" line="1-18"}
A judge makes two different mistakes, and they cost different things:

| | The expert says pass | The expert says fail |
|---|---|---|
| **judge says pass** | right | **missed failure**: a wrong answer counted as good |
| **judge says fail** | **false alarm**: a good answer counted as bad | right |

So report two numbers. With **pass as the positive class** (the choice `judgy`, the library of chapter 13, makes; some
guides choose fail, so always say which):

- **TPR** (true positive rate): of the answers people passed, the share the judge passed.
- **TNR** (true negative rate): of the answers people failed, the share the judge failed.

A single accuracy hides which mistake the judge makes: 90% accuracy on a set where 90% of answers pass is reached by a judge
that passes everything and catches no failure at all. Kappa (chapter 7) completes the picture as a single chance-corrected
number.

A verdict that is neither pass nor fail ("unknown", "unparsed") counts against the judge both ways here: it did not
recognise a good answer as good, nor a bad one as bad.

Check yourself: a judge has TPR 0.99 and TNR 0.40. What will its pass rate on production answers look like? (Too high: it
passes nearly every good answer and also most bad ones. The product will look better than it is.)
:::

:::step{type=task task=judge_metrics title="Your turn: the first judge, measured" file="12-judging-the-judge/metrics.py" line="12-18"}
In `metrics.py`, finish `judge_metrics(verdicts, ids)`: for the answers in `ids`, the human label is `ITEMS[id]["human"]`.

1. TPR: judge pass among human pass. TNR: judge fail among human fail.
2. Kappa between the human label and the judge's, as pass or not pass (chapter 7's formula).
3. Return `{"n", "tpr", "tnr", "kappa", "unknown"}`, the three rates rounded to 3 places, `unknown` counting verdicts that
   are neither pass nor fail.

`main()` (written) applies it to the team's first judge, from its recorded verdicts, on train and dev.

```bash run
cd /workspace/12-judging-the-judge && python metrics.py
```

Captured in this lab with the finished code:

```text
{
 "train": {"n": 20, "tpr": 0.4, "tnr": 0.7, "kappa": 0.1, "unknown": 0},
 "dev": {"n": 90, "tpr": 0.622, "tnr": 0.6, "kappa": 0.222, "unknown": 0}
}
```

On 90 dev answers, the first judge passed 62% of the good ones and failed 60% of the bad ones: kappa 0.22, "fair" at best.
Without the reference, it was grading Ledgerline against its own idea of GST, and Ledgerline's rate card is not that. Note
the train numbers: on 20 answers they are noisier still; never judge a judge on train alone. Press **Check**.
:::

:::step{type=concept title="Train, dev, test, and freezing" file="12-judging-the-judge/test_run.py" line="1-17"}
Building a judge is building a model, with a prompt instead of weights, and it overfits the same way: tweak the prompt until
it gets every dev answer right, and you have taught it those 90 answers, not the criterion. Hence three splits, used three
ways:

| Split | Share | Use |
|---|---|---|
| train | about 10 to 20% | read freely; source of few-shot examples |
| dev | about 40 to 45% | measure after each prompt change; improve until good enough |
| test | about 40 to 45% | run **once**, on the frozen prompt; the number you report |

**Freezing** means fixing the judge's exact text before the test run, and recording a hash of it with the result, as you did
for the golden set. Change one word afterwards, and the test result belongs to a judge that no longer exists. If the
frozen judge is not good enough on test, you go back to dev, and the next test run needs fresh labelled answers.

How many labels? Practitioners suggest 100 to 200 per failure mode, with at least 30 to 50 passes and 30 to 50 fails in each
of dev and test; fewer, and a TPR of 0.9 could easily be 0.8. Ledgerline's judge set has 45 and 45 in each.

Check yourself: your judge scores TNR 0.82 on test. You fix the prompt and run test again: 0.93. Which number do you report?
(Neither honestly describes the new prompt on unseen data: the second run tuned on test. Report 0.82 for the frozen judge,
or measure the new one on fresh labels.)
:::

:::step{type=task task=frozen_test_run title="Your turn: one run on test" file="12-judging-the-judge/test_run.py" line="19-24"}
This task uses the real model: 30 calls, about 21,000 tokens of your daily budget. `judge.py` is your judge as chapter 11
left it.

In `test_run.py`, finish `main()`:

1. `frozen`: the SHA-256 of `judge.SYSTEM`, encoded as UTF-8.
2. Judge each of the 30 `TEST` answers once (`judge.build_messages`, `"lab-chat"`, temperature 0, JSON; `judge.parse` the
   reply); write `verdicts_test.jsonl` with `id`, `verdict` and `critique`.
3. Write `test_metrics.json`: `{"prompt_sha256": frozen, **judge_metrics(verdicts, TEST)}`.

```bash run
cd /workspace/12-judging-the-judge && python test_run.py
```

Captured in this lab with our reference judge (the one shown in chapter 11):

```text
{
 "prompt_sha256": "4bf266793a6b0fa7e0bc425721a8e41fa67ab5ff47cdd48c470780ce96782754",
 "n": 30,
 "tpr": 1.0,
 "tnr": 0.875,
 "kappa": 0.933,
 "unknown": 1
}
```

With the reference in the prompt: every good answer passed, 7 of 8 bad ones failed on these 30, kappa 0.93, against the
first judge's 0.22. The one change that mattered most was giving the judge the facts. Press **Check**: it checks the hash
against your `judge.py` as it is now, the 30 ids, and the arithmetic.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A judge reaches 90% accuracy on a set where 90% of the answers pass. What do you know about it?
:::
- [ ] It is a good judge
- [x] Nothing yet: a judge that passes everything also scores 90%; you need TPR and TNR
- [ ] It catches 90% of failures
:::explain
Accuracy mixes the two errors and rewards agreeing with the majority. TNR says whether it catches failures at all.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why record the prompt's hash with the test result?
:::
- [ ] The gateway needs it
- [x] So the result names the exact judge it measured; any later edit makes it a different judge
- [ ] Hashes make the judge more accurate
:::explain
A test number describes one frozen judge. The hash ties the number to that text, so nobody reuses the number for an edited
prompt.
:::
:::

:::step{type=deep-dive title="Go deeper: validating judges in practice"}
- **Read the disagreements.** Each false alarm and each missed failure has a critique; group them as in chapter 8. They show
  what the instructions leave unclear.
- **Re-validate.** A judge measured in December may drift when the product changes (new answer styles) or the judge model is
  updated. Keep labelling a few answers a week and re-measure.
- **GitHub's practice.** GitHub's Copilot team grades more than a thousand chat questions with a fixed judge model and audits
  that judge's verdicts routinely: a judge is only as good as its last check.
- **Sources:** Shankar et al., "Who Validates the Validators?" (2024); Husain, "Using LLM-as-a-Judge"; GitHub engineering
  blog on Copilot's offline evaluations (January 2025).
:::

:::step{type=recap}
You can now:

- describe a judge's errors with TPR and TNR, name the positive class, and say why accuracy alone misleads;
- compute TPR, TNR and kappa from verdicts and labels;
- keep train, dev and test apart, and freeze a judge by hash before its single test run;
- tell how many labels a judge's numbers need to mean something.

Next, chapter 13: using a measured judge to estimate the real pass rate, corrected for its errors.
:::

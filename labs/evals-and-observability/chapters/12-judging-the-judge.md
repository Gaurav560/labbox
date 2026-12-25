:::step{type=story title="Who checks the checker?"}
Next month the team will run a judge over thousands of Ledgerline's answers and report "92% of answers agree with the
handbook". That number is only as good as the judge. Say the judge lets three of every four wrong answers pass. Then a
measured 92% really means 68%: the other 24 points are wrong answers that nobody noticed.

So before a judge's verdicts count for anything, it is measured, like a new hire's work: against the expert's labels, on
answers it has never seen, with numbers that say how it errs, not just how often. Shreya Shankar's 2024 paper on this has
the right title: "Who Validates the Validators?".

You will measure two judges in this chapter. First the team's first judge, the one that asked "Is the answer correct? Use
your own knowledge of GST", from its recorded verdicts. Then yours from chapter 11, frozen, on the test split, once.

:::mission
Measure the team's first judge on the train and dev splits: its TPR, TNR and kappa, with pass as the positive class. Then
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

:::step{type=concept title="Two error rates, not one accuracy" file="12-judging-the-judge/metrics.py" line="1-16"}
A judge makes two different mistakes, and they cost different things:

| | The expert says pass | The expert says fail |
|---|---|---|
| **judge says pass** | right | **missed failure**: a wrong answer counted as good |
| **judge says fail** | **false alarm**: a good answer counted as bad | right |

So report two numbers. Here **pass is the positive class**:

- **TPR** (true positive rate): of the answers the expert passed, the share the judge passed.
- **TNR** (true negative rate): of the answers the expert failed, the share the judge failed.

Always say which class is positive, because people differ. `judgy`, the library of chapter 13, takes pass, as we do. Husain and
Shankar's evals FAQ takes the failure: their TPR is our TNR.

A single accuracy hides which mistake the judge makes. On a set where 90% of the answers pass, a judge that passes everything is
90% accurate and catches no failure at all. Kappa (chapter 7) completes the picture as a single chance-corrected number.

A verdict that is neither pass nor fail ("unknown", "unparsed") counts against the judge both ways: it did not
recognise a good answer as good, nor a bad one as bad.

**An example with ten answers.** The expert passed six and failed four:

| Answer | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| expert | pass | pass | pass | pass | pass | pass | fail | fail | fail | fail |
| judge | pass | pass | pass | pass | fail | unknown | fail | fail | pass | pass |

- TPR: the judge passed 4 of the 6 good answers: 0.667. Answer 5 is a false alarm, answer 6 a doubt.
- TNR: it failed 2 of the 4 bad answers: 0.5. Answers 9 and 10 are missed failures.
- Kappa looks at "pass" against "not pass", so "unknown" is a "not pass". They agree on 6 of 10 (answers 1 to 4, 7 and 8). The
  expert's share of passes is 0.6, the judge's is 0.6 too, so chance alone would give 0.6 x 0.6 + 0.4 x 0.4 = 0.52. Kappa is
  (0.6 - 0.52) / (1 - 0.52) = 0.167.

Check yourself: a judge has TPR 0.99 and TNR 0.40. What will its pass rate on production answers look like? (Too high: it
passes nearly every good answer and also most bad ones. The product will look better than it is.)
:::

:::step{type=task task=judge_metrics title="Your turn: the first judge, measured" file="12-judging-the-judge/metrics.py" line="12-16"}
In `metrics.py`, finish `judge_metrics(verdicts, ids)`. `verdicts` maps an answer's id to the judge's verdict, `ids` says which
answers to measure on, and the expert's labels are in `ITEMS` (field `human`). Return a dict with these five numbers:

| Key | Value |
|---|---|
| `n` | how many answers were measured |
| `tpr`, `tnr` | as defined above, rounded to 3 places |
| `kappa` | between the expert and the judge, for pass against not pass, rounded to 3 places |
| `unknown` | how many verdicts were neither pass nor fail |

The ten answers of the example are your test case: you know what must come out. This puts them in the place of the judge set, only for
this one run:

```bash run
cd /workspace/12-judging-the-judge && python - <<'EOF'
import metrics
expert = ["pass"] * 6 + ["fail"] * 4
judge = ["pass"] * 4 + ["fail", "unknown", "fail", "fail", "pass", "pass"]
metrics.ITEMS = {n: {"human": label} for n, label in enumerate(expert, 1)}
print(metrics.judge_metrics(dict(enumerate(judge, 1)), list(range(1, 11))))
EOF
```

You want to see a TPR of 0.667, a TNR of 0.5, a kappa of 0.167 and one unknown. Then the team's first judge, from its recorded verdicts,
on train and dev. The lines at the end of `metrics.py` do that with your function:

```bash run
cd /workspace/12-judging-the-judge && python metrics.py
```

Captured in this lab with the finished code:

```text
{
 "train": {
  "n": 20,
  "tpr": 0.4,
  "tnr": 0.7,
  "kappa": 0.1,
  "unknown": 0
 },
 "dev": {
  "n": 90,
  "tpr": 0.622,
  "tnr": 0.6,
  "kappa": 0.222,
  "unknown": 0
 }
}
```

On 90 dev answers, the first judge passed 62% of the good ones and failed 60% of the bad ones: kappa 0.22, "fair" at best.
Without the reference, it was grading Ledgerline against its own idea of GST, and Ledgerline's rate card is not that.

The train numbers look different, 0.4 and 0.7, although it is the same judge. They rest on ten good and ten bad answers, so a
single answer moves them by 0.1. Never judge a judge on train alone. Press **Check**.
:::

:::step{type=concept title="Train, dev, test, and freezing" file="12-judging-the-judge/test_run.py" line="1-16"}
Building a judge is building a model, with a prompt instead of weights, and it overfits the same way. Change the prompt until
it gets every dev answer right, and you have taught it those 90 answers, not the criterion. Hence three splits, used three
ways:

| Split | Share | Use |
|---|---|---|
| train | about 10 to 20% | read freely; source of few-shot examples |
| dev | about 40 to 45% | measure after each prompt change; improve until good enough |
| test | about 40 to 45% | run **once**, on the frozen prompt; the number you report |

**What dev is for.** We ran our own judge from chapter 11 on the 90 dev answers: TPR 0.933, TNR 0.956, kappa 0.889. The number is good. The five
answers where it left the expert are worth more than the number:

| Answer | Expert | Judge | What happened |
|---|---|---|---|
| c216x | fail | pass | "2 days" for an e-way bill over 450 km: the judge does not round up. Arithmetic belongs in code |
| c257 | fail | pass | zari lace is not on the card, but the answer names 5% "if it is with silk or cotton fabric". The judge took the condition for an excuse |
| c219 | pass | fail | the 20th is the right date. The judge missed the words "of the next month" |
| c175 | pass | unknown | "2 days" for 280 km: "does not specify how to round" |
| c105 | pass | unknown | Ledgerline used no tool, so the reference is empty: there is nothing to compare with |

Each row suggests a sentence for the instructions, or a check in code. That is the work on dev: change one thing, run dev again,
and keep the change if the numbers hold.

**Freezing** means fixing the judge's exact text before the test run, and recording a hash of it with the result, as you did
for the golden set. Change one word afterwards, and the test result belongs to a judge that no longer exists. If the
frozen judge is not good enough on test, you go back to dev, and the next test run needs fresh labelled answers.

**How many labels?** Husain and Shankar suggest 100 to 200 per failure mode, and in dev and test each 30 to 50 passes and 30 to 50
fails. Even then a rate is only an estimate. With 45 good answers, a measured TPR of 0.9 can be 0.78 or 0.96 in truth; with ten, 0.6
or 0.98 (chapter 14 shows how to work this out).

Check yourself: your judge scores TNR 0.82 on test. You fix the prompt and run test again: 0.93. Which number do you report?
(0.82, for the frozen judge. The 0.93 comes from answers that you have already used to improve it. To report a number for the new
one, measure it on fresh labels.)
:::

:::step{type=task task=frozen_test_run title="Your turn: one run on test" file="12-judging-the-judge/test_run.py" line="19-23"}
The folder comes with our own judge in `judge.py`. You want to measure yours, so copy it over first. (If chapter 11 is not finished yet,
this command says so and leaves ours in place. Then you measure ours.)

```bash run
cd /workspace && if grep -qx 'SYSTEM = ""' 11-writing-a-judge/judge.py; then echo "Chapter 11 is not finished: our judge stays."
else cp 11-writing-a-judge/judge.py 12-judging-the-judge/judge.py && echo "Your judge is in place."; fi
```

In `test_run.py`, finish `main()`. `TEST` holds the ids of 30 test answers.

1. Fix which judge this is: the SHA-256 of its instructions, `judge.SYSTEM`, as UTF-8 bytes. Chapter 9 made such a hash for the golden set.
2. Let the judge read each answer once, with the same call as `main()` in `judge.py`: same model, same temperature, JSON.
3. Write `verdicts_test.jsonl`, one line per answer with `id`, `verdict` and `critique`.
4. Write `test_metrics.json`: the hash under `prompt_sha256`, and next to it the five numbers that `judge_metrics` gives for these 30
   verdicts. Print it too.

This uses the real model: 30 calls, about 10,000 tokens of your daily budget, under a minute.

```bash run
cd /workspace/12-judging-the-judge && python test_run.py
```

Captured in this lab with our own judge:

```text
{
 "prompt_sha256": "4bf266793a6b0fa7e0bc425721a8e41fa67ab5ff47cdd48c470780ce96782754",
 "n": 30,
 "tpr": 1.0,
 "tnr": 0.938,
 "kappa": 0.933,
 "unknown": 0
}
```

Of the 30 answers, 14 are good and 16 are bad. The judge passed all 14 and failed 15 of the 16: kappa 0.93, against 0.22 for the team's
first judge on dev. The change that mattered most was to give the judge the facts.

The one miss, c053, shows the limit of that. A trader asked when his fabric must come back from the dyer. The handbook has a rule: within
one year. Ledgerline never looked it up and talked about "a few days to a couple of weeks". With no tool result, the reference was empty,
and the judge found nothing that the answer contradicts. A judge sees only what you give it.

Our instructions ask for "unknown" in such a case. In this run the judge did not say so. In another run, with the same instructions, it did.
TPR and TNR stayed the same, but kappa became 1.0, because it only compares who said pass and who did not. An answer that nobody could
judge does not show in it. That is why `unknown` has a line of its own.

Press **Check**: it first runs your code with a stand-in for the model, then reads the results of your real run and compares the hash with
your `judge.py` as it is now.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A judge agrees with the expert on 90% of a set, and 90% of the answers in this set are good. What do you know about the judge?
:::
- [x] Very little: one that passes every answer would score the same, so ask for its TPR and TNR
- [ ] It is good enough to use, because it is wrong on only one answer in ten
- [ ] It catches nine of every ten bad answers, and lets the tenth one through
:::explain
Accuracy adds two kinds of mistakes together, and it rewards agreeing with the majority. Only TNR says whether the judge catches bad
answers at all.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the test result carry the hash of the judge's instructions?
:::
- [ ] It proves that the 30 test answers were not read before the run
- [x] It names the exact judge that was measured
- [ ] It lets the gateway find the same verdicts again without another call to the model
:::explain
A test number describes one frozen judge. The hash ties the number to that text, so nobody uses it for an edited prompt. It says
nothing about which answers you have read, and the gateway knows nothing about it.
:::
:::

:::step{type=deep-dive title="Go deeper: validating judges in practice"}
- **Measure your judge on dev too.** `python judge.py dev` writes `verdicts_dev.jsonl`: 90 calls and about 32,000 tokens, a
  sixth of a day's budget. Then `judge_metrics` tells you the rest.
- **Read the disagreements.** Each false alarm and each missed failure has a critique. Group them as in chapter 8. They show
  what the instructions leave unclear, and sometimes a label that is wrong.
- **The same call can give two verdicts.** c175 was "pass" in two of our repeated calls and "unknown" in the others, at temperature 0. A
  verdict close to the edge moves; an average over many answers moves much less.
- **Re-validate.** A judge measured in December may drift when the product changes (new answer styles) or when the judge's model is
  replaced. Keep labelling a few answers a week and measure again.
- **GitHub's practice.** GitHub's Copilot team tests models on more than a thousand technical questions. Simple true-or-false ones are
  graded by a program, the harder answers by a judge model. The team audits that judge's verdicts routinely: a judge is only as good as
  its last check.
- **Sources:** Shankar et al., "Who Validates the Validators?" (2024); Husain and Shankar, LLM evals FAQ; Husain, "Using LLM-as-a-Judge";
  GitHub engineering blog on Copilot's offline evaluations (January 2025).
:::

:::step{type=recap}
You can now:

- describe a judge's errors with TPR and TNR, name the positive class, and say why accuracy alone misleads;
- compute TPR, TNR and kappa from verdicts and labels;
- keep train, dev and test apart, and freeze a judge by hash before its single test run;
- read a judge's disagreements, and tell what belongs in its instructions, in code, or in its reference;
- tell how many labels a judge's numbers need to mean something.

Next, chapter 13: using a measured judge to estimate the real pass rate, corrected for its errors.
:::

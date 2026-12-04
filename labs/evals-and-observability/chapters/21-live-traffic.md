:::step{type=story title="After the release"}
The gate passed, and prompt v2 with the idempotent invoice tool is live. In its first week Ledgerline answered 1,000 rate
and rule questions. Nobody wrote a golden case for most of them: they are whatever traders asked.

Offline evals answer "is this release good on the cases we chose?". **Online evals** answer "how is it doing on the traffic
it actually gets?". They run after the fact, on real answers, and they have two jobs: a number to watch (the pass rate,
with an error bar) and a short list for a person to read (the answers most likely to be wrong). This chapter builds both.

:::mission
Estimate the week's pass rate from hash-sampled judge verdicts at 5%, 20% and 100%, corrected for the judge's errors; then
build a review queue of forty answers that finds as many real failures as it can, and keeps the judge honest.
:::
:::

:::step{type=concept title="Sample by hash, correct, put an error bar on it" file="21-live-traffic/online.py" line="1-25"}
Judging every answer costs a model call each. At Ledgerline's size that is affordable, but at a million answers a day it is
not, so online judges usually read a **sample**. Three details make a sample trustworthy:

1. **Sample by hash, not by chance.** Take a hash of the answer's id (sha256), turn its first 8 hex digits into a number,
   and keep the answer if that number modulo 100 is below the percent. The same answer is always in or always out, on every
   machine and every rerun, so the judge worker, the dashboard and the person reviewing all agree on what was sampled.
2. **Correct for the judge** (chapter 13). The reference judge has TPR 1.0 and TNR 0.956 on the labelled test answers, so
   it passes a few bad answers; `corrected()` removes that bias.
3. **Report an interval** (chapter 14): Wilson's interval on the raw count, with both ends corrected.

Here the judge read all 1,000 answers, so you can see how close each sample gets to the full number. The expert's labels
say the truth is 0.750.

Check yourself: why not sample with `random.random() < 0.2`? (Each run picks different answers. The dashboard, the
reviewer and a rerun would each see a different sample, and nobody could reproduce a number.)
:::

:::step{type=task task=online_judge title="Your turn: a sample of the week, judged" file="21-live-traffic/online.py" line="27-37"}
In `online.py`, write:

1. `in_sample(answer_id, percent)`: `int(hashlib.sha256(answer_id.encode()).hexdigest()[:8], 16) % 100 < percent`.
2. `estimate(percent)`: the sampled ids, `k` judge passes among them, and `{"sampled", "raw", "corrected", "interval"}`,
   the interval being `wilson(k, n)` with `corrected()` applied to both ends, all rounded to 3 places.

```bash run
cd /workspace/21-live-traffic && python online.py
```

Captured in this lab with the finished code:

```text
  5% {'sampled': 52, 'raw': 0.769, 'corrected': 0.759, 'interval': [0.622, 0.856]}
 20% {'sampled': 206, 'raw': 0.762, 'corrected': 0.751, 'interval': [0.686, 0.807]}
100% {'sampled': 1000, 'raw': 0.763, 'corrected': 0.752, 'interval': [0.724, 0.779]}
```

All three centres are close to the truth, 0.750. What changes is the width: about plus or minus 0.12 with 52 answers, 0.06
with 206, 0.03 with all 1,000. Choose the sample for the error bar you need: with 200 judged answers a week you will see a
drop of 10 points; to see a drop of 5 points between two weeks, judge about 1,000 a week. Press **Check**.
:::

:::step{type=concept title="A queue that finds failures" file="21-live-traffic/review.py" line="1-22"}
The number says how much is wrong; a person reading answers finds **what** is wrong, and that is where new failure modes
and golden cases come from (chapters 7 to 9). Their time is the scarce resource: say forty answers a day. Which forty?

- **A random forty** finds failures at the base rate: with a 75% pass rate, about ten.
- **The judge's failures** are mostly real failures (the reference judge's fails are right about 95% of the time here).
- **Risky topics first.** A wrong e-way bill rule, invoice field, registration limit or place of supply costs the trader a
  penalty or tax; a wrong answer about record keeping usually costs nothing that day. `RISKY` lists the four.
- **Keep some judge passes.** Ten of the forty are answers the judge **passed**, picked in the fixed `order()`. Without
  them nobody ever sees the judge's false passes, and its TPR and TNR quietly go stale. This is the **calibration sample**.

`/opt/ledgerline/judges/production_labels.json` has the expert's label and the handbook topic of every answer of the week,
so you can measure how many real failures each choice finds.

Check yourself: why does the calibration sample use a fixed pseudo-random order, not the judge's most confident passes? (The
point is to estimate the judge's error rate on its passes. A sample of its most confident ones would make it look better
than it is.)
:::

:::step{type=task task=review_queue title="Your turn: forty answers for a person" file="21-live-traffic/review.py" line="24-27"}
In `review.py`, write `queue()`:

1. The judge's failures (any verdict other than `pass`), sorted by `(topic not in RISKY, order(id))`: risky topics first.
2. The judge's passes, sorted by `order(id)`.
3. Return the first `SIZE - CALIBRATION` failures followed by the first `CALIBRATION` passes.

```bash run
cd /workspace/21-live-traffic && python review.py
```

Captured in this lab with the finished code:

```text
real failures in the queue:   26 of 40
real failures in a random 40: 10 of 40
judge passes that were wrong: 1 of 10
```

The queue finds 26 real failures where a random forty finds 10, and all of its first thirty are from the risky topics:
18 about e-way bills, 8 about place of supply, 4 about invoice fields and registration. Two more things to read in it. Of
its thirty judge failures, 5 were actually correct: the reviewer catches the judge's false fails too. And one of the ten
calibration passes was wrong: a false pass the dashboard's number had already corrected for, now seen by a person. Press
**Check**.
:::

:::step{type=concept title="Closing the loop"}
What the reviewer finds goes back into the offline evals:

- A **new failure mode** gets a code check if code can see it (chapter 10), or a line in the judge's rubric.
- A **real failure** becomes a golden case (chapter 9), so the next release is tested on it.
- The **calibration results** update the judge's TPR and TNR. Re-measure on the labelled test answers when they drift, and
  re-correct the dashboard.

That loop, production to review to dataset to gate, is the core of the course. Chapter 22 adds the part that runs every
minute: dashboards and alerts.

Check yourself: the reviewer finds that the judge passes many answers that quote an old e-way bill limit. What two things
change? (The judge's rubric or reference, then its TPR and TNR re-measured; and a golden case for the old limit.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A 2% sample of a million daily answers is 20,000 judged answers. A 50% sample of 400 daily answers is 200. Which pass rate
has the tighter error bar?
:::
- [ ] The 50% sample: it covers more of the traffic
- [x] The 2% sample: the interval depends on how many answers were judged, not on the share
- [ ] Both are the same
:::explain
Wilson's width shrinks with n, the number judged. The share of traffic hardly matters unless it is close to all of it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why should a review queue include some answers the judge passed?
:::
- [ ] To give the reviewer some easy ones
- [x] To keep measuring the judge's false passes; without them its error rates go stale
- [ ] Because the judge is usually wrong
:::explain
The correction and the dashboard depend on the judge's TPR and TNR. A calibration sample is how you keep them current.
:::
:::

:::step{type=deep-dive title="Go deeper: online evaluation in practice"}
- **Run the judge out of the request path.** Judge after the answer is sent (a queue and a worker), never before: a slow or
  failing judge must not slow or block traders.
- **Stratified sampling.** To watch a rare, risky topic closely, sample it at a higher rate and weight it back when
  computing the overall number.
- **Tools.** Phoenix, Langfuse and LangSmith can run online evaluators on sampled traces and show the results next to the
  traces; the sampling and correction ideas here apply to all of them.
- **Sources:** Husain and Shankar, LLM evals FAQ (production monitoring, review queues); Rogan and Gladen (1978) for the
  correction; Wilson (1927) for the interval.
:::

:::step{type=recap}
You can now:

- sample live traffic by hash, so every system agrees on the sample;
- turn a judged sample into a corrected pass rate with an honest error bar;
- build a review queue that finds the costly failures and keeps a calibration sample;
- feed what reviewers find back into checks, golden cases and the judge.

Next, chapter 22: metrics from traces, a dashboard and alert rules that are tested before they page anyone.
:::

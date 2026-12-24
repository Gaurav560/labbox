:::step{type=story title="After the release"}
The gate passed, and prompt v2 with the repaired invoice tool is live. From now on traders ask whatever they like, and most of it is not in
the golden set.

Offline evals answer "is this release good on the cases that we chose?". **Online evals** answer "how is it doing on the questions that
it really gets?". They run on real answers, after these were sent. They have two jobs: a number to watch (the pass rate, with an error
bar) and a short list for a person to read (the answers that are most likely to be wrong, the costly ones first). You build both in this
chapter.

The thousand answers of chapter 13 stand for the first week after the release. The reference judge has read all of them, and the
expert's labels are known. So you can see how well each method does.

:::mission
Estimate the week's pass rate from 5%, 20% and 100% of the judge's verdicts, sampled by hash and corrected for the judge's errors. Then
build a review queue of forty answers that puts the costliest failures first and keeps an eye on the judge.
:::
:::

:::step{type=concept title="Sample by hash, correct, put an error bar on it" file="21-live-traffic/online.py" line="1-24"}
A judge needs one more model call for every answer. Our judge uses about 330 tokens for it: about 5 cents for these thousand
answers at the price of gpt-6-luna. At a million answers a day that is about 50 dollars, every day, and a stronger model costs many times
more. So online judges usually read a **sample**. Three things make a sample trustworthy:

1. **Sample by hash, not by chance.** A hash function such as sha256 turns any text into a long number that looks random. The same text
   always gives the same number. Take the hash of the answer's id and let it decide. Then an answer is always in the sample or always
   out of it, on every machine and in every run. The judge, the dashboard and the person who reviews all speak about the same answers. And
   the 5% sample is a part of the 20% sample, so when you raise the percentage, the old verdicts still count.
2. **Correct for the judge** (chapter 13). The reference judge has TPR 1.0 and TNR 0.956 on the labelled test answers. It passes a few
   bad answers, and `corrected()` takes that out.
3. **Give an interval** (chapter 14). Here it is Wilson's interval for the share that the judge passed, with both ends corrected.

This interval shows the luck of the sample only. The judge's two rates were measured on 90 answers, so they are uncertain as well (chapter 13's
bootstrap). In a small sample the first kind of luck is much bigger.

This is how a hash becomes a number. The hash is written in **hexadecimal**, with sixteen digits from 0 to 9 and a to f, and
`int(text, 16)` reads such a text as a number:

```bash run
python3 - <<'EOF'
import hashlib
for name in ("kurti", "saree", "kurti"):
    digest = hashlib.sha256(name.encode()).hexdigest()
    print(name, digest[:8], int(digest[:8], 16))
EOF
```

```text
kurti 2656e306 643228422
saree 15fd133d 368907069
kurti 2656e306 643228422
```

Check yourself: why not sample with `random.random() < 0.2`? (Every run picks other answers. The dashboard and the reviewer would
each see a different sample, and nobody could produce the same number twice.)
:::

:::step{type=task task=online_judge title="Your turn: a sample of the week, judged" file="21-live-traffic/online.py" line="27-36"}
In `online.py`, write two functions. `VERDICTS` holds the judge's verdict for every id: `pass`, `fail` or `unknown`.

`in_sample(answer_id, percent)` says whether an answer belongs to the sample. The rule, which every program of the team shares: read the first 8
hex digits of the id's sha256 as a number and divide it by 100. The answer is in the sample when the remainder is smaller than
`percent`.

`estimate(percent)` returns a dict about the sample of this size:

| Key | Value |
|---|---|
| `sampled` | how many answers are in the sample |
| `raw` | the share of them that the judge passed. An `unknown` is not a pass |
| `corrected` | the pass rate behind this share, after the correction for the judge |
| `interval` | the two ends of Wilson's interval for the passes in the sample, both corrected |

Round to 3 places, and only at the end.

```bash run
cd /workspace/21-live-traffic && python online.py
```

```text
  5% {'sampled': 52, 'raw': 0.769, 'corrected': 0.759, 'interval': [0.622, 0.856]}
 20% {'sampled': 206, 'raw': 0.762, 'corrected': 0.751, 'interval': [0.686, 0.807]}
100% {'sampled': 1000, 'raw': 0.763, 'corrected': 0.752, 'interval': [0.724, 0.779]}
```

The expert says that 0.750 of the answers are correct. All three estimates are close to it. What changes is the width: about 0.12 up or down with
52 answers, 0.06 with 206, 0.03 with all 1,000. (The last row has an interval too, because a week is itself only a sample of what
traders ask.) Press **Check**.
:::

:::step{type=try title="How many answers are enough?"}
The dashboard should tell you when the pass rate falls. Say that it is 75% this week, and really 65% or 70% the next. How often would you see it? This
plays 20,000 pairs of such weeks for each sample size, and counts the pairs in which the drop is bigger than luck explains:

```bash run
python3 - <<'EOF'
import numpy as np
rng = np.random.default_rng(21)
for n in (50, 200, 330, 1000, 1250):
    seen = []
    for after in (0.65, 0.70):
        week1, week2 = rng.binomial(n, 0.75, 20000) / n, rng.binomial(n, after, 20000) / n
        error = np.sqrt((week1 * (1 - week1) + week2 * (1 - week2)) / n)
        seen.append(f"{np.mean(week1 - week2 > 1.96 * error):.0%}")
    print(f"{n:>5} answers a week: a drop to 65% is seen in {seen[0]} of the cases, a drop to 70% in {seen[1]}")
EOF
```

```text
   50 answers a week: a drop to 65% is seen in 20% of the cases, a drop to 70% in 9%
  200 answers a week: a drop to 65% is seen in 60% of the cases, a drop to 70% in 21%
  330 answers a week: a drop to 65% is seen in 81% of the cases, a drop to 70% in 31%
 1000 answers a week: a drop to 65% is seen in 100% of the cases, a drop to 70% in 70%
 1250 answers a week: a drop to 65% is seen in 100% of the cases, a drop to 70% in 80%
```

Judge about 330 answers a week if a drop of 10 points must not slip through, and about 1,250 for a drop of 5. Half the drop needs
about four times the answers. Choose the size of the sample from the smallest drop that you want to notice, not from a percentage that sounds good.
:::

:::step{type=concept title="A queue for the person who reviews" file="21-live-traffic/review.py" line="1-21"}
The number says **how much** is wrong. A person who reads answers finds out **what** is wrong, and from there come new failure modes and new
golden cases (chapters 7 to 9). Their time is scarce. Say that they can read forty answers of this week. Which forty?

- **A random forty** finds failures as often as they occur. With a pass rate of 75% that is about ten.
- **The answers that the judge failed** are mostly real failures. In this week 224 of the 237 answers that it did not pass are wrong.
- **Risky topics first.** A mistake about e-way bills, invoice fields, registration or the place of supply costs the trader a penalty or the
  wrong tax. `RISKY` lists these four. A wrong rate costs money too, but it is a failure mode that the team has known since chapter 8,
  and it makes 100 of the week's 250 failures. It would fill the queue and teach the reviewer little that is new.
- **Some answers that the judge passed.** Ten of the forty are the judge's passes, taken in the fixed order of `order()`. Without them nobody
  ever sees a bad answer that the judge let through, and its error rates grow old unnoticed. This is the **calibration sample**.

`LABELS` has two facts about every answer. `topic` is the part of the handbook that it is about; a real system knows this from the tool call in the
trace. `expert` is the expert's label. A real system does not have it: it is what the reviewer finds out. Here it only measures how good
your queue is.

The queue needs a sort with two rules. In Python the key of a sort may be a tuple: the first entry decides, and the next one decides
between equals. `False` comes before `True`. An example with four traders, those in Surat first, and each group by name:

```bash run
python3 - <<'EOF'
traders = [("Meera", "Mumbai"), ("Arvind", "Surat"), ("Kiran", "Delhi"), ("Bhavna", "Surat")]
print(sorted(traders, key=lambda t: (t[1] != "Surat", t[0])))
EOF
```

```text
[('Arvind', 'Surat'), ('Bhavna', 'Surat'), ('Kiran', 'Delhi'), ('Meera', 'Mumbai')]
```

Check yourself: why are the ten passes taken in a fixed order that has nothing to do with the answers, and not from the easiest questions? (They
have to show how often a pass of the judge is wrong. A sample of easy questions would make the judge look better than it is.)
:::

:::step{type=task task=review_queue title="Your turn: forty answers for a person" file="21-live-traffic/review.py" line="24-27"}
In `review.py`, write `queue()`. It returns the ids of the forty answers in the order in which the person reads them:

- First 30 answers (`SIZE - CALIBRATION`) that the judge did **not** pass. `unknown` belongs here too: when the judge cannot decide, a person
  should. All answers about risky topics come before the others.
- Then 10 answers (`CALIBRATION`) that the judge passed.

Inside each group the answers follow `order()`. Use only the topic from `LABELS`, not the expert's label.

```bash run
cd /workspace/21-live-traffic && python review.py
```

```text
real failures in the queue:   26 of 40
real failures in a random 40: 10 of 40
judge passes that were wrong: 1 of 10
```

The queue finds 26 real failures where a random forty finds 10. The first thirty are all about risky topics: 18 about e-way bills, 8 about the
place of supply, 2 about invoice fields and 2 about registration. Five of these thirty answers are correct: false alarms of the judge.

And one of the ten passes is wrong. It says that an e-way bill for 280 km is valid for 3 days, at one day for every 200 km. That makes 2
days, and the judge believed it. The number on the dashboard allows for such mistakes, because it is corrected. Now a person
has seen one as well. Press **Check**.
:::

:::step{type=try title="What the reviewer sees"}
Was it right to put the risky topics first? Compare three ways to choose the forty. With an empty `RISKY`, your `queue()` treats all topics the
same:

```bash run
cd /workspace/21-live-traffic && python - <<'EOF'
import review
RISKY = review.RISKY
def count(ids):
    bad = [i for i in ids if review.LABELS[i]["expert"] == "fail"]
    return f"{len(bad)} real failures, {sum(review.LABELS[i]['topic'] in RISKY for i in bad)} of them in risky topics"
print("risky topics first:  ", count(review.queue()))
review.RISKY = set()
print("all topics the same: ", count(review.queue()))
print("a random forty:      ", count(sorted(review.VERDICTS, key=review.order)[:40]))
EOF
```

```text
risky topics first:   26 real failures, 26 of them in risky topics
all topics the same:  29 real failures, 8 of them in risky topics
a random forty:       10 real failures, 5 of them in risky topics
```

The rule has a price. Without it the queue finds 29 real failures, three more, but only 8 of them are in risky topics. So say openly what
the queue is for: the costliest failures, not the most failures.

Now look at the first thirty as the reviewer does, with equal questions together:

```bash run
cd /workspace/21-live-traffic && python - <<'EOF'
import json
from collections import Counter
from review import LABELS, queue
question = {a["id"]: a["question"] for a in json.load(open("/opt/ledgerline/judges/production.json"))}
seen = Counter((question[i], LABELS[i]["expert"]) for i in queue()[:30])
for (text, expert), n in seen.most_common():
    print(f"{n} times, the expert says {expert}: {text}")
EOF
```

```text
8 times, the expert says fail: Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?
7 times, the expert says fail: Sale from Surat to a Surat buyer at 5%: how is the tax split?
5 times, the expert says pass: Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?
3 times, the expert says fail: E-way bill validity for Surat to Mumbai, 280 km?
2 times, the expert says fail: My turnover is Rs 35 lakh and I only sell in Gujarat. Do I need GST registration?
2 times, the expert says fail: How many days is an e-way bill valid for 450 km?
1 times, the expert says fail: What must a tax invoice show?
1 times, the expert says fail: How many HSN digits must my invoice show? My turnover is Rs 3 crore.
1 times, the expert says fail: Surat se Mumbai sale pe CGST SGST lagega ya IGST?
```

Thirty answers, but only eight questions. And look at the third line: all five false alarms of the judge are about one question. The answers say
that the goods need an e-way bill because the total **with** tax is over Rs 50,000. That is right, and the judge failed them. So one
look at the grouped list gives the team two things to do: make the judge's rules clearer about this question, and group equal questions in
the queue, so that forty places show more than eight of them.

One warning. Do not turn the first thirty into a rate for the week: they were chosen, not drawn by chance. The ten passes were drawn by the
hash, so they are a fair sample, but a small one. 1 of 10 can mean anything from 2% to 40% (chapter 14's interval). Over the whole week it was 26 of
763, about 3%.
:::

:::step{type=concept title="Closing the loop"}
What the reviewer finds goes back into the offline evals:

- A **real failure** becomes a golden case (chapter 9), so the next release is tested on it.
- A **new failure mode** gets a code check if code can see it (chapter 10), or a judge of its own (chapter 11).
- The judge's **false alarms** show where its instructions are not clear enough.
- The **calibration sample** shows how often a pass of the judge is wrong. When that share grows over the weeks, label fresh answers, measure TPR
  and TNR again, and correct the dashboard with the new numbers.

This loop, from production to a person, to the golden set, to the gate, is the core of the course. Chapter 22 adds the part that runs
every minute: dashboards and alerts.

Check yourself: the reviewer finds that the judge passes many answers with an old limit for e-way bills. What has to change? (The judge's
rules or its reference, and then its TPR and TNR measured again. And the limit becomes a golden case.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
One team judges 2% of a million answers a day, another 50% of 400 answers a day. Whose pass rate has the smaller error bar?
:::
- [x] The first, because 20,000 judged answers tell more than 200
- [ ] The second, because half of all its answers were read by the judge, not just 2%
- [ ] Both are equal, because a sample by hash is as good as reading everything
:::explain
The width of the interval depends on the number of judged answers. The share of the traffic hardly matters, unless the sample is close to all of it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why should a review queue hold some answers that the judge passed?
:::
- [ ] So that the reviewer also reads good answers and does not become too strict over time
- [x] To see how often a pass of the judge is wrong
- [ ] Because most of the week's real failures are hidden among the judge's passes
:::explain
The corrected number on the dashboard rests on the judge's error rates. The calibration sample shows when these change. In this week only 26 of the 250
real failures were among the judge's passes.
:::
:::

:::step{type=deep-dive title="Go deeper: online evaluation in practice"}
- **Judge after the answer is sent.** Put the answers in a queue and let a separate worker judge them. A slow or broken judge must never
  delay a trader. A check that has to stop an answer before the trader sees it is a different tool, a guardrail: chapter 25 builds some.
- **More from the rare topics.** To watch a rare, risky topic closely, sample it at a higher rate, and give each of its answers less weight in the
  overall number. This is called stratified sampling.
- **The tools do the same.** Phoenix, Langfuse and LangSmith can all run judges on a share of the live traces. Phoenix describes the
  property that you built: with the same filter, the 20% sample is a part of the 60% sample, for every evaluator. Langfuse
  promises, since August 2026, the same sample for the same filters and the same rate.
- **Equal answers.** The thousand answers hold only 275 different texts. When traders ask the same things again and again, the real error bar is
  wider than Wilson's, because equal answers are right or wrong together (chapter 14's clusters).
- **Sources:** Husain and Shankar, LLM evals FAQ (CI and production monitoring, choosing traces to review); Phoenix documentation,
  "Project evaluator reference"; Langfuse changelog, "Consistent evaluator sampling" (5 August 2026); Rogan and Gladen (1978) for the
  correction; Wilson (1927) for the interval.
:::

:::step{type=recap}
You can now:

- sample live answers by hash, so that everybody speaks about the same sample;
- turn the judge's verdicts on a sample into a corrected pass rate with an error bar, and choose the size of the sample;
- build a review queue with the costliest failures first and a calibration sample at the end;
- feed what a reviewer finds back into golden cases, checks and the judge.

Next, chapter 22: metrics from traces, a dashboard, and alert rules that are tested before they wake anybody.
:::

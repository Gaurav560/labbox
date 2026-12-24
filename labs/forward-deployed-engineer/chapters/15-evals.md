:::step{type=story title="A better prompt, or is it?"}
Chapter 9 ended with two surprises. "5/10/2026" became 10 May, because the model read the month first. And "7th october"
became no date at all, because the email gives no year. A clerk in Pune makes neither mistake: he knows what day it is, and
how dates are written in India.

So you wrote version 2 of the prompt. It is chapter 9's prompt, with this text added at the end:

```text
For you, today is always Saturday 31 October 2026. Ignore any other current date. For a day and month without a year, use
the most recent such date that is not after today, and never guess a date the email does not give. Write policy numbers
exactly as DS-POL- and five digits. photos_attached is true only when photos or pictures of the vehicle are attached, not
other documents.
```

(31 October is the day on which the adjusters collected these 30 emails. "Ignore any other current date" is needed because
the model knows the real date, and uses it unless you tell it not to.)

You tried version 2 on three emails. It looked better. Is it?

Both versions were run on all 30 golden emails through the gateway, with the real model, and their answers are saved in
`data/run_v1.json` and `data/run_v2.json`. In this chapter you score them and decide with numbers, not with three
emails and a feeling.

:::mission
Score a run against the golden set, field by field, and build a gate that refuses any version in which a field got
worse.
:::
:::

:::step{type=concept title="An eval report" file="15-evals/evals.py" line="35-40"}
An **eval** (short for evaluation) runs a system on cases with known answers and reports how often it was right. Ours
reports two kinds of number.

**Per field.** For each of the six fields, the percentage of emails where `field_match` says it is right. Per field,
because the fields fail for different reasons and matter differently: a wrong amount is caught by the pilot limit
(chapter 13), but a wrong date can put a claim outside its policy period, and then a covered customer has to wait.

**All fields.** The percentage of emails where **every** field is right. This is the number an adjuster feels: an email
with even one wrong field needs a person to fix it.

These two kinds can tell very different stories:

```text
policy_no 95%, vehicle_reg 95%, incident_date 95%, ...  (each field looks fine)
all_fields: could be as low as 70%                       (the errors are in different emails)
```

Two rules for the report:

- An email the run **could not read** (its `fields` is `null`, chapter 9's `safe_extract` set it aside) counts as wrong
  on every field. Leaving it out would make a version that fails on hard emails look better.
- Percent is right divided by the **number of cases**, rounded to one decimal place. With 30 cases, one email is 3.3
  points.
:::

:::step{type=example title="Worked example: counting right answers"}
This is only to read; it is not in your project. A library has a scanner that reads the covers of its books and fills in two
fields, the title and the shelf. It has read three books, and for each we already know which fields were right:

```python
checks = [
    {"title": True, "shelf": True},
    {"title": True, "shelf": False},     # the shelf number was wrong
    {"title": True, "shelf": True},
]

right = {"title": 0, "shelf": 0}
for check in checks:
    for field in right:
        right[field] += check[field]     # True adds 1, False adds 0
print(right)                             # {'title': 3, 'shelf': 2}

print(round(right["shelf"] / len(checks) * 100, 1))    # 66.7
print(all([True, True]), all([True, False]))           # True False

reading = None                           # the scanner could not read this book
print(reading is not None and reading["title"] == "Atlas of India")   # False
```

- `right[field] += check[field]` works because Python counts `True` as 1 and `False` as 0 when you add them.
- `all(...)` is `True` only when every value in the list is true. That is how you find a book, or an email, with no mistake
  at all.
- The last line does not crash, although `reading` is `None`. Python stops at the first false part of an `and`, so it never
  looks at `reading["title"]`.
:::

:::step{type=predict title="Guess first"}
:::question
Version 2 told the model the date, the policy format and a photos rule. What do you expect on all 30 emails?
:::
- [ ] Every field improves or stays the same
- [ ] Nothing changes, because of temperature 0
- [x] Some fields improve, and at least one gets worse
:::explain
A prompt is read for every email, so a change aimed at three emails can change answers on all thirty. That is why you
measure every field, every time. The real numbers are below.
:::
:::

:::step{type=try title="Nothing to compare yet"}
```bash run
cd /workspace/15-evals && python evals.py
```

```text
field                v1     v2
Traceback (most recent call last):
  File "/workspace/15-evals/evals.py", line 57, in <module>
    print(f"{field:<16}{v1[field]:>7}{v2[field]:>7}")
                        ~~^^^^^^^
KeyError: 'policy_no'
```

`eval_report` returns an empty dict, so there is no `policy_no` to print.
:::

:::step{type=task task=eval_report title="Your turn: the eval report"}
Write `eval_report(golden, run)` in `evals.py`. `golden` is the list of cases. `run` is a dict: for each email id, the six
fields that Claimdesk read, or `None` when it could not read the email.

It returns a dict with seven percentages, each rounded to 1 decimal place:

- one for each name in `FIELDS`: in how many of the cases is this field right? `field_match` decides (it is the rule you
  wrote in chapter 14);
- one under the name `"all_fields"`: in how many of the cases are all six fields right?

Each is a percentage of **all** cases of the golden set. An email that could not be read is wrong on all six fields, and so
is an email that the run does not contain.

| Two cases, A and B | the six fields | `all_fields` |
|---|---|---|
| A is all right, B could not be read | 50.0 each | 50.0 |
| A is all right, B is not in the run | 50.0 each | 50.0 |
| A has a wrong amount, B is all right | `amount_rs` 50.0, the others 100.0 | 50.0 |

Try the second row with real data. This takes the first two emails of the golden set, and a run that holds only E-01:

```bash run
cd /workspace/15-evals && python -c "from evals import *; run = load_run('data/run_v1.json'); print(eval_report(load_golden()[:2], {'E-01': run['E-01']}))"
```

```text
{'policy_no': 50.0, 'vehicle_reg': 50.0, 'incident_date': 50.0, 'incident_type': 50.0, 'amount_rs': 50.0, 'photos_attached': 50.0, 'all_fields': 50.0}
```

Every number is 50.0: E-01 was read well, and E-02 counts as wrong everywhere. Press **Check**.
:::

:::step{type=concept title="The gate: no field may get worse" file="15-evals/evals.py" line="43-48"}
Suppose version 2 has a higher "all fields" score. Ship it?

Not yet. Look at **each** field. If one field got worse, then some emails that were right are now wrong. A wrong date can
refer a covered customer, or pass a claim that somebody should have looked at. A wrong "no photos" makes an adjuster ask a
customer for photos that are already in the email.

A **regression** is something that used to work and no longer does. A **regression gate** compares the new report with
the old one and refuses the change when any field fell:

```text
(ok, drops) = regression_gate(before, after)
drops: [(field, before, after), ...]   every field that fell
ok:    True only when drops is empty
```

It works like a go/no-go gauge in a workshop: a part passes only if the "go" end fits and the "no go" end does not. No
opinions, no "it is nearly fine", and the same answer for whoever checks.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-gauge.webp" alt="Two steel plug gauges lying on a table. Each has a GO end and a NOT GO end; the lower one has a green handle at the go end and a red one at the no-go end, marked 12.60 mm and 12.90 mm." credit="Glenn McKechnie" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:GaugePlugThreadGoNoGo.jpg"}
Go and no-go plug gauges: a hole passes only if the go end fits and the no-go end does not.
:::

Here is the gate at work on the library scanner: an old and a new version of its software, tested on the same 20 books.

:::trace{title='The gate, number by number'}
| number | old version | new version | the gate |
|---|---|---|---|
| title | 85.0 | 95.0 | better, go on |
| shelf | 90.0 | 90.0 | the same, go on |
| on_loan | 100.0 | 95.0 | it fell: write down ("on_loan", 100.0, 95.0) |
| all_fields | 80.0 | 85.0 | better, go on |
| verdict | | | one number fell, so the new version does not go in |
:::

**Tolerance.** At temperature 0 a model usually gives the same answer twice, but not always. With 30 cases, one email
changing is 3.3 points. A `tolerance` lets you accept a fall of up to that many points, as noise. It starts at 0: allow
noise only when you have seen it, and say how much.
:::

:::step{type=task task=regression_gate title="Your turn: the regression gate"}
Write `regression_gate(before, after, tolerance=0.0)`. `before` and `after` are two reports from `eval_report`. It returns
two things, `ok` and `drops`:

- `drops` is a list with one `(field, before, after)` for every number that fell, in the order of `FIELDS`, and
  `"all_fields"` after them.
- A number fell when it is more than `tolerance` points lower than before. With `tolerance=0.0` every fall counts.
- `ok` is `True` when nothing fell, otherwise `False`.

| What changed | tolerance | result |
|---|---|---|
| nothing | 0.0 | `(True, [])` |
| `incident_date` 90.0 to 86.7, `all_fields` 90.0 to 96.7 | 0.0 | `(False, [("incident_date", 90.0, 86.7)])` |
| the same two changes | 5.0 | `(True, [])` |
| `all_fields` 90.0 to 80.0 | 0.0 | `(False, [("all_fields", 90.0, 80.0)])` |

Try rows 2 and 4. `dict.fromkeys(FIELDS + ['all_fields'], 90.0)` makes a report with 90.0 everywhere, and `{**before, ...}` is
a copy with some numbers changed:

```bash run
cd /workspace/15-evals && python -c "from evals import *; before = dict.fromkeys(FIELDS + ['all_fields'], 90.0); print(regression_gate(before, {**before, 'incident_date': 86.7, 'all_fields': 96.7})); print(regression_gate(before, {**before, 'all_fields': 80.0}))"
```

```text
(False, [('incident_date', 90.0, 86.7)])
(False, [('all_fields', 90.0, 80.0)])
```

Press **Check**.
:::

:::step{type=try title="The real verdict"}
```bash run
cd /workspace/15-evals && python evals.py
```

```text
field                v1     v2
policy_no          93.3   96.7
vehicle_reg       100.0  100.0
incident_date      93.3   96.7
incident_type      93.3   93.3
amount_rs         100.0  100.0
photos_attached   100.0   96.7
all_fields         80.0   86.7
gate: FAIL [('photos_attached', 100.0, 96.7)]
```

Read it slowly.

- Version 2 looks better where you would look first: **all fields** went from 80.0% to 86.7%, two more emails fully
  right. Dates and policy numbers went up as well.
- But **photos** went **down**, from 100.0% to 96.7%. One email that was right is now wrong.
- The gate refuses version 2, and names the field.

That one email is E-25, a stolen motorcycle: "FIR copy and keys photo attached". A photo is attached, so the adjusters
wrote `true`. Version 2 says `false`, and it is our own sentence that did it: "true only when photos or pictures **of the
vehicle** are attached". The model did exactly what we asked. We had asked for the wrong thing.

If you had shipped on "all fields went up", an adjuster would now ask this customer for a photo that he has already sent,
and nobody would know why.

Also notice what is **not** a problem: registration and amount are 100% in both. Measuring every field shows you where
not to spend effort.

(Do you see 73.3 and 80.0 for all fields? Then your folder holds our recordings from November 2026, made with an older
model, gpt-4o-mini. There the date is the field that fell. Everything else in this chapter works in the same way.)
:::

:::step{type=concept title="Is the difference real?"}
Two more emails right, one photo wrong. Which of the two can you trust?

The model does not give exactly the same answers every time (chapter 9). So we ran each version five times, always on the
same 30 emails. Your two files hold run 2 of each version, because it shows all the mistakes that we saw.

| | run 1 | run 2 | run 3 | run 4 | run 5 |
|---|---|---|---|---|---|
| all fields, version 1 | 86.7 | 80.0 | 86.7 | 80.0 | 90.0 |
| all fields, version 2 | 86.7 | 86.7 | 86.7 | 90.0 | 90.0 |
| photos, version 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| photos, version 2 | 96.7 | 96.7 | 96.7 | 96.7 | 96.7 |

- **All fields moves by itself.** Version 1 scored between 80.0 and 90.0 with nothing changed. So the step from 80.0 to
  86.7 in your files can be luck. Over five runs the averages are 84.7 and 88.0: probably a little better, and no more
  than that.
- **Photos fell in every run**, each time because of E-25. It is a single email, the smallest fall there can be, and it is
  real.

So the size of a change does not tell you whether it is real. Running it again does.

That is also why you should be careful with the tolerance. With `tolerance=3.3` the gate would let this fall pass. Before
you raise it, run the **same** version several times and see how much each field moves by itself. Then write down the
number you chose, and why.

One run is 30 calls: half a minute, and about Rs 0.16 with the prices of chapter 8. Five runs cost less than one wrong
decision.
:::

:::step{type=history title="Tests that run on every change"}
:::before{title="Before: testing at the end"}
For a long time, software was tested in a big phase at the end of a project. Changes piled up for months, and when
something broke, nobody could tell which change did it.
:::

In 1991 Grady Booch used the term **continuous integration** in a book on software design: put everyone's changes
together often. In 1999 Kent Beck's *Extreme Programming Explained* made it a habit with tests: every change runs the
whole test suite, and a change that breaks a test does not go in. That is a regression gate.

Language models brought a new problem. Their outputs are not simply right or wrong like a function's, and a small
prompt change can move many answers. In March 2023 OpenAI open-sourced **Evals**, a framework for running a model on
sets of cases and scoring the results. Today "write the evals first" is common advice for teams building with models.

:::solved
Every change is measured on the same cases before it ships, and a change that makes anything worse is stopped
automatically.
:::

:::timeline
- **1991** Grady Booch names continuous integration.
- **1999** *Extreme Programming Explained* makes tests on every change a habit.
- **March 2023** OpenAI open-sources Evals.
- **Today** Teams run evals on every prompt or model change, like unit tests.
:::

:::funfact
"Regression" means "going back". In 1886 Francis Galton used it in a paper on the heights of parents and children
("regression towards mediocrity"), which is where statistics' "linear regression" gets its name. Programmers use it for
a thing that worked and went back to not working.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Version 2 raised "all fields" from 80.0% to 86.7%, but lowered photos from 100.0% to 96.7%. What should happen?
:::
- [x] Stop, and find out why photos got worse
- [ ] Ship it: two more emails are fully right, and only one photo is wrong
- [ ] Ship it, and set the tolerance to 3.3 so that the gate passes
:::explain
The gate exists for exactly this. Chapter 16 looks at every wrong field, and keeps the improvements without the loss.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is an email the run could not read counted as wrong on every field?
:::
- [ ] An empty field can never be the right answer
- [x] Otherwise a version that fails on hard emails looks better
- [ ] An adjuster never gets to see such an email, so its claim is lost
:::explain
If unread emails were skipped, a version could raise its score by failing on difficult emails. Every case counts.
:::
:::

:::step{type=deep-dive title="Go deeper: evals in practice"}
**Free-text answers.** Fields can be compared exactly. Answers like chapter 10's cannot. Teams check what they can
exactly (does it cite a clause that was sent?) and, for the rest, use a rubric that a person or a second model grades,
checking that grader against people too.

**Per kind.** Also report by incident type. A version can be fine on accidents and fail every flood, and with only 3
floods the overall number barely moves.

**More cases, smaller steps.** With 30 emails the smallest change you can see is 3.3 points. With 300 emails it is 0.3
points, and luck matters less. Every email that went wrong in production is a good next case.

**Cost.** One full run here is 30 model calls. Cheap, but a gate on every change in a team runs often; the stratified
sample from chapter 14 is for quick checks while working, the full set for the gate.

**In CI.** In chapter 21 this gate runs automatically on every change, so the customer's team keeps it after you leave.
:::

:::step{type=recap}
You can now:

- run an eval: score a version on the golden set, per field and for all fields;
- count unread emails as wrong, and know why;
- build a regression gate that refuses a change when any field falls, with an explicit tolerance;
- read a real report and see that a higher average can hide a worse field;
- tell a real change from luck, by running the same version again.

Next, chapter 16: look at every wrong field in both runs, sort them into kinds, and fix the causes.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-15-notes.webp" alt="Handwritten notes about evals and the regression gate: An eval scores every field on the golden set. An unread email is wrong on every field. One email out of 30 is 3.3 points. All fields went up: 73.3 to 80.0. Dates went down: 83.3 to 80.0. The gate stops it if any field falls." ai="true"}
One page of notes for this chapter, from November 2026. The rules are the same; its numbers are those of the older model,
gpt-4o-mini, where the date was the field that fell.
:::
:::

:::step{type=story title="Do not guess the next prompt"}
The gate said no. Version 2 improved dates and policy numbers, and made photos worse.

The tempting next move is version 3: add another sentence, about photos this time, run it, hope. Teams can spend weeks like
that, each new prompt repairing two emails and breaking one, because they never looked at **what** went wrong.

This chapter does what looks slower, and is faster in the end. Take every wrong field in both runs, look at it, and sort it
into a **kind** of failure. Then fix kinds, not emails, and fix each kind in the place where it belongs: some in the prompt,
some in code, and some in a talk with the adjusters.

:::mission
Sort every wrong field into a kind of failure, then fix the kinds that code can fix, and measure the result.
:::
:::

:::step{type=concept title="Four kinds of wrong" file="16-failure-analysis/failures.py" line="14-19"}
For one field, Claimdesk's value `got` and the adjusters' `truth` can disagree in four ways. All four happened in the two
runs of chapter 15:

| Kind | Meaning | Example |
|---|---|---|
| missing | the email said it, Claimdesk read nothing | E-05, "on 7th october": version 1 left the date empty |
| invented | the email did not say it, Claimdesk filled it in | E-12, "scratched my car ... yesterday": version 2 wrote 2026-10-30 |
| format | the right value, written differently | E-16: `ds-pol-40592` for `DS-POL-40592` |
| wrong | a different value | E-07, "01/10/2026": version 1 wrote 2026-01-10, which is 10 January |

The order of the questions matters:

1. Is `got` empty? Then it is **missing**. (We only ask about fields that are wrong, so the truth has a value.)
2. Is the `truth` empty? Then it is **invented**. This includes the text `"null"`: the model wrote a word where it should
   have left the field empty.
3. Are both the same once spaces, dashes and capitals are ignored? Then it is a **format** problem. `squash` (already
   written, line 9) does that: `"ds pol-40999"` becomes `"DSPOL40999"`.
4. Anything else is **wrong**.

Why kinds? Because each kind has a different cure. A format can be repaired in code, reliably. An invented value comes from
a model that tries too hard to fill a form, and needs something else. A table of kinds tells you where to work; a list of
emails only tells you what to patch.
:::

:::step{type=history title="Sorting deaths by cause"}
:::before{title="Before: deaths counted, causes not"}
In the winter of 1854, during the Crimean War, British soldiers were dying in great numbers in army hospitals. Everyone
could see the deaths. The common belief was that they died of their wounds.
:::

Florence Nightingale led the nurses at the army hospital at Scutari. After the war, she and the statistician William
Farr sorted the deaths by **cause**, month by month. Most soldiers had not died of wounds. They had died of diseases spread by
dirty water and crowded wards, which could be prevented. After a sanitary commission cleaned the hospitals in the spring of
1855, the death rate fell sharply.

In 1858 she published the figures as a diagram: each month a wedge, its area showing deaths, coloured by cause. Blue,
preventable disease, filled most of it.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-nightingale.webp" alt="Florence Nightingale's diagram of the causes of mortality in the army in the East: two rose-shaped charts made of monthly wedges, mostly pale blue for preventable disease, with smaller pink wedges for wounds and dark grey for other causes." credit="Florence Nightingale" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Nightingale-mortality.jpg"}
Nightingale's 1858 diagram: the blue wedges are deaths from preventable disease.
:::

The lesson for Claimdesk is the same. A total ("6 wrong fields") tells you there is a problem. Sorting by cause tells you
what to do about it.

:::solved
Count failures by cause, and the biggest cause becomes obvious, and fixable.
:::

:::timeline
- **1854** Nightingale arrives at Scutari.
- **1855** A sanitary commission cleans the hospitals; deaths fall.
- **1858** Her diagram of the causes of mortality is published.
- **Today** "Error analysis", sorting a model's failures by kind, is the first step teams take when evals disappoint.
:::

:::funfact
Florence Nightingale was the first woman elected a member of the Royal Statistical Society.
:::
:::

:::step{type=example title="Worked example: sorting late trains"}
This is only to read; it is not in your project. A station writes down how many minutes late each train was. A train that
never came has no number:

```python
from collections import Counter

def kind_of_delay(minutes):
    if minutes is None:
        return "never came"
    if minutes <= 5:
        return "on time"
    if minutes <= 30:
        return "late"
    return "very late"

table = Counter(kind_of_delay(m) for m in [3, 12, None, 4, 55, 0, 18])
print(table)                   # Counter({'on time': 3, 'late': 2, 'never came': 1, 'very late': 1})
print(table.most_common(1))    # [('on time', 3)]
```

- `return` ends the function, so the first question that fits gives the answer. That is why the order matters: with
  `minutes <= 5` first, Python would stop with a `TypeError` for the train that has no number.
- The last line needs no `if`. A train that gets there is more than 30 minutes late: everything else has been answered.
- `Counter` counts how often each kind occurs, and `most_common()` puts the biggest first. `failure_table` in your file
  (already written) does the same with Claimdesk's failures.
:::

:::step{type=predict title="Guess first"}
:::question
In E-28 the customer wrote "My policy is DS POL 40999". Version 2 left the policy number empty. Which kind of failure is it?
:::
- [ ] format: the number is in the email, only written in another way
- [x] missing: the email said it, Claimdesk read nothing
- [ ] wrong: an empty field is another value
:::explain
`got` is `None`, and that is the first question. Look at the cause too. Version 2 asked for policy numbers "exactly as
DS-POL- and five digits". This one is written differently, and the model left it out. Our own sentence did that.
:::
:::

:::step{type=try title="Everything looks the same"}
With the starter, every failure is called "wrong":

```bash run
cd /workspace/16-failure-analysis && python failures.py
```

```text
run v1: 6 wrong fields
   2 x incident_date   wrong     e.g. E-05: got None, truth '2026-10-07'
   2 x incident_type   wrong     e.g. E-08: got 'accident', truth 'other'
   2 x policy_no       wrong     e.g. E-16: got 'ds-pol-40592', truth 'DS-POL-40592'
run v2: 5 wrong fields
   2 x incident_type   wrong     e.g. E-08: got 'accident', truth 'other'
   1 x incident_date   wrong     e.g. E-12: got '2026-10-30', truth None
   1 x photos_attached wrong     e.g. E-25: got False, truth True
   1 x policy_no       wrong     e.g. E-28: got None, truth 'DS-POL-40999'
...
```

Six fields, one label. You cannot tell a date that was left out from a date that was read wrongly, or from a number that is
only written differently.

(After version 2 the program prints a third run, called `nov`, and a table of percentages. You will need both later in this
chapter.)
:::

:::step{type=task task=classify_failure title="Your turn: name the kind"}
Write `classify_failure(field, got, truth)` in `failures.py`. It is only called for a field that is wrong, and it returns the
kind of failure as one word:

| `got` | `truth` | kind |
|---|---|---|
| `None` | `"2026-10-07"` | `"missing"` |
| `"2026-10-30"` | `None` | `"invented"` |
| `"null"` (the text) | `None` | `"invented"` |
| `"ds-pol-40592"` | `"DS-POL-40592"` | `"format"` |
| `"2026-01-10"` | `"2026-10-01"` | `"wrong"` |
| `"accident"` | `"other"` | `"wrong"` |

Think about the order of your questions. `squash` is there for the fourth row.

Ask your function about rows 1, 3, 4 and 5:

```bash run
cd /workspace/16-failure-analysis && python -c "from failures import classify_failure; print(classify_failure('incident_date', None, '2026-10-07'), classify_failure('policy_no', 'null', None), classify_failure('policy_no', 'ds-pol-40592', 'DS-POL-40592'), classify_failure('incident_date', '2026-01-10', '2026-10-01'))"
```

```text
missing invented format wrong
```

Press **Check**.
:::

:::step{type=try title="What really went wrong"}
```bash run
cd /workspace/16-failure-analysis && python failures.py
```

```text
run v1: 6 wrong fields
   2 x incident_type   wrong     e.g. E-08: got 'accident', truth 'other'
   2 x policy_no       format    e.g. E-16: got 'ds-pol-40592', truth 'DS-POL-40592'
   1 x incident_date   missing   e.g. E-05: got None, truth '2026-10-07'
   1 x incident_date   wrong     e.g. E-07: got '2026-01-10', truth '2026-10-01'
run v2: 5 wrong fields
   2 x incident_type   wrong     e.g. E-08: got 'accident', truth 'other'
   1 x incident_date   invented  e.g. E-12: got '2026-10-30', truth None
   1 x photos_attached wrong     e.g. E-25: got False, truth True
   1 x policy_no       missing   e.g. E-28: got None, truth 'DS-POL-40999'
...
```

Now each line is a story that you can act on:

- **The day and the month.** E-07 says "01/10/2026", and version 1 made it 10 January. This customer's policy began on 1
  April 2026. So chapter 13's rules would say "incident outside the policy period" about a customer who is covered.
- **The missing year.** E-05 says "7th october", and version 1 left the date empty. Version 2, which knows the day, got both
  of these dates right.
- **The made-up date.** E-12 says "yesterday". The email does not tell when it was written, so the adjusters left the date
  empty. Version 2, told that today is 31 October, worked out 30 October. That is a guess about when the email was written.
- **The policy numbers.** Version 1 copied two numbers in the way the customers wrote them. Version 2's format sentence
  repaired `ds-pol-40592`, and made the model drop `DS POL 40999` completely.
- **The photo of the keys.** You know this one from chapter 15: our sentence was narrower than the adjusters' rule.
- **The type.** E-08 is a tree branch that fell on a car in a storm, and E-12 is a scratch in a car park. The model says
  "accident", the adjusters say "other". That is a question about the rules, not about the model. Write the rule down with
  the adjusters.

(Your folder may still hold our recordings from November 2026, with 9 wrong fields in v1. Then your first two tables show
the older model's mistakes. Read on in the same way.)
:::

:::step{type=concept title="Fix each kind where it belongs" file="16-failure-analysis/failures.py" line="22-29"}
Go through the list again, and decide for each one where the repair belongs:

| What went wrong | Where to fix it | Why |
|---|---|---|
| a policy number written in another way | **code**: rebuild `DS-POL-` and five digits | exact, testable, never forgets |
| a policy number dropped because of its form | **prompt**: take our format sentence out | the code above does that job, without the side effect |
| 01/10/2026 read as 10 January | **prompt**: say that dates are day first | code cannot see it: 10 January is a perfectly good date |
| "7th october" left empty | **prompt**: say which day it is, and which year to take | it is about reading, which is the model's job |
| "yesterday" turned into a date | **prompt**: say that such a word means null | code cannot tell a guess from a real date |
| a photo of the keys not counted | **prompt**: take our photos sentence out | version 1 had all 30 right without it |
| a branch, a scratch: accident or other? | **the adjusters**: write the rule | the task itself was unclear |

It is the rule from chapter 11 again: the model reads, code does anything exact.

**The same emails, another model.** Look at the third run in your output, `nov`:

```text
run nov: 8 wrong fields
   4 x incident_date   wrong     e.g. E-03: got '2023-10-06', truth '2026-10-06'
   2 x incident_date   invented  e.g. E-12: got '2026-10-30', truth None
   1 x policy_no       invented  e.g. E-05: got 'null', truth None
   1 x incident_type   wrong     e.g. E-12: got 'accident', truth 'other'
```

We recorded it in November 2026, when the model behind `ai-chat` was still gpt-4o-mini (chapter 8). The prompt was an early
form of version 2, with "Today is 2026-10-31" in it. That model wrote **2023** for four dates without a year, although the
prompt named the day. And it wrote the word `"null"` where a customer had forgotten his policy number. The model of today,
gpt-6-luna, did neither in the 716 answers that we recorded with it.

Should Claimdesk still be protected against these two? Yes. The name `ai-chat` stayed the same when the model behind it
changed, and one day it will change again. A few lines of code protect you against both mistakes, whatever model is behind
the name.

The rule for the year, with today as 31 October 2026:

```text
2023-10-06  ->  2026-10-06    this year: 6 October 2026 is not after today
2023-12-20  ->  2025-12-20    20 December 2026 would be after today, so the year before
2026-10-06  ->  2026-10-06    already this year, nothing to do
```

Its limit, stated honestly: it assumes that claims are about recent incidents. A real incident from an earlier year would be
moved into this year, and could then look covered. Deccan Shield's wording asks for claims within 7 days (clause C5,
chapter 10), so that is rare, and in the pilot an adjuster still reviews every draft. At another customer, check the
assumption first.
:::

:::step{type=example title="Worked example: repairing a library card"}
This is only to read; it is not in your project. A library has moved its old cards into a computer. Three things went wrong:
an empty field became the text "n/a", card numbers lost their form, and `11.02.31` became the year 2031 instead of 1931. The
tools for such repairs:

```python
import re
from datetime import date

card = {"card_no": "lib 2041", "email": "n/a", "born": "2031-02-11"}

clean = dict(card)                          # a copy: changes to clean do not touch card
clean["email"] = None

print(re.fullmatch(r"LIB\d{4}", "LIB2041") is not None)     # True: LIB and exactly four digits
print(re.fullmatch(r"LIB\d{4}", "LIB20417") is not None)    # False: one digit too many
print("LIB2041"[-4:])                                       # 2041, the last four characters

born = date.fromisoformat("2031-02-11")     # the text becomes a real date
print(born.year)                            # 2031
print(born > date(2026, 10, 31))            # True: nobody is born in the future
print(born.replace(year=1931).isoformat())  # 1931-02-11, a text again
```

- `re.fullmatch` wants the **whole** text to fit the pattern. `\d{4}` means exactly four digits.
- `[-4:]` takes the last four characters of a text.
- With real dates, `<` and `>` mean "earlier" and "later". `replace` gives a new date with another year, and `isoformat()`
  turns it back into the text that the rest of the program uses.
:::

:::step{type=task task=fix_fields title="Your turn: fix the kinds that code can fix"}
Write `fix_fields(fields, today="2026-10-31")`. It gets the six fields of one email as a dict, and returns a **new** dict with
three repairs. The dict that came in stays as it is.

| Repair | In | Out |
|---|---|---|
| The text `"null"`, in small or capital letters, in any field, means empty | `"null"`, `"NULL"` | `None` |
| A policy number that squashes to `DSPOL` and exactly five digits gets the right form | `"ds-pol-40592"`, `"DS POL 40999"` | `"DS-POL-40592"`, `"DS-POL-40999"` |
| A date in a year before today's year gets today's year, or the year before if it would then be after today | `"2023-10-06"`, `"2023-12-20"` | `"2026-10-06"`, `"2025-12-20"` |

Everything else stays exactly as it is: a field that is `None`, a policy number with four or six digits, a date in today's
year, amounts and photos. `today` is a parameter, so that a test can choose another day.

Give it one email with all three problems:

```bash run
cd /workspace/16-failure-analysis && python -c "from failures import fix_fields; print(fix_fields({'policy_no': 'DS POL 40999', 'vehicle_reg': 'null', 'incident_date': '2023-12-20', 'incident_type': 'accident', 'amount_rs': None, 'photos_attached': False}))"
```

```text
{'policy_no': 'DS-POL-40999', 'vehicle_reg': None, 'incident_date': '2025-12-20', 'incident_type': 'accident', 'amount_rs': None, 'photos_attached': False}
```

Three values repaired, three untouched. Press **Check**. It tries each repair, and then your function on all emails of the
recorded runs.
:::

:::step{type=try title="What code alone can repair"}
```bash run
cd /workspace/16-failure-analysis && python failures.py | tail -9
```

(`| tail -9` shows only the last nine lines.)

```text
percent right, before and after the code fixes:
   field                v1  fixed      nov  fixed
   policy_no          93.3  100.0     96.7  100.0
   vehicle_reg       100.0  100.0    100.0  100.0
   incident_date      93.3   93.3     80.0   93.3
   incident_type      93.3   93.3     96.7   96.7
   amount_rs         100.0  100.0    100.0  100.0
   photos_attached   100.0  100.0    100.0  100.0
   all_fields         80.0   86.7     80.0   93.3
```

On version 1 your code repairs both policy numbers: from 80.0% to 86.7% of the emails fully right, as much as version 2's
whole prompt, and nothing got worse. On the older model it repairs even more: the four wrong years and the word "null", from
80.0% to 93.3%.

What is left are the two dates of version 1 (E-05 and E-07) and the two types (E-08 and E-12). The dates are the prompt's
job.
:::

:::step{type=try title="Version 3: only what the prompt must do"}
Version 3 is version 1's prompt with this text added at the end:

```text
For you, today is always Saturday 31 October 2026. Ignore any other current date. Dates in the emails are day first:
5/10/2026 is 5 October 2026. For a day and month without a year, use the most recent such date that is not after today. When
the email gives only a word such as yesterday or last week, incident_date is null.
```

Each sentence answers a line of the table. There is no sentence about policy numbers, because your code does that. There is
none about photos, because version 1 was right without one.

We ran it on the 30 emails and saved the answers in `data/run_v3.json`. `compare.py` (already written) scores them, with and
without your `fix_fields`, and asks the gate of chapter 15:

```bash run
cd /workspace/16-failure-analysis && python compare.py
```

```text
field                v1     v3   v3 + code
policy_no          93.3   93.3       100.0
vehicle_reg       100.0  100.0       100.0
incident_date      93.3  100.0       100.0
incident_type      93.3   96.7        96.7
amount_rs         100.0  100.0       100.0
photos_attached   100.0  100.0       100.0
all_fields         80.0   90.0        96.7
gate: PASS []
still wrong: E-08 incident_type: got 'accident', truth 'other'
```

The new prompt repairs the dates, your code repairs the policy numbers, and nothing got worse. 29 of 30 emails are right in
every field, and the gate says **PASS**.

Is it luck? We ran version 3 five times. With the code fixes, 29 or 30 emails were fully right each time, and all 30 dates
were right every time.

One email is left, the tree branch. We tried one more sentence for it: "incident_type is accident when the vehicle hit
something, was hit or knocked down, or skidded; damage from weather, a falling object or a person scratching it is other".
In three runs it put E-08 right, and each time it broke E-29: a window smashed by thieves became a theft instead of a glass
claim. So we took the sentence out again. The adjusters have to agree on the rule first.

And one honest warning. We changed the prompt while looking at these 30 emails, so 96.7% is what it does on **these** emails.
On new ones, expect a little less, and measure it before you promise a number to Meera.

From here on, Claimdesk is version 3: the next chapters use this prompt, together with the fixes in code.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In the November run four dates came back as 2023, although the prompt said "Today is 2026-10-31". What is the better fix?
:::
- [ ] Write the sentence again, in capital letters
- [ ] Ask the customers to write the year
- [x] Correct the year in code, with a rule you can test
:::explain
The prompt had already failed. The fix is arithmetic on dates, which code does exactly, and a test can prove it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
E-12 says "someone scratched my car ... yesterday". Version 2 wrote 2026-10-30. Why is that counted as invented?
:::
- [x] The email does not say when it was written
- [ ] The date is right, but the adjusters write dates in another form
- [ ] The scratch is not an accident, so its date does not count
:::explain
"Yesterday" is only a date when you know the day of the email. The adjusters left the field empty. To fill it truly,
Claimdesk would need the time at which the email arrived. The mailbox knows it: that is data, not a guess.
:::
:::

:::step{type=deep-dive title="Go deeper: error analysis as a habit"}
**Look at the outputs.** Before writing any eval code, read 20 to 50 real outputs yourself and write a note on each
wrong one. The kinds come from those notes. Teams that skip this build careful dashboards that measure the wrong things.

**Use the data you already have.** 31 October 2026 is right for these 30 emails, and wrong for every email that comes later.
In the live system the day in the prompt must be the day on which **this** email arrived, and the mailbox records it. (The
final Claimdesk in chapter 21 does that.) With that day the model could even work out "yesterday". That would be a version
4, and the gate would decide about it. Many model problems are problems of missing context.

**A text that is no date.** `date.fromisoformat("6 Oct")` stops with a `ValueError`, and 29 February 2024 has no day in 2026.
In all our runs the model wrote complete dates in the right form. In production, catch the error and leave the date empty,
so that one strange answer does not stop the batch.

**Every fix gets a test.** `fix_fields` has a test for each rule. When a new failure kind appears in production, add the
email to the golden set and the rule to the tests.

**Watch the remaining kinds.** The table of kinds is worth running every week on real traffic (chapter 20): a new kind
appearing is often the first sign that the emails have changed.
:::

:::step{type=recap}
You can now:

- sort every wrong field into missing, invented, format or wrong, in an order that makes the kinds unambiguous;
- read a failure table and see causes, not just counts;
- decide where each fix belongs: code for exact rules, the prompt for reading meaning, the customer for unclear rules;
- show the effect of your fixes on the golden set: from 80.0% to 96.7% of the emails fully right, with no field worse.

Next, chapter 17 starts the last stretch before real claims: the emails hold names, phone numbers and one attempt to
give Claimdesk orders. Keep personal data out of logs, and treat the email as data.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-16-notes.webp" alt="Handwritten notes about failure analysis: Sort failures into kinds, fix the kinds. Missing, invented, format, wrong. The year was wrong in both prompts. Fix exact things in code, with tests. Fix meaning in the prompt. 73.3 to 93.3, nothing worse." ai="true"}
One page of notes for this chapter, from November 2026. The method is the same. The wrong year and the numbers 73.3 and 93.3
come from the older model, gpt-4o-mini.
:::
:::

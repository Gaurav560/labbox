:::step{type=story title="Everything, by Friday"}
On Wednesday you show Meera the inbox table: photos take 44.6% of the adjusters' email time. She likes it. Then the
requests begin.

"Can Claimdesk also handle car claims? And commercial vehicles? The branch claims are on paper, can it read those? And
the agents' WhatsApp messages?" By the end of the meeting, the project is "every claim, from every channel, for every
vehicle".

That project will not be finished in eight weeks. Worse, it will never be finished well enough to trust, because there
is no way to tell when it is done.

The most important skill an FDE has after discovery is **saying what is in, and what is out**, and turning "make it
better" into a goal that can be measured. In this chapter you choose the pilot's claims from the real data, and write
a goal that can be won or lost.

:::mission
Cut the customer's wish down to a pilot you can finish, and write a goal with a metric, a baseline, a target, a unit
and a date.
:::
:::

:::step{type=concept title="A pilot: small, real, and finishable"}
A **pilot** is a first version used on real work, but only a slice of it, with a fixed end date. It is not a demo
(which can use made-up data) and not the full product (which covers everything). It answers one question for the
customer: does this work here, on our cases, well enough to grow it?

A good pilot slice has three properties:

| Property | Why | Deccan Shield |
|---|---|---|
| Common | big enough that success matters | two-wheeler claims are the most numerous |
| Simple | the inputs are digital and alike | email, not paper or phone |
| Low risk | a mistake costs little while trust is built | Rs 50,000 or less |

Each property removes a reason to fail that has nothing to do with the model: scanning paper, reading WhatsApp, or an
expensive wrong decision in week two.

Why two-wheelers? Look at almost any road in Pune: scooters and motorcycles outnumber everything else, so they are the
largest group of claims at Deccan Shield too (135 of 240 last quarter), and each one is usually a small amount.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-pune-traffic.webp" alt="A busy road in Pune: a cement mixer truck and cars, with several people riding scooters and motorcycles alongside." credit="Ganesh Dhamodkar" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File:Mix_of_traffic_on_Pune_roads.jpg"}
Trucks, cars, autos and two-wheelers on Shankarsheth Road, Pune.
:::

Saying no is easier when the no has a reason and a date: "Car claims are in phase two, after the pilot has met its goal on
two-wheelers." People accept "not yet, because" far more easily than "no".

Check yourself: why is "email only" part of the pilot, when branch claims matter too? Branch claims arrive on paper,
which adds a whole scanning problem; email lets the pilot test the idea itself.
:::

:::step{type=concept title="Why the pilot does not start with the photos"}
Chapter 2 found that photos are the biggest pile. So why is the pilot not simply "check the photos"? Meera asks you the
same thing. Put the two ideas side by side:

| | Check the photos | Read the email, prepare the decision |
|---|---|---|
| What it needs | a model that judges pictures, and a written rule for which photo must show what | a model that reads text, and rules the adjusters already use |
| What exists today | no such rule: Sunil and Farah do not ask for the same photos | the emails, the policy database, the policy wording |
| When it is wrong | the customer is asked again for a photo they already sent | an adjuster sees a wrong draft and corrects it |
| What it improves | the minutes spent on an email | the days a claim waits |

The first idea attacks the bigger pile, but it cannot start: nobody can say yet what a good photo is, and you cannot test a
program against a rule that does not exist. The second idea can start on Monday, and it works on the number that hurts
Deccan Shield most, the 12.5 days.

So the decision is: the pilot reads the email and prepares the decision. Photos are not forgotten. For every claim the pilot
notes whether the email came with photos, so an adjuster can ask for them on the first day and not in the second week.
Meanwhile you collect the photo rules with the adjusters, for the next phase.

The biggest pile is where the value is. It is not always the place to begin. An FDE says that aloud, with the reason,
instead of quietly building something else.
:::

:::step{type=example title="Worked example: several conditions on one list"}
This is only to read; it is not in your project. Filtering a list of rows where every condition must hold:

```python
orders = [
    {"city": "Pune", "paid": "yes", "total": "450"},
    {"city": "Pune", "paid": "no", "total": "300"},
    {"city": "Nashik", "paid": "yes", "total": "900"},
    {"city": "Pune", "paid": "yes", "total": "500"},
]
small_pune = [
    o for o in orders
    if o["city"] == "Pune" and o["paid"] == "yes"
    and int(o["total"]) <= 500
]
print([o["total"] for o in small_pune])  # ['450', '500']
```

- A **list comprehension** builds a new list from the rows that pass the test after `if`.
- `and` means every condition must be true. One false condition drops the row.
- CSV values are always **strings**. `"500" <= "60"` compares text, letter by letter, and is wrong for amounts, so
  `int(o["total"])` turns the text into a number first.
- `<= 500` keeps the order for 500 itself; `< 500` would drop it. "Up to 500" and "under 500" are different pilots.
- The order of the rows stays the same, which keeps results easy to compare with the source.
:::

:::step{type=predict title="Guess first"}
:::question
The pilot is "two-wheelers, by email, for Rs 50,000 or less". Of Deccan Shield's 240 claims, 135 are two-wheelers and 71
are two-wheelers sent by email. How many do you expect in the pilot?
:::
- [ ] 135, all the two-wheelers
- [ ] 71, all the two-wheelers sent by email
- [x] Fewer than 71
:::explain
Every condition can only remove claims. The amount limit drops the two-wheeler email claims above Rs 50,000. Run it in
the next steps to see the exact number.
:::
:::

:::step{type=try title="An empty pilot"}
```bash run
cd /workspace/03-scoping && python scope.py
```

```text
all claims: 240, in the pilot: 0 (0%)
missing from the goal: nothing
missing from 'make claims faster': []
```

Two problems. The pilot has no claims (`pilot_slice` returns an empty list), and the goal checker says "make claims
faster" is missing nothing, as if a vague wish were a plan. You fix both in this chapter.
:::

:::step{type=task task=pilot_slice title="Your turn: choose the pilot's claims"}
Write `pilot_slice(claims)` in `scope.py`. It returns the claims of the pilot, in the order they came: **two-wheelers, sent by
email, for Rs 50,000 or less**. The rows come from the same file as in chapter 1, so every value is text.

| `vehicle` | `channel` | `amount_rs` | In the pilot? |
|---|---|---|---|
| `two-wheeler` | `email` | `"20000"` | yes |
| `two-wheeler` | `email` | `"50000"` | yes, "or less" includes 50,000 itself |
| `two-wheeler` | `email` | `"50500"` | no |
| `car` | `email` | `"20000"` | no |
| `two-wheeler` | `branch` | `"20000"` | no |

Run the report to see how many of the 240 claims are left:

```bash run
cd /workspace/03-scoping && python scope.py
```

```text
all claims: 240, in the pilot: 57 (24%)
...
```

If you get 0, compare one row of the file with your conditions, letter by letter. `head -2 data/claims_2026_q3.csv` shows the
names of the columns and the first row. Press **Check**. It tries the five rows above first, then the real export.
:::

:::step{type=history title="SMART goals"}
:::before{title="Before: goals nobody could check"}
Companies have always set goals. Many of them sounded good and could not be checked: "improve customer service",
"increase efficiency". A year later nobody could say whether they had been met, so nothing was learned.
:::

In November 1981, George T. Doran, a consultant and former director of planning at a power company in Washington, wrote
a short article in the journal *Management Review* called "There's a S.M.A.R.T. way to write management's goals and
objectives". He proposed that a good objective is **Specific, Measurable, Assignable, Realistic and Time-related**.

Over the years, people changed some of the letters (Assignable often became Achievable, Realistic became Relevant), but
the idea stayed: a goal you cannot measure and date is not a goal.

:::solved
A goal written so that, on a known date, anyone can check whether it was met.
:::

:::timeline
- **1981** Doran's "S.M.A.R.T." article appears in Management Review.
- **1990s** SMART goals spread through management training and public sector planning.
- **Today** The same idea appears in AI projects as "success criteria" agreed before a pilot starts.
:::

:::funfact
Doran's article fills only two pages of the magazine, 35 and 36. It became one of the most repeated ideas in management.
:::
:::

:::step{type=concept title="A goal you can win or lose" file="03-scoping/scope.py" line="11-17"}
"Make claims faster" cannot fail, so it cannot succeed either. Turn it into five parts:

```python
GOAL = {
    "metric": "days to decide a two-wheeler email claim",
    "baseline": 12.2,
    "target": 5,
    "unit": "days",
    "by": "2026-12-31",
}
```

- **metric**: exactly what is measured, in words everyone agrees on.
- **baseline**: its value today, as a number. We measured it with chapter 1's `days_to_decide` on the 57 pilot claims:
  **12.2 days** (a little faster than the 12.5 days of all claims, as you would expect for small, simple ones).
- **target**: the number that means success.
- **unit**: days, hours, percent. "5" alone could mean anything.
- **by**: the date on which it is checked.

The baseline and target must be **numbers**, not words like "about 12" or "much less", or nobody can compare them later.
Agree this goal in writing with Meera before you build anything. It protects both of you: she knows what she is getting,
and you know when you are done.
:::

:::step{type=task task=measurable_goal title="Your turn: a goal you can win or lose"}
Write `missing_parts(goal)`. It returns the names of the parts that a goal still lacks, in the order of `PARTS`. A part is
missing when the goal does not have it, or has nothing in it (`None` or `""`).

| Goal | `missing_parts` gives | Why |
|---|---|---|
| `GOAL` | `[]` | all five parts are there |
| `{"metric": "make claims faster"}` | `["baseline", "target", "unit", "by"]` | only a wish |
| all five, but the baseline is `"about 12"` and the target `"much less"` | `["baseline", "target"]` | words cannot be compared: both must be numbers |
| all five, but the metric is `""` and the baseline is `0` | `["metric"]` | 0 is a real number, not an empty value |

The last row is a small trap: in Python, `0`, `None` and `""` all count as false, so a plain `if not value` says that a
baseline of 0 is missing. `isinstance(value, (int, float))` tells you whether a value is a number.

Try the last two rows with your own code. `{**GOAL, 'baseline': 0}` is a copy of `GOAL` with one part changed:

```bash run
cd /workspace/03-scoping && python -c "from scope import *; print(missing_parts({**GOAL, 'baseline': 'about 12', 'target': 'much less'})); print(missing_parts({**GOAL, 'metric': '', 'baseline': 0}))"
```

```text
['baseline', 'target']
['metric']
```

Press **Check**.
:::

:::step{type=try title="The pilot and its goal"}
```bash run
cd /workspace/03-scoping && python scope.py
```

```text
all claims: 240, in the pilot: 57 (24%)
missing from the goal: nothing
missing from 'make claims faster': ['baseline', 'target', 'unit', 'by']
```

**57 claims**, almost a quarter of Deccan Shield's claims: small enough to finish, real enough to matter. We also added up the
money: these 57 claims ask for Rs 15,49,000 of the Rs 1,86,90,500 claimed in the quarter, about **8%**. (India groups the
digits like this: the last three, then pairs. 15,49,000 is the same number as 1,549,000.) If something goes wrong early, it
goes wrong on the small amounts.

And the work? With chapter 1's `adjuster_hours`, these 57 claims cost 2.6 adjuster hours a week. If the pilot halved that, it
would save a little more than one hour a week. That is why the goal is written in **days** and not in hours: the days are
what Deccan Shield's customers feel, and what the pilot can really change.

And "make claims faster" is now visibly missing four of five parts, which is exactly what you will tell Meera, kindly,
with the full goal next to it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Meera asks to add car claims to the pilot. What is the best answer?
:::
- [x] Not yet: cars come in phase two, when two-wheelers have met the goal
- [ ] Yes: it is only one more condition in the code
- [ ] No: car claims are not important enough for a system
:::explain
The code change is small; the risk is not, because cars bring bigger amounts and more checks. A "not yet, because" with a
date keeps the pilot finishable and the customer on your side.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which of these is a goal you can win or lose?
:::
- [ ] Claims will be decided much faster with the help of AI
- [x] Two-wheeler email claims: from 12.2 days to 5 by 31 December 2026
- [ ] Reduce the average time per claim as much as possible in the next quarter
:::explain
This one has a metric, a baseline, a target, a unit and a date, so on 31 December anyone can check it. "Much faster" and "as
much as possible" have no number: nobody can say later whether they were reached.
:::
:::

:::step{type=deep-dive title="Go deeper: scope documents in real engagements"}
**The one-page scope.** FDEs usually write a page the customer signs: the problem (with the baseline), what is in, what
is out (and when it might come in), the success criteria, the data and systems needed, and who decides. Writing "out of
scope" down is as important as writing "in scope".

**More than one criterion.** A pilot that is fast but wrong is worse than the old process. Real success criteria pair
speed with quality, for example "and no more than 2% of decisions reversed on review". You will measure quality from
Part 4 on.

**A map of the people.** Write down who decides, who can stop you, and what each of them wants. It explains most of the surprises that
come later. For Deccan Shield it would look like this:

| Who | Wants | Can stop |
|---|---|---|
| Meera, head of claims | fewer days, fewer complaints | the project: she sets the goal |
| Sunil and Farah, adjusters | less routine work, no new kind of trouble | its use: a draft that they do not trust is ignored |
| Priya, IT lead | no leak, and no call at night | the data: nothing leaves without her yes |
| Rahul, database administrator | a database that nobody breaks | the access |
| The head of finance | a result in rupees | the rollout after the pilot |

You have not met Priya, Rahul and the head of finance yet, and all three can say no in week six. So talk to them in week one.

**Guardrails on scope.** Agree how changes are handled: a new request is written down, sized, and either swaps with
something in scope or waits for the next phase.

**Exit criteria.** Also agree what happens if the pilot misses its target: stop, change approach, or extend. Deciding
this in advance keeps the end of the pilot calm.
:::

:::step{type=recap}
You can now:

- choose a pilot slice that is common, simple and low risk, from the customer's real data;
- explain, with a reason, why the biggest pile is not always the place to begin;
- filter records on several conditions, with numbers compared as numbers;
- write a SMART goal with a metric, a baseline, a target, a unit and a date;
- say "not yet, because" to scope that does not fit, and offer a later phase.

That closes Part 1. You know the problem (12.5 days), where the time goes (photos, 44.6%), and what the pilot is (57
two-wheeler email claims, 12.2 days to 5). Next, chapter 4: the customer's real data, which is never as clean as the
export you were given this week.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-03-notes.webp" alt="Handwritten notes about scoping a pilot: A pilot is a small slice of real work. Pick a slice that is common, simple, low risk. Compare amounts as numbers, not text. A goal needs metric, baseline, target, unit, date. Pilot goal: 12.2 days down to 5 days. Say 'not yet, because' to extra scope." ai="true"}
One page of notes for this chapter.
:::
:::

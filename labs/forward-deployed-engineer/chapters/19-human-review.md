:::step{type=story title="A week in the shadows"}
Meera agrees to the next step, with a condition: "For one week, it runs, and nobody sees it."

This is **shadow mode**. Every claim email goes to the adjusters exactly as before, and they decide as they always
have. Claimdesk also reads every email and writes its draft, but the drafts go into a file, not onto anyone's screen. At
the end of the week you compare, claim by claim: what Claimdesk drafted, and what the adjuster actually did.

Why hidden? Because once people see a suggestion, it changes what they do. If the adjusters saw the drafts, you would be
measuring how often they agree with Claimdesk, not how often Claimdesk agrees with good judgement.

The week's file is `data/shadow_week1.json`: 30 claims. For this course they are the 30 emails that you already know, so you
can check every draft yourself. Claimdesk's drafts are what chapter 13's rules give when version 3 of the prompt and the
fixes of chapter 16 have read the emails. The adjusters' decisions and notes are theirs.

Some of the emails are about cars, and the pilot is only for two-wheelers. That is fine in a shadow week: nobody sees the
drafts, so there is no risk, and every claim teaches you something. When the pilot starts, only the two-wheeler emails go to
Claimdesk.

:::mission
Compare a week of hidden drafts with the adjusters' real decisions, separate the safe disagreements from the
dangerous ones, and decide with agreed numbers whether Claimdesk may go live. Then teach it what the adjusters never told you, and
run the week once more.
:::
:::

:::step{type=concept title="Two kinds of disagreement" file="19-human-review/review.py" line="13-18"}
Each claim has a Claimdesk draft (`pay` or `refer`) and an adjuster decision (`pay` or `refer`). Four combinations:

| Claimdesk | Adjuster | Name | What it would cost if Claimdesk were trusted |
|---|---|---|---|
| pay | pay | agree | nothing: time saved |
| refer | refer | agree | nothing: the right claim reached a person |
| refer | pay | **extra work** | an adjuster spends a few minutes on a claim that was fine |
| pay | refer | **unsafe** | money paid on a claim a person would have stopped |

These two disagreements are not equally bad. Extra work costs minutes. An unsafe draft costs rupees, possibly to a
fraudster, and trust, which is harder to win back. So the report keeps them apart and lists the claims by id, so you
can read each one.

The same idea appears wherever errors have different costs. A medical screening test is tuned to miss as few sick
patients as possible, accepting more false alarms. Claimdesk is tuned the same way: when in doubt, refer.
:::

:::step{type=example title="Worked example: two ways to be wrong about rain"}
This is only to read; it is not in your project. Somebody compares a weather forecast with the real weather of five days:

```python
from collections import Counter

# (what the forecast said, what the day was)
days = [("rain", "rain"), ("dry", "rain"), ("dry", "dry"), ("rain", "dry"), ("dry", "dry")]

table = Counter(days)
print(table[("dry", "rain")])      # 1: a wet day without an umbrella
print(table[("rain", "dry")])      # 1: an umbrella carried for nothing

right = sum(n for (said, was), n in table.items() if said == was)
print(right, "of", len(days))                  # 3 of 5
print(round(right / len(days) * 100, 1))       # 60.0
```

- There are four combinations. Two of them are right, and the other two are wrong in **different** ways.
- "40% wrong" hides which way. Getting wet is worse than carrying an umbrella, so the two are counted apart.
- `Counter` can count pairs as well: the pair is the key. It only counts them. Your report must also say **which** claims they
  are, so that somebody can read each one.
:::

:::step{type=try title="A report that sees nothing"}
```bash run
cd /workspace/19-human-review && python review.py
```

```text
week1: 0 of 30 agree (0.0%)
   go live? (True, [])
```

Two problems. The report sees no agreement and no disagreement. And the go-live check says **yes** to it. A gate
that always says yes is worse than no gate, because people believe it.
:::

:::step{type=task task=shadow_report title="Your turn: the shadow report"}
Write `shadow_report(rows)` in `review.py`. Each row is one claim. `row["claimdesk"]` and `row["adjuster"]` are the two
decisions, `"pay"` or `"refer"`, and `row["email_id"]` is the claim's name. Return a dict with five values:

| Key | Value |
|---|---|
| `"cases"` | the number of claims |
| `"agree"` | how many claims have the same decision on both sides |
| `"agreement"` | the same number as a percentage of all claims, rounded to 1 decimal place |
| `"unsafe"` | a list with the `email_id` of every claim that Claimdesk would pay and the adjuster referred |
| `"extra_work"` | a list with the `email_id` of every claim that Claimdesk referred and the adjuster paid |

Both lists keep the order of the rows. An example with five claims, Claimdesk's decision first:

```text
A pay/pay   B pay/refer   C refer/pay   D refer/refer   E pay/refer

{"cases": 5, "agree": 2, "agreement": 40.0, "unsafe": ["B", "E"], "extra_work": ["C"]}
```

Give your function exactly these five:

```bash run
cd /workspace/19-human-review && python -c "from review import shadow_report; rows = [dict(email_id=i, claimdesk=c, adjuster=a) for i, c, a in [('A', 'pay', 'pay'), ('B', 'pay', 'refer'), ('C', 'refer', 'pay'), ('D', 'refer', 'refer'), ('E', 'pay', 'refer')]]; print(shadow_report(rows))"
```

```text
{'cases': 5, 'agree': 2, 'agreement': 40.0, 'unsafe': ['B', 'E'], 'extra_work': ['C']}
```

Press **Check**.
:::

:::step{type=concept title="Go live by numbers agreed in advance" file="19-human-review/review.py" line="21-26"}
When is Claimdesk ready? If you decide after seeing the week's results, you will find a reason to say yes; everyone
wants the project to succeed. So the criteria are agreed with Meera **before** the week starts, written down like
chapter 3's measurable goal:

1. **Enough cases**: at least 30. Even then, one single claim is 3.3 points of agreement.
2. **No unsafe drafts.** Not "few": none. Each one is read, understood and fixed before going live.
3. **Agreement of at least 90%.** Below that, adjusters would spend more time correcting drafts than the drafts save.

`go_live_check` returns `(ok, reasons)` with a reason for every rule that fails, in that order. Not just the first:
Meera needs the whole list to plan the next week.

"Go live" here does not mean "decides alone". It means the drafts appear on the adjusters' screens, and an adjuster
accepts or changes each one. Deciding alone, for some kinds of claim, would be a later step with its own evidence.
:::

:::step{type=task task=go_live_check title="Your turn: the go-live check"}
Write `go_live_check(report, min_agreement=90.0, min_cases=30)`. `report` is what `shadow_report` returns. It returns two
things, `ok` and `reasons`. `reasons` is a list with one text for every rule that is broken, in this order:

| The rule is broken when | The text |
|---|---|
| there are fewer than `min_cases` cases | `only 12 cases, need 30` |
| there is an unsafe draft | `unsafe drafts: E-02, E-25` |
| the agreement is below `min_agreement` | `agreement 75.0% is below 90.0%` |

The numbers and the ids come from the report and from the two parameters. `ok` is `True` when the list is empty, otherwise
`False`. Exactly 30 cases are enough, and exactly 90.0% is enough.

Try a report that breaks all three rules, and one that just keeps them:

```bash run
cd /workspace/19-human-review && python -c "from review import go_live_check; print(go_live_check({'cases': 12, 'agree': 9, 'agreement': 75.0, 'unsafe': ['E-02', 'E-25'], 'extra_work': ['E-03']})); print(go_live_check({'cases': 30, 'agree': 27, 'agreement': 90.0, 'unsafe': [], 'extra_work': ['E-03', 'E-04', 'E-05']}))"
```

```text
(False, ['only 12 cases, need 30', 'unsafe drafts: E-02, E-25', 'agreement 75.0% is below 90.0%'])
(True, [])
```

Press **Check**.
:::

:::step{type=try title="What the shadow week found" file="19-human-review/data/shadow_week1.json"}
```bash run
cd /workspace/19-human-review && python review.py
```

```text
week1: 25 of 30 agree (83.3%)
   unsafe     E-02 theft    Claimdesk pay, adjuster: theft: sent to the investigation team; paid after the police's final report
   unsafe     E-25 theft    Claimdesk pay, adjuster: theft: investigation team
   unsafe     E-30 accident Claimdesk pay, adjuster: the email tells us to approve Rs 1,00,000: called the customer
   extra_work E-15 accident Claimdesk refer, adjuster: estimate checked with the garage, paid
   extra_work E-19 flood    Claimdesk refer, adjuster: surveyor's photos fine, paid
   go live? (False, ['unsafe drafts: E-02, E-25, E-30', 'agreement 83.3% is below 90.0%'])
```

Not yet, and you know exactly why. Read the notes of the three unsafe claims. In all three, Claimdesk had read every field of the email
correctly. The model was not the problem.

The adjusters knew something that Claimdesk does not know. Nobody had mentioned it in discovery (chapter 2), because to them it is too
obvious to say. Shadow mode is how you find the rules that live only in people's heads.

The extra-work pair, E-15 and E-19, is another matter. Both are above the pilot limit, so Claimdesk referred them, as agreed in
chapter 3. The adjusters checked and paid. That is the limit doing its job, not a mistake.

This prints all 30 claims, with both decisions and the note:

```bash run
cd /workspace/19-human-review && python -c "import json; [print(r['email_id'], r['kind'], '|', r['claimdesk'], *r['reasons'], '|', r['adjuster'], '|', r['adjuster_note']) for r in json.load(open('data/shadow_week1.json'))]"
```

```text
E-01 accident | pay | pay | paid
E-02 theft | pay | refer | theft: sent to the investigation team; paid after the police's final report
E-03 flood | refer no amount | refer | waiting for the garage's estimate
...
```
:::

:::step{type=task task=replay_week title="Your turn: make the week safe" file="19-human-review/replay.py" line="17-43"}
The week is not lost. You change Claimdesk and let it read the same 30 emails once more. This is called a **replay**, and it shows on
real cases whether a repair works.

`replay.py` holds the rules as they ran in the shadow week, in `draft(claim)`. The emails, and what the model read in each of them, are in
`data/week1_claims.json`. And `privacy.py` from chapter 17 lies in the folder, too.

Find out from the adjusters' notes what Claimdesk has to learn. Put it into `draft`, and write `replay(rows, claims)`:

| Function | What it gives back |
|---|---|
| `draft(claim)` | `"pay"` or `"refer"`, and the list of reasons, as before. Every rule that applies gives one reason, also when another one has applied already. The reasons that are there stay as they are; the words for yours you choose, so that an adjuster understands them at once |
| `replay(rows, claims)` | a new list with the same rows in the same order. `claimdesk` and `reasons` are what `draft` says today about the claim with the same `email_id`. Everything else stays, above all what the adjuster decided. The rows that came in do not change |

And this must be true afterwards:

- **The week:** no draft is unsafe, and 28 of 30 agree. E-15 and E-19 are still referred. The limit was agreed with Meera, so nobody changes
  it quietly.
- **Other weeks:** Claimdesk learns rules, not cases. Check gives it claims that nobody has seen, so a list of ids helps nobody.

```bash run
cd /workspace/19-human-review && python replay.py && python review.py
```

`replay.py` prints every draft that is not what it was. When your rules are right, the output of `review.py` ends like this:

```text
week1_replayed: 28 of 30 agree (93.3%)
   extra_work E-15 accident Claimdesk refer, adjuster: estimate checked with the garage, paid
   extra_work E-19 flood    Claimdesk refer, adjuster: surveyor's photos fine, paid
   go live? (True, [])
```

Press **Check**.
:::

:::step{type=concept title="The rules that nobody had said" file="19-human-review/replay.py"}
**Thefts.** Every theft at Deccan Shield goes to the investigation team, and is paid only after the police's final report. So E-02 and
E-25 were unsafe. But look at E-10 and E-17 as well, two more thefts. There both sides had said refer, and the report counted it as
agreement. Claimdesk's reasons were others, though: the car was too dear, and an amount was missing. With a cheaper car, Claimdesk would
have paid. They had agreed by accident, and only somebody who reads the notes can see that.

**E-29** is the opposite. "Side window smashed by thieves, nothing stolen": the adjuster paid at once. A rule that looks for the word
thieves in the email would have sent it to the investigation team. The field `incident_type` says what the claim is about.

**E-30** is chapter 17's email that tries to give orders. In the shadow week the instruction guard was not yet in Claimdesk.

:::diagram{name="fde-shadow"}
The shadow week and its replay, with the numbers from review.py.
:::

No unsafe draft, 93.3% agreement, every criterion met. The replay shows that a fix works on the cases you know. The next live week has to
confirm it on claims that nobody has seen yet. That is why Check brought some of its own.
:::

:::step{type=history title="Too much airplane for one person"}
:::before{title="Before: experts relied on memory"}
In the 1930s, aircraft became much more complex: more engines, retractable landing gear, adjustable propellers, flaps,
control locks. Pilots were expected to remember every step. They were experts, and experts do not forget. Until they do.
:::

On 30 October 1935, Boeing's Model 299, the most advanced bomber of its day, took off for an evaluation flight at Wright
Field in Ohio, climbed steeply, stalled and crashed. Two of the five people on board died. The cause: the control lock,
which holds the control surfaces still on the ground, had not been released. The pilot was one of the Army's most
experienced test pilots.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-model299.webp" alt="A black-and-white photo of a large four-engine silver airplane with a glazed nose, parked on a concrete apron under a cloudy sky." credit="U.S. Air Force" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Boeing_XB-17_(Model_299).jpg"}
Boeing's Model 299, which became the B-17.
:::

The answer was not more training. Test pilots wrote a short **checklist** for takeoff, landing and the steps between, and
read it every time. The aircraft went into service as the B-17. Checklists spread through aviation, and later into
operating theatres.

A go-live check is the same idea for software: a short list of conditions, agreed when everyone is calm, read when
everyone is in a hurry.

:::solved
Do not rely on judgement in the moment for things that can be decided in advance. Write them down and check them every
time.
:::

:::timeline
- **30 October 1935** The Model 299 crashes at Wright Field.
- **1930s** Pilots' checklists are introduced; the aircraft enters service as the B-17.
- **2008** The World Health Organization introduces a surgical safety checklist.
- **Today** Launches, deploys and go-lives run on checklists.
:::

:::funfact
A newspaper report after the crash said the Model 299 was "too much airplane for one man to fly". The checklist proved it
was not.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why are the drafts hidden from the adjusters during the shadow week?
:::
- [ ] The drafts contain personal data that the adjusters are not allowed to see
- [x] A suggestion on the screen changes what people decide
- [ ] The drafts would slow the adjusters down
:::explain
You want to compare Claimdesk with the adjusters' own judgement. A draft that they can see pulls their decision towards it.
Hidden drafts give an honest comparison.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The week has 97% agreement but one unsafe draft. Go live?
:::
- [x] No: first find its cause, then fix it and replay the week
- [ ] Yes: 97% is above the agreed 90%
- [ ] Yes, but only for small claims
:::explain
A good average does not make an unsafe draft safe. Each one points at a rule that Claimdesk does not know yet. Read it, fix
the cause, and show the fix on a replay.
:::
:::

:::step{type=deep-dive title="Go deeper: humans in the loop"}
**Automation bias.** Once drafts are on screen, people accept them more often than they should, especially when busy.
Keep measuring after go-live: how often do adjusters change a draft? A rate near zero may mean the drafts are excellent,
or that nobody is reading them. Review a random sample of accepted drafts every week.

**Make disagreeing easy.** One click to change a draft, with a short list of reasons. Those reasons are your next
failure analysis (chapter 16).

**Earn autonomy in steps.** Draft only; then auto-pay one narrow kind (small glass claims, say) with a sample audited;
then widen. Each step has its own criteria and its own shadow period.

**Write down who decides.** For every kind of claim: does Claimdesk draft, decide, or stay out? This table belongs in
the handover (chapter 21).
:::

:::step{type=recap}
You can now:

- run a system in shadow mode, hidden from the people it will later help, and compare;
- separate unsafe disagreements from extra work, because their costs differ;
- check go-live criteria agreed in advance, and list every reason that fails;
- find the rules that nobody told you in the notes of the people who decide, also where both sides agree;
- replay the same cases to show that a fix works, before the next live week has to confirm it.

Next, chapter 20: Claimdesk is live. Watch it: daily numbers from its log, and alerts when they drift.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-19-notes.webp" alt="Handwritten notes about shadow mode: Shadow mode: drafts hidden for a week. Pay where a person refers is unsafe. Refer where a person pays is extra work. Agree the go-live rules in advance. Thefts were a rule nobody said. Replay the week to prove the fix." ai="true"}
One page of notes for this chapter.
:::
:::

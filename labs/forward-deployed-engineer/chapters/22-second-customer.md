:::step{type=story title="\"Can we have it too?\""}
February 2027. Word travels between insurers too. Konkan Mutual, a smaller motor insurer on the coast, has heard about
Claimdesk and wants it. Their head of claims sends a sample: the export of one day in November, ten claims,
`data/konkan_claims.csv`.

Open it, and the first surprise is what is **not** there: no emails. Konkan's customers file claims through a web form,
so every claim already arrives as columns:

```text
Claim No,Policy Ref,Vehicle,Loss Date,Cause,Estimate,Photos
KC-1001,KM/26/004512,MH-04-AB-1234,03-11-2026,ACC,"12,500.00",Y
KC-1002,km/26/004519,mh 04 cd 5678,04-11-2026,THF,"28,000.00",Y
```

Konkan does not need a model to read its claims at all. It needs everything **after** the reading: the policy check, the
rules, the reasons, the drafts, the monitoring, the handover. And its rules differ: a lower limit (Rs 30,000), fires
always go to a surveyor as well as thefts, and their policy numbers look like `KM/26/004512`.

This is the moment that decides whether an FDE built a **project** or the beginning of a **product**. A project is
copied and edited for each customer, and after five customers there are five Claimdesks, each with its own bugs. A
product has one core, and a small, separate piece per customer.

:::mission
Split Claimdesk into what every customer shares and what is theirs: an adapter that turns Konkan's export into
Claimdesk's fields, and rules that take their numbers from a per-customer config. Then find out whether the goal of chapter 3
was reached, and write the one page that Deccan Shield's board will read.
:::
:::

:::step{type=concept title="What was Deccan Shield's, and what is Claimdesk" file="22-second-customer/product.py" line="8-11"}
Go through Claimdesk part by part and ask: "would Konkan need this exactly as it is?"

| Part | Shared, configured, or theirs? | For Konkan |
|---|---|---|
| Reading claims | **theirs**: an adapter per input | Deccan: the model reads emails. Konkan: `from_konkan` reads CSV columns |
| The six fields (`ClaimFields`) | **shared**: the common shape | the same |
| The checks (policy, registration, period, amount) | **shared** | the same code |
| The limit, the always-refer kinds, the policy number format | **configured** | `KONKAN = {...}` |
| Reasons and drafts | **shared** | the same |
| Golden set, evals, smoke test, monitoring | **shared** method, their own cases | Konkan's adjusters write a golden set |
| The theft rule | Deccan's discovery, now **configured** | fire joins theft |
| The instruction guard | **shared**, wherever customers write free text | not needed: a web form with columns has no free text |

The key move is the **common shape**. Everything after reading works on six fields. Deccan Shield's emails reach that
shape through the model; Konkan's CSV reaches it through a few lines of code. Neither the rules nor anything after them can
tell the difference.

This pattern has a name in software design: an **adapter** (sometimes "ports and adapters") translates an outside format
into the shape the core expects, so the core never changes for a new source.
:::

:::step{type=example title="Worked example: cleaning the columns of a library's list"}
This is only to read; it is not in your project. One row of a library's export, and one way to clean each kind of column:

```python
import re

row = {"Card": " lib-0042 ", "Email": "", "Due": "21/03/2027", "Phone": "020-2612 3456", "Fine": "1,250.40", "Renewed": "N"}

print(row["Card"].strip().upper())            # LIB-0042
print(row["Email"].strip() or None)           # None

day, month, year = row["Due"].split("/")
print(f"{year}-{month}-{day}")                # 2027-03-21

print(re.sub(r"\D", "", row["Phone"]))        # 02026123456

fine = row["Fine"].replace(",", "")
print(round(float(fine)))                     # 1250

print(row["Renewed"] == "Y")                  # False
```

- `strip()` removes the spaces around a text. An empty text counts as false, so `... or None` turns it into `None`.
- A date as `YYYY-MM-DD` sorts and compares correctly as plain text. `21/03/2027` does not.
- `re.sub(pattern, "", text)` removes everything that matches the pattern. `\D` means "not a digit". Square brackets with a `^`
  build your own "not": `[^0-9]` means the same.
- `float("1,250.40")` fails because of the comma. `round` with one value gives a whole number, an `int`.
- An empty column needs care: `"".split("/")` does not give three parts, and `float("")` raises an error. Ask first whether
  there is anything in it.
:::

:::step{type=predict title="Guess first"}
:::question
Konkan's row KC-1002 has `km/26/004519` and `mh 04 cd 5678`. What should the adapter do with them?
:::
- [ ] Leave them as they are: the customer typed them
- [x] Write them in the core's form: `KM/26/004519`, `MH04CD5678`
- [ ] Refer the claim: the number has the wrong form
:::explain
The rules compare texts exactly, so small letters or spaces would look like another policy or another vehicle. An adapter brings
the values into one form at the edge (this is called **normalising**). Then the core can stay strict.
:::
:::

:::step{type=try title="Ten claims, all paid"}
```bash run
cd /workspace/22-second-customer && python product.py
```

```text
Konkan Mutual: 10 claims from the November export
   KC-1001 pay    []
   KC-1002 pay    []
   KC-1003 pay    []
...
Deccan Shield: the golden set's 30 claims, same rules code: {'pay': 30, 'refer': 0}
```

Every claim "pay", including a theft, a fire and one with no policy number. The adapter passes raw text through, and the
rules return no reasons. This is what copying a project to a new customer without thinking looks like.
:::

:::step{type=task task=from_konkan title="Your turn: Konkan's adapter"}
Write `from_konkan(row)` in `product.py`. `row` is one line of Konkan's file: a dict with the names of the columns, and every value
is text. Return Claimdesk's six fields:

| Field | Column | In the file | In the field |
|---|---|---|---|
| `policy_no` | `Policy Ref` | ` km/26/004519 ` | `"KM/26/004519"`: no spaces around it, capitals |
| `vehicle_reg` | `Vehicle` | `mh 04 cd-5678` | `"MH04CD5678"`: only letters and digits, capitals |
| `incident_date` | `Loss Date` | `04-11-2026` | `"2026-11-04"` |
| `incident_type` | `Cause` | `THF` | `"theft"`: `CODES` holds the five codes |
| `amount_rs` | `Estimate` | `4,999.60` | `5000`: whole rupees, rounded, an `int` |
| `photos_attached` | `Photos` | `Y` | `True` |

- When a column is empty, the field is `None`. Only `photos_attached` is never `None`: everything but `Y` is `False`.
- A code that is not in `CODES`, such as `VAN`, is `"other"`.

Give your adapter the row of the table:

```bash run
cd /workspace/22-second-customer && python -c "from product import *; print(from_konkan({'Policy Ref': ' km/26/004519 ', 'Vehicle': 'mh 04 cd-5678', 'Loss Date': '04-11-2026', 'Cause': 'THF', 'Estimate': '4,999.60', 'Photos': 'Y'}))"
```

```text
{'policy_no': 'KM/26/004519', 'vehicle_reg': 'MH04CD5678', 'incident_date': '2026-11-04', 'incident_type': 'theft', 'amount_rs': 5000, 'photos_attached': True}
```

And a row in which almost everything is missing:

```bash run
cd /workspace/22-second-customer && python -c "from product import *; print(from_konkan({'Policy Ref': '', 'Vehicle': '', 'Loss Date': '', 'Cause': 'VAN', 'Estimate': '', 'Photos': ''}))"
```

```text
{'policy_no': None, 'vehicle_reg': None, 'incident_date': None, 'incident_type': 'other', 'amount_rs': None, 'photos_attached': False}
```

Press **Check**.
:::

:::step{type=concept title="Rules that read their numbers from config" file="22-second-customer/product.py" line="24-31"}
Chapter 13's rules had Deccan Shield inside them: `PILOT_LIMIT_RS = 50000`, and chapter 19 added "theft" by hand. For
two customers, the rules stay the same code and the differences move into a **config** (short for configuration): the settings
of one customer, in one place.

```python
DECCAN = {"pilot_limit_rs": 50000, "always_refer": ["theft"],         "policy_pattern": r"DS-POL-\d{5}"}
KONKAN = {"pilot_limit_rs": 30000, "always_refer": ["theft", "fire"], "policy_pattern": r"KM/\d{2}/\d{6}"}
```

`policy_pattern` says how a policy number of this customer looks. `KM/\d{2}/\d{6}` means: `KM/`, two digits, `/`, six digits.

`rules(fields, policy, config)` also gets the claim's policy, a small dict from Konkan's or Deccan's system. It is `None` when
there is no such policy:

```python
{"vehicle_reg": "MH04CD5678", "start_date": "2026-04-01", "end_date": "2027-03-31"}
```

There are eight possible reasons. They are checked in this order:

| Step | The reason | When |
|---|---|---|
| 1 | `no policy number` | the claim has none |
| 1 | `policy number not in the expected format` | it has one, but it does not fit `policy_pattern` |
| 1 | `unknown policy` | the form is right, but `policy` is `None` |
| 2 | `registration does not match the policy` | both are known, and they differ |
| 2 | `incident outside the policy period` | the date is known, and it is before `start_date` or after `end_date` |
| 3 | `no amount` | the claim has none |
| 3 | `above the pilot limit` | the amount is more than `pilot_limit_rs` |
| 4 | `fire: always referred` | the kind of incident is in `always_refer`; the text begins with the kind |

Steps 1 and 3 give one reason at most. Step 2 needs a policy. **What is unknown is not compared.** Two of Deccan Shield's 30
golden claims, E-12 and E-24, have no date. Nobody can say that they are outside the policy period, so there is no reason to
write (chapter 13 did the same).

The format check is new, and it comes from Konkan's data: `KM/26/04577` has five digits where six belong. Looking it up
would find nothing and say "unknown policy", which sends an adjuster looking for a policy that may exist. "Not in the
expected format" tells them that it is a typing mistake.

A config is not code. It can be shown to Konkan's head of claims and confirmed line by line: "your limit is 30,000; fire
and theft always go to a person; is that right?" That conversation is much harder to have about an `if` statement.
:::

:::step{type=example title="Worked example: one fee rule for two libraries"}
This is only to read; it is not in your project. Two libraries lend books, with other limits and other fees:

```python
import re

CITY = {"free_days": 14, "fee_rs_per_day": 2, "card_pattern": r"LIB-\d{4}"}
SCHOOL = {"free_days": 7, "fee_rs_per_day": 0, "card_pattern": r"S\d{3}"}


def late_fee(days, config):
    late_days = max(0, days - config["free_days"])
    return late_days * config["fee_rs_per_day"]


print(late_fee(20, CITY))        # 12
print(late_fee(20, SCHOOL))      # 0
print(late_fee(14, CITY))        # 0: exactly the limit is still free

print(bool(re.match(SCHOOL["card_pattern"], "S1234")))         # True
print(bool(re.fullmatch(SCHOOL["card_pattern"], "S1234")))     # False
```

- `late_fee` has no number and no library name of its own. A third library needs a third dict, and no new code.
- `re.match` looks only at the beginning of a text: `S123` fits, and it does not mind the `4` behind it. `re.fullmatch` wants the
  **whole** text to fit. To check the form of a number, you need `fullmatch`.
:::

:::step{type=task task=customer_rules title="Your turn: one set of rules for every customer"}
Write `rules(fields, policy, config)`. It returns the list of reasons, in the order of the table above, and an empty list when
there is nothing to say. The limit, the kinds and the pattern come only from `config`. These must work, all with the policy
of the last step, which runs from 2026-04-01 to 2027-03-31:

| The claim | `KONKAN` gives |
|---|---|
| a clean accident of Rs 12,000 | `[]` |
| exactly Rs 30,000 | `[]` |
| Rs 31,000 | `["above the pilot limit"]`, but `[]` with a limit of 50,000 |
| the incident is on 2026-04-01, the first day | `[]` |
| no date, or no registration | `[]` |
| a fire | `["fire: always referred"]`, but `[]` when only thefts are in `always_refer` |
| the number `KM/26/0045123`, seven digits, and no policy found | `["policy number not in the expected format"]` |
| no policy number and no amount | `["no policy number", "no amount"]` |

Try one claim with two configs. It is a fire of Rs 31,000 without a date. The second config is a copy of Konkan's, with a limit of
Rs 50,000 and only thefts in `always_refer`:

```bash run
cd /workspace/22-second-customer && python -c "from product import *; policy = dict(vehicle_reg='MH04CD5678', start_date='2026-04-01', end_date='2027-03-31'); claim = dict(policy_no='KM/26/004519', vehicle_reg='MH04CD5678', incident_date=None, incident_type='fire', amount_rs=31000); print(rules(claim, policy, KONKAN)); print(rules(claim, policy, {**KONKAN, 'pilot_limit_rs': 50000, 'always_refer': ['theft']}))"
```

```text
['above the pilot limit', 'fire: always referred']
[]
```

The same claim and the same code: only the config is another one. Press **Check**.
:::

:::step{type=try title="Two customers, one core"}
```bash run
cd /workspace/22-second-customer && python product.py
```

```text
Konkan Mutual: 10 claims from the November export
   KC-1001 pay    []
   KC-1002 refer  ['theft: always referred']
   KC-1003 refer  ['no amount']
   KC-1004 pay    []
   KC-1005 refer  ['fire: always referred']
   KC-1006 refer  ['above the pilot limit']
   KC-1007 refer  ['no policy number']
   KC-1008 refer  ['policy number not in the expected format']
   KC-1009 refer  ['registration does not match the policy']
   KC-1010 refer  ['incident outside the policy period']
Deccan Shield: the golden set's 30 claims, same rules code: {'pay': 17, 'refer': 13}
```

Ten Konkan claims, each with the right reason, and on the last line Deccan Shield's 30 golden claims going through the
**same function** with Deccan's config. Lower-case `km/26/004519` and spaced `mh 04 cd 5678` were normalised by the
adapter before the rules ever saw them.

Konkan's onboarding is now: an adapter, a config, a golden set from their adjusters, a shadow week. Weeks, not months.
:::

:::step{type=history title="A box everyone agreed on"}
:::before{title="Before: every cargo handled its own way"}
Until the 1950s, ships were loaded by hand. Sacks, barrels, crates and loose goods were carried, stacked and tied down
one by one by dock workers. Each kind of cargo needed its own handling, and a ship could spend days in port.
:::

On 26 April 1956 the trucking businessman Malcom McLean sent a converted tanker, the **Ideal X**, from Newark to
Houston with 58 metal trailer boxes on its deck. The boxes went from truck to ship to truck without being opened. By his
company's own figures, loading a ton by hand cost almost 6 dollars, and loading a ton in boxes about 16 cents.

The deep change came when the box itself became a standard. In February 1968 the International Organization for Standardization
(ISO) published the standard **sizes**, and in January 1970 the standard **corner fittings**: the steel corners by which a
crane lifts a box and a ship holds it. From then on, any crane, ship, train or truck built to the standard could carry any box;
the goods inside could be anything.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-containers.webp" alt="Stacks of shipping containers in several colours at a port, with a yellow reach-stacker machine lifting a container onto the top of a stack." credit="Ingolfson" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Container_Stacking,_Port_Of_Onehunga.jpg"}
Standard containers at the Port of Onehunga, New Zealand: the machine does not care what is inside.
:::

Claimdesk's six fields are its container. Emails, CSV exports and, one day, scanned branch forms all get packed into the
same shape at the edge, and everything after that handles them the same way. (The containers of chapter 21 borrow the idea: a
server can run any of them without knowing what is inside.)

:::solved
Agree on one shape in the middle, adapt each source at the edge, and the core never has to change for a new customer.
:::

:::timeline
- **1956** The Ideal X carries 58 containers from Newark to Houston.
- **February 1968** ISO publishes the standard sizes of freight containers.
- **January 1970** ISO publishes the standard corner fittings.
- **Today** Most of the world's manufactured goods travel in standard containers.
:::

:::funfact
McLean started as a truck driver. The idea, he said later, came from waiting a whole day at a port to unload his own
truck, one bale at a time.
:::
:::

:::step{type=try title="Was the goal reached?" file="22-second-customer/result.py" line="8-11"}
In chapter 3 you agreed on a goal with Meera: two-wheeler email claims, from **12.2 days to 5**, by 31 December 2026. Now it is
February, so you can find out.

`data/live_weeks.csv` is a new export from Pune: the pilot's 38 claims that arrived between the start of November and the end of
December. It has the columns of chapter 1's export, and two more: `draft`, what Claimdesk wrote, and `minutes`, the working time
that the adjuster noted. `result.py` measures it with chapter 1's rule: the days from `received_at` to `decided_at`, and claims
that are still open are left out.

```bash run
cd /workspace/22-second-customer && python result.py
```

```text
before:         12.2 days, about 35 minutes. The goal: 5 days
since go-live:  37 claims, 4.2 days, 18 minutes of an adjuster's work
   draft pay     25 claims, 2.7 days, 10 minutes of an adjuster's work
   draft refer   12 claims, 7.2 days, 35 minutes of an adjuster's work
still open:     DS-26-10808, 46 days old
work saved:     10.7 hours, if a claim took 35 minutes before: Rs 4260
the model:      38 claims, Rs 0.23
```

**4.2 days. The goal is reached**, with the same rule, for the same kind of claim, in the same office. That is why you wrote the
rule down before you began: nobody can say now that you chose a friendly way to count.

One claim is still open. The rule leaves it out, now as well as in summer. Counted with the 46 days it has waited so far, the
average would be 5.3. Say this yourself, before somebody else finds it.

**What is that worth?** The program says Rs 4260. It looks exact, and it is not. The Rs 400 for an hour of work are our guess
(finance knows the real number), and the 35 minutes before the pilot were an estimate from the first meeting. See what changes if that
estimate was wrong by ten minutes:

```bash run
cd /workspace/22-second-customer && for before in 25 35 45; do python result.py $before | grep "work saved"; done
```

```text
work saved:     4.5 hours, if a claim took 25 minutes before: Rs 1793
work saved:     10.7 hours, if a claim took 35 minutes before: Rs 4260
work saved:     16.8 hours, if a claim took 45 minutes before: Rs 6727
```

So the honest sentence is: "about 10 hours in two months; it could be 4, or 17". A range is not a weakness. When a number that looks
exact turns out to be a guess, people stop believing the other numbers too, and your 4.2 days are really measured. (In your next
project, ask two adjusters to note their minutes for one week **before** the pilot starts. It costs almost nothing.)

**Where do the saved hours come from?** Compare the two drafts. A claim with the draft `pay` takes 10 minutes instead of 35. A claim
with the draft `refer` still takes 35, so it saves no work. Now you can say what the second alert of chapter 20 costs. In all offices
together, about 40 claims arrive a day. When 68 of 100 get the draft `pay`, that saves about 11 hours of work a day. With 38 of 100,
it is about 6. The model costs about a quarter of a rupee a day. The missing amounts cost five hours.

**The hours are still not the main result.** Rs 4,000 in two months does not pay for an engineer, and chapter 1 said so before
you began. The pilot was made for the days: a customer now waits eight days less.

(Deccan Shield and its claims are invented for this course, so these results prove nothing about real insurers. The way to
measure them is the real one.)
:::

:::step{type=try title="Two last pages" file="22-second-customer/BRIEF.md" line="5-34"}
**The first page is for the board of Deccan Shield.** It meets next week. Meera has ten minutes there, you will not be in the room,
and most of the members will read one page. `BRIEF.md` is that page. Its order is the most useful thing about it: first the result in
one sentence, then the numbers, what they are worth, what it costs, what the numbers leave out, and last the decision that you need.

The numbers are filled in. The four open places are yours. Three rules help:

- The first sentence has the result **and** the goal. Whoever stops reading there still knows what matters.
- Write for somebody who has never heard of a draft, a token or a golden set.
- The last part is a question that the board can answer with yes or no. "We need your support" is not one.

Then ask what is still open:

```bash run
cd /workspace/22-second-customer && grep -n "your words here" BRIEF.md || echo "the page is complete"
```

```text
the page is complete
```

Two of the four are hard to write, because they are uncomfortable. Compare yours with ours:

- **What the numbers leave out:** "One claim is still open after 46 days. The average leaves it out. With it, the average would be
  5.3 days so far. And 38 claims from one office are few. We will measure the other offices in the same way in March."
- **What we ask:** "Since 16 December one garage network sends its estimates as PDF files, and Claimdesk cannot read them. In all
  offices together it now drafts a payment for 38 of 100 claims, not for 68, and only these claims save work. We can ask the network
  to write the amount into the email, or start a second project that reads PDF files. We propose to ask first. Do you agree?"

**The second page is for your own company: the field report.** FDEs work at the edge, where the product meets real customers, and
this report carries what they learned back to the product team. For Claimdesk it would say:

- **Result against the goal.** The numbers of the brief, with what they leave out. The next customer will believe them for exactly
  that reason.
- **What became product.** The common fields, the rules with config, the eval method, the smoke test, the monitoring.
- **What stayed custom, and why.** Deccan Shield's email reading; Konkan's CSV adapter.
- **What the product is missing.** Checking photos (chapter 3), reading PDF attachments (chapter 20), redacting names
  (chapter 17), a shared rate limiter for many workers (chapter 18). Each with the evidence that it matters.
- **What surprised you.** Loud orders in an email did nothing, but a polite "correction" changed the amount (chapter 17). The
  model behind `ai-chat` was replaced, and no program had changed (chapter 8). Thefts were a rule that nobody had said aloud
  (chapter 19). Surprises are where the product team learns most.

Then you go to the next customer, and it starts again from discovery, a little faster each time.
:::

:::step{type=try title="On your own: ask the customer first" file="22-second-customer/product.py" line="10-11"}
The board has said yes: ask first. And Meera goes one step further. "When a claim only lacks something that the customer can send,
my adjusters write the same letter, several times a day. Claimdesk should write it." Konkan wants these letters too, and one thing
more: without photos they pay nothing. Claimdesk reads that column already, and no rule looks at it. Take the photos away from two of
their claims, and see:

```bash run
cd /workspace/22-second-customer && python - <<'E'
import csv, json
from product import *
policies = json.load(open("data/konkan_policies.json"))
for row in list(csv.DictReader(open("data/konkan_claims.csv")))[:2]:
    fields = from_konkan({**row, "Photos": "N"})
    print(row["Claim No"], rules(fields, policies[fields["policy_no"]], KONKAN))
E
```

```text
KC-1001 []
KC-1002 ['theft: always referred']
```

No reason means `pay`: Rs 12,500, and nobody has seen the damage. So Claimdesk needs a third draft, `ask`. This time there is no Check
for it and no TODO, and it may take as long as you like, tomorrow too.

| The claim | The draft |
|---|---|
| KC-1003 (no amount, no photos) and KC-1007 (no policy number, no photos) | `ask`, each with **one** letter that asks for both things |
| KC-1008 (`KM/26/04577`, a digit is missing) | `ask`: only the customer can look at the policy |
| KC-1001 without photos | `ask`. With its photos it stays `pay` |
| KC-1002 without photos | `refer`, and no letter: a person talks to this customer anyway |
| Deccan Shield's 30 golden claims | `pay` 17, `ask` 3, `refer` 10. Photos are Konkan's wish, not theirs |
| the same export once more, the next night | the same drafts, and **no** letter a second time |

A letter names the claim and what is missing, in the customer's words. It says nothing about our rules and promises nothing. And it must
be right for somebody, too, whose garage has already sent the estimate as a PDF file (chapter 20).

`python product.py` shows the drafts of both customers, before and after. If you like, write two tests as in chapter 21. One warning:
when you are done, go back to the last task and press **Check** once more. It is your regression gate now (chapter 15). Its configs have
never heard of your new setting, and for them nothing may change.

Chapters 13 and 18 help, too. One way to do it is further down, in "Go deeper: from engagements to a product".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A third insurer wants Claimdesk, with a limit of Rs 40,000 and floods always referred. What changes?
:::
- [x] A new config, and an adapter if their format is new
- [ ] `rules` gets one more `if` for the third insurer, with their limit and their kinds
- [ ] They get their own copy of `rules`, with their numbers written into it
:::explain
The rules are shared code. The numbers and lists of a customer live in that customer's config. An `if` for every customer, or a
copy for every customer, is how five insurers end up with five Claimdesks.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Konkan not need a language model to read its claims?
:::
- [ ] A model cannot read the columns of a CSV file
- [ ] Ten claims are too few, because a model needs many examples before it can read
- [x] Its claims already come in columns, and code reads those exactly
:::explain
Use a model where the input is free text. Where the data is already in columns, code is cheaper, faster and right every
time. Knowing when not to use AI is part of the job.
:::
:::

:::step{type=deep-dive title="Go deeper: from engagements to a product"}
**One way to ask the customer first.** Look here after your own try. Yours may look different and be just as good. In `product.py`,
Konkan's config gets `"photos_required": True`, and `rules` one more question, right after the amount:

```python
    if config.get("photos_required") and not fields["photos_attached"]:
        reasons.append("no photos")
```

The new `draft`, and the letter:

```python
ASK = {  # the reasons that the customer can repair, in the customer's words
    "no policy number": "your policy number",
    "policy number not in the expected format": "your policy number once more, as it stands on your policy",
    "no amount": "the amount on the garage's estimate, written into your reply",
    "no photos": "photos of the damage",
}


def draft(reasons):
    """pay without a reason, ask when the customer can send everything that is missing, or else refer."""
    if not reasons:
        return "pay"
    return "ask" if all(reason in ASK for reason in reasons) else "refer"


def letter(claim_no, reasons):
    missing = "; ".join(ASK[reason] for reason in reasons)
    return f"Dear customer, for your claim {claim_no} we still need: {missing}. Please reply to this letter."
```

At the bottom, `counts` starts with an `"ask": 0` as well, and the loop over Konkan's rows remembers whom it has asked, and for what.
(`ASKED = Path("data/asked.json")` stands at the top of the file, after `from pathlib import Path`.)

```python
    asked = json.loads(ASKED.read_text()) if ASKED.exists() else {}
    for row in rows:
        fields = from_konkan(row)
        reasons = rules(fields, policies.get(fields["policy_no"]), KONKAN)
        print(f"   {row['Claim No']} {draft(reasons):<6} {reasons}")
        if draft(reasons) == "ask" and asked.get(row["Claim No"]) != reasons:
            print(f"           {letter(row['Claim No'], reasons)}")
            asked[row["Claim No"]] = reasons
            ASKED.write_text(json.dumps(asked))
```

And `test_product.py`:

```python
from product import DECCAN, KONKAN, draft, rules

POLICY = {"vehicle_reg": "MH04AB1234", "start_date": "2026-04-01", "end_date": "2027-03-31"}
CLAIM = {"policy_no": "KM/26/004512", "vehicle_reg": "MH04AB1234", "incident_date": "2026-11-03",
         "incident_type": "accident", "amount_rs": 12500, "photos_attached": False}


def test_photos_are_konkans_wish():
    assert draft(rules(CLAIM, POLICY, KONKAN)) == "ask"
    assert draft(rules({**CLAIM, "policy_no": "DS-POL-40000"}, POLICY, DECCAN)) == "pay"


def test_a_theft_without_photos_goes_to_a_person():
    assert draft(rules({**CLAIM, "incident_type": "theft"}, POLICY, KONKAN)) == "refer"
```

`rules` still only says what is wrong, and `draft` decides who acts on it: a letter goes out only when the customer can repair every reason.
The photos are a setting, read with `get`, so a config that does not know it works as before. The words for the amount are chosen with
care, because "send us the estimate" would annoy exactly those who have sent it. And `asked` is written after each letter: a crash in
between costs a second letter, never a missing one. A model wrote the letters well, too, nine out of nine, but nearly the same each
time: there is nothing here to understand, so a table is enough. One question is left for Meera: what happens when no answer comes?

**Config needs checks too.** A config is data from a customer: check it at start-up like chapter 21's settings (is the
limit a positive number, is the pattern a valid regular expression, are the kinds known).

**Version the config.** When Konkan raises its limit, the change is reviewed, dated and logged, like a code change.

**Per-customer golden sets.** Shared code does not mean shared quality. Each customer's adjusters write their own golden
set, and the evals run per customer, so a change that helps one cannot quietly hurt another.

**With a coding agent.** Many teams now let an assistant write the first version of the code, for example of the next adapter. What you
built in this course is what makes that possible: a written table of fields (chapter 7), examples with the right answer (chapter 14),
and tests that say no (chapter 21). Give the assistant those first and the task second. Then read what it wrote, because you are
the one who will explain it to the customer.

**Resist the third copy.** The first customer is built by hand. The second shows what is common. By the third, anything
still copied is a bug waiting to happen in one place and be fixed in another.
:::

:::step{type=recap}
You can now:

- separate what is customer-specific from what is product, part by part;
- write an adapter that normalises a new source into the core's shape at the edge;
- move rules' numbers and lists into a per-customer config, and add checks a new customer's data reveals;
- measure the result with the rule that was agreed at the start, and say what it is worth as a range, not as one exact number;
- write one page for people who decide, with what the numbers leave out and a question they can answer;
- write the field report that turns one engagement into product knowledge.

**You have finished the course.** Look at what Claimdesk became: a baseline and a scoped pilot; readers for a messy
export, a database and an old XML system; extraction with a schema, cited answers and tools over MCP; a demo; a golden
set, evals, a regression gate and failure analysis; privacy, reliability, shadow mode and monitoring; a handover; and a
second customer. Every step started from the customer's problem, and every answer of the model in it was real.

Keep three things for your next interview: the folder `21-handover`, your `DECISION.md` and your `BRIEF.md`. They show what you chose,
what it cost, and what your numbers leave out.

That is the job of a forward deployed engineer.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-22-notes.webp" alt="Handwritten notes about the second customer: One core, an adapter per customer. Six fields are the common shape. Normalise at the edge, stay strict inside. Numbers and lists go in a config. No free text, no model needed. Write the field report." ai="true"}
One page of notes for this chapter.
:::
:::

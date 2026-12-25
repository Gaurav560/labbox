:::step{type=story title="Three sources, one shape"}
Claims now reach Claimdesk from three places: the Monday export (chapter 4), the database (chapter 5) and the old
system (chapter 6). Next week a fourth arrives: new claims from the email inbox, typed by IT into a small form.

Every source has its own small habits. One writes registrations as `mh 12 cd 5678`, another as `MH-12-AB-9876`. One
calls a scooter a "bike". One sends a claim on 31 September, a date that does not exist.

If each part of Claimdesk handled these habits itself, the same checks would be written five times, a little
differently each time. So you sit down with Deccan Shield's IT lead, Priya, and agree, field by field, what a valid
claim **is**. Then you write that agreement as code that runs on every claim before it goes any further.

That agreement is a **data contract**. In this chapter you write it, run it on the first twelve claims from the new
form, and produce the report Priya asked for: which rows failed, on which field, and why.

:::mission
Write the agreed shape of a claim as a pydantic model, and turn its errors into a report by row and field.
:::
:::

:::step{type=concept title="A contract is a rule both sides can run"}
A **data contract** says, for each field: its type, the values allowed, and the format. Priya and you agreed this:

| Field | Rule | Why |
|---|---|---|
| `claim_id` | `DS-26-` and five digits | ids from other systems are not ours |
| `policy_no` | `DS-POL-` and five digits | must match the database |
| `vehicle` | one of `two-wheeler`, `car`, `commercial` | the pilot and the prompts depend on it |
| `amount_rs` | a whole number above 0 | a claim of Rs 0 is a mistake |
| `received` | a real date | 31 September is not |
| `vehicle_reg` | like `MH12AB1234`, after tidying | the policy check compares it with the database |

A contract is more than documentation, because it **runs**. A claim that breaks it is refused at the door, with a
reason, before a model reads it, before a decision is drafted, before anyone pays. A clean refusal is cheap; a wrong
payout is not.

The rule for `vehicle_reg` has two parts: first **normalise** (make different spellings of the same value identical:
`mh-12 ab 9876` becomes `MH12AB9876`), then **validate** (check the result against the pattern). Normalise first, or
honest data gets rejected for its spacing.

Check yourself: is `"bike"` a valid vehicle? Not by this contract. It might be a two-wheeler, but guessing is the
sending system's job to fix, not Claimdesk's.
:::

:::step{type=history title="Design by contract"}
:::before{title="Before: hoping the caller was careful"}
For decades, a function simply assumed its inputs were sensible. When they were not, the failure showed up somewhere
else, later, far from its cause.
:::

In 1986 the French computer scientist **Bertrand Meyer** introduced **Design by Contract** with his programming language
Eiffel.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-meyer.webp" alt="A portrait of a smiling man with short grey hair in a light jacket and dark shirt." credit="Fuchsias" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Bertrand_Meyer_recent.jpg"}
Bertrand Meyer in 2015. His idea, that a broken contract fails at once and at the boundary, is the idea of this chapter.
:::

In Eiffel, each routine states its **preconditions** (what must be true of its inputs), its **postconditions** (what it
promises about its result), and the program checks them as it runs. A broken contract fails at once, at the boundary,
naming the rule.

Data teams later took the same idea to the boundaries between systems. In Python, **pydantic**, first released by
Samuel Colvin in 2017, became the common way to write such a contract as a class with type hints. FastAPI, which you use
in chapter 13, is built on it.

:::solved
State the rules where data enters, check them every time, and fail loudly at the boundary with the reason.
:::

:::timeline
- **1986** Meyer introduces Design by Contract with Eiffel.
- **2017** pydantic's first release.
- **2023** pydantic 2, with its core rewritten in Rust for speed.
- **Today** "Data contracts" between teams are a common practice in data engineering.
:::

:::funfact
"Design by Contract" was later registered as a trademark by Meyer's company, which is why you sometimes see it called
"contract programming" instead.
:::
:::

:::step{type=example title="Worked example: a pydantic model"}
This is only to read; it is not in your project. A contract for a library loan:

```python
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, field_validator

class Loan(BaseModel):
    book_id: str = Field(pattern=r"^BK-\d{4}$")
    kind: Literal["book", "magazine"]
    days: int = Field(gt=0)
    due: date
    member: str

    @field_validator("member")
    @classmethod
    def tidy(cls, value):
        name = value.strip().title()
        if not name:
            raise ValueError("a member name is needed")
        return name

loan = Loan(book_id="BK-0042", kind="book", days="14",
            due="2026-12-01", member="  asha rao ")
print(loan.days, loan.due, loan.member)
# 14 2026-12-01 Asha Rao
```

- `class Loan(BaseModel)` declares the fields with **type hints**; pydantic checks and converts each value. The text
  `"14"` becomes the int 14, and `"2026-12-01"` a real `date`.
- `Field(pattern=...)` adds a **regular expression** the text must match: `^BK-\d{4}$` means "starts with BK-, then
  exactly four digits, then ends".
- `Literal["book", "magazine"]` allows only those exact values.
- `Field(gt=0)` means greater than 0.
- `@field_validator("member")` runs your own function on that field. Return the cleaned value, or raise `ValueError`
  with a message, which pydantic turns into a validation error.

**A pattern inside your own function.** `Field(pattern=...)` checks a value exactly as it arrives. When you want to tidy the
value first, you check the pattern yourself. `re.compile` makes a pattern ready to use, and its `match` method gives a match
when the text fits and `None` when it does not:

```python
import re

SHELF = re.compile(r"^[A-Z]\d{2}$")
print(SHELF.match("B12"))  # <re.Match object; span=(0, 3), match='B12'>
print(SHELF.match("12B"))  # None
```

`[A-Z]` is one capital letter and `\d{2}` two digits, so this is a shelf number like B12. `None` counts as false, so
`if not SHELF.match(text):` means "if the text does not fit".
:::

:::step{type=predict title="Guess first"}
:::question
`Claim(..., amount_rs="48000", received="2026-10-02", vehicle_reg="mh 12 cd 5678")`, with the contract finished. What is
`amount_rs`?
:::
- [ ] The text "48000", exactly as it arrived
- [ ] A validation error, because it is a text
- [x] The number 48000
:::explain
pydantic converts text that is clearly a number into the declared type. We ran it: `Claim(claim_id='DS-26-10502',
policy_no='DS-POL-40037', vehicle='car', amount_rs=48000, received=datetime.date(2026, 10, 2), vehicle_reg='MH12CD5678')`.
The registration was normalised too.
:::
:::

:::step{type=try title="Nothing is checked yet"}
```bash run
cd /workspace/07-data-contract && python contract.py
```

```text
accepted: 0
rejected rows: 0
```

The starter's `Claim` (lines 18 to 26 of `contract.py`) has only `claim_id`, and `contract_report` returns empty lists.
The twelve rows in `data/incoming_claims.csv` are waiting.
:::

:::step{type=task task=claim_model title="Your turn: the claim contract"}
Write the class `Claim` in `contract.py`: the six fields that you and Priya agreed, each with its rule.

| Field | Must be accepted | Must be refused |
|---|---|---|
| `claim_id` | `DS-26-10501` | `10508`, and `DS-26-105011` (six digits) |
| `policy_no` | `DS-POL-40000` | an empty text, and `DS-POL-400001` |
| `vehicle` | `two-wheeler`, `car`, `commercial` | `bike` |
| `amount_rs` | `"12500"`, which becomes the number 12500 | `"0"`, `"12500.50"`, `"abc"` |
| `received` | `"2026-10-02"`, which becomes a date | `2026-09-31` |
| `vehicle_reg` | `MH12AB1234`, and `mh-12 ab 9876`, which becomes `MH12AB9876` | `KA01MN` |

A claim needs all six: a row that lacks one of them is refused as well.

The worked example has everything you need: a pattern, a fixed list of values, a limit, a date, and a validator that tidies
a value before it checks it. `REG` (line 10) is the pattern of a clean registration. When a registration does not fit it,
raise a `ValueError` with the message `not a vehicle registration like MH12AB1234`: Priya will read it.

Try your contract on one claim. The amount arrives as text, and the registration is untidy:

```bash run
cd /workspace/07-data-contract && python -c "from contract import Claim; print(Claim(claim_id='DS-26-10507', policy_no='DS-POL-40185', vehicle='two-wheeler', amount_rs='15000', received='2026-10-04', vehicle_reg='mh-12 ab 9876'))"
```

```text
claim_id='DS-26-10507' policy_no='DS-POL-40185' vehicle='two-wheeler' amount_rs=15000 received=datetime.date(2026, 10, 4) vehicle_reg='MH12AB9876'
```

A number, a real date, and a tidy registration. Now change `two-wheeler` to `bike` in the command and run it again. Python
stops with a `ValidationError`, and its last lines say `Input should be 'two-wheeler', 'car' or 'commercial'`. That is what
you want: the contract said no.

Press **Check**.
:::

:::step{type=concept title="Turning errors into a report" file="07-data-contract/contract.py" line="29-34"}
When a value breaks the contract, pydantic raises `ValidationError`, which lists **every** problem in the row, not just
the first. A real one, for a "bike" with an amount of 0 (pydantic also prints a link to its documentation under each
problem; we left those out):

```text
2 validation errors for Claim
vehicle
  Input should be 'two-wheeler', 'car' or 'commercial' [type=literal_error, input_value='bike', input_type=str]
amount_rs
  Input should be greater than 0 [type=greater_than, input_value='0', input_type=str]
```

That text is for developers. Priya asked for something she can act on: row, field, reason. `e.errors()` gives each
problem as a dictionary:

```text
{'type': 'literal_error', 'loc': ('vehicle',), 'msg': "Input should be 'two-wheeler', 'car' or 'commercial'", ...}
```

- `loc` is the **location** of the problem: a tuple, here `('vehicle',)`. For a flat model like ours, its first part is
  the field name.
- `msg` is the message for people.

Here is the library's contract from the worked example, with a bad loan (only to read; it is not in your project):

```python
try:
    Loan(book_id="42", kind="comic", days="14",
         due="2026-12-01", member="Asha Rao")
except ValidationError as e:
    for problem in e.errors():
        print(problem["loc"], problem["msg"])
# ('book_id',) String should match pattern '^BK-\d{4}$'
# ('kind',) Input should be 'book' or 'magazine'
```

One bad loan, two problems, two lines.

Two small Python tools help with a whole file of rows. `Loan(**row)` unpacks a dictionary: each key becomes an argument of
the same name. And `enumerate(rows, start=1)` gives each row together with its number, counted from 1, the way Priya sees
the rows in a spreadsheet (without the header).
:::

:::step{type=task task=contract_report title="Your turn: the report by row and field"}
Write `contract_report(rows)`. It returns two lists:

- `valid`: the `Claim` objects of the rows that keep the contract, in order;
- `errors`: one tuple `(row_no, field, message)` for **every problem**, with the row's number counted from 1, the field's name
  as text, and pydantic's own message.

For the twelve rows in the file that is 5 valid claims and 7 problems. The first problem must be:

```python
(3, "vehicle", "Input should be 'two-wheeler', 'car' or 'commercial'")
```

A row with two problems, like the "bike" with an amount of 0 above, gives two tuples with the same row number. Try exactly
that row:

```bash run
cd /workspace/07-data-contract && python -c "from contract import *; row = dict(claim_id='DS-26-10501', policy_no='DS-POL-40000', vehicle='bike', amount_rs='0', received='2026-10-02', vehicle_reg='MH12AB1234'); print(*contract_report([row])[1], sep='\n')"
```

```text
(1, 'vehicle', "Input should be 'two-wheeler', 'car' or 'commercial'")
(1, 'amount_rs', 'Input should be greater than 0')
```

Press **Check**.
:::

:::step{type=try title="Five accepted, seven reasons"}
```bash run
cd /workspace/07-data-contract && python contract.py
```

```text
accepted: 5
   DS-26-10501 MH12AB1234 12500
   DS-26-10502 MH12CD5678 48000
   DS-26-10507 MH12AB9876 15000
   DS-26-10511 MH12FG3434 18500
   DS-26-10512 MH14HJ5656 52000
rejected rows: 7
   row 3: vehicle: Input should be 'two-wheeler', 'car' or 'commercial'
   row 4: amount_rs: Input should be greater than 0
   row 5: policy_no: String should match pattern '^DS-POL-\d{5}$'
   row 6: received: Input should be a valid date or datetime, day value is outside expected range
   row 8: claim_id: String should match pattern '^DS-26-\d{5}$'
   row 9: amount_rs: Input should be a valid integer, unable to parse string as an integer
   row 10: vehicle_reg: Value error, not a vehicle registration like MH12AB1234
```

Look at the accepted ones: `mh 12 cd 5678` became `MH12CD5678` and `MH-12-AB-9876` became `MH12AB9876`. Normalising
first saved two honest claims.

And the seven rejections are the habits from the story: the "bike", the Rs 0, the missing policy number, 31 September
(`day value is outside expected range`), an id from another system, the amount typed as `abc`, a registration missing its
number. Priya can fix every one at the source. Seven of twelve sounds bad; it was the form's first day, and that is
exactly why you check.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why normalise `vehicle_reg` before checking it against the pattern?
:::
- [ ] A pattern cannot contain spaces or dashes
- [x] Honest values with spaces or small letters are accepted too
- [ ] Validation is faster on short texts
:::explain
`mh-12 ab 9876` and `MH12AB9876` are the same registration. Normalise, then validate, then store one form that matches
the database.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A row has two problems: `vehicle` is "bike" and `amount_rs` is 0. How many entries does it add to the report?
:::
- [x] Two: one for `vehicle`, one for `amount_rs`
- [ ] One, for the first problem that pydantic finds
- [ ] None, because the whole row is skipped
:::explain
pydantic reports every problem in the row. So the sender fixes the row in one go, instead of finding the second problem a
week later.
:::
:::

:::step{type=deep-dive title="Go deeper: contracts in production"}
**Version the contract.** When a field is added or a rule changes, the contract gets a new version, and both sides agree
when it takes effect. Silent changes break pipelines on Monday mornings.

**Strict or lax.** pydantic converted `"48000"` to 48000. For some fields you may want `strict=True`, which refuses text
where a number is expected, so sloppy senders are caught early.

**The same model everywhere.** In chapter 13, FastAPI uses pydantic models to check request bodies, and the model's
`model_json_schema()` describes the contract to other teams (and to a language model, in chapter 9).

**Quarantine, do not drop.** In production, rejected rows go to a separate table with their errors, so nothing is lost
and every rejection can be fixed and replayed.
:::

:::step{type=recap}
You can now:

- agree a data contract field by field, and explain why it runs as code;
- write it as a pydantic model with types, patterns, allowed values and limits;
- normalise a value before validating it, with a field validator;
- turn validation errors into a report by row, field and reason that a customer can act on.

That closes Part 2. Claimdesk can read the customer's export, database and old system, and refuses bad claims at the
door. Next, chapter 8: the first call to a language model, through a gateway, with its cost counted.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-07-notes.webp" alt="Handwritten notes about the data contract: A data contract says what a valid claim is. It runs as code, at the door. Normalise first, then validate. pydantic reports every problem in a row. Report the row, the field and the reason. Five of twelve claims kept the contract." ai="true"}
One page of notes for this chapter.
:::
:::

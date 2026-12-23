:::step{type=story title="From a chat answer to fields a program can use"}
In chapter 8 the model answered a question in a sentence. A sentence is fine for a person. Claimdesk is a program, and a
program cannot act on "It was a scooter hit near Swargate, I think the estimate was about twelve thousand". It needs
**fields**: a policy number it can look up, a registration it can compare, a date it can check against the policy period,
an amount it can compare with the pilot's limit.

Today an adjuster reads each email and types those fields into the claims system by hand. Look at two of the real emails
in `data/claim_emails.json`:

```text
Subject: Water in car

Hello, during the heavy rain on 6 Oct my car (MH12-EF-5678) was standing in water near Baner. Engine does not start.
Policy DS-POL-40148. No estimate yet, garage will tell. Sending 4 photos.
```

```text
Subject: claim

sir i had accident with my motorcycle on 7th october near katraj. leg injury and bike damage. number MH12 JK 3456. i
dont remember policy number. estimate 18k. photos in attachment
```

Registrations with dashes and spaces. "18k". A missing policy number. Dates without a year. This is the work a language
model is genuinely good at, and the most common first job of an AI deployment: **structured extraction**, free text in,
fields out.

:::mission
Ask the model for the six claim fields in a strict JSON shape, check its answer with pydantic, and make sure one
unreadable email never stops a batch.
:::
:::

:::step{type=concept title="A schema the model must follow" file="09-extraction/extract.py" line="19-34"}
You could ask "reply with JSON please" and parse what comes back. Sometimes it would be JSON. Sometimes it would be JSON
inside a sentence, or with a field renamed. A program cannot rely on "sometimes".

Instead, describe the exact shape with a pydantic model, as in chapter 7:

```python
class ClaimFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy_no: str | None
    vehicle_reg: str | None
    incident_date: str | None
    incident_type: Literal["accident", "theft", "flood", "fire", "glass", "other"]
    amount_rs: int | None
    photos_attached: bool
```

- `str | None` means "text, or null when the email does not say". Letting the model say **null** is important: a field
  that must always be filled invites the model to invent a value.
- `Literal[...]` limits `incident_type` to six words, so Claimdesk never meets "Accident (minor)".
- `extra="forbid"` refuses any field not listed. Strict mode, below, asks for it.

Then `ClaimFields.model_json_schema()` turns the class into a **JSON schema**, a standard description of a JSON shape,
and `RESPONSE_FORMAT` (lines 31 to 34) packs it up with `"strict": True`. You send it with the call, as `response_format`. In
strict mode the provider makes the model's answer match the schema: every field present, the right types, nothing extra.

That is a promise for a **finished** answer. Two cases remain: the model can refuse to answer, and a long answer can be cut
off at the token limit. So the program still checks what it gets.

The same class does both jobs: it tells the model what to produce, and it checks what came back.
:::

:::step{type=history title="JSON, and answers that must be JSON"}
:::before{title="Before: scraping text"}
Early programs that used language models searched the answer for patterns ("Amount: ...") and broke whenever the model
phrased something differently.
:::

**JSON** (JavaScript Object Notation) was described by Douglas Crockford in the early 2000s as a small, readable format
for data, and written down as RFC 4627 in 2006. It became the common language of web APIs.

Language models could write JSON, but not reliably. In November 2023 OpenAI added a "JSON mode" that guaranteed valid
JSON, though not any particular shape. In August 2024 it introduced **Structured Outputs**: give a JSON schema with
`strict: true`, and the answer is constrained to match it. Other providers added similar features.

:::solved
A finished answer has the shape your program expects, so reading it stops being the fragile part.
:::

:::timeline
- **2001** Crockford and Chip Morningstar send the first JSON message; json.org follows in 2002.
- **2006** RFC 4627 describes JSON.
- **November 2023** JSON mode.
- **August 2024** Structured Outputs with strict JSON schemas.
:::

:::funfact
JSON has no comments, on purpose. Crockford removed them because people had started putting parsing instructions in
comments, which would have made one program's JSON unreadable to another.
:::
:::

:::step{type=example title="Worked example: parse, then check"}
This is only to read; it is not in your project. The library asks a model for a book's details in a fixed shape:

```python
class Book(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    pages: int | None

completion = openai.chat.completions.create(
    model="ai-chat",
    temperature=0,
    response_format={"type": "json_schema", "json_schema": {
        "name": "book", "strict": True, "schema": Book.model_json_schema()}},
    messages=[{"role": "user", "content": "The back cover says: Shelf, 320 pages."}],
)
```

The answer's text is then JSON like the `text` below. The second half turns it into a checked object:

```python
text = '{"title": "Shelf", "pages": 320}'
book = Book.model_validate_json(text)
print(book.pages + 1)  # 321

try:
    Book.model_validate_json("Sorry, I cannot help.")
except ValidationError as e:
    print("not a book:", e.error_count(), "error")
```

- `model_validate_json(text)` reads the JSON **and** checks it against the class in one step.
- Text that is not JSON, half a JSON, or JSON of the wrong shape raises `ValidationError`. That is how your program hears
  about a refusal or a cut-off answer, so keep this check even with strict mode on.
- On success you get an object: `book.pages` is an `int`, ready for arithmetic.
:::

:::step{type=predict title="Guess first"}
:::question
E-03 says "during the heavy rain on 6 Oct", with no year. `incident_date` must be YYYY-MM-DD. If the model writes a full
date, where does the year come from?
:::
- [ ] From the arrival time, which the gateway adds
- [ ] Nowhere: strict mode refuses an incomplete date
- [x] From the model itself, which fills in a year that seems likely
:::explain
Nothing in the request says which year it is, and strict mode checks the shape of an answer, not whether it is true.
gpt-6-luna wrote 2026 every time we asked, in December 2026. One month earlier, gpt-4o-mini wrote 2023 for the same email.
Keep dates in mind: they come back in the last try step of this chapter.
:::
:::

:::step{type=try title="Nothing is read yet"}
```bash run
cd /workspace/09-extraction && python extract.py
```

```text
E-01 NOT READ: None
E-02 NOT READ: None
E-03 NOT READ: None
E-04 NOT READ: None
E-05 NOT READ: None
```

`extract_claim` returns `None`, so every email shows as not read, and with no reason (`None`), which is worse: a batch of
500 emails would fail silently.
:::

:::step{type=task task=extract_claim title="Your turn: read the fields from an email"}
Write `extract_claim(email_text, openai=None)` in `extract.py`. It asks the model to read one email, and gives back a
`ClaimFields` object.

- The client works as in chapter 8: the check passes its own as `openai`; when nobody passes one, use `client()`.
- The model is `MODEL`, with `temperature=0`. `SYSTEM` is the system message, and the email's text is the user message.
- Send `RESPONSE_FORMAT` as the `response_format`, so that the answer must have the claim's shape.
- Return a checked object, not the JSON text. An answer that is not the claim JSON must raise pydantic's `ValidationError`:
  the next task deals with it.

For E-01 the result is an object whose `policy_no` is `"DS-POL-40000"` and whose `amount_rs` is the number 12500. Let the
real model read it with your function:

```bash run
cd /workspace/09-extraction && python -c "from extract import *; fields = extract_claim(load_emails()[0]['text']); print(fields.policy_no, fields.amount_rs)"
```

```text
DS-POL-40000 12500
```

`fields.amount_rs` works because you gave back an object. Press **Check**. The check uses a pretend model again.
:::

:::step{type=concept title="One bad email must not stop five hundred" file="09-extraction/extract.py" line="54-59"}
In production, Claimdesk reads emails in batches. Some calls will fail, and they fail in two different ways:

| What went wrong | Where it shows | What to do |
|---|---|---|
| the answer was not the claim JSON (a refusal, a cut-off answer) | `ValidationError` from pydantic | set the email aside: "the answer did not match the claim fields" |
| the call itself failed (network, gateway, rate limit) | an exception from the `openai` library | set it aside with the error's name, to retry later |

`safe_extract` wraps `extract_claim` so that **it never raises**. It always returns two things: the fields (or `None`) and
a reason (or `None`). The caller can then keep going and report the set-aside emails at the end.

Here is the same idea on something smaller, a price tag (only to read):

```python
def safe_price(text):
    try:
        return int(text), None
    except ValueError:
        return None, "not a number"
    except Exception as e:
        return None, f"could not read it: {type(e).__name__}"

print(safe_price("450"))   # (450, None)
print(safe_price("free"))  # (None, 'not a number')
print(safe_price(None))    # (None, 'could not read it: TypeError')
```

- The expected error comes **first**. Python uses the first `except` that fits, and `Exception` fits everything.
- `type(e).__name__` is the class name of the error. For a model call it is a name like `APIConnectionError` or
  `RateLimitError`: short, and enough to decide whether a retry makes sense.

Careful: catching every exception is right **here**, at the boundary of a batch job, and wrong almost everywhere else.
It is deliberate, and it reports what it caught.
:::

:::step{type=task task=safe_extract title="Your turn: never stop the batch"}
Write `safe_extract(email_text, openai=None)`. It calls `extract_claim`, and whatever happens it returns two things:

| What happened | `safe_extract` returns |
|---|---|
| the email was read | `(fields, None)` |
| the answer was not the claim JSON | `(None, "the answer did not match the claim fields")` |
| the call failed in any other way | `(None, "the model call failed: APIConnectionError")`, with the name of the real error's class |

Make a call fail on purpose. The first part of this command gives your program, for this one run, a gateway address where
nobody listens:

```bash run
cd /workspace/09-extraction && OPENAI_BASE_URL=http://127.0.0.1:9/v1 python -c "from extract import *; print(safe_extract(load_emails()[0]['text']))"
```

```text
(None, 'the model call failed: APIConnectionError')
```

No crash, and a reason. Press **Check**. It sends a refusal, a JSON answer with a field missing, and a gateway that cannot be
reached.
:::

:::step{type=try title="Five real emails, and two surprises"}
Now with the real model. The program reads the first five emails:

```bash run
cd /workspace/09-extraction && python extract.py
```

One of our runs, in December 2026:

```text
E-01 {'policy_no': 'DS-POL-40000', 'vehicle_reg': 'MH12AB1234', 'incident_date': '2026-10-03', 'incident_type': 'accident', 'amount_rs': 12500, 'photos_attached': True}
E-02 {'policy_no': 'DS-POL-40111', 'vehicle_reg': 'MH14CD4321', 'incident_date': '2026-05-10', 'incident_type': 'theft', 'amount_rs': 45000, 'photos_attached': False}
E-03 {'policy_no': 'DS-POL-40148', 'vehicle_reg': 'MH12EF5678', 'incident_date': '2026-10-06', 'incident_type': 'flood', 'amount_rs': None, 'photos_attached': True}
E-04 {'policy_no': 'DS-POL-40185', 'vehicle_reg': 'MH12GH9012', 'incident_date': '2026-10-04', 'incident_type': 'glass', 'amount_rs': 8900, 'photos_attached': False}
E-05 {'policy_no': None, 'vehicle_reg': 'MH12JK3456', 'incident_date': None, 'incident_type': 'accident', 'amount_rs': 18000, 'photos_attached': True}
```

Most of it is impressive. `MH12-EF-5678` became `MH12EF5678`, "18k" became 18000, the missing policy number became `None`
instead of an invented one, and "No estimate yet" became `None`.

Now the surprises. They are the reason why an FDE never trusts a first run.

1. **E-02, the wrong month.** This is the email:

   ```text
   my bike was stolen from outside my office in Hinjewadi last night (5/10/2026). reg MH14 CD 4321. policy DS-POL-40111.
   FIR filed, copy attached. bike value around 45000.
   ```

   (An FIR, a First Information Report, is the record that the police make of a crime.) In India 5/10/2026 is 5 October. The
   model wrote `2026-05-10`, which is 10 May: it read the date the American way, with the month first. Nothing in the answer
   warns you. It is a perfectly good date, five months off.
2. **E-05, the empty date.** The email says "7th october", without a year, and here the model left the date out. For E-03,
   "6 Oct", it filled in 2026. Same kind of date, two different decisions.

Run the command again, and some of these answers will change, although the temperature is 0. We ran it twelve times. E-02 was
in May twice and in October ten times. E-05 had no date seven times and 7 October five times. Everything about E-01, E-03
and E-04 stayed the same.

Then we ran all 30 emails, five times. Every time, 28 policy numbers were right (two came back as `ds-pol-40592` and
`DS POL 40999`, the way the customers wrote them). All six fields were right for 24 to 27 of the 30 emails.

That is good, and it is not good enough to pay claims with. You now have the facts to improve it properly, and Part 4 is
about exactly that: measuring every field on every email, and changing the prompt with evidence instead of hope.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why do the fields allow `None` (null) instead of requiring a value?
:::
- [x] So the model can say that the email does not tell
- [ ] So pydantic can skip the empty fields and check the answer faster
- [ ] So the model can leave out the fields that the email does not mention
:::explain
E-05 has no policy number. If the field needed a text, the model would have to write something, and a wrong policy number is
far worse than an honest null. The field itself is never left out: strict mode wants all six, every time.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
With strict mode on, why still call `model_validate_json` and catch `ValidationError`?
:::
- [ ] Strict mode checks names, but never types
- [x] The model can still refuse, or its answer can be cut off
- [ ] Strict mode only works for the first answer; later calls ignore it
:::explain
Strict mode is a promise for a finished answer. A refusal is a sentence, and a cut-off answer is half a JSON: both raise
`ValidationError`. The check is cheap; trusting blindly is not.
:::
:::

:::step{type=deep-dive title="Go deeper: extraction in production"}
**Tell the model what a clerk would know.** A clerk in Pune knows what day it is, and that 5/10/2026 is in October. The
model knows neither for certain, and you can tell it both in the prompt. Whether such a sentence really helps, and what else
it changes, is a question for Part 4: there you measure it.

**Normalise after extraction.** Policy numbers came back in lower case and with spaces. Do not ask the model to be perfect;
normalise in code (upper-case, fix the separator), exactly as the data contract did in chapter 7.

**The refusal has its own place.** When the model refuses, `message.content` is `None` and its sentence is in
`message.refusal`. `model_validate_json(None)` raises `ValidationError`, so your code already sets such an email aside. In
production, write the refusal in the log too.

**The shortcut.** The `openai` library can do both steps of this chapter in one:
`openai.chat.completions.parse(..., response_format=ClaimFields)` builds the strict schema from the class, and
`message.parsed` is the checked object. You wrote the steps by hand to see what happens in between.

**Confidence and evidence.** Some teams ask for the exact words each field came from ("evidence") and check that the words
are in the email. A field without evidence goes to a human.

**Batches and limits.** The gateway allows 60 calls a minute, for all your programs together. Once we started two batches at
the same moment by mistake. In one of them 34 of 60 calls came back as `RateLimitError`, and `safe_extract` set them aside
instead of crashing. Chapter 18 keeps a batch under the limit.
:::

:::step{type=recap}
You can now:

- describe an exact answer shape with pydantic and send it as a strict JSON schema;
- parse and check the model's answer in one step, and get typed fields back;
- make a batch step that never raises, and always says why an item was set aside;
- read a first run critically, and find the mistakes that matter (a day and a month swapped, a date left out).

Next, chapter 10: adjusters also ask questions about the policy wording. The model must answer from the real clauses, and
show which ones.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-09-notes.webp" alt="Handwritten notes about structured extraction: Describe the answer's shape with pydantic. Send it as a strict JSON schema. Let fields be null when the email says nothing. Check every answer, even in strict mode. One bad email must not stop the batch. Tell the model today's date: it guessed 2023." ai="true"}
One page of notes for this chapter, from November 2026. "It guessed 2023" was the model of that month, gpt-4o-mini.
:::
:::

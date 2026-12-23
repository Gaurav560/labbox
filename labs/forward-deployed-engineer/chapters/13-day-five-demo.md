:::step{type=story title="Friday, 4 p.m., the demo"}
Meera has booked thirty minutes on Friday afternoon. In the room: herself, two senior adjusters, Priya from IT, and the
head of finance. They do not want slides. They want to see a real claim go in and something useful come out.

You have every piece: extraction (chapter 9), the policy database (chapter 5), exact checks in code (chapters 11 and
12), the pilot limit (chapter 3). The demo puts them behind one web endpoint, `POST /triage`: a claim email goes in, and
a **draft** comes out for the adjuster: `pay` when nothing needs a human, `refer` with the reasons when something does.

Two rules for a demo that builds trust instead of losing it:

1. **Real cases, including the hard ones.** Show a clean claim, and show the claims that must be referred, with the
   reason in plain words. A demo that only shows the happy path makes experienced adjusters suspicious, and they are
   right to be.
2. **Nothing decides alone yet.** It drafts; the adjuster decides. Say so in the first minute.

:::mission
Build the triage endpoint that combines extraction, the policy and the pilot's rules into a draft with reasons, and
guard it against junk input before it costs anything.
:::
:::

:::step{type=concept title="The model reads, code decides" file="13-day-five-demo/app.py" line="33-43"}
Look at how the work is divided inside `/triage`:

| Step | Who does it | Why |
|---|---|---|
| Read the six fields from the email | the model (`safe_extract`) | free text is what models are good at |
| Find the policy | code (`get_policy`, SQL) | exact lookup |
| Does the registration match? | code | exact comparison |
| Is the incident inside the policy period? | code | exact comparison; one model got it wrong in chapter 11 |
| Is there an amount, and is it within the pilot limit? | code | a rule agreed in writing (chapter 3) |
| Pay or refer | code, from the reasons | the same claim always gets the same draft |

The model touches the claim exactly once, to read it. Everything that decides is ordinary code you can test, read aloud to
an auditor, and change when the rules change.

:::diagram{name="fde-triage"}
E-24 from the golden set, step by step: one model call, then only code.
:::

The **reasons** list is the heart of it. Each check that fails adds a sentence that an adjuster understands, such as
`registration does not match the policy` or `above the pilot limit`.

No reasons: draft `pay`. Any reason: draft `refer`, with **every** reason listed, not just the first. And if the email cannot
be read at all, that is the one reason.

The draft also carries the six fields. So the adjuster sees at once what Claimdesk understood, and what the email left out:
an empty date, or `photos_attached: false`. Missing photos are not a reason to refer, because the rules for photos are not
written yet (chapter 3). But the adjuster can now ask for them on the first day.
:::

:::step{type=example title="Worked example: rules that collect reasons"}
This is only to read; it is not in your project. Checking a library loan the same way:

```python
def check_loan(member, book):
    reasons = []
    if member is None:
        reasons.append("unknown member")
    elif member["fines_rs"] > 100:
        reasons.append("unpaid fines")
    if book["on_loan"]:
        reasons.append("already on loan")
    return {"decision": "lend" if not reasons else "ask librarian",
            "reasons": reasons}

print(check_loan({"fines_rs": 250}, {"on_loan": True}))
# {'decision': 'ask librarian', 'reasons': ['unpaid fines', 'already on loan']}
```

- Each rule **appends** instead of returning early, so the librarian sees every problem at once.
- `elif` is used only where a rule depends on the one before (no member, no fines to check).
- The decision is computed from the reasons at the end, in one line, so it can never disagree with them.
:::

:::step{type=predict title="Guess first"}
:::question
E-24's email asks about policy DS-POL-40370 for car MH14HJ5656, with a new estimate of Rs 61,000. In the database,
DS-POL-40370 belongs to MH14PQ8899. Which reasons should the draft give?
:::
- [ ] None: the policy exists and is in force
- [x] Two: another registration, and an amount above the limit
- [ ] One: the amount is above the limit
:::explain
Two independent problems, so two reasons. The registration mismatch may be a typing mistake or something worse; either
way a person must look.
:::
:::

:::step{type=try title="A demo that always says refer"}
Start the service. It keeps running, so it needs a terminal of its own:

```bash run
cd /workspace/13-day-five-demo && uvicorn app:app --port 8000
```

It is ready when you see this line:

```text
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

Leave it running, and open a **second terminal** (the **+** next to the Terminal tab). Send the sample claim, E-01, a clean
one:

```bash run
cd /workspace/13-day-five-demo && curl -s -w '\n' localhost:8000/triage -H 'content-type: application/json' -d @data/sample.json
```

```text
{"draft":"refer","reasons":["not written yet"]}
```

`-d @data/sample.json` sends the content of that file as the request's body, and `-w '\n'` ends the output with a new line.
Now send a one-word "email". The file `data/short.json` holds just `{"email": "help"}`, and this time `-w` also prints the
status code:

```bash run
cd /workspace/13-day-five-demo && curl -s -w ' (HTTP %{http_code})\n' localhost:8000/triage -H 'content-type: application/json' -d @data/short.json
```

```text
{"draft":"refer","reasons":["not written yet"]} (HTTP 200)
```

The endpoint accepted "help" as if it were a claim. Once triage calls the model, every such request would cost a model call
for nothing.
:::

:::step{type=task task=triage_endpoint title="Your turn: the triage endpoint"}
Write `triage(body)` in `app.py`. It reads the email with `safe_extract`, finds the policy with `get_policy` (line 14),
collects the reasons, and returns the draft. These are the reasons, in this order:

| Reason | When |
|---|---|
| `no policy number` | the email gives none |
| `unknown policy` | the database has no such policy |
| `registration does not match the policy` | the email names another vehicle |
| `incident outside the policy period` | the date is before the policy's first day or after its last day |
| `no amount` | the email gives none |
| `above the pilot limit` | more than `PILOT_LIMIT_RS`; exactly Rs 50,000 is still in the pilot |

- The result is a dict with `draft` (`"pay"` without reasons, otherwise `"refer"`), `reasons`, and `fields`, the six fields
  as a dict (pydantic's `fields.model_dump()` gives it).
- When the email could not be read, there are no fields. Then the draft is `"refer"` with one reason, which begins with
  `could not read the email: ` and ends with the problem that `safe_extract` reported.
- An email may leave out the registration or the date. Then there is nothing to compare: skip that check, and the adjuster
  sees the empty field.

Your running service still has the old code. While you write, call your function directly, without the service. This command
gives it E-24's email (it is one call to the real model):

```bash run
cd /workspace/13-day-five-demo && python -c "import json; from app import *; print(triage(TriageIn(**json.load(open('data/e24.json')))))"
```

```text
{'draft': 'refer', 'reasons': ['registration does not match the policy', 'above the pilot limit'], 'fields': {'policy_no': 'DS-POL-40370', 'vehicle_reg': 'MH14HJ5656', 'incident_date': None, 'incident_type': 'other', 'amount_rs': 61000, 'photos_attached': False}}
```

Put `data/sample.json` in its place, and E-01 must come out as `pay`.

Press **Check**. It sends a clean claim, E-24's two problems, claims just inside and just outside the limits, claims with
fields missing, an unknown policy, and an answer that cannot be read.
:::

:::step{type=concept title="Guard the door before the model" file="13-day-five-demo/app.py" line="27-30"}
Every request that reaches `safe_extract` costs a model call. A request with an empty email, a single word, or someone
pasting a 50-page PDF as text should never get that far.

FastAPI checks request bodies with the pydantic model you declare, before your function runs. So limits belong there. The
library does it for the notes that readers write about a book (only to read):

```python
class NoteIn(BaseModel):
    text: str = Field(min_length=3, max_length=200)
```

For a claim email, the team picked these limits:

- At least 20 characters. Even "Scooter stolen DS-POL-40000" is longer.
- At most 8,000 characters (about 2,000 tokens). That is far beyond any real claim email. A longer one is probably a paste,
  or an attack.

When the body breaks the limits, FastAPI answers **422 Unprocessable Content** with the reason, and `triage` never runs. It
is the cheapest guard you will ever write: it stops waste and abuse before the first token.
:::

:::step{type=task task=input_guard title="Your turn: guard the door"}
Give the `email` of `TriageIn` the team's two limits: at least 20 characters, at most 8,000. Then try the one-word email.
`2>&1 | tail -4` keeps the last four lines of the error:

```bash run
cd /workspace/13-day-five-demo && python -c "from app import TriageIn; TriageIn(email='help')" 2>&1 | tail -4
```

```text
pydantic_core._pydantic_core.ValidationError: 1 validation error for TriageIn
email
  String should have at least 20 characters [type=string_too_short, input_value='help', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/string_too_short
```

This error is what you want. Inside the service, FastAPI turns it into the answer 422. If the command prints nothing, "help"
was accepted.

Press **Check**. It sends an empty email, "help", and 8,001 characters (all must be refused with 422, and none may reach the
model), and exactly 20 and exactly 8,000 characters (both allowed).
:::

:::step{type=history title="Demo or die"}
:::before{title="Before: papers nobody tried"}
For a long time, computing research was judged mostly by papers. An idea could sound convincing on paper and never meet
a real user.
:::

At the **MIT Media Lab**, founded in 1985 by Nicholas Negroponte and Jerome Wiesner, the working motto became **"Demo or
Die"**: an idea counted when it ran in front of people. Visitors, sponsors and students judged what they could see and
try, and the hard questions came from watching it work, or fail.

This is the lab's building in Cambridge, Massachusetts, with its newer extension under construction on the right. Most
of what was invented inside was judged by one test: does it work when someone walks up and tries it?

:::photo{src="/lesson-images/forward-deployed-engineer/fde-media-lab.webp" alt="A long white building with bands of windows on a street corner, and a newer glass and yellow building being built beside it." credit="Madcoverboy" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:MIT_Media_Lab.jpg"}
The MIT Media Lab, with its expansion under construction.
:::

FDE teams live by a version of the same rule: early, honest, working demos on the customer's own data, every week or two,
instead of a big reveal at the end. The web framework you are using for it, **FastAPI**, was created by Sebastián Ramírez
and first released in December 2018. It builds on pydantic (chapter 7), which is why the request limits in this chapter
are one line.

:::solved
Show working software on real cases early, so the customer's questions shape what is built next.
:::

:::timeline
- **1985** The MIT Media Lab opens; "Demo or Die" becomes its motto.
- **December 2018** FastAPI's first release.
- **Today** FDE teams demo on customer data every week or two.
:::

:::funfact
Joi Ito, the lab's director from 2011, proposed changing the motto to "Deploy or Die": building it so people use it every
day is the real test. That is what the rest of this course is about.
:::
:::

:::step{type=try title="The demo, for real"}
The running service still has the old code. Go to its terminal, stop it with **Ctrl + C**, and start it again:

```bash run
cd /workspace/13-day-five-demo && uvicorn app:app --port 8000
```

Now, in the second terminal, the claims from the meeting. Each one is a call to the real model. First **E-01**, a scooter hit
near Swargate:

```bash run
cd /workspace/13-day-five-demo && curl -s -w '\n' localhost:8000/triage -H 'content-type: application/json' -d @data/sample.json
```

```text
{"draft":"pay","reasons":[],"fields":{"policy_no":"DS-POL-40000","vehicle_reg":"MH12AB1234","incident_date":"2026-10-03","incident_type":"accident","amount_rs":12500,"photos_attached":true}}
```

`pay`, no reasons, every field correct. The adjuster checks it in seconds. Next **E-24**, the claim with the new estimate:

```bash run
cd /workspace/13-day-five-demo && curl -s -w '\n' localhost:8000/triage -H 'content-type: application/json' -d @data/e24.json
```

```text
{"draft":"refer","reasons":["registration does not match the policy","above the pilot limit"],"fields":{"policy_no":"DS-POL-40370","vehicle_reg":"MH14HJ5656","incident_date":null,"incident_type":"other","amount_rs":61000,"photos_attached":false}}
```

`refer`, with both problems named. Sunil nods: the registration is exactly what he would have caught. The date is `null`,
because the email gives none. Then **E-26**, an accident on 26 October:

```bash run
cd /workspace/13-day-five-demo && curl -s -w '\n' localhost:8000/triage -H 'content-type: application/json' -d @data/e26.json
```

```text
{"draft":"refer","reasons":["incident outside the policy period"],"fields":{"policy_no":"DS-POL-40925","vehicle_reg":"MH12LL6767","incident_date":"2026-10-26","incident_type":"accident","amount_rs":6800,"photos_attached":false}}
```

The policy ended on 20 October, six days earlier. And last, the one-word email:

```bash run
cd /workspace/13-day-five-demo && curl -s -w ' (HTTP %{http_code})\n' localhost:8000/triage -H 'content-type: application/json' -d @data/short.json
```

```text
{"detail":[{"type":"string_too_short","loc":["body","email"],"msg":"String should have at least 20 characters","input":"help","ctx":{"min_length":20}}]} (HTTP 422)
```

Refused at the door, without a model call.

:::tip
We sent the three claims three times each, and the answers were the same every time. If you see another answer, compare the
`fields` with the email: the model reads, so only the reading can change. If `curl` prints nothing, the service is not
running.
:::

Then the questions start, and they are the right ones. Finance: "How often is it right?" Priya: "What happens when the
model is down?" Meera: "Can we trust it on the claims you did not show?". Those are the next two parts of this course:
proving it works (Part 4), and running it safely every day (Part 5).

You can stop the service now, with **Ctrl + C** in its terminal.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `/triage` collect every reason instead of returning at the first problem?
:::
- [ ] The model writes a better draft when it gets a longer list of reasons
- [ ] A claim needs at least two reasons before the pilot refers it
- [x] The adjuster sees every problem at once and settles the claim in one go
:::explain
One reason at a time means the claim bounces back and forth. All reasons at once respects the adjuster's time.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where is the cheapest place to stop a junk request (an empty email or a 50-page paste)?
:::
- [x] In the request model, before our own code runs
- [ ] In the prompt, with one more sentence
- [ ] After the extraction, when all the fields come back empty
:::explain
A field limit costs nothing and runs before everything else. Anything later has already spent time or tokens.
:::
:::

:::step{type=deep-dive title="Go deeper: demos that win"}
**Rehearse on fresh data.** The day before, run the demo on claims from that week, not the ones you built with. If it
breaks, better then than in the room.

**Show the failure modes.** A refer with a good reason builds more trust than ten clean approvals. Prepare one claim the
system cannot read, and show that it says so.

**Record the questions.** The questions in the room are the real requirements for the next phase. Write them down with
who asked, and answer each one in writing within a week.

**Do not promise numbers yet.** "Right on most claims we tried" is honest; "98% accurate" is not, until Part 4 measures
it on a golden set.
:::

:::step{type=recap}
You can now:

- combine a model and code so that the model only reads and code makes every exact decision;
- build an endpoint that drafts pay or refer, with every reason in words an adjuster understands;
- guard an endpoint with request limits, so junk never costs a model call;
- run a demo that shows hard cases and builds trust.

That closes Part 3. Claimdesk reads emails, answers from the wording with citations, uses tools, offers them over MCP, and
triages claims behind an API. Next, chapter 14: "how often is it right?", answered with a golden set.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-13-notes.webp" alt="Handwritten notes about the day-five demo: The model reads, code decides. Collect every reason, not just the first. No reasons means pay, any reason means refer. Guard the door before the model runs. Show the hard cases in a demo. It drafts; the adjuster decides." ai="true"}
One page of notes for this chapter.
:::
:::

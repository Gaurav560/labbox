:::step{type=story title="Who may read a passenger's phone number?"}
A passenger who lost a laptop bag leaves a report with a phone number, so the desk can call when the bag turns up.
Staff need that number. The station screen that lists open reports does not, and neither does anyone who types
`/reports/1` into a browser. Today they all get it:

```json
{"id":1,"title":"grey laptop bag","line":"red","station":"Tech Park","contact":"98200 11111","details":"a tiger sticker on the front","status":"open"}
```

Showing less than you store is an old idea. Kobe's Rokko Liner runs past people's flats, so its windows frost over
on those sections: the train still passes, but the view inside the homes stays private.

:::photo{src="/lesson-images/fastapi/frost-glass-train.webp" alt="A train window with a white label in Japanese across it; outside, a blue sky with light clouds" credit="Hahifuheho" license="CC0" source="https://commons.wikimedia.org/wiki/File:Instant_frost_glass_on_Rokko_liner_20200812.jpg"}
A window on Kobe's Rokko Liner. The label says "Instant frost glass: it clouds over on some sections".
:::

:::mission
Make `GET /reports/{report_id}` and `GET /reports` show every report without its contact, using a response model.
:::
:::

:::step{type=concept title="The return type is a filter" file="07-responses/main.py" line="16-31"}
`main.py` has two models for a report:

```python
class ReportIn(BaseModel):       # what a passenger sends
    title: str = Field(min_length=3, max_length=60)
    line: Line
    station: str
    contact: str = Field(min_length=6, max_length=40)
    details: str | None = None


class ReportReceipt(BaseModel):  # what the passenger gets back
    id: int
    title: str
    status: str
```

`ReportReceipt` is short: the number to ask for, the title, and the status. Two of its fields the passenger never sends,
`id` and `status`, because Lostdesk decides them. Now look at `POST /reports`:

```python
@app.post("/reports")
def report_lost(report: ReportIn) -> ReportReceipt:
```

`-> ReportReceipt` is the function's **return type**. FastAPI reads it and uses it as the **response model**: whatever
the function gives back is checked against `ReportReceipt`, and only its fields are sent.

The route for one report has nothing like that yet. You will write a third model for it, `ReportPublic`. Press Play to see
what it will do there:

:::diagram{name="fastapi-response-filter"}
The function gives back the whole stored report; the return type keeps only the public fields.
:::
:::

:::step{type=try title="Stored is not shown" file="07-responses/main.py" line="45-63"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/07-responses && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

In the second terminal, send a new report, contact included, and then ask for it by its id:

```bash run
curl -s --json '{"title": "black wallet", "line": "red", "station": "Riverside", "contact": "98200 33333"}' localhost:8000/reports; echo
curl -s localhost:8000/reports/3; echo
```

```text
{"id":3,"title":"black wallet","status":"open"}
{"id":3,"title":"black wallet","line":"red","station":"Riverside","contact":"98200 33333","details":null,"status":"open"}
```

The same report, two answers. Both functions give back the stored dictionary, which holds the contact. The first one,
`POST /reports`, has a return type, so only the three fields of `ReportReceipt` went out. The two `GET` routes have none, so
they send the dictionary as it is, phone number and all. That is your task.
:::

:::step{type=concept title="Several shapes of one report"}
Real APIs usually have several models for one thing. FastAPI's docs call them **extra models**:

| Shape | Has | Who uses it |
|---|---|---|
| `ReportIn` | what the client may send: title, line, station, contact, details | the request body |
| stored report | everything: `id`, all of `ReportIn`, `status` | Lostdesk itself |
| `ReportReceipt` | what the passenger needs after sending it: id, title, status | the answer of `POST /reports` |
| `ReportPublic` | what anyone may see: you will decide it | the answers of the two `GET` routes |

Why not one model for everything? Because the client must not choose its own `id` or set `status` to `"returned"`,
and the public must not see the contact. So for every model you ask the same question: **who** reads or writes this, and
what do they need? Chapter 16 has a case where it matters even more: a user's password, which is stored only in scrambled
form, and never sent.
:::

:::step{type=example title="Worked example: the staff list"}
This is not in your project. Lostdesk's staff have private phone numbers, and the public page about them must not show
those:

```python
STAFF = {
    1: {"id": 1, "name": "Meera", "desk": "Riverside", "phone": "98200 44444"},
    2: {"id": 2, "name": "Arjun", "desk": "Airport", "phone": "98200 55555"},
}


class StaffPublic(BaseModel):
    id: int
    name: str
    desk: str


@app.get("/staff")
def list_staff() -> list[StaffPublic]:
    return list(STAFF.values())


@app.get("/staff/{staff_id}", response_model=StaffPublic)
def get_staff(staff_id: int) -> dict:
    return STAFF[staff_id]
```

`GET /staff/1` answers `{"id":1,"name":"Meera","desk":"Riverside"}`. The two routes show the two places where a response
model can stand:

1. As the **return type**, after the arrow. A list needs `list[...]` around the model; every person in it is filtered.
2. In the **decorator**, as `response_model=`. It does the same filtering and checking. When both are there, the
   decorator's `response_model` wins.

Which one is better? Look at `get_staff`: it really gives back a `dict`, and its return type says so. FastAPI's docs
advise `response_model=` for such a function. An editor that checks types would complain if a function promised a
`StaffPublic` and gave back a dictionary. FastAPI itself does not mind and filters in both cases, so in this course we
write the shorter one, the return type.
:::

:::step{type=concept title="When the answer does not fit"}
A response model also **checks**. If the function gives back something that lacks a required field, that is a bug in
Lostdesk, not in the request. We added a third person to that staff list, Kiran, and left out the desk. Then we asked for
`/staff/3`. The client got `500 Internal Server Error`, and the last lines in the server's terminal said:

```text
fastapi.exceptions.ResponseValidationError: 1 validation error:
  {'type': 'missing', 'loc': ('response', 'desk'), 'msg': 'Field required', 'input': {'id': 3, 'name': 'Kiran', 'phone': '98200 66666'}}

  File "/workspace/07-responses/staff.py", line 24, in get_staff
    GET /preview/fastapi-first-api/8000/staff/{staff_id}
```

`'loc': ('response', 'desk')`: the problem is in the **response**, and the two lines below it name the file, the line
and the route. A 500 is right here. The client did nothing wrong, so there is nothing for it to fix, and Lostdesk
refuses to send an answer that breaks its own published shape.
:::

:::step{type=predict title="Guess first"}
:::question
`get_report` returns the stored dictionary, which has a `contact`. Its return type is `ReportPublic`. Is the contact
in the answer?
:::
- [ ] Yes: the function returned it, so it is sent
- [x] No: only the model's own fields are sent
- [ ] Neither: the extra field causes a 500
:::explain
Extra fields are dropped, not refused. A 500 comes when a required field is missing, or when a value has the wrong type.
:::
:::

:::step{type=task task=public_report title="Your turn: a model for the public" file="07-responses/main.py" line="34"}
Anyone may ask Lostdesk about a lost thing, for example a passenger who found it on the next seat. Design what they see:

1. At the first TODO, write a model called `ReportPublic`. The public may know the number of a report (its `id`), what was
   lost, on which line and at which station, the details if there are any, and the status. The contact is for staff only.
   The names of the fields are the keys in `REPORTS`, and the types are up to you.
2. Make it the response model of `GET /reports/{report_id}`. The body of the function can stay as it is, and an unknown id
   must still give 404.

When it works, a report with details, one without, and one that does not exist look like this:

```bash run
curl -s localhost:8000/reports/1; echo
curl -s localhost:8000/reports/2; echo
curl -s -w "  %{http_code}\n" localhost:8000/reports/99
```

```text
{"id":1,"title":"grey laptop bag","line":"red","station":"Tech Park","details":"a tiger sticker on the front","status":"open"}
{"id":2,"title":"child's blue water bottle","line":"green","station":"Airport","details":null,"status":"open"}
{"detail":"No report with that id"}  404
```

Then press **Check**. (Is there a `ReportPublic` in your `main.py` already? Then the file is from an older version of this
lab. Read that model with the question above in mind, and go on with step 2.)

Three usual slips, all tried:

- `details: str`. Report 1 works, but report 2 has no details, and its request becomes a 500.
- `class ReportPublic(ReportIn)`, to save typing. A class that inherits gets **every** field of the class above it, also
  the contact, so the number is public again.
- Taking the contact out by hand, with `.pop("contact")` or `del`. The answer looks right, but the number is gone from
  `REPORTS` as well, and the desk cannot call the passenger any more. The stored report stays whole; only the answer is
  filtered.
:::

:::step{type=task task=report_list_public title="Your turn: the list, no contacts" file="07-responses/main.py" line="52-55"}
Make `GET /reports` show every report without its contact, again with your `ReportPublic`. This time the answer is a list
of them:

```bash run
curl -s localhost:8000/reports; echo
```

```text
[{"id":1,"title":"grey laptop bag","line":"red","station":"Tech Park","details":"a tiger sticker on the front","status":"open"},{"id":2,"title":"child's blue water bottle","line":"green","station":"Airport","details":null,"status":"open"}]
```

Then press **Check**, and look at `/docs`: both routes now show `ReportPublic` as their response, so callers can see
there is no contact to expect.

The usual slip: the response model for **one** report on the list route. The function gives back a list, the model wants
one report, and every request becomes a 500 with a `ResponseValidationError` in the terminal: `Input should be a valid
dictionary or object to extract fields from`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A route has `response_model=StaffPublic` in its decorator, and its function says `-> dict`. What shapes the answer?
:::
- [x] `StaffPublic`, from the decorator
- [ ] `dict`, from the function: every field is sent
- [ ] Neither: the two disagree, so the app does not start
:::explain
When both are present, `response_model` wins. The return type then only tells your editor what the function really gives
back.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
The answer is missing a field that the response model requires. Which status does the client get?
:::
- [ ] 200, with `null` for the missing field
- [ ] 422, as for any missing field
- [x] 500, a bug in the server
:::explain
422 means "your request is wrong". Here the server's own answer is wrong, so it is a 500, and the details go to the
server's log.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A client adds `"status": "returned"` to the body of `POST /reports`. Which status is stored?
:::
- [ ] `returned`, because the client sent it
- [x] `open`, because Lostdesk sets it
- [ ] None: the body is refused with a 422
:::explain
`ReportIn` has no `status`, so the extra field is dropped, and the function writes `"open"`. Input models hold what the
client may decide. Anything the server decides (ids, statuses, timestamps) belongs only in the stored data and the
output model.
:::
:::

:::step{type=deep-dive title="Go deeper: answers that skip the filter, empty fields, and inheritance"}
**Answers that skip the filter.** A function may also give back a finished response, such as
`JSONResponse(REPORTS[report_id])`. FastAPI sends it exactly as it is, with or without a response model. We tried it in a
route with `-> ReportPublic`: the contact went out. So give back the data itself, and let FastAPI build the response.

**Leaving out null fields.** `@app.get(..., response_model_exclude_none=True)` drops fields whose value is `None`,
so a report with no details simply has no `details` key. Handy for compact answers; but clients must then cope with a
missing key, so many teams keep the `null`.

**Sharing fields with inheritance.** Models are classes, so they can inherit:

```python
class ReportBase(BaseModel):
    title: str
    line: Line
    station: str
    details: str | None = None


class ReportIn(ReportBase):
    contact: str


class ReportPublic(ReportBase):
    id: int
    status: str
```

Each field is written once, and the contact stands only where it belongs. Chapter 13 uses exactly this pattern with a
database.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Use a function's return type (or `response_model=`) as a response model, for one object or a `list[...]`.
- Explain how it filters: extra fields are dropped, so stored secrets like a contact never leave the server.
- Read a `ResponseValidationError`: the server's own answer broke its model, so the client gets 500.
- Design a model for the people who read it, and keep apart what comes in, what is stored and what goes out.

:::photo{src="/lesson-images/fastapi/fa-07-sketch.webp" alt="Sketchnote: Response models. What Lostdesk stores and what it shows can differ. The return type decides the shape of every answer. Flow: the function returns stored data, FastAPI reads the return type, required fields are checked, every other field is dropped, public JSON goes out. Remember: Input model: what clients may send. Output model: what they may see; Extra fields are dropped; a missing one causes 500; Use list[Model] for a list; Secrets stay stored, never sent." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 8: status codes and errors of your own, like 201 Created and 409 Conflict.
:::

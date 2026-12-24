:::step{type=story title="How does a found umbrella get onto the shelf?"}
So far Lostdesk only answers questions. But the shelf changes all day: a cleaner finds a red scarf at University
station and has to log it; a passenger who lost a laptop bag wants to leave a report with a phone number. Both need
to **send** data to Lostdesk, not just ask.

A lost-property office has always worked this way. This is Berlin's, in January 1973. Every bag, pram and bicycle on
those shelves was brought in by someone, and it had to be written down before anyone could find it again.

:::photo{src="/lesson-images/fastapi/fundbuero-berlin.webp" alt="A black and white photo of a large room with tall wooden shelves packed with handbags, suitcases and briefcases; a man in a white coat pushes an old pram past a row of bicycles" credit="Klaus Franke, Bundesarchiv, Bild 183-M0125-421" license="CC BY-SA 3.0 de" source="https://commons.wikimedia.org/wiki/File:Bundesarchiv_Bild_183-M0125-421,_Fundb%C3%BCro_in_Berlin.jpg"}
The lost-property office in Berlin, 25 January 1973: shelves of handed-in bags, a pram and bicycles.
:::

On the web, sending data means a `POST` request with a **body**. Today Lostdesk accepts two kinds: a found item from
staff, and a lost report from a passenger. You describe each one as a small class, and FastAPI checks every field
before your code sees it.

:::mission
Add `POST /items`, which logs a found item, and `POST /reports`, which stores a passenger's report.
:::
:::

:::step{type=concept title="A body, described by a model" file="05-request-body/main.py" line="16-32"}
Query parameters are fine for a few short values. A report has five fields, one of them a sentence, so it travels in
the request's **body** as JSON:

```json
{"title": "grey laptop bag", "line": "red", "station": "Tech Park", "contact": "98200 11111"}
```

You describe its shape with a **Pydantic model**, a class that inherits from `BaseModel`. `main.py` already has two,
`FoundItemIn` for staff and `LostReport` for passengers:

```python
class LostReport(BaseModel):
    title: str
    line: Line
    station: str
    contact: str
    details: str | None = None
```

Each line is a field: a name and a type, exactly like a function parameter. `details` has a default, so it is
optional; every other field is required. It is the `= None` at the end that makes it optional. `str | None` alone only
says that the value may be `None` (`null` in JSON); the client would still have to send the field. And `line: Line`
reuses chapter 3's Enum, so only red, blue and green get in.

Then a route takes a model as a parameter. Here is one for a different body, a short note about a station, with its own
small model `Note`:

```python
@app.post("/notes")
def add_note(note: Note):
    ...
```

`@app.post` works like `@app.get`, for the method `POST`. The rule FastAPI follows for the parameters: a parameter in
the path is a path parameter; a parameter of a simple type (`int`, `str`) is a query parameter; a parameter whose type
is a Pydantic model is read from the **body**.
:::

:::step{type=history title="Where Pydantic came from"}
Pydantic is older than FastAPI. Samuel Colvin, a British developer, published its first version on 3 May 2017,
with one idea: use Python's type hints to check and convert data at runtime. FastAPI's author built on it a year and a
half later, and the two grew together.

:::timeline
- **2017** Pydantic 0.0.1 (3 May): models from type hints.
- **2018** FastAPI 0.1.0 (8 December) uses Pydantic for every body, query and response.
- **2023** Pydantic 2.0 (30 June): the checking core is rewritten in Rust, a fast compiled language. Pydantic's own
  docs show an example where it checks JSON about 3.5 times faster than the same checks hand-written in Python.
- **2023** FastAPI 0.100.0 (7 July) supports Pydantic 2.
:::

Pydantic is now used far beyond FastAPI: for settings files (chapter 19), for data pipelines, and by many AI
libraries to describe the structured answers they ask a model for.
:::

:::step{type=concept title="The body's journey"}
Press Play to follow one report:

:::diagram{name="fastapi-body"}
JSON text arrives, is parsed, is checked field by field against the model, missing optional fields get their defaults, and your function receives a ready object.
:::

Inside your function, `report` is a real object: `report.title` is a `str`, `report.line` is a `Line`. To store it
or send it back, turn it into a dictionary with `report.model_dump()`. Add `mode="json"` and every value becomes plain
JSON-ready data, so `line` is stored as the text `"blue"`, not as the Enum member.
:::

:::step{type=try title="Send a POST with curl" file="05-request-body/main.py" line="43-52"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/05-request-body && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

In the second terminal, send it a found item. curl needs three new options: `-X POST` for the method, `-H` for a header,
and `-d` for the body. The body stands in single quotes, so that the shell leaves the double quotes inside alone:

```bash run
curl -s -i -X POST localhost:8000/items -H "content-type: application/json" -d '{"title": "red scarf", "category": "clothing", "line": "blue", "station": "University"}'; echo
```

```text
HTTP/1.1 405 Method Not Allowed
date: Wed, 23 Dec 2026 21:27:17 GMT
server: uvicorn
allow: GET
content-length: 31
content-type: application/json

{"detail":"Method Not Allowed"}
```

Status 405: the path `/items` exists, but not for this method. The header `allow: GET` names the one method that works
today. Your first task adds the second one.

The header we sent, `content-type: application/json`, tells Lostdesk that the body is JSON. POST with JSON is so common
that curl has a short form for it. `--json '...'` does the work of `-X POST`, `-H` and `-d` together, and we will use
it from here on.
:::

:::step{type=concept title="Bad bodies, exact answers"}
What happens when a body does not fit its model? We sent five bad ones to a finished `POST /reports`. FastAPI refused
each with a 422 before the function ran, and your own route will answer the same:

| We sent | FastAPI answered |
|---|---|
| a report with no `contact` | `"type":"missing","loc":["body","contact"],"msg":"Field required"` |
| `"line": "Blue"` with a capital B | `"type":"enum","loc":["body","line"],"msg":"Input should be 'red', 'blue' or 'green'"` |
| `"title": 42`, a number | `"type":"string_type","loc":["body","title"],"msg":"Input should be a valid string"` |
| broken JSON, a comma before `}` | `"type":"json_invalid","loc":["body",43],"msg":"JSON decode error"`, with `"Expecting property name enclosed in double quotes"` |
| good JSON, but without the `content-type` header | `"type":"model_attributes_type","loc":["body"],"msg":"Input should be a valid dictionary or object to extract fields from"` |

Three things to notice. `loc` now starts with `"body"`, so the client knows where to look (for broken JSON, 43 is the
place in the text where reading stopped). Pydantic does not turn the number 42 into the text `"42"`: a string field
wants a string. (It does turn the text `"3"` into the number 3 for an `int` field, as you saw in the path; that
direction is safe, the other would hide mistakes.) And the last row is the most confusing message of the five. Without
the header, FastAPI does not read the body as JSON at all, so it sees one long text instead of an object. If you meet
it, look at your headers first.
:::

:::step{type=example title="Worked example: store, then answer"}
This route is not in your project. It stores a passenger's note about a station:

```python
NOTES: list[dict] = []


class Note(BaseModel):
    station: str
    text: str


@app.post("/notes")
def add_note(note: Note):
    stored = {"id": len(NOTES) + 1, **note.model_dump(mode="json")}
    NOTES.append(stored)
    return stored
```

1. `len(NOTES) + 1`: the first note gets id 1, the next id 2. This is safe only because notes are never removed.
2. `{"id": ..., **note.model_dump(...)}`: a new dictionary with the id first, then every field of the note (the `**`
   unpacks one dictionary into another).
3. Append it, and give back what was stored, so the client learns the new id.

Your two tasks have the same three parts: make an id, build a dictionary, store it and give it back. `POST /items`
needs another way to find its id, because items do leave the shelf.
:::

:::step{type=predict title="Guess first"}
:::question
Items 1, 2 and 3 were logged. Then item 2 was collected and taken out, so `FOUND` holds 1 and 3. Now a red scarf comes
in. Which id should it get?
:::
- [ ] 2, because that number is free again
- [ ] 3, because it is the third item on the shelf
- [x] 4, one more than the biggest id
:::explain
Id 3 is taken: storing the scarf there would wipe out the silver phone. Id 2 is free, but someone may still hold a slip
that says "item 2", and it would now point to a scarf. So an old id should not be given out again. `max(FOUND)` gives the
biggest key of a dictionary, and the next id is one more than that. Counting with `len` would give the third item's
number, 3. (One gap is left: when the newest item itself is taken out, its number does come back. Chapter 13 returns to
this.)
:::
:::

:::step{type=task task=found_item title="Your turn: log a found item" file="05-request-body/main.py" line="55-56"}
Add `POST /items`. It takes a `FoundItemIn` as its body, stores it in `FOUND` under the next id (one more than the
biggest id so far), and gives back the stored item, id included.

Save the file; the server in the first terminal starts again by itself. Then log the scarf and ask for it by its new
id:

```bash run
curl -s --json '{"title": "red scarf", "category": "clothing", "line": "blue", "station": "University"}' localhost:8000/items; echo
curl -s localhost:8000/items/4; echo
```

```text
{"id":4,"title":"red scarf","category":"clothing","line":"blue","station":"University"}
{"id":4,"title":"red scarf","category":"clothing","line":"blue","station":"University"}
```

A body with `"line": "purple"`, or without a `station`, gives 422 by itself, because the model says so. (Status 200 is
FastAPI's default; chapter 8 changes it to the more precise 201 Created.)

You can also send it without curl. Open `/docs` in the Preview, click `POST /items`, then **Try it out**. The page shows
an example body built from your model, sends it for you, and shows the answer.

Then press **Check**.

The usual slip: `FOUND[new_id] = item`, storing the model object itself, without its id. `POST /items` still answers
something, but `GET /items/4` gives back the scarf with no `"id"` in it. Store a dictionary that has the id.

One thing to know: `FOUND` lives in the server's memory. Every time you save `main.py`, the server starts again with its
three items, and the next id is 4 again.
:::

:::step{type=task task=report_lost title="Your turn: a passenger's report" file="05-request-body/main.py" line="59-60"}
Add `POST /reports`. It takes a `LostReport`, adds it to `REPORTS` with an id (1 for the first, 2 for the next) and
gives back what was stored. `GET /reports`, already in the file, lists them. When it works:

```bash run
curl -s --json '{"title": "grey laptop bag", "line": "red", "station": "Tech Park", "contact": "98200 11111"}' localhost:8000/reports; echo
curl -s localhost:8000/reports; echo
```

```text
{"id":1,"title":"grey laptop bag","line":"red","station":"Tech Park","contact":"98200 11111","details":null}
{"reports":[{"id":1,"title":"grey laptop bag","line":"red","station":"Tech Park","contact":"98200 11111","details":null}]}
```

`details` is `null` (JSON's word for `None`) because it was not sent. Now leave out the `contact`, which is required:

```bash run
curl -s -w "  %{http_code}\n" --json '{"title": "grey laptop bag", "line": "red", "station": "Tech Park"}' localhost:8000/reports
```

```text
{"detail":[{"type":"missing","loc":["body","contact"],"msg":"Field required","input":{"title":"grey laptop bag","line":"red","station":"Tech Park"}}]}  422
```

Then press **Check**.

The usual slips: `"id": len(REPORTS)`, which gives the first report id 0; and forgetting to `append`, so the answer
looks right but `GET /reports` stays empty. The check sends two reports and then lists them.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`def create(item: FoundItemIn, notify: bool = False)` on `POST /items`. Where does `notify` come from?
:::
- [x] The query string: `?notify=true`
- [ ] The body, as one more field of the item
- [ ] A header with the name `notify`
:::explain
A simple type outside the path is a query parameter. Only the parameter whose type is a model is read from the body.
A header needs its own word in the signature, which you meet in chapter 10.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Someone deletes the `= None`, so the model says only `details: str | None`. A client sends a report without `details`.
What happens?
:::
- [ ] The function runs, and `report.details` is `None`
- [x] FastAPI answers 422: field required
- [ ] The function runs, and `report.details` is `""`
:::explain
The default is what makes a field optional. `str | None` says which values are allowed, and `None` is one of them, but
the client has to send it: `"details": null` would pass.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A client sends `"title": 42` to a model with `title: str`. What does Pydantic do?
:::
- [x] It refuses it: a number is not text
- [ ] It turns it into the text `"42"`
- [ ] It keeps the number 42 as it is
:::explain
A number where text was expected is more likely a mistake than a title. Pydantic converts text to numbers where the
meaning is clear, like `"3"` for an `int`, but refuses to guess the other way round.
:::
:::

:::step{type=deep-dive title="Go deeper: strict mode, extra fields, and where the data really goes"}
**Extra fields.** By default a model ignores fields it does not know: a body with `"colour": "red"` is accepted and
the colour silently dropped. `model_config = {"extra": "forbid"}` refuses them, as chapter 4 did for query parameters.

**Strict mode.** `model_config = {"strict": True}` turns off even the safe conversions, so `"3"` for an `int` field is
refused. Use it with care on a request body. FastAPI turns the JSON into plain Python values first, and in strict mode a
plain text is not good enough for an Enum or a date: `"line": "red"` is refused with `Input should be an instance of
Line`.

**Memory is not storage.** `FOUND` and `REPORTS` live in the server's memory. Restart the server, and every new item
and report is gone; run two copies of the server, and each has its own shelf. Chapter 12 moves them into a real
database.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Describe a request body with a Pydantic model: required fields, optional fields with defaults, Enum fields.
- Write `POST` routes that take a model, and know how FastAPI tells body, path and query parameters apart.
- Read the 422s for bodies: `missing`, `enum`, `string_type`, `json_invalid`, with `loc` starting at `"body"`.
- Store what arrives with an id and `model_dump(mode="json")`, and give back what was stored.

:::photo{src="/lesson-images/fastapi/fa-05-sketch.webp" alt="Sketchnote: Request bodies. Data to create something travels in the body of a POST request as JSON. A Pydantic model describes it and checks it. Flow: JSON body arrives, parsed into a dictionary, checked against the model, defaults fill the gaps, your function gets an object. Remember: A parameter whose type is a model comes from the body; Fields without a default are required; model_dump() turns the object back into a dictionary; The next id is one more than the biggest so far." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 1. Lostdesk answers questions, checks its inputs and accepts new data. Next, Part 2: models
and responses, starting with richer models.
:::

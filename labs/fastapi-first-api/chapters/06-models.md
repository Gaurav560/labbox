:::step{type=story title="Where exactly was it found, and when?"}
Chapter 5's models accepted almost anything with the right field names. A title of one letter, `"x"`, went straight
onto the shelf. Nobody recorded **when** an item was found, so nobody could tell a scarf found this morning from one
that has waited three months. And a line and a station are really one fact, "red line, Riverside", stored as two
loose fields.

Today the found-item model grows up: rules on each field, a real date, a short list of tags, and a location that is
a small model of its own, inside the item.

:::mission
Give `FoundItemIn` a title of 3 to 60 characters, a `found_on` date and up to five `tags`, and move `line` and
`station` into a nested `Location` model.
:::
:::

:::step{type=concept title="Field: rules for one field" file="06-models/sighting.py" line="12-16"}
In chapter 4, `Query(...)` put rules on a query parameter. Inside a model, the same job is done by `Field(...)`. This
chapter's folder has a small model to show it, in the file `sighting.py`. A passenger saw something on a train and
writes to Lostdesk:

```python
class Sighting(BaseModel):
    note: str = Field(min_length=10, max_length=200)
    seen_on: date
    contact: Contact
    photos: list[str] = Field(default=[], max_length=3)
```

- `note` is a text of 10 to 200 characters. `Field(...)` stands where a default would stand, but there is no
  `default=` in it, so the field is still required.
- `seen_on` is a real date, not just any text. It is required too.
- `contact` has another model as its type. That is the step after the next one.
- `photos` is a list of texts, the names of picture files. Here the default goes inside `Field`: an empty list when
  nothing is sent, at most three items. For a list, `max_length` counts items, not characters.

`Field` takes the rules you already know (`min_length`, `max_length`, `ge`, `le`, `pattern`), plus a few for
documentation, like `examples=["black umbrella"]`, which `/docs` shows as the sample value.

| Field type | JSON sends | Python gets |
|---|---|---|
| `str` | `"black umbrella"` | a string |
| `date` | `"2026-11-27"` | a `datetime.date` |
| `list[str]` | `["wool", "long"]` | a list of strings |
| `Category` (an Enum) | `"clothing"` | `Category.clothing` |
| `Contact` (a model) | `{"name": "Divya", "phone": "98200 11111"}` | a `Contact` object |
:::

:::step{type=history title="Why dates travel as 2026-11-27"}
JSON has no date type, only text and numbers. So a date has to travel as text, and the question is which text.
`11/12/2026` is 12 November in the United States and 11 December almost everywhere else.

In 1988 the International Organization for Standardization published **ISO 8601**: year, month, day, the biggest unit
first, `2026-11-27`. It cannot be misread, and it even sorts correctly as plain text. Almost every API uses it, and
Pydantic reads and writes it by default.

A date written the other way, `"27/11/2026"`, is refused by a `date` field, with this message:

```text
Input should be a valid date or datetime, invalid character in year
```

Pydantic read `27/1` as the start of a year, met the `/`, and gave up. A date with a time in it,
`"2026-11-27T10:30:00"`, is refused too: `Datetimes provided to dates should have zero time - e.g. be exact dates`. You
will see both messages in a moment.
:::

:::step{type=concept title="A model inside a model" file="06-models/sighting.py" line="7-16"}
A name and a phone number are two facts that always travel together. So they get a model of their own, and that model
becomes the type of a field in another one:

```python
class Contact(BaseModel):
    name: str = Field(min_length=2)
    phone: str = Field(pattern=r"^[0-9 ]{8,15}$")


class Sighting(BaseModel):
    note: str = Field(min_length=10, max_length=200)
    contact: Contact
```

(`pattern` allows only digits and spaces here, 8 to 15 of them. We left out the other two fields to save space.) The
JSON nests the same way:

```json
{"note": "A grey bag under the last seat", "contact": {"name": "Divya", "phone": "98200 11111"}}
```

And so do the errors. If the phone number is wrong, its `loc` is `["body","contact","phone"]`. It reads like an
address: in the body, inside contact, the field phone. A phone app can point at exactly the right box on its form. The
same `Contact` can be used again in every model that needs a person: reports, sightings, claims.
:::

:::step{type=example title="Worked example: a sighting, checked" file="06-models/sighting.py" line="19-42"}
You do not need a server to try a model. `sighting.py` gives its model a few dictionaries and prints what Pydantic
says, with the same check FastAPI runs on a request body. In the second terminal:

```bash run
cd /workspace/06-models && python3 sighting.py
```

```text
A good sighting
  accepted: {'note': 'A grey bag under the last seat', 'seen_on': '2026-11-27', 'contact': {'name': 'Divya', 'phone': '98200 11111'}, 'photos': []}
A note of three letters, and a phone number with letters in it
  refused:  ('note',) String should have at least 10 characters
  refused:  ('contact', 'phone') String should match pattern '^[0-9 ]{8,15}$'
Four photos
  refused:  ('photos',) List should have at most 3 items after validation, not 4
Three ways to write a date
  refused:  ('seen_on',) Input should be a valid date or datetime, invalid character in year
  refused:  ('seen_on',) Datetimes provided to dates should have zero time - e.g. be exact dates
  refused:  ('seen_on',) Input should be a valid date or datetime, input is too short
```

1. The good one had no `photos`, and the answer has `'photos': []`: the default filled the gap.
2. Two mistakes in one sighting gave two lines. The second one starts with `('contact', 'phone')`, the path into the
   nested model. (There is no `body` in front, because this was not a request.)
3. The last three are dates in a form that Pydantic does not accept.

This is a good place to play. Change a rule or a value in `sighting.py`, save, and run it again.
:::

:::step{type=try title="What does your model promise today?" file="06-models/main.py" line="30-38"}
Now your own model, `FoundItemIn` in `main.py`. Stop the server of the last chapter (**Ctrl + C** in its terminal), and
start this chapter's Lostdesk there:

```bash run
cd /workspace/06-models && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

Every rule of a model is published for the people who call Lostdesk. Open `/docs` in the Preview: under **Schemas** at
the bottom, `FoundItemIn` lists its fields. The same facts stand in `/openapi.json`. `grep -A 5` prints the line it
finds and the five lines after it:

```bash run
curl -s localhost:8000/openapi.json | python3 -m json.tool | grep -A 5 '"FoundItemIn": {'
```

```text
            "FoundItemIn": {
                "properties": {
                    "title": {
                        "type": "string",
                        "title": "Title"
                    },
```

A title is a string, and that is all it promises. In your first task you will see this change.
:::

:::step{type=predict title="Guess first"}
:::question
Your `FoundItemIn` has no field `found_on` yet. A client sends `"found_on": "2026-11-27"` and `"colour": "red"` anyway.
What happens?
:::
- [ ] 422, because of the unknown fields
- [ ] 200, and both fields are stored with it
- [x] 200, and both fields are dropped
:::explain
Try it: `/docs` or curl gives back `{"id":2,"title":"x","category":"clothing","line":"blue","station":"U"}` for such an
item. By default a model ignores fields it does not know, and nobody is told. That is why a field must be in the model
before Lostdesk can keep it. (And why the title `"x"` got in: there is no rule yet.)
:::
:::

:::step{type=task task=item_fields title="Your turn: a title rule, a date and tags" file="06-models/main.py" line="31-34"}
In `FoundItemIn`:

- `title`: 3 to 60 characters;
- add `found_on`, a `date`, required;
- add `tags`, a list of texts, at most 5, an empty list when not sent.

Then `POST /items` keeps the date and the tags, and refuses a two-letter title, a date like `"yesterday"`, six tags, or
no `found_on` at all. (`date` is already imported at the top of the file.) When it works, this item comes back whole:

```bash run
curl -s --json '{"title": "red scarf", "category": "clothing", "line": "blue", "station": "University", "found_on": "2026-11-27", "tags": ["wool", "long"]}' localhost:8000/items; echo
```

```text
{"id":2,"title":"red scarf","category":"clothing","line":"blue","station":"University","found_on":"2026-11-27","tags":["wool","long"]}
```

And the new rule for the title is published:

```bash run
curl -s localhost:8000/openapi.json | python3 -m json.tool | grep -A 5 '"FoundItemIn": {'
```

```text
            "FoundItemIn": {
                "properties": {
                    "title": {
                        "type": "string",
                        "maxLength": 60,
                        "minLength": 3,
```

Then press **Check**. You can do this task before or after the next one: the check sends the location flat or nested,
whichever your model expects. (The first command above sends it flat, the way your model has it now.)
:::

:::step{type=task task=nested_location title="Your turn: a nested Location" file="06-models/main.py" line="27-36"}
A line and a station are one fact: a place. Write a model `Location` with `line` (a `Line`) and `station` (a text of 2
to 40 characters). Then give `FoundItemIn` one field `location` of that type, instead of `line` and `station`.

When both tasks are done, this body is accepted, and stored with the location nested:

```bash run
curl -s --json '{"title": "red scarf", "category": "clothing", "location": {"line": "blue", "station": "University"}, "found_on": "2026-11-27", "tags": ["wool", "long"]}' localhost:8000/items; echo
```

```text
{"id":2,"title":"red scarf","category":"clothing","location":{"line":"blue","station":"University"},"found_on":"2026-11-27","tags":["wool","long"]}
```

`"line"` and `"station"` at the top level are now refused with 422. (Item 1 in `FOUND` keeps its old, flat shape: a model
checks what comes in with a request, not what stands in your file already. You may change it by hand.) And a place with
two mistakes in it gives two problems, each with its full path:

```bash run
curl -s --json '{"title": "red scarf", "category": "clothing", "location": {"line": "pink", "station": "U"}, "found_on": "2026-11-27"}' localhost:8000/items; echo
```

```text
{"detail":[{"type":"enum","loc":["body","location","line"],"msg":"Input should be 'red', 'blue' or 'green'","input":"pink","ctx":{"expected":"'red', 'blue' or 'green'"}},{"type":"string_too_short","loc":["body","location","station"],"msg":"String should have at least 2 characters","input":"U","ctx":{"min_length":2}}]}
```

Then press **Check**.

The usual slip: defining `Location` **below** `FoundItemIn`. Python reads the file top to bottom, so
`location: Location` would name a class that does not exist yet, and the file stops with `NameError: name 'Location'
is not defined`. Write the smaller model first.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`tags: list[str] = Field(default=[], max_length=5)`. What does `max_length` count?
:::
- [ ] Characters in each tag
- [x] Items in the list
- [ ] Characters in the whole list
:::explain
On a list, `max_length` limits how many items it holds. To limit each tag's length you would need a rule on the
item type itself.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which date text does Pydantic accept for a `date` field?
:::
- [x] `"2026-11-27"`
- [ ] `"27/11/2026"`
- [ ] `"2026-27-11"`
:::explain
ISO 8601 goes from big to small: year, month, day, with dashes. With the day in the middle, 27 stands where the month
belongs, and there is no month 27.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
The `station` inside a `location` breaks a rule. What does its `loc` look like?
:::
- [ ] `["body", "station"]`
- [x] `["body", "location", "station"]`
- [ ] `["body", "station", "location"]`
:::explain
`loc` is the full path into the body, from the outside in, one step per level of nesting.
:::
:::

:::step{type=deep-dive title="Go deeper: your own checks with field_validator"}
Some rules are not about length or range. "A found item cannot be found in the future" needs a little code.
Pydantic's `field_validator` runs a method of yours on one field:

```python
from pydantic import field_validator


class FoundItemIn(BaseModel):
    title: str
    found_on: date

    @field_validator("found_on")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("found_on cannot be in the future")
        return value
```

We ran it and sent `"2035-01-01"`. The `ValueError` became a normal 422:

```text
{"detail":[{"type":"value_error","loc":["body","found_on"],"msg":"Value error, found_on cannot be in the future","input":"2035-01-01","ctx":{"error":{}}}]}
```

The method must give back the value (possibly changed, for example `value.strip()` on a text). For rules that
involve two fields at once ("returned_on must be after found_on"), Pydantic has `model_validator`.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Put rules on model fields with `Field(...)`: lengths, ranges, patterns, defaults and examples.
- Use `date` fields, and explain why dates travel as ISO 8601 text, `2026-11-27`.
- Use lists with a limit, `list[str]` with `Field(default=[], max_length=5)`.
- Nest one model in another, read errors with paths like `["body","location","line"]`, and see it all in `/docs`.

:::photo{src="/lesson-images/fastapi/fa-06-sketch.webp" alt="Sketchnote: Fields and nested models. Field puts rules on one field of a model. A model can be the type of a field, so the JSON nests. Flow: JSON body, outer model checks its fields, nested model checks its own, any problem: 422 with a path, a ready object. Remember: Field(min_length, max_length, ge, le, pattern); Dates travel as year-month-day text; By default, a model ignores fields it does not know; Write the smaller model first." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 7: response models, so that what Lostdesk stores and what it shows can differ.
:::

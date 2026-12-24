:::step{type=story title="The umbrella moved to another shelf"}
Items on a lost-property shelf do not stay still. The blue school bag moves from shelf B-11 to B-12 to make room. A
title turns out to be wrong ("silver phone" was really grey). An item is collected by its owner and has to leave the
records. So far Lostdesk can create and read; today it learns to **change** and to **remove**.

Records like these have always been kept up to date by hand. This drawer at the Library of Congress holds index cards
typed one by one; correcting a record meant finding its card and changing just that card.

:::photo{src="/lesson-images/fastapi/card-catalog.webp" alt="A long metal drawer full of typed index cards standing on end, pulled out of a cabinet and resting on a wooden table" credit="Michael Holley" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Copyright_Card_Catalog_Drawer.jpg"}
A drawer of copyright catalog cards at the Library of Congress, Washington.
:::

:::mission
Add `PATCH /items/{item_id}`, which changes only the fields that were sent, and `DELETE /items/{item_id}`, which
removes an item and answers 204 No Content.
:::
:::

:::step{type=concept title="PUT replaces; PATCH changes a part" file="09-updates/main.py" line="52-56"}
HTTP has two methods for changing something, and they mean different things:

| Method | The body holds | Fields not sent |
|---|---|---|
| `PUT /items/2` | the **whole** new item | must be sent anyway: PUT replaces everything |
| `PATCH /items/2` | only the fields to change | stay as they were |

`main.py` already has `PUT`:

```python
@app.put("/items/{item_id}")
def replace_item(item_id: int, item: FoundItemIn):
    find(item_id)
    FOUND[item_id] = {"id": item_id, **item.model_dump(mode="json")}
    return FOUND[item_id]
```

It takes a full `FoundItemIn`, so every field is required. `find(item_id)` is a small helper above the routes: it gives
back the item or raises the 404, so every route that needs an existing item says so in one line.
:::

:::step{type=try title="Move the bag with PUT" file="09-updates/main.py" line="47-56"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/09-updates && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

In the second terminal, look at the bag, and then ask PUT to move it. `-X PUT` sets the method; `--json` alone would send
a `POST`:

```bash run
curl -s localhost:8000/items/2; echo
curl -s -w "  %{http_code}\n" -X PUT --json '{"shelf": "B-12"}' localhost:8000/items/2
```

```text
{"id":2,"title":"blue school bag","line":"blue","station":"Old Market","shelf":"B-11"}
{"detail":[{"type":"missing","loc":["body","title"],"msg":"Field required","input":{"shelf":"B-12"}},{"type":"missing","loc":["body","line"],"msg":"Field required","input":{"shelf":"B-12"}},{"type":"missing","loc":["body","station"],"msg":"Field required","input":{"shelf":"B-12"}}]}  422
```

PUT refused, because `title`, `line` and `station` are missing. To move one bag to one shelf, it wants the whole bag
described again. That is what PATCH is for.
:::

:::step{type=concept title="A model where everything is optional" file="09-updates/main.py" line="25-31"}
PATCH needs a body in which every field may be left out:

```python
class ItemUpdate(BaseModel):
    title: str | None = None
    line: Line | None = None
    station: str | None = None
    shelf: str | None = None
```

But now there is a puzzle. `{"shelf": "S-1"}` gives an `ItemUpdate` whose `title` is `None`. Did the client mean
"leave the title alone", or "set the title to nothing"? Pydantic remembers which fields were really **set**, and
`model_dump(exclude_unset=True)` gives back only those. See the difference in the second terminal:

```bash run
cd /workspace/09-updates && python3 -c '
from main import ItemUpdate
changes = ItemUpdate(shelf="S-1")
print(changes.model_dump())
print(changes.model_dump(exclude_unset=True))'
```

```text
{'title': None, 'line': None, 'station': None, 'shelf': 'S-1'}
{'shelf': 'S-1'}
```

What would the first one do to a stored item? We merged it into item 3 on purpose, and got
`{'id': 3, 'title': None, 'line': None, 'station': None, 'shelf': 'S-1'}`. One change of shelf wiped three fields. Press
Play to see it done right:

:::diagram{name="fastapi-patch-merge"}
exclude_unset keeps only the fields the client sent, so merging them changes nothing else.
:::

"Set" is not the same as "not `None`". A client may send `{"shelf": null}` on purpose, because the bag stands at the desk
and is on no shelf right now. That field was set, so it is kept.
:::

:::step{type=example title="Worked example: merging a dictionary"}
`dict.update` copies keys from one dictionary into another, overwriting the ones that exist:

```python
item = {"id": 2, "title": "blue school bag", "shelf": "B-11"}
item.update({"shelf": "B-12"})
# item is now {"id": 2, "title": "blue school bag", "shelf": "B-12"}
```

1. `shelf` existed, so its value changed.
2. `id` and `title` were not in the second dictionary, so they stayed.
3. `update` changes the dictionary in place and gives back `None`; return `item` itself afterwards.

`FOUND[2]` is that same dictionary object, so changing `item` changes what is stored.
:::

:::step{type=task task=patch_item title="Your turn: PATCH" file="09-updates/main.py" line="59"}
Add `PATCH /items/{item_id}`. It takes an `ItemUpdate`, changes only the fields that were sent, and gives back the
whole item. A field sent as `null` was sent, so it becomes `null`. A wrong line still gives 422, and an unknown id gives
404. When it works:

```bash run
curl -s -w "  %{http_code}\n" -X PATCH --json '{"shelf": "B-12"}' localhost:8000/items/2
curl -s -w "  %{http_code}\n" -X PATCH --json '{"shelf": null}' localhost:8000/items/2
curl -s -w "  %{http_code}\n" -X PATCH --json '{"shelf": "B-12"}' localhost:8000/items/99
```

```text
{"id":2,"title":"blue school bag","line":"blue","station":"Old Market","shelf":"B-12"}  200
{"id":2,"title":"blue school bag","line":"blue","station":"Old Market","shelf":null}  200
{"detail":"No item with that id"}  404
```

Then press **Check**.

The usual slip: giving back what `update` gives back. `dict.update` changes the dictionary and returns `None`, so the
client would read `null`.
:::

:::step{type=concept title="DELETE, and an answer with nothing in it"}
Removing is the simplest change of all. Python's `del` takes a key out of a dictionary:

```python
shelves = {"B-11": "blue school bag", "U-03": "black umbrella"}
del shelves["U-03"]
# shelves is now {"B-11": "blue school bag"}
```

The interesting question is what to answer. There is nothing left to show, so the right status is **204 No Content**:
"it worked, and the body is empty on purpose". You set it where you set the 201 in chapter 8, in the decorator, with the
name `status.HTTP_204_NO_CONTENT`.

A 204 must not have a body. FastAPI makes sure: we returned a dictionary from a 204 route by mistake, and the client
still received an empty body. So let the function give back nothing at all, or `Response(status_code=204)`, which says
what you mean.

And deleting twice? The second time there is nothing to delete, so the honest answer is a 404.
:::

:::step{type=predict title="Guess first"}
:::question
A client sends `PATCH /items/2` with an empty body, `{}`. What happens?
:::
- [ ] 422, because nothing was sent
- [x] 200, and the item is unchanged
- [ ] 200, and every field becomes `null`
:::explain
Every field of `ItemUpdate` is optional, and `exclude_unset=True` gives an empty dictionary, so the update changes
nothing.
:::
:::

:::step{type=task task=delete_item title="Your turn: DELETE" file="09-updates/main.py" line="62"}
Add `DELETE /items/{item_id}`: it removes the item and answers **204** with no body. An unknown id gives 404 (`find`
does that). Other items stay where they are. When it works, delete the umbrella, look for it, and delete it once more:

```bash run
curl -s -i -X DELETE localhost:8000/items/1
curl -s -w "  %{http_code}\n" localhost:8000/items/1
curl -s -w "  %{http_code}\n" -X DELETE localhost:8000/items/1
```

```text
HTTP/1.1 204 No Content
date: Wed, 23 Dec 2026 21:44:16 GMT
server: uvicorn

{"detail":"No item with that id"}  404
{"detail":"No item with that id"}  404
```

The first answer has headers and an empty line, and then nothing. (If your function gives back nothing at all, FastAPI adds
one more header, `content-type: application/json`. The body is just as empty.) Then press **Check**.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which method moves the bag to shelf B-12 without sending its title, line and station again?
:::
- [x] PATCH
- [ ] PUT
- [ ] POST
:::explain
PATCH changes part of something; PUT replaces all of it, and POST makes something new.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `model_dump(exclude_unset=True)` leave out?
:::
- [ ] Fields whose value is `None`
- [ ] Fields that have a default in the class
- [x] Fields the client did not send
:::explain
It is about what was set, not about the value. A client may send `"shelf": null` on purpose, and that is kept.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A client sends `DELETE /items/1` twice. What does the second one get?
:::
- [ ] 204 again: the item is gone, as asked
- [x] 404: there is no item 1 any more
- [ ] 409: it clashes with the first one
:::explain
`find` looks first, and finds nothing. The first one got 204, because an empty body was all there was to say; a 200 with
nothing in it would leave the client wondering whether something went missing.
:::
:::

:::step{type=deep-dive title="Go deeper: idempotent methods, and soft deletes"}
**Idempotent** means "doing it twice has the same effect as doing it once". `PUT` and `DELETE` are idempotent by
design: replacing an item with the same data twice, or deleting it twice, leaves the same state (the second DELETE
says 404, but nothing more changes). `POST` is not: posting the same found item twice logs two items. That is why
programs may repeat a failed `PUT` or `DELETE` by themselves, while a browser asks you before it sends a form again.

**Soft deletes.** Real lost-property systems rarely forget anything: the law may require them to keep records for
years. Instead of deleting, they set `"status": "returned"` with a date, and the lists hide those items. A `DELETE`
route can do exactly that, and still answer 204.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Tell PUT (replace the whole thing) from PATCH (change a part), and write both.
- Build an update model with every field optional, and merge only what was sent with `exclude_unset=True`.
- Write a DELETE route that answers 204 No Content, and 404 when there is nothing to delete.
- Explain idempotent methods, and why real systems often prefer a soft delete.

:::photo{src="/lesson-images/fastapi/fa-09-sketch.webp" alt="Sketchnote: PUT, PATCH and DELETE. PUT replaces the whole thing. PATCH changes only the fields that were sent. DELETE removes it. Flow: PATCH body arrives, every field optional, keep only the fields sent, merge into the stored item, give back the whole item. Remember: exclude_unset keeps only the fields the client set; A plain model_dump() would wipe the others; DELETE answers 204 with no body; PUT and DELETE are idempotent; POST is not." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 10: headers, forms and files, so a found item can get a photo.
:::

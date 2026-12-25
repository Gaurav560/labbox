:::step{type=story title="A shelf you can search, fix and clear"}
Chapter 12 could save a found item and read it back. A real desk needs more every hour: "anything from Riverside?",
"anything with umbrella in its title?", "mark the phone as returned, its owner just collected it", "that entry was a
mistake, remove it". Four kinds of work, known everywhere by their initials: **CRUD**, Create, Read, Update, Delete.

There is a second problem hiding in chapter 12. One class, `Item`, was the table **and** the answer, so everything that
the table holds goes out to everyone, also a column that somebody adds next year. Today Lostdesk gets a small family of
models, one for each direction, and lets the database do the searching.

:::mission
Make `GET /items` filter by `station` and by words in the title, in SQL, and add `PATCH /items/{item_id}`, which
changes only the fields that were sent and saves them.
:::
:::

:::step{type=concept title="A family of models" file="13-crud/main.py" line="9-33"}
`main.py` follows the pattern of FastAPI's own SQL tutorial:

```python
class ItemBase(SQLModel):                 # the fields everyone shares
    title: str = Field(min_length=3, max_length=60, index=True)
    category: str
    station: str = Field(index=True)


class Item(ItemBase, table=True):         # the table: adds id and status
    id: int | None = Field(default=None, primary_key=True)
    status: str = "held"


class ItemCreate(ItemBase):               # what staff send: exactly the shared fields
    pass


class ItemPublic(ItemBase):               # what everyone sees: id and status are always there
    id: int
    status: str


class ItemUpdate(SQLModel):               # PATCH: every field optional
    title: str | None = Field(default=None, min_length=3, max_length=60)
    category: str | None = None
    station: str | None = None
    status: str | None = None
```

`class Item(ItemBase, table=True)` means: everything that `ItemBase` has, and these fields as well.

| Model | Table? | Used for |
|---|---|---|
| `ItemBase` | no | not used directly; the others inherit its fields |
| `Item` | yes | rows in the database |
| `ItemCreate` | no | the body of `POST`: no `id`, no `status` |
| `ItemPublic` | no | the response model: `id` is a plain `int` here, never `None` |
| `ItemUpdate` | no | the body of `PATCH` |

The shared fields are written once, in `ItemBase`, and each direction gets exactly what it should: chapter 7's idea, now
with a database. Only `ItemUpdate` repeats the names, because there every field has to be optional.
:::

:::step{type=try title="Put four items on the shelf" file="13-crud/main.py" line="63-83"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/13-crud && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

This folder gets its own `lostdesk.db`, so the shelf is empty again. In the second terminal, log four items. The second
request is a cheeky one: it tries to choose its own `id` and `status`.

```bash run
curl -s --json '{"title": "black umbrella", "category": "umbrella", "station": "Riverside"}' localhost:8000/items; echo
curl -s --json '{"title": "silver phone", "category": "phone", "station": "Tech Park", "id": 77, "status": "returned"}' localhost:8000/items; echo
curl -s --json '{"title": "green umbrella", "category": "umbrella", "station": "Airport"}' localhost:8000/items; echo
curl -s --json '{"title": "bunch of keys", "category": "keys", "station": "Riverside"}' localhost:8000/items; echo
```

```text
{"title":"black umbrella","category":"umbrella","station":"Riverside","id":1,"status":"held"}
{"title":"silver phone","category":"phone","station":"Tech Park","id":2,"status":"held"}
{"title":"green umbrella","category":"umbrella","station":"Airport","id":3,"status":"held"}
{"title":"bunch of keys","category":"keys","station":"Riverside","id":4,"status":"held"}
```

The phone got id 2 and the status `held`, like everything else. `ItemCreate` has no `id` and no `status`, so FastAPI
ignored what the client wrote there. And the keys stand in the same order every time now: the answer is an `ItemPublic`,
no longer the row itself, and a response model writes its fields in the order of the class.

Now ask for the items of one station:

```bash run
curl -s "localhost:8000/items?station=Riverside"; echo
```

All four come back. The route accepts `station` and `q`, but it does nothing with them yet. That is your first task.
:::

:::step{type=example title="Worked example: a query grows, step by step" file="13-crud/try_queries.py" line="28-38"}
In chapter 12 you saw this line: `session.exec(select(Item)).all()`. It has three parts. `select(Item)` builds a query,
and nothing is sent yet. `session.exec(...)` sends it to the database. `.all()` collects the rows in a list.

Because the query is a thing of its own, you can add to it before you send it. `try_queries.py` does that with four
reports of passengers, in a database that lives only in memory:

```python
query = select(Report)
query = query.where(Report.line == "red")
query = query.where(col(Report.title).contains("bag"))
```

After every step it prints the SQL, and the titles that this query finds:

```bash run
cd /workspace/13-crud && python3 try_queries.py
```

```text
SELECT report.id, report.title, report.line
FROM report
  finds: ['grey laptop bag', "child's water bottle", 'red scarf', 'blue school bag']

SELECT report.id, report.title, report.line
FROM report
WHERE report.line = :line_1
  finds: ['grey laptop bag', 'red scarf']

SELECT report.id, report.title, report.line
FROM report
WHERE report.line = :line_1 AND (report.title LIKE '%' || :title_1 || '%')
  finds: ['grey laptop bag']
```

- `Report.line == "red"` does not compare two values in Python. On a column of a table, `==` **builds a piece of SQL**:
  `report.line = ...`. The value travels separately, and `:line_1` marks its place, as the `?` did in chapter 12.
- The second `where` was added to the first, and SQL joins them with `AND`: both have to be true.
- `.contains("bag")` becomes SQL's `LIKE`. The `%` signs stand for "any text", so "bag" may be anywhere in the title. (`||`
  joins two texts in SQL, as `+` does in Python.)
  `col(...)` tells your editor that this is a column and not a plain text, so that it knows the method `contains`.
- `where` never changes a query. It gives back a **new**, narrower one, and `query = ...` keeps it.

The script builds one more query, to show a page of a sorted list:

```python
query = select(Report).order_by(Report.title).offset(1).limit(2)
```

```text
SELECT report.id, report.title, report.line
FROM report ORDER BY report.title
 LIMIT :param_1 OFFSET :param_2
  finds: ["child's water bottle", 'grey laptop bag']
```

Sorted from A to Z the four titles are blue, child's, grey, red. The query skips one and takes two.
:::

:::step{type=concept title="Why let the database search?"}
You could read every row into Python and filter there with a list comprehension, as chapter 3 did. For four items nobody
would notice. For 200,000 there are three reasons not to:

1. **Less data travels.** With `where` and `limit`, the database sends back 20 rows, not 200,000.
2. **The pages are right.** `limit=20` has to count what is left **after** the filters. If Python filters after the
   query, the database has already cut the list to 20 rows, and perhaps three of them are umbrellas. The desk sees three,
   although there are hundreds more.
3. **Indexes.** For `station`, the database keeps a sorted lookup list (`index=True`), so it can jump straight to the rows
   of one station. "Go deeper", further down, measures what that is worth, and shows a search where it does not help.

So the pattern is always the same: start with `select(...)`, add a `where` for each filter that was **given**, then
`order_by`, `offset` and `limit`, and only then send it.
:::

:::step{type=predict title="Guess first"}
:::question
Lostdesk has a "green umbrella", and it searches with `contains`, on SQLite. Does `?q=UMBRELLA` find it?
:::
- [ ] No, `UMBRELLA` and `umbrella` are different texts
- [ ] No, the capitals are refused with 422
- [x] Yes, SQLite's `LIKE` ignores capitals here
:::explain
SQLite's `LIKE` makes no difference between capital and small letters, for the letters A to Z. On PostgreSQL the same
query finds nothing, because its `LIKE` is strict (it has `ILIKE` for this). So when you change the database, try your
searches again. To see it here, write `"BAG"` instead of `"bag"` in `try_queries.py` and run it: it finds the same bag.
:::
:::

:::step{type=task task=filter_db title="Your turn: filter in the database" file="13-crud/main.py" line="80-83"}
In `list_items`, make the two filters work:

- When `station` is given, only the items of that station come back.
- When `q` is given, only the items with that text somewhere in the title come back.
- When both are given, both count. When none is given, every item comes back, as now.

Let the database do the filtering, not Python. When it works:

```bash run
curl -s "localhost:8000/items?station=Riverside"; echo
curl -s "localhost:8000/items?q=UMBRELLA"; echo
curl -s "localhost:8000/items?q=UMBRELLA&station=Airport"; echo
```

```text
[{"title":"black umbrella","category":"umbrella","station":"Riverside","id":1,"status":"held"},{"title":"bunch of keys","category":"keys","station":"Riverside","id":4,"status":"held"}]
[{"title":"black umbrella","category":"umbrella","station":"Riverside","id":1,"status":"held"},{"title":"green umbrella","category":"umbrella","station":"Airport","id":3,"status":"held"}]
[{"title":"green umbrella","category":"umbrella","station":"Airport","id":3,"status":"held"}]
```

Then press **Check**. It uses a table of its own and tries each filter and both together, also with capitals, with an
apostrophe, and with `offset` and `limit`. Then it looks at the SQL that reaches the database: the filters have to be in it.

Two usual slips, both tried:

- The `where` stands on a line of its own, and nobody keeps what it gives back. The filter is thrown away, and every item
  comes back.
- The filter is added always, not only when it was given. Then `GET /items` asks for items whose station is "nothing"
  (`station IS NULL` in SQL), and the answer is an empty list, `[]`. With `q` it is even a 500, because `contains` does not
  accept `None`.
:::

:::step{type=example title="Worked example: changing a row" file="13-crud/try_queries.py" line="40-45"}
Chapter 9's `PATCH` merged two dictionaries. A row has a method for the same job: `sqlmodel_update`. The end of
`try_queries.py` uses it on the third report:

```python
report = session.get(Report, 3)
report.sqlmodel_update({"title": "red woollen scarf"})  # like dict.update: only the keys that are there
session.add(report)
session.commit()
session.refresh(report)
print("after the update:", report.id, report.title, report.line)
```

And this is the last line that the script printed:

```text
after the update: 3 red woollen scarf red
```

The title is new, and the line is still `red`, because the dictionary said nothing about it. After that comes the same
save as in chapter 12: add, commit, refresh.

In a route, the dictionary has to come from the client. You have met the method for that in chapter 9:
`model_dump(exclude_unset=True)` gives a dictionary with only the fields that were **sent**.
:::

:::step{type=task task=update_db title="Your turn: PATCH a row" file="13-crud/main.py" line="91-92"}
Add `PATCH /items/{item_id}`. It takes an `ItemUpdate`, changes only the fields that were sent, saves the row, and gives
back the changed item as an `ItemPublic`. An unknown id gives 404: the function `find`, higher up in the file, already
does that, and `read_item` shows how to call it. When it works:

```bash run
curl -s -w "  %{http_code}\n" -X PATCH --json '{"status": "returned"}' localhost:8000/items/2
curl -s -w "  %{http_code}\n" localhost:8000/items/2
curl -s -w "  %{http_code}\n" -X PATCH --json '{"status": "returned"}' localhost:8000/items/999
curl -s -w "  %{http_code}\n" -X PATCH --json '{"title": "ab"}' localhost:8000/items/2
```

```text
{"title":"silver phone","category":"phone","station":"Tech Park","id":2,"status":"returned"}  200
{"title":"silver phone","category":"phone","station":"Tech Park","id":2,"status":"returned"}  200
{"detail":"No item with that id"}  404
{"detail":[{"type":"string_too_short","loc":["body","title"],"msg":"String should have at least 3 characters","input":"ab","ctx":{"min_length":3}}]}  422
```

The phone is returned, and its title, category and station are as before. The last answer comes from the rule in
`ItemUpdate`: a title of two letters is refused before your function runs. Then press **Check**.

The usual slip: `model_dump()` without `exclude_unset=True`. Then every field that the client did not send arrives as
`None` and is copied onto the row. The table refuses that, the client gets 500, and the terminal says
`sqlite3.IntegrityError: NOT NULL constraint failed: item.title`. In plain words: the title of an item may not be empty.
:::

:::step{type=try title="Deleting a row" file="13-crud/main.py" line="95-99"}
The last letter of CRUD is already in the file:

```python
@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, session: SessionDep):
    session.delete(find(session, item_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
```

`session.delete` marks the row, and `commit` runs the `DELETE` statement. Try it on the bunch of keys, and then ask for
the keys again:

```bash run
curl -s -w "%{http_code}\n" -X DELETE localhost:8000/items/4
curl -s -w "  %{http_code}\n" localhost:8000/items/4
```

```text
204
{"detail":"No item with that id"}  404
```

If you log another item now, it gets id 4 again. SQLite takes the biggest id that is in the table and adds one, so after
the **last** row was deleted, its number comes back. For Lostdesk that is no problem. Where an old link must never lead to
a new thing, a program keeps the row and only marks it as deleted: the soft delete of chapter 9.
:::

:::step{type=example title="Worked example: every item belongs to a station" file="13-crud/try_links.py" line="6-28"}
"Where can I collect it, and until when?" The closing time belongs to the station, not to the umbrella. Written into every
item, it would stand in the table hundreds of times, and on the day it changes, somebody would forget a row. So the stations
get a table of their own, `station`:

| id | name | closes |
|---|---|---|
| 1 | Riverside | 18:00 |
| 2 | Airport | 23:00 |

And in the table `item`, every row only says **which** station:

| id | title | station_id |
|---|---|---|
| 1 | black umbrella | 1 |
| 2 | green umbrella | 2 |
| 3 | bunch of keys | 1 |

`try_links.py` has these two tables:

```python
class Station(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    closes: str
    items: list["Item"] = Relationship(back_populates="station")


class Item(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    station_id: int = Field(foreign_key="station.id")
    station: Station = Relationship(back_populates="items")
```

- **`station_id` is a column.** `foreign_key="station.id"` says what its number means: the `id` of a row in the table
  `station`. Such a column is called a **foreign key**. Most databases refuse a number that has no station. SQLite does
  that only when you ask it to, and chapter 21 asks.
- **`station` and `items` are not columns.** A `Relationship` is a way to walk along the link in Python: `item.station` is
  the station itself, and `station.items` is the list of its items. SQLModel fetches them when you ask for them.
- `back_populates` names the other end of the link. (`"Item"` stands in quotes because that class comes only further down.)

```bash run
cd /workspace/13-crud && python3 try_links.py
```

```text
from the item to its station: 1 Riverside 18:00
from the station to its items: ['black umbrella', 'bunch of keys']
SELECT item.id, item.title, item.station_id
FROM item JOIN station ON station.id = item.station_id
WHERE station.closes > :closes_1
  finds: ['green umbrella']
the answer: {"id":1,"title":"black umbrella","station":{"name":"Riverside","closes":"18:00"}}
```

The SQL in the middle answers a question that needs both tables: which items can be collected after 20:00? The title is in
one table, the closing time in the other. That is a **join**. `select(Item).join(Station)` puts each item beside its station.
Which rows belong together, SQLModel knows from the foreign key.

The last line is what a route would send. A row alone would give the client only `"station_id":1`. The public model asks for
the station too, one model inside another, as in chapter 6:

```python
class StationPublic(SQLModel):
    name: str
    closes: str


class ItemPublic(SQLModel):
    id: int
    title: str
    station: StationPublic
```

`StationPublic` has no `items`, and that is on purpose. An item would contain its station, the station all its items, each
of those its station again, and so on without an end. We tried it: the client gets 500, and the terminal says `Recursion
error - cyclic reference detected`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why does `ItemPublic` declare `id: int` when `Item` has `id: int | None`?
:::
- [x] An item that is sent to a client was saved, so it has an id
- [ ] `None` cannot be written in JSON, so the type must not allow it
- [ ] A response model has to have at least one required field
:::explain
`None` only exists before the first save. After that every row has a number, and the response model promises it to the
clients. (JSON has a word for `None`: `null`.)
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`query.where(Item.station == station)` stands on a line of its own, and its result is not stored. What does the route
give back?
:::
- [ ] Only that station's items: `where` changes the query
- [x] Every item: the narrower query was thrown away
- [ ] A 500: SQLModel refuses a query that nobody uses
:::explain
`where` works like a method of a text (chapter 7 of the Python course): it leaves the old one as it is and gives back a new
one. Write `query = query.where(...)`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`GET /items?q=umbrella&limit=20`: why does the filter belong in the query, and not in a list comprehension after it?
:::
- [ ] A list comprehension cannot look inside the title of a row
- [ ] The rows from a session can be read only once
- [x] The limit has to count the umbrellas, not all items
:::explain
A list comprehension after the query gets only the 20 rows that the database sent. The umbrellas behind them are never seen.
In the query, the filter comes first and the limit last.
:::
:::

:::step{type=deep-dive title="Go deeper: indexes and extra queries, measured"}
We filled a SQLite table in this lab's machine with 200,000 items, spread over 200 stations. Then we timed four searches,
first without and then with an index on `station` and `title` (the best of 20 runs each):

| Search | Rows | Without index | With index | What SQLite did with the index |
|---|---|---|---|---|
| `title = 'thing number 777'` | 1 | 9.9 ms | 0.006 ms | `SEARCH item USING INDEX ix_item_title` |
| `station = 'Station 7'` | 1,000 | 13.7 ms | 1.6 ms | `SEARCH item USING INDEX ix_item_station` |
| `title LIKE '%number 777%'` | 111 | 18.8 ms | 20.2 ms | `SCAN item`: read all 200,000 rows |

The last column is SQLite's own answer, from `EXPLAIN QUERY PLAN`. An index is a sorted list, like the index of a book. For
one exact title it is more than a thousand times faster. For a station it still helps a lot, but 1,000 rows have to be
fetched one by one. For "contains" it does not help at all: the text can start anywhere in a title, so SQLite has to read
every one. Programs with very many texts use a **full-text index** for such searches, a different kind of index that lists
every word. (SQLite has one too, called FTS5.)

Indexes are not free either. Every new row must be added to every index too: 20,000 new items took 38 ms without the two
indexes and 261 ms with them. So index the columns that you compare or sort by, not every column. Your numbers will be
different, but the picture stays the same.

**What about null?** `ItemUpdate` allows `null` for every field, because that is how it says "not sent". But a client can
send it on purpose: `{"title": null}`. Then it counts as sent, `None` is copied onto the row, and the table refuses it with
the 500 of the usual slip. To answer with a clear 422 instead, write the field in `ItemUpdate` as
`title: str = Field(default=None, min_length=3, max_length=60)`. The default is still there for "not sent", but the type no
longer allows `null`. We tried it: `"msg":"Input should be a valid string"`, and a `PATCH` without a title works as before.

**One question for every row.** `item.station` is fetched when you ask for it. In a list, that adds up. We sent 20 items from
20 stations, each with its station, and counted the queries: 21. One for the items, and then one for each station. This is so
common that it has a name, the **N+1 problem**. `select(Item).options(selectinload(Item.station))` tells SQLModel in advance
that you want the stations too, and it fetches them all together: 2 queries. (`selectinload` comes from `sqlalchemy.orm`.)
:::

:::step{type=recap title="What you can do now"}
You can now:

- Design a family of SQLModel models: a shared base, the table, and create, public and update models.
- Filter in SQL with `select(...).where(...)`, `col(...).contains(...)`, `order_by`, `offset` and `limit`.
- Update a row with `sqlmodel_update` and `exclude_unset=True`, and delete one with `session.delete`.
- Link two tables with a foreign key and a `Relationship`, search across both with a join, and send both in one answer.
- Explain what an index does, when it does not help, and what it costs.

:::photo{src="/lesson-images/fastapi/fa-13-sketch.webp" alt="Sketchnote: Create, read, update, delete. A family of models gives each direction its own shape, and the database does the searching in SQL. Flow: select(Item), a where for each filter given, order_by, offset and limit, exec(...).all(). Remember: where gives back a new query: store it; sqlmodel_update with exclude_unset changes only what was sent; session.delete, then commit, removes a row; An index makes searches fast and writes a little slower." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 14: Lostdesk outgrows one file, and becomes a package with routers.
:::

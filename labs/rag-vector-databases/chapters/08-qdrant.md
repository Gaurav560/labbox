:::step{type=story title="Only the reports, only the buffer zone"}
The range officer asks Fieldbook: *"Leopards near people: what happened in the buffer zone villages this spring?"* The
nearest chunk by meaning is FM-4.3, the manual's section on leopards near villages. Useful, but it is not what she asked.
She wants **patrol reports**, and only those from the **buffer zone**, the belt of villages around the protected core.

Your NumPy matrix knows nothing about kinds of documents or zones; it only holds numbers. Real searches often come
with conditions like these: this customer's documents only, this year only, only what this user may see. A system that
keeps vectors **together with their data** and searches with conditions is a **vector database**.

You have now built the main parts of one yourself: embeddings, exact search, IVF, HNSW and quantization. Time to use a
real one. Fieldbook uses **Qdrant**, an open-source vector database written in the Rust programming language. Your
Python code talks to it through a **client**: a Python library that sends your requests to Qdrant and returns the
answers. The client also has a **local mode** that runs Qdrant's features inside your own Python program, with no
server to install. It is meant for development and small collections. In production you change one line, and the same
code talks to a Qdrant server.

An Indian leopard: far more often seen near villages than tigers, and the subject of the range officer's question.

:::photo{src="/lesson-images/rag/leopard.webp" alt="An Indian leopard lying on a large rock in front of bare trees" credit="Tisha Mukherjee" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AIndian_leopard_in_Jawai_Bandh_April_2025_by_Tisha_Mukherjee_02.jpg"}
An Indian leopard in Jawai, Rajasthan.
:::
:::mission
Load Fieldbook's 55 chunks into a Qdrant collection, each point carrying its chunk as a payload, then search with payload
filters: reports only, one zone only.
:::
:::

:::step{type=concept title="Collections, points, payloads" file="08-qdrant/fieldbook.py" line="260-269"}
Qdrant uses four words, and each maps to something you already have:

| Word | Means | In Fieldbook |
|---|---|---|
| **collection** | a named set of points; all its vectors have the same size and are compared the same way | `"fieldbook"`: 384 numbers (bge-small's size), cosine |
| **point** | one stored item: an id, a vector and a payload | one chunk |
| **id** | the point's name: a whole number (0 or more) or a UUID, a standard identifier of 36 characters | the chunk's position, 0 to 54 |
| **payload** | any JSON data stored next to the vector (JSON is the common text format for keys and values, like a Python dict) | the chunk itself: id, title, text, kind and zone; reports also have beat and date |

Fieldbook's 55 chunks are 31 manual sections (`kind` "manual", `zone` "all") and 24 patrol reports (`kind` "report";
15 from the core zone, 6 from the buffer zone, 3 from the tourism zone).

Here is a small collection of four animals. Their vectors have only two numbers, made up by hand: how much the animal lives
on land, and how much in water. Real vectors come from the model, and everything else is the same:

```python
>>> from qdrant_client import QdrantClient, models
>>> client = QdrantClient(":memory:")
>>> client.create_collection("animals", vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE))
True
>>> client.upsert("animals", points=[
...     models.PointStruct(id=0, vector=[0.9, 0.3], payload={"name": "tiger", "eats": "meat"}),
...     models.PointStruct(id=1, vector=[1.0, 0.1], payload={"name": "gaur", "eats": "plants"}),
...     models.PointStruct(id=2, vector=[0.3, 0.9], payload={"name": "otter", "eats": "fish"}),
...     models.PointStruct(id=3, vector=[0.4, 0.8], payload={"name": "crocodile", "eats": "meat"}),
... ])
UpdateResult(operation_id=0, status=<UpdateStatus.COMPLETED: 'completed'>)
>>> client.count("animals").count
4
>>> client.retrieve("animals", ids=[2])[0].payload
{'name': 'otter', 'eats': 'fish'}
```

Line by line:

- `QdrantClient(":memory:")` opens local mode, keeping everything in memory; it is gone when the program ends. (Later in this
  chapter you keep a collection on disk.)
- `create_collection` names the collection and fixes two things for every vector in it: its size and its **distance**,
  the way two vectors are compared. Cosine is what chapters 2 and 3 used.
- `upsert` stores points. **Upsert** means insert, or update if the id already exists: run it twice and you still have
  4 points.
- `count` and `retrieve` look at what is stored: how many points there are, and the points with these ids.

Your vectors are rows of a NumPy matrix. `row.tolist()` turns such a row into a plain Python list. This version of the client
(1.21) accepts a NumPy array as well, but a plain list works with every version.

Every point needs a number, too. `enumerate` counts along while a loop goes through a list, and it starts at 0:

```python
>>> for place, name in enumerate(["wild boar", "peacock"]):
...     print(place, name)
...
0 wild boar
1 peacock
```

In Fieldbook the payload is the whole chunk, so a search result already carries the text to show the model: no second lookup.
:::

:::step{type=task task=make_store title="Your turn: a collection of points" file="08-qdrant/fieldbook.py" line="263-269"}
**The goal:** `make_store(chunks, vectors)` puts every chunk into a new Qdrant collection in memory and returns the client.
`vectors` is a matrix, and its row number `i` belongs to `chunks[i]`.

What must hold:

| What | How |
|---|---|
| name of the collection | `COLLECTION`, the constant right above your function |
| size of the vectors | as many numbers as a row of `vectors` has. Read it from the matrix, do not type 384: Check sends vectors of 16 numbers, as another model might |
| distance | cosine |
| points | one for every chunk, so 55 for Fieldbook |
| id of a point | the chunk's position in the list: 0, 1, 2 and so on |
| payload | the chunk itself, with all its keys |

- `vectors.shape` is the pair `(rows, numbers in a row)`.
- The chunk's own id, `"FM-1.1"`, cannot be the id of the point. Qdrant accepts only whole numbers and UUIDs, and stops with
  `Point id FM-1.1 is not a valid UUID`. Nothing is lost: the text id is in the payload.

Write it in `08-qdrant/fieldbook.py`, and look at what it stored:

```bash run
cd /workspace/08-qdrant
python - <<'EOF'
from fieldbook import COLLECTION, chunk_text, embed, load_corpus, make_store, normalize
chunks = load_corpus()
client = make_store(chunks, normalize(embed([chunk_text(c) for c in chunks])))
print(client.count(COLLECTION).count, "points")
point = client.retrieve(COLLECTION, ids=[7])[0]
print("point", point.id, "is", point.payload["id"], point.payload["title"])
EOF
```

It should print this:

```text
55 points
point 7 is FM-3.2 Batteries and memory cards
```

Then press **Check**.
:::

:::step{type=concept title="Search with conditions" file="08-qdrant/fieldbook.py" line="272-279"}
A Qdrant query takes the question's vector, how many results you want, and optionally a **filter**: conditions on the
payload that a point must meet. In the collection of four animals, the question is a vector that means "in the water":

```python
>>> water = [0.1, 1.0]
>>> answer = client.query_points("animals", query=water, limit=2)
>>> for hit in answer.points:
...     print(round(hit.score, 3), hit.payload)
...
0.975 {'name': 'otter', 'eats': 'fish'}
0.934 {'name': 'crocodile', 'eats': 'meat'}
>>> meat = models.Filter(must=[models.FieldCondition(key="eats", match=models.MatchValue(value="meat"))])
>>> for hit in client.query_points("animals", query=water, limit=2, query_filter=meat).points:
...     print(round(hit.score, 3), hit.payload)
...
0.934 {'name': 'crocodile', 'eats': 'meat'}
0.409 {'name': 'tiger', 'eats': 'meat'}
```

- `query_points` returns one answer object. The results are inside it, in `.points`, best first. Each has a `.payload`, a
  `.score` (the cosine similarity) and an `.id`.
- A `FieldCondition` names a payload key and the value it must have.
- `must` takes a list, and every condition in it has to hold (AND). Qdrant also has `should` (at least one must hold, OR) and
  `must_not` (none may hold, NOT), and conditions for ranges (dates, numbers), lists of allowed values, words in a text
  and geographic areas.
- Without a filter, `query_filter` is `None`.

With the filter, the otter is gone and the tiger comes second, although a tiger is not close to "in the water" at all. It is
simply the nearest one left that eats meat.

**The filter is applied during the search, not afterwards.** That difference matters. If you took the 3 nearest chunks
first and then threw away the ones that do not match, you might be left with fewer than 3, or none, even when matching
chunks exist further down the list. Filtering during the search returns the 3 nearest chunks **among those that match**.
In local mode the search is exact, so these are exactly the 3 nearest matches. A Qdrant server with an HNSW index
checks the filter while it walks the graph, so it returns them approximately, like any HNSW search.

:::diagram{name="rag-filter"}
The real question from this chapter. Filtering after a top-3 search keeps only R-0410; filtering inside the search
returns three buffer-zone reports, the third one weaker.
:::

One last tool. `dict` can copy a dict and add a key in the same step, and the original stays as it is:

```python
>>> dict({"name": "otter", "eats": "fish"}, seen=3)
{'name': 'otter', 'eats': 'fish', 'seen': 3}
```
:::

:::step{type=task task=filtered_search title="Your turn: search with payload filters" file="08-qdrant/fieldbook.py" line="272-279"}
**The goal:** `filtered_search(client, query_vector, k=5, kind=None, zone=None)` returns a list of the `k` nearest chunks among
those that match, best first. `None` means that the caller does not care.

| Call | Which chunks may come back |
|---|---|
| `filtered_search(client, q)` | all |
| `filtered_search(client, q, kind="report")` | only reports |
| `filtered_search(client, q, zone="buffer")` | only chunks from the buffer zone |
| `filtered_search(client, q, kind="report", zone="core")` | only reports from the core zone: both must hold |

- Every result is a **dict**: the chunk from the payload, with its score added under the key `"score"`.
- The filter belongs **inside** the query. If you ask for `k` chunks first and throw some away afterwards, too few are left.
- Make a condition only for a value that was given. `MatchValue(value=None)` stops with a `ValidationError`.
- `query_vector` is a NumPy array.

Write it in `08-qdrant/fieldbook.py`. Then ask the range officer's question, once without a filter and twice with one:

```bash run
cd /workspace/08-qdrant && python store.py
```

Each of the three lists has three results. The second holds only reports (their ids start with `R-`), and the third only
reports from the beats B-09, B-10 and B-11, which are the buffer zone. If it is so for you too, press **Check**. The next step
goes through the whole output.
:::

:::step{type=try title="Leopards near people, three ways"}
This is what `store.py` prints:

```text
55 points in the collection 'fieldbook'

'a leopard near people', no filter:
  0.739  [FM-4.3] Leopards near villages
  0.686  [R-0410] Patrol report R-0410, 2026-04-28, beat B-10
  0.664  [R-0407] Patrol report R-0407, 2026-04-19, beat B-12

'a leopard near people', reports only:
  0.686  [R-0410] Patrol report R-0410, 2026-04-28, beat B-10
  0.664  [R-0407] Patrol report R-0407, 2026-04-19, beat B-12
  0.650  [R-0302] Patrol report R-0302, 2026-03-05, beat B-11

'a leopard near people', reports from the buffer zone:
  0.686  [R-0410] Patrol report R-0410, 2026-04-28, beat B-10
  0.650  [R-0302] Patrol report R-0302, 2026-03-05, beat B-11
  0.554  [R-0307] Patrol report R-0307, 2026-03-18, beat B-09
```

What changed each time:

1. **No filter:** the manual's leopard section wins, then two reports.
2. **Reports only:** the manual drops out, and a third report comes in: R-0302, the leopard that took a goat in Pimpri
   village.
3. **Reports from the buffer zone:** R-0407 (a leopard resting at a safari viewpoint, in the tourism zone) drops out.
   The two buffer-zone leopard reports remain (R-0410 in Rajur village, R-0302 in Pimpri), and third place goes to
   R-0307, which is about a herd of **gaur**, not leopards.

That last line is worth a second look. A filter makes the pool smaller; the search still returns up to `k` results, the
nearest ones that are left, however weak. Only two of the six buffer-zone reports mention leopards, so the third result
is the next closest thing, and its score (0.554) is clearly lower. Chapter 11 decides what to do with weak results.

The animal in the third result: a gaur, the Indian bison, the subject of report R-0307.

:::photo{src="/lesson-images/rag/gaur.webp" alt="A large dark gaur with curved horns walking along a forest edge" credit="PJeganathan" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AIndian_Gaur_from_anaimalai_hills_JEG5290.jpg"}
A gaur in the Anaimalai hills.
:::
:::

:::step{type=try title="A collection that stays" file="08-qdrant/keep.py" line="42-48"}
A collection in `:memory:` is gone when the program ends, so every start of `store.py` embeds all 55 chunks again. For 55 chunks
that is a few seconds. For a hundred thousand it would be an hour or more, at every start.

Local mode can also keep a collection in a folder: write `QdrantClient(path="qdrant_data")` in place of
`QdrantClient(":memory:")`. The file `keep.py` does this. Start it twice:

```bash run
cd /workspace/08-qdrant && python keep.py && python keep.py
```

```text
embedded and stored: 55, deleted: 0, time: 5.18 seconds
points in the collection: 55
How often do we change the camera trap batteries?
  0.874  [FM-3.2] Change the batteries of every camera trap every 21 days, and swap the memory car...
Can I fly a drone over the forest?
  0.759  [FM-6.3] Flying a drone anywhere over the sanctuary is forbidden without a written permit...
embedded and stored: 0, deleted: 0, time: 0.00 seconds
points in the collection: 55
How often do we change the camera trap batteries?
  0.874  [FM-3.2] Change the batteries of every camera trap every 21 days, and swap the memory car...
Can I fly a drone over the forest?
  0.759  [FM-6.3] Flying a drone anywhere over the sanctuary is forbidden without a written permit...
```

(Your seconds will differ. They depend on the machine and on what else it is doing.)

The first run embedded and stored 55 chunks. The second run found them in the folder `qdrant_data`, about 300 KB, and embedded
nothing but the two questions. The answers are the same. (To see a first run again, delete the folder: `rm -r qdrant_data`.)

One limit: only one program at a time can open such a folder. When we started a second one, it stopped with

```text
RuntimeError: Storage folder qdrant_data is already accessed by another instance of Qdrant client. If you require concurrent access, use Qdrant server instead.
```

As soon as two programs need the collection, for example the rangers' website and a job that loads new reports every night, you
need a Qdrant server. "Go deeper" shows how to start one on your own computer.
:::

:::step{type=try title="The manual changes, and the index follows" file="08-qdrant/keep.py" line="14-39"}
An index is a copy of your documents. When the manual changes and the index does not, Fieldbook goes on giving the old rule, and
it even names a source. That is worse than "I could not find this", because it looks right.

Embedding everything again after each small correction would work, but it is slow. `bring_up_to_date` finds out what has changed.
It needs two things from every chunk:

| Function | What it makes | What it is good for |
|---|---|---|
| `point_id` | a UUID made from the chunk's text id with `uuid5`. The same name gives the same UUID, in every run | the new FM-3.2 replaces the old FM-3.2 and does not stand beside it |
| `fingerprint` | a **hash** of the whole chunk, with its metadata: 64 characters computed from it. The same chunk gives the same hash, and one changed letter gives a completely different one | it is stored in the payload, so the next run can see whether the chunk is still the same |

Two texts that differ in one number, for example (a `b` in front of the quotes makes bytes, which is what `sha256` takes):

```python
>>> import hashlib
>>> hashlib.sha256(b"Change them every 21 days.").hexdigest()[:16]
'd43435692577d732'
>>> hashlib.sha256(b"Change them every 14 days.").hexdigest()[:16]
'f65504a327358ace'
```

The rest is comparing. If the fingerprint on disk is missing or different, the chunk is new or changed: embed it and `upsert` it.
If an id on disk belongs to no chunk any more, the section is gone: `delete` it.

Now a new edition of the manual arrives. Batteries are to be changed every 14 days, not 21, and the section about drones, FM-6.3, is
withdrawn. The `sed` line below makes this edition for you, as a copy: it replaces the number, and it leaves out the lines from the
heading of FM-6.3 to the next empty line. Then load the copy:

```bash run
cd /workspace/08-qdrant
sed -e 's/every 21 days/every 14 days/' -e '/^## FM-6.3 /,/^$/d' data/manual.md > new-manual.md
python keep.py new-manual.md
```

```text
embedded and stored: 1, deleted: 1, time: 0.27 seconds
points in the collection: 54
How often do we change the camera trap batteries?
  0.870  [FM-3.2] Change the batteries of every camera trap every 14 days, and swap the memory car...
Can I fly a drone over the forest?
  0.661  [R-0310] A drone was flown over the tourism zone from outside Ghatmatha Gate at 16:20. No...
```

One chunk was embedded, not 55. The batteries have their new rule, and the old one is no longer in the index. FM-6.3 is gone too, so
the nearest chunk to the drone question is now a patrol report, with a lower score.

People often forget the second half, the deleting. A program that only adds and replaces would still find FM-6.3 with 0.759, and
the ranger would apply for a permit under a rule that no longer exists.

In a real system such a program runs every night, or each time somebody saves a document. One change does need a full rebuild: a new
embedding model, because the vectors of two models cannot be compared. To go back to the old edition, run `python keep.py` without a
file name: it stores two chunks.
:::

:::step{type=history title="The vector database"}
:::before{title="A library and a pile of files"}
Teams kept their vectors in a FAISS index in memory and their data in a separate database, and wrote the glue themselves:
matching ids, saving and reloading the index, filtering, updates, backups.
:::

Vector search **libraries** came first: code you call from your own program. Spotify's **Annoy** (**2013**), Facebook's
**FAISS** (**2017**), and hnswlib, the HNSW library from the method's first author, Yury Malkov.

Then came **databases** built around such search, with storage, payloads, filters and network access:

- **Weaviate**, an open-source project since **2016** (version 1.0 in **2021**);
- **Milvus**, open-sourced in **2019**;
- **Pinecone**, a managed service, launched publicly in **2021**;
- **Qdrant**, first released in **2021**, written in Rust, from Berlin;
- **Chroma**, first released in **2022**.

Existing databases added vectors too: Andrew Kane's **pgvector** for Postgres (**2021**), and HNSW in Lucene 9 (**2021**),
the search library inside Elasticsearch and OpenSearch. When RAG took off in **2023**, vector databases went from a niche
to one of the busiest corners of the database world.

:::solved
**Vectors and data together.** One system stores, filters, searches, updates and backs up both, so the application only
asks questions.
:::

:::timeline
- **2013** Annoy (Spotify).
- **2016** Weaviate starts as an open-source project.
- **2017** FAISS.
- **2019** Milvus open-sourced.
- **2021** Qdrant, pgvector, Pinecone launched; HNSW in Lucene.
- **2023** RAG makes vector databases mainstream.
:::
:::

:::step{type=predict title="Guess first"}
:::question
You search for 5 results with zone="tourism" and kind="report". Fieldbook has exactly three reports from the tourism zone. How many results come back?
:::
- [x] 3, because only points that match the filter can come back
- [ ] 5, because Qdrant fills the list up with the nearest reports of other zones
- [ ] 0, because a filter needs at least as many matches as the limit
:::explain
The filter is a hard condition. `limit` is the most you get, not a promise.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why filter inside the search rather than take the top 3 and then drop the wrong zones?
:::
- [ ] A filter inside the search also raises the scores of the matching chunks
- [ ] After the search, the payloads are gone and there is nothing left to compare
- [x] Dropping afterwards can leave too few results, or none at all
:::explain
Dropping afterwards is called post-filtering. In this chapter it would leave one result (R-0410) where three exist, because
the other two stand further down the list. The scores are the same either way, and so are the payloads.
Vector databases work hard to check filters during the search itself, even inside an HNSW graph.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `upsert` do when you load the same 55 chunks a second time?
:::
- [ ] It adds them again, so the collection holds 110 points
- [x] It replaces the points with the same ids, so there are still 55
- [ ] It stops with an error, because every one of the ids is already in use
:::explain
Stable ids make re-loading safe. Use ids that belong to the document (or a UUID made from it), not random ones.
:::
:::

:::step{type=deep-dive title="Go deeper: Qdrant and its alternatives in production"}
**From local mode to a server.** This part is for your own computer, with Docker installed. One command starts a Qdrant server
that keeps its data in the folder `qdrant_storage`:

```bash
docker run -p 6333:6333 -v "$(pwd)/qdrant_storage:/qdrant/storage" qdrant/qdrant
```

In your program one line changes: `QdrantClient(url="http://localhost:6333")`. Local mode compares the question with every point
(exact search, fine for small collections). The server builds a real HNSW index, supports quantization with rescoring (chapter 7),
serves many programs at once, and adds snapshots (backups) and replication (copies on several machines).

**Payload indexes.** For fast filters on large collections, tell the server which payload fields you filter on:
`client.create_payload_index("fieldbook", "zone", "keyword")`.

**Which one?** A rough guide, not a rule:

| Option | Good when |
|---|---|
| NumPy or FAISS inside your program | one program, the vectors fit in memory, loaded or rebuilt at start |
| pgvector | you already run Postgres and want vectors next to your tables, in SQL |
| Qdrant, Weaviate, Milvus | vectors are the main workload: filters, quantization, scale, hybrid search |
| A managed service (Pinecone and others) | you do not want to run servers |

They are all built on the ideas of chapters 3 to 7. Compare them on your own data with chapter 12's measurements.
:::

:::step{type=recap}
You can now:

- explain collections, points, ids and payloads;
- create a Qdrant collection and upsert chunks with their metadata;
- search with payload filters (must, should, must_not), and explain why filtering happens inside the search;
- keep a collection on disk, and bring it up to date with stable ids and fingerprints: embed what changed, delete what is gone;
- read a filtered result honestly: a smaller pool can return weaker matches.

That ends Part 2. Next, chapter 9: when exact words beat meaning, and how to get both.

:::photo{src="/lesson-images/rag/rag-08-notes.webp" alt="Handwritten notes about Qdrant: A collection holds points of one vector size and one distance. A point is an id, a vector and a payload. Upsert inserts, or replaces a point with the same id. Filters are checked during the search, not after. A filter shrinks the pool, so results can get weaker. Local mode is for development; production uses a server." ai="true"}
One page of notes for this chapter.
:::
:::

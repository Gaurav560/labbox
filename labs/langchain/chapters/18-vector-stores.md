:::step{type=story title="Embed once, search many times"}
Chapter 3 compared a question with five FAQ vectors, made in advance. The rule book has twelve chunks today and will have
hundreds next year. Each chunk must be embedded once (that is a model call, and costs a little), stored with its text
and metadata, and then searched in milliseconds for every question a member asks.

That is what a **vector store** does: it keeps each chunk's vector next to its text and metadata, and finds the
vectors closest to a question's. LangChain has one interface for dozens of them, from `InMemoryVectorStore` (in
your Python process, perfect for learning) to PostgreSQL with pgvector, Elasticsearch, Redis or Pinecone in production.

:::mission
Embed the rule book's chunks into a vector store. Then search it with a threshold that keeps unrelated chunks out, and with a
filter that keeps the search in one file.
:::
:::

:::step{type=concept title="Embeddings and a store" file="18-vector-stores/notices.py" line="10-16"}
Two LangChain pieces work together:

| Piece | Here | Does |
|---|---|---|
| Embeddings | `OpenAIEmbeddings(model="ai-embed")` | turns a text into a vector, through the gateway (text-embedding-3-small, 1,536 numbers) |
| Vector store | `InMemoryVectorStore` | keeps vector, text and metadata, and finds the vectors closest to a question's |

`notices.py` is finished. It puts three notices from the co-op's board into a small store, then asks it two questions:

```bash run
cd /workspace/18-vector-stores && python notices.py
```

```text
Where can I borrow a machine for ploughing?
  0.451  A tractor can be rented for Rs 900 a day.  (board: office)
  0.151  Lost: a black umbrella, near the weighing scale.  (board: office)
Who won the cricket match?
  0.140  Lost: a black umbrella, near the weighing scale.  (board: office)
  0.116  A tractor can be rented for Rs 900 a day.  (board: office)
```

(Your scores should be the same, or differ by one in the last digit.)

The first question finds the tractor, although it says neither "tractor" nor "rent". That is the search by meaning of
chapter 3. The store is made and filled in two lines:

```python
store = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))   # an empty store that knows which model to embed with
store.add_documents(notices)                                      # embeds every text and keeps it
```

`add_documents` takes a **list** of Documents. It sends all their texts to the embedding model in one request, and keeps each
vector next to its text and metadata. (What it returns are the ids of the new entries, not the store.)

A search embeds the question with the same model and compares it with every stored vector. That is why the store has to
know the model from the start: the question and the texts must be embedded by the same one (chapter 3).
:::

:::step{type=task task=store_chunks title="Your turn: embed and store the chunks" file="18-vector-stores/store.py" line="9-12"}
`build_store(chunks)` gives back a store, but an empty one. Put the chunks into it, so that Navin can search the rule book.

| Call | Must give |
|---|---|
| `build_store(chunks)` for the rule book's 12 chunks | a store with 12 entries, each with its text and its metadata |

The chunks are Documents already, made by chapter 17's `loader.py`, which is in this folder too.

Two usual slips. `InMemoryVectorStore(chunks)`: a new store takes the embeddings, not the Documents, and it stays empty. And
`return store.add_documents(chunks)`: that gives back a list of ids, and nobody can search in a list of ids.

See it work before you press Check. This line builds your store and asks it one question:

```bash run
cd /workspace/18-vector-stores && python -c 'from pathlib import Path; from loader import load_rules, split; from store import build_store; store = build_store(split(load_rules(Path("rules")))); print(len(store.store), "chunks in the store"); [print(round(score, 3), doc.metadata["source"], repr(doc.page_content[:70])) for doc, score in store.similarity_search_with_score("When is the annual meeting?", k=2)]'
```

```text
12 chunks in the store
0.497 membership.txt 'Members vote at the annual meeting in August and receive a share of th'
0.355 loans.txt "To apply, bring the 7/12 land record, the member's passbook and an est"
```

If you see `0 chunks in the store`, nothing was added yet.

Press **Check**.
:::

:::step{type=history title="Searching a billion vectors"}
:::before{title="Comparing with everything"}
Comparing a question with every stored vector is instant for twelve chunks and hopeless for a billion, the scale of
image and product search at large companies.
:::

In **2016** Yury Malkov and Dmitry Yashunin published **HNSW**, layered graphs of vectors that let a search hop towards
the right neighbourhood instead of visiting everything. In **2017** Facebook released **FAISS**, a library that searches
billions of vectors. Vector databases built around such indexes followed, and in **2021** **pgvector** brought vector
search into PostgreSQL, so most teams can keep vectors next to their ordinary tables.

:::solved
**Nearest neighbours in milliseconds.** At the price of being approximate: a fast index can occasionally miss a match an
exhaustive search would find.
:::

:::timeline
- **2016** HNSW graphs.
- **2017** FAISS.
- **2021** pgvector in PostgreSQL.
:::
:::

:::step{type=concept title="Scores, and a threshold" file="18-vector-stores/store.py" line="15-19"}
`store.similarity_search_with_score(question, k=3)` gives you the three closest chunks, the best one first. It returns a list
of **pairs**: each item is a Document and its score, `(document, score)`.

For `InMemoryVectorStore` the score is the plain **cosine similarity** of chapter 3. (Other stores use other scales: some
rescale it to 0 to 1, and some return a distance, where smaller is better. Always look it up.)

A store always gives you its `k` nearest chunks, however far away they are. Look at the second question of `notices.py`
again: nobody wrote about cricket, and the store still brought a lost umbrella, with the score 0.140. Here are real scores for
the rule book:

| Question | Best three |
|---|---|
| Can I store 80 crates of onions? | 0.609, 0.531, 0.346 (all from storage.txt) |
| What is the capital of France? | 0.089, 0.064, 0.063 |

With this embedding model and this rule book, chunks from the right file scored from 0.268 to 0.609 in this chapter. The
question about France, which no rule answers, stayed under 0.1. A **minimum score** turns "the least bad match" into "no
match". This chapter uses 0.3, chosen from those numbers, and the step after the task shows what that choice costs.

To choose from a list of pairs, take each pair apart in the loop, and ask your question about one of its parts. Here with
rates, where only the crops at 1,850 rupees or more are wanted:

```python
rates = [("onion", 1850), ("tomato", 1200), ("grapes", 4600)]
expensive = [(crop, rate) for crop, rate in rates if rate >= 1850]
print(expensive)               # [('onion', 1850), ('grapes', 4600)]
```

`>=` means "at least", so onions at exactly 1,850 are in. With `>` they would be out.

(LangChain also has a method `similarity_search_with_relevance_scores`, which takes a `score_threshold` and does this for you. It
works only with stores that can turn their scores into numbers from 0 to 1. `InMemoryVectorStore` cannot: the call stops with a
`NotImplementedError` that says nothing more.)
:::

:::step{type=concept title="Search in a part of the store: a filter" file="18-vector-stores/boards.py" line="22-34"}
Often your program knows more than the question says. The member has the page about loans open, so only `loans.txt` matters. Or
some rules are for the staff alone, and no member may see them. The metadata says where each chunk belongs, and a **filter**
makes use of it.

`boards.py` is finished. Its store holds six notices from two boards, three at the gate and three in the office. A visitor in the
office asks: "When do you close?" The program searches in three ways:

```bash run
cd /workspace/18-vector-stores && python boards.py
```

```text
When do you close?
both boards:
  0.534  The gate closes at 19:00.  (board: gate)
  0.470  The market is closed on Sunday.  (board: gate)
only the office, with a filter:
  0.361  The office is open from 9:00 to 17:00.  (board: office)
  0.108  Lost: a black umbrella, near the weighing scale.  (board: office)
search first, then choose the office:
  nothing
```

Without a filter, both places go to notices from the gate, because their words are closer to the question. The visitor would
learn that it closes at 19:00, and stand in front of a locked office at 18:00.

For `InMemoryVectorStore` a filter is a function. The store calls it with every Document, **before** it looks for the nearest ones,
and the function answers `True` (this one counts) or `False`:

```python
def at_the_office(document: Document) -> bool:
    return document.metadata["board"] == "office"

store.similarity_search_with_score(question, k=2, filter=at_the_office)      # the function itself, without brackets
```

The third part of the output shows why the order matters. There the program took the best two of **all** notices first, and then
threw away those that are not from the office. Both had to go, and nothing was left, although the office has a notice about its
hours. A filter inside the search gives you the best two **of the office**.

(Many other stores take a dictionary in place of the function, such as `filter={"board": "office"}`. The idea is the same.)

In `boards.py` the board stands in the function as a fixed word. If it should come from an argument, write the function **inside**
another one. There it can use the arguments of the outer function. This one finds the rate that is closest to what a farmer wishes
for:

```python
def nearest_rate(rates, wish):
    def distance(rate):
        return abs(rate - wish)            # wish belongs to the outer function
    return min(rates, key=distance)        # min calls distance with each rate

nearest_rate([1850, 1200, 4600], wish=1500)          # 1200
```
:::

:::step{type=task task=search_threshold title="Your turn: a threshold, and one file only" file="18-vector-stores/store.py" line="15-19"}
`search(store, question, k, min_score, source)` gives back everything the store finds. Make it keep two promises:

- **Close enough.** It keeps only the pairs whose score is **at least** `min_score`, in the same order.
- **The right file.** If `source` names a file, only the chunks of this file count, and the caller gets the best `k` of **them**. If
  nobody names a file, `source` is `None`, and the whole rule book is searched.

| The best scores in the store | `min_score` | `source` | Must give |
|---|---|---|---|
| 0.469 loans.txt, 0.382 loans.txt, 0.264 membership.txt | 0.3 | `None` | the first two pairs |
| the same | 0.382 | `None` | the first two pairs: 0.382 is at least 0.382 |
| the same | 0.2 | `"membership.txt"` | the pair of membership.txt, also with `k=1` |
| 0.089, 0.064, 0.063 | 0.3 | `None` | an empty list |

Think about two things before you write. Where does the choice of the file have to happen, so that `k=1` still finds something in
the third row? And what should your filter answer when `source` is `None`?

`search` gives back pairs, not only the documents: chapter 20 needs the scores. And it uses its arguments. `min_score` is 0.3
only if the caller says nothing else.

See it work before you press Check. `main.py` prints what the store finds, and below it what your `search` keeps. The last
question is asked in `spraying.txt` only:

```bash run
cd /workspace/18-vector-stores && python main.py
```

Press **Check**.
:::

:::step{type=try title="The threshold keeps France out, and one good answer too"}
A real run (your scores can differ by one in the last digit):

```text
$ python main.py
Can I store 80 crates of onions?
   all three: 0.609 storage.txt, 0.531 storage.txt, 0.346 storage.txt
   kept     : 0.609 storage.txt, 0.531 storage.txt, 0.346 storage.txt
How much loan can I get for 4 acres?
   all three: 0.469 loans.txt, 0.382 loans.txt, 0.264 membership.txt
   kept     : 0.469 loans.txt, 0.382 loans.txt
Who can tell me what is wrong with my vines?
   all three: 0.298 spraying.txt, 0.289 storage.txt, 0.268 spraying.txt
   kept     : nothing
What is the capital of France?
   all three: 0.089 membership.txt, 0.064 loans.txt, 0.063 loans.txt
   kept     : nothing
Who can tell me what is wrong with my vines? (only spraying.txt, from 0.25 on)
   kept     : 0.298 spraying.txt, 0.268 spraying.txt
```

The threshold did its job three times. It kept the storage chunks, dropped the unrelated membership chunk from the loan
question, and returned nothing for France.

And once it cost us. "Who can tell me what is wrong with my vines?" has an answer in `spraying.txt`: show a sample to
Mrs. Kulkarni. The search did find that chunk, in third place with **0.268**, just under 0.3. (The first one, 0.298, is the
other chunk of the same file, about the spray diary.) The question never says "spray", "agronomist" or "disease", so all its
scores are low.

Would 0.25 be better? Then the vines get their answer, but a chunk about storage (0.289) comes with it, and the loan
question gets the membership chunk (0.264). There is no perfect number: a threshold trades missed answers against noise, and
chapter 20 shows how to measure a search instead of guessing.

The last block shows a way out for the times when your program knows more than the question. If the member asks on the page about
spraying, `source="spraying.txt"` keeps the storage chunk away. Then 0.25 does no harm, and the answer is among the two chunks.
:::

:::step{type=example title="A store that lasts, and a notice that changes" file="18-vector-stores/lasting.py" line="19-41"}
An `InMemoryVectorStore` lives in the memory of your program. When the program ends, it is gone, and at the next start every chunk
has to be embedded, and paid for, again. And there is a second problem: tomorrow the tractor costs more. `lasting.py` is finished
and solves both, for the six notices of the boards. Start it twice, and compare the first lines:

```bash run
cd /workspace/18-vector-stores && python lasting.py
```

```text
6 notices embedded and saved in boards.json, 242 kB
What does the tractor cost?
  0.609  A tractor can be rented for Rs 900 a day.  (board: office)
  0.224  Lorries wait behind the white line.  (board: gate)
```

```bash run
python lasting.py
```

```text
6 notices read from boards.json, none had to be embedded
What does the tractor cost?
  0.609  A tractor can be rented for Rs 900 a day.  (board: office)
  0.224  Lorries wait behind the white line.  (board: gate)
```

Two calls do it. `store.dump("boards.json")` writes the whole store into a file, and `InMemoryVectorStore.load("boards.json",
embeddings)` reads it again. (It still needs the embedding model, for the questions.) Why 242 kB for six short sentences? Each one
has a vector of 1,536 numbers, and here they are written out as text. For a rule book that is fine. For a hundred thousand chunks
you take a database, as in "Go deeper".

Now the rent goes up to Rs 1,100. The program puts up the new notice in two ways:

```bash run
python lasting.py 1,100
```

```text
6 notices read from boards.json, none had to be embedded
the new notice was only added:
  0.622  A tractor can be rented for Rs 1,100 a day.  (board: office)
  0.609  A tractor can be rented for Rs 900 a day.  (board: office)
the new notice took the place of the old one:
  0.622  A tractor can be rented for Rs 1,100 a day.  (board: office)
  0.224  Lorries wait behind the white line.  (board: gate)
```

**Only added:** both prices are in the store now, and a search brings both. Which one is right? The model cannot know that, and
the member who gets the wrong one cannot either.

**In its place:** every entry of a store has an **id**. If you give none, the store makes up a new one each time, so the same text
can be in it twice. `boards.py` gives an id to each notice, `Document("A tractor ...", id="tractor", metadata=...)`. A new
Document with the same id takes the place of the old one. And `store.delete(["tractor"])` would take the notice out. The program
uses `delete` to remove the first, doubled one again.

For the rule book, the file and the start of the chunk make a good id: `loans.txt-0`, `loans.txt-243`. When a whole file changes,
delete all its old chunks first and add the new ones after that. The new text may give fewer chunks than the old one, and then a
few old ones would stay behind:

```python
old = [id for id, entry in store.store.items() if entry["metadata"]["source"] == "loans.txt"]
store.delete(old)
store.add_documents(new_chunks)
```
:::

:::step{type=predict title="Guess first"}
:::question
You move the chunks to another store. Its score is a **distance**: 0 means identical, and more is worse. You keep
`score >= 0.3` as it is. What happens?
:::
- [ ] The search works as before, because 0.3 means the same everywhere
- [ ] LangChain converts the numbers, so that a high score is always a good one
- [x] The best chunks are thrown away, and the far ones are kept
:::explain
With a distance the best match has the smallest number, so `>= 0.3` drops exactly the closest chunks. Scores cannot be
compared between stores, or between embedding models. Look up what a store's score means, then choose the threshold again.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why must the question be embedded with the same model as the chunks?
:::
- [x] Two models put the same text in different places, so their scores mean nothing
- [ ] Two models would cost twice as much for every question
- [ ] The store can load only one embedding model at a time
:::explain
Each model has its own space, so comparing a vector of one with a vector of another says nothing. If you change the
embedding model, every chunk has to be embedded again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
With the threshold 0.3, the question about the vines found nothing. The chunk with its answer had 0.268. What does that show?
:::
- [ ] The rule book has no answer to this question
- [x] A threshold sometimes costs you a good answer
- [ ] The embedding model needs the word "spray" to find the chunk
:::explain
The search did find the chunk, among the best three. The threshold threw it away. Measure on real questions (chapter 20), and
choose the trade you can live with.
:::
:::

:::step{type=deep-dive title="Go deeper: stores in production"}
**A shortcut.** `InMemoryVectorStore.from_documents(chunks, OpenAIEmbeddings(model="ai-embed"))` makes the store and adds the
chunks in one line. You will meet it in the files of the next chapters.

**A filter as a wall.** One store can hold the rules of many co-ops, if every search is filtered by the co-op of the member who
asks. Then this filter must come from your program, from what it knows about the login, and never from the model or from the text
of the question. It is the rule of chapter 12 again.

**A database on your own computer.** For many chunks, and for several programs that use them at once, the usual choice is
PostgreSQL with the extension pgvector. If you have Docker on your own computer, these lines start one and install the package that
connects it with LangChain. (They do not work in this lab.)

```bash
docker run --name pgvector-container -e POSTGRES_USER=langchain -e POSTGRES_PASSWORD=langchain \
  -e POSTGRES_DB=langchain -p 6024:5432 -d pgvector/pgvector:pg16
pip install langchain-postgres
```

The rest looks familiar:

```python
from langchain_postgres import Column, PGEngine, PGVectorStore

engine = PGEngine.from_connection_string(url="postgresql+asyncpg://langchain:langchain@localhost:6024/langchain")
engine.init_vectorstore_table(table_name="rules", vector_size=1536,               # only once: it creates the table
                              id_column=Column("id", "TEXT"), metadata_columns=[Column("source", "TEXT")])
store = PGVectorStore.create_sync(engine=engine, table_name="rules", embedding_service=embeddings,
                                  id_column="id", metadata_columns=["source"])
store.add_documents(chunks)
store.similarity_search_with_score(question, k=3, filter={"source": "loans.txt"})
```

Two things differ from this chapter. The filter is a dictionary. And the score is a **distance**, so 0 means identical, and
`score >= min_score` would be the wrong way round.
:::

:::step{type=recap}
You can now:

- embed chunks into a vector store with `OpenAIEmbeddings` and `InMemoryVectorStore`;
- search with scores, and know what this store's score means;
- keep unrelated chunks out with a threshold chosen from real scores;
- explain what a threshold costs, after watching it drop a good answer;
- search in a part of the store with a filter, and say why choosing afterwards is not the same;
- keep a store in a file, and replace or delete an entry by its id.

Next, chapter 19: retrieval-augmented generation. Navin searches the rule book, then answers from what it found.

:::photo{src="/lesson-images/langchain/lc-18-notes.webp" alt="Handwritten notes about vector stores: A vector store keeps each chunk's vector with its text and metadata. Embed the chunks once, and the question with the same model. A store returns its k nearest chunks, however unrelated. Here the right chunks scored 0.298 to 0.609, France under 0.1. A threshold of 0.3 kept France out, and the vines answer too. A score's meaning depends on the store and the model." ai="true"}
One page of notes for this chapter. (The 0.298 on it is the best chunk of the right file for the question about the vines. The
chunk with the answer scored 0.268.)
:::
:::

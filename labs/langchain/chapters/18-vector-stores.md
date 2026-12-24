:::step{type=story title="Embed once, search many times"}
Chapter 3 compared a question with five FAQ vectors, made in advance. The rule book has twelve chunks today and will have
hundreds next year. Each chunk must be embedded once (that is a model call, and costs a little), stored with its text
and metadata, and then searched in milliseconds for every question a member asks.

That is what a **vector store** does: it keeps each chunk's vector next to its text and metadata, and finds the
vectors closest to a question's. LangChain has one interface for dozens of them, from `InMemoryVectorStore` (in
your Python process, perfect for learning) to PostgreSQL with pgvector, Elasticsearch, Redis or Pinecone in production.

:::mission
Embed the rule book's chunks into a vector store, then search it with a threshold that keeps unrelated chunks out.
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

:::step{type=concept title="Scores, and a threshold" file="18-vector-stores/store.py" line="15-18"}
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
dear = [(crop, rate) for crop, rate in rates if rate >= 1850]
print(dear)                    # [('onion', 1850), ('grapes', 4600)]
```

`>=` means "at least", so onions at exactly 1,850 are in. With `>` they would be out.
:::

:::step{type=task task=search_threshold title="Your turn: search with a threshold" file="18-vector-stores/store.py" line="15-18"}
`search(store, question, k, min_score)` gives back everything the store finds. Make it keep only the pairs whose score is
**at least** `min_score`, in the same order.

| The store finds | `min_score` | Must give |
|---|---|---|
| 0.469, 0.382, 0.264 | 0.3 | the first two pairs |
| 0.469, 0.382, 0.264 | 0.382 | the first two pairs: 0.382 is at least 0.382 |
| 0.089, 0.064, 0.063 | 0.3 | an empty list |

It gives back pairs, not only the documents: chapter 20 needs the scores. And it uses its arguments. `min_score` is 0.3 only
if the caller says nothing else.

See it work before you press Check. `main.py` prints what the store finds, and below it what your `search` keeps:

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
   all three: 0.089 membership.txt, 0.065 loans.txt, 0.063 loans.txt
   kept     : nothing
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

**Stores that last.** `InMemoryVectorStore` is empty after every start, so the chunks are embedded, and paid for, again. A
real app embeds them once, into a database such as PostgreSQL with pgvector, and keeps the vectors.

**Filters.** Most stores can search only within a filter (only `spraying.txt`, only rules that a member may see). That is also
how one store can serve many co-ops safely.

**Changing a rule.** Keep the ids that `add_documents` returns. With them you can delete the old version of a changed rule and
add the new one. Otherwise both stay in the store, and a search can find the old one.
:::

:::step{type=recap}
You can now:

- embed chunks into a vector store with `OpenAIEmbeddings` and `InMemoryVectorStore`;
- search with scores, and know what this store's score means;
- keep unrelated chunks out with a threshold chosen from real scores;
- explain what a threshold costs, after watching it drop a good answer.

Next, chapter 19: retrieval-augmented generation. Navin searches the rule book, then answers from what it found.

:::photo{src="/lesson-images/langchain/lc-18-notes.webp" alt="Handwritten notes about vector stores: A vector store keeps each chunk's vector with its text and metadata. Embed the chunks once, and the question with the same model. A store returns its k nearest chunks, however unrelated. Here the right chunks scored 0.298 to 0.609, France under 0.1. A threshold of 0.3 kept France out, and the vines answer too. A score's meaning depends on the store and the model." ai="true"}
One page of notes for this chapter. (The 0.298 on it is the best chunk of the right file for the question about the vines. The
chunk with the answer scored 0.268.)
:::
:::

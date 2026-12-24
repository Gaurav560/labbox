:::step{type=story title="A memory for facts"}
Chapter 5 searched five FAQ questions by meaning, embedding all five again for every question. Sahyadri Rail has more:
help cards, rule books, timetables, monsoon procedures, hundreds of pages that change every season. Embedding them all
on every question would be slow and expensive, and the model's context window could never hold them all anyway.

The answer is to embed each piece of text **once**, keep the vectors in a database built for searching by meaning,
and for each question find only the few pieces that matter. That database is an **embedding store** (also called a
vector store or vector database), and it is the foundation of retrieval-augmented generation in chapter 23.

:::mission
Store Setu's help cards in an embedding store with their metadata, and search it with a threshold that keeps
irrelevant cards out.
:::
:::

:::step{type=concept title="What an embedding store keeps"}
Each entry in an embedding store has three parts:

| Part | Setu's example | Used for |
|---|---|---|
| The **embedding** | 1,536 numbers (text-embedding-3-small's size; other models differ) | Searching by meaning |
| The **text** (a `TextSegment`) | "Each passenger may carry 40 kg of luggage free..." | Giving to the model, or showing |
| The **metadata** | `title=Luggage`, `type=rule` | Filtering, citing sources |

A `TextSegment` is LangChain4j's class for one piece of text plus its `Metadata`, a small map of key and value pairs.

LangChain4j's `EmbeddingStore` interface has two main operations, `add(embedding, segment)` and `search(request)`, and
many implementations: `InMemoryEmbeddingStore` for learning and tests, and real databases (PostgreSQL with pgvector,
Elasticsearch, Redis, Qdrant, Milvus, Pinecone...) for production. Your code depends on the interface, as it does on
`ChatModel`.

This chapter uses OpenAI's embedding model through the gateway (alias `ai-embed`) instead of chapter 5's local one:

```java
OpenAiEmbeddingModel.builder().baseUrl(baseUrl).apiKey(apiKey).modelName("ai-embed").build()
```

This model (not every model) handles many languages, gives 1,536 numbers per text, and is priced by OpenAI at $0.02 per
million tokens: embedding all six of Setu's cards costs a small fraction of a cent.
:::

:::step{type=history title="Searching a billion vectors"}
:::before{title="Comparing with everything"}
Chapter 5's search compared the question with every stored vector. With five vectors that is instant; with a hundred
million, every question would take seconds, and recommendation systems at companies like Facebook had billions.
:::

In **2016** Yury Malkov and Dmitry Yashunin published **HNSW** (Hierarchical Navigable Small World graphs): vectors
linked in layered graphs, so a search hops quickly towards the right neighbourhood instead of visiting everything. In
**2017** Facebook released **FAISS**, a library for searching billions of vectors. Then came databases built around
it (Milvus in 2019, Pinecone, Qdrant and Weaviate soon after), and in **2021** **pgvector** added vector search to
PostgreSQL, so many teams could keep vectors next to their ordinary tables.

:::solved
**Nearest neighbours, fast.** Vector indexes find the closest vectors approximately, in milliseconds, among millions.
"Approximately" is the price: a fast index can occasionally miss a match an exhaustive search would find.
:::

:::timeline
- **2016** HNSW graphs for fast approximate search.
- **2017** FAISS from Facebook AI Research.
- **2019** Milvus, an open-source vector database.
- **2021** pgvector: vectors inside PostgreSQL.
:::

Facebook's data centre at Prineville, Oregon, opened in **2011**. Buildings like this hold the billions of vectors that libraries like FAISS were written to search.

:::photo{src="/lesson-images/langchain4j/facebook-data-center.webp" alt="A long, low, windowless white building behind a row of pine trees, in dry grassland under a grey sky" credit="Gary Halvorson, Oregon State Archives" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File%3AFacebook%2C_Highway_126%2C_Prineville_-_DPLA_-_fd9c0cae95b43c5864c55d3eef1bf5a6.jpg"}
Facebook's data centre at Prineville, Oregon.
:::
:::

:::step{type=example title="Worked example: one entry"}
The operations team wants its notices searchable too. Storing **one** notice takes three steps (only to read; this code is not
in your project):

```java
TextSegment segment = TextSegment.from("The Konkan Breeze runs 40 minutes late on 29 November.",
        Metadata.from("from", "operations").put("day", "2026-11-29"));
Embedding embedding = model.embed(segment).content();     // one call to the embedding model
notices.add(embedding, segment);                          // vector + text + metadata
```

`Metadata.from(key, value)` starts the little map, and every `.put(key, value)` adds one more pair. The keys are your own
choice; what matters is that the code that reads them later uses the same ones.

`model.embed(...)` returns a `Response<Embedding>` (like a chat model, an embedding model reports token usage), so
`.content()` gets the vector. For many texts, `model.embedAll(segments)` embeds them in one request, which is faster
and kinder to rate limits.

`notices` is an `EmbeddingStore<TextSegment>`: a store whose entries are segments. The simplest one lives in memory:
`new InMemoryEmbeddingStore<>()`. It is empty again when the program ends.
:::

:::step{type=task task=store_cards title="Your turn: store the cards" file="22-embedding-stores/src/main/java/com/setu/Store.java" line="31-37"}
`Store.load(model, cards)` returns an empty store. Fill it: afterwards it holds **one entry for each card**, and each entry has

- the embedding of the card's text,
- the card's text itself, as a `TextSegment`,
- two pairs of metadata: `title` and `type`, with the values of this card.

`Cards.java` shows what a card is: a record, so you read its parts with `card.title()`, `card.type()` and `card.text()`. The
six cards give a store with six entries.

The usual slip: a segment with only the text. Nothing fails, and the search still finds the right cards, but there is no
title to show. The first three questions of `Setu.java` then print `[null]`.

Press **Check**.
:::

:::step{type=concept title="Searching, and what a score means" file="22-embedding-stores/src/main/java/com/setu/Store.java" line="39-44"}
A search is a request with the question's embedding and two limits. With the notices of the example:

```java
EmbeddingSearchRequest request = EmbeddingSearchRequest.builder()
        .queryEmbedding(model.embed("Is my train late on Sunday?").content())
        .maxResults(1)      // at most this many
        .minScore(0.65)     // and only entries that score at least this
        .build();
for (EmbeddingMatch<TextSegment> match : notices.search(request).matches()) {      // best first
    System.out.println(match.score() + "  " + match.embedded().text());
}
```

Each `EmbeddingMatch` has the `score`, the `embedded()` segment and its id. The segment gives back what you stored: `text()`,
and `metadata()`, where `getString("day")` reads one value.

:::diagram{name="l4j-vector-search"}
The real scores of all six cards for two questions; the dashed line is minScore(0.7).
:::

Read the scores carefully. LangChain4j's **score** is not the cosine similarity of chapter 5: it is rescaled to run
from 0 to 1, as **(cosine + 1) / 2**. So a score of **0.5 means a cosine of 0**: unrelated, not "half relevant". Here
are the real top three scores for two questions about Setu's cards, with no threshold:

```text
Can I take my bicycle?  0.712 Luggage  0.645 Lost property  0.612 Pets
What is the capital of France?  0.543 Accessibility  0.538 Lost property  0.526 Luggage
```

The right card scores 0.71. Two cards that do not answer the question still score above 0.6. And a question about France,
which no card answers, still gets 0.54 for its best card. With a minimum of 0.5 the France question would return two cards.
For this model and these cards, **0.7** separates the right answers from the noise. That number is not universal: test
your threshold on your own real questions, and test it again whenever you change the embedding model.
:::

:::step{type=task task=search_store title="Your turn: search with a threshold" file="22-embedding-stores/src/main/java/com/setu/Store.java" line="39-44"}
Finish `Store.search(store, model, question, max)`. It returns the **titles** of the cards that are closest in meaning to the
question:

- the best one first (the matches already come in that order);
- at most `max` of them;
- only cards that score at least **0.7**. When no card does, the list is empty.

| Question | max | Titles |
|---|---|---|
| Can I take my bicycle? | 2 | `[Luggage]` |
| What is the capital of France? | 2 | `[]` |

The usual slip: a lower minimum, such as 0.5. Then every question gets two cards: the bicycle question also finds Lost
property, the bag question Luggage, and the France question finds Accessibility and Lost property.

Now run it:

```bash run
cd /workspace/22-embedding-stores && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="The right card, or none"}
The embedding model gives the same numbers for the same text, so your output should look like this one:

```text
dimensions: 1536
Can I take my bicycle? -> [Luggage]
My train is stuck because of rain -> [Monsoon]
I left my bag on the train -> [Lost property]
What is the capital of France? -> []

Can I take my bicycle?  0.712 Luggage  0.645 Lost property  0.612 Pets
What is the capital of France?  0.543 Accessibility  0.538 Lost property  0.526 Luggage
```

(The last digit of a score can differ by one from run to run.)

Each question finds exactly its card. The third one is the most interesting: the Lost property card says "Items found on
trains are kept at Pune station". It never says "bag" or "left", and it is still the closest in meaning. And the France
question finds **nothing**, which is exactly what Setu needs to know: no card answers this, so it should not pretend.
:::

:::step{type=predict title="Guess first"}
:::question
You switch from text-embedding-3-small to a different embedding model. What must you do with the store?
:::
- [ ] Nothing: the vectors of all models mean the same
- [ ] Change only minScore, because the new model gives other scores
- [x] Embed every stored text again, and test the threshold again
:::explain
Vectors from different models live in different spaces, and they may have different lengths. Mixing them makes every
score meaningless.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A match has score 0.5. What does that mean in LangChain4j?
:::
- [x] A cosine similarity of 0: the texts are unrelated
- [ ] The card answers about half of the question
- [ ] A good match, because most scores are lower than that
:::explain
Scores are (cosine + 1) / 2, so 0.5 is where the cosine is 0. In this chapter even the card that fits a question about France
best scores 0.54.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why keep metadata (title, type) with each segment?
:::
- [ ] The embedding model needs a title to make a good vector
- [x] To show or cite where a match came from, and to filter a search
- [ ] It makes the vectors smaller, so that the search is faster
:::explain
Metadata turns a match into something useful: which card, which file, which rule. With a filter you can also search only the
rules and leave out the service notes.
:::
:::

:::step{type=deep-dive title="Go deeper: embedding stores in production"}
**Metadata filters.** `EmbeddingSearchRequest.builder().filter(metadataKey("type").isEqualTo("rule"))` searches only
the rules. Filters also enforce access: a passenger's search must never return another passenger's documents.

**PGvector.** `PgVectorEmbeddingStore` keeps vectors in PostgreSQL, next to your other data. pgvector offers two kinds
of index for fast search, HNSW and IVFFlat. A good first production store for most Java teams.

**Ids and updates.** `add(...)` returns an id. Keep it, so a changed card can be removed and added again instead of
duplicated.

**Cost and speed.** Embedding is cheap; the expensive part is usually re-embedding everything when you change models
or chunking. Plan for it.
:::

:::step{type=recap}
You can now:

- explain what an embedding store keeps: vectors, text and metadata;
- store segments with an embedding model and `InMemoryEmbeddingStore`;
- search with `maxResults` and `minScore`, and read scores as (cosine + 1) / 2;
- choose a threshold from real scores, and know when to re-embed.

Next, chapter 23: retrieval-augmented generation. Setu answers from the railway's own documents, found by meaning.

:::photo{src="/lesson-images/langchain4j/l4j-22-notes.webp" alt="Handwritten notes titled Embedding stores: each piece of text is kept as its vector, the text and metadata such as a title; embed each card once, store it, embed the question, score every card, keep 0.7 and above; score is cosine plus one, divided by two, so 0.5 means unrelated; the bicycle question finds only Luggage at 0.712; the France question, best 0.543, finds no card; with minScore 0.5 every question got two cards" ai="true"}
One page of notes for this chapter.
:::
:::

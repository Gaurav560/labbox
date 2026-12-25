:::step{type=story title="Twelve cards today, thousands tomorrow"}
In chapter 11 Atlas compared a question with six descriptions, embedding all six every time. That is fine for six. The
museum has twelve exhibit cards today; the archive team has three thousand catalogue entries waiting; a big museum has
a million. Embedding everything again for every question would be slow and wasteful, and comparing a question with a
million vectors one by one would be slower still.

The answer is a **vector store**: a database for embeddings. You embed each document **once**, when you add it, and
the store keeps the text, its vector and its metadata together. A search embeds only the question, and the store finds
the nearest documents for you.

The great card catalogues of old libraries solved the same problem for books: every book got its card once, filed by
subject, and finding one never meant walking past every shelf.

:::photo{src="/lesson-images/spring-ai/catalogue-drawers.webp" alt="Rows of wooden catalogue drawers with metal label holders; one drawer is pulled out, full of index cards" credit="Dr. Marcus Gossler" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Schlagwortkatalog.jpg"}
The subject catalogue of the University Library of Graz: every book filed once, found many times.
:::

:::mission
Put every exhibit card into a vector store at start-up, and search it by meaning, with a limit on how many and how weak
the matches may be.
:::
:::

:::step{type=concept title="Documents, vectors and metadata"}
Spring AI's unit of knowledge is a **`Document`**: a piece of text, plus **metadata** (a map of facts about it), plus,
once stored, its embedding.

```java
new Document("The planetarium is a 15 metre dome ...", Map.of("file", "planetarium.md"))
```

Metadata is how you remember where a text came from (a file, a page, a gallery), and later how you filter ("only
cards from the Space Gallery") and cite sources (chapter 14).

A **`VectorStore`** has two jobs:

| Method | Does |
|---|---|
| `add(...)` | takes a list of documents, embeds each one with the `EmbeddingModel` and keeps it |
| `similaritySearch(...)` | takes a search request, embeds its question and returns the most similar documents, best first |

Spring AI has one `VectorStore` interface and over twenty implementations: PGvector (PostgreSQL), Redis, Elasticsearch,
MongoDB Atlas, Pinecone, Weaviate, Qdrant, Chroma and more. Atlas uses **`SimpleVectorStore`**, which keeps everything in
memory. It is made for learning and for tests. The code around it stays the same when you move to a real database.

:::diagram{name="ai-vector-store"}
What happens at start-up, and what happens in one search.
:::
:::

:::step{type=task task=add_documents title="Your turn: load the cards" file="12-vector-store/src/main/java/com/atlas/CardLoader.java" line="34"}
In `12-vector-store`, the class `CardLoader` runs at every start (it is an `ApplicationRunner`: Spring calls its `run` method once
the app is up). It already reads every card in `src/main/resources/exhibits/` into a `Document`, with the name of its `file` in the
metadata. But then it stops, and the store stays empty. Finish it:

- all documents of the list end up in the vector store;
- then the app prints one line with their number, such as `Loaded 12 exhibit cards into the vector store.` That line is for you: it
  tells you when the cards are ready. Take the number from the list, so that it stays right when the museum adds a card.

You do not need a loop of your own: `add` takes the whole list. Call it once, after the loop that reads the cards. (Inside that
loop, the first card would be embedded twelve times, and every embedding costs time and money. `SimpleVectorStore` sends one
request per document to the embedding model anyway. We counted twelve in the gateway's log, about half a second apart.)

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/12-vector-store && mvn -q -o spring-boot:run
```

Wait for your line. The usual slip is to search too early: the web server is up some seconds before the cards are loaded, and
until then a search finds little or nothing.

Press **Check**.
:::

:::step{type=example title="Worked example: a search request" file="12-vector-store/src/main/java/com/atlas/SearchController.java" line="27"}
A search is described by a `SearchRequest`. This one belongs to a library that looks for books:

```java
List<Document> books = shelf.similaritySearch(SearchRequest.builder()
        .query("a story about a lighthouse")  // embedded for you
        .topK(5)                              // at most 5 results
        .similarityThreshold(0.3)             // none weaker than 0.3
        .build());
```

1. `query` is the text to look for; the store embeds it with the same model as the documents.
2. `topK` caps how many documents come back. Each one will cost tokens when you send it to the model, so keep it small.
3. `similarityThreshold` drops weak matches. Without it, a search returns `topK` documents even for a question that the
   documents know nothing about.

Each returned `Document` carries its `getScore()`: the similarity, between 0 and 1 here. Which threshold is right depends on
your documents and your embedding model, so measure it. You will do that in a moment.
:::

:::step{type=task task=search_cards title="Your turn: search by meaning" file="12-vector-store/src/main/java/com/atlas/SearchController.java" line="28"}
Finish `GET /search?q=...&k=...`: it returns the `k` cards that are closest in meaning to the question `q`, best first. Cards with a
similarity below **0.5** are left out, even if fewer than `k` remain.

The lines below the TODO already turn the found documents into the answer. Only the search itself is missing.

The usual slips:

- Leaving out the threshold. Every question then gets `k` cards, a question about pizza too.
- Writing a fixed number where `k` belongs. The search works, but the caller cannot choose any more.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/12-vector-store && mvn -q -o spring-boot:run
```

Wait for the line with the 12 cards, and search in Terminal 2:

```bash run
curl -sS -G localhost:8080/search --data-urlencode "q=Where is the pendulum?" | jq -c ".[] | {file, score}"
```

Press **Check**.
:::

:::step{type=try title="Real searches, one honest miss, and a real database"}
Four questions to the twelve cards:

```bash run
for q in "Where is the pendulum?" "Has India sent anything to Mars?" "How much is a ticket for a child?" "What is the recipe for pizza?"; do echo "[$q]"; curl -sS -G localhost:8080/search --data-urlencode "q=$q" | jq -c ".[] | {file, score}"; done
```

```text
[Where is the pendulum?]
{"file":"foucault-pendulum.md","score":0.6370670859644086}
[Has India sent anything to Mars?]
{"file":"mangalyaan.md","score":0.5420636668150829}
[How much is a ticket for a child?]
[What is the recipe for pizza?]
```

(Your scores can differ after the fourth digit. We asked for the pendulum six times and got three slightly different numbers,
0.63706 to 0.63709. That never changes which card wins.)

The pendulum and the Mars mission were found, and the question never names Mangalyaan. Pizza found nothing, as it should:
the threshold kept the store from returning random cards. And the ticket question found **nothing**, although the
visitor-information card does give the price. Why? That card is about opening hours, tickets **and** directions. Its
one vector is an average of all three topics, so it is not close enough to a question about one of them.

We also searched without a threshold, to see all scores. The best cards got 0.64 and 0.54. Cards about something else got 0.02 to
0.29. (One card stood between them: Chandrayaan-3, the moon mission, got 0.47 for the Mars question.) The best card for the ticket
question was the right one, visitor-information, but with only 0.219.

A whole card is often too big a unit. Chapter 13 repairs the ticket question by cutting the documents into smaller, focused
pieces.

**The same cards in PostgreSQL.** `SimpleVectorStore` forgets everything when the app stops, and pays for twelve embeddings at
every start. A real museum keeps its vectors in a database. For most Spring teams that is PostgreSQL with the extension
**pgvector**, because the vectors then live next to their other data. Your lab machine has no database, so this part is for your
own computer, with Docker. Start the database there:

```bash
docker run -d --name museum-db -p 5432:5432 -e POSTGRES_PASSWORD=museum pgvector/pgvector:pg19
```

Add the starter to the `pom.xml`, and tell the app in `application.properties` where the database is:

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
```

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/postgres
spring.datasource.username=postgres
spring.datasource.password=museum
spring.ai.vectorstore.pgvector.initialize-schema=true
```

With the last line Spring AI makes the table `vector_store` and its index by itself. Then delete `VectorStoreConfig.java`,
because the starter brings a `VectorStore` of its own. `CardLoader` and `SearchController` need no change for that, since they
only know the interface.

We did that with this chapter's app, and the first search worked at once. Then we stopped the app, started it again, and asked
"Has India been to the Moon?":

```text
{"file":"chandrayaan-3.md","score":0.5218381285667419}
{"file":"chandrayaan-3.md","score":0.5218381285667419}
```

The same card twice, and 24 rows in the table instead of 12. A database remembers, and `CardLoader` adds all the cards at every
start. The cure is an id that never changes, made from the name of the file. Then a second start replaces the old rows:

```java
String id = UUID.nameUUIDFromBytes(card.getFilename().getBytes(StandardCharsets.UTF_8)).toString();
documents.add(new Document(id, text, Map.of("file", card.getFilename())));
```

After two starts with this line there were 12 rows, and one answer. (All cards are still embedded again at every start. Chapter 20
says what a museum does about that. And the scores here are not those from above, because we tried this with another embedding
model, `embeddinggemma`.)
:::

:::step{type=predict title="Guess first"}
:::question
You search with `topK(3)` and no threshold, for "What is the recipe for pizza?". What comes back?
:::
- [ ] Nothing at all, because no card mentions pizza
- [ ] An error: the store cannot answer the question
- [x] Three cards anyway, with low scores
:::explain
Similarity search always ranks; without a threshold it returns the top three, however poor. We tried it: the DNA model (0.16),
the whispering dishes (0.14) and the camera obscura (0.11). Sent to the model as "context", such cards could lead it astray. A
threshold turns "least bad" into "nothing found".
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When are documents embedded in a vector store?
:::
- [ ] At every search, together with the question, so that both are fresh
- [x] Once, when they are added
- [ ] Never: only the question is embedded, and compared with the text
:::explain
That is the point of a vector store: pay for embedding once, search many times. (With `SimpleVectorStore` "once" means
once per start, because it lives in memory; a database keeps them.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is the metadata `file` for?
:::
- [x] It records where each text came from
- [ ] The store opens this file again for each search, to have the newest text
- [ ] Without it the store could not tell two documents apart
:::explain
Metadata travels with the document. It is there for filters, and for naming the source: in chapter 14 you will use it to show visitors
which card an answer came from.

One surprise: Spring AI writes the metadata in front of the text before the embedding model reads it. For one of our cards the text
began with `file: whispering-dishes.md` (`lab requests --last`, right after a start, shows it). So metadata has a small influence on the
scores, too. In chapter 16 you will measure how much.
:::
:::

:::step{type=deep-dive title="Go deeper: real vector databases"}
**The index.** `SimpleVectorStore` compares the question with every card. That is fine for twelve, and slow for a million. The
starter for pgvector makes an **HNSW index**. It finds near neighbours among millions of vectors in milliseconds, because it checks
only a small part of them. The price: now and then it misses one.

**Filters.** `SearchRequest.builder().filterExpression("gallery == 'Space Gallery'")` searches only matching metadata,
with the same portable expression syntax on every store.

**Keeping a `SimpleVectorStore`.** `store.save(file)` and `store.load(file)` write and read the store as JSON, handy
for tests and demonstrations.

**Rate limits.** `SimpleVectorStore` sends one embedding request for each document. The stores for real databases send many
documents in one request (Spring AI calls it a batching strategy). With thousands of documents, that and a slow, steady loading
job keep you under your provider's limits.
:::

:::step{type=recap}
You can now:

- explain what a vector store is for: embed once, search many times, by meaning;
- create `Document`s with metadata, and load them at start-up with `store.add(...)`;
- search with `SearchRequest`: a query, `topK` and a `similarityThreshold`;
- read real similarity scores, and explain why a big mixed document can be missed;
- move the same code to PostgreSQL with pgvector on your own computer, without storing every card twice.

Next, chapter 13: the ETL pipeline, to read, split and load documents properly.

:::photo{src="/lesson-images/spring-ai/springai-12-notes.webp" alt="Sketchnote, The vector store (embed once, search many times): A vector store keeps each document's text, its embedding and its metadata. A search embeds only the question. The flow: 12 cards, store.add(), Vector store, similaritySearch(), Nearest cards. What we measured: the pendulum card scored 0.637; pizza found nothing: the 0.5 threshold worked; the ticket card scored only 0.219: too mixed; 12 cards took 12 embedding requests." ai="true"}
One page of notes for this chapter.
:::
:::

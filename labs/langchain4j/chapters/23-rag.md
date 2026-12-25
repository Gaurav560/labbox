:::step{type=story title="The rule book, in every answer"}
Sahyadri Rail's rules live in documents: refunds, luggage, pets, monsoon procedures, accessibility. They are long,
they change every season, and the important details hide in them ("musical instruments up to 1.5 metres travel free").
Chapter 11 pasted a timetable into the prompt; that works for one page, not for a rule book, and it would pay for
every page on every question.

**Retrieval-augmented generation** (RAG) does it properly: split the documents into pieces, store them in an embedding
store (chapter 22), and for each question **retrieve** the few pieces that matter and send only those with the
question. The model **generates** the answer from them. It is the most widely used pattern in AI applications today,
and LangChain4j does almost all of it for you.

:::mission
Load Sahyadri Rail's rule documents into an embedding store, then give Setu a content retriever so every answer is
grounded in the rules.
:::
:::

:::step{type=concept title="Two halves: indexing and retrieval"}
RAG has two halves, run at different times:

| Half | When | Steps | LangChain4j |
|---|---|---|---|
| **Indexing** | Once, and again when documents change | Load, split, embed, store | `FileSystemDocumentLoader`, `DocumentSplitters`, `EmbeddingStoreIngestor` |
| **Retrieval** | On every question | Embed the question, find the closest pieces, add them to the prompt | `EmbeddingStoreContentRetriever`, `.contentRetriever(...)` on an AI Service |

:::diagram{name="l4j-rag"}
This chapter's real run: the numbers come from the store and from the gateway's log.
:::

**Why split?** A whole document is one vector that blurs all its topics together, and sending a whole document
wastes tokens. A small piece means one thing, so the right one can be found and sent alone.

`DocumentSplitters.recursive(300, 30)` makes pieces of at most 300 characters. It cuts between paragraphs first. Where a
paragraph is too long, it cuts between lines, then between sentences, then between words, only as far as needed. Neighbouring
pieces may share up to 30 characters, so that a cut does not lose the connection.

Here the five rule files (1,772 characters) became **12 pieces**. In `monsoon.txt` one cut fell inside a sentence. The piece
before the cut ends with "Delays are", and the next piece begins with the same two words: those are the shared characters.
Some other pieces are only a heading, such as "Luggage" or "Monsoon travel". That is normal, and it matters later in this
chapter.

**Check yourself:** which half runs when a passenger asks a question? (Retrieval. Indexing already happened when Setu
started.)
:::

:::step{type=history title="Retrieval-augmented generation, 2020"}
:::before{title="Knowledge frozen in the weights"}
A model knows only what it was trained on, frozen at a date. To teach it new or private facts you had to train it
again, which was slow and expensive, and it still hallucinated when unsure (chapter 11).
:::

In **2020** Patrick Lewis and colleagues at Facebook AI Research published **"Retrieval-Augmented Generation for
Knowledge-Intensive NLP Tasks"**. Their model looked up passages from Wikipedia with a retriever, then generated the
answer from them, and beat larger models that had to remember everything. The paper gave the pattern its name. After
ChatGPT arrived (November 2022), RAG with an embedding store became the standard way to make a chat model answer from a
company's own documents.

:::solved
**Fresh, private, checkable knowledge.** Update a document and the next answer uses it; keep private documents in your
own store; and every answer can name the pieces it came from.
:::

:::timeline
- **2020** The RAG paper, from Facebook AI Research.
- **2022** Vector databases spread with embedding APIs.
- **2023** RAG becomes the standard pattern for company chatbots.
- **2024** Advanced RAG: query rewriting, re-ranking, hybrid search.
:::

Retrieval is older than computers. A library's **card catalogue** finds the right book from a few words, and only then do you read it. RAG works the same way: find the right pieces first, then let the model read them.

:::photo{src="/lesson-images/langchain4j/card-catalog.webp" alt="Close-up of wooden card catalogue drawers, each with a brass label holder and pull handle" credit="MarkBuckawicki" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AWooden_Card_Catalog_Furniture.jpg"}
A wooden card catalogue at a public library in Nashua, New Hampshire.
:::
:::

:::step{type=example title="Worked example: the ingestor" file="23-rag/src/main/java/com/setu/Rag.java" line="26-32"}
LangChain4j's `EmbeddingStoreIngestor` runs the whole indexing half: split, embed, store. For a folder of support
articles it reads like this (only to read; it is not in your project):

```java
List<Document> articles = FileSystemDocumentLoader.loadDocuments(Path.of("articles"), new TextDocumentParser());
EmbeddingStoreIngestor.builder()
        .documentSplitter(DocumentSplitters.recursive(500, 50))
        .embeddingModel(embeddingModel)
        .embeddingStore(store)
        .build()
        .ingest(articles);
```

Each `Document` remembers where it came from: the loader adds `file_name` and `absolute_directory_path` metadata,
and every piece keeps it, so an answer can say which file it used.

`TextDocumentParser` reads plain text. For PDF and Word files only the parser changes: the module
`langchain4j-document-parser-apache-tika` goes into `pom.xml`, and `new ApacheTikaDocumentParser()` stands in the place of
`new TextDocumentParser()`. We tried it with a PDF and a Word file, and the text of both came out. (Apache Tika, the library inside
it, knows more than a thousand kinds of files.)
:::

:::step{type=task task=ingest_rules title="Your turn: index the rules" file="23-rag/src/main/java/com/setu/Rag.java" line="26-32"}
`Rag.ingest(model, folder)` returns an empty store. Fill it with the documents of the folder, in pieces:

- the folder holds plain text files (`docs/` has five of them);
- a piece has **at most 300 characters**, and neighbours may share up to 30;
- every piece is embedded with `model` and stored with its text and its `file_name`;
- the store is an `InMemoryEmbeddingStore`, and the method returns it.

With the five rule files the store then holds 12 pieces. The worked example shows the ingestor for another folder; the classes
you need are already imported.

The usual slip: leaving out the document splitter. Nothing fails, but each whole file becomes one piece. In the lab, the whole
`luggage.txt` then scored only 0.682 for "Can I bring my guitar?", under the threshold of 0.7, so nothing was retrieved. Setu
answered: "I don’t know Sahyadri Rail’s rules for bringing guitars. Please check with the station office." The rule is in the
file. One vector for the whole file blurred the one sentence that mattered.

Press **Check**.
:::

:::step{type=concept title="Retrieval in an AI Service" file="23-rag/src/main/java/com/setu/Rag.java" line="40-48"}
The retrieval half is a **content retriever**, already written in `Rag.retriever(...)`:

```java
EmbeddingStoreContentRetriever.builder()
        .embeddingStore(store)
        .embeddingModel(embeddingModel)
        .maxResults(3)
        .minScore(0.7)        // chapter 22's threshold
        .build();
```

The builder of an AI Service has a method `.contentRetriever(...)`. With a retriever, every call first does chapter 22's
search with the question, and adds what it finds to the user message. (That has a small cost of its own: the question is
embedded first, 6 tokens here.) This is the real request Setu sent for "Can I bring my guitar?", from the gateway's log:

```text
--- system
You are Setu, the help desk assistant of Sahyadri Rail, ... Answer only from the information you are given; if it is
not there, say you don't know and suggest the station office.
--- user
Can I bring my guitar?

Answer using the following information:
Musical instruments up to 1.5 metres travel free with their owner.
```

Of five documents, one sentence travelled with the question: the piece of `luggage.txt` that matters, found by
meaning (the question says "guitar", the rule says "musical instruments"). The whole request was **106 tokens**.
Notice the system message too: it tells Setu to answer **only** from that information. Retrieval brings the facts;
the instruction stops the model filling gaps with guesses.
:::

:::step{type=task task=rag_answer title="Your turn: answer from the rules" file="23-rag/src/main/java/com/setu/Rag.java" line="34-38"}
`Rag.assistant(chatModel, store, embeddingModel)` builds a Setu that knows nothing about the rules. Change it, so that every
question goes to the model together with the pieces that are closest to it. `Rag.retriever(...)`, the method below it, already
makes the content retriever.

`AiServices.create(...)`, which stands there now, takes only a model. For anything more you need the builder, as in chapters 17
and 19.

The usual slip: building the assistant without the retriever. It compiles and runs, but Setu has no rules to read, and says
so: "I don’t know Sahyadri Rail’s refund policy for cancellations caused by landslides. Please check with the station
office." If all three answers say "I don’t know", the retriever is missing.

Now run it:

```bash run
cd /workspace/23-rag && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Answers from the rule book"}
One real run. Your words will differ, but not the facts:

```text
> My train was cancelled because of a landslide. Do I get my money back?
Yes. If Sahyadri Rail cancelled your train because of the landslide, you’re entitled to a full refund, or you can travel on the next train with a free seat using the same ticket.

> Can I bring my guitar?
Yes. Guitars up to 1.5 metres travel free with their owner.

> Is there wifi on the Monsoon Mail?
I don’t know whether the Monsoon Mail has Wi‑Fi. Please check with the station office.
```

Three questions, three behaviours you want:

| Question | Best piece found | What the model read |
|---|---|---|
| landslide | 0.818, from `refunds.txt` | three pieces, 252 tokens in |
| guitar | 0.711, from `luggage.txt` | one sentence, 106 tokens in |
| wifi | 0.702, the bare heading "Monsoon travel" | that heading, 96 tokens in |

For the landslide question four pieces scored over 0.7, and `maxResults(3)` sent the best three. The guitar question got its
rule from a sentence that never mentions guitars. And wifi is in no document: the heading came along only because the
question says "Monsoon Mail". It says nothing about wifi, and Setu admits that it does not know.

Two lessons hide here. The first: retrieval finds what is **similar**, not what is **relevant**. A word in common can be
enough.

The second: the sentence "Answer only from the information you are given" matters. Take a question that no rule answers, "Is
there a discount for students?", and leave that sentence out of the system message. In the lab, Setu then said four times out
of four: "Sahyadri Rail doesn’t currently offer a student discount." Nobody had told it so. With the sentence it said: "I
don’t know whether Sahyadri Rail offers student discounts. Please check with the station office." Try it: add the question to
the list in `Setu.java`, and take the sentence out of `src/main/resources/setu-system.txt`. Put it back afterwards.
:::

:::step{type=predict title="Guess first"}
:::question
The refund rule changes from 24 to 48 hours. What must happen before Setu gives the new answer?
:::
- [ ] The chat model must be trained again with the new rule
- [ ] Nothing: the retriever reads the files again for every question
- [x] The file must change, and its pieces in the store too
:::explain
Setu's knowledge is the store. Change `refunds.txt`, remove its old pieces and ingest the new file, and the very next answer
uses the new rule. This is why RAG beats training for facts that change.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why split documents into small pieces?
:::
- [x] A small piece has one topic, so it can be found and sent alone
- [ ] An embedding model can read only 300 characters at a time
- [ ] The model must never see a whole document of the railway
:::explain
A vector for a whole document blurs its topics, and sending whole documents costs tokens on every question. (This embedding
model reads up to 8,192 tokens at once.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
For the wifi question, the retriever sent the heading "Monsoon travel". Why?
:::
- [ ] The heading is about the trains that have wifi
- [x] Its words are similar enough to score 0.702
- [ ] A retriever always sends at least one piece
:::explain
The threshold was 0.7, and the words "Monsoon Mail" pulled the heading just over it. Similar is not the same as relevant. When
no piece reaches the threshold, the retriever sends nothing.
:::
:::

:::step{type=deep-dive title="Go deeper: better RAG"}
**Easy RAG.** `langchain4j-easy-rag` does the whole indexing half with defaults in two lines:
`EmbeddingStoreIngestor.ingest(documents, store)`, with a local embedding model (chapter 5's BGE). Good for a first
prototype.

**Sources.** Return `Result<String>` from the AI Service method, and `result.sources()` gives the pieces used, with
their `file_name` metadata, so Setu can say "according to the refund rules...".

**Follow-up questions.** The search sees only the newest question, not the conversation. We gave Setu a memory (chapter 17), asked
"What happens to the trains in heavy rain?", and then "How will I hear about it?", five times in each way:

| The question goes to the search | Found | Setu's answer |
|---|---|---|
| as it was typed: "How will I hear about it?" | nothing | "I don’t know how Sahyadri Rail notifies passengers; please check with the station office." |
| rewritten: "How will Sahyadri Rail notify me if heavy rain causes my train to stop or be cancelled?" | three pieces | "Delays are announced on platforms and sent by SMS to the phone number on your booking." and more |

For the second row, a model reads the conversation and writes the question out in full, before the search:

```java
RetrievalAugmentor augmentor = DefaultRetrievalAugmentor.builder()
        .queryTransformer(new CompressingQueryTransformer(chatModel))
        .contentRetriever(retriever(store, embeddingModel))
        .build();
```

Give it to the AI Service with `.retrievalAugmentor(augmentor)`, in the place of `.contentRetriever(...)`. The price is one more
model call for each follow-up question.

**Better searches.** The same builder takes a query router, which chooses the store for each question, and a content aggregator,
which can let a scoring model sort the found pieces again (**re-ranking**). `ExpandingQueryTransformer` searches with several
wordings of one question. Add one at a time, and keep it only if the next paragraph's number improves.

**Measure it.** Keep a list of real questions with the document that should answer each, and count how often it is
retrieved. Change the chunk size or the threshold only when that number improves (chapter 26).
:::

:::step{type=recap}
You can now:

- explain RAG's two halves, indexing and retrieval, and why documents are split;
- index a folder of documents with `FileSystemDocumentLoader`, `DocumentSplitters` and `EmbeddingStoreIngestor`;
- give an AI Service a `contentRetriever`, and read the augmented prompt it sends;
- combine a threshold and an instruction so a missing answer becomes "I don't know".

Next, chapter 24: models on your own machine with Ollama, and routing each question to the right model.

:::photo{src="/lesson-images/langchain4j/l4j-23-notes.webp" alt="Handwritten notes titled RAG, retrieve the right pieces, then generate: split documents into small pieces and store their vectors once, then send only the closest pieces with each question; 5 files, 12 pieces, the question, best piece 0.711, 107 tokens in; one sentence was enough for the guitar question; with no splitter the 1.5 metre rule was lost; for wifi only a heading matched and Setu said it does not know; change a file, index it again" ai="true"}
One page of notes for this chapter. (Its 107 tokens were counted with an older model. Today it is 106.)
:::
:::

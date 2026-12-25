:::step{type=story title="Garbage in, garbage out"}
Chapter 12 ended with a miss: "How much is a ticket for a child?" found nothing, though the answer was in the
visitor-information card. The search was not broken. The **documents** were badly cut: one card about three topics
became one vector that matched none of them well.

Retrieval is only as good as what you put into the store. Engineers who build search over documents spend most of
their time not on the model but on the **pipeline that prepares the documents**: reading them from files, cutting
them into good pieces, labelling each piece, and loading them. That pipeline has an old name from the world of data
warehouses: **ETL**, extract, transform, load. Spring AI has one built in.

A printing press works the same way, in stages: the text is set in pieces of type, arranged into pages, then printed;
a mistake at any stage shows on every copy.

:::photo{src="/lesson-images/spring-ai/printing-press.webp" alt="Two old wooden hand printing presses side by side in a museum room, with a wooden statue on the wall between them" credit="Riopelle" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Museum_Plantin-Moretus_Printing_Press.jpg"}
The two oldest printing presses in the world, about 400 years old, in the Plantin-Moretus Museum, Antwerp.
:::

:::mission
Build Atlas's ETL pipeline: read the cards as Markdown, split them into chunks of at most 100 tokens, and load the
chunks into the vector store.
:::
:::

:::step{type=concept title="Extract, transform, load"}
Spring AI's ETL pipeline has three kinds of parts, each a plain Java interface:

| Stage | Interface | Atlas uses |
|---|---|---|
| **Extract** | `DocumentReader`: a source becomes `Document`s | `MarkdownDocumentReader` for the `.md` cards |
| **Transform** | `DocumentTransformer`: documents become better documents | `TokenTextSplitter`, to cut them into chunks |
| **Load** | `DocumentWriter`: documents go somewhere | the `VectorStore` itself |

They fit together like functions: the official documentation writes a whole pipeline in one line,

```java
vectorStore.accept(tokenTextSplitter.apply(reader.get()));
```

Readers for plain text and JSON are built in. Every other source has a dependency of its own (group
`org.springframework.ai`), and this chapter's `pom.xml` has the first one:

| Source | Dependency | Reader |
|---|---|---|
| Markdown | `spring-ai-markdown-document-reader` | `MarkdownDocumentReader` |
| PDF | `spring-ai-pdf-document-reader` | `PagePdfDocumentReader`: one document for each page |
| Word, PowerPoint and many more | `spring-ai-tika-document-reader` | `TikaDocumentReader`: one document for the whole file |
| web pages | `spring-ai-jsoup-document-reader` | `JsoupDocumentReader` |

Whatever the source, a reader has the method `get()`, and it returns a list of `Document`s. So the rest of the pipeline never
learns where the text came from.

Transformers include splitters, and two enrichers that ask a model for keywords or a summary of each chunk.

:::diagram{name="ai-etl"}
This chapter's pipeline: the counts it prints, and the ticket question afterwards.
:::
:::

:::step{type=example title="Worked example: the Markdown reader" file="13-etl/src/main/java/com/atlas/ExhibitEtl.java" line="42"}
The Markdown reader understands the structure of a Markdown file: it starts a new document at each heading. You can also give it
**metadata** of your own, facts that every document should carry. This example reads a museum's house rules, and marks them as
English:

```java
MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
        .withAdditionalMetadata("language", "English")
        .build();
List<Document> rules = new MarkdownDocumentReader(houseRules, config).get();
```

1. `houseRules` is a `Resource`: Spring's word for a file that the program can read, in a folder or inside the packed app.
2. `withAdditionalMetadata` puts one key and one value on every document that this reader makes.
3. `get()` reads the file and returns the documents, in a list.

Structure is information. Chapter 12 stored the whole visitor-information card as one text. But the card has a heading for each of
its three topics, and the Markdown reader makes three documents out of it, each about one thing. We printed their metadata and the
start of their text:

```text
{category=header_2, title=Opening hours, file=visitor-information.md} | The museum is open from Tuesday to Sunday, 10:00 to 18:00.
{category=header_2, title=Tickets and prices, file=visitor-information.md} | A museum ticket costs 120 rupees for adults, and 60 rupees f
{category=header_2, title=Getting here, file=visitor-information.md} | The museum is on Ganeshkhind Road in Pune. The nearest metro
```

The reader adds `category` and `title` by itself: the heading moves out of the text into the metadata. The `file` comes from us, and
you are about to add it. These three documents are the first half of the repair for the ticket question.

**And if the card is a PDF?** Then only the reader changes. This part is for a project on your own computer, because the PDF reader is
not in the lab machine. Add its dependency (the Spring AI BOM in your pom knows the version), and put the file into
`src/main/resources`:

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-pdf-document-reader</artifactId>
</dependency>
```

```java
List<Document> pages = new PagePdfDocumentReader(new ClassPathResource("visitor-information.pdf")).get();
```

We made a PDF of two pages from the visitor card and read it like that:

```text
{page_number=1, file_name=visitor-information.pdf} | Visitor information Opening hours The museum is open from Tuesday
{page_number=2, file_name=visitor-information.pdf} | Tickets and prices A museum ticket costs 120 rupees for adults, a
```

The PDF reader knows pages, not headings. So each document has a page number, and Atlas can later say "page 2" when it names its
source.
:::

:::step{type=task task=read_cards title="Your turn: read the cards" file="13-etl/src/main/java/com/atlas/ExhibitEtl.java" line="43"}
In `13-etl`, the class `ExhibitEtl` runs at every start: it calls `read(...)`, then `splitAndLoad(...)`, then it prints a report. Finish
`read(...)` first:

- it reads every card with a `MarkdownDocumentReader`;
- every document carries the metadata key `file`, and its value is the file name of **its own** card (`card.getFilename()` gives it);
- it returns the documents of all twelve cards together, in one list.

The usual slips:

- One config made before the loop. It cannot know the file name of each card, so chapter 14 could not say where an answer came from.
- Returning inside the loop. Then you get the documents of the first card only.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/13-etl && mvn -q -o spring-boot:run
```

Look for the line that starts with `ETL:`. When `read(...)` is right, it says **12 cards** and **14 documents**: eleven cards give one
document each, and the visitor card gives three. (Do not trust the number of chunks yet. Nothing is split or stored so far; that is
your second task.)

Press **Check**.
:::

:::step{type=concept title="Chunks: the right size of a piece"}
Even one section can be too long, or mix too much. **Chunking** cuts documents into pieces of a chosen size. How big?

| Chunks that are... | Give... |
|---|---|
| too big (whole cards, whole pages) | vectors that average many topics; costly to send to the model |
| too small (single sentences) | pieces without enough context to be understood alone |
| about 100 to 500 tokens, along natural boundaries | focused vectors that still make sense on their own |

`TokenTextSplitter` cuts by **tokens** (the units from chapter 1), and tries to end each chunk at the end of a sentence. This example
splits the pages of a manual into chunks of at most 300 tokens:

```java
List<Document> pieces = TokenTextSplitter.builder()
        .withChunkSize(300)
        .build()
        .apply(manualPages);
```

The old list stays as it was: `apply` returns a **new** list with the chunks. Each chunk is a copy of a part of its document, and it
keeps the metadata, so every chunk still knows its file.

Without `withChunkSize`, the splitter takes 800 tokens. Atlas's cards are short, so a small size of 100 shows the effect clearly. Real
documents (manuals, policies, catalogues) usually use 300 to 800.
:::

:::step{type=predict title="Guess first"}
:::question
The splitter cuts a document from `planetarium.md` into three chunks. What metadata do the chunks have?
:::
- [x] The same `file` as the document they came from
- [ ] None at all: chunks are new documents, and they start empty
- [ ] Only the first of the three chunks still has the `file`
:::explain
Splitters copy the metadata to every chunk. That is why you add metadata before splitting: it then follows every piece,
all the way to the answer's list of sources.
:::
:::

:::step{type=task task=split_and_load title="Your turn: split and load" file="13-etl/src/main/java/com/atlas/ExhibitEtl.java" line="49"}
Finish `splitAndLoad(...)`:

- the documents are split with a `TokenTextSplitter`. Its chunk size is **100 tokens**: no chunk is longer than that;
- the chunks go into the vector store (`store`, as in chapter 12);
- the method returns the chunks, because the report counts them.

The usual slips are about mixing up the two lists:

- Adding `documents` to the store instead of the chunks. The report looks right, but the store holds the big documents.
- Returning `documents`. The store is right, but the report counts the wrong list.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/13-etl && mvn -q -o spring-boot:run
```

Wait for the line that starts with `ETL:`. It comes ten to fifteen seconds after `Started AtlasApplication`, because the chunks go
into the store one after the other. (If you ask sooner, nothing is broken. We tried it: the report said 0 three times, and the search
found only the bicycle generator, because the cards are loaded in alphabetical order.)

Then ask for the report, and ask the ticket question, in Terminal 2:

```bash run
curl -sS localhost:8080/etl; echo
curl -sS -G localhost:8080/search --data-urlencode "q=How much is a ticket for a child?" | jq -c ".[] | {file, score, text: .text[0:80]}"
```

Press **Check**.
:::

:::step{type=try title="The ticket question, again"}
With a document for each heading and chunks of 100 tokens, the app printed:

```text
ETL: 12 cards, 14 documents, 23 chunks in the vector store.
```

And these are the answers to the two commands:

```text
{"files":12,"documents":14,"chunks":23}
{"file":"visitor-information.md","score":0.4082884765010181,"text":"A museum ticket costs 120 rupees for adults, and 60 rupees for children aged 5 t"}
{"file":"planetarium.md","score":0.24143897662349456,"text":"35 minutes. Planetarium tickets are sold separately from museum tickets, and wee"}
{"file":"planetarium.md","score":0.13483867368512656,"text":"Gallery: Space Gallery (Gallery 1)The planetarium is a 15 metre dome with 120 re"}
```

(The three numbers of the report can stand in another order. And your scores will differ a little: over several starts we saw 0.403 to
0.409 for the ticket chunk. The splitter gives every chunk some metadata of its own, among it the random id of its document. A new start
makes new ids, and Spring AI embeds the metadata together with the text.)

The ticket chunk is now **first**, with 0.41. In chapter 12, the whole visitor card scored 0.219 for the same question, mixed in with
the opening hours and the directions.

The pendulum question still finds both of its chunks first:

```bash run
curl -sS -G localhost:8080/search --data-urlencode "q=Where is the pendulum?" | jq -c ".[] | {file, score, text: .text[0:80]}"
```

```text
{"file":"foucault-pendulum.md","score":0.5896042481293361,"text":"How fast the swing turns depends on where you are: at the North Pole it turns a "}
{"file":"foucault-pendulum.md","score":0.566622317869022,"text":"Gallery: Motion Gallery (Gallery 2)A brass ball of 25 kilograms hangs from a 15 "}
{"file":"whispering-dishes.md","score":0.27312268879674273,"text":"Gallery: Motion Gallery (Gallery 2)Two large curved dishes face each other from "}
```
:::

:::step{type=example title="Read your chunks: a sentence cut in two" file="13-etl/src/main/resources/exhibits/planetarium.md"}
Always read some of your chunks. Ours show two flaws that no error message will ever tell you about.

**A sentence was cut in two.** One planetarium chunk starts with "35 minutes." The card says "Each show lasts 35 minutes." The
splitter looks for the end of a sentence only after the first **350 characters** of a chunk. In this card the last full stop before
the limit of 100 tokens **is** character 350, just too early to count. So the splitter cut in the middle of the next sentence: "Each show
lasts" is the end of one chunk, and "35 minutes." is the start of the other.

Two settings of the builder repair that. We tried both, with the question "How long is a planetarium show?":

| Splitter | The chunk with the answer starts with | Score |
|---|---|---|
| `withChunkSize(100)`, as in your task | "35 minutes. Planetarium tickets are" | 0.535 |
| `withChunkSize(100)` and `withMinChunkSizeChars(100)`: look for a full stop earlier | "Each show lasts 35 minutes." | 0.590 |
| `withChunkSize(100)` and `withChunkOverlap(20)`: each chunk repeats the last 20 tokens of the one before | "Stars) and 16:00 (Black Holes), from" | 0.617 |

An **overlap** is common with long documents: a sentence at a border is then complete in at least one chunk. It costs a little more,
because the repeated text is stored and embedded twice.

**Two lines were glued together.** "Gallery: Space Gallery (Gallery 1)The planetarium": the reader joined the gallery line and the first
paragraph without a space. The search barely minds. But if you show chunks to people, check how your reader joins lines.
:::

:::step{type=concept title="A threshold from real scores"}
Look at the scores again. A question about a **price** scores lower (0.41) than one about a named exhibit (0.59). The chunks about
something else got at most 0.27. We also asked for a pizza recipe: the best chunk got 0.15. So a limit between 0.27 and 0.41 keeps the
right chunks and drops the others. In chapter 14 Atlas will use **0.35**.

No threshold is right for every question. We tried two more, and both found the right chunk first, but with a low score:

| Question | Best chunk | Score |
|---|---|---|
| When do you open? | the opening hours | 0.33 |
| Can I get in with a wheelchair? | getting here: "wheelchairs are free at the entrance" | 0.22 |

With a threshold of 0.35 Atlas will not see these two chunks. With a much lower one it would also get chunks about something else.
That is a real choice, and in chapter 16 you will measure how often it goes wrong.
:::

:::step{type=try title="Search in one card only" file="13-etl/src/main/java/com/atlas/EtlController.java" line="39"}
A girl stands in front of the skull of Rajasaurus, opens Atlas on her phone and asks: "How old is it?" She means the dinosaur.
Your search does not know that:

```bash run
curl -sS -G localhost:8080/search --data-urlencode "q=How old is it?" | jq -c ".[] | {file, score, text: .text[0:80]}"
```

```text
{"file":"camera-obscura.md","score":0.2289043175264296,"text":"The Arab scientist Ibn al-Haytham described it about a thousand years ago."}
{"file":"mangalyaan.md","score":0.22797536206112656,"text":"Built to last six months, it kept working for about eight years, sending back ph"}
{"file":"planetarium.md","score":0.2200025176010845,"text":"Gallery: Space Gallery (Gallery 1)The planetarium is a 15 metre dome with 120 re"}
```

Three cards, and none is the dinosaur's. No threshold can repair that, because the right chunk is not even in the list.

But the museum knows where she stands. Next to every exhibit hangs a code for the phone, and each code can carry the name of its
card. Every chunk carries that name too: it is the metadata `file` from your first task. So search only among the chunks of that
card. This is called a **metadata filter**:

```java
search.filterExpression(new FilterExpressionBuilder().eq("file", file).build());
```

The given `EtlController` uses it when the address has a `file`:

```bash run
curl -sS -G localhost:8080/search --data-urlencode "q=How old is it?" --data-urlencode "file=rajasaurus.md" | jq -c ".[] | {file, score, text: .text[0:290]}"
```

```text
{"file":"rajasaurus.md","score":0.2066229724291727,"text":"Gallery: Life Gallery (Gallery 3)A cast of the skull of Rajasaurus narmadensis, \"the royal lizard of the Narmada\". Its bones were found in the 1980s near Rahioli in Gujarat, and the species was named in 2003. It lived about 67 million years ago, at the very end of the age of dinosaurs.Rajasaur"}
{"file":"rajasaurus.md","score":0.16308373649865351,"text":"for display. Its relatives lived in Madagascar and South America, which were joined to India in a supercontinent long before."}
```

There it is: 67 million years. The store applies the filter first, and compares the question only with the chunks that are left. So a
low score like 0.21 does no harm here: nothing from another card can come in front of it. (With the threshold of 0.35 it would
still be dropped. A search in one card needs a lower one, or none.)

**Where you will need this:** the language of a page, the year of a price list, and above all **who may read a text**. If the documents
of several customers lie in one store, every single search needs such a filter.

**Never glue text from outside into a filter.** There is a short form, `filterExpression("file == 'rajasaurus.md'")`, and it is
fine as long as you write all of it yourself. We tried it with a value from the address: `"file == '" + file + "'"`. Then we
asked with `file=x' || file != 'x`, which turns the filter into "is x, or is not x". The search returned chunks of all the other cards. With
the `FilterExpressionBuilder` the same trick found nothing, because there a value stays a value.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why do the headings in the visitor card help the ticket question?
:::
- [ ] The embedding model gives words in a heading more weight
- [ ] The store searches the titles first, and the texts after that
- [x] The reader starts a new document at each heading
:::explain
So the ticket text gets a vector of its own. Each piece has one topic, and its vector points clearly in that topic's direction. Good
structure in the source makes good chunks.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You change the chunk size from 100 to 400 tokens. What must you do with the vector store?
:::
- [ ] Nothing: the store cuts the chunks again by itself at the next search
- [x] Build it again from the documents
- [ ] Search with a larger `topK`, because each chunk is now longer
:::explain
The stored chunks and their vectors were made with the old size. Changing any stage of the pipeline (reader, splitter, embedding
model) means running it again. In production, ETL jobs are
versioned and re-runnable for exactly this reason.
:::
:::

:::step{type=deep-dive title="Go deeper: ETL in production"}
**Run it as a job, not at start-up.** Real pipelines run on a schedule or when documents change, not every time the app
starts, and write to a database store. Each chunk gets a stable id, for example the file name and its position
(the splitter writes the position into the metadata, as `chunk_index`). Running the job again then updates chunks instead of
duplicating them.

**Enrichers.** `KeywordMetadataEnricher` and `SummaryMetadataEnricher` ask a chat model to add keywords or a summary to
each chunk's metadata, which improves search and filtering, at the cost of a model call per chunk.

**Office files.** `TikaDocumentReader` reads Word, PowerPoint and many other formats in the same way as the PDF reader, but it gives
you one document for the whole file, so the splitter has to make all the pieces. A scanned page is only a picture: it needs text
recognition (OCR) first, or a model that can see (chapter 15).

**Measure.** Keep a list of real questions with the chunk that should answer each, and check after every change that
the right chunk comes first. Chapter 16 turns this into automated tests.
:::

:::step{type=recap}
You can now:

- describe Spring AI's ETL pipeline: readers, transformers and writers;
- read Markdown with `MarkdownDocumentReader`, adding metadata to every document;
- split documents into token-sized chunks with `TokenTextSplitter`, keeping their metadata;
- load chunks into a vector store, and improve retrieval by improving the documents' structure;
- search only among the chunks that fit, with a metadata filter that nobody can trick.

Next, chapter 14: retrieval-augmented generation, so Atlas answers from these chunks, and says which cards it used.

:::photo{src="/lesson-images/spring-ai/springai-13-notes.webp" alt="Sketchnote, The ETL pipeline (extract, transform, load): Good answers need good pieces. Read the cards, cut them into small chunks about one thing, and load the chunks. The flow: 12 cards, Reader: 14 documents, Splitter: 23 chunks, Vector store. What we measured: the ticket question: 0.219 before, 0.407 after; headings made the reader split the card; every chunk keeps its file name; change a stage: build the store again." ai="true"}
One page of notes for this chapter. The scores change a little from run to run.
:::
:::

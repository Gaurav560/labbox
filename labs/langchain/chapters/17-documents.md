:::step{type=story title="A rule book that does not fit"}
Chapter 9 gave Navin the co-op's facts by pasting a card into the system message. The co-op has more than a card: a
rule book with pages on cold storage, crop loans, spraying, membership and selling. It will grow every season. Pasting
all of it into every question would be slow, expensive (chapter 9's bill again), and soon too long for the context
window.

The way out, used by almost every AI application that answers from documents, is **retrieval**: keep the documents
outside the model, find only the pieces that matter for each question, and send just those. This Part builds it in
four steps: load the documents and cut them into pieces (this chapter), embed and store the pieces (18), search them
from an agent (19), and measure how well the search works (20).

:::mission
Load the rule book's five files as LangChain `Document`s, then cut them into pieces of at most 300 characters that
remember where they came from.
:::
:::

:::step{type=concept title="A Document: text plus metadata" file="17-documents/loader.py" line="1-5"}
LangChain represents any text, from anywhere, as a `Document`. Here is one for a notice on the co-op's board:

```python
from langchain_core.documents import Document

notice = Document(page_content="The market is closed on Sunday.",
                  metadata={"source": "notice board", "date": "2026-12-04"})
print(notice.page_content)            # The market is closed on Sunday.
print(notice.metadata["source"])      # notice board
```

`page_content` is the text. `metadata` is a dictionary with anything you want to keep with it: the file, a page number,
a date, who may see it. The metadata travels with the text through splitting, embedding and search, so that an answer can
say **where** it came from.

A **loader** is anything that turns files (PDFs, web pages, databases) into Documents. For plain text files, a few lines of
Python are the clearest loader of all. They need four small tools from Python's `pathlib`:

| Code | Gives |
|---|---|
| `folder.glob("*.py")` | every file of the folder whose name ends in `.py`; `*` stands for any text |
| `sorted(...)` | the files in the order of their names; without it, the order depends on the computer |
| `path.name` | the name of the file alone, `main.py` |
| `path.read_text()` | the whole text of the file |

Try them on the Python files of this chapter. This line prints the name and the first line of each:

```bash run
cd /workspace/17-documents && python -c 'from pathlib import Path; [print(path.name, "|", path.read_text().splitlines()[0]) for path in sorted(Path(".").glob("*.py"))]'
```

```text
bus_times.py | """A bus timetable, cut into pieces in two ways. Run with  python bus_times.py"""
loader.py | """The co-op's rule book as LangChain Documents, cut into pieces small enough to search."""
main.py | """Chapter 17: run with  python main.py"""
```
:::

:::step{type=task task=load_rules title="Your turn: load the rule book" file="17-documents/loader.py" line="8-11"}
The folder `rules` holds the co-op's rule book, one text file for each topic. `load_rules(folder)` returns an empty list.
Make it return the rule book as Documents:

- one Document for each `.txt` file of the folder, in the order of the file names; other files are left out;
- the text of the Document is the whole text of the file;
- its metadata has one entry, `source`, with the name of the file.

| Call | Must give |
|---|---|
| `load_rules(Path("rules"))` | 5 Documents, the first with the metadata `{"source": "loans.txt"}` |

`folder` is a `Path` already, so you can use it as it is.

The usual slip: the whole path as the source. Then an answer says `rules/storage.txt` or even
`/workspace/17-documents/rules/storage.txt`. A member should read `storage.txt`, not where your files are.

See it work before you press Check:

```bash run
cd /workspace/17-documents && python -c 'from pathlib import Path; from loader import load_rules; [print(doc.metadata, len(doc.page_content), "characters") for doc in load_rules(Path("rules"))]'
```

```text
{'source': 'loans.txt'} 488 characters
{'source': 'market.txt'} 436 characters
{'source': 'membership.txt'} 407 characters
{'source': 'spraying.txt'} 490 characters
{'source': 'storage.txt'} 565 characters
```

If it prints nothing, your list is still empty.

Press **Check**.
:::

:::step{type=history title="Why pieces of about a hundred words"}
:::before{title="Whole documents"}
Early search engines matched whole documents. For a question whose answer is one sentence in a long page, the page
might be found, but the sentence was still buried in it.
:::

Research on **passage retrieval** in the 1990s found that searching smaller passages often works better than whole
documents. In **2020** Facebook's **Dense Passage Retrieval** (Vladimir Karpukhin and colleagues) split Wikipedia into
about 21 million passages of 100 words each, embedded every passage, and found a passage containing the answer far more often than a strong keyword search
(BM25): 9 to 19 percentage points more often among the top 20 results, depending on the dataset.
Retrieval-augmented generation (chapter 19) was built on top of it. Splitting documents into **chunks** has been the
first step of retrieval ever since.

:::solved
**Small pieces, each about one thing.** A chunk's embedding stands for one idea, so the right one can be found and sent
alone, saving tokens.
:::

:::timeline
- **1990s** Passage retrieval in search research.
- **2020** Dense Passage Retrieval: 21 million 100-word passages.
- **2020** RAG builds on it.
:::
:::

:::step{type=concept title="Splitting text: the recursive splitter" file="17-documents/bus_times.py" line="10-14"}
`RecursiveCharacterTextSplitter` cuts text into chunks of at most `chunk_size` characters. It tries four places to cut, one
after the other, so that text stays together as long as possible:

| It first tries | Then | Then | Last |
|---|---|---|---|
| `"\n\n"` (paragraphs) | `"\n"` (lines) | `" "` (words) | single characters |

`bus_times.py` is finished. It cuts a small bus timetable into pieces of at most 60 characters, twice, with two settings:

```bash run
cd /workspace/17-documents && python bus_times.py
```

```text
at most 60 characters, overlap 0:
    0  'Buses to the Lasalgaon market'
   31  'On working days the bus leaves at 6:10, at 9:40 and at'
   86  '14:20. The ride takes 35 minutes.'
  120  'On market days there is one more bus at 4:50. It is often'
  178  'full, so come early.'
at most 60 characters, overlap 20:
    0  'Buses to the Lasalgaon market'
   31  'On working days the bus leaves at 6:10, at 9:40 and at'
   71  'at 9:40 and at 14:20. The ride takes 35 minutes.'
  120  'On market days there is one more bus at 4:50. It is often'
  160  '4:50. It is often full, so come early.'
```

The number in front of each piece is the place in the text where it starts. The heading became a piece of its own, because
it is a paragraph of its own. The long sentence with the times did not fit into 60 characters, so it was cut between two
words: "at 9:40 and at" ends one piece, and "14:20" begins the next.

The second run repeats up to 20 characters at such a cut. That is the **overlap**: "at 9:40 and at" stands in both pieces, so
the second one makes sense again. The lines that do the work:

```python
splitter = RecursiveCharacterTextSplitter(chunk_size=60, chunk_overlap=20, add_start_index=True)
pieces = splitter.split_documents([timetable])     # a list of Documents goes in, a longer list comes out
```

- `chunk_size` is the longest a piece may be, and `chunk_overlap` the most that two neighbours may share.
- `add_start_index=True` writes the start of each piece into its metadata, under the name `start_index`.
- `split_documents` keeps the metadata of each Document, so every piece still knows its `source`.
:::

:::step{type=task task=split_rules title="Your turn: split the rules" file="17-documents/loader.py" line="14-17"}
`split(docs, size, overlap)` gives the documents back as they came. Make it cut them into chunks:

- no chunk is longer than `size` characters, and neighbours share at most `overlap`;
- every chunk still knows its `source`, and where in the file it starts;
- a call without the two numbers uses 300 and 30, which already stand in the `def` line.

| Call | Must give |
|---|---|
| `split(docs)` for the rule book | 12 chunks of at most 300 characters |
| `split(docs, size=60, overlap=0)` | many more, and shorter, chunks |

Two usual slips. Writing 300 and 30 into the splitter, so that the second call still gives 12 chunks. And calling
`split_text`, which gives plain texts: they have lost their source.

See it work before you press Check. `main.py` loads the rule book, splits it, and shows the chunks of `storage.txt`:

```bash run
cd /workspace/17-documents && python main.py
```

Press **Check**.
:::

:::step{type=try title="Five documents, twelve pieces, and a rule cut in half"}
The splitter has no randomness and asks no model, so you get exactly this:

```text
$ python main.py
5 documents: loans.txt (488 chars), market.txt (436 chars), membership.txt (407 chars), spraying.txt (490 chars), storage.txt (565 chars)
12 chunks

[storage.txt @0] 'Cold storage'

[storage.txt @14] "The co-op's cold store at Pimpalgaon keeps onions, tomatoes and grapes. The charge is Rs 2 per crate per day, paid\nwhen the crates are taken out. Bookings of up to 50 crates are confirmed at the counter. Bookings of more than 50"

[storage.txt @243] "crates need the manager's approval, which usually takes one working day."

[storage.txt @317] "Crates must be clean and labelled with the member's number. Onions are stored at 2 degrees, tomatoes at 10 degrees and\ngrapes at 0 degrees, each in its own chamber. Crates left more than 120 days are moved to the overflow store and\ncharged double."
```

Look closely at `storage.txt`, because the splitter did two things a person never would:

1. The heading **"Cold storage"** became a chunk on its own: two words with no rule in them.
2. The most important rule was **cut in half**. "Bookings of more than 50" ends one chunk, and "crates need the manager's
   approval, which usually takes one working day" begins the next. The lines of the rule files are at most about 120
   characters long, as in many real documents, and the splitter prefers to cut at the end of a line, even in the middle of
   a sentence.

The overlap did not help here. It repeats whole parts only, and a line of 100 characters does not fit into an overlap of 30.

Neither chunk alone says what happens to a booking of 80 crates. Keep these two problems in mind: chapter 19 shows
what they do to a real answer, and chapter 20 measures and repairs them.
:::

:::step{type=predict title="Guess first"}
:::question
You raise `chunk_size` from 300 to 2,000 characters. What happens to the rule book?
:::
- [ ] Nothing: the splitter cuts at every empty line, whatever the size
- [x] Each file becomes one chunk, and no rule is cut any more
- [ ] All five files become one large chunk
:::explain
We tried it: 5 chunks. But now every search brings a whole file, which costs more tokens with each question, and one vector
has to stand for many topics. The size of a chunk is a trade-off that you measure (chapter 20).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does every chunk keep the `source` in its metadata?
:::
- [ ] The splitter needs it to know where one file ends and the next one begins
- [ ] The model must know the name of the file before it can read the text
- [x] So that an answer can name the file it comes from, and a person can look it up
:::explain
After splitting and searching, a chunk stands alone. Its metadata is all that still says where it belongs. A search can also
be limited to one file with it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `chunk_overlap` do?
:::
- [x] It repeats a little text where two neighbouring chunks meet
- [ ] It says by how many characters a chunk may be longer than `chunk_size`
- [ ] It joins very short chunks with the next one, so that no heading stands alone
:::explain
In the bus timetable, "at 9:40 and at" stood in both pieces. In the rule book it did not save the cut rule, because the cut
fell between two long lines.
:::
:::

:::step{type=deep-dive title="Go deeper: loading real documents"}
**PDFs and more.** Loaders for PDFs, Word files, web pages and databases come in packages of their own. The page "Document
loader integrations" of the LangChain documentation lists them. A PDF loader usually gives one Document per page, with the
page number in the metadata.

**An old package.** In many tutorials you will meet `langchain-community`, one package with hundreds of loaders. It is no
longer maintained: its last version, 0.4.2, is from May 2026. For new work, take the separate package of the thing you want
to load.

**Clean before you split.** Joining lines that were broken by force, removing headers and footers, and keeping headings with
their paragraphs often matter more than the splitter's settings.

**Splitting by structure.** Markdown and HTML splitters cut at headings, and code splitters at functions, so each chunk is a
meaningful unit.
:::

:::step{type=recap}
You can now:

- represent text as `Document`s with metadata;
- write a simple loader in Python, with `glob`, `sorted` and `read_text`;
- split documents with `RecursiveCharacterTextSplitter`, with overlap and start positions;
- read chunks critically, after seeing a heading alone and a rule cut in half.

Next, chapter 18: embedding the chunks and searching them by meaning.

:::photo{src="/lesson-images/langchain/lc-17-notes.webp" alt="Handwritten notes about documents and chunks: A Document is text plus metadata, like its source file. Retrieval sends only the pieces a question needs. The recursive splitter cuts at paragraphs, then lines, then words. Overlap repeats a little text across each border. In our rule book, a heading became a chunk of its own. A key rule was cut in half at a line break." ai="true"}
One page of notes for this chapter.
:::
:::

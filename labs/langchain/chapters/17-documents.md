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

A **loader** is anything that turns files (PDFs, web pages, databases) into Documents. PDFs and web pages come later in this
chapter. For plain text files, a few lines of Python are the clearest loader of all. They need four small tools from Python's
`pathlib`:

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
pdf_pages.py | """What is inside a PDF, and how its pages become Documents. Run with  python pdf_pages.py"""
web_pages.py | """The pages of a website as Documents. Run with  python web_pages.py"""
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

- `chunk_size` is the longest a piece may be, and `chunk_overlap` the most that two neighbours may share. Both count characters,
  not the tokens of chapter 2. (In our rule book a token is about 4 characters, so a piece of 300 characters has about 75 tokens.)
- `add_start_index=True` writes the start of each piece into its metadata, under the name `start_index`.
- `split_documents` keeps the metadata of each Document, so every piece still knows its `source`.
:::

:::step{type=task task=split_rules title="Your turn: split the rules" file="17-documents/loader.py" line="14-17"}
`split(docs, size, overlap)` gives the documents back as they came. Make it cut them into chunks. Use the splitter of
`bus_times.py` with its four usual places to cut, so that this is true:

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

:::step{type=example title="A PDF is a page, not a text" file="17-documents/pdf_pages.py" line="26-30"}
The rule book came as text files. Much of what a co-op gets does not. A buyer of grapes sends his quality sheet as a PDF,
`grape_quality.pdf`: two pages, with a small table of classes and prices. How do they become Documents?

A PDF is made to look the same on every screen and from every printer. So it does not hold paragraphs and tables. It holds
commands for drawing. `pdf_pages.py` is finished. It unpacks these commands and shows what one can make of them:

```bash run
cd /workspace/17-documents && python pdf_pages.py
```

```text
--- grape_quality.pdf has 2 pages. Page 1 begins with these commands
/F1 9 Tf 1 0 0 1 72 800 Tm (Quality sheet for grapes, season 2027) Tj
/F1 18 Tf 1 0 0 1 72 745 Tm (Grapes for export) Tj
/F1 11 Tf 1 0 0 1 72 712 Tm (We buy grapes in three classes. A crate gets the class of its) Tj

--- page 1 in the order of the file, cut into chunks: the last chunk
15 Brix
Price
Rs 92 per kg
Rs 71 per kg
Rs 46 per kg
Page 1 of 2

--- one Document for each page, in the order in which a person reads
{'source': 'grape_quality.pdf', 'page': 1}
Grapes for export
We buy grapes in three classes. A crate gets the class of its
weakest bunch. The money comes within 10 days after the delivery.
Class  Berries, at least  Sugar, at least  Price
A  18 mm  17 Brix  Rs 92 per kg
B  16 mm  16 Brix  Rs 71 per kg
C  14 mm  15 Brix  Rs 46 per kg

{'source': 'grape_quality.pdf', 'page': 2}
Packing
Each box holds 5 kg. Lay the bunches in one layer, with the stem up.
Cool the grapes to 4 degrees within 6 hours after the harvest.
Boxes with wet grapes are sent back.
```

**The commands.** `/F1 18 Tf` takes the letters in size 18. `1 0 0 1 72 745 Tm (Grapes for export) Tj` goes to the place 72 from
the left and 745 from the bottom, and paints the words. Nothing says "this is a heading" or "this is a table".

**The last chunk** shows where that leads. The program that made this file drew the table column by column: first the classes,
then the sizes, then the sugar, and the prices at last. If you take the texts in this order and cut them as you have just
learned, one chunk holds three prices and not a single class. Whoever finds it cannot say what class B brings.

**The Documents** are sorted by place instead: from the top to the bottom, and in one line from the left to the right. Now `B` and
`Rs 71 per kg` stand together again. The header and the page number, which every page repeats, are gone. And each page is a
Document of its own, with its number in the metadata. So an answer can say "quality sheet, page 1".

Our reader can only do files as simple as this one. **On your own computer** the package `pypdf` does the work (`pip install
pypdf`):

```python
from pypdf import PdfReader

docs = []
for number, page in enumerate(PdfReader("grape_quality.pdf").pages, start=1):
    text = page.extract_text(extraction_mode="layout")
    docs.append(Document(page_content=text, metadata={"source": "grape_quality.pdf", "page": number}))
```

We ran it on the same file. With `extraction_mode="layout"` the table came row by row. Without it, the texts came in the order of
the file, and the prices stood apart from their classes again. So whatever you use: **print the text of a few pages, and read it,
before you build on it.** If a page gives no text at all, it is a picture, from a scanner for example. Then show it to the model
as an image (chapter 14), or let a program for text recognition (OCR) read it first.
:::

:::step{type=example title="A page from the web" file="17-documents/web_pages.py" line="47-58"}
The office writes its news on the co-op's website and not into the rule book. The folder `web` holds this website, four small
pages. `web_pages.py` is finished. It starts a small web server on your own machine, because the lab has no way to the internet.
Then it reads the pages with `httpx`, as it would read any website:

```bash run
cd /workspace/17-documents && python web_pages.py
```

The number behind `127.0.0.1` is a different one in each run:

```text
--- all the text of harvest.html
The cold store in the grape harvest
Home Grape harvest Rates today Office
This website uses cookies. Accept all Settings
The cold store in the grape harvest
From 1 February to 31 March 2027 the cold store is open every day from 5:00 to 22:00.
A lorry has 20 minutes at the gate. Book your time at the office, one day before.
Grapes that are warmer than 15 degrees wait in the cooling room first. That costs Rs 1 per crate.
48,213 visitors since 2019

--- only the text inside <main>
The cold store in the grape harvest
From 1 February to 31 March 2027 the cold store is open every day from 5:00 to 22:00.
A lorry has 20 minutes at the gate. Book your time at the office, one day before.
Grapes that are warmer than 15 degrees wait in the cooling room first. That costs Rs 1 per crate.

--- the whole website
http://127.0.0.1:42903/ 100 characters
http://127.0.0.1:42903/harvest.html 301 characters
http://127.0.0.1:42903/rates.html 0 characters
http://127.0.0.1:42903/office.html 88 characters

--- rates.json
{"onion": 1850, "tomato": 1200, "grapes": 4600}
```

**Too much text.** The menu, the note about cookies and the number of visitors stand on every page. As chunks they would be
stored and found again and again. Most websites mark the place of the real content, with `<main>` or `<article>`. Open a page in
your browser, choose "View page source", and look for it.

**The whole website.** `read_site` starts with the first page and follows the links. This is called **crawling**:

```python
    docs, waiting, seen = [], [start], set()
    while waiting:
        address = waiting.pop(0)
        if address in seen or not address.startswith(start):
            continue
        seen.add(address)
        page = read_page(address)
        docs.append(Document(page_content=tidy(page.main), metadata={"source": address}))
        waiting += [urldefrag(urljoin(address, link)).url for link in page.links]
    return docs
```

`waiting` holds the addresses that are still to be read, and `seen` those that are done. Without `seen` the program would run in
circles, because every page links back to the first one. `startswith(start)` keeps it on this website: the first page also links
to Open-Meteo, and nobody followed that link. (`urljoin` turns a short link like `/office.html` into a full address, and `urldefrag`
cuts off a place inside the page, like `#prices`.)

**The empty page.** `rates.html` gave 0 characters. In a browser you would see today's rates there. A small program in the page
fetches them after the page has opened, and `httpx` fetches a page but does not run the programs in it. So look for Documents that
are empty or very short. Here the way out is even better than the page. The program gets its numbers from `/rates.json`, and so
can you: the data alone, without anything around it.

Before you read a website that is not yours, find out whether you may. Its file `/robots.txt` says which parts programs should
leave alone, and its terms say the rest. Fetch one page after the other, not a hundred at once. And keep in mind that a stranger
wrote the text. Chapter 24 shows what such a text can try with your agent.

**On your own computer**, the library Beautiful Soup reads HTML with less code (`pip install beautifulsoup4`):

```python
from bs4 import BeautifulSoup

soup = BeautifulSoup(httpx.get(address, timeout=10).text, "html.parser")
text = soup.main.get_text(" ", strip=True)
links = [a["href"] for a in soup.find_all("a", href=True)]
```

From here on nothing is special about these Documents. They are split, embedded and searched like the rule book, wherever they
came from.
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
**Finished loaders.** For Word files, databases, chat exports and many other sources somebody has written a loader already. The
page "Document loader integrations" of the LangChain documentation lists them, each in a package of its own.

**An old package.** In many tutorials you will meet `langchain-community`, one package with hundreds of loaders, `PyPDFLoader`
among them. It is no longer maintained: its last version, 0.4.2, is from May 2026, and LangChain's own page says that its PDF
loaders should no longer be used. For new work, take the separate package of the thing you want to load, or a few lines of your
own around `pypdf`.

**Clean before you split.** You have seen it with the header of the PDF and the menu of the website. Joining lines that were broken
by force, and keeping headings with their paragraphs, often matters more than the splitter's settings.

**Splitting by structure.** Markdown and HTML splitters cut at headings, and code splitters at functions, so each chunk is a
meaningful unit.

**Counting tokens.** A model counts tokens, for its limits and for the bill.
`RecursiveCharacterTextSplitter.from_tiktoken_encoder("cl100k_base", chunk_size=60, chunk_overlap=0)` makes a splitter that counts
them too, with the vocabulary of our embedding model. We tried it on the rule book: 19 pieces, the longest with 58 tokens.
:::

:::step{type=recap}
You can now:

- represent text as `Document`s with metadata;
- write a simple loader in Python, with `glob`, `sorted` and `read_text`;
- make Documents of a PDF and of a website, and say why their text has to be looked at first;
- split documents with `RecursiveCharacterTextSplitter`, with overlap and start positions;
- read chunks critically, after seeing a heading alone and a rule cut in half.

Next, chapter 18: embedding the chunks and searching them by meaning.

:::photo{src="/lesson-images/langchain/lc-17-notes.webp" alt="Handwritten notes about documents and chunks: A Document is text plus metadata, like its source file. Retrieval sends only the pieces a question needs. The recursive splitter cuts at paragraphs, then lines, then words. Overlap repeats a little text across each border. In our rule book, a heading became a chunk of its own. A key rule was cut in half at a line break." ai="true"}
One page of notes for this chapter.
:::
:::

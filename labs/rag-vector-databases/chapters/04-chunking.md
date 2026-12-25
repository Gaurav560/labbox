:::step{type=story title="How big is a piece?"}
So far Fieldbook embedded whole sections: one vector for each of the manual's 31 numbered parts. That worked because
somebody wrote the manual in short, tidy sections of 52 to 95 words each. Real documents are rarely like that: a 40-page
research report, a 300-page procedures book, a scanned letter with no headings at all.

You cannot embed a whole book as one vector, for two reasons:

1. **The model reads only so much.** An embedding model has a limit on how much text it reads; bge-small, this course's
   model, reads at most 512 **tokens** (the pieces a model cuts text into, about three quarters of an English word
   each), so about 380 words. Everything after that is cut off and never seen.
2. **One vector cannot stand for many topics.** A vector describes what a text is about. A text about a hundred things
   gets one vector that is a little about everything and clearly about nothing.

So documents are cut into pieces, called **chunks**, and each chunk gets its own vector. How you cut decides what search
can find:

- **Too small**, and a chunk loses the context that makes it mean anything ("Change them every 21 days": change what?).
- **Too big**, and its vector becomes a blurry average of several topics, and the model has to read pages to find one
  sentence.

This chapter writes two common cutters, and then it **measures** six ways of cutting the manual with 22 test questions.

:::mission
Write a word-window chunker with overlap and a section chunker that follows the document's headings, then compare six
ways of cutting the manual by how often search finds the right section and how much the model would have to read.
:::
:::

:::step{type=concept title="Windows of words, with overlap" file="04-chunking/fieldbook.py" line="112-116"}
The simplest cutter ignores the document's structure entirely. It takes the first `size` words, then the next `size`
words, and so on, like sliding a window along the text. Each position of the window is one chunk.

Its weakness: a window ends wherever the word count says, often in the middle of a sentence. A sentence cut in half lands
in two chunks and makes full sense in neither.

The usual fix is **overlap**: each window starts a little **before** the previous one ended, so the last few words of
one chunk are repeated at the start of the next. A sentence that crosses a border then appears whole in at least one of
the two chunks, as long as the sentence is no longer than the overlap. The cost is a few extra chunks and some repeated
words.

Here is the rule with small numbers, so you can follow every step. Ten words, windows of 4 words (`size=4`), each
repeating 2 words of the one before (`overlap=2`). Each new window starts `size - overlap = 2` words after the last one:

:::trace{title="word_chunks over ten words, size 4, overlap 2"}
| window | starts at word | words | note |
|---|---|---|---|
| 1 | 0 | 1 2 3 4 | |
| 2 | 2 | 3 4 5 6 | starts size - overlap = 2 words later; repeats 3 and 4 |
| 3 | 4 | 5 6 7 8 | |
| 4 | 6 | 7 8 9 10 | reaches the last word: stop here |
:::

The stopping rule matters. Without it, the loop would go on to make a window starting at word 8, "9 10", which only
repeats the end of window 4 and adds nothing.

In Python you can walk through a list in steps. Here is a week, cut into groups of three days:

```python
>>> days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
>>> for first in range(0, len(days), 3):
...     print(first, days[first:first + 3])
...
0 ['Mon', 'Tue', 'Wed']
3 ['Thu', 'Fri', 'Sat']
6 ['Sun']
```

`range(0, len(days), 3)` gives the numbers 0, 3 and 6: the third number is the step. `days[first:first + 3]` takes three
items from there on, or fewer when the list ends before. To cut a text into words, `text.split()` gives you the list, and
`" ".join(some_words)` turns a list of words back into a text.

A loop does not have to go on to the end. `break` leaves it at once:

```python
>>> for day in days:
...     print(day)
...     if day == "Tue":
...         break
...
Mon
Tue
```
:::

:::step{type=task task=word_chunks title="Your turn: windows of words" file="04-chunking/fieldbook.py" line="112-116"}
**The goal:** `word_chunks(text, size=120, overlap=20)` cuts a text into windows and returns them as a list of texts. Each
window has `size` words (the last one may be shorter) and repeats the last `overlap` words of the window before. The
window that reaches the last word is the last window.

| Call | Gives |
|---|---|
| `word_chunks("a b c d e f g", size=3, overlap=1)` | `["a b c", "c d e", "e f g"]` |
| `word_chunks("1 2 3 4 5 6 7 8 9 10", size=4, overlap=2)` | the four windows of the trace, and no fifth one |
| `word_chunks("1 2 3 4 5 6 7 8 9 10", size=4, overlap=0)` | `["1 2 3 4", "5 6 7 8", "9 10"]` |
| `word_chunks("a b c d", size=10, overlap=2)` | `["a b c d"]`: a short text is one window |

Think about two things before you write: how many words after a window does the next one start, and how do you know that a
window has reached the end? The end is easy to get wrong. A loop that goes on too long returns one window too many, and that
window only repeats words you already have.

Write it in `04-chunking/fieldbook.py`. Then try the first two rows of the table:

```bash run
cd /workspace/04-chunking
python - <<'EOF'
from fieldbook import word_chunks
print(word_chunks("a b c d e f g", size=3, overlap=1))
print(word_chunks("1 2 3 4 5 6 7 8 9 10", size=4, overlap=2))
EOF
```

```text
['a b c', 'c d e', 'e f g']
['1 2 3 4', '3 4 5 6', '5 6 7 8', '7 8 9 10']
```

When both lines are right, press **Check**. It tries the last two rows, too, and a text with a line break in it.
:::

:::step{type=concept title="Cutting along the document's own lines" file="04-chunking/fieldbook.py" line="119-125"}
The manual already has structure. It is a **Markdown** file (plain text where a line starting with `##` is a heading),
and every section starts with a heading line like `## FM-4.2 Meeting a tiger`. Cutting at those lines gives chunks that
are each about **one thing**, and every chunk keeps its section number and title, which a word window loses:

```text
# Vanrai Hills Wildlife Sanctuary: Field Manual        <- the document's title: not a section
...
## FM-4.2 Meeting a tiger                               <- heading: id "FM-4.2", title "Meeting a tiger"
If you meet a tiger, stand still, keep facing it       <- the section's text, over several lines
and do not run: running can trigger a chase. ...
```

Two string methods do most of the work. Let us use them on another text with the same kind of structure, a radio log in
which every entry starts with `== `:

```python
>>> log = "Radio log, night shift\n\n== 22:10 River Gate\nTwo   trucks\nwaiting.\n\n== 23:40 Kolhi Gate\nAll quiet."
>>> pieces = log.split("\n== ")
>>> pieces
['Radio log, night shift\n', '22:10 River Gate\nTwo   trucks\nwaiting.\n', '23:40 Kolhi Gate\nAll quiet.']
>>> pieces[1].partition("\n")
('22:10 River Gate', '\n', 'Two   trucks\nwaiting.\n')
>>> "22:10 River Gate".partition(" ")
('22:10', ' ', 'River Gate')
>>> " ".join("Two   trucks\nwaiting.\n".split())
'Two trucks waiting.'
```

- `split("\n== ")` cuts at every line that starts with `== `, and takes the marks themselves away. The first piece is what
  stands before the first entry: here the title of the log.
- `partition` splits at the **first** place it finds and gives three parts: what comes before, the separator itself, and
  what comes after. So one `partition` takes the first line from the rest, and another one takes the first word of that
  line from its other words. When you do not need the separator, call it `_`: `first, _, rest = ...`.
- `split()` without an argument splits at any run of spaces and line breaks. Joining the words with single spaces puts the
  text back together on one line.

Many real chunkers combine both ideas: follow headings and paragraphs first, and fall back to word windows only when a
part is too long.
:::

:::step{type=task task=section_chunks title="Your turn: one chunk per section" file="04-chunking/fieldbook.py" line="119-125"}
**The goal:** `section_chunks(markdown)` gets the whole text of a document like the manual and returns one dict per
section, in the document's order:

```python
{"id": "FM-4.2", "title": "Meeting a tiger", "text": "If you meet a tiger, stand still, keep facing it ..."}
```

- The id is the first word of the heading line, the title is the rest of it.
- The text is everything below the heading, on one line: no line breaks, no double spaces.
- What stands before the first section is the document's title and introduction. It is not a section, so it is not in the
  list.

For the manual that makes 31 chunks. The first is FM-1.1, and `section_chunks(manual)[10]` is FM-4.2.

This function also runs `load_sections`, further up in the same file: from now on there is one place that knows how the
manual is cut.

Write it in `04-chunking/fieldbook.py`. Then cut the real manual and look at one chunk:

```bash run
cd /workspace/04-chunking
python - <<'EOF'
from pathlib import Path
from fieldbook import section_chunks
chunks = section_chunks(Path("data/manual.md").read_text())
print(len(chunks), "chunks")
print(chunks[10]["id"], "|", chunks[10]["title"])
print(chunks[10]["text"])
EOF
```

```text
31 chunks
FM-4.2 | Meeting a tiger
If you meet a tiger, stand still, keep facing it and do not run: running can trigger a chase. Do not crouch or turn your back. Back away slowly while the tiger watches you, and leave it a clear path to move away. Tigers in Vanrai are shy and usually leave within a minute. Report the sighting to Vanrai Base with the beat and grid reference.
```

When yours is the same, press **Check**. Then compare six ways of cutting:

```bash run
cd /workspace/04-chunking && python compare_chunks.py
```
:::

:::step{type=try title="Six ways to cut the manual, measured" file="04-chunking/compare_chunks.py" line="13-51"}
`compare_chunks.py` tests six ways of cutting the manual. It uses the 22 test questions in `data/questions.json` whose
answers are in the manual; each question lists the section that answers it. For each way of cutting, the script embeds
the chunks, runs every question through `top_k`, and counts three things:

| Column | Means |
|---|---|
| hit@1 | how often the **best** chunk contains the right section |
| hit@3 | how often one of the **three** best chunks does |
| words read | how many words the three best chunks hold on average: what the model would have to read |

A word window can cross a section border, so a window gets credit for **every** section it touches. That is fair to
the big windows: they are not punished just for crossing borders.

```text
22 questions, 31 sections, 2008 words

 hit@1  hit@3 words read  chunks  way of cutting
   73%    91%         45     134  windows of 15 words
   77%   100%        180      40  windows of 60 words, 10 overlapping
   77%    95%        877       8  windows of 300 words, 50 overlapping
   91%   100%        112      68  windows of 40 words inside each section
   86%   100%        194      31  one chunk per section
   91%   100%        204      31  one chunk per section, title first
```

The picture shows what the main methods do to three real sections, FM-4.1 to FM-4.3, drawn to scale, with each
method's hit@1 from the table:

:::diagram{name="rag-chunks"}
The same three sections cut four ways (the window rules applied to these three, to scale). Only one chunk per section
keeps every chunk about one thing.
:::

Before you read a winner out of this table, look at how small the numbers behind it are. 73% is 16 questions of 22, and
91% is 20 of 22. The worst row and the best row are **four questions** apart, and one question more or less moves a row by
4.5 points. Now try more windows over the whole manual. The script takes pairs of size and overlap:

```bash run
cd /workspace/04-chunking && python compare_chunks.py 40 10 90 15 120 20 150 25 200 35
```

```text
...
   86%   100%        120      67  windows of 40 words, 10 overlapping
   86%   100%        267      27  windows of 90 words, 15 overlapping
   77%   100%        357      20  windows of 120 words, 20 overlapping
   77%   100%        445      16  windows of 150 words, 25 overlapping
   91%   100%        598      12  windows of 200 words, 35 overlapping
```

(Shortened with "...": the first six rows are the same.) 86, 86, 77, 77, 91: hit@1 goes down and up again as the windows
grow. There is no pattern in it. Which question fails depends on where a border happens to fall. **22 questions
cannot tell you which size is best.**

So what do the numbers say?

1. **The cost is certain.** The words read are not a matter of luck. With windows of 300 words the model reads 877 words
   per question, 19 times as many as with windows of 15 words and 4 times as many as with whole sections. You pay for
   every one of them, on every question.
2. **Very small pieces are a risk.** 15 words often do not say what they are about ("Change them every 21 days": change
   what?). In this table only they and the 300 word windows miss a right section even among the best three.
3. **Following the sections costs nothing here.** Whole sections with their title found as much as any other way, with
   short texts to read. And they bring something no window has: every chunk is about one thing and has a number that an
   answer can name.

From now on, Fieldbook uses one chunk per section with its title first (the `chunk_text` function in `fieldbook.py`),
plus one chunk per patrol report.

And for long documents without sections? There is no size that is right for everybody. A study from 2025 compared chunk
sizes on several collections of questions: small chunks of 64 to 128 tokens were best where the answers were short facts,
and chunks of 512 to 1,024 tokens where an answer needed more of the surrounding text. Start with one size, collect
questions of your own, more than 22 of them, and measure.
:::

:::step{type=history title="Chunks, from memory research to RAG"}
:::before{title="Whole documents"}
Early search engines ranked whole documents. A 200-page report that mentioned your topic once, on page 143, competed with
a one-page note about nothing else, and the reader still had to find page 143.
:::

The word **chunk** comes from psychology: in **1956** George A. Miller's famous paper on "the magical number seven"
described how people remember more by grouping information into meaningful chunks. Information retrieval took up the idea
in the **1990s** as **passage retrieval**: researchers such as James Callan (**1994**) showed that ranking documents by
their best passage beats ranking them as a whole. With RAG the passage became the unit of everything: what gets embedded,
what gets found, and what the model reads. Libraries made fixed-size windows with overlap the default (LangChain's text
splitters, **2022**), and the default is often where people stop, which is why measuring matters.

:::solved
**The right unit for search.** A chunk about one thing gets a clear vector, is found for the right questions, and gives
the model just what it needs to read.
:::

:::timeline
- **1956** Miller: people remember in chunks.
- **1994** Passage retrieval beats whole documents.
- **2022** Fixed-size chunks with overlap become the library default.
:::
:::

:::step{type=predict title="Guess first"}
:::question
A 300-word window contains the answer to a question. Why might search still not rank it first?
:::
- [x] Its one vector stands for several topics
- [ ] Its text is longer than the model's limit, so the end was cut off
- [ ] A search puts short chunks before long ones when both contain the answer
:::explain
One vector per chunk means one summary of the chunk's meaning. A chunk about one thing has a sharp vector; a chunk about
four sections has a blurry one, a little like many questions and very like none. (Nothing was cut off here: the 300-word
windows are at most 380 tokens long, and bge-small reads 512.)
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is overlap for?
:::
- [ ] It makes all chunks equally long, because the embedding model needs texts of one length
- [x] It keeps a sentence that crosses a border whole in one of the two chunks
- [ ] It gives the words at a border more weight in the search
:::explain
Overlap costs a few extra chunks and repeated words, and saves sentences that would otherwise be cut in half. It works for
sentences up to the length of the overlap.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does every chunk keep its section id (FM-4.2)?
:::
- [ ] The embedding model needs an id to tell two chunks apart
- [ ] The id makes the vector of the chunk more exact
- [x] An answer can then name its source
:::explain
Information stored with a chunk, like its id and title, is called **metadata**. It lets an answer name its source, and a
person open the document and check. Later chapters add more: the zone, the date and the kind of document (chapter 8 filters
searches on them).
:::
:::

:::step{type=deep-dive title="Go deeper: chunking real documents"}
**Tokens, not words.** Models count tokens, not words (in English a token is about three quarters of a word).
Production chunkers measure chunks in tokens and keep them safely under the embedding model's limit: 512 tokens for
bge-small; other models allow more.

**Structure first.** Split on headings, then paragraphs, then sentences, and fall back to windows only for long blocks.
Tables, code and lists need their own rules: half a table is useless.

**Context for small chunks.** A chunk that says "Change them every 21 days" means little alone. Put the document and
section title in front of each chunk (as `chunk_text` does), or search small chunks and give the model the whole section
they came from ("small to big" retrieval).

**Re-chunking costs.** Changing how you chunk means embedding everything again. Keep the original documents, not only the
chunks.
:::

:::step{type=recap}
You can now:

- cut text into windows of words with overlap, and stop at the right place;
- cut a document along its own headings, keeping an id and a title with every chunk;
- measure a way of cutting by how often search finds the right section and how much the model must read;
- explain what a chunk loses when it is too small or too big;
- say how much a table of 22 questions can prove, and what it cannot.

That ends Part 1. Next, chapter 5: IVF, the first of the two kinds of index this course builds (the other, HNSW, is chapter 6).

:::photo{src="/lesson-images/rag/rag-04-notes.webp" alt="Handwritten notes about chunking: Documents are cut into chunks; each chunk gets a vector. Too small: a chunk loses its context. Too big: its vector blurs several topics. Overlap keeps border sentences whole. Cut along headings and put the title first. Measure on your own questions." ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="Big cat is not tiger, to a computer"}
Chapter 1 ended with a failure, and it is worth sitting with it for a moment, because this whole chapter exists to fix
it.

A ranger typed a perfectly sensible question into Fieldbook: *"A big cat is watching me. What now?"* The sanctuary
manual has the answer, in FM-4.2. It just never uses the words *big cat*. It says *tiger*. Keyword search compares
words, letter by letter, and "big cat" and "tiger" have nothing in common, so Fieldbook came back empty-handed, while the
answer sat right there in the manual.

Now think about how *you* read that question. You did not compare letters. You knew at once that a tiger is a big cat,
that a trail is a kind of path, and that a ranger asking "do the trail cameras need new cells?" is asking about the
**batteries** in the camera traps. You compared **meanings**, without even noticing you were doing it.

That is what Fieldbook needs: a way to compare meanings. There is one problem. A computer cannot compare meanings. It
can only compare **numbers**. So the plan for this chapter is a clever one: we will turn every piece of text into a list
of numbers, chosen so that texts with **similar meanings** end up with **similar numbers**. Then "do these two sentences
mean the same thing?" becomes "are these two lists of numbers close?", and that is a question a computer can answer
quickly and exactly.

That list of numbers has a name, the **embedding** of the text. Vector databases are built on embeddings, and
so is search by meaning. By the end of this chapter you will have made your own.

You will make them on your own machine's processor, with a small model that is already installed in your lab: no
internet, no account, no API key, no cost, and the same numbers every time you run it.

:::mission
Turn sentences into 384 numbers each, measure how alike two of them are with cosine similarity, and find out where
comparing meanings works beautifully and where it quietly fails.
:::
:::

:::step{type=concept title="An embedding: 384 numbers for a text"}
An **embedding model** is a program that reads a piece of text and gives back a fixed-length list of numbers. That list
is called a **vector**, and the vector of a text is its **embedding**.

The model in your lab always gives back **384 numbers**, whatever the length of the text: one word, one sentence or a
whole paragraph. The picture below shows it with three short sentences about the sanctuary. Each sentence goes into the
model, and a row of 384 numbers comes out (only the first 4 are shown).

:::diagram{name="rag-embed"}
The bge-small model: text in, 384 numbers out. The numbers are its real output, and so are the two scores at the bottom: they
say how alike two vectors are. You will compute them yourself later in this chapter.
:::

**What are the 384 numbers?** Each one is a measurement the model makes of the text. Together, the 384 measurements
describe what the text is about. No person decided what any of them measures: the model worked them out by itself while
it was trained, and none of them lines up with a word you could name. There is no "animal" number and no "danger"
number; the meaning is spread across all 384 together. So you never read an embedding one number at a time. You only
**compare** whole embeddings with each other.

**Why exactly 384?** Because the people who built **this** model chose that size when they designed it. 384 belongs to
bge-small, not to embeddings in general: most models have one fixed size, and each has its own. (A few newer ones let you ask
for fewer numbers; the Go deeper step comes back to them.) The number of values in a vector is called its **dimension**, so you
will often read that bge-small makes "384-dimensional embeddings". Other models chose other sizes:

| Model | Numbers per text (its dimension) |
|---|---|
| bge-small (the one in your lab) | 384 |
| bge-base, and many mid-size models | 768 |
| bge-large | 1,024 |
| OpenAI's text-embedding-3-small | 1,536 |

More numbers give a model more room to tell fine differences in meaning apart, but every vector then takes more memory
and is slower to compare. 384 is a small, fast size that is good enough for a manual of a few hundred pages. Two rules
follow:

- every vector from the same model has the same length, so any two of them can be compared;
- vectors from **different** models can never be compared, even when their lengths match, because each model measures
  different things.

Check yourself: what does it mean that this model is "384-dimensional"? (Every text it reads becomes a vector of exactly
384 numbers.)
:::

:::step{type=concept title="A text as a point in space" file="02-embeddings/meaning_map.py" line="10-19"}
Two numbers mark a **point** on a sheet of graph paper: so far to the right, so far up. Three numbers mark a point in a room.
In the same way, 384 numbers mark a point in a space with 384 directions. Nobody can picture that space, but what you know
about points still holds in it: two points can be close together or far apart.

The model was trained so that **texts with similar meanings get similar vectors**, so their points lie close together. You can
look at that. `meaning_map.py` gives eight sentences to the model and draws their points on a flat map:

```bash run
cd /workspace/02-embeddings && python meaning_map.py
```

```text
+-----------------------------------------------------------+
|                                                     H   F |
|                                                       G   |
| C                                                         |
|   A                                                       |
|  B                                                        |
|                                                           |
|                                                           |
|                                                           |
|                                                           |
|                                                           |
|                                                           |
|                                                           |
|                                         E                 |
|                                        D                  |
+-----------------------------------------------------------+

A  A tiger crossed the path.
B  A big cat walked across the trail.
C  A leopard crossed the road.
D  Change the camera trap batteries every 21 days.
E  How often do the trail cameras need new cells?
F  The core zone is closed to visitors.
G  Tourists may not enter the core zone.
H  The core zone is open to visitors.

The map shows 64% of the differences between the sentences A to H.
```

Nobody told the model which sentences belong together, and there they are, in three groups:

- **A, B and C**, an animal on a path. "A tiger crossed the path." and "A big cat walked across the trail." share almost no
  words.
- **D and E**, the batteries of the camera traps, once as a rule and once as a question.
- **F, G and H**, the core zone. Look at H, though: it says the opposite of F, and it stands right beside it. The place on the
  map shows what a text is **about**, not what it says about it. You will meet this trap again later in the chapter.

Add a sentence of your own, and it appears as point 1. Where will this one land?

```bash run
cd /workspace/02-embeddings && python meaning_map.py "The jackal ran over the trail."
```

(On the left, with the animals.) The map is a simplification, because paper has only two directions. The script keeps the two in
which the eight sentences differ most and leaves out the other 382. That still shows 64% of the differences between them.
Fieldbook will compare all 384 numbers.

**Why this helps Fieldbook.** Comparing meanings is now comparing lists of numbers, which a computer does quickly and exactly. To
search the manual by meaning, you will:

1. turn every section of the manual into a vector, once;
2. turn the ranger's question into a vector, the same way;
3. find the sections whose vectors are closest to the question's vector.

"Closest vectors" and "nearest points" mean the same thing, and later chapters use both.

**How did the model learn which texts are similar?** During training, it was shown millions of pairs of texts that
belong together (a question and its answer, a title and its article, two ways of saying the same thing) and millions of
pairs that do not. Each time, it adjusted its internal settings slightly, so that related texts got closer vectors and
unrelated texts got vectors further apart. Those internal settings are called **weights**; this model has about 33
million of them. After that training, it gives sensible vectors even for sentences it has never seen before.

Check yourself: if two sentences have very similar embeddings, what does that tell you? (That they mean something similar, as
far as the model can tell, even if they use different words.)
:::

:::step{type=concept title="Reading the code: the model and embed()" file="02-embeddings/fieldbook.py" line="60-71"}
Open `02-embeddings/fieldbook.py`. Two functions do all of this chapter's embedding work. Let's read them line by line.

```python
@lru_cache(maxsize=1)
def model():
    """The embedding model, BAAI/bge-small-en-v1.5: 33 million weights, on your own CPU. Loaded once."""
    from fastembed import TextEmbedding
    return TextEmbedding("BAAI/bge-small-en-v1.5")
```

- `TextEmbedding("BAAI/bge-small-en-v1.5")` loads the model. **BAAI/bge-small-en-v1.5** is its name: published in 2023
  by the Beijing Academy of Artificial Intelligence, small ("small"), for English ("en"). It is free to use, and its
  files are already inside your lab machine.
- `fastembed` is the library that runs it. It is built to run models fast on an ordinary processor, without a graphics
  card.
- Loading the model takes about half a second. You do not want to pay that every time you embed a sentence. That is what
  `@lru_cache(maxsize=1)` is for. It is a **decorator**: a line with `@` that adds something to the function below it. This
  one **remembers** the function's answer. The first call to `model()` loads the model and keeps it; every later call gets
  the same loaded model back at once.

Now the function you will write:

```python
def embed(texts):
    """One row of 384 numbers for each text, as a float32 matrix (len(texts) rows, 384 columns)."""
```

`embed` takes a list of texts and must give back a **matrix**: a table of numbers with one **row** per text and **384
columns**. Three sentences in, a table of 3 rows by 384 columns out. This shape matters, because every later chapter
expects it: row 0 is the vector of the first text, row 1 of the second, and so on.

The matrix comes from **NumPy**, Python's library for tables of numbers. The file imports it at the top under its usual short
name, `import numpy as np`, so `np.array` is a function of NumPy. Two small details will matter when you write `embed`:

1. **The model hands you vectors one at a time.** `model().embed(texts)` does not return a finished list. It returns a
   **generator**: something that makes the next value only when somebody asks for it. `list(...)` asks for all of them and
   collects them. Here is a small generator of our own, with the lengths of three names:

   ```python
   >>> lengths = (len(name) for name in ["gaur", "tiger", "sloth bear"])
   >>> lengths
   <generator object <genexpr> at 0x75f745e36c20>
   >>> list(lengths)
   [4, 5, 10]
   ```

2. **The numbers should be `float32`.** That is the standard size for embedding numbers: 4 bytes each, so one text costs
   384 times 4 = 1,536 bytes. `np.array` makes a matrix from a list of rows, `dtype=` says which kind of number it holds, and
   `shape` tells you how many rows and columns came out:

   ```python
   >>> counts = np.array([[3, 1], [0, 2], [5, 4]], dtype=np.float32)
   >>> counts.shape, counts.dtype
   ((3, 2), dtype('float32'))
   ```

   `np.array` wants the finished list. If you give it the generator itself, you see one of two signs. With `dtype=np.float32`
   it stops: `TypeError: float() argument must be a string or a real number, not 'generator'`. Without a `dtype` it does not
   complain. It packs the generator into an array, whose shape is then the empty `()`.

Here is what one row of `embed` looks like (only its first 8 numbers):

```python
>>> embed(["A tiger crossed the path."])[0][:8]
array([-0.01946   , -0.01331822,  0.01133508,  0.05597899, -0.0379649 ,
       -0.00367113,  0.04316485,  0.01663452], dtype=float32)
```

Small numbers, some positive, some negative, none of them meaningful alone. Together, all 384 are the sentence's
embedding.
:::

:::step{type=task task=embed_texts title="Your turn: 384 numbers for every text" file="02-embeddings/fieldbook.py" line="67-71"}
**The goal:** `embed(texts)` turns a list of texts into one NumPy matrix of `float32` numbers. Row 0 is the vector of the
first text, row 1 of the second, and so on. The vectors come from the loaded model, `model()`; the step before shows how
to collect them and how to make a matrix.

What must work:

| Call | Gives |
|---|---|
| `embed(["A tiger crossed the path.", "Change the batteries."]).shape` | `(2, 384)`: two rows, 384 columns |
| `embed(["only one"]).shape` | `(1, 384)`: still a matrix, with one row |
| `embed(["only one"]).dtype` | `float32` |

Write it in place of the TODO and the `raise` line in `02-embeddings/fieldbook.py`. Then look at your matrix:

```bash run
cd /workspace/02-embeddings && python -c "from fieldbook import embed; print(embed(['A tiger crossed the path.', 'Change the batteries.']).shape)"
```

It should print `(2, 384)`. If it prints `()`, or stops with a `TypeError` that names a `generator`, then `np.array` got the
generator instead of a list. Press **Check** when the shape is right.
:::

:::step{type=try title="Inside the model: from many words to one vector"}
A sentence has many words, and `embed` gave you **one** row of numbers for it. How does the model get there? In four moves:

1. **Cut.** It cuts the text into **tokens**, the pieces it knows. Common words stay whole, rare ones are cut up. This model
   knows 30,522 tokens.
2. **Look up.** Every token gets a row of 384 numbers from a table, the same row in every text.
3. **Mix.** The rows go through 12 **layers** of the model, one after the other. In each layer, every row takes in something from
   the others. "Charge" starts with the same row in "The gaur will charge if it feels trapped." and in "Charge the radio every
   night at the camp." After 12 layers the two rows are different, because each has taken in its own sentence.
4. **Take one.** The model puts a special token, `[CLS]`, in front of every text. It stands for no word. In training, its row
   learned to collect what the whole text is about. This one row, scaled to length 1, is the embedding.

You can check that on your own machine. The next command looks at the rows that come out of the last layer, and compares the first
one with the vector that your `embed` returns:

```bash run
cd /workspace/02-embeddings
python - <<'EOF'
import numpy as np
from fieldbook import embed, model
text = "A tiger crossed the path near Kolhi Gate."
inside = model().model                                  # the model itself, inside fastembed's wrapper
print(inside.tokenizer.encode(text).tokens)
rows = inside.onnx_embed([text]).model_output[0]        # what comes out of the last layer
print(rows.shape)
first = rows[0] / np.linalg.norm(rows[0])               # the row of [CLS], scaled to length 1
print(np.allclose(first, embed([text])[0]))             # is it the same as your vector?
EOF
```

```text
['[CLS]', 'a', 'tiger', 'crossed', 'the', 'path', 'near', 'ko', '##l', '##hi', 'gate', '.', '[SEP]']
(13, 384)
True
```

- The model does not know the name Kolhi, so it reads three pieces: `ko`, `##l` and `##hi`. (`##` means "goes on from the piece
  before".) `[SEP]` marks the end of the text.
- 13 tokens went in, and 13 rows of 384 numbers came out.
- `True`: the first of them is the vector that your `embed` returned.

Two things follow that you will need later:

- **The model reads at most 512 tokens**, about 380 words. Whatever comes after that is cut off, without a warning.
- **One row has to stand for everything.** A text about one thing gets a clear vector. A long text about four things gets a mix of
  all four. Chapter 4 is about exactly that.

Other models take the last step differently: many use the average of all the rows in place of the first one. The library knows what
its model needs, so you never have to do this yourself.
:::

:::step{type=history title="From synonyms written by hand to learned vectors"}
:::before{title="Synonyms, written by hand"}
To a computer, "tiger" and "big cat" were just different strings of letters. When a system needed to know which words were
related, people **wrote it down**. They used the oldest tool for the job: the **thesaurus**, a book that groups words by meaning,
so that next to *tiger* you find *big cat*, *feline* and *predator*. Such lists helped, but they were never complete and never up
to date, and somebody had to write a new one for every subject and every language.
:::

The most famous thesaurus is still in print after more than 170 years. In **1852** the British doctor **Peter Mark Roget** published
his *Thesaurus of English Words and Phrases*, after decades of sorting English words into groups by meaning, by hand, on paper.
Search systems in the twentieth century worked in his spirit, with lists of synonyms plugged into the search.

:::photo{src="/lesson-images/rag/roget.webp" alt="Portrait engraving of Peter Mark Roget, a man in a dark coat and white cravat, seated in an armchair" credit="Thomas Pettigrew" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ARoget_P_M.jpg"}
Peter Mark Roget, who grouped English words by meaning by hand for his Thesaurus (1852). Embeddings do the same job, but
the machine learns the groups by itself.
:::

The way out came from a simple observation about language. In **1957** the British linguist J. R. Firth wrote: *"You
shall know a word by the company it keeps."* Think about what that means: words that keep turning up in the same
company, with the same neighbours, tend to mean related things. "Tiger" and "leopard" both appear next to *prowl*,
*prey*, *stripes or spots*, *forest*. So instead of writing synonyms down by hand, a machine could **count** which words
appear together, and work out the relations by itself.

**Latent semantic analysis** (**1990**) turned that idea into mathematics: count which words appear together across
many documents, then squeeze those counts into a few hundred numbers per word. For the first time, a word had a
vector that no person had written by hand.

In **2013** a team at Google led by **Tomas Mikolov** released **word2vec**. It learned a vector for every word from
billions of words of ordinary text, and it was fast enough for anyone to run. It also produced a result that became
famous: take the vector for *king*, subtract *man*, add *woman*, and the nearest other word is *queen*. The vectors had learned
that the step from *man* to *woman* is nearly the same step as from *king* to *queen*, with no one ever telling it.

Word vectors still had a gap: they gave one vector per **word**, and a question is a whole sentence. **Sentence-BERT**
(**2019**) closed it by training a model to give one vector per **sentence**, placing sentences with the same meaning
close together. A stream of small, strong, free models followed, and the one in your lab, BGE (**2023**), is one of
them.

:::solved
**Meaning you can compute with.** Similar texts get similar vectors, so "find texts that mean something like this"
becomes "find the nearest points", with no hand-written synonym list anywhere.
:::

:::timeline
- **1852** Roget's Thesaurus: synonyms grouped by hand.
- **1957** Firth: the company a word keeps.
- **1990** Latent semantic analysis.
- **2013** word2vec.
- **2019** Sentence-BERT: vectors for sentences.
- **2023** BGE and other small open embedding models.
:::

This is the man behind word2vec, the 2013 tool that made word vectors fast to train and free for everyone. The model
you just used continues this line of work.

:::photo{src="/lesson-images/rag/mikolov.webp" alt="Tomas Mikolov, a young man with long hair tied back, smiling slightly, in front of a building" credit="Jindřich Nosek (NoJin)" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ATom%C3%A1%C5%A1_Mikolov_%282020%29.jpg"}
Tomas Mikolov in 2020. His team at Google released word2vec in 2013.
:::
:::

:::step{type=concept title="Cosine similarity: how alike two directions are" file="02-embeddings/fieldbook.py" line="74-78"}
You can now turn any text into a vector. The next question is the one search depends on: **how close are two vectors?**
We need a single number that says "these two are very alike" or "these two have nothing in common".

Picture each vector as an **arrow** that starts at zero and points to the text's position. Two texts
about the same thing have arrows that point in nearly the **same direction**. Two unrelated texts point in quite
different directions. So we measure the **angle** between the two arrows, and to turn the angle into a friendly score,
we take its **cosine**:

| Angle between the arrows | Cosine | What it means |
|---|---|---|
| 0 degrees | 1.0 | same direction: same meaning |
| 90 degrees | 0.0 | at right angles: unrelated |
| 180 degrees | -1.0 | opposite directions |

You do not need trigonometry to compute it. The formula uses only multiplication, addition and a square root:

```text
cosine(a, b) = dot(a, b) / (length(a) * length(b))

dot(a, b)  = a[0]*b[0] + a[1]*b[1] + ... (multiply each pair of numbers, add them all up)
length(a)  = the square root of dot(a, a)
```

**Let's do one by hand**, with tiny 2-number vectors, so you can see every step. Take `a = [3, 4]` and `b = [4, 3]`:

1. **Dot product:** `3*4 + 4*3 = 12 + 12 = 24`.
2. **Length of a:** the square root of `3*3 + 4*4 = 25`, which is `5`. **Length of b:** also `5`.
3. **Cosine:** `24 / (5 * 5) = 24 / 25 = 0.96`. The two arrows point almost the same way, so the score is close to 1.

Now try `a = [3, 4]` with `c = [-4, 3]`: the dot product is `-12 + 12 = 0`, so the cosine is `0`. These two arrows are
at right angles: unrelated. Here are all three, drawn from the same start:

```text
                    |           * a = [3, 4]
c = [-4, 3]         |         /
    *               |        /      * b = [4, 3]
       .            |      /     .
         .          |     /    .
            .       |   /   .
              .     |  /  .
                 .  | / .
--------------------0--------------------

between a and b:  16 degrees, cosine 0.96
between a and c:  90 degrees, cosine 0
```

**Why divide by the lengths?** Compare `a = [3, 4]` with `[6, 8]`. The second arrow is twice as long but points the
same way. The dot product is `18 + 32 = 50`, the lengths are `5` and `10`, and the cosine is `50 / 50 = 1.0`: a
perfect match. Dividing by the lengths removes the "how long" and keeps only the "which way". That is exactly what we
want, because the direction carries the meaning.

In code, NumPy does each part in one call, and it works the same for 2 numbers or 384:

```python
>>> np.dot([2, 1], [1, 3])          # the dot product: 2*1 + 1*3
np.int64(5)
>>> np.linalg.norm([3, 4])          # the length of [3, 4]
np.float64(5.0)
>>> float(np.linalg.norm([3, 4]))   # the same number, as an ordinary Python float
5.0
```

NumPy answers with its own kinds of number, `np.int64` or `np.float64`. `float(...)` turns one into an ordinary Python
number, which prints cleanly and can be sent to other programs later.

Check yourself before the task: what cosine do `[1, 0]` and `[0, 1]` get? (The dot product is 0, so the cosine is 0:
unrelated.)
:::

:::step{type=task task=cosine title="Your turn: how alike two vectors are" file="02-embeddings/fieldbook.py" line="74-78"}
**The goal:** `cosine(a, b)` says how alike two vectors point, as one ordinary Python float. It is the formula of the step
before, for vectors of any length: two numbers or 384.

| Call | Gives | Why |
|---|---|---|
| `cosine([3, 4], [4, 3])` | 0.96 | the one we did by hand |
| `cosine([1, 1], [2, 2])` | 1.0 | the same direction; the lengths do not count (0.9999999999999998 is fine, too: a rounding error in the last place) |
| `cosine([1, 0], [0, 1])` | 0.0 | at right angles |
| `cosine([1, 0], [-1, 0])` | -1.0 | opposite directions |

Write it in `02-embeddings/fieldbook.py`. Then try three rows of the table:

```bash run
cd /workspace/02-embeddings && python -c "from fieldbook import cosine; print([cosine([3, 4], [4, 3]), cosine([1, 0], [0, 1]), cosine([1, 0], [-1, 0])])"
```

```text
[0.96, 0.0, -1.0]
```

If you see `np.float64(0.96)` in place of `0.96`, your function still returns NumPy's kind of number. When all three are
right, press **Check**. Then run the comparison script, which gives your function real sentences, and read the scores:

```bash run
cd /workspace/02-embeddings && python similar.py
```
:::

:::step{type=try title="What the model thinks is alike"}
This is what `similar.py` prints. The scores are the same on every run; the two times are not.

```text
model loaded in 0.36 s
12 sentences -> 384 numbers each, in 36 ms

0.690  'A tiger crossed the path.' / 'A big cat walked across the trail.'
0.802  'A tiger crossed the path.' / 'A leopard crossed the road.'
0.420  'A tiger crossed the path.' / 'Change the camera trap batteries every 21 days.'
0.728  'Change the camera trap batteries every 21 days.' / 'How often do the trail cameras need new cells?'
0.796  'The core zone is closed to visitors.' / 'Tourists may not enter the core zone.'
0.834  'The core zone is closed to visitors.' / 'The core zone is open to visitors.'

The first 8 numbers of the first sentence: [-0.019, -0.013, 0.011, 0.056, -0.038, -0.004, 0.043, 0.017]
```

Read it line by line, because each line teaches something:

1. **Tiger and big cat: 0.690.** Not one word in common (apart from "a" and "the"), and still clearly related. This is exactly
   what keyword search could not do in chapter 1.
2. **Tiger and leopard: 0.802**, even higher. Both sentences describe the same kind of event, an animal crossing a path,
   so the model places them very close. It sees the shape of the whole sentence, not only the animal.
3. **Tiger and batteries: 0.420.** Unrelated, and yet the score is not 0. That is normal for this model. We measured ten
   sentences that have nothing to do with each other: most pairs scored between 0.4 and 0.5. A question and a wrong
   section of the manual mostly score between 0.4 and 0.6. So a score means something only **compared with other scores**
   for the same question: 0.69 is good next to 0.42, not because 0.69 is a big number.
4. **Batteries and "trail cameras need new cells": 0.728.** Different words, the same question. This is the pair that
   will make Fieldbook genuinely useful to rangers.
5. **The trap: "closed" against "open": 0.834.** This is higher than the true paraphrase on the line above it (0.796),
   even though the two sentences say **opposite** things. They share almost every word and talk about the same topic;
   one small word flips the meaning, and the vectors barely notice. Embeddings capture what a text is **about**, not
   whether it says yes or no. Remember this the day a search returns a passage that says the opposite of what was asked.

And the cost: 12 sentences in 36 milliseconds on two processor cores, after less than half a second to load the model. (On
a busy machine it can take a few times as long.) The whole manual, 31 sections, takes about a second, and you only do it
once.
:::

:::step{type=predict title="Guess first"}
:::question
"The road is safe after dark." and "The road is not safe after dark." What cosine will they get?
:::
- [ ] About 0.0, because the two sentences do not mean the same thing
- [ ] About -1.0, because opposite meanings point in opposite directions
- [x] Above 0.9, because both are about the same road after dark
:::explain
They score 0.941. A cosine near -1.0 almost never happens for real texts, and "not" changes few of the numbers. Later
stages do not repair this: for the question "Is the road safe after dark?" chapter 10's reranker gives the two sentences
10.36 and 10.34. Both really are about the question. Which one is true is for the reader to see, you or the model.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the cosine formula divide by the lengths?
:::
- [x] So that only the direction counts
- [ ] To turn the score into a percentage from 0 to 100
- [ ] Because `np.dot` works only with vectors of length 1
:::explain
Without the division you get the plain dot product, which grows with the lengths. `[3, 4]` would score 25 with itself and
50 with `[6, 8]`, so the longer arrow would look more alike, although both point the same way. Divided by the lengths,
both score 1.0.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two different embedding models give vectors for the same text. Can you compare a vector from one with a vector from the other?
:::
- [ ] Yes, as long as both models give 384 numbers for every text
- [x] No, each model places texts in a space of its own
- [ ] Yes, after you have divided both vectors by their lengths
:::explain
Each model learns its own way of placing texts, so the numbers of one mean nothing to the other, even when both use 384 of
them. That is why changing the embedding model means embedding every document again, and why the model's name belongs next
to the stored vectors.
:::
:::

:::step{type=deep-dive title="Go deeper: choosing an embedding model"}
**Local or API.** bge-small runs on a laptop processor and costs nothing per text. Hosted models (OpenAI's
text-embedding-3 family, Cohere, Voyage, Google) usually return longer vectors and read longer texts. They cost a small
amount per million tokens, and your text goes to another company. For a sanctuary's internal manual, local is the natural
choice; many companies decide the same for privacy alone.

**How to compare models.** The MTEB leaderboard (Massive Text Embedding Benchmark, on Hugging Face) scores models on
dozens of retrieval and similarity tasks. Use it to shortlist, then measure on **your own** questions, as chapter 12
does: a model that wins on web search may not win on a field manual.

**Questions and documents, marked differently.** A question and its answer do not look alike, so many models are trained to be
told which of the two they are reading. The E5 models want `query: ` in front of every question and `passage: ` in front of every
document, and their authors warn that results get worse without it. Cohere's API has a setting for it, `input_type`. For bge-small,
the authors suggest a sentence in front of questions only ("Represent this sentence for searching relevant passages: "), and they
add that version 1.5, the one in your lab, does nearly as well without it. We measured that on Fieldbook's 26 test questions: a
right chunk came first for 20 of them, with the sentence and without it. So `embed` treats both alike. When you change the model,
read its page first. Nothing stops when the marks are missing; the results are just worse.

**Size and dimensions.** Bigger models (768 or 1,024 numbers) are slower and need more memory per vector (chapter 7
counts the cost). Some newer models, OpenAI's text-embedding-3 family for example, let you ask for only the first part of the
vector ("Matryoshka" embeddings) to save space.

**The model in your lab** is one file of 66 MB in the ONNX format, a common way to store trained models. ONNX Runtime, a
small and fast program, runs it without the much bigger PyTorch library that such models are trained with. That is why it
loads in under a second and fits in a small machine.
:::

:::step{type=recap}
You can now:

- explain what an embedding is: a fixed-length list of numbers for a text (384 with this course's model; other models
  use other sizes), a point in space, where similar meanings lie close together;
- say how the words of a text become that one vector: tokens, layers, and one row that stands for all of them;
- make embeddings on your own processor, as a `float32` matrix with one row of 384 numbers per text;
- compute cosine similarity by hand and in code, and say why it divides by the lengths;
- read scores the right way: compare them with each other, because unrelated texts do not score 0;
- spot the blind spot: a small word like "not" or "open" barely moves a vector.

Next, chapter 3: searching a whole collection of vectors for the ones closest to a question.

:::photo{src="/lesson-images/rag/rag-02-notes.webp" alt="Handwritten notes about embeddings: Our model turns any text into 384 numbers. Each model has its own fixed size. Similar meanings land close together. Cosine compares directions: 1.0 means the same. Unrelated texts do not score 0. Embeddings barely notice the word not." ai="true"}
One page of notes for this chapter.
:::
:::

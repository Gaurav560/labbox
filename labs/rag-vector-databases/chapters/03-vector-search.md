:::step{type=story title="Thirty-one sections, one question"}
In chapter 2 you turned text into vectors (lists of 384 numbers, with this course's model) and compared two of them with
cosine similarity. Fieldbook needs one more thing: given a ranger's question, find the closest sections **out of all of
them**.

With 31 sections you could simply call `cosine` 31 times in a loop and keep the best. But the sanctuary also has patrol
reports, and every year adds thousands more; other RAG systems search millions of passages. So this chapter does the
search properly, and measures how far it goes.

Finding the vectors closest to a query vector is called **nearest-neighbour search**. This chapter does it the
straightforward way: score **every** vector and keep the best ones. That is called **brute force** (also **exact** or
**flat** search). It is never wrong, which is why every faster method in later chapters is measured against it. And, as
you will see, it is much faster than its name suggests, as long as NumPy does the work.

:::mission
Normalize vectors so that one matrix product scores a whole collection, find the k best rows without sorting them all,
then measure how the time grows from ten thousand to three hundred thousand vectors.
:::
:::

:::step{type=concept title="Length one: then the dot product is the cosine" file="03-vector-search/fieldbook.py" line="79-83"}
Remember the cosine from chapter 2:

```text
cosine(a, b) = dot(a, b) / (length(a) * length(b))
```

To compare one question with 300,000 sections, you would compute 300,000 dot products **and** divide by 600,000
lengths. The divisions are wasted work, because a section's length never changes. So do that division **once**, when
the vector is stored: scale every vector so that its length is exactly 1. After that, every length is 1 and the formula
shrinks to:

```text
cosine(a, b) = dot(a, b) / (1 * 1) = dot(a, b)
```

Scaling a vector to length 1 is called **normalizing** it. You do it by dividing every number by the vector's length.
The vector `[3, 4]` has length 5 (the square root of 3*3 + 4*4), so it becomes `[0.6, 0.8]`: length 1, same direction. And
only the direction carries the meaning.

(You will also meet the **Euclidean distance**, the straight line from one point to the other: the smaller it is, the more alike
the two. For vectors of length 1 it gives the same order as the cosine, because its square is always 2 - 2 * cosine. So with
normalized vectors it does not matter which of the two a database uses.)

**One number per row, for a whole matrix.** You will not normalize 31 vectors in a loop. NumPy can do something to every
row at once. Here is how, with another job: the animals seen in two beats, turned into shares of each beat's total.

```python
>>> seen = np.array([[6, 2, 2], [1, 0, 3]])      # gaur, leopards and tigers: one row per beat
>>> seen.sum(axis=-1)                            # one total per row
array([10,  4])
>>> seen.sum(axis=-1, keepdims=True)             # the same totals, standing in a column
array([[10],
       [ 4]])
>>> seen / seen.sum(axis=-1, keepdims=True)      # every row divided by its own total
array([[0.6 , 0.2 , 0.2 ],
       [0.25, 0.  , 0.75]])
```

- `axis=-1` means "along the last direction of the array". In a matrix that is along each **row**, so you get one number
  per row. In a single vector the last direction is the only one, so you get one number.
- `keepdims=True` keeps those numbers standing in a column, one next to each row. That is what lets the division take
  **each row by its own number**. Without it, NumPy cannot line the two up, and says so: `ValueError: operands could not be
  broadcast together with shapes (2,3) (2,)`. (With as many rows as columns it says nothing, and divides by the wrong numbers.)

`np.linalg.norm` from chapter 2, the length of a vector, takes the same `axis=` and `keepdims=`.

One more helper: `np.asarray(m, dtype=np.float32)` gives you a NumPy array of `float32` numbers, whether `m` is a list, one
vector or a whole matrix.

**Does our model need this?** Look at the lengths it returns:

```bash run
cd /workspace/03-vector-search && python -c "import numpy as np; from fieldbook import embed; print(np.linalg.norm(embed(['A tiger crossed the path.', 'Change the batteries.']), axis=-1))"
```

```text
[1.         0.99999994]
```

bge-small already returns vectors of length 1, up to a rounding error. Other models do not always, so Fieldbook normalizes
anyway: it costs almost nothing, and it protects you on the day you change models.
:::

:::step{type=task task=normalize title="Your turn: vectors of length one" file="03-vector-search/fieldbook.py" line="79-83"}
**The goal:** `normalize(m)` scales vectors to length 1 without changing their direction. It takes one vector or a whole
matrix, and in a matrix every row is divided by **its own** length. The result is a `float32` array of the same shape.

| Call | Gives |
|---|---|
| `normalize([3, 4])` | `[0.6, 0.8]` |
| `normalize([[3, 4], [1, 0], [0, 2]])` | `[[0.6, 0.8], [1, 0], [0, 1]]` |

The second line is the one to think about: the three rows have the lengths 5, 1 and 2. If you divide the whole matrix by
one number, at most one of them ends up with length 1.

Write it in `03-vector-search/fieldbook.py`. Then try both rows of the table. The word after the first result is the kind of its
numbers:

```bash run
cd /workspace/03-vector-search && python -c "from fieldbook import normalize; v = normalize([3, 4]); print(v, v.dtype); print(normalize([[3, 4], [1, 0], [0, 2]]))"
```

```text
[0.6 0.8] float32
[[0.6 0.8]
 [1.  0. ]
 [0.  1. ]]
```

If you see the same, press **Check**.
:::

:::step{type=concept title="Every row in one product, the best k without a full sort" file="03-vector-search/fieldbook.py" line="86-91"}
Now the search itself. Put all 31 normalized section vectors in one **matrix**: a table with one row per section and 384
columns. Then multiply the matrix by the normalized question vector:

```text
matrix (31 rows x 384 columns)  @  question (384 numbers)  =  scores (31 numbers)
```

`@` is Python's operator for this **matrix product**. It takes each row, computes its dot product with the question,
and puts the result in the same position: score 0 belongs to section 0, score 1 to section 1, and so on. Because all the
vectors have length 1, each of those dot products **is** the cosine. So one line, `scores = matrix @ question`, gives
the cosine of the question with every section.

The picture shows it for the question "What should I do if a big cat is right in front of me?" with five of the 31 rows
and their real scores:

:::diagram{name="rag-matrix"}
One matrix product gives every section's score; `top_k` keeps the three highest. Real scores from this chapter's run.
:::

Why is this fast? NumPy does not loop in Python. It hands the whole product to a **BLAS** library (Basic Linear Algebra
Subprograms), compiled code that uses the processor's instructions for doing many multiplications at once. That is far
faster than calling `cosine` in a Python loop.

**Then the k highest scores.** The obvious way is to sort all the scores and take the first k. But sorting 300,000
scores to keep 3 is wasted work. NumPy has a cheaper tool, `np.argpartition`. Let us try it on a pack of 5,000 cards,
numbered 0 to 4999 and shuffled. Where in the pack are the 300 lowest cards?

```python
>>> cards = np.random.default_rng(1).permutation(5000)    # the shuffled pack
>>> lowest = np.argpartition(cards, 299)[:300]            # the places of the 300 lowest cards
>>> cards[lowest][:8]                                     # the first 8 of them
array([ 63, 201,  89,  34,  38,  64, 143, 214])
>>> in_order = lowest[np.argsort(cards[lowest])]          # now sort only these 300
>>> cards[in_order][:8]
array([0, 1, 2, 3, 4, 5, 6, 7])
```

- `np.argpartition(cards, 299)` returns places (row numbers), arranged so that the 300 lowest cards come first, in **any
  order**. It does not sort them, and it does not touch the order of the rest. `299` is the last of these places, because
  counting starts at 0.
- `cards[lowest]` has a whole array of places in the square brackets. It gives you the numbers at all these places at once.
- `np.argsort(values)` gives the order that sorts the values, so `lowest[np.argsort(cards[lowest])]` puts the 300 places in
  order. Sorting 300 numbers costs nothing next to sorting 5,000.

With very few numbers, `argpartition` often returns them in order by luck. Never count on it.

Your search wants the **highest** scores, and `argpartition` puts the **lowest** numbers first. You met the way out in
chapter 1, when you sorted the animals by how often they were seen: a minus sign turns the order round. In front of an array it
works on all the numbers at once:

```python
>>> -np.array([2, 5, 1])
array([-2, -5, -1])
```

And `len(...)` gives the number of rows of an array, just as it gives the number of items of a list.

Here is the whole job with five real scores from the big cat question and k = 2:

:::trace{title="The two best of five real scores"}
| step | values | note |
|---|---|---|
| scores of rows 0 to 4 | [0.411, 0.436, 0.551, 0.595, 0.565] | FM-1.1, FM-2.2, FM-4.1, FM-4.2, FM-7.3 |
| the two best rows | 3 and 4, in any order | found without a full sort |
| those two, best first | [3, 4] | 0.595 before 0.565 |
| result | [(3, 0.595), (4, 0.565)] | plain Python ints and floats |
:::
:::

:::step{type=task task=top_k title="Your turn: the k closest rows" file="03-vector-search/fieldbook.py" line="86-91"}
**The goal:** `top_k(query, matrix, k=3)` finds the `k` rows of `matrix` that are most like `query`. Both are already
normalized, so a row's score is its dot product with the query.

What it returns, and what must hold:

- a list of `(row, score)` pairs, best first, like the last line of the trace;
- `row` is an ordinary `int` and `score` an ordinary `float`, not NumPy's own kinds of number;
- the pairs are in order for every `k`, also for `k=300`;
- if the matrix has fewer than `k` rows, you get all of them. (Without care, `argpartition` stops here with `kth out of
  bounds`.)

A full `np.argsort` of all scores gives the same answer and passes the check too. Use `argpartition` all the same: at the
end of this chapter you search 300,000 rows.

Write it in `03-vector-search/fieldbook.py`. Then try it on four small vectors of length 1, once with `k=2` and once with
more than there are:

```bash run
cd /workspace/03-vector-search
python - <<'EOF'
import numpy as np
from fieldbook import top_k
matrix = np.array([[0.6, 0.8], [0, 1], [0.8, 0.6], [1, 0]])
query = np.array([1, 0])
print(top_k(query, matrix, k=2))
print(top_k(query, matrix, k=300))
EOF
```

```text
[(3, 1.0), (2, 0.8)]
[(3, 1.0), (2, 0.8), (0, 0.6), (1, 0.0)]
```

(If you see `np.int64(3)` in place of `3`, the number is still NumPy's kind.) When both lines are right, press **Check**.
Then search the whole manual:

```bash run
cd /workspace/03-vector-search && python search.py
```
:::

:::step{type=try title="Big cat, found"}
This is what `search.py` prints. The scores are the same on every run, the times are not.

```text
Embedded 31 sections in 1.18 s: a 31 x 384 matrix

'What should I do if a big cat is right in front of me?' (6.0 ms, the question's embedding included)
  0.595  [FM-4.2] Meeting a tiger
  0.565  [FM-7.3] Finding a dead animal
  0.551  [FM-4.1] General rules for animal encounters
```

This is the kind of question keyword search could not answer in chapter 1. Now **FM-4.2 Meeting a tiger** comes first, and
the manual still does not say "big cat" anywhere.

Look at how close the three scores are: 0.595, 0.565, 0.551. All three sections are about large animals, so the model
places them near the question and only slightly apart. Search by meaning found the right neighbourhood, but it is not
very sure which section is meant. Chapter 10 adds a second, more careful judge for exactly this.

A question in the manual's own words is easier:

```bash run
cd /workspace/03-vector-search && python search.py "Which gate sells safari permits?"
```

```text
Embedded 31 sections in 1.13 s: a 31 x 384 matrix

'Which gate sells safari permits?' (4.9 ms, the question's embedding included)
  0.771  [FM-1.2] Gates and checkposts
  0.714  [FM-6.1] Safari timings and vehicles
  0.672  [FM-6.5] The monsoon closure
```

Now the time, measured on the lab machine (yours will differ a little):

- **Embedding the 31 sections took about a second**, loading the model included. You do that once, not per question.
- **A question then took 5 to 6 ms**, and almost all of it is embedding the question. We timed the two parts apart: about
  5 ms for the embedding, 0.04 ms for `top_k` over 31 rows.

The tiger in this photo is the animal FM-4.2 is about. A ranger who says "big cat" means this animal, and now Fieldbook
finds the right section anyway, because the model places "big cat" close to "tiger".

:::photo{src="/lesson-images/rag/tiger-resting.webp" alt="A Bengal tiger lying on the ground at the edge of a forest clearing" credit="Tisha Mukherjee" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ABengal_tiger_in_Sanjay_Dubri_Tiger_Reserve_December_2024_by_Tisha_Mukherjee_02.jpg"}
A Bengal tiger resting in Sanjay Dubri Tiger Reserve.
:::
:::

:::step{type=history title="Nearest neighbours and the curse of dimensionality"}
:::before{title="Rules written by hand"}
Early pattern recognition meant writing rules by hand: if the petal is longer than this and wider than that, it is this
flower. Every new kind of data needed new rules.
:::

In **1951** Evelyn Fix and Joseph Hodges proposed something simpler: to decide what a new example is, look at the known
examples **closest** to it. In **1967** Thomas Cover and Peter Hart proved how good this **nearest-neighbour rule** is.
It needs only one thing: a way to measure how close two examples are, like the cosine you use.

The catch was named by Richard Bellman in **1957**: the **curse of dimensionality**. When every point has many numbers
(you have 384), the space is so large that clever shortcuts for finding near points stop working well. For random
data it is even worse: almost every point ends up nearly the same distance from every other. (Real embeddings are
friendlier than random data, which is why the shortcuts in chapters 5 and 6 work at all.) So for decades, checking every
point was the way to be sure. Fast libraries for linear algebra, starting with BLAS in **1979**, made checking
every point quick, and NumPy still uses one today.

:::solved
**Exact search in one line.** With normalized vectors and one matrix product, brute force over hundreds of thousands
of vectors takes milliseconds, and it is never wrong.
:::

:::timeline
- **1951** Fix and Hodges: decide by the nearest examples.
- **1957** Bellman: the curse of dimensionality.
- **1967** Cover and Hart: the nearest-neighbour rule.
- **1979** BLAS: fast linear algebra, used by NumPy today.
:::
:::

:::step{type=example title="How far does brute force go?" file="03-vector-search/bench.py" line="1-17"}
The sanctuary will never have 300,000 documents, but plenty of RAG systems do. So how far does brute force go?
`bench.py` measures it. It makes random vectors shaped like real embeddings (the `fake_embeddings` function: 384 numbers
each, grouped around 500 topics, length 1. You do not need to read its code, it only makes test data). Then it asks 20 random
questions at each of three sizes and prints the average time of `top_k` (k = 10) per question:

```bash run
cd /workspace/03-vector-search && python bench.py
```

```text
   10,000 vectors     15.4 MB     0.20 ms a query
  100,000 vectors    153.6 MB     4.96 ms a query
  300,000 vectors    460.8 MB    17.55 ms a query
```

These numbers were measured on the lab machine this lesson was written on, with two processor cores. Yours will differ,
but the pattern will be the same. Three things to read here:

1. **Memory is easy to predict**: rows times 384 numbers times 4 bytes each. 300,000 x 384 x 4 = 460.8 million bytes,
   about 460.8 MB, all of it in memory (RAM).
2. **Time grows with the number of vectors.** From 100,000 to 300,000 vectors the time grows about three and a half times
   (4.96 ms to 17.55 ms), because every question reads every vector once. On this machine that is 5 to 6 ms for every 100,000
   vectors.
3. **10,000 vectors were 25 times faster than 100,000, not 10 times.** The likely reason: 15 MB of vectors fit in the
   processor's own fast memory (its **cache**, 20 MB here), while 154 MB do not. At that size every question has to fetch the
   whole matrix from the slower main memory. The cache is shared with everything else that runs on the computer, so the first
   line changes most from run to run. We saw 0.16 to 0.68 ms.

Now the arithmetic for a bigger system, using this machine's rate: 10 million vectors would need 15.4 GB of RAM (10
million x 384 x 4 bytes) and more than half a second per question, so less than two questions a second. That is where indexes
(chapters 5 and 6) and smaller vectors (chapter 7) come in.
:::

:::step{type=predict title="Guess first"}
:::question
You forget to normalize the section vectors but keep using `matrix @ query`. What changes?
:::
- [ ] Nothing, because a dot product is the cosine for any two vectors
- [x] Longer vectors score higher, whatever their direction
- [ ] NumPy stops with an error, because the lengths are not all 1
:::explain
The dot product equals the cosine only for vectors of length 1. With this course's model the bug would stay hidden,
because bge-small returns vectors of length 1 already. Switch to a model that does not, and the ranking quietly goes
wrong.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why use `argpartition` and not `argsort` for the top k?
:::
- [x] It finds the k best without sorting all the others
- [ ] `argsort` cannot handle the minus sign in front of the scores
- [ ] It returns the k best rows already in the right order
:::explain
`argsort` would give the same answer, but it sorts every row. `argpartition` only moves the k best to the front, in any
order, and you sort just those k afterwards.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
On the machine above, brute force over 100,000 vectors took about 5 ms a question. Roughly how long would 1,000,000 take
on the same machine?
:::
- [ ] About 5 ms, because one matrix product handles any number of rows at once
- [ ] About 500 ms, because ten times the rows mean a hundred times the work
- [x] About 50 ms, because every question reads every vector once
:::explain
The time grows in proportion to the number of vectors once they no longer fit in the processor's cache: ten times the
vectors, about ten times the time.
:::
:::

:::step{type=deep-dive title="Go deeper: when brute force is the right answer"}
**Up to about 100,000 vectors, brute force is often the best choice.** It is exact, has no index to build or tune, and
answers in a few milliseconds on an ordinary machine. A system that searches one customer's documents at a time often needs
nothing more.

**Batching.** Ten questions at once can be one matrix-by-matrix product (`matrix @ queries.T`). Then the vectors have to come from
the main memory only once for all ten questions. On the lab machine, ten questions against 100,000 vectors took about 20 ms in
one product, and about 55 ms in ten separate ones.

**FAISS's `IndexFlatIP`** does this chapter's search (the name means: flat, by inner product, which is the dot product),
written in C++ and tuned for the processor. Chapter 6 uses it as the "true answer" when measuring how accurate faster
indexes are.

**GPUs** (graphics cards) do the same work faster. FAISS's documentation says that one GPU is 5 to 10 times faster than its
version for the processor. The vectors then have to fit in the GPU's own memory, which is usually smaller than the computer's.
:::

:::step{type=recap}
You can now:

- normalize vectors (scale them to length 1) so that a dot product is the cosine;
- score a whole collection with one matrix product, and take the top k with `argpartition`;
- search the manual by meaning, and see "big cat" find the tiger section;
- predict brute force's memory from the number of vectors, and read how its time grows on a real machine.

Next, chapter 4: how to cut documents into the pieces you embed.

:::photo{src="/lesson-images/rag/rag-03-notes.webp" alt="Handwritten notes about brute-force search: Normalize once: then the dot product is the cosine. One matrix product scores every section. argpartition finds the best k without a full sort. Brute force checks every vector, so it is never wrong. Its time grows with the number of vectors. Memory: rows x dimension x 4 bytes." ai="true"}
One page of notes for this chapter.
:::
:::

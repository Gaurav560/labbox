:::step{type=story title="Do not read every shelf"}
Brute force reads every vector for every question. In chapter 3 that took about 5 ms for 100,000 vectors on the lab
machine, and at 10 million it would take more than half a second and 15 GB of memory. The indexes of vector databases exist
to avoid that, and they start from the same idea: **don't look everywhere; look where the answer probably is.**

The sanctuary's control room already works this way with its camera trap photos: they are filed in one folder per beat,
not in one heap, so to find photos of one stream you open that beat's folder and perhaps its neighbours. The price is the
same as in search: a photo filed in a folder you did not open is missed.

Giving up a little accuracy for a lot of speed has a name: **approximate nearest neighbour search**, or **ANN**. "Approximate"
means the result can miss a few of the true nearest vectors. This chapter builds the oldest and simplest ANN index, the
**inverted file**, or **IVF**. FAISS, Milvus and pgvector all offer it.

:::mission
File 100,000 vectors under 316 cluster centres, search only the closest few lists, and measure how much of the true
answer you keep at each speed.
:::
:::

:::step{type=concept title="Step 1: cluster centres with k-means" file="05-ivf/fieldbook.py" line="156-168"}
IVF works in three steps. The first is to find a few hundred points that each sit in the middle of a group of similar
vectors. Each such point is called a **centroid** (a "centre point"), and a group of vectors around it is a **cluster**.

The classic way to find them is **k-means**. It is already written for you in `train_centroids`. It starts with a guess:
`n_lists` vectors, picked at random, are the first centroids. Then it does two simple things again and again, 8 times here:

1. **Assign:** give every vector to its nearest centroid, the one with the highest dot product.
2. **Move:** move each centroid to the average of the vectors assigned to it, then normalize it to length 1 again.

Each round, the centroids move closer to the true middles of their groups, and after a few rounds they barely move.

When it finishes, every centroid owns a region of the space: all the points closer to it than to any other centroid.
These regions are called **Voronoi cells**, after the mathematician who studied them (you will meet him in the history
step).

**If you read the code:** the averages come from three pieces of NumPy that are new. Here they are with four points, of which
three belong to centroid 0 and one belongs to centroid 1:

```python
>>> points = np.array([[6, 0], [0, 5], [3, 3], [0, 3]])
>>> nearest = np.array([0, 1, 0, 0])                 # the centroid of each point
>>> counts = np.bincount(nearest, minlength=2)       # how many points each centroid has
>>> counts
array([3, 1])
>>> sums = np.zeros((2, 2))
>>> np.add.at(sums, nearest, points)                 # adds every point to the row of its centroid
>>> sums
array([[9., 6.],
       [0., 5.]])
>>> sums / counts[:, None]                           # each row divided by its own count: the averages
array([[3., 2.],
       [0., 5.]])
```

`counts[:, None]` stands the counts up as a column, so that row 0 is divided by 3 and row 1 by 1. In `train_centroids`, `moved`
stands in place of the `:`. It picks only the centroids that have at least one vector, so nothing is divided by 0. And
`np.zeros_like(centroids)` makes the zeros in the shape of `centroids`.

**How many lists?** There is no single right number; rules of thumb differ. A common starting point is the square root
of the number of vectors: for 100,000 vectors, √100,000 ≈ 316 lists, with about 316 vectors each on average. For
collections of up to a million vectors, pgvector's documentation suggests the number of rows divided by 1,000 (100 lists
here), and FAISS's guide 4 to 16 times the square root (about 1,265 to 5,060 lists here). This chapter uses 316.
:::

:::step{type=concept title="Step 2: the inverted lists" file="05-ivf/fieldbook.py" line="171-176"}
The second step files every vector under its nearest centroid. The result is one list per centroid, holding the row
numbers of the vectors in that centroid's cell:

```text
list 0   -> rows [12, 907, 4410, ...]     every vector whose nearest centroid is centroid 0
list 1   -> rows [3, 88, 1290, ...]
...
list 315 -> rows [...]
```

These are the **inverted lists**. The name comes from text search engines, where an inverted list maps each word to the
documents that contain it: the index is "inverted" because it goes from the content to where it is.

Filing takes three NumPy tools. Here they sort four camera trap photos by animal. Some program has given every photo a
score for gaur, leopard and tiger, and each photo belongs to the animal with the highest score:

```python
>>> scores = np.array([[0.1, 0.7, 0.2], [0.8, 0.1, 0.1], [0.2, 0.3, 0.5], [0.1, 0.6, 0.3]])
>>> best = np.argmax(scores, axis=1)      # in each row, the column with the highest score
>>> best
array([1, 0, 2, 1])
>>> best == 1                             # which photos are leopards (column 1)?
array([ True, False, False,  True])
>>> np.flatnonzero(best == 1)             # the row numbers where that is True
array([0, 3])
```

- `np.argmax(..., axis=1)` looks along each row and gives the **place** of the highest number, not the number itself. With
  `axis=0` it would look down each column, and answer another question: which photo is the best one of each animal?
- `np.flatnonzero(...)` turns a row of True and False into the places of the True ones.

For the index you need such a table with one row per **vector** and one column per **centroid**. One matrix product makes
it: `vectors @ centroids.T`. The `.T` turns the centroid matrix on its side (it is then **transposed**), so that 100,000 rows
of 384 numbers meet 316 columns of 384 numbers. The result has 100,000 rows and 316 columns: every vector's score
against every centroid.

A library card catalogue is the same structure in wood: each drawer holds the cards for one part of the alphabet, so to
find a book you open one drawer instead of reading every card. An IVF list is one drawer.

:::photo{src="/lesson-images/rag/catalogue-drawers.webp" alt="A wooden chest of many small card catalogue drawers, each with a brass handle and a label holder" credit="MarkBuckawicki" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AWooden_Card_Catalog_Furniture.jpg"}
A card catalogue at a public library in Nashua, New Hampshire.
:::
:::

:::step{type=task task=build_lists title="Your turn: the inverted lists" file="05-ivf/fieldbook.py" line="171-176"}
**The goal:** `build_lists(vectors, centroids)` files every vector under its nearest centroid, the one it has the highest
dot product with. It returns a list with one NumPy array per centroid, in the order of the centroids. Each array holds the
row numbers of that centroid's vectors, in any order.

Here is a case small enough to check in your head, with four vectors and three centroids:

| Row | Vector | Nearest of `[1, 0]`, `[0, 1]`, `[-1, 0]` |
|---|---|---|
| 0 | `[1, 0]` | centroid 0 |
| 1 | `[0, 1]` | centroid 1 |
| 2 | `[0.8, 0.6]` | centroid 0 |
| 3 | `[0.6, 0.8]` | centroid 1 |

`build_lists` should give three arrays: `[0, 2]`, `[1, 3]` and an empty one. The third centroid has no vectors, and it still
gets its (empty) list: the search counts on list `c` belonging to centroid `c`.

All three must hold **whole numbers**, the empty one too, because the search uses them as row numbers. NumPy has a small trap
here. An empty list does not say what it holds, and NumPy then takes it for decimal numbers:

```python
>>> np.array([]).dtype
dtype('float64')
>>> np.array([], dtype=int).dtype
dtype('int64')
```

`np.flatnonzero` always gives whole numbers. If you collect the rows in another way, say `dtype=int` yourself.

Every vector is in exactly one list, so the lengths of all lists add up to the number of vectors. If they do not, look at
the direction in which you search for the highest score.

Write it in `05-ivf/fieldbook.py`. Then try it on this small case:

```bash run
cd /workspace/05-ivf
python - <<'EOF'
import numpy as np
from fieldbook import build_lists
vectors = np.array([[1, 0], [0, 1], [0.8, 0.6], [0.6, 0.8]])
centroids = np.array([[1, 0], [0, 1], [-1, 0]])
for rows in build_lists(vectors, centroids):
    print(rows)
EOF
```

```text
[0 2]
[1 3]
[]
```

Three lines, the last one empty? Then press **Check**.
:::

:::step{type=concept title="Step 3: search only the nearest lists" file="05-ivf/fieldbook.py" line="179-184"}
The third step is the search. For one question:

1. Score the question's vector against the 316 **centroids** only: 316 dot products instead of 100,000.
2. Keep the `nprobe` best centroids. `nprobe` ("number of probes") is how many lists you will open.
3. Gather the row numbers from those lists. These vectors are the **candidates**.
4. Score only the candidates, exactly, against the question, and keep the k best.

Such a search can miss a true neighbour. The measure for that is **recall**: of the true 10 nearest neighbours, what share did
the search find? If it found 9 of the 10, its recall is 90%.

The picture shows the search as a sketch in two dimensions (real vectors have 384, so this is only to see the idea), and below
it the recall you will measure:

:::diagram{name="rag-ivf"}
Each cell holds the vectors nearest to its centroid. With nprobe 1, only the question's cell is searched, so a true
neighbour just across the border is missed. The numbers are this chapter's real benchmark.
:::

`nprobe` is the dial between speed and accuracy:

- With `nprobe=1` you open 1 of 316 lists, about 0.3% of them, so you score only a few hundred vectors. Fast, but any
  true neighbour that sits just across a border, in the next cell, is missed.
- Each extra probe opens one more nearby cell, so fewer neighbours are missed and more vectors are scored.
- With `nprobe` equal to the number of lists, you open every list and score every vector: the brute-force answer.

One detail to get right in code: once you have picked some rows out of a big array, they get new numbers. Look at the
water in six water holes, of which a patrol visits only three:

```python
>>> litres = np.array([310, 240, 280, 350, 220, 300])     # water holes 0 to 5
>>> visited = np.array([5, 1, 3])                         # today's round
>>> litres[visited]                                       # their water, now at positions 0, 1 and 2
array([300, 240, 350])
>>> fullest = int(np.argmax(litres[visited]))
>>> fullest                                               # position 2 of the round ...
2
>>> int(visited[fullest])                                 # ... is water hole 3
3
```

The same happens to your candidates. You score only their rows, and the best score stands at some **position** among the
candidates. The caller wants the **row** in the full matrix, so translate it back.

To open several lists at once, `np.concatenate` joins arrays into one:

```python
>>> np.concatenate([np.array([4, 9]), np.array([1]), np.array([12, 30, 7])])
array([ 4,  9,  1, 12, 30,  7])
```
:::

:::step{type=task task=ivf_search title="Your turn: search only the nearest lists" file="05-ivf/fieldbook.py" line="179-184"}
**The goal:** `ivf_search(query, vectors, centroids, lists, k=10, nprobe=4)` answers like `top_k` in chapter 3, with
`(row, score)` pairs, best first, but it opens only the `nprobe` lists whose centroids are closest to the query. `lists` is
what `build_lists` returned.

What must hold:

| Case | Result |
|---|---|
| `nprobe` is the number of lists | exactly the brute-force answer |
| `nprobe=1` | only rows of the list whose centroid is closest to the query |
| the opened lists hold fewer than `k` rows | all of them, best first |
| the opened lists are empty | `[]` |

- `row` is a row of the full matrix `vectors`, not a position among the candidates.
- The pairs are in order, best first, also for a large `k`; `row` is an ordinary `int`, `score` an ordinary `float`.
- Score only the candidates. If you score all 100,000 vectors, the answer is right and the index is useless.

Write it in `05-ivf/fieldbook.py`. Then search the four small vectors, first with one open list and then with all three:

```bash run
cd /workspace/05-ivf
python - <<'EOF'
import numpy as np
from fieldbook import build_lists, ivf_search
vectors = np.array([[1, 0], [0, 1], [0.8, 0.6], [0.6, 0.8]])
centroids = np.array([[1, 0], [0, 1], [-1, 0]])
lists = build_lists(vectors, centroids)
query = np.array([1, 0])
print(ivf_search(query, vectors, centroids, lists, nprobe=1))
print(ivf_search(query, vectors, centroids, lists, nprobe=3))
EOF
```

```text
[(0, 1.0), (2, 0.8)]
[(0, 1.0), (2, 0.8), (3, 0.6), (1, 0.0)]
```

The first line holds only the two vectors of the open list, with their rows in the whole matrix. If it says `(1, 0.8)`, you
returned a position in place of a row. The second line is the brute-force answer. When both are right, press **Check**. Then
measure your index on 100,000 vectors:

```bash run
cd /workspace/05-ivf && python ivf_bench.py
```
:::

:::step{type=try title="Recall against speed"}
`ivf_bench.py` builds IVF over 100,000 vectors and asks 50 questions. These are **synthetic** vectors from
`fake_embeddings` (the same generator as chapter 3's benchmark: grouped around topics, shaped like real embeddings),
because the sanctuary's own documents are far too few to need an index. Real data gives different numbers, so read the
results as the **shape** of the trade, not as fixed values.

For every question, the script finds the true 10 nearest neighbours by brute force and counts how many of them the index
returned too. The average over the 50 questions is the recall:

```text
brute force: recall 100%, 4.08 ms a query

trained 316 lists in 2.7 s; sizes from 155 to 483

nprobe   1: recall   52%,   0.08 ms a query, searches  0.3% of the lists
nprobe   4: recall   74%,   0.25 ms a query, searches  1.3% of the lists
nprobe  16: recall   92%,   1.06 ms a query, searches  5.1% of the lists
nprobe  64: recall  100%,   5.01 ms a query, searches 20.3% of the lists
```

The recall is the same on every run. The times were measured on the lab machine, and yours will differ a little. The
script rounds recall to whole percents. Measured more precisely, nprobe 64 is **99.6%**: very close, but not exactly the
brute-force answer.

Read it as a trade:

| nprobe | Recall | Time | Compared with brute force (4.08 ms) |
|---|---|---|---|
| 1 | 52% | 0.08 ms | about 50 times faster, but about half the true neighbours missed |
| 4 | 74% | 0.25 ms | about 16 times faster |
| 16 | **92%** | **1.06 ms** | about 4 times faster, about 9 of 10 true neighbours |
| 64 | 99.6% | 5.01 ms | **slower** than brute force |

Two surprises worth remembering:

1. **Opening 0.3% of the lists still finds half the right answers.** Nearest neighbours mostly live in the same cell as
   the question.
2. **At nprobe 64, IVF is slower than brute force**, while it scores only about a fifth of the vectors. Gathering
   about 20,000 scattered rows from 64 lists costs more than reading one matrix that sits in one piece of memory. In
   Python with NumPy, this index only pays off at small nprobe; FAISS's C++ version avoids the copying.

The list sizes (155 to 483 vectors) also show that k-means does not make equal groups: a list in a crowded region holds
three times as many vectors as one in a quiet region.

Training is not free either. It took 2.7 seconds here, and when many new vectors arrive that look different from the old
ones, the centroids no longer fit, the lists become uneven, and the index has to be trained again.
:::

:::step{type=history title="Cells, centres and inverted files"}
:::before{title="Look everywhere"}
Before indexes for vectors, finding the nearest of a million points meant computing a million distances, every time.
:::

The geometry is more than a century old. In **1908** the Ukrainian mathematician **Georgy Voronoy** published his study
of how space divides into cells around a set of points, each cell holding the places closer to its point than to any
other. Those are exactly the cells your k-means centroids make: every IVF list is the contents of one Voronoi cell.

Stuart Lloyd at Bell Labs described the k-means procedure in **1957**, though it was published only in **1982**, and
James MacQueen gave it its name in **1967**. The **inverted file** is the classic data structure of text search engines,
mapping each word to the documents that contain it. In **2003** Josef Sivic and Andrew Zisserman used clusters of image
features as "visual words" in an inverted file to search the frames of films ("Video Google"). In **2011** Hervé Jégou,
Matthijs Douze and Cordelia Schmid combined the inverted file with compressed vectors to search billions of vectors, and
their work grew into **FAISS**, which Facebook released in **2017**.

:::solved
**Search a fraction, keep most of the answer.** A few hundred centroid comparisons decide where to look; most of the
collection is never touched.
:::

:::timeline
- **1908** Voronoy's cells.
- **1957** Lloyd's k-means (published 1982).
- **2003** Inverted files for images ("Video Google").
- **2011** IVF with compressed vectors, for billions of vectors.
- **2017** FAISS released.
:::

This is the mathematician whose cells your index is built from. Every list you filed in this chapter holds the vectors of one
of his cells.

:::photo{src="/lesson-images/rag/voronoy.webp" alt="Black and white portrait of Georgy Voronoy, a man with short hair, round glasses and a beard" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AGeorgy_Voronoy.jpg"}
Georgy Voronoy (1868 to 1908).
:::
:::

:::step{type=predict title="Guess first"}
:::question
You double the number of lists to 632 and keep nprobe at 16. What happens to recall and speed?
:::
- [x] The search gets faster, and the recall drops a little
- [ ] The search gets slower, because there are twice as many lists to look through
- [ ] Nothing changes, because nprobe alone decides how much is searched
:::explain
More, smaller cells make each probe cheaper: each list holds about half as many vectors. They also put each question closer to
a border. We measured it on the same synthetic data: 2,500 candidates a question instead of 5,100, about half the work, and a
recall of 90% instead of 92%. With more lists you need a larger nprobe for the same recall.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does IVF miss some true neighbours at small nprobe?
:::
- [ ] k-means starts at random, so the lists change from question to question
- [x] A neighbour can sit just across a cell border, in a list that stayed closed
- [ ] The candidates are scored with rounded numbers, so some of them lose their place to others
:::explain
The lists are built once and stay the same, and the candidates are scored exactly. What is approximate is **which** vectors
become candidates.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a recall of 92% at k = 10 mean?
:::
- [ ] 92% of the questions got a correct answer, and 8% got a wrong one
- [ ] The search takes 92% less time than brute force for the same 10 results
- [x] On average, 9.2 of the true 10 nearest vectors were found
:::explain
Recall measures the index against brute force, not whether the answer helps the user. Chapter 12 measures that.
:::
:::

:::step{type=deep-dive title="Go deeper: IVF in real systems"}
**pgvector's `ivfflat`** is this chapter's index inside Postgres: you choose `lists` when you create the index, and
`ivfflat.probes` (its nprobe) for each query. Without a setting, pgvector 1.0 (December 2026) opens the square root of the
number of lists. Its documentation suggests building the index **after** loading the data, because the centroids are trained
on whatever is in the table at that moment.

**FAISS** offers `IndexIVFFlat` and, for billions of vectors, `IndexIVFPQ`, which also compresses the vectors in each list
(chapter 7's idea).

**When to choose IVF.** It needs little extra memory (just the centroids and the lists) and builds quickly. HNSW (chapter
6) is usually faster at the same recall, but it needs more memory and takes longer to build. Many very large systems use
IVF for that reason.
:::

:::step{type=recap}
You can now:

- explain approximate nearest neighbour search: a little recall for a lot of speed;
- find centroids with k-means and file every vector in an inverted list;
- search only the nprobe nearest lists, and translate candidate positions back to rows;
- measure recall against brute force, and read the trade between speed and recall.

Next, chapter 6: HNSW, the graph index that Qdrant, Weaviate and Elasticsearch use.

:::photo{src="/lesson-images/rag/rag-05-notes.webp" alt="Handwritten notes about IVF: IVF files every vector under its nearest centroid. A question searches only the nprobe closest lists. More probes: higher recall, slower search. Recall: the share of the true neighbours found. Misses happen just across a cell border. Measure recall on your own data." ai="true"}
One page of notes for this chapter.
:::
:::

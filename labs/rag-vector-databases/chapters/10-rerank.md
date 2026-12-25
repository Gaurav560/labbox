:::step{type=story title="A second, careful reading"}
Look at how every search so far has worked. Each chunk was turned into a vector **before** anyone asked anything. The
question was turned into a vector on its own. Then the two vectors were compared. The model that made the chunk's vector
never saw the question: it had to squeeze everything the chunk might ever be asked about into one fixed list of numbers
(384 of them with bge-small).

That is why the "jeep" question went wrong in chapter 9, and why in chapter 3 the big-cat question scored FM-4.2, the
right section, only a little above "Finding a dead animal" (0.595 against 0.565). The search was fast because each side
was read alone.

There is a slower, more careful way: give a model the question **and** a chunk **together**, let it read both, and ask
for one number: how well does this chunk answer this question? Doing that for every chunk is slow. Fieldbook has only 55
chunks, and reading them all with one question takes about a second here. A million chunks would take hours, for every single
question. But for the 20 candidates that hybrid search already found, it is affordable. This two-step pattern, a fast wide
search followed by a slow careful judge, is called **reranking**.

:::mission
Rerank hybrid search's candidates with a cross-encoder, then build the two-stage pipeline Fieldbook will use from now on,
and measure what the extra care costs in time.
:::
:::

:::step{type=concept title="Bi-encoder and cross-encoder" file="10-rerank/fieldbook.py" line="338-342"}
Two kinds of model, two ways to compare a question with a text:

| | Bi-encoder (chapters 2 to 9) | Cross-encoder (this chapter) |
|---|---|---|
| reads | the question alone, the chunk alone | the question and the chunk **together** |
| reads at most | 512 tokens (about 380 words) of a text | 512 tokens of the question and the chunk **together** |
| outputs | one vector for each | one relevance score for the pair |
| work on the chunks | done once, ahead of time | done again for every question |
| time to compare | about a microsecond, once the vectors exist | about 25 ms per pair, measured on this lab's 2 CPUs |
| quality | good | usually better: it sees which words of the chunk answer which words of the question |

"Bi" means two: the two texts are encoded separately. "Cross" means the two texts are read across each other, in one
pass.

Fieldbook's cross-encoder is **ms-marco-MiniLM-L-6-v2**. Its name says what it is:

- **MiniLM** is a small **transformer**, the kind of neural network behind today's language models. A transformer is
  built from **layers**, steps that each refine the model's reading of the text; **L-6** means this one has 6 of them
  (bge-small has 12, large models have dozens).
- **ms-marco** is what it learned from: MS MARCO, a collection of about half a million real web search questions, each
  with passages that people marked as answering it.

It is already in your lab machine, so it runs offline.

**Its scores are not cosines.** They are plain numbers with no fixed range, where higher means more relevant. On
Fieldbook's 26 test questions we measured: right chunks scored about 4 in the middle (9 in 10 above -1.9), wrong chunks
about -11 (9 in 10 below -7). But a score is most useful **compared with the other candidates for the same question**:
in the jeep question below, the right chunk scores only -6.6, and it is still the best of the 20.

`reranker().rerank(question, texts)` gives one score per text, in the same order as the texts. It hands them out one by one,
like the generator in chapter 2, and `list(...)` collects them. `reranker()` loads the model once and keeps it
(`@lru_cache`). Loading takes a fraction of a second, or a few seconds when the file has to come from the disk for the first
time.

**A long text is cut off, without a warning.** We asked "What do I do if I meet a tiger?" about three texts:

| Text | Words | Score |
|---|---|---|
| FM-4.2 "Meeting a tiger" alone | 69 | 9.0 |
| the same section, then six other sections of the manual | 533 | 5.3 |
| the six other sections, then FM-4.2 | 533 | -10.8 |

In the second text the other sections blur the answer a little. In the third the model never got as far as the answer, because it
stood behind the 512th token: the six other sections without FM-4.2 score exactly the same, -10.8. Fieldbook's chunks have at
most 98 words with their title, so they fit. If your own documents are longer, cut them into chunks first. Otherwise the right
text loses, and nothing tells you why.

**From scores to an order.** Here are four camera photos, each with a number that says how sharp it is, and the two sharpest
are wanted:

```python
>>> scores = [2.5, -1.0, 7.5, 0.5]                      # one score for each of four camera photos
>>> order = np.argsort(scores)[::-1]                    # argsort gives the lowest first, [::-1] turns it around
>>> order
array([2, 0, 3, 1])
>>> order[:2]                                           # the two best
array([2, 0])
>>> photo = {"file": "IMG_2", "camera": "CT-104"}
>>> dict(photo, sharp=7.5)                              # a new dict with one key more
{'file': 'IMG_2', 'camera': 'CT-104', 'sharp': 7.5}
>>> photo                                               # the old one is as it was
{'file': 'IMG_2', 'camera': 'CT-104'}
```
:::

:::step{type=task task=rerank title="Your turn: score question and chunk together" file="10-rerank/fieldbook.py" line="345-350"}
**The goal:** `rerank(question, chunks, top_n=5)` lets the cross-encoder read the question with every chunk, and returns a list
of the chunks it likes best.

What must hold:

| What | How |
|---|---|
| order | the highest score first |
| how many | `top_n`, or all of them if there are fewer |
| what each result is | the chunk with one key more: `"rerank"`, its score as an ordinary `float` |
| what the model reads | `chunk_text(c)` of each chunk: its title and its text, the same words that were embedded |
| the chunks you were given | unchanged, and their list still in its old order |

The last line matters more than it looks. The index keeps its chunks for the next question. If you write the score into the
chunk itself, the chunks in the index carry this question's scores from then on. So return copies.

Look at your best results before you trust them. With the order the wrong way round you would keep the five **worst** chunks,
and nothing would stop with an error.

Write it in `10-rerank/fieldbook.py`. Then let the model read all 55 chunks with one question, and print the best three:

```bash run
cd /workspace/10-rerank
python - <<'EOF'
from fieldbook import load_corpus, rerank
for chunk in rerank("Who is allowed into the core zone?", load_corpus(), top_n=3):
    print(round(chunk["rerank"], 1), chunk["id"], chunk["title"])
EOF
```

```text
7.0 FM-6.4 Research permits
4.0 FM-1.1 The three zones
-1.2 FM-9.2 Radios and phones
```

Two chunks about entering the core zone, well ahead of the rest. When yours are the same, press **Check**.
:::

:::step{type=history title="Reading the question and the passage together"}
:::before{title="One vector per passage"}
Search systems compared representations made ahead of time: word counts, then embeddings. Fast, but each passage was
represented without knowing the question.
:::

In **2016** Microsoft released **MS MARCO**, a dataset of real Bing search questions with passages that people marked as
answering them, big enough to train neural rankers. In **2018** Google published **BERT**, a transformer that can read two
texts side by side. In **2019** Rodrigo Nogueira and Kyunghyun Cho fed BERT a question and a passage together and asked
for one number; on MS MARCO it beat the previous best result by 27% (relative, on the leaderboard's main measure).

In **2020** Microsoft's **MiniLM** showed how to train a small transformer to copy a large one, and small cross-encoders
trained this way became fast enough for an ordinary CPU. From **2023**, hosted reranking services (Cohere's, for example)
made "retrieve, then rerank" a standard part of RAG.

:::solved
**Precision where it counts.** The fast search only has to put the right chunk somewhere in the top 20; the careful
reader puts it first.
:::

:::timeline
- **2016** MS MARCO: real questions, judged passages.
- **2018** BERT reads two texts together.
- **2019** BERT as a reranker (Nogueira and Cho).
- **2020** MiniLM: small transformers that copy big ones.
- **2023** Hosted reranking becomes a standard RAG step.
:::
:::

:::step{type=concept title="Two stages" file="10-rerank/fieldbook.py" line="353-357"}
Put the two together:

```text
question
   |
   v
stage 1: hybrid search over every chunk      fast, wide:    20 candidates
   |
   v
stage 2: cross-encoder over 20 candidates    slow, careful: the best 5
```

:::diagram{name="rag-two-stage"}
The real jeep question. Hybrid search, which lost FM-6.2 in chapter 9, still has it 8th among its 20 candidates; the
cross-encoder reads all 20 with the question and puts FM-6.2 first.
:::

Stage 1 only has to get the right chunk **into** the 20; stage 2 has to put it **first**. Each stage does what it is good at.

`first` and `final` are the two dials. More candidates catch more, and cost more reranking time: about 25 ms each here.
One limit of this lab's `hybrid()`: it fuses dense search's top 20 with BM25's top 20, so it can never return more than
40 candidates (for the 26 test questions, at most 35).
:::

:::step{type=task task=two_stage title="Your turn: wide, then careful" file="10-rerank/fieldbook.py" line="353-357"}
**The goal:** `two_stage(question, index, first=20, final=5)` is the search that Fieldbook uses from now on: wide and fast first, then
slow and careful. `index` is an `Index` from chapter 9.

| Stage | What must hold |
|---|---|
| wide | hybrid search over `index` names the `first` best candidates, and the cross-encoder reads all of these and no others |
| careful | the `final` chunks that it likes best come back, the best one first, each with its `"rerank"` score |

A slip in this function stops nothing and prints nothing. If the two numbers change places, for example, only 5 candidates are ever
read, and a right chunk in 8th place is lost without a word. So look at what comes out.

This one is short, and every part of it is in the file already. Write it in `10-rerank/fieldbook.py`. Then ask three questions, each
first with hybrid search alone and then with your `two_stage`:

```bash run
cd /workspace/10-rerank && python rerank_demo.py
```

Look at the last question, the one about the jeep. Hybrid search alone does not have FM-6.2 in its top 5. Your `two_stage` must
put it first, with a score of -6.6. If it does, press **Check**. The next step goes through the whole output.
:::

:::step{type=try title="The careful reader at work"}
This is what `rerank_demo.py` prints:

```text
A night patrol cannot reach base on the radio. What happens?
  hybrid top 5:    ['FM-9.2', 'R-0403', 'FM-2.2', 'FM-1.3', 'R-0408']
  two_stage top 5: ['FM-2.2 (3.7)', 'R-0403 (3.1)', 'FM-9.2 (2.1)', 'FM-1.3 (-0.9)', 'FM-3.3 (-3.5)']
  hybrid search took 8 ms, both stages together 429 ms

Who is allowed into the core zone?
  hybrid top 5:    ['FM-1.1', 'FM-6.4', 'FM-2.1', 'FM-6.2', 'FM-9.2']
  two_stage top 5: ['FM-6.4 (7.0)', 'FM-1.1 (4.0)', 'FM-9.2 (-1.2)', 'FM-2.1 (-2.2)', 'FM-6.2 (-8.9)']
  hybrid search took 6 ms, both stages together 462 ms

Can tourists get out of the jeep to take photos?
  hybrid top 5:    ['FM-1.2', 'R-0305', 'FM-2.2', 'FM-3.3', 'FM-6.4']
  two_stage top 5: ['FM-6.2 (-6.6)', 'R-0305 (-6.8)', 'FM-6.3 (-10.5)', 'R-0310 (-10.6)', 'FM-6.5 (-10.6)']
  hybrid search took 6 ms, both stages together 564 ms
```

The ids and scores will be the same on your machine; the times will differ a little.

1. **The night patrol.** Hybrid search put FM-9.2 (radios and phones) first. The reranker prefers **FM-2.2 Night
   patrols**, which says exactly what happens when a night patrol misses two check-ins, then R-0403, the night a patrol
   pair missed two check-ins because its radio battery failed. Both answer this question better.
2. **The core zone.** FM-6.4 (research permits allow entry into the core zone) moves above FM-1.1 (the zone
   definitions). Either can answer. Notice the gap in the scores: 7.0 and 4.0, then -1.2 and below. The reranker is sure
   about two chunks and not the rest.
3. **The jeep, repaired.** FM-6.2 Visitor rules, lost by fusion in chapter 9, was still among the 20 candidates (8th),
   and the reranker puts it back on top. Its score is low (-6.6): the question and the section share almost no words, and
   this small model leans on shared words. But -6.6 is the highest of the 20, and ranking only needs the order.

**The price.** The last line of each block has the two times. Hybrid search alone took 6 to 8 ms. Both stages together took about
half a second, and nearly all of that is the cross-encoder reading 20 chunks: roughly 25 ms a chunk on the lab machine's 2 CPUs.
So the careful reading costs far more than everything else in the search. For a ranger asking a question on a phone, half a
second is fine; for a search box that updates with every letter you type, it is too slow. Chapter 12 measures the gain on all 26
questions, so you can decide whether it is worth it.
:::

:::step{type=predict title="Guess first"}
:::question
You raise `first` from 20 to 30. What happens?
:::
- [ ] Nothing changes, because the reranker returns only the best 5 anyway
- [ ] It gets faster, because fewer chunks are left for the second stage
- [x] Reranking takes about 1.5 times as long, and may find more
:::explain
Reranking time grows with the number of candidates: 30 instead of 20 is about 1.5 times the work. In return, a right chunk
that the fused list ranked 21st to 30th is now read too. Raising `first` much further does nothing in this lab: `hybrid()`
never returns more than 40 candidates (dense top 20 plus BM25 top 20).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why can the chunks' vectors be computed ahead of time, but not the cross-encoder's scores?
:::
- [ ] Because its scores would take up far more memory than the vectors
- [x] Because every score depends on the question, and that is not known yet
- [ ] Because the model gives slightly different scores each time it is loaded
:::explain
That is the whole trade: computed ahead means fast, reading both together means more accurate. (The same question and the same
chunk get the same score every time, as you saw above.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In a two-stage search, what must stage 1 be good at?
:::
- [x] Getting the right chunk anywhere into its candidates
- [ ] Putting the right chunk in first place, so that stage 2 only confirms it
- [ ] Giving scores that can be compared with the scores of stage 2
:::explain
Stage 1 is judged by how often the right chunk is among its candidates, stage 2 by how often it comes first. Chapter 12
turns such questions into numbers.
:::
:::

:::step{type=deep-dive title="Go deeper: reranking in production"}
**Hardware.** A GPU (graphics processor) runs these models much faster. The model's documentation (from the
sentence-transformers project) lists about 1,800 passages a second for this model on one data-centre GPU, an Nvidia
V100. On CPUs, keep `first` small (10 to 30) or use a smaller model.

**The software counts too.** This lab first used version 0.9 of fastembed, the library that runs the model. With it, reranking
20 chunks took 1.4 seconds at best on the same 2 CPUs, about three times as long as now, and more when the computer was busy.
Version 0.10 (December 2026) starts only as many threads as the machine may use, and puts texts of similar length together. The
model and its scores did not change. So when a model is slow, look at how it is run before you buy hardware.

**Bigger rerankers.** BAAI's bge-reranker models and hosted reranking APIs are slower and often better, and some handle
many languages. Language models themselves can rerank ("which of these passages answers the question?"), at a much
higher price per question.

**Late interaction.** ColBERT (2020) keeps one vector per word piece of every chunk and compares them piece by piece when
the question arrives: a middle way between bi-encoders and cross-encoders. Qdrant, Vespa and Weaviate can store such
multi-vectors.

**Caching.** Rangers ask the same questions again and again. Storing the final answer for a question (after lower-casing
it and trimming spaces) saves both the reranking and the model call the next time.
:::

:::step{type=recap}
You can now:

- explain the difference between a bi-encoder and a cross-encoder;
- rerank candidates by scoring the question and each chunk together;
- build a two-stage retriever: hybrid search for candidates, reranking for the order;
- weigh reranking's gain in quality against its cost in time (about 25 ms a candidate on this lab's 2 CPUs).

Next, chapter 11: turning the best chunks into an answer that cites its sources, or honestly says it found nothing.

:::photo{src="/lesson-images/rag/rag-10-notes.webp" alt="Handwritten notes about reranking: A bi-encoder turns each text into its own vector. A cross-encoder reads the question and a chunk together. Stage one is fast and wide; stage two is slow and careful. Stage one only has to get the answer into the candidates. Compare rerank scores within one question, not across. Here, each candidate cost about 70 ms on two CPUs." ai="true"}
One page of notes for this chapter. (Its 70 ms a candidate were measured with the older library. Now it is about 25 ms.)
:::
:::

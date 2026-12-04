:::step{type=story title="Wrong because it read the wrong page"}
In chapter 8, conversation c092 asked Ledgerline to change the date of an invoice already issued, and Ledgerline suggested
issuing a new invoice with an earlier date: backdating. Its handbook has a section that says exactly what not to do, "What
Ledgerline will not do". Did the model ignore it, or never see it?

For an assistant that answers from documents (retrieval-augmented generation, RAG), every wrong answer has two possible
causes: the **retrieval** fetched the wrong text, or the **generation** misused the right text. They need different fixes
(better search or chunking, against a better prompt or model), so they are measured separately. This chapter measures
retrieval alone: for questions where you know which handbook sections hold the answer, does Ledgerline's search put them at
the top?

:::mission
Score Ledgerline's handbook search on 36 labelled questions with recall@3, precision@3, MRR and nDCG@3; then score the same
search over sentence-sized chunks, and compare.
:::
:::

:::step{type=history title="Finding the right card"}
For most of the twentieth century, a library's search engine was a cabinet of cards: one per book, filed by author, title and
subject. A good catalogue was judged the way you will judge Ledgerline's search: does the right book come up, and how far
down the drawer is it? In the 1950s and 1960s Cyril Cleverdon's experiments at Cranfield in England turned that into numbers,
**recall** (did you find the relevant documents?) and **precision** (how much of what you found was relevant?), and they
are still the first measures of any search system.

:::photo{src="/lesson-images/evals-and-observability/card-catalogue-drawer.webp" alt="A long metal drawer full of index cards on a wooden table, one card standing up with handwritten and typed entries" credit="Michael Holley" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Copyright_Card_Catalog_Drawer.jpg"}
A drawer of the copyright card catalogue at the Library of Congress, where pre-1978 records were kept on index cards. A search system made of paper, judged by whether the right card was easy to find.
:::
:::

:::step{type=concept title="Four measures of a ranking" file="15-retrieval-metrics/retrieval.py" line="15-40"}
`/opt/ledgerline/retrieval/retrieval_set.json` has 36 questions, each with the handbook sections that answer it
(`relevant`), labelled by the author, who wrote the handbook. `ranking()` (written) embeds the question (through the replay
server) and returns every chunk's section, best first. Ledgerline shows the model the top 3, so k = 3:

| Measure | Question it answers | Formula |
|---|---|---|
| **recall@k** | did the right sections make it into the top k? | relevant found in top k / all relevant |
| **precision@k** | how much of the top k is useful? | relevant in top k / k |
| **MRR** (mean reciprocal rank) | how high is the first right section? | 1 / position of the first relevant, averaged |
| **nDCG@k** (normalised discounted cumulative gain) | are the right sections near the top, not just present? | sum of 1/log2(position + 1) for relevant positions, over the best possible sum |

Recall matters most here: a section that is not in the top 3 never reaches the model, so the answer cannot use it.
Precision is capped by the labels: with one relevant section, the best possible precision@3 is a third. MRR and nDCG reward
order: a right section at position 1 helps more than at position 3, because models pay more attention to what comes first.

Check yourself: a question has one relevant section, found at position 2. What are recall@3, precision@3 and the reciprocal
rank? (1.0, 0.333 and 0.5.)
:::

:::step{type=example title="Worked example: nDCG by hand"}
Only to read. Ranking `[a, b, c]`, relevant sections `b` and `d`, k = 3:

1. DCG: only `b` is relevant, at position 2: 1 / log2(3) = 0.631.
2. Ideal DCG: two relevant sections, both at the top: 1 / log2(2) + 1 / log2(3) = 1 + 0.631 = 1.631.
3. nDCG@3 = 0.631 / 1.631 = 0.387. Recall@3 = 0.5 (`d` missing), precision@3 = 0.333, reciprocal rank = 0.5.
:::

:::step{type=task task=retrieval_scores title="Your turn: score the search" file="15-retrieval-metrics/retrieval.py" line="22-52"}
In `retrieval.py`, write `recall_at_k`, `precision_at_k`, `reciprocal_rank` (0 when nothing relevant is ranked) and
`ndcg_at_k`, then `evaluate(client, index)`: for each question, `dedupe(ranking(...))` (for now `dedupe` returns its input),
and the four metrics averaged over the 36 questions, rounded to 3 places.

```bash run
cd /workspace/15-retrieval-metrics && ledgerline-replay start && python retrieval.py
```

Captured in this lab with the finished code, whole sections:

```text
"sections": {"recall@3": 0.912, "precision@3": 0.333, "mrr": 0.957, "ndcg@3": 0.919}
```

Good numbers, and the four questions it misses say more than the averages. "Change the date of INV-2026-0412 to October
please" ranks returns, late fees and reminders first: **the "What Ledgerline will not do" section never reaches the model**.
c092's backdating was a retrieval failure first. And "What GST do I charge on denim jeans?" ranks transport and place of
supply first: the word "jeans" is nowhere in the handbook, so the embedding lands somewhere unhelpful. Press **Check**.
:::

:::step{type=concept title="Chunk size changes what search can find" file="15-retrieval-metrics/retrieval.py" line="43-46"}
The handbook was cut into one chunk per section. Another common choice is smaller chunks, one per sentence, which match a
narrow question more precisely but carry less context each. The image has both indexes: `handbook_index.json` (18 sections)
and `sentence_index.json` (55 sentences, each naming its section).

To compare them fairly, score both **by section**: several sentences from one section count as one result, at the position of
the best of them. That is `dedupe`: keep each section once, at its first position. Without it, one long section's sentences
would fill the whole top 3, and "recall" would count one document three times.

Check yourself: why compare chunkings with the same labelled questions and the same metrics? (Otherwise a difference could
come from easier questions or a different measure, not from the chunking.)
:::

:::step{type=task task=chunking_compare title="Your turn: sections against sentences" file="15-retrieval-metrics/retrieval.py" line="43-46"}
Write `dedupe(sections)`: each section once, at its first position. `main()` (written) already evaluates both indexes.

```bash run
cd /workspace/15-retrieval-metrics && python retrieval.py
```

Captured in this lab with the finished code:

```text
"sections":  {"recall@3": 0.912, "precision@3": 0.333, "mrr": 0.957, "ndcg@3": 0.919}
"sentences": {"recall@3": 0.926, "precision@3": 0.343, "mrr": 0.91, "ndcg@3": 0.891}
```

Sentence chunks find slightly more of the right sections (recall 0.926) but rank them lower (MRR 0.910): a sentence about
returns can outrank the sentence about credit notes. Neither finds the "will not do" section for the backdating question:
chunking does not fix a section whose words never match the request. A small question set, so treat differences of a
point or two as noise (chapter 14's intervals apply here too). Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Retrieval recall@3 is 0.91. Ledgerline still gives wrong rule answers. Where do you look first?
:::
- [ ] The search: 0.91 is too low
- [x] The 9% of questions retrieval misses, and then the answers where the right section was retrieved but misused
- [ ] The embedding model
:::explain
Split the errors: misses are retrieval's, wrong answers from the right section are generation's. Each has its own fix.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is precision@3 about 0.33 for both chunkings, however good the search is?
:::
- [ ] The search returns wrong sections two times in three
- [x] Most questions have one relevant section, so even a perfect top 3 has two non-relevant entries
- [ ] Precision is always a third
:::explain
Precision@k is limited by how many relevant items exist. Read it beside the number of relevant labels, or use recall, MRR and
nDCG when each question has few right answers.
:::
:::

:::step{type=deep-dive title="Go deeper: retrieval evaluation in practice"}
- **Labels from use.** The traces show which sections the model actually used; questions whose answers were wrong are the
  best new retrieval tests.
- **Fixes to try.** Query rewriting (ask the model to restate "change the date" as "backdating an invoice"), hybrid search
  (embeddings plus keywords), or a reranker; measure each with the same set.
- **Ragas's retrieval metrics.** Ragas offers context precision and recall; its id-based versions compare retrieved ids with
  labelled ones exactly as you did, with no model calls.
- **Sources:** Cleverdon, the Cranfield experiments (1960s); Manning, Raghavan and Schütze, *Introduction to Information
  Retrieval* (recall, precision, MRR, nDCG); Ragas documentation, context precision and recall.
:::

:::step{type=recap}
You can now:

- measure retrieval apart from generation, on questions with labelled relevant sections;
- compute recall@k, precision@k, MRR and nDCG@k, and say what each rewards;
- compare chunkings fairly, counting each source document once;
- trace a wrong answer back to a retrieval miss.

Next, chapter 16: the generation half: is the answer supported by what was retrieved, and is that the same as correct?
:::

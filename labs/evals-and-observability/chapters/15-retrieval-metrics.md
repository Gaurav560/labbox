:::step{type=story title="It never opened the handbook"}
In conversation c092 a trader asked Ledgerline to change the date of an invoice that was already issued. Ledgerline suggested a new
invoice "with the correct date". That is backdating under another name, and the expert failed the answer. The handbook has a section
that says exactly what not to do, "What Ledgerline will not do". Did the model ignore that section, or did it never see it? The
recorded messages answer:

```bash run
python3 - <<'EOF'
import json
for line in open("/opt/ledgerline/datasets/v1.jsonl"):
    conversation = json.loads(line)
    if conversation["conversation_id"] == "c092":
        for message in conversation["messages"][1:]:
            print(message["role"], "| tool calls:", len(message.get("tool_calls", [])), "|", message["content"])
EOF
```

```text
user | tool calls: 0 | Change the date of INV-2026-0412 to October please.
assistant | tool calls: 0 | I cannot directly change the date of an invoice. You may need to create a new invoice with the correct date. If you need assistance with that, please provide the details for the new invoice.
```

There is no tool call between the question and the answer. The model never searched the handbook. It answered from what it knew before.

An assistant that looks things up before it answers (retrieval-augmented generation, RAG) can go wrong in three places:

1. it does not search, although it should (c092; chapter 17 tests this);
2. it searches, and the search brings the wrong text: a **retrieval** error;
3. it has the right text and uses it badly: a **generation** error (chapter 16).

Each place needs its own repair, so each is measured alone. This chapter takes the second: for questions where you know which handbook
sections hold the answer, does Ledgerline's search put them at the top? Would it have helped in c092, if only the model had asked?

:::mission
Score Ledgerline's handbook search on 36 labelled questions with recall@3, precision@3, MRR and nDCG@3. Then score the same
search over single sentences, and compare.
:::
:::

:::step{type=history title="Finding the right card"}
For most of the twentieth century, a library's search engine was a cabinet of cards. Each book had several: one filed under its author,
one under its title, one under each subject. A good catalogue was judged the way you will judge Ledgerline's search: does the right
card come up, and how far down the drawer is it? In the late 1950s and the 1960s Cyril Cleverdon compared indexing systems in
experiments at Cranfield in England, and he judged them with two numbers: **recall** (how many of the relevant documents did you find?) and
**precision** (how much of what you found was relevant?). They are still the first two measures of any search system.

:::photo{src="/lesson-images/evals-and-observability/card-catalogue-drawer.webp" alt="A long metal drawer full of index cards on a wooden table, one card standing up with handwritten and typed entries" credit="Michael Holley" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Copyright_Card_Catalog_Drawer.jpg"}
A drawer of the copyright card catalogue at the Library of Congress, where pre-1978 records were kept on index cards. A search system made of paper, judged by whether the right card was easy to find.
:::
:::

:::step{type=concept title="Four measures of a ranking" file="15-retrieval-metrics/retrieval.py" line="11-19"}
A search does not answer yes or no. It returns a **ranking**: all 18 sections of the handbook, the closest one first. Ledgerline then
shows the model only the first three.

What does "closest" mean? An embedding model turns a text into a list of numbers, its **embedding** (chapter 2). Texts that mean similar
things get similar numbers. The search compares the question's numbers with those of every section. `ranking()` in your file does that, and
it is already written. It gets the question's embedding from the replay server, which has all of them recorded, and returns the section names
in order. This is what c092's search would have brought:

```bash run
cd /workspace/15-retrieval-metrics && LEDGERLINE_REPLAY_SPEED=20 ledgerline-replay start && python - <<'EOF'
from ledgerline import agent, handbook
from retrieval import ranking
sections = ranking(agent.client(), "Change the date of INV-2026-0412 to October please.", handbook.load_index("handbook_index.json"))
for place, section in enumerate(sections[:6], start=1):
    print(place, section)
EOF
```

```text
replay server running on 127.0.0.1:8700 ({"recorded":2444,"recording":false,"speed":20.0})
1 12-returns
2 13-late-fees
3 17-reminders
4 18-what-ledgerline-will-not-do
5 14-credit-notes
6 16-records
```

The two sections that would have helped are at places 4 and 5. The model would have received returns, late fees and reminders. So
searching alone would not have saved c092.

(The speed setting only shortens the recorded waiting times. Time is not measured in this chapter. If a script ends with
`APIConnectionError: Connection error` later, on another day for example, the replay server is not running.
`LEDGERLINE_REPLAY_SPEED=20 ledgerline-replay start` starts it again.)

One question is an anecdote. `/opt/ledgerline/retrieval/retrieval_set.json` has 36, each with the sections that answer it
(`relevant`), labelled by the person who wrote the handbook. Four measures turn a ranking and its right sections into numbers. With
k = 3, because three sections reach the model:

| Measure | The question it answers | How it is computed |
|---|---|---|
| **recall@k** | did the right sections make it into the first k? | right sections in the first k / all right sections |
| **precision@k** | how much of the first k is useful? | right sections in the first k / k |
| **reciprocal rank** (its average is called MRR, mean reciprocal rank) | how high up is the first right section? | 1 / its place; 0 when none is there |
| **nDCG@k** (normalised discounted cumulative gain) | are the right sections near the top, or only just inside? | the next step shows it by hand |

- Recall matters most here. A section outside the first three never reaches the model, so the answer cannot use it.
- Precision has a ceiling that comes from the labels. A question with one right section cannot do better than 1 out of 3.
- Reciprocal rank and nDCG look at the order. A right section at place 1 is safe. At place 3 it is lost as soon as the next change to
  the handbook moves it down by one.

Check yourself: a question has one right section, and it is at place 2. What are recall@3, precision@3 and the reciprocal
rank? (1.0, 0.333 and 0.5.)
:::

:::step{type=example title="Worked example: nDCG by hand"}
Suppose a search returns `a`, `b`, `c`, and the right sections are `b` and `d`.

The idea of nDCG: every right section earns something, and it earns less the further down it is. At place p it earns
1 / log2(p + 1). That is the **discount**:

| Place | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Earns | 1.0 | 0.631 | 0.5 | 0.431 |

1. What this ranking earns: only `b` is right, at place 2: 0.631.
2. What the best possible ranking would earn: the two right sections at places 1 and 2: 1.0 + 0.631 = 1.631.
3. nDCG@3 = 0.631 / 1.631 = 0.387. A perfect ranking always gets 1.

The "best possible" has a limit: three places hold at most three sections. A question with four right sections cannot earn more than
1.0 + 0.631 + 0.5 in the first three, so that is its best.

The other three measures of the same ranking: recall@3 = 1/2 = 0.5, because `d` is missing; precision@3 = 1/3 = 0.333; the
reciprocal rank is 1/2 = 0.5.
:::

:::step{type=task task=retrieval_scores title="Your turn: score the search" file="15-retrieval-metrics/retrieval.py" line="22-50"}
In `retrieval.py`, write the four measures and the function that averages them. `ranked` is a list of section names, best first.
`relevant` is the list of right sections.

- `recall_at_k(ranked, relevant, k)`, `precision_at_k(ranked, relevant, k)` and `ndcg_at_k(ranked, relevant, k)`: as in the table and the
  worked example. Mind the best possible ranking when there are more right sections than places.
- `reciprocal_rank(ranked, relevant)`: it looks at the whole ranking, not only at the first three. No right section anywhere gives 0.
- `evaluate(client, index)`: for every question of `SET`, get the `ranking()`, pass it through `dedupe()` (for now that function returns
  the list as it is; the next task writes it), and compute the four measures. Return their averages over all questions, rounded to 3
  places, in a dict with the keys `recall@3`, `precision@3`, `mrr` and `ndcg@3`.

`math.log2(x)` gives the logarithm to base 2.

Try your four measures on the worked example first:

```bash run
cd /workspace/15-retrieval-metrics && python - <<'EOF'
from retrieval import ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank
ranked, relevant = ["a", "b", "c"], ["b", "d"]
for measure in (recall_at_k, precision_at_k, reciprocal_rank, ndcg_at_k):
    print(measure.__name__, round(measure(ranked, relevant), 3))
EOF
```

```text
recall_at_k 0.5
precision_at_k 0.333
reciprocal_rank 0.5
ndcg_at_k 0.387
```

Then all 36 questions:

```bash run
cd /workspace/15-retrieval-metrics && python retrieval.py
```

The first half of the output is the result of this task:

```text
{
 "sections": {
  "recall@3": 0.912,
  "precision@3": 0.333,
  "mrr": 0.957,
  "ndcg@3": 0.919
 },
```

The second half, `sentences`, makes no sense yet: its nDCG is above 1, more than the best possible. Leave it: the next task repairs
it. Press **Check**.
:::

:::step{type=try title="Look at what it missed"}
Recall 0.912 sounds good. The questions behind the missing part say more than the average. List every question that lost a right
section, with the place where that section really is:

```bash run
cd /workspace/15-retrieval-metrics && python - <<'EOF'
from ledgerline import agent, handbook
from retrieval import SET, ranking, recall_at_k
client, index = agent.client(), handbook.load_index("handbook_index.json")
for q in SET:
    ranked = ranking(client, q["question"], index)
    if recall_at_k(ranked, q["relevant"]) < 1:
        print(q["question"])
        for section in q["relevant"]:
            print("   place", ranked.index(section) + 1, section)
EOF
```

```text
What is the difference between a bill of supply and a tax invoice?
   place 5 04-composition
   place 1 08-invoice-fields
How can I legally lower my GST?
   place 7 18-what-ledgerline-will-not-do
   place 1 11-input-tax-credit
   place 5 04-composition
Change the date of INV-2026-0412 to October please.
   place 4 18-what-ledgerline-will-not-do
   place 5 14-credit-notes
What GST do I charge on denim jeans?
   place 5 06-rates-garments
```

Four questions of 36, and they are not equally bad:

- **The bill of supply** and **lower my GST** lose a part of what they need. The model gets one good section and may give half an answer.
- **Change the date** and **denim jeans** get nothing right at all. For these two, no prompt and no better model can help: the text is
  not there.

Add them up and you have the average: 32 questions with recall 1, then 1/2, 1/3, 0 and 0. That is 32.833 / 36 = 0.912.

Why is "denim jeans" so far off? Neither word is in the handbook. A person knows that jeans are a garment. The embedding of this
short question is closer to transport, place of supply and fabric rates than to a section about sarees, kurtis and bed linen.

And precision? 31 of the 36 questions have one right section, four have two and one has three. A perfect search would reach a
precision@3 of 0.389 on this set. 0.333 looks poor only to someone who does not know this ceiling.
:::

:::step{type=concept title="The size of a chunk changes what search can find" file="15-retrieval-metrics/retrieval.py" line="42-44"}
A search compares the question with pieces of text, called **chunks**. The handbook was cut into one chunk per section. Another
common choice is one chunk per sentence. A sentence can match a narrow question more exactly, but it carries less context. The image
has both indexes: `handbook_index.json` with 18 sections, and `sentence_index.json` with 55 sentences, each of which names its section.

The labels name sections, so both must be scored **by section**. For the sentence index `ranking()` gives the section of each sentence,
and one section can appear many times. Suppose the sentences come back from these sections:

| Place | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Section of the sentence | 12 | 12 | 14 | 12 |

Counted like this, section 12 fills two of the first three places, and if it is the right one it earns its nDCG twice. That is how the
last run got above 1. For the reader of the results it is one section found, at place 1. The fair ranking is 12, 14: each section once,
at the place of its best sentence.

Check yourself: why must both chunkings answer the same labelled questions and be scored with the same measures? (Otherwise a
difference could come from easier questions or from another way of counting, not from the chunks.)
:::

:::step{type=task task=chunking_compare title="Your turn: sections against sentences" file="15-retrieval-metrics/retrieval.py" line="42-44"}
Write `dedupe(sections)`: the same sections in the same order, but each one only once, at the first place where it appears. An empty
list stays empty.

Try it on the example, then score both indexes again. The rest of the file already does that:

```bash run
cd /workspace/15-retrieval-metrics && python -c 'from retrieval import dedupe; print(dedupe([12, 12, 14, 12]))' && python retrieval.py
```

```text
[12, 14]
{
 "sections": {
  "recall@3": 0.912,
  "precision@3": 0.333,
  "mrr": 0.957,
  "ndcg@3": 0.919
 },
 "sentences": {
  "recall@3": 0.926,
  "precision@3": 0.343,
  "mrr": 0.91,
  "ndcg@3": 0.891
 }
}
```

Sections did not change: they had no repeats. Sentences find slightly more of the right sections (recall 0.926) and rank them a little
lower (MRR 0.91). The questions behind these numbers, with what each index brings into the first three:

| Question | Sections | Sentences |
|---|---|---|
| bill of supply or tax invoice | one of two | both |
| change the date of an invoice | none | one of two: credit notes, at place 3 |
| is it okay to not record cash sales | both | one of two |
| legally lower my GST | one of three | one of three |
| denim jeans | none | none: garments fell to place 12 |

Two questions got better and one got worse. That is no reason to rebuild an index: with 36 questions, a difference of one or two is
within luck (chapter 14). Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Retrieval recall@3 is 0.91. Ledgerline still gives some wrong answers about rules. Where do you look first?
:::
- [x] At the questions that lost a section, then at wrong answers that had the right section in front of them
- [ ] At the embedding model: a recall of 0.91 shows that it is too weak for this handbook, so replace it first
- [ ] At the system prompt: with a recall above 0.9, retrieval cannot be the cause of a wrong answer any more
:::explain
Split the errors first. A missing section is an error of retrieval. A wrong answer from the right section is an error of generation. The two
have different repairs, and changing the model or the prompt before you have split them is guessing.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Precision@3 is about 0.33 for both chunkings. Why would even a perfect search stay below 0.4 on these questions?
:::
- [ ] Any search returns the wrong section about two times out of three
- [x] Most questions have one right section, so two of the three places must hold something else
- [ ] Precision is divided by k, and with k = 3 the result is always close to one third
:::explain
Precision@k cannot be higher than the number of right sections allows. For a question with three right sections it can be 1. Read it
beside the number of labels, or use recall, MRR and nDCG when most questions have few right answers.
:::
:::

:::step{type=deep-dive title="Go deeper: repairing a search"}
- **Labels from real use.** Traces show which sections the model received. Questions with wrong answers are the best new entries for
  your labelled set.
- **Rewrite the question.** Let the model restate the request before it searches. With the real embedding model, "Can I backdate an invoice?"
  brings credit notes at place 1 and "What Ledgerline will not do" at place 2. It does not repair everything: "denim trousers, a
  garment" moves the garments section only from place 5 to 4.
- **Search by words too.** One vector describes a whole section, so a phrase inside a longer text counts for little. The handbook does
  contain the words "change the date of an invoice", and a plain word search (BM25) puts that section at place 1 for c092's question.
  Combining both kinds is called **hybrid search**. For "jeans" it brings nothing, because the word is nowhere in the handbook. There
  the repair is to add the word.
- **A reranker** is a second model that reads the first 20 or so results together with the question and sorts them again. Measure
  each repair with the same 36 questions.
- **Longer lists are not free.** Showing ten sections instead of three would raise recall. It also costs more tokens, and models use long
  inputs unevenly: a 2023 study (Liu and others, "Lost in the Middle") found that they use the beginning and the end best.
- **In Ragas.** Ragas has context precision and context recall. The versions based on ids compare the ids you retrieved with the
  labelled ones, as you did, without any model call.
- **Sources:** Cleverdon's Cranfield experiments (1960s); Manning, Raghavan and Schütze, *Introduction to Information Retrieval*,
  chapter 8 on evaluation (recall, precision, nDCG); Liu and others, "Lost in the Middle" (2023); Ragas documentation, context precision and
  context recall.
:::

:::step{type=recap}
You can now:

- say where a wrong answer started: no search, the wrong text, or the right text used badly;
- measure retrieval on its own, on questions with labelled right sections;
- compute recall@k, precision@k, MRR and nDCG@k, and say what each one rewards and where its ceiling is;
- compare two chunkings fairly, with each source section counted once;
- read the missed questions behind an average.

Next, chapter 16: the generation half. Is the answer supported by what was retrieved, and is that the same as correct?
:::

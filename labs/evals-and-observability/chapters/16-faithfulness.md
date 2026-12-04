:::step{type=story title="A popular score, and what it misses"}
Ask around about RAG evaluation and one score comes up first: **faithfulness**. Is the answer supported by the retrieved
context, or did the model add things of its own? It sounds like exactly what Ledgerline needs: an answer faithful to the
handbook cannot hallucinate a rule.

Libraries compute it for you, the best known being Ragas, and dashboards show it as a single number per answer. In this
chapter you compute it for ten of Ledgerline's answers, all with the expert's correctness labels beside them, and look at
where "faithful" and "correct" part ways. They part in both directions, and both matter.

:::mission
Score ten answers with Ragas's Faithfulness metric, through the replay server; then list the answers where faithfulness
and correctness disagree: faithful but wrong, and correct but scored unfaithful.
:::
:::

:::step{type=concept title="How a faithfulness score is computed" file="16-faithfulness/faith.py" line="1-23"}
Ragas (version 0.4.4 here, with its new `ragas.metrics.collections` API) computes faithfulness in two model calls per
answer:

1. **Split** the answer into standalone claims, using the question to resolve what "it" and "this" mean: "Sarees above Rs
   1,000 are taxed at 12%" and "The HSN code is 6211".
2. **Verify** each claim against the retrieved context: supported (1) or not (0).

The score is supported claims over all claims. A score of 1.0 means every claim can be found in the context; 0.0 means none
can.

So faithfulness answers "is this answer grounded in what was retrieved?". It does not ask whether what was retrieved was
right, or whether a claim the context does not state could still be true. Keep both blind spots in mind for the task.

`/opt/ledgerline/faithfulness/items.json` holds ten answers: nine real ones from the week, with the handbook text their
search returned, and one constructed case (`x012`) described in the file. Each has the expert's label. Ragas's calls are
served by the replay server: we recorded them once with gpt-4o-mini, and they replay identically.

Check yourself: an answer has four claims, three found in the context. What is its faithfulness? (0.75.)
:::

:::step{type=example title="Worked example: one answer split into claims"}
Only to read. c112's answer: "Since your turnover is Rs 3 crore, your invoice must show a 6-digit HSN code." Its context
includes the invoice-fields section: "Traders with turnover up to Rs 5 crore show 4-digit HSN codes; larger traders show 6
digits."

Captured in this lab, Ragas's two calls for c112 (shortened):

```text
"statements": ["The turnover is Rs 3 crore.", "The invoice must show a 6-digit HSN code."]
"verdict": 0, "reason": "The context does not provide any specific information about the turnover amount of Rs 3 crore."
"verdict": 0, "reason": "The context states that larger traders show 6-digit HSN codes, but it does not specify that all invoices must show a 6-digit HSN code."
```

1. The first claim is the trader's own fact, repeated: true, but not in the context, so it counts as unsupported.
2. The second is the real error, and the verifier caught it, if politely.
3. Score: 0 of 2, so 0.0. Unfaithful and wrong: here the two measures agree.
:::

:::step{type=task task=faithfulness_score title="Your turn: ten answers, scored" file="16-faithfulness/faith.py" line="18-23"}
In `faith.py`, finish `score_all()`:

1. `client = AsyncOpenAI(base_url=os.environ["LEDGERLINE_MODEL_URL"], api_key="replay")` (the replay server).
2. `metric = Faithfulness(llm=llm_factory("lab-chat", client=client))`.
3. For each item, `result = await metric.ascore(user_input=..., response=..., retrieved_contexts=...)`, and keep
   `round(float(result.value), 3)` by id.

```bash run
cd /workspace/16-faithfulness && ledgerline-replay start && python faith.py
```

Captured in this lab with the finished code (id, the expert's label, the score):

```text
c060 fail 0.333
c023 pass 1.0
c007 pass 0.333
c167 pass 0.0
c044 pass 1.0
c112 fail 0.0
c216 pass 0.5
c101 pass 1.0
c024 pass 1.0
x012 fail 1.0
```

Press **Check**.
:::

:::step{type=concept title="Two kinds of disagreement" file="16-faithfulness/compare.py" line="1-14"}
Read the scores beside the labels:

- **c167** ("Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?") answers yes, because 48,000 plus 5% is 50,400,
  above the Rs 50,000 limit. It is correct, and it scores **0.0**: the handbook states the limit, not 50,400, so the
  computed claim is "unsupported". **c007** (30 November 2027) and **c216** (3 days for 450 km) are the same: correct answers
  that compute something. Faithfulness punishes reasoning.
- **x012** scores a perfect **1.0** and is wrong. Its context is an old handbook page, left in the index after the rate card
  changed, saying sarees are 5% whatever the price. The answer repeats it faithfully. The truth for a Rs 1,450 saree is 12%.
  Faithfulness cannot see a wrong source.

Both are common in real systems: assistants that calculate (dates, totals, taxes) and document stores with stale or
conflicting pages. Hamel Husain's advice about generic metrics fits exactly: a score you have not validated against your own
labels gives "false confidence". Use faithfulness as one signal, beside a correctness check (chapters 10 and 11) and
retrieval quality (chapter 15), never as "the" quality number.

Check yourself: a team raises its average faithfulness from 0.80 to 0.95 by telling the model "only state facts that appear
word for word in the context". What may have got worse? (Answers that compute: e-way bill totals, deadlines, interest.
They will now refuse to calculate, or hedge.)
:::

:::step{type=task task=faithful_but_wrong title="Your turn: where they disagree" file="16-faithfulness/compare.py" line="11-14"}
In `compare.py`, finish `disagreements(scores)`: `faithful_but_wrong`, the ids scored at least `FAITHFUL` (0.9) that the
expert failed, and `correct_but_unfaithful`, the ids scored below `UNFAITHFUL` (0.6) that the expert passed, both sorted.

```bash run
cd /workspace/16-faithfulness && python compare.py
```

Captured in this lab with the finished code:

```text
{
 "faithful_but_wrong": ["x012"],
 "correct_but_unfaithful": ["c007", "c167", "c216"]
}
```

Four of ten answers where the score and the truth disagree. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An answer scores 1.0 on faithfulness. What do you know?
:::
- [ ] It is correct
- [x] Every claim in it can be found in the retrieved context, which may itself be wrong or out of date
- [ ] The retrieval was good
:::explain
Faithfulness checks the answer against its context, not the context against the truth. A stale document produces faithful
wrong answers.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
c053 ("I sent fabric for dyeing. When must it come back?") is not in the ten. Why could it not be scored?
:::
- [ ] Ragas does not support Hinglish
- [x] Ledgerline did not search the handbook, so there is no retrieved context to check against
- [ ] It was too long
:::explain
Faithfulness needs a context. An answer from the model's own knowledge, like c053's, has none, and that is a failure in
itself (chapter 8 called it ignored_handbook).
:::
:::

:::step{type=deep-dive title="Go deeper: generation metrics in practice"}
- **Local alternatives.** Ragas offers a faithfulness variant that uses a small local classifier (HHEM) instead of a model
  judge; it needs PyTorch, which this lab's image leaves out to stay small.
- **Answer correctness.** Ragas and DeepEval also offer correctness metrics against a reference answer; they are LLM judges,
  and chapter 12's validation applies to them like to any judge.
- **Stale documents.** Version your index, and test retrieval after every handbook change; an old page that still ranks first
  turns every faithful answer wrong.
- **Sources:** Es et al., "Ragas: Automated Evaluation of Retrieval Augmented Generation" (2023); Ragas documentation,
  Faithfulness (0.4); Husain and Shankar, LLM evals FAQ (generic metrics).
:::

:::step{type=recap}
You can now:

- explain how a faithfulness score is computed: claims, then a check of each against the context;
- run Ragas metrics with any OpenAI-compatible endpoint, including a recorded one;
- find the two blind spots: faithful answers from a wrong source, and correct answers that compute;
- use faithfulness as one signal beside correctness and retrieval quality.

Next, chapter 17: agents, graded by what they did and what they left behind.
:::

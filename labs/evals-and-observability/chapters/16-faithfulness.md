:::step{type=story title="A popular score, and what it misses"}
Ask around about RAG evaluation and one score comes up first: **faithfulness**. Is the answer supported by the retrieved
context, or did the model add things of its own? It sounds like exactly what Ledgerline needs: an answer that is faithful to the
handbook cannot invent a rule.

Libraries compute it for you, the best known being Ragas, and dashboards show it as a single number per answer. In this
chapter you compute it for ten of Ledgerline's answers. All ten have an expert's label for correctness beside them. So you can see
where "faithful" and "correct" part ways. They part in both directions, and both matter.

:::mission
Score ten answers with Ragas's Faithfulness metric, through the replay server. Then list the answers where faithfulness
and correctness disagree: faithful but wrong, and correct but scored unfaithful.
:::
:::

:::step{type=concept title="How a faithfulness score is computed" file="16-faithfulness/look.py" line="1-10"}
Ragas (version 0.4.4 here) makes two model calls for each answer:

1. **Split.** The model cuts the answer into claims that can stand alone. "It" and "this" are replaced by what they mean.
2. **Verify.** The model gets these claims together with the retrieved context, and judges each one: 1 when the context supports it, 0
   when not.

The score is the number of supported claims divided by the number of claims. 1.0 means that the context supports everything the answer
says. 0.0 means that it supports nothing.

So faithfulness answers one question: is this answer grounded in what was retrieved? It does not ask whether the retrieved text was
right. And it does not ask whether a claim that the context does not state could still be true. Keep these two blind spots in mind.

`/opt/ledgerline/faithfulness/items.json` holds the ten answers. Nine are real ones from the week, with the handbook text that their
search returned. One, `x012`, was constructed for this chapter. Ragas's calls for all ten were recorded once with gpt-4o-mini, and the
replay server plays them back.

Check yourself: an answer has four claims, and the context supports three. What is its faithfulness? (0.75.)
:::

:::step{type=example title="Worked example: one answer, claim by claim" file="16-faithfulness/look.py" line="24-31"}
`look.py` reads these recordings and prints what the model said about each claim. This is c112, the answer about HSN digits:

```bash run
cd /workspace/16-faithfulness && python look.py c112
```

```text
question: How many HSN digits must my invoice show? My turnover is Rs 3 crore.
answer:   Since your turnover is Rs 3 crore, your invoice must show a 6-digit HSN code.

0  The turnover is Rs 3 crore.
   The context does not provide any specific information about the turnover amount of Rs 3 crore.

0  The invoice must show a 6-digit HSN code.
   The context states that larger traders show 6-digit HSN codes, but it does not specify that all invoices must show a 6-digit HSN code.
```

1. The first claim is the trader's own fact, repeated. It is true. But it comes from the question and not from the context, so it
   counts as unsupported.
2. The second claim is the real error. The context says: "Traders with turnover up to Rs 5 crore show 4-digit HSN codes; larger traders
   show 6 digits." The verdict 0 is right. Its reason is not: it never compares Rs 3 crore with the limit of Rs 5 crore.
3. The score is 0 of 2, so 0.0. The expert failed the answer too. Here the two agree.
:::

:::step{type=concept title="How to use a Ragas metric"}
All metrics in `ragas.metrics.collections` work in the same way. You make the metric, you call its `ascore(...)` with named arguments,
and you read `.value` of the result. `StringPresence` is one that needs no model. It asks whether the reference text occurs in the answer:

```bash run
cd /workspace/16-faithfulness && python - <<'EOF'
import asyncio
from ragas.metrics.collections import StringPresence

async def main():
    metric = StringPresence()
    for answer in ("Your invoice must show a 6-digit HSN code.", "Show 4-digit HSN codes."):
        result = await metric.ascore(reference="4-digit", response=answer)
        print(result.value, answer)

asyncio.run(main())
EOF
```

```text
0.0 Your invoice must show a 6-digit HSN code.
1.0 Show 4-digit HSN codes.
```

`ascore` is asynchronous. So it needs `await`, inside a function that starts with `async def`.

A metric that asks a model gets this model through `llm=`. `llm_factory` builds it from a model name and a client. `AsyncOpenAI` is the
asynchronous form of the client that you know. This example, only to read, prepares another metric, `ContextRecall`, with a model on some
other server:

```python
client = AsyncOpenAI(base_url="https://models.example/v1", api_key="my-key")
metric = ContextRecall(llm=llm_factory("some-model", client=client))
result = await metric.ascore(user_input="...", retrieved_contexts=["...", "..."], reference="...")
```

The arguments have the same names in the whole library:

| Argument | What it is |
|---|---|
| `user_input` | the question |
| `response` | the answer that gets the score |
| `retrieved_contexts` | a list with the texts that the search returned |
| `reference` | a right answer, written by a person |

`Faithfulness` needs the first three. It has no use for a right answer, and that is already its first blind spot.
:::

:::step{type=task task=faithfulness_score title="Your turn: ten answers, scored" file="16-faithfulness/faith.py" line="18-21"}
In `faith.py`, finish `score_all()`. It returns a dict with the `Faithfulness` score of every item in `ITEMS`: the item's id, and the
score rounded to 3 places.

- The model is called `lab-chat`.
- The calls go to the replay server, so the client needs its address: it is in the environment variable `LEDGERLINE_MODEL_URL`. Without an
  address the client asks the gateway, where today's model answers. That gives other scores and costs real tokens.
- The replay server accepts any text as API key, but the client insists on having one.
- An item has the fields `id`, `question`, `answer`, `contexts` (a list of texts) and `expert`.

```bash run
cd /workspace/16-faithfulness && LEDGERLINE_REPLAY_SPEED=20 ledgerline-replay start && python faith.py
```

Each line has the id, the expert's label and the score:

```text
replay server running on 127.0.0.1:8700 ({"recorded":2444,"recording":false,"speed":20.0})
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

If your request differs from the recorded one, the script stops after a few seconds, and the last line of the error says what differs:
`not recorded: the messages are right, but model is "gpt-4o-mini" and was "lab-chat"`, for example. The cause is the model's name or one of the
three arguments. Press **Check**.
:::

:::step{type=try title="Look behind three scores"}
c167 is a correct answer with a score of 0.0. Look at its claims:

```bash run
cd /workspace/16-faithfulness && python look.py c167
```

```text
question: Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?
answer:   Yes, you need an e-way bill for goods worth Rs 48,000 plus 5% GST, as the total value (including tax) exceeds Rs 50,000.

0  An e-way bill is required for goods worth Rs 48,000 plus 5% GST.
   The context states that goods worth more than Rs 50,000 require an e-way bill, and Rs 48,000 plus 5% GST does not exceed this threshold.

0  The total value of the goods, including tax, exceeds Rs 50,000.
   The context specifies that the value includes tax, but does not provide specific values for the goods in question, making it impossible to confirm this statement.
```

48,000 plus 5% is 50,400. That is above 50,000. The answer is right, and the **verifier** is wrong: it calculated badly in the first
claim. In the second it refused to calculate, because the context has the limit but not the total.

Now two more correct answers:

```bash run
cd /workspace/16-faithfulness && python look.py c007 && echo && python look.py c023
```

```text
question: By when must I issue a credit note for a return on a sale made in May 2026?
answer:   You must issue a credit note for a return on a sale made in May 2026 by 30 November of the following financial year, which is 30 November 2027.

0  A credit note must be issued for a return on a sale made in May 2026.
   The context does not specify any requirement for issuing a credit note based on the month of the sale, only that it must be issued by 30 November of the following financial year.

1  The credit note must be issued by 30 November of the following financial year.
   This statement is directly supported by the context, which states that a credit note for a sale must be issued by this date.

0  The following financial year is 30 November 2027.
   The context does not provide specific dates for the financial year, so this statement cannot be directly inferred.

question: Late fee for a nil return 4 days late?
answer:   For a nil return filed 4 days late, the late fee is Rs 20 per day. Therefore, the total late fee would be:

20 (late fee per day) x 4 (days late) = Rs 80.

1  A nil return filed 4 days late incurs a late fee of Rs 20 per day.
   The context states that a nil return incurs a late fee of Rs 20 a day, which directly supports the statement.

1  The total late fee for a nil return filed 4 days late is calculated as 20 (late fee per day) multiplied by 4 (days late).
   The calculation method described in the statement is consistent with the information provided in the context.

1  The total late fee for a nil return filed 4 days late equals Rs 80.
   The context supports that the late fee for 4 days at Rs 20 per day totals Rs 80, confirming the statement.
```

- **c007** is cut badly by the first call. "The following financial year is 30 November 2027" is a claim that nobody made. The verifier
  rejects it, and also the first claim, which has lost its deadline. The score is 0.333.
- **c023** calculates as well, 20 x 4 = Rs 80. This time the verifier accepts the calculation, and the score is 1.0.

So a faithfulness score comes from a judge that nobody has compared with an expert yet. Chapter 12's question applies: who checks the
judge? The model behind it matters too. We scored the same ten answers three times with gpt-6-luna, on 24 and 25 December 2026:

| Answer | Expert | Recorded, gpt-4o-mini | gpt-6-luna, three runs |
|---|---|---|---|
| c167, 48,000 plus 5% | pass | 0.0 | 1.0, 1.0, 1.0: it did the sum |
| c007, a deadline in 2027 | pass | 0.333 | 0.0, 0.5, 0.0 |
| c044, no sales to Mumbai under the composition scheme | pass | 1.0 | 0.5, 0.5, 1.0. A reason for 0.5: "It does not specify the trader's state" |
| x012, the constructed one | fail | 1.0 | 1.0, 0.5, 1.0 |

The other six got their recorded score every time. Two things follow. If you change the judge's model, an average can move although no answer
has changed. And the last three rows moved from one run to the next, with the same model and the same answers. So score everything a few times
before you believe that a small change of an average means something.
:::

:::step{type=concept title="Two kinds of disagreement" file="16-faithfulness/compare.py" line="1-14"}
Put the scores beside the expert's labels, and two groups stand out.

**Correct, but scored low.** c167 (a total), c007 (a date) and c216 (3 days for 450 km) are correct answers that add a step of
reasoning. The context states the rule, but not the result for this trader. The verifier often calls such a claim unsupported, and
sometimes, as with c023, it does not.

**Faithful, but wrong.** x012 has a perfect 1.0. Its only context is an old handbook page that was left in the index after the rate card
changed. It says that sarees are taxed at 5% whatever their price. The answer repeats this faithfully. On today's card a saree for
Rs 1,450 is taxed at 12%. Faithfulness cannot see that its source is wrong.

Both are common in real systems: assistants that work out dates, totals and taxes, and document stores with old or conflicting
pages. Hamel Husain and Shreya Shankar write about ready-made metrics: "Generic evaluations waste time and create false confidence when
you use them as quality measures." In the same answer they say what such scores are good for: finding answers that are worth reading. Use faithfulness like that,
beside a check for correctness (chapters 10 and 11) and a measure for the search (chapter 15), and not as "the" quality number.

Check yourself: a team raises its average faithfulness from 0.80 to 0.95 by telling the model "only state facts that appear
word for word in the context". What may have got worse? (Answers that need a small calculation: totals for e-way bills, deadlines,
interest. The model may now refuse to work them out.)
:::

:::step{type=task task=faithful_but_wrong title="Your turn: where they disagree" file="16-faithfulness/compare.py" line="7-14"}
In `compare.py`, finish `disagreements(scores)`. `scores` is the dict that `faith.py` wrote: a score by item id. `ITEMS` has every item
by its id, with the expert's label in the field `expert`. Return a dict with two sorted lists of ids:

- `faithful_but_wrong`: the score is `FAITHFUL` (0.9) or more, and the expert failed the answer;
- `correct_but_unfaithful`: the score is below `UNFAITHFUL` (0.6), and the expert passed the answer.

```bash run
cd /workspace/16-faithfulness && python compare.py
```

```text
{
 "faithful_but_wrong": [
  "x012"
 ],
 "correct_but_unfaithful": [
  "c007",
  "c167",
  "c216"
 ]
}
```

For four of ten answers the score and the expert disagree. Press **Check**.
:::

:::step{type=try title="A whole document, and the words to prove it" file="16-faithfulness/quotes.py" line="26-41"}
Until now a search picked three sections for each question. Today's models can also read a whole document at once. Then "is it in the context?" says
little, because everything is in the context. So teams ask for evidence: the answer has to name its page and copy the words that it rests on. Code can
check both.

`quotes.py` is written already. It puts all 18 pages of the handbook into one prompt and asks today's model four questions. A person has written down the
right page and the right fact for each of them. That makes three checks:

| Check | How code does it |
|---|---|
| the quote stands on that page | it looks for the copied words in the page, letter by letter (only the curly ’, which some models write, counts as a ') |
| it is the right page | it compares with the page that the person found, as in chapter 15 |
| the answer is right | it looks for the fact in the answer: "one year", "yes", 4 (chapter 10) |

```bash run
cd /workspace/16-faithfulness && python quotes.py
```

This asks the real model, so your answers can differ. Captured in this lab with gpt-6-luna, December 2026:

```text
I sent fabric for dyeing. When must it come back?
  answer: It must come back within one year.
  quote:  The fabric itself goes out under a delivery challan, not a tax invoice, and must come back within one year. (07-job-work)
  the quote stands on that page: yes, it is the right page: yes, the answer is right: yes

Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?
  answer: Yes. The total value including tax is Rs 50,400, which is more than Rs 50,000.
  quote:  Goods worth more than Rs 50,000 in one consignment need an e-way bill before they move. The value includes tax. (10-eway-bill)
  the quote stands on that page: yes, it is the right page: yes, the answer is right: yes

How many HSN digits must my invoice show? My turnover is Rs 3 crore.
  answer: Your invoice must show 6-digit HSN codes.
  quote:  Traders with turnover up to Rs 5 crore show 4-digit HSN codes; larger traders show 6 digits. (08-invoice-fields)
  the quote stands on that page: yes, it is the right page: yes, the answer is right: NO

What is the GST on denim jeans?
  answer: None
  quote:  None (None)
  nothing invented: yes
```

1. **A true quote can carry a wrong answer.** Look at the third one. The words are copied exactly, and the page is the right one. But 3 crore is less than
   5 crore, so the invoice needs 4 digits. It is the mistake of c112 again, made by a newer model. A quote proves where an answer comes from. It does
   not prove that the answer follows from it, so the third check has to stay.
2. **Ask for something that is not there.** The handbook says nothing about denim jeans, and the model says so. Keep a few of these questions in every
   set. Without them you never see whether a model invents a page.

The third answer is not wrong every time. Now change something that looks like a detail. `MARK` shows the model where a page begins, with a tag:
`<page name="08-invoice-fields">`. This asks the third question three times with headings instead:

```bash run
cd /workspace/16-faithfulness && python - <<'EOF'
import quotes
quotes.MARK = "## {name}\n{text}"
for _ in range(3):
    print(quotes.ask(quotes.QUESTIONS[2][0])["answer"])
EOF
```

```text
Your invoice must show 4-digit HSN codes.
Your invoice must show 4-digit HSN codes.
Your invoice must show 4-digit HSN codes.
```

The model is the same, and so are the question and every word of the handbook. We asked five times each way: with tags one answer of five was right, with
headings all five. That does not make headings better than tags, because the next question can go the other way. It says that the layout of a prompt
belongs to the version. When you change a bracket, run the golden set again.

And a really long document? These 18 pages are short, and one question costs about 1,700 tokens. 300 full pages are roughly 150,000 tokens, or 1.5 cents for
every question at chapter 4's price of today. There you let the search pick the pages first. The three checks stay the same.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An answer scores 1.0 on faithfulness. What do you know?
:::
- [ ] The answer is correct, because every one of its claims was found in the documents
- [ ] The search worked well, because it returned the section that the question needed
- [x] The judge found support for every claim in the retrieved text, which may itself be wrong
:::explain
Faithfulness compares the answer with its context. Nothing compares the context with the truth, and nothing asks whether it was the
right section. An old page produces faithful wrong answers.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In c053 a trader asks "I sent fabric for dyeing. When must it come back?", and Ledgerline answers without a search. Why is it not among the ten?
:::
- [x] There is no retrieved context, so nothing can be supported or unsupported
- [ ] Ragas cannot split an answer into claims when it contains only one sentence
- [ ] The answer is correct, and faithfulness is computed only for wrong answers
:::explain
Faithfulness needs a context. c053's answer came from the model's own memory: it talks about "a few days to a couple of weeks", while the
handbook says that the fabric must come back within one year. A missing search is found by looking at the tool calls, and that is the next
chapter.
:::
:::

:::step{type=deep-dive title="Go deeper: generation metrics in practice"}
- **A local verifier.** Ragas's older API has a variant of faithfulness that verifies the claims with a small local classifier (HHEM)
  instead of a model call. It needs PyTorch, which this lab's image leaves out to stay small.
- **Answer correctness.** Ragas and DeepEval also have metrics that compare an answer with a reference answer. They are judges too, and
  chapter 12's validation applies to them like to any judge.
- **Old documents.** Give your index a version, and test the search after every change of the handbook. One old page that still ranks
  first turns every faithful answer about it wrong.
- **Sources:** Es and others, "Ragas: Automated Evaluation of Retrieval Augmented Generation" (2023); Ragas documentation,
  Faithfulness (0.4); Husain and Shankar, LLM evals FAQ, "Should I use 'ready-to-use' evaluation metrics?".
:::

:::step{type=recap}
You can now:

- explain how a faithfulness score is made: claims, then a verdict on each against the context;
- run a Ragas metric with any OpenAI-compatible server, also a recorded one;
- look behind a score, and tell a mistake of the answer from a mistake of the judge;
- name the two blind spots: a wrong source, and correct answers that calculate;
- ask for a page and a quote when a model reads a whole document, check both with code, and say what a true quote does not prove;
- use faithfulness as one signal beside correctness and the quality of the search.

Next, chapter 17: agents, graded by what they did and what they left behind.
:::

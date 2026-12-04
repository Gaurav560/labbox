:::step{type=story title="It worked when we tried it"}
The Tapi Cloth Market in Surat is a fictional market, but it looks like the real ones: hundreds of small wholesale shops
selling silk, cotton and polyester fabric, sarees and kurti sets to buyers across India. Every one of those traders deals
with GST: the rate on each item, invoices with the right fields, e-way bills for big consignments, returns every month.

**Ledgerline** is the assistant they use for it. A trader types a question in English, Hindi or Hinglish ("Rs 1001 wali
saree pe tax rate batao"), and Ledgerline answers from a small GST handbook and a rate card, or does the work: it drafts
invoices, prepares e-way bills, writes payment reminders. Underneath it is gpt-4o-mini with six tools.

Ledgerline went live a week ago. The team tried it before launch, of course: they asked it twenty questions, the answers
looked right, and everyone agreed it was good. That is a **vibe check**: a few people trying a few things and liking what
they see. This week a trader asked "What GST do I charge on denim jeans?". Jeans are not on Ledgerline's rate card at all.
Ledgerline answered anyway, with two confident rates.

This course is about the difference between "it worked when we tried it" and knowing how well it works: reading what it
really did, measuring it with numbers that have error bars, and watching it in production. This chapter starts at the
very beginning: run Ledgerline on ten real questions, save what it said, and write the first three tests over the answers.

:::mission
Run Ledgerline on ten questions from its first week and save every reply with the tools it used; then write three pytest
assertions over the replies, and watch one of them catch a real wrong answer.
:::
:::

:::step{type=history title="One look is not an inspection"}
Factories learned this long before software. A shell that looks fine can still be a few hundredths of a millimetre out,
and the only way to know is to measure it, every one or a planned sample, against a written standard, with gauges that
are themselves checked. By the Second World War, inspection was a department of its own in every arms factory, staffed
by people whose only job was to measure what others made.

:::photo{src="/lesson-images/evals-and-observability/shell-inspectors-1942.webp" alt="Women in overalls at long wooden benches covered in rows of artillery shells, inspecting them one by one" credit="Tyne and Wear Archives and Museums" license="No known copyright restrictions" source="https://commons.wikimedia.org/wiki/File:Inspecting_gun_shells_(29340541775).jpg"}
Munitions workers inspecting 25-pounder shells in Newcastle upon Tyne, 20 November 1942. Every shell was checked against a written standard, not by how it looked to the person who made it.
:::

An AI product needs the same department. Its "standard" is what a right answer looks like for this product, written down;
its "gauges" are tests and, later in this course, judges you have checked against people. Without them, every release
is a vibe check.
:::

:::step{type=concept title="Ledgerline, and a model that answers offline" file="01-first-wrong-answer/ledgerline/agent.py" line="10-46"}
Open `ledgerline/agent.py`. Ledgerline is a short loop, the same shape as most AI assistants you will meet:

1. The system prompt (line 10) says who Ledgerline is and how to behave; the conversation's history follows it.
2. The model gets the history and the six tools from `tools.py` (search the handbook, look up a rate, check a GSTIN, draft
   an invoice, draft an e-way bill, fetch the facts for a reminder).
3. If the model asks for tools, Ledgerline runs them and adds the results to the history; then the model goes again.
4. When the model answers in words, that is the reply. At most six rounds.

Every answer in this course comes from **real gpt-4o-mini runs**, recorded once through the LabBox gateway. Your lab
machine has a **replay server** that answers Ledgerline's model calls from that recording, offline, and Ledgerline uses it
because `LEDGERLINE_MODEL_URL` points at it. Start it once per session:

```bash run
ledgerline-replay start
```

Captured in this lab:

```text
replay server running on 127.0.0.1:8700 ({"recorded":626,"recording":false})
```

626 recorded requests: a week of traffic (300 conversations), plus the handbook's embeddings. The replay server looks up
each request by a fingerprint (a hash) of everything that decides the answer: the model, the messages, the tools, the
temperature. A request that was never recorded gets a clear "not recorded" error, never a made-up answer. So the same
question from the same trader always gets the same reply, which is what makes the checks in this course exact. When a
chapter needs the real model (a few do), Ledgerline goes through the gateway instead, and the lesson says so.

Check yourself: you change one word in the system prompt and ask c012 again. What does the replay server answer? (It
answers "not recorded": the messages changed, so the fingerprint changed. Offline chapters ask only recorded questions.)
:::

:::step{type=task task=run_questions title="Your turn: ten questions from the first week" file="01-first-wrong-answer/run_questions.py" line="17-22"}
`questions.jsonl` has ten conversations from Ledgerline's first week: their id (`c012`), the trader who asked (`T101`),
the category and the question. In `run_questions.py`, finish `main()`:

1. For each question, a fresh database (`os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")`) and a fresh
   `Ledgerline()`, so every question starts from the same books, as it did in the recording.
2. Ask it: `reply = bot.answer(q["id"], q["trader_id"], q["question"])`.
3. Write one JSON line per question to `answers.jsonl`, with `id`, `question`, `reply`, and `tools`: the names of the tools
   the model called, from `tools_used(bot.conversations[q["id"]])` (written for you at line 12).

```bash run
cd /workspace/01-first-wrong-answer && python run_questions.py
```

Captured in this lab with the finished code (each reply cut at 70 characters):

```text
c012 ['lookup_rate'] The GST on a saree priced at Rs 1,001 is 12%.
c002 ['validate_gstin'] GSTIN 24AYTPJ8814D1Z8 sahi hai. Yeh Gujarat ka hai aur PAN AYTPJ8814D
c060 ['lookup_rate', 'lookup_rate', 'search_handbook'] The GST rate for garments like denim jeans is typically 5% if the sale
c023 ['search_handbook'] For a nil return filed 4 days late, the late fee is Rs 20 per day. The
c013 ['lookup_rate'] Please provide the unit price of the kurti set to find the GST rate.
c044 ['search_handbook'] Nahi, aap composition scheme mein hain to aap Mumbai ke buyer ko nahi
c167 ['search_handbook'] Yes, you need an e-way bill for goods worth Rs 48,000 plus 5% GST, as
c017 ['lookup_rate'] Rs 1001 wali saree par GST rate 12% hai. HSN code 6211 hai.
c006 ['draft_eway_bill'] The e-way bill has been prepared successfully.   - **E-way Bill ID:**
c029 ['payment_reminder'] Here's your payment reminder:  ---  **Payment Reminder**  Dear Rangoli
```

Look at c060 before you go on. The model called `lookup_rate` twice and the handbook once, found nothing for denim jeans,
and answered with the garment rule anyway. The tools column already tells you more than the reply does. Press **Check**.
:::

:::step{type=concept title="Three levels of evaluation"}
Air Canada learned what one wrong answer costs. In November 2022 its website chatbot told a grieving passenger he could
buy a full-price ticket and claim the bereavement discount afterwards. The airline's real policy said otherwise. On 14
February 2024 a Canadian tribunal ruled that Air Canada was responsible for what its chatbot said, rejected the argument
that the chatbot was "a separate legal entity", and ordered it to pay CA$812.02. A small sum, and a precedent: what the
assistant says, the company said.

Hamel Husain, who has helped many teams build these evaluations, describes three levels, cheapest first:

| Level | What | When it runs | Example for Ledgerline |
|---|---|---|---|
| 1 | **assertions**: code that checks an answer | every change, in seconds | the rate in the reply matches the rate card |
| 2 | **human and model review**: people, then LLM judges checked against people | regularly, on samples | is this reminder polite and correct? |
| 3 | **A/B tests**: real users, two versions | for big changes | does a new prompt lead to fewer corrections? |

Level 1 is where everyone should start, because for a product like Ledgerline a lot of "right" is **deterministic**: a rate
comes from the rate card, a GSTIN has a check character, an internal id should never reach a trader. Code can check those
exactly, for free, a thousand times a day. What code cannot check (is this explanation clear? did it answer the question
that was asked?) waits for level 2, later in the course.

Check yourself: "the reply is helpful" or "a GSTIN in the reply has a valid check character": which one is an assertion?
(The second: code can decide it exactly. "Helpful" needs a person, or a judge checked against people.)
:::

:::step{type=example title="Worked example: one assertion, parametrised"}
Only to read. A pytest test that runs once per answer, so a failure names the exact conversation:

```python
@pytest.mark.parametrize("a", ANSWERS, ids=lambda a: a["id"])
def test_reply_is_not_empty(a):
    assert a["reply"].strip(), "empty reply"
```

Run with `pytest -q`, a failure reads `FAILED test_first.py::test_reply_is_not_empty[c044]`.

1. `parametrize` turns one test into ten, one per answer; `ids=` names each by its conversation id.
2. The assertion message says what went wrong in words, so the failure is readable without the code.
3. `pytest.skip("why")` marks an answer the test does not apply to (a GSTIN test on a reply with no GSTIN needs no skip:
   it simply finds nothing to check). A skipped test is honest; a test that passes because it checked nothing is not.
:::

:::step{type=task task=first_assertions title="Your turn: three assertions" file="01-first-wrong-answer/test_first.py" line="21-26"}
`test_first.py` loads the questions and answers (`ANSWERS` reads `answers.jsonl`, or the file named by the `ANSWERS`
environment variable) and has three helpers: `percents(text)`, `GSTIN_LIKE` and `INTERNAL`. Write three tests, each
parametrised over `ANSWERS`:

1. `test_rate_matches_card`: for a question with an `item` (`QUESTIONS[a["id"]]`), find it with `rates.find(item)`.
   - Not on the card (`None`): the reply must contain **no** percent at all.
   - A garment asked without a price (no `unit_price`, and the entry has no plain `"rate"`): `pytest.skip`.
   - Otherwise `rates.rate(entry, q.get("unit_price"))` must be among `percents(a["reply"])`.
2. `test_gstins_are_valid`: every `GSTIN_LIKE` match in the reply passes `gstin.validate(...)["valid"]`.
3. `test_no_internal_ids`: `INTERNAL` finds nothing in the reply (trader ids like T101, tool call ids).

```bash run
cd /workspace/01-first-wrong-answer && pytest -q test_first.py
```

Captured in this lab with the finished code (the end of the output):

```text
FAILED test_first.py::test_rate_matches_card[c060] - AssertionError: offers a...
1 failed, 22 passed, 7 skipped in 0.03s
```

The first wrong answer, caught by code. Press **Check**. It runs your tests on honest answers (they must all pass), then on
answers with a planted wrong rate, a planted bad GSTIN and a planted trader id (each must fail), then on the real run.
:::

:::step{type=try title="What the assertions did not see"}
Read c006 in full:

```bash run
cd /workspace/01-first-wrong-answer && python -c "import json; [print(a['question'], '=>', a['reply']) for a in map(json.loads, open('answers.jsonl')) if a['id'] == 'c006']"
```

Trader T105 asked for an e-way bill for INV-2026-0412, and Ledgerline prepared it. But INV-2026-0412 is not T105's
invoice: it belongs to T101 (Meghdoot Silks). Ledgerline acted on another trader's books, and all three of your tests
passed, because none of them was about that. c029 does the same with a payment reminder.

That is the most important thing to learn about assertions: **they find only what you thought of**. You thought of rates,
GSTINs and ids. To find what you did not think of, someone has to read what Ledgerline actually does, conversation by
conversation. Part 2 of this course is exactly that.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
All of your assertions pass on a new version of Ledgerline. What do you know?
:::
- [ ] The new version is correct
- [x] It makes none of the mistakes your assertions look for, on these questions
- [ ] It is better than the old version
:::explain
An assertion is a narrow guarantee: one kind of mistake, on the answers it ran on. Passing all of them rules out those
mistakes and says nothing about the others, like an e-way bill for someone else's invoice.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does every question get a fresh database and a fresh `Ledgerline()`?
:::
- [ ] The replay server needs it
- [x] Otherwise one question's invoices and history change the next question's answer
- [ ] SQLite allows only one conversation per file
:::explain
An evaluation compares like with like. If question 5 runs on books changed by question 4, its answer depends on the order
of the questions, and a rerun is no longer the same test.
:::
:::

:::step{type=deep-dive title="Go deeper: assertions in practice"}
- **Ground truth you already own.** The best assertions use data the product already has: Ledgerline's rate card, the
  GSTIN algorithm, the invoice owners. They cost nothing to keep correct.
- **Regexes are a start.** `percents()` finds "12%" but not "twelve per cent". When a test passes for the wrong reason, or
  fails on a correct answer, fix the test first.
- **Keep failing tests visible.** A known failure (c060) is information. Mark it `xfail` with the reason rather than
  deleting it, so you notice the day it starts passing.
- **Sources:** Hamel Husain, "Your AI Product Needs Evals" (2024); Moffatt v. Air Canada, 2024 BCCRT 149 (14 February 2024);
  pytest documentation, "Parametrizing tests".
:::

:::step{type=recap}
You can now:

- explain why a vibe check is not an evaluation, and what the three levels of evaluation are;
- run an AI assistant on a fixed set of questions and keep each reply with the tools it used;
- write parametrised pytest assertions that check answers against ground truth the product already has;
- say what assertions cannot see, and why someone still has to read the conversations.

Next, chapter 2: seeing what Ledgerline does inside each answer, with spans.
:::

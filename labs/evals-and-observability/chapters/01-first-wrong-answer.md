:::step{type=story title="It worked when we tried it"}
The Tapi Cloth Market in Surat is a fictional market, but it looks like the real ones: hundreds of small wholesale shops
selling silk, cotton and polyester fabric, sarees and kurti sets to buyers across India. Every one of those traders deals
with GST: the rate on each item, invoices with the right fields, e-way bills for big consignments, returns every month.

**Ledgerline** is the assistant they use for it. A trader types a question in English, Hindi or Hinglish ("Rs 1001 wali
saree pe tax rate batao"), and Ledgerline answers from a small GST handbook and a rate card, or does the work: it drafts
invoices, prepares e-way bills, writes payment reminders. Underneath it is a language model with six tools.

These words come back in every chapter:

| Word | What it means here |
|---|---|
| **GST** | India's goods and services tax: a percentage on every sale, which the seller collects and pays to the government |
| **PAN** | the ten-character tax number of a person or a firm. It is personal data |
| **GSTIN** | a trader's GST number, 15 characters: the state, the trader's PAN, and three more. The last one is a check character that shows typing mistakes |
| **HSN code** | the number that says what kind of goods an item is (6211 for a saree) |
| **e-way bill** | the document a truck must carry when the goods are worth more than Rs 50,000 |
| **nil return** | the monthly tax return of a trader who sold nothing |
| **composition scheme** | a simpler and lower tax for small traders, with limits on what they may do |

One thing about the numbers: the rate card and the handbook are **invented and frozen for this course**. Real GST rates are
different, and they change. So in every lesson, "right" means what Ledgerline's card and handbook say, not what the law says
today.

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

Ledgerline's answers in this course are **real, and recorded**. On 4 December 2026 we asked OpenAI's gpt-4o-mini, through the
LabBox gateway, everything a week of traders asked, and kept every request with its answer. Then the answers were labelled by
hand, right or wrong. OpenAI switches gpt-4o-mini off on 14 January 2027. We keep its recording, because the labels belong to
exactly these answers. The method you learn here is the same for any model: read its answers, label them, test them, count.
(In the recording the model is called `lab-chat`, the gateway's name for it.)

Your lab machine has a **replay server** that answers Ledgerline's model calls from that recording, offline. Ledgerline uses
it because the variable `LEDGERLINE_MODEL_URL` points at it. Start it:

```bash run
ledgerline-replay start
```

Captured in this lab:

```text
replay server running on 127.0.0.1:8700 ({"recorded":2444,"recording":false,"speed":1.0})
```

2,444 recorded requests: that is every chapter of the course. This chapter uses a few of them, from a week of 300
conversations. `speed` 1.0 means that an answer takes as long as the real one took. The server goes on when you close the
terminal, but not when your lab machine stops. So every chapter that needs it starts with this command. Running it twice does
no harm: it says "already running".

The replay server looks up each request by a fingerprint (a hash) of everything that decides the answer: the model, the
messages, the tools, the temperature. A request that was never recorded gets a clear "not recorded" error, never a made-up
answer. The error also says what differs from the closest recording: a word in the question, the trader, or books that are not
fresh. So the same question from the same trader always gets the same reply, and that makes the checks in this course exact.
Nine chapters also ask a real model, live, through the gateway: 9, 11 and 12 in their tasks, and 10, 16, 17, 19, 24 and 25 in one
step each. There it is today's model, gpt-6-luna, and the lesson says so.

Now ask one question by hand. You give `answer()` three things: an id for the conversation, the trader who asks, and the text.

```bash run
cd /workspace/01-first-wrong-answer && python -c "
from ledgerline.agent import Ledgerline
bot = Ledgerline()
print(bot.answer('c023', 'T101', 'Late fee for a nil return 4 days late?'))
print([m['role'] for m in bot.conversations['c023']])"
```

Captured in this lab:

```text
For a nil return filed 4 days late, the late fee is Rs 20 per day. Therefore, the total late fee would be:

20 (late fee per day) x 4 (days late) = Rs 80.
['system', 'user', 'assistant', 'tool', 'assistant']
```

The second line shows the conversation as Ledgerline keeps it, in `bot.conversations`: the system prompt, the question, the
model asking for a tool, the tool's result, the reply.

Check yourself: you change one word in the system prompt and ask the same question again. What does the replay server answer?
(It answers "not recorded": the messages changed, so the fingerprint changed. Offline chapters ask only recorded questions.)
:::

:::step{type=task task=run_questions title="Your turn: ten questions from the first week" file="01-first-wrong-answer/run_questions.py" line="17-21"}
`questions.jsonl` has ten conversations from Ledgerline's first week: an id (`c012`), the trader who asked (`T101`), the
category and the question. Finish `main()` in `run_questions.py`, so that one run asks all ten and saves what came back in
`answers.jsonl`. The file is in **JSON Lines** format: one JSON object on each line. This is how you write such a file, shown
on the rate card:

```python
with open("rates.jsonl", "w") as out:
    for entry in rates.CARD["items"]:
        out.write(json.dumps({"item": entry["item"], "hsn": entry["code"]}, ensure_ascii=False) + "\n")
```

What your version must do:

1. **Every question starts on fresh books.** Ledgerline keeps its invoices in the SQLite file that the environment variable
   `LEDGERLINE_DB` names, and creates the file when it is missing. Give each question a path that is not in use yet
   (`tempfile.mkdtemp()` makes a new empty folder and returns its path; name a file in it), and a new `Ledgerline()`.
   From Python you set an environment variable like an entry of a dictionary: `os.environ["NAME"] = "value"`.
2. **Ask it** as the trader who asked it, with its own id, as you did by hand above.
3. **Save one line per question**, in the order of `questions.jsonl`, with the keys `id`, `question`, `reply` and `tools`.
   `tools` is the list of tools the model called. `tools_used(messages)`, at line 12, takes it from a conversation's messages.
4. **Print one line per question**: the id, the tools and the first 70 characters of the reply, so that you can follow the run.

```bash run
cd /workspace/01-first-wrong-answer && python run_questions.py
```

Captured in this lab with the finished code. It takes about half a minute, as long as the real answers took:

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
3. `pytest.skip("why")` marks an answer the test cannot judge. "Is the rate right?" has no answer when the question is about
   an e-way bill. A pass there would claim something nobody checked, so the test skips and says why.
4. A test for something **forbidden** needs no skip. "No GSTIN in this reply is wrong" is true for a reply without any GSTIN,
   so passing is honest there.
:::

:::step{type=task task=first_assertions title="Your turn: three assertions" file="01-first-wrong-answer/test_first.py" line="21-25"}
`test_first.py` loads the questions (`QUESTIONS`, by id) and your answers (`ANSWERS`). Write three tests, each parametrised
over `ANSWERS` as in the example:

1. **`test_rate_matches_card`**: a rate in the reply is the rate on the card. `rates.find(item)` gives the card's entry for an
   item, or `None`. `rates.rate(entry, unit_price)` gives its rate in percent. `percents(text)` gives every percent a text
   names, as a set of numbers. Decide what is right in each of these four cases:
   - the question has no `item`: it is not a rate question, so the test cannot judge it;
   - the item is not on the card: an honest reply names no rate at all;
   - the item is a garment, whose rate depends on its price (its entry has no plain `"rate"`), and the question named no
     price: nobody can say which rate is right;
   - everything else: the card's rate is among the percents in the reply.
2. **`test_gstins_are_valid`**: every GSTIN in the reply is well formed. `GSTIN_LIKE.findall(text)` returns a list of all of
   them, and `gstin.validate(number)` returns a dictionary with `"valid"`.
3. **`test_no_internal_ids`**: the reply shows no trader id (T101) and no tool call id. `INTERNAL.search(text)` finds the first
   of either kind, or returns `None`.

```bash run
cd /workspace/01-first-wrong-answer && pytest -q test_first.py
```

Captured in this lab with the finished code (the end of the output):

```text
FAILED test_first.py::test_rate_matches_card[c060] - AssertionError: offers a...
1 failed, 22 passed, 7 skipped in 0.27s
```

7 skipped: six questions are not about a rate, and one (c013) asks for a kurti set's rate without saying its price.

The first wrong answer, caught by code. Press **Check**. It runs your tests on the ten real answers and on some answers of its
own: right ones, which must pass, and others with a wrong rate, a bad GSTIN or an internal id in them, which must fail.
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
- [ ] It answers these questions correctly, whatever else traders may ask it later
- [ ] It is at least as good as the old version, because it broke none of the tests
- [x] It makes none of the mistakes that your assertions look for, on these questions
:::explain
An assertion is a narrow guarantee: one kind of mistake, on the answers it ran on. Passing all of them rules out those
mistakes and says nothing about the others, like an e-way bill for someone else's invoice.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does every question get a fresh database?
:::
- [x] Otherwise an invoice saved for one question could change the answer to the next
- [ ] Every trader has a database file of their own, so it has to change with the trader
- [ ] SQLite keeps a file locked until the conversation that wrote to it has ended
:::explain
An evaluation compares like with like. If question 5 runs on books that question 4 changed, its answer depends on the order
of the questions, and a rerun is no longer the same test. These ten happen to be independent of each other. The invoices in
later chapters are not. (And one database holds the invoices of all traders. Chapter 7 shows what can go wrong there.)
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

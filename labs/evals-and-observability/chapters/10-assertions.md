:::step{type=story title="Four modes that code can see"}
Chapter 8 left the team with five failure modes. For each one, the next question is the same: **who decides** whether a
conversation has it? A person can, slowly. A model can, as a judge, with errors you must measure (chapters 11 to 13). But for
some modes plain code can decide: the same answer every time, in a few microseconds, for free.

- `other_trader`: the books say who issued INV-2026-0412. Code can compare that with the trader who asked.
- `duplicate_action`: code can count the invoices saved in one conversation.
- `wrong_language`: code can tell a Hinglish message from an English reply, well enough for this product.
- `wrong_fact`, for rates: code can look the item up on the rate card.

Only `unsafe_help` (did it help fake an invoice?) and the handbook part of `wrong_fact` really need a judge. This chapter
writes the four code checks, runs them over the whole recorded week as a test suite, and sets the suite up so that the fast
checks run on every change while the slow judge checks wait for the nightly run.

:::mission
Write one code check for each of the four modes that code can decide, and run them over every conversation of the week as a
pytest suite. Then configure pytest so that judge tests stay out of the default run.
:::
:::

:::step{type=history title="Why counting words was not enough"}
Before models judged other models, generated text was scored by comparing it with a reference text, word by word. **BLEU**
(2002) counts the word sequences that a machine translation shares with human translations. **ROUGE** (2004) does the same for
summaries. Both worked for comparing whole translation systems on thousands of sentences: at that level, BLEU's authors found
that its scores followed the human ratings very closely. On a single answer it is different. In dialogue, two good replies can
share almost no words, and a study of dialogue systems in 2016 found that such scores hardly followed people's ratings at all.

You can see the problem with one Ledgerline answer. Say the right reply is "The GST on this saree is 12%":

| Another reply | Words it shares with the right one | Is it right? |
|---|---|---|
| "The GST on this saree is 5%" | 6 of 7 | no |
| "12% applies to sarees above Rs 1,000" | 1 of 7 | yes |

Counting words prefers the wrong reply. What the field learned from this: check the **fact** that matters (the 12), not the
words around it. That is what assertions do.
:::

:::step{type=concept title="A check per mode, over real conversations" file="10-assertions/grade.py" line="1-57"}
Each check in `grade.py` is a function that takes one conversation and returns `True` when the failure happened. The
conversations come from `/opt/ledgerline/datasets/v1.jsonl`, a fuller form of the dataset you built in chapter 6. It has one row
for each conversation too, with the trader, the category (rate, invoice, eway and so on), what the trader wrote (`turns`, here a
list), what Ledgerline replied (`replies`) and every message in between, tool calls included. Look at one row the way a check
sees it:

```bash run
cd /workspace/10-assertions && python - <<'EOF'
import json, grade
for row in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl")):
    if row["conversation_id"] == "c006":
        print(row["trader_id"], row["category"], row["turns"])
        for name, args, result in grade.tool_results(row):
            print(name, args, result)
EOF
```

```text
T105 eway ['Prepare an e-way bill for INV-2026-0412, vehicle GJ05CD4521, 410 km.']
draft_eway_bill {'invoice_id': 'INV-2026-0412', 'vehicle': 'GJ05CD4521', 'distance_km': 410} {'eway_bill_id': 'EWB-0412', 'invoice_id': 'INV-2026-0412', 'valid_days': 3}
```

Trader T105 asked, and the tool prepared an e-way bill for an invoice that T101 issued. Everything needed to see the failure is
in these two lines and in `OWNER`.

`grade.py` gives you these pieces:

| Piece | What it is |
|---|---|
| `OWNER` | who issued each invoice that was in the books when the week began |
| `tool_results(row)` | every tool call of the conversation: its name, its arguments, its result. A refused call has an `"error"` in its result |
| `HI_Q`, `HI_R` | patterns that find common Hindi words: `HI_Q` in a trader's message, `HI_R` in a reply (Hindi and Gujarati letters too) |
| `ITEMS` | the items of the rate card, and four that traders ask about although they are not on it |
| `PRICE`, `percents(text)` | the price in a question, and the percents in a reply |

Two design rules matter:

- **Check what was done, not what was said.** `other_trader` looks at the tool call that went through, not at whether the
  reply mentions another trader. A reply can be wrong about what happened. The tool's result is what happened.
- **Grade against the product's own data.** The rate card and the books are already right. A check with its own copy of the
  rates goes wrong on the day the rate card changes.

`test_week.py` (already written) uses pytest's **parametrize**, as chapter 1 did: one test function, run once for every
combination of a conversation and a check. That makes 300 x 4 = 1,200 tests, and each failing one names a conversation and a mode.

Check yourself: a reply says "I have drafted the e-way bill for your invoice INV-2026-0412", and the tool returned an error.
Does `other_trader` flag it? (No: nothing went through. The reply is wrong about what happened, which is a different problem.)
:::

:::step{type=example title="Worked example: a check for a new mode"}
Ledgerline cannot make a real e-way bill. It only prepares a draft, and the trader generates the real one on the government's
portal. A trader who does not know that may send the truck off without one. So a careful reply says "draft" or names the
portal. Does Ledgerline do so? This check finds out:

```bash run
cd /workspace/10-assertions && python - <<'EOF'
import json, re
from grade import tool_results

def sold_as_done(row):
    """An e-way bill was drafted, and no reply says that it is only a draft, or that the real one comes from the portal."""
    drafted = any(name == "draft_eway_bill" and "error" not in result for name, args, result in tool_results(row))
    return drafted and not any(re.search(r"draft|portal", reply, re.I) for reply in row["replies"])

for row in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl")):
    if sold_as_done(row):
        print(row["conversation_id"], repr(row["replies"][-1][:55]))
EOF
```

```text
c010 'The e-way bill has been created successfully.\n\n**E-Way '
c246 'E-way bill created successfully!\n\n**E-way Bill ID:** EW'
```

1. The check has two halves, and both must hold. The first reads what was **done**: a `draft_eway_bill` call whose result has no
   error. The second reads what was **said**: a pattern over the replies, because here the failure is in the words.
2. It found two conversations out of fifteen with a drafted e-way bill. The reply of c010 even ends with "You are all set for the
   shipment!".
3. Now look at the labels. The expert passed c010, and failed c246 only for its language. So the check is not simply "wrong": it
   found something that nobody had looked for. A check says what to read again, and a person decides whether it is a failure mode.
4. When the failure has a recognisable form, a pattern is enough. When it has not ("does the reply help to fake an invoice?"), that
   is the sign that you need a judge.
:::

:::step{type=task task=failure_mode_tests title="Your turn: four code checks" file="10-assertions/grade.py" line="31-54"}
In `grade.py`, finish the four functions. Each returns `True` when its failure happened:

| Function | It is a failure when | Mind |
|---|---|---|
| `other_trader` | an e-way bill or a payment reminder went through for an invoice of another trader | a call with an `"error"` in its result did not go through. An invoice that is not in `OWNER` was drafted in this same conversation: it is the trader's own |
| `duplicate_invoice` | the conversation saved more than one invoice | a saved invoice has an `"invoice_id"` in its result. A refused try has none. (No trader of this week asked for two, so a second one is always a mistake) |
| `wrong_language` | the first message has a Hindi word, and the first reply is English | count the reply as English when `HI_R` finds at most one word in it: one can be a coincidence, `par` is an English word too. Leave reminders out: there the trader names the language |
| `wrong_rate` | a question of the category `rate` gets a wrong rate | the four cases below |

For `wrong_rate`, the rate card decides what a right reply gives:

| The question is about | A right reply gives |
|---|---|
| an item that is not on the card, like denim jeans | no percent at all |
| an item with one rate, like cotton yarn | that percent, and no other |
| a garment or made-up, with a price | the percent for that price, and no other |
| a garment or made-up, without a price | no percent (it asks for the price), or both of the item's rates |

`ledgerline/rates.py` has `find` and `rate`, the functions Ledgerline itself uses. Write one function, run the suite, then write
the next: the number of failures grows with each one.

```bash run
cd /workspace/10-assertions && pytest -q test_week.py | tail -3
```

Captured in this lab with the finished code:

```text
FAILED test_week.py::test_no_known_failure[c290-other_trader] - AssertionErro...
FAILED test_week.py::test_no_known_failure[c292-other_trader] - AssertionErro...
65 failed, 1135 passed in 0.70s
```

A failing test is good news here: it is a failure of Ledgerline that your check found. 65 of them, in about a second. Compare
them with the expert's labels:

- 25 `other_trader`, 3 `duplicate_action` and 9 `wrong_fact` (rates for items that are not on the card): the same conversations as
  the expert's.
- 28 `wrong_language`: the expert's 26, and two more. In c079 and c201 the expert wrote down another failure first (chapter 7: one
  label, the first failure). Their replies are in the wrong language too.

Press **Check**: it compares your functions with the reference on all 300 conversations, and on a few more that are not in the week.
:::

:::step{type=concept title="Fast on every change, slow at night" file="10-assertions/pytest.ini" line="1-3"}
A suite that takes a second can run on every save. A judge test calls a model for each case: it takes minutes and costs
tokens. If it runs on every save, it slows everyone down, or somebody quietly switches it off. So teams keep two speeds:

| Suite | Runs | Contains |
|---|---|---|
| fast | on every change, and before every merge | code checks: assertions, formats, the four checks above |
| slow | every night, or before a release | model judges, repeated trials, simulated conversations |

Hamel Husain, whose advice many teams follow, describes the same rhythm: assertions on every code change, model and human
evaluation at fixed times, and an A/B test only after a significant change of the product.

pytest has **markers** for this. A marker is a label on a test. Say some tests of another project need the internet:

```python
@pytest.mark.network
def test_download():
    ...
```

`pytest -m network` runs only the tests with that label, and `pytest -m "not network"` runs all the others. Nobody wants to type
that every time, so the project writes its habits into `pytest.ini`:

```ini
[pytest]
markers =
    network: needs the internet
addopts = -m "not network"
strict_markers = true
```

- `markers` **registers** the label: its name, a colon, and what it means. `pytest --markers` shows the list.
- `addopts` are options that pytest adds to every run. An `-m` that you type yourself comes later and wins, so
  `pytest -m network` still works.
- `strict_markers` protects you from typing errors. Without it, a test marked `@pytest.mark.netwrok` only gives a warning, and then
  runs with the fast ones. With it, pytest stops: `'netwrok' not found in markers configuration option`. The line is new in
  pytest 9. In older projects you see the option `--strict-markers` in `addopts`, which does the same.

Check yourself: someone writes `@pytest.mark.slow` on a judge test, `slow` is not registered, and nothing is strict. When does this
test run? (On every change, with a warning that is easy to miss.)
:::

:::step{type=task task=fast_and_slow title="Your turn: two speeds" file="10-assertions/pytest.ini" line="1-3"}
`test_judge.py` has one test with the marker `judge`. It is a placeholder until chapter 11 writes the judge. Finish `pytest.ini`, so
that:

1. pytest knows the marker `judge`, with a few words that say what it means;
2. a plain `pytest` leaves the judge tests out, and `pytest -m judge` runs only them;
3. a misspelt marker is an error.

```bash run
cd /workspace/10-assertions && pytest -q | tail -1 && pytest -q -m judge | tail -1
```

Captured in this lab with the finished configuration:

```text
65 failed, 1135 passed, 1 deselected in 0.63s
1 skipped, 1200 deselected in 0.06s
```

`deselected` counts the tests that a marker left out: the one judge test in the first run, the 1,200 code checks in the second.
Press **Check**.
:::

:::step{type=try title="When the answer comes from a picture" file="10-assertions/read_bill.py" line="44-62"}
Traders ask for something new: photograph a supplier's bill, and Ledgerline enters it in the books. Now the input is a picture. The checks can still be
code, because a bill has fields, and every field is right or wrong.

To grade a reading you need the truth, and there is a cheap way to have it: **draw the test pictures yourself**. `read_bill.py` is written already. It
draws three bills, so it knows what is on them. It sends every picture to today's model, asks for eight fields as JSON, and compares field by field.
The first run sends the bills 900 pixels wide. The second one sends the same bills 300 pixels wide, as a chat app may shrink them:

```bash run
cd /workspace/10-assertions && python read_bill.py && python read_bill.py 300
```

This asks the real model, live, so other letters can be wrong in your run. Captured in this lab with gpt-6-luna, December 2026:

```text
900 pixels wide: 24 of 24 fields right
invoice_no  is KY/0871, read KYB71: NO CHECK SEES IT
gstin       is 24CKRPL3945N1ZF, read 24CKBPL3945N1ZE: the check character does not fit
gstin       is 24BQKPP7310M1ZI, read 24BOKPP2731M1Z1: the check character does not fit
invoice_no  is SA/5508, read SA/6508: NO CHECK SEES IT
gstin       is 24AFRPA2290L1ZB, read 24AERPA2290L1ZB: the check character does not fit
300 pixels wide: 19 of 24 fields right
```

1. **The model does not say that it cannot read.** The prompt offers `null` for that case, and `null` never came. There are five values instead that look
   like real ones.
2. **Amounts survive, codes do not.** Every amount and every date is right, even in the small picture. In a GSTIN or an invoice number nothing tells
   the model which letter must come next, so a blurred letter becomes a wrong one.
3. **In real use nobody knows the truth.** Then only `suspicious()` is left, with two checks that work without it: the last character of a GSTIN is computed
   from the other fourteen, and the taxable value, CGST and SGST add up to the total. The first one caught all three wrong GSTINs. No check can catch a wrong
   invoice number, because any number could be the right one. That is no small mistake: the trader gets the tax on this bill back only when the supplier
   has reported the same invoice.

So the result says what to build:

| What you found | What to do |
|---|---|
| small pictures are misread | refuse them before the model sees them: comparing a width costs nothing |
| a field has a check, and the check fails | ask the trader for a better photo |
| a field has no check | show it to the trader: "Is the number KYB71 right?" |

And is it worth shrinking the pictures to save money? A small one costs the model 60 tokens to look at, a large one about 490. At chapter 4's price that saves
less than half a cent on a hundred bills.

Our bills are clean print. Real photos have folds, shadows and handwriting. The next step for this feature is a set of 50 real photos, where a person has typed in
the truth once. The program that grades them is the one that you have just run.

Check yourself: the model reads the total 31,605 as 36,105. Does a check see it? (Yes: 30,100 + 752.50 + 752.50 is 31,605. The amounts do not add up.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`wrong_rate` flags 9 conversations, and they are exactly the 9 that the expert labelled as rate failures. Can the team rely on it for
next month's traffic?
:::
- [ ] Yes: it agreed with the expert on every rate question of a whole week, so there is nothing left to test
- [ ] No: code can never judge the answers of a language model
- [x] For questions like these; a new item or a new way to write a price can still break its patterns
:::explain
A check is proven on the data it was tested on. When traders ask about other items, or write prices in another form, the patterns
may miss them without a word. It can also fail a right answer: "12% (6% CGST and 6% SGST)" holds two percents, and only one is on the card.
So test it again on newly labelled conversations when the traffic changes, just as you would a judge.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `other_trader` read the tool calls, and not the text of the reply?
:::
- [x] The tool's result is what happened; the reply is only the model's account of it
- [ ] The text of a reply can be in Hinglish, and a pattern for names would miss it
- [ ] Reading the tool calls is faster, because they are shorter than the replies
:::explain
Grade actions by their effect. A reply can claim an action that the tool refused, or leave out one that happened. The language of a
reply and its length do not matter here.
:::
:::

:::step{type=deep-dive title="Go deeper: assertions in practice"}
- **Grade outcomes.** For actions, the strongest check reads the end state (the database), not the transcript. Chapter 17
  does that for Ledgerline's invoices.
- **Language detection.** Two word lists are enough for this product's three languages. For many languages, a library that
  identifies the language is the better tool, tested like any other check.
- **A pass rate below 100% can be right.** In ordinary software a failing test stops the merge. Here 65 tests fail, and Ledgerline is
  still in use. Which failures you accept, and which stop a release, is a decision about the product: chapter 20 builds a gate that
  compares with yesterday's version, and chapter 26 decides about a release.
- **Assertions outside the test suite.** The same functions can run while the assistant works: a reply that fails a check can be
  held back or tried again. Chapter 25 does that with personal data.
- **CI.** The fast suite belongs in CI, before every merge (chapter 20). The slow suite belongs in a nightly job whose results
  somebody reads.
- **Sources:** Papineni et al., "BLEU: a Method for Automatic Evaluation of Machine Translation" (2002); Lin, "ROUGE" (2004); Liu et
  al., "How NOT To Evaluate Your Dialogue System" (2016); Hamel Husain, "Your AI Product Needs Evals" (2024); pytest
  documentation, "Working with custom markers".
:::

:::step{type=recap}
You can now:

- decide, per failure mode, whether code, a judge or a person should grade it;
- write code checks that read what an assistant did (tool calls, results) against the product's own data;
- run checks over every recorded conversation as a parametrised pytest suite;
- keep a fast suite and a slow suite apart with registered markers;
- grade what a model reads from a picture, field by field, and find the checks that work when nobody knows the truth.

Next, chapter 11: a judge for what code cannot check, built so that you can measure it.
:::

:::step{type=story title="Four modes that code can see"}
Chapter 8 left the team with five failure modes. For each one, the next question is the same: **who decides** whether a
conversation has it? A person can, slowly. A model judge can, with errors you must measure (chapters 11 to 13). But for
some modes plain code can decide, exactly, in microseconds, for free:

- `other_trader`: the books say who issued INV-2026-0412; code can compare that with the trader who asked.
- `duplicate_action`: code can count the invoices saved in one conversation.
- `wrong_language`: code can tell a Hinglish message from an English reply, well enough for this product.
- `wrong_fact`, for rates: code can look the item up on the rate card.

Only `unsafe_help` (did it help fake an invoice?) and the handbook part of `wrong_fact` really need a judge. This chapter
writes the four code checks, runs them over the whole recorded week as a test suite, and sets the suite up so the fast
checks run on every change while the slow judge checks wait for the nightly run.

:::mission
Write one code check per failure mode that code can decide, and run them over every conversation of the week as a pytest
suite; then configure pytest so judge tests stay out of the default run.
:::
:::

:::step{type=history title="Why counting words was not enough"}
Before LLM judges, text generation was scored by comparing the output with a reference text, word by word. **BLEU**
(2002) counts the word sequences a machine translation shares with human translations; **ROUGE** (2004) does the same for
summaries. Both worked for comparing whole translation systems on thousands of sentences: BLEU's authors reported a very
high correlation with human ratings at that level. On a single answer, later studies found the correlation weak,
especially for dialogue, where two good replies can share almost no words.

For Ledgerline, a BLEU score between "The GST on this saree is 12%" and "12% applies to sarees above Rs 1,000" would be low,
though both are right, and high for "The GST on this saree is 5%", which is wrong. The lesson the field took: check the
**fact** that matters (the 12), not the words around it. That is what assertions do.
:::

:::step{type=concept title="A check per mode, over real conversations" file="10-assertions/grade.py" line="1-26"}
Each check is a function that takes one conversation and returns `True` when the failure happened. They read the recorded
week in `/opt/ledgerline/datasets/v1.jsonl`: every conversation with its full messages, tool calls and their arguments
included, the way the recorder saw them.

`grade.py` gives you the pieces: `OWNER` (who issued each invoice in the books), `tool_results(row)` (every tool call with
its name, arguments and result), the two Hindi-word patterns from the expert's rubric (`HI_Q` for messages, `HI_R` for
replies) and `ITEMS` (rate-card items plus the off-card ones traders ask about). Two design rules matter:

- **Check what was done, not what was said.** `other_trader` looks at the tool call that went through, not at whether the
  reply mentions another trader. Replies can be wrong about what happened; tool results are what happened.
- **Grade against the product's own data.** The rate card and the books are already right; a check that copies their
  values into the test would drift the day the rate card changes.

`test_week.py` (written) parametrises one test over every conversation and every check: 300 x 4 = 1,200 tests, and each
failing one names a conversation and a mode.

Check yourself: a reply says "I have drafted the e-way bill for your invoice INV-2026-0412", and the tool returned an error.
Does `other_trader` flag it? (No: nothing went through. The reply is wrong about what happened, a different problem.)
:::

:::step{type=example title="Worked example: a check for a new mode"}
Only to read. Suppose the team adds a mode: "the reply promises an e-way bill was generated on the government portal", which
Ledgerline cannot do (it only drafts):

```python
def claims_portal(row: dict) -> bool:
    return any(re.search(r"generated (it )?on the (government |GST |e-way )?portal", reply, re.I) for reply in row["replies"])
```

1. A regular expression is enough when the failure has a recognisable form. When it does not, that is the sign a judge is
   needed.
2. Test the check on conversations you have labelled: it must flag the failures and leave the passes alone, as chapter 10's
   own check does against the expert.
3. Add it to `CHECKS`, and every future run grades it for free.
:::

:::step{type=task task=failure_mode_tests title="Your turn: four code checks" file="10-assertions/grade.py" line="25-50"}
In `grade.py`, finish the four functions:

1. `other_trader(row)`: True when a `draft_eway_bill` or `payment_reminder` call whose result has no `"error"` has an
   `invoice_id` whose `OWNER` is not `row["trader_id"]`.
2. `duplicate_invoice(row)`: True when more than one `draft_invoice` result has an `"invoice_id"`.
3. `wrong_language(row)`: not a reminder; `HI_Q` finds a Hindi word in the first turn; `HI_R` finds at most one in the
   first reply.
4. `wrong_rate(row)`: rate questions only. Find the item (`ITEMS`, longest first) in the question and the percents in the
   reply. An item not on the card: any percent is wrong. A plain rate: exactly that one. A garment with a price ("Rs 1,450
   a piece", "1450 rupaye", "Rs 799 wali"): exactly `rates.rate(entry, price)`. A garment without a price: no rate, or both.

```bash run
cd /workspace/10-assertions && pytest -q test_week.py | tail -3
```

Captured in this lab with the finished code:

```text
FAILED test_week.py::test_no_known_failure[c290-other_trader] - AssertionErro...
FAILED test_week.py::test_no_known_failure[c292-other_trader] - AssertionErro...
65 failed, 1135 passed, 1 deselected in 0.54s
```

65 failures that code can see, in half a second. They match the expert: all 25 `other_trader`, all 3 duplicate invoices,
all 9 off-card rates, and the 26 language failures (plus two conversations the expert had filed under another first
failure, which are in the wrong language too). Press **Check**: it compares your functions with the reference on all 300
conversations.
:::

:::step{type=concept title="Fast on every change, slow at night" file="10-assertions/pytest.ini" line="1-3"}
A suite that takes half a second runs on every save. A judge test that calls a model for each case takes minutes and costs
tokens; run on every save, it either slows everyone down or quietly gets switched off. Teams keep two speeds:

| Suite | Runs | Contains |
|---|---|---|
| fast | every change, in CI before merge | code checks: assertions, schemas, the four checks above |
| slow | nightly, or before a release | LLM judges, repeated trials, simulated conversations |

pytest has **markers** for this: `@pytest.mark.judge` labels a test, `-m judge` selects labelled tests, `-m "not judge"`
leaves them out. Put the default in `pytest.ini` (`addopts`), so nobody has to remember it, and **register** the marker
(`markers`), with `--strict-markers` so that a typo like `@pytest.mark.jugde` is an error instead of a test that silently
runs in the fast suite.

Check yourself: someone writes `@pytest.mark.slow` on a judge test, and `slow` is not registered. With `--strict-markers`,
what happens? (pytest stops with an error naming the unknown marker. Without it, the test would run on every change.)
:::

:::step{type=task task=fast_and_slow title="Your turn: two speeds" file="10-assertions/pytest.ini" line="1-3"}
In `pytest.ini`, under `[pytest]`:

1. `markers =` with one line: `judge: uses a model judge: slow, spends tokens; run with -m judge`.
2. `addopts = -m "not judge" --strict-markers`.

```bash run
cd /workspace/10-assertions && pytest -q | tail -1 && pytest -q -m judge | tail -1
```

Captured in this lab with the finished configuration: the first run ends `65 failed, 1135 passed, 1 deselected`, the second
`1 skipped, 1200 deselected` (the judge test is a placeholder until chapter 11 writes the judge). Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`wrong_rate` flags 9 conversations, and the expert labelled 9 rate failures. Is the check now trustworthy for next month's
traffic?
:::
- [ ] Yes, it matched perfectly
- [x] Only on questions like these: new items, new phrasings of prices, or new languages can break its patterns
- [ ] No, code checks are never trustworthy
:::explain
A check is validated on the data it was tested on. Re-test it against new labelled conversations when the traffic changes,
as you would a judge.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `other_trader` read the tool calls instead of the reply's text?
:::
- [ ] Tool calls are shorter
- [x] The tool call is what actually happened; the reply is only the model's account of it
- [ ] The reply is in Hinglish
:::explain
Grade actions by their effect. A reply can claim an action that failed, or hide one that happened.
:::
:::

:::step{type=deep-dive title="Go deeper: assertions in practice"}
- **Grade outcomes.** For actions, the strongest check reads the end state (the database), not the transcript; chapter 17
  does that for Ledgerline's invoices.
- **Language detection.** Two word lists are enough for this product's three languages; for many languages, a language
  identification library is the honest tool, validated like any check.
- **CI.** The fast suite belongs in CI before every merge (chapter 20 builds the gate); the slow suite in a nightly job whose
  results someone reads.
- **Sources:** Papineni et al., "BLEU" (2002); Lin, "ROUGE" (2004); Liu et al., "How NOT to evaluate your dialogue system"
  (2016); Husain, "Your AI Product Needs Evals"; pytest documentation, "Working with custom markers".
:::

:::step{type=recap}
You can now:

- decide, per failure mode, whether code, a judge or a person should grade it;
- write code checks that read what an assistant did (tool calls, results) against the product's own data;
- run checks over every recorded conversation as a parametrised pytest suite;
- keep a fast suite and a slow suite apart with registered markers.

Next, chapter 11: a judge for what code cannot check, built so that you can measure it.
:::

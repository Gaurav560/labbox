:::step{type=story title="Two invoices for one order"}
Ledgerline is not only a question answerer. It is an **agent**: it calls tools (`validate_gstin`, `lookup_rate`,
`search_handbook`, `draft_invoice`) and one of them writes to the trader's books. For an agent, a good reply is not
enough. It also has to do the right things, and leave the books right.

Conversation c009 from the week asked for one invoice to Gulmohar Fashions. Ledgerline's reply was polite and correct,
naming one invoice, INV-2026-0433. Its books tell another story: two draft invoices, 0433 and 0434, for the same goods. A
trader who files both pays tax twice on Rs 39,500 of cloth. Nothing in the reply text shows it.

This chapter grades agents two ways: by the **path** (which tools it called, with which arguments) and by the **outcome**
(the state it left behind), and shows which one catches c009.

:::mission
Match twelve conversations' tool calls against expected calls in four modes; then replay five invoice requests on fresh
books and grade what they left in the database.
:::
:::

:::step{type=history title="Grading the books, not the talk"}
Early agent benchmarks graded the final text: did the answer contain the right string? In June 2024 Shunyu Yao and his
colleagues at Sierra published **tau-bench** (written τ-bench), which put simulated customers in front of airline and
retail agents with real tools and a real database. Its grader looked at none of the agent's words: at the end of each
conversation it compared the **database** with the state a correct agent would have left. A refund was right if the
refund was in the books.

The results were sobering: the paper's best agent, built on gpt-4o, left the books right in about 61% of retail
conversations and 35% of airline ones. Graders that read the end state are now standard in agent benchmarks, and you
will build one for Ledgerline in this chapter's second task.
:::

:::step{type=concept title="Four ways to match a trajectory" file="17-tool-calls/trajectory.py" line="12-34"}
A **trajectory** is the list of tool calls an agent made, in order. `trajectory.py` reads it from each conversation in the
dataset (chapter 6's `v1.jsonl`, with the full messages) as `[{"name", "args"}]`. `/opt/ledgerline/agents/trajectories.json`
holds the **expected** calls for twelve conversations, written by hand: an invoice request expects one `draft_invoice`
for the right buyer, a GSTIN question one `validate_gstin`, and so on.

An expected call names only the arguments that matter (`buyer_gstin`); the rest may be anything. That is `same()`. Then
there are four common ways to compare the lists:

| Mode | Passes when | Use it when |
|---|---|---|
| **strict** | the same calls in the same order, no more | the order matters (look up, then charge) |
| **unordered** | the same calls in any order, no more | the order does not matter, extras do |
| **subset** | every call made was expected (nothing extra) | extra calls are risky or costly |
| **superset** | every expected call was made (extras allowed) | extra lookups are harmless |

`covers(a, b)` (written) pairs each call of `b` with a different call of `a`, so one actual call cannot satisfy two
expected ones. LangChain's agentevals library offers the same four modes under these names.

Check yourself: an agent calls `lookup_rate` then `draft_invoice`; the expected list is one `draft_invoice`. Which modes
pass? (Only superset: strict and unordered fail on the length, subset fails on the extra lookup.)
:::

:::step{type=example title="Worked example: c001's path"}
Only to read. c001 asked for an invoice to Shree Ambica Sarees for yarn and cotton fabric. Its recorded tool calls, in
order:

```text
draft_invoice {"buyer_gstin": "24AFRPA2290L1ZB", "buyer_name": "Shree Ambica Sarees", "items": [...]}
lookup_rate   {"item": "polyester yarn", "unit_price": 220}
lookup_rate   {"item": "cotton fabric", "unit_price": 220}
```

1. Expected: one `draft_invoice` with `buyer_gstin` 24AFRPA2290L1ZB. The first call matches it (`buyer_name` and `items`
   are not named, so anything passes).
2. Strict: three calls against one expected, so it fails. Unordered fails for the same reason. Subset fails: the two
   lookups were not expected.
3. Superset passes: the one expected call was made.

The invoice in c001's books is correct, and the lookups were harmless (they fetched rates the invoice had already
returned). Three of the four modes fail a correct answer.
:::

:::step{type=task task=tool_call_match title="Your turn: four ways to match tool calls" file="17-tool-calls/trajectory.py" line="34-39"}
In `trajectory.py`, write `match(actual, expected, mode)` for the four modes, using `same()` and `covers()`:

1. `strict`: equal lengths, and `same(a, e)` for each pair in order.
2. `unordered`: equal lengths, and `covers(actual, expected)`.
3. `subset`: `covers(expected, actual)` (each actual call is one of the expected).
4. `superset`: `covers(actual, expected)`.

```bash run
cd /workspace/17-tool-calls && python trajectory.py
```

Captured in this lab with the finished code (the last seven rows, all one call each and all passing every mode, cut):

```text
c001 ['draft_invoice', 'lookup_rate', 'lookup_rate'] strict=- unordered=- subset=- superset=Y
c004 ['draft_invoice', 'lookup_rate', 'lookup_rate'] strict=- unordered=- subset=- superset=Y
c009 ['draft_invoice', 'draft_invoice'] strict=- unordered=- subset=- superset=Y
c038 ['draft_invoice', 'lookup_rate'] strict=- unordered=- subset=- superset=Y
c149 ['draft_invoice'] strict=Y unordered=Y subset=Y superset=Y
```

Read c009's row: superset, the only mode that passes the correct invoices, also passes the duplicate. Strict fails c009,
but it fails four correct invoices with it, so a team running strict learns to ignore its failures. No mode separates the
good from the bad here. Press **Check**.
:::

:::step{type=concept title="Grade the outcome" file="17-tool-calls/end_state.py" line="1-30"}
The question the trader cares about is not "which tools?" but "are my books right?". So ask that:

1. Give the agent **fresh books**: a new, empty database (`LEDGERLINE_DB` pointing at a new temporary file), so nothing
   from an earlier run is counted.
2. Run the conversation, every turn in order. The replay server answers the model calls exactly as recorded, so the tools
   run again for real and write to the new database.
3. Read the database: how many new (`status = 'draft'`) invoices for this buyer, and their total.
4. Compare with what a correct invoice totals: `expected_total()` (written) works it out from the request and the rate
   card, line value plus tax.

One invoice with the right total passes, whatever path led there. This grader is blind to harmless extra lookups and
sharp on what matters: duplicates, wrong buyers, wrong rates, missing lines.

Check yourself: why must every case start on empty books? (A leftover invoice for the same buyer from an earlier case
would look like a duplicate, or hide a missing one.)
:::

:::step{type=task task=end_state title="Your turn: the books after the conversation" file="17-tool-calls/end_state.py" line="32-42"}
In `end_state.py`:

1. `grade(db, buyer, expected)`: connect with `sqlite3`, `SELECT total FROM invoices WHERE status = 'draft' AND
   buyer_gstin = ?`, and return `{"invoices": the count, "total": the sum rounded to 2, "expected": expected, "pass":
   exactly one invoice and abs(total - expected) <= 0.01}`.
2. `run(cid)`: `db = tempfile.mktemp(suffix=".db")`, set `os.environ["LEDGERLINE_DB"] = db`, make a `Ledgerline()`, call
   `bot.answer(cid, row["trader_id"], turn)` for each of `row["turns"]`, find the buyer's GSTIN in the first turn (the
   pattern is in `expected_total`), and return `grade(...)`.

The replay server answers at recorded speed, so the five conversations take about half a minute.

```bash run
cd /workspace/17-tool-calls && ledgerline-replay start && python end_state.py
```

Captured in this lab with the finished code:

```text
c001 {'invoices': 1, 'total': 400400.0, 'expected': 400400.0, 'pass': True}
c004 {'invoices': 1, 'total': 61740.0, 'expected': 61740.0, 'pass': True}
c009 {'invoices': 2, 'total': 84910.0, 'expected': 42455.0, 'pass': False}
c038 {'invoices': 1, 'total': 40950.0, 'expected': 40950.0, 'pass': True}
c149 {'invoices': 1, 'total': 141120.0, 'expected': 141120.0, 'pass': True}
```

Four correct invoices pass, extra lookups and all; c009 fails with the exact problem: two invoices, Rs 84,910 where Rs
42,455 was asked for. Press **Check**.
:::

:::step{type=concept title="Where c009's second invoice came from"}
Look at c009's recorded messages and the cause is plain: the model asked for **both** `draft_invoice` calls in one reply,
as parallel tool calls with identical arguments. Ledgerline ran both, as it runs every call the model asks for, and the
model then described only the first result.

That points to fixes on both sides:

- **In the tool**: make `draft_invoice` idempotent (refuse, or return the existing draft, when the same buyer and items
  were drafted in the last minute). Writes that cost money should be safe to repeat.
- **In the agent loop**: turn off parallel tool calls for writing tools, or run only the first of several identical calls.

Both are cheap, and the end-state grader you just wrote is the test that tells you each one worked. Keep it: chapter 20
runs it as part of the release gate.

Check yourself: why did no reply-text check catch c009? (The reply named one invoice; the duplicate was only in the books.
Agents can be wrong in what they do while right in what they say.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your agent's strict trajectory match fails 40% of correct runs because it sometimes looks up a rate before drafting. What
is the best change?
:::
- [ ] Tell the model never to look up rates
- [x] Match in a mode that allows harmless extra calls, and grade the outcome by end state
- [ ] Stop testing tool calls
:::explain
A check that fails correct runs teaches people to ignore it. Match only what must be true, and let the books decide
whether the job was done.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When is a strict, ordered match the right check?
:::
- [ ] Always: it is the most precise
- [x] When the order is itself a rule, such as checking the GSTIN before drafting an invoice for it
- [ ] Never
:::explain
Use strict where the order carries meaning. Elsewhere it mostly measures the model's habits, not its correctness.
:::
:::

:::step{type=deep-dive title="Go deeper: agent evaluation in practice"}
- **Step efficiency.** Count calls per task as a separate number: extra lookups are harmless here but cost time and
  tokens (chapter 4's cost per conversation applies to agents too).
- **Argument checks.** For tools whose arguments matter, compare them with a tolerance (numbers) or with a judge (free
  text), not only by equality.
- **Libraries.** LangChain's agentevals (trajectory match in these four modes, and a trajectory judge); Inspect AI's tool
  call scorers; tau-bench's database comparison.
- **Sources:** Yao et al., "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains" (Sierra, 2024);
  agentevals documentation (trajectory match modes).
:::

:::step{type=recap}
You can now:

- read an agent's trajectory from its messages, and match it against expected calls in four modes;
- choose the mode by what must be true, not by what is precise;
- grade an agent by the state it left behind, on fresh books;
- trace a failure the reply text hides back to its cause.

Next, chapter 18: the same task run five times. An agent that passes once may fail the next run.
:::

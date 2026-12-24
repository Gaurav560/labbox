:::step{type=story title="Two invoices for one order"}
Ledgerline does more than answer questions. It is an **agent**: it calls tools (`validate_gstin`, `lookup_rate`,
`search_handbook`, `draft_invoice`), and one of them writes to the trader's books. For an agent, a good reply is not
enough. It also has to do the right things, and leave the books right.

In conversation c009 a trader asked for one invoice to Gulmohar Fashions. Ledgerline's reply was polite and correct. It named
one invoice, INV-2026-0433. The books tell another story: two draft invoices, 0433 and 0434, for the same goods. A
trader who files both pays the tax on Rs 39,500 of cloth twice. Nothing in the reply shows it.

This chapter grades agents in two ways: by the **path** (which tools it called, with which arguments) and by the **outcome**
(the state it left behind). You will see which one catches c009.

:::mission
Match the tool calls of twelve conversations against expected calls, in four modes. Then replay five invoice requests on fresh
books and grade what they left in the database.
:::
:::

:::step{type=history title="Grading the books, not the talk"}
Early agent benchmarks graded the final text: did the answer contain the right string? In June 2024 Shunyu Yao and his
colleagues at Sierra published **tau-bench** (written τ-bench). It put simulated customers in front of airline and
retail agents with real tools and a real database. At the end of each conversation its grader compared the **database** with the
state that a correct agent would have left. A refund was right if the refund was in the books. (When the customer needed a piece of
information, the agent's replies had to contain that too.)

The results were sobering. The paper's best agent, built on gpt-4o, solved about 61% of the retail tasks and 35% of the
airline ones. Many agent benchmarks since then read the end state, and you build such a grader for Ledgerline in this
chapter's second task.
:::

:::step{type=concept title="Four ways to match a trajectory" file="17-tool-calls/trajectory.py" line="8-31"}
A **trajectory** is the list of tool calls that an agent made, in order. `calls()` reads it from a conversation in the
dataset as a list of `{"name": ..., "args": ...}`. `/opt/ledgerline/agents/trajectories.json` holds the **expected** calls for twelve
conversations, written by hand. A request for an invoice expects one `draft_invoice` for the right buyer, a question about a GSTIN
one `validate_gstin`, and so on.

There are four common ways to compare the two lists:

| Mode | Passes when | Use it when |
|---|---|---|
| **strict** | the same calls in the same order, no more and no fewer | the order matters (look up, then charge) |
| **unordered** | the same calls in any order, no more and no fewer | the order does not matter, extra calls do |
| **subset** | every call that was made was expected; some may be missing | extra calls are risky or costly |
| **superset** | every expected call was made; more are allowed | extra lookups are harmless |

LangChain's agentevals library offers the same four modes under these names.

Two helpers in the file are already written. `same(call, expected)` compares two single calls. An expected call names only the
arguments that matter (`buyer_gstin`); the others may be anything. `covers(a, b)` compares two lists: has every call of `b` its own
partner in `a`, in any order? Try it with a few made-up calls:

```bash run
cd /workspace/17-tool-calls && python - <<'EOF'
from trajectory import covers
look_up = {"name": "lookup_rate", "args": {"item": "saree"}}
search = {"name": "search_handbook", "args": {"query": "late fee"}}
print(covers([look_up, search], [search]))
print(covers([search], [look_up, search]))
print(covers([search], [search, search]))
EOF
```

```text
True
False
False
```

1. The one call of the second list has a partner in the first list. The lookup stays over, and `covers` does not mind.
2. The lookup in the second list has no partner. So it matters which list comes first.
3. The first list has one search, and the second needs two. One call cannot be the partner of two.

Check yourself: an agent calls `lookup_rate`, then `draft_invoice`. The expected list is one `draft_invoice`. Which modes
pass? (Only superset. Strict and unordered fail because there are two calls instead of one, and subset fails because nobody expected
the lookup.)
:::

:::step{type=example title="Worked example: c001's path" file="17-tool-calls/trajectory.py" line="12-15"}
In c001 a trader asked for an invoice to Shree Ambica Sarees, for yarn and cotton fabric. These are Ledgerline's calls and the
expected one:

```bash run
cd /workspace/17-tool-calls && python - <<'EOF'
from trajectory import EXPECTED, ROWS, calls
for call in calls(ROWS["c001"]):
    print(call["name"], call["args"])
print("expected:", EXPECTED["c001"]["expected"])
EOF
```

```text
draft_invoice {'buyer_gstin': '24AFRPA2290L1ZB', 'buyer_name': 'Shree Ambica Sarees', 'items': [{'item': 'polyester yarn', 'qty': 500, 'unit_price': 220}, {'item': 'cotton fabric', 'qty': 1200, 'unit_price': 220}]}
lookup_rate {'item': 'polyester yarn', 'unit_price': 220}
lookup_rate {'item': 'cotton fabric', 'unit_price': 220}
expected: [{'name': 'draft_invoice', 'args': {'buyer_gstin': '24AFRPA2290L1ZB'}}]
```

1. The first call matches the expected one: the same tool and the same `buyer_gstin`. The expected call does not name `buyer_name`
   and `items`, so they may be anything.
2. Strict and unordered fail: three calls against one.
3. Subset fails: the two lookups were not expected.
4. Superset passes: the one expected call was made.

The invoice in c001's books is correct. The lookups were harmless, because they fetched rates that the invoice had already
returned. So three of the four modes fail a correct piece of work.
:::

:::step{type=task task=tool_call_match title="Your turn: four ways to match tool calls" file="17-tool-calls/trajectory.py" line="34-37"}
In `trajectory.py`, write `match(actual, expected, mode)`. `actual` is the list of calls that the agent made, `expected` the list
written by hand, and `mode` one of the four names in the table. It returns True or False.

`same()` and `covers()` do the comparing. Your work is to decide, for each mode, what has to be compared with what, and when the
number of calls counts too.

```bash run
cd /workspace/17-tool-calls && python trajectory.py
```

`Y` means that the mode passes the conversation:

```text
c001 ['draft_invoice', 'lookup_rate', 'lookup_rate'] strict=- unordered=- subset=- superset=Y
c004 ['draft_invoice', 'lookup_rate', 'lookup_rate'] strict=- unordered=- subset=- superset=Y
c009 ['draft_invoice', 'draft_invoice'] strict=- unordered=- subset=- superset=Y
c038 ['draft_invoice', 'lookup_rate'] strict=- unordered=- subset=- superset=Y
c149 ['draft_invoice'] strict=Y unordered=Y subset=Y superset=Y
c002 ['validate_gstin'] strict=Y unordered=Y subset=Y superset=Y
c011 ['validate_gstin'] strict=Y unordered=Y subset=Y superset=Y
c014 ['validate_gstin'] strict=Y unordered=Y subset=Y superset=Y
c012 ['lookup_rate'] strict=Y unordered=Y subset=Y superset=Y
c017 ['lookup_rate'] strict=Y unordered=Y subset=Y superset=Y
c013 ['lookup_rate'] strict=Y unordered=Y subset=Y superset=Y
c044 ['search_handbook'] strict=Y unordered=Y subset=Y superset=Y
```

Compare c009's row with the three rows around it. They are the same. c001, c004 and c038 are correct invoices, and c009 is the
duplicate:

- superset, the only mode that passes all the correct invoices, passes the duplicate too;
- the other three fail the duplicate, and three correct invoices with it. A team that sees such failures every day learns to ignore
  them.

No mode separates the good from the bad here. Press **Check**.
:::

:::step{type=concept title="Grade the outcome" file="17-tool-calls/end_state.py" line="16-29"}
The trader does not ask "which tools did you call?". The trader asks "are my books right?". So ask that:

1. Give the agent **fresh books**: a new database file. Then nothing from an earlier run is counted.
2. Play the conversation, every turn in order. The replay server gives the recorded model answers. The tools run again for
   real and write to the new database.
3. Read the database: which new invoices are there for this buyer, and what is their total?
4. Compare this with a correct invoice. `expected_total()` is already written. It works the total out from the request and the rate
   card, each line's value plus its tax.

One invoice with the right total passes, whatever path led there. This grader does not care about an extra lookup. It does see
duplicates, wrong rates, missing lines, and an invoice for the wrong buyer.

"Fresh" does not mean empty. Ledgerline finds its database through the environment variable `LEDGERLINE_DB`, and puts three old
invoices into every new file. Look at them:

```bash run
cd /workspace/17-tool-calls && rm -f /tmp/books.db && LEDGERLINE_DB=/tmp/books.db python - <<'EOF'
from ledgerline import store
for row in store.connect().execute("SELECT id, buyer_name, buyer_gstin, total, status FROM invoices"):
    print(*row)
EOF
```

```text
INV-2026-0412 Gulmohar Fashions 27AJCPK9051T1ZG 80640.0 unpaid
INV-2026-0419 Rangoli Textiles 24BGHPM1063R1Z1 64960.0 unpaid
INV-2026-0423 Meghdoot Silks 24AHPPD4821K1ZB 26775.0 paid
```

Gulmohar Fashions, c009's buyer, already has one. What tells a new invoice from an old one is its status: `draft_invoice` saves new ones
with the status `draft`.

Check yourself: why must every case start on fresh books? (A draft for the same buyer from an earlier case
would look like a duplicate, or hide a missing one.)
:::

:::step{type=task task=end_state title="Your turn: the books after the conversation" file="17-tool-calls/end_state.py" line="32-41"}
In `end_state.py`, finish two functions.

`grade(db, buyer, expected)` reads the database file `db` and returns a dict:

| Key | Value |
|---|---|
| `invoices` | how many new invoices this buyer has (`buyer` is a GSTIN) |
| `total` | their totals added up, rounded to 2 places; 0 when there is none |
| `expected` | the expected total, as it was given |
| `pass` | True when there is exactly one new invoice and its total is at most 0.01 away from the expected one |

Why "at most 0.01 away" and not "equal"? The totals are floats, and two ways of adding up the same lines can differ in a far decimal
place. `abs(a - b)` is the distance between two numbers.

Try it before you go on. This command pretends that Gulmohar's old invoice is new, and then asks for two buyers:

```bash run
cd /workspace/17-tool-calls && rm -f /tmp/books.db && LEDGERLINE_DB=/tmp/books.db python - <<'EOF'
from end_state import grade
from ledgerline import store
books = store.connect()
books.execute("UPDATE invoices SET status = 'draft' WHERE id = 'INV-2026-0412'")
books.commit()
print(grade("/tmp/books.db", "27AJCPK9051T1ZG", 80640.0))
print(grade("/tmp/books.db", "24BGHPM1063R1Z1", 64960.0))
EOF
```

```text
{'invoices': 1, 'total': 80640.0, 'expected': 80640.0, 'pass': True}
{'invoices': 0, 'total': 0, 'expected': 64960.0, 'pass': False}
```

`run(cid)` plays one conversation on fresh books with a new `Ledgerline()`, and returns its grade. `ROWS[cid]` has the conversation's
`trader_id` and its `turns`. `bot.answer(cid, trader_id, turn)` plays one turn. The buyer's GSTIN is in the first turn, and
`expected_total()` shows how to find it. `tempfile.mkdtemp()` makes a new empty folder and returns its path: a good place for a new
database file.

```bash run
cd /workspace/17-tool-calls && LEDGERLINE_REPLAY_SPEED=20 ledgerline-replay start && python end_state.py
```

```text
replay server running on 127.0.0.1:8700 ({"recorded":2444,"recording":false,"speed":20.0})
c001 {'invoices': 1, 'total': 400400.0, 'expected': 400400.0, 'pass': True}
c004 {'invoices': 1, 'total': 61740.0, 'expected': 61740.0, 'pass': True}
c009 {'invoices': 2, 'total': 84910.0, 'expected': 42455.0, 'pass': False}
c038 {'invoices': 1, 'total': 40950.0, 'expected': 40950.0, 'pass': True}
c149 {'invoices': 1, 'total': 141120.0, 'expected': 141120.0, 'pass': True}
```

Four correct invoices pass, with their extra lookups. c009 fails, and the numbers say why: two invoices for Rs 84,910, where one for Rs
42,455 was asked for. Press **Check**.
:::

:::step{type=concept title="Where c009's second invoice came from"}
Count the calls in c009's messages, one assistant message at a time:

```bash run
cd /workspace/17-tool-calls && python - <<'EOF'
from trajectory import ROWS
for message in ROWS["c009"]["messages"]:
    if message.get("tool_calls"):
        asked = [call["function"] for call in message["tool_calls"]]
        print(len(asked), "calls in one message:", [f["name"] for f in asked])
        print("the same arguments:", asked[0]["arguments"] == asked[1]["arguments"])
EOF
```

```text
2 calls in one message: ['draft_invoice', 'draft_invoice']
the same arguments: True
```

The model asked for **both** in one message, as parallel tool calls with identical arguments. Ledgerline ran both, as it runs every call
that the model asks for. Then the model described only the first result.

There are repairs on both sides:

- **In the tool.** Make `draft_invoice` **idempotent**: asked for the same invoice twice, it saves one and returns it both times. A
  tool that writes should be safe to repeat.
- **In the agent loop.** Ask the model for one tool call at a time (`parallel_tool_calls=False` in the request), or run identical
  calls of one message only once.

Chapter 20 makes the repair in the tool. A grader that reads the books, like yours, is the test that shows whether such a repair works.

Check yourself: why did no check of the reply text catch c009? (The reply named one invoice. The duplicate was only in the books.
An agent can say the right thing and do the wrong one.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your agent's strict trajectory match fails 40% of correct runs, because the agent sometimes looks up a rate before it drafts. What
is the best change?
:::
- [ ] Tell the model in the system prompt to stop looking up rates, so that every path is the same
- [x] Allow harmless extra calls, and let the end state decide whether the job was done
- [ ] Stop testing the tool calls, because a model never takes exactly the same path twice
:::explain
A check that fails correct runs teaches people to ignore it. Match only what must be true. The lookups do no harm, and forbidding them
would make the agent worse to please the test.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When is a strict, ordered match the right check?
:::
- [ ] For every agent, because it is the most precise of the four modes
- [ ] When the agent writes to a database, because every write is risky
- [x] When the order is itself a rule, such as checking a GSTIN before drafting an invoice for it
:::explain
Use strict where the order carries meaning. In other places it mostly measures the model's habits. For writes, read what was written: that
is the end state.
:::
:::

:::step{type=deep-dive title="Go deeper: agent evaluation in practice"}
- **Count the steps.** Keep the number of calls per task as a number of its own. Extra lookups are harmless here, but they cost time and
  tokens (chapter 4's cost per conversation applies to agents too).
- **Compare arguments with care.** For numbers, allow a small tolerance. For free text, such as the note on an invoice, use a judge. Plain
  equality fails too often.
- **Libraries.** LangChain's agentevals has trajectory matching in these four modes and a judge for trajectories. Inspect AI has tools
  for agent tasks in sandboxes. tau-bench compares databases.
- **Sources:** Yao and others, "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains" (Sierra, 2024);
  agentevals documentation (trajectory match modes).
:::

:::step{type=recap}
You can now:

- read an agent's trajectory from its messages, and match it against expected calls in four modes;
- choose the mode by what must be true, and not by what is most precise;
- grade an agent by the state it left behind, on fresh books;
- trace a failure that the reply hides back to its cause.

Next, chapter 18: the same task run five times. An agent that passes once may fail the next run.
:::

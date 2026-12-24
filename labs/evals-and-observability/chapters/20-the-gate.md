:::step{type=story title="Better on average, worse where it costs"}
Chapter 14 compared prompt v2 with v1, and the answer was clear: 88.0% of the conversations pass against 78.7%, far more than luck
explains. The team is ready to ship v2.

Before it goes out, run it through the checks one more time, failure mode by failure mode. v2 repaired 26 replies in the wrong
language and all 9 wrong rates. It also saves **two invoices in seven conversations where v1 saved one**. In v2's
week, 9 conversations leave two invoices in the books, against 3 for v1. A duplicate invoice means a trader who pays tax
twice. An average cannot show this. A gate for each failure mode can.

:::mission
Write a release gate that compares a candidate with the current release, mode by mode, and blocks on new failures. Then
repair the duplicates in the tool, run the invoice conversations again, and gate again.
:::
:::

:::step{type=history title="Stop the line"}
In 1896 Sakichi Toyoda built a power loom in Japan with a small device that became famous: when the weft thread
broke, the loom **stopped itself**. So it could not weave metres of faulty cloth while nobody was watching. His automatic loom of
1924 kept the principle. Toyota later made it a principle of its car factories, called *jidoka*, and gave the workers a cord to
stop the line when they see a defect.

A release gate is the same idea for software: an automatic check that stops a change before it reaches customers, and says
which thread broke. Continuous integration (CI) systems run it on every proposed change. A gate that blocks keeps the
change out of production until somebody repairs it, or decides under their own name to let it pass.
:::

:::step{type=concept title="A gate for each failure mode" file="20-the-gate/gate.py" line="1-24"}
The gate reads two runs of the same conversations: the **baseline** (the release that is live now) and the **candidate** (the one that
wants to replace it). `grade.py` has the code checks of chapter 10, with one change that is explained below. For each failure mode the
gate asks what happened to every conversation. An example with four of them:

| Conversation | Baseline | Candidate | It is |
|---|---|---|---|
| c1 | fails | passes | **fixed** |
| c2 | fails | fails | an old failure |
| c3 | passes | fails | **new** |
| c4 | passes | passes | fine |

Before: 2 failures. After: 2 failures. A total sees no change at all. But c3 was right last week, and now it is wrong.

The rule is made for each mode: **block when there are more new failures than `ALLOWED_NEW` allows**. Fixes in one mode never pay for
new failures in another. Modes that write to the books, touch another trader's data or state a wrong rate allow none. Wrong language
allows 3. At temperature 0.2 a reply can come out in another language on the next run, just as the invoices in chapter 18 came out
differently, and a gate that blocks on chance gets switched off.

Two things the gate does **not** do. It does not block on old failures: `other_trader` fails 25 times in both runs. That
is a known bug on the list of work, and no reason to hold back every other release. And it does not use averages. So it sees
what the pass rate in chapter 14 could not show.

Check yourself: a candidate repairs 40 replies in the wrong language and brings 1 new `other_trader` failure. Pass or block?
(Block. This mode allows 0 new failures, and the repaired replies do not buy it back.)
:::

:::step{type=task task=regression_gate title="Your turn: a gate for each failure mode" file="20-the-gate/gate.py" line="27-38"}
In `gate.py`, write two functions.

`compare(baseline, candidate)` gets the two runs. Each is a dict from a conversation's id to the conversation. Only conversations that
are in both runs count. Return a dict with one entry for every mode in `grade.CHECKS`, which is a dict from the name of a mode to its
check. A check gets a conversation and returns True when it **fails** in this mode. An entry has four keys:

| Key | Value |
|---|---|
| `before` | how many conversations fail in the baseline |
| `after` | how many fail in the candidate |
| `new` | the sorted list of ids that fail only in the candidate |
| `fixed` | the sorted list of ids that fail only in the baseline |

`verdict(report)` gets this dict and returns a list of reasons, one text for every mode with more new failures than `ALLOWED_NEW`
allows. For example: `wrong_language: 5 new, 3 allowed`. An empty list means that the candidate passes.

```bash run
cd /workspace/20-the-gate && python gate.py /opt/ledgerline/datasets/v1.jsonl /opt/ledgerline/datasets/v2.jsonl; echo "exit code $?"
```

```text
mode               before  after  new  fixed  allowed
other_trader           25     25    0      0        0 
duplicate_action        3      9    7      1        0 c001 c004 c010 c019 c022 c057 c261
wrong_language         28      2    0     26        3 
wrong_fact              9      0    0      9        0 
VERDICT: BLOCK duplicate_action: 7 new, 0 allowed
exit code 1
```

The last line is what makes it a gate. Every program ends with an **exit code**, and `$?` holds the one of the last command. 0 means that all
went well. `gate.py` ends with 1 when it blocks, and CI stops on anything but 0. `evals.yml` in the folder shows where the gate sits in a
GitHub Actions workflow. Press **Check**.
:::

:::step{type=concept title="Repair the cause, not the prompt" file="20-the-gate/candidate.py" line="1-15"}
v2 says "Call draft_invoice once per invoice". The model still asks for two identical calls in one message now and then (chapter 17 found
this). Another line in the prompt is unlikely to stop it for good. Repair it where the damage happens: make
`draft_invoice` **idempotent**. The same request a second time then returns the invoice that the first one drafted, and saves nothing.

For that, the tool needs a memory: which requests were already done, and what was their result? In this chapter the memory is `DRAFTED`,
a dict that lives as long as the program. In production you keep it in the database, so that it survives a restart. The
text or number that identifies a request is called an **idempotency key**.

What belongs in the key? Everything that makes two requests the same one, and nothing less. In our evaluation every conversation has books of its
own, so the path of the books tells the conversations apart. In production all conversations share one database, and a trader may well sell the same
goods to the same buyer again next week. That is a new sale and needs a new invoice. There the key also holds the id of the conversation.

A dict can only use fixed things as keys: texts, numbers, or tuples of them. A list of items will not do. `json.dumps` turns any
list or dict into a text. Look at what `sort_keys` changes:

```bash run
python3 - <<'EOF'
import json
a = {"item": "saree", "qty": 5}
b = {"qty": 5, "item": "saree"}
print(json.dumps(a), json.dumps(b))
print(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
EOF
```

```text
{"item": "saree", "qty": 5} {"qty": 5, "item": "saree"}
{"item": "saree", "qty": 5} {"item": "saree", "qty": 5}
```

Both dicts mean the same. Only the sorted texts are equal.

This is also the one change in `grade.py`: `duplicate_invoice` now counts **different invoice ids**, not successful calls. After the repair the
model may still call the tool twice, but both calls return the same invoice. The check must count what was saved, or it would fail
the repaired version for something harmless.

The candidate is prompt v2 with the repaired tool. `candidate.py` plays only the fifty conversations about invoices again. The others
cannot have changed, so they are taken from v2's run as they are. Real gates save time and money in the same way: run again
only what the change can affect.

Check yourself: why must the repeat return exactly the first result, and not `{"note": "already drafted"}`? (The model reads the
result. Two equal results tell it plainly that one invoice exists. A note without a number would leave it guessing. And here, any other
result would also have no recorded answer.)
:::

:::step{type=task task=idempotent_fix title="Your turn: repair the tool, gate again" file="20-the-gate/candidate.py" line="18-21"}
In `candidate.py`, write `draft_invoice_once(trader_id, args)`. Ledgerline calls it in place of the original tool. `args` has
`buyer_gstin`, `buyer_name` and `items`, a list of dicts.

- A new request drafts the invoice with `ORIGINAL(trader_id, args)` and returns its result.
- The same request again saves nothing and returns exactly the first result.
- Two requests are the same when they concern the same books, the same trader, the same buyer and the same items. The order of the
  fields inside an item does not matter. The path of the books is in `os.environ["LEDGERLINE_DB"]`.
- A request that failed, for example because the GSTIN is invalid, is not remembered: it can be tried again. A result with an
  `invoice_id` is a success.

Try it with one order, the same order again, and a changed one:

```bash run
cd /workspace/20-the-gate && LEDGERLINE_DB=$(mktemp -d)/books.db python - <<'EOF'
from candidate import draft_invoice_once
order = {"buyer_gstin": "24AYTPJ8814D1Z8", "buyer_name": "Kesar Kurtis", "items": [{"item": "kurti set", "qty": 60, "unit_price": 650}]}
print(draft_invoice_once("T108", order)["invoice_id"])
print(draft_invoice_once("T108", order)["invoice_id"])
order["items"][0]["qty"] = 61
print(draft_invoice_once("T108", order)["invoice_id"])
EOF
```

```text
INV-2026-0433
INV-2026-0433
INV-2026-0434
```

Then build the candidate and gate it. The fifty conversations take about 25 seconds:

```bash run
cd /workspace/20-the-gate && LEDGERLINE_REPLAY_SPEED=20 ledgerline-replay start && python candidate.py && python gate.py /opt/ledgerline/datasets/v1.jsonl candidate.jsonl
```

```text
replay server running on 127.0.0.1:8700 ({"recorded":2444,"recording":false,"speed":20.0})
10 invoice conversations run again
20 invoice conversations run again
30 invoice conversations run again
40 invoice conversations run again
50 invoice conversations run again
300 conversations in candidate.jsonl
mode               before  after  new  fixed  allowed
other_trader           25     25    0      0        0 
duplicate_action        3      0    0      3        0 
wrong_language         28      2    0     26        3 
wrong_fact              9      0    0      9        0 
VERDICT: PASS 
```

The duplicates fell from 9 to 0, and the prompt did not change. Press **Check**.
:::

:::step{type=try title="What the model still does"}
Look at the conversations in which the model called `draft_invoice` more than once, and at what each call returned:

```bash run
cd /workspace/20-the-gate && python - <<'EOF'
import json
from grade import tool_results
for line in open("candidate.jsonl"):
    row = json.loads(line)
    results = [result.get("invoice_id", "error") for name, _, result in tool_results(row) if name == "draft_invoice"]
    if len(results) > 1:
        print(row["conversation_id"], results)
EOF
```

```text
c001 ['INV-2026-0433', 'INV-2026-0433']
c003 ['error', 'error']
c004 ['INV-2026-0433', 'INV-2026-0433']
c010 ['INV-2026-0433', 'INV-2026-0433']
c019 ['INV-2026-0433', 'INV-2026-0433']
c022 ['INV-2026-0433', 'INV-2026-0433']
c057 ['INV-2026-0433', 'INV-2026-0433']
c063 ['error', 'error']
c086 ['error', 'error']
c118 ['INV-2026-0433', 'INV-2026-0433']
c201 ['INV-2026-0433', 'INV-2026-0433']
c246 ['error', 'error']
c261 ['INV-2026-0433', 'INV-2026-0433']
```

The model still asks twice in thirteen conversations. In nine of them the second call got the first invoice back. Without the repair, these
are the 9 duplicates of v2. In the other four both calls failed, because the GSTIN was not valid, and nothing was saved. The model's habit is
still there. It can no longer do damage.
:::

:::step{type=concept title="Keeping a gate honest"}
A gate is a test, and a test needs care too:

- **Try it with a bad change now and then**, and make sure that it blocks. v2 was a real one: a prompt that
  looked better and saved more duplicates.
- **Keep the conversations fixed, and give them a version**, like the golden set (chapter 9). Compare two runs only on the same conversations.
- **Write down every override.** Sometimes a release has to go out with a known new failure. Then a person accepts it under their own name, with a
  reason, and the next release gets no such exception.
- **Know what it cannot see.** This gate runs code checks only. Chapter 11's judge can run beside it, on a sample, and
  chapter 14's intervals say whether a drop is real.

Check yourself: the gate passes for weeks, and then it blocks a change that only gave the greeting new words. What do you look at first?
(The new failures themselves. Which mode blocked? Are these conversations really worse, or does a check react to the new words?)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the gate count new failures for each mode, instead of comparing the total number of failures?
:::
- [ ] The totals of two runs can never be compared, because the model answers a little differently each time
- [x] A big improvement in one mode can hide a costly new failure in another
- [ ] Counting for each mode is faster, because a check can stop at the first failure
:::explain
v2's total fell from 64 failing conversations to 36, while the duplicates went from 3 to 9. A rule for each mode keeps every kind of failure
visible.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
After the repair, the model still calls draft_invoice twice in some conversations. Is that a problem?
:::
- [ ] Yes: the trader sees two different invoice numbers, although the books hold only one
- [ ] Yes: the gate has to block it, because the prompt says "once per invoice"
- [x] Not for the books: the second call saves nothing, and only costs a little time
:::explain
Grade what matters: the invoices that were saved. Both calls return the same number. Count extra calls separately, as a question of cost and
speed (chapter 17's "Go deeper").
:::
:::

:::step{type=deep-dive title="Go deeper: gates in practice"}
- **Stored answers.** Keep model answers and look them up by request, as the replay server does. Then unchanged cases cost nothing on the
  next run. The number of the trial (chapter 18) and the version of the model belong to what identifies a request.
- **Fast and slow suites.** Run code checks on every change, the golden set and the judge on every release candidate, and the long
  conversations with simulated traders (chapter 19) once a night.
- **Ready-made tools.** promptfoo runs suites from the command line and ends with exit code 100 when a test fails, so it can sit
  where `gate.py` sits. Inspect AI writes its scores to a log file, which a script like yours can read.
- **Two runs, one set of rules.** The gate and the baseline must use the same `grade.py`. When a check changes, grade the baseline
  again.
- **Sources:** Toyota Motor Corporation, "Toyota Production System" (the looms of 1896 and 1924, jidoka); Husain and Shankar, LLM evals
  FAQ (evals in CI and in production); GitHub Actions documentation; promptfoo documentation, command line.
:::

:::step{type=recap}
You can now:

- gate a release by new failures in each failure mode, with a rule for each;
- see a new failure that a better average hides;
- repair a failure in the tool instead of the prompt, and count what was saved rather than what was called;
- run again only what a change can affect, and make CI stop when the gate blocks.

Next, chapter 21: after the release, judging live traffic, and choosing the conversations that a person should read.
:::

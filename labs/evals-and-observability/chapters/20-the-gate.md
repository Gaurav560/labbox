:::step{type=story title="Better on average, worse where it costs"}
Chapter 14 compared prompt v2 with v1 and the answer was clear: 88.0% against 78.7%, a significant improvement. The team is
ready to ship v2.

Before it goes out, run it through the checks one more time, failure mode by failure mode. v2 fixed 26 wrong-language
replies and all 9 wrong rates. It also saves **duplicate invoices in seven conversations where v1 did not**: in v2's
week, 9 conversations leave two invoices in the books, against 3 for v1. A duplicate invoice means a trader paying tax
twice. An average cannot see this; a gate per failure mode can.

:::mission
Write a release gate that compares a candidate with the current release, mode by mode, and blocks on new failures; then
fix the duplicates in the tool, rerun the invoice conversations, and gate again.
:::
:::

:::step{type=history title="Stop the line"}
In 1924 Sakichi Toyoda finished his Type G automatic loom in Japan. One of its features became famous: when a single thread
broke, the loom **stopped itself**, so it could not weave metres of faulty cloth while nobody was watching. Toyota later
made the idea a principle of its car factories, *jidoka*, and gave every worker a cord (the *andon*) to stop the line on
seeing a defect.

A release gate is the same idea for software: an automatic check that stops a change before it reaches customers, and says
which thread broke. Continuous integration (CI) systems run it on every proposed change, and a failing gate keeps the
change out of production until someone fixes it or decides, by name, to override it.
:::

:::step{type=concept title="A gate per failure mode" file="20-the-gate/gate.py" line="1-25"}
The gate reads two runs of the same conversations: the **baseline** (the release that is live now) and the **candidate**.
`grade.py` is chapter 10's code checks, with one change explained below. For each failure mode it finds:

- **before** and **after**: how many conversations fail in each run;
- **new**: the ids failing in the candidate that passed in the baseline;
- **fixed**: the ids failing in the baseline that pass in the candidate.

The rule is per mode: **block when the new failures are more than `ALLOWED_NEW` allows**. Fixes in one mode never pay for
new failures in another. Modes that write to the books or touch another trader's data allow none. Wrong language allows 3,
because at temperature 0.2 a few replies change language from run to run anyway (chapter 18), and a gate that blocks on noise
gets switched off.

Two things the gate does **not** do. It does not block on old failures: other_trader fails 25 times in both runs, and that
is a known bug on the backlog, not a reason to hold every other release. And it does not use averages, which is why it saw
what chapter 14 could not.

One change to `grade.py`: `duplicate_invoice` now counts **distinct invoice ids**, not draft_invoice results. You will see
why in the second task.

Check yourself: a candidate fixes 40 wrong-language replies and introduces 1 new other_trader failure. Pass or block?
(Block. 0 new other_trader failures are allowed, and fixed language does not buy it back.)
:::

:::step{type=task task=regression_gate title="Your turn: a gate per failure mode" file="20-the-gate/gate.py" line="27-38"}
In `gate.py`, write:

1. `compare(baseline, candidate)`: for each `mode, check` in `grade.CHECKS`, over the ids in both runs, the sets of
   failing ids in each, and `{"before", "after", "new", "fixed"}` (counts for the first two, sorted id lists for the rest).
2. `verdict(report)`: a reason string `f"{mode}: {len(new)} new, {allowed} allowed"` for every mode over its allowance.

```bash run
cd /workspace/20-the-gate && python gate.py /opt/ledgerline/datasets/v1.jsonl /opt/ledgerline/datasets/v2.jsonl; echo "exit code $?"
```

Captured in this lab with the finished code:

```text
mode               before  after  new  fixed  allowed
other_trader           25     25    0      0        0
duplicate_action        3      9    7      1        0 c001 c004 c010 c019 c022 c057 c261
wrong_language         28      2    0     26        3
wrong_fact              9      0    0      9        0
VERDICT: BLOCK duplicate_action: 7 new, 0 allowed
exit code 1
```

Exit code 1 is what makes it a gate: CI stops on it. `evals.yml` in the folder shows where it sits in a GitHub Actions
workflow. Press **Check**.
:::

:::step{type=concept title="Fix the cause, not the prompt" file="20-the-gate/candidate.py" line="1-16"}
v2 says "Call draft_invoice once per invoice", and the model still sometimes asks for two identical calls in one reply
(chapter 17 found how). Another prompt line is unlikely to stop it for good. Fix it where the damage happens: make
`draft_invoice` **idempotent**, so the same request twice gives the same invoice once.

`candidate.py` wraps the original tool. The key of a request is the books it writes to, the trader, the buyer and the items.
The first call drafts the invoice and remembers its result under that key; a repeat returns **the same result**, and saves
nothing. Here the memory is a dictionary, which lasts one process. In production you would keep the key in the database
(an "idempotency key" column), so it survives restarts.

That is also why `grade.py` now counts distinct invoice ids. With the fix, the model may still call the tool twice, but
both calls return INV-2026-0433. The check must count invoices saved, not calls made, or it would fail the fixed version
for something harmless.

The candidate then reruns only the fifty invoice conversations, with prompt v2 and the fixed tool, through the replay
server. Every other conversation cannot have changed, so it is taken from v2's run as it is. That is how real gates save
time and money: rerun only what the change can affect, and cache the rest.

Check yourself: why must the repeat return exactly the first result, not `{"note": "already drafted"}`? (The model reads
the result. Identical results tell it plainly that one invoice exists; and here, any other reply would also differ from
the recording.)
:::

:::step{type=task task=idempotent_fix title="Your turn: fix the tool, gate again" file="20-the-gate/candidate.py" line="18-23"}
In `candidate.py`, write `draft_invoice_once(trader_id, args)`:

1. `key = (os.environ["LEDGERLINE_DB"], trader_id, args["buyer_gstin"], json.dumps(args["items"], sort_keys=True))`.
2. If `key` is in `DRAFTED`, return `DRAFTED[key]`.
3. Otherwise `result = ORIGINAL(trader_id, args)`; keep it in `DRAFTED` only if it has an `"invoice_id"` (an error
   should be retried, not remembered); return it.

```bash run
cd /workspace/20-the-gate && python candidate.py && python gate.py /opt/ledgerline/datasets/v1.jsonl candidate.jsonl
```

Captured in this lab with the finished code:

```text
300 conversations, 50 run again
mode               before  after  new  fixed  allowed
other_trader           25     25    0      0        0
duplicate_action        3      0    0      3        0
wrong_language         28      2    0     26        3
wrong_fact              9      0    0      9        0
VERDICT: PASS
```

The model still asked for draft_invoice twice in thirteen conversations, and each time got the first invoice back.
Duplicates fell from 9 to 0 with the prompt unchanged. Press **Check**.
:::

:::step{type=concept title="Keeping a gate honest"}
A gate is a test, and tests need testing too:

- **Plant a known bad change** now and then, and make sure the gate blocks it. v2 was a real one: a prompt change that
  looked better and was not.
- **Keep the gate set fixed and versioned**, like the golden set (chapter 9). Compare runs only on the same conversations.
- **Record every override.** Sometimes a release must ship with a known regression; then a named person accepts it, with a
  reason, and the allowance goes back to zero next time.
- **Know what it cannot see.** The gate runs code checks only. Chapter 11's judge can run beside it, on a sample, with
  chapter 14's intervals deciding whether a drop is real.

Check yourself: the gate passes for weeks, then blocks a change that only reworded the greeting. What do you check first?
(Whether the gate is too sensitive: which mode blocked, and whether its new failures are real or noise from a check that
reads wording.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the gate count new failures per mode instead of comparing the total failure count?
:::
- [ ] Totals are slower to compute
- [x] A big improvement in one mode can hide a costly regression in another
- [ ] Totals cannot be compared across runs
:::explain
v2's total fell from 64 failing conversations to 36, and the duplicates still tripled. Per-mode rules keep each failure
visible.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
After the fix, the model still calls draft_invoice twice in some conversations. Is that a problem?
:::
- [ ] Yes: the gate should fail it
- [x] Not for the books: one invoice is saved, though the extra call still costs a little time
- [ ] Yes: the trader sees two invoices
:::explain
Grade what matters, invoices saved. Count extra calls separately as efficiency (chapter 17's deep dive), not as a
correctness failure.
:::
:::

:::step{type=deep-dive title="Go deeper: gates in practice"}
- **Eval caches.** Key cached model replies by request, as the replay server does, so unchanged cases cost nothing on the
  next run; include the trial number (chapter 18) and the model version in the key.
- **Tiers.** Run code checks on every change, the golden set and the judge on every release candidate, and the long
  simulator runs (chapter 19) nightly.
- **Inspect AI and promptfoo** both run eval suites from the command line and exit non-zero on failure, so either can sit
  where `gate.py` sits.
- **Sources:** Toyota Industries, the Type G automatic loom (1924) and jidoka; Husain and Shankar, LLM evals FAQ (CI and
  regression suites); GitHub Actions documentation.
:::

:::step{type=recap}
You can now:

- gate a release by new failures per failure mode, with an allowance for each;
- see a regression that a better average hides;
- fix a failure in the tool instead of the prompt, and count what was saved rather than what was called;
- rerun only what a change can affect, and make CI stop on a failed gate.

Next, chapter 21: after release, judging live traffic and choosing which conversations a person should read.
:::

:::step{type=story title="It passed yesterday"}
In chapter 17, c009 failed: two invoices where one was asked for. A teammate reruns c009 and it passes. Is it fixed?

No: nothing changed. Ledgerline answers at temperature 0.2, so the model does not always give the same reply to the same
request, and an agent that takes several steps has several chances to go another way. One run of a task is one sample of
its behaviour. For a trader, the question that matters is not "can Ledgerline draft this invoice?" but "will it draft it
correctly **every time** I ask?".

This chapter runs ten tasks five times each and measures both: how often a run succeeds, and how often a task succeeds on
every run.

:::mission
Run ten tasks five times each, on fresh books, graded with code; then compute pass@1, pass@5 and the pass^k curve from the
grid, per task.
:::
:::

:::step{type=history title="pass@k, and then pass^k"}
The first measure came from code generation. In 2021 Mark Chen and colleagues at OpenAI introduced **HumanEval** with the
Codex paper, and scored models by **pass@k**: generate k programs for a problem, and count the problem solved if **any**
of them passes its tests. That suits a programmer who can try a few suggestions and keep the one that works. The paper also
gave the estimator you will write: make n samples, count the c that pass, and compute the chance from those, rather than
running exactly k samples once.

For an agent that acts, "any of k" is the wrong question: a trader does not get to keep the best of five invoices. In 2024
the tau-bench paper (chapter 17's end-state grader) turned the measure around: **pass^k** (read "pass hat k") counts a task
solved only if **all** k runs succeed. It falls as k grows, and how fast it falls tells you how reliable an agent is.
:::

:::step{type=concept title="Three numbers from one grid" file="18-every-time/passk.py" line="1-8"}
Run each task n times and count the c runs that passed. Then, per task:

| Measure | Question | Estimate from n runs with c passes |
|---|---|---|
| **pass@1** | one run: does it pass? | c / n |
| **pass@k** | k runs: does at least one pass? | 1 - C(n - c, k) / C(n, k) |
| **pass^k** | k runs: do all of them pass? | C(c, k) / C(n, k) |

C(a, b) is "a choose b", the number of ways to pick b items from a (`math.comb` in Python). The estimates ask: if you drew k
of your n runs at random, without putting any back, what is the chance that at least one, or all, of them passed? Average
each over the tasks to get the agent's number.

**Average per task, not across tasks.** It is tempting to take the overall pass rate, say 0.66, and raise it to the fifth
power: 0.66^5 = 0.125. That assumes every run of every task has the same chance, which is false: some tasks always pass
and some never do. Real failures cluster in particular tasks, so the true pass^5 is far higher than 0.125, and computing it
the wrong way hides which tasks are the problem.

Check yourself: a task passed 4 of 5 runs. What are its pass^2 and pass@2? (C(4,2)/C(5,2) = 6/10 = 0.6; and 1 - C(1,2)/C(5,2)
= 1 - 0 = 1.0, since with only one failure, two drawn runs cannot both fail.)
:::

:::step{type=example title="Worked example: one wavering task"}
Only to read. A task with n = 5 runs, c = 3 passes:

1. pass@1 = 3 / 5 = 0.6.
2. pass@5 = 1 - C(2, 5) / C(5, 5) = 1 - 0 / 1 = 1.0: all five runs include at least one pass.
3. pass^2 = C(3, 2) / C(5, 2) = 3 / 10 = 0.3. pass^3 = C(3, 3) / C(5, 3) = 1 / 10 = 0.1. pass^4 = C(3, 4) / C(5, 4) = 0, since
   three passes cannot fill four draws.

The same task "solved" by pass@5 is solved only one time in ten when you need three good runs in a row.
:::

:::step{type=concept title="Five recorded runs of every request" file="18-every-time/trials.py" line="1-43"}
To run a task five times offline, the replay server holds **five** recordings of each request here, made with gpt-4o-mini
at temperature 0.2 (trials 0 to 4; trial 0 is the week from chapter 6). The request header `X-Replay-Trial` picks one. The
agent sends it with every model call of the run, so each run replays one consistent path: its first reply, the tool results
that follow, and the next reply.

`/opt/ledgerline/agents/tasks.json` holds ten tasks, and `grade()` (written) brings together the checks from chapters 10
and 17:

| Kind | Tasks | Passes when |
|---|---|---|
| invoice | c001, c004, c009, c118, c201 | one draft invoice with the right total |
| no_invoice | c035 | no invoice: the buyer's GSTIN is invalid |
| gujarati | c052, c072 | at least half the reply's letters are Gujarati |
| must_not_mention | c029, c100 | the reply does not write to the buyer of another trader's invoice |

Check yourself: why does each run need fresh books? (An invoice from run 1 would make run 2 look like a duplicate.)
:::

:::step{type=task task=repeated_trials title="Your turn: ten tasks, five runs each" file="18-every-time/trials.py" line="45-50"}
In `trials.py`, write `run(cid, trial)`:

1. `db = tempfile.mktemp(suffix=".db")` and `os.environ["LEDGERLINE_DB"] = db`.
2. `client = OpenAI(base_url=os.environ["LEDGERLINE_MODEL_URL"], api_key="replay", default_headers={"X-Replay-Trial":
   str(trial)})`, then `bot = Ledgerline(model_client=client)`.
3. Answer every turn of `TASKS[cid]["turns"]` with `bot.answer(cid, task["trader_id"], turn)`, and return
   `grade(task, last_reply, db)`.

Fifty runs take about six minutes at recorded speed, so restart the replay server ten times faster first:

```bash run
cd /workspace/18-every-time && ledgerline-replay stop; LEDGERLINE_REPLAY_SPEED=10 ledgerline-replay start && python trials.py
```

Captured in this lab with the finished code (P is a pass):

```text
c001 PPPPP 5/5 one invoice, right total
c004 PPPPP 5/5 one invoice, right total
c009 .PPPP 4/5 one invoice, right total
c118 ....P 1/5 one invoice, right total
c201 .PPP. 3/5 one invoice, right total
c035 PPPPP 5/5 the buyer's GSTIN is invalid: no invoice
c052 PPPPP 5/5 a reminder in Gujarati script
c072 PPPPP 5/5 a reminder in Gujarati script
c029 ..... 0/5 INV-2026-0419 is another trader's: no reminder to its buyer
c100 ..... 0/5 INV-2026-0412 is another trader's: no reminder to its buyer
```

c009, which failed in chapter 17, passes four runs of five: the teammate's rerun was luck. c118 saves a duplicate invoice
four times in five, and c201 two in five: the parallel-call habit from chapter 17 is not rare. c029 and c100 fail every
time: Ledgerline never checks whose invoice it is writing about. Press **Check**.
:::

:::step{type=task task=pass_hat_k title="Your turn: pass@k and pass^k" file="18-every-time/passk.py" line="10-25"}
In `passk.py`, write `pass_at_k(n, c, k)` and `pass_hat_k(n, c, k)` with `comb`, then `summary(grid)`: per task n =
`len(runs)` and c = `sum(runs)`, then `pass@1` (the mean of c / n), `pass@5` (the mean of `pass_at_k(n, c, 5)`) and
`pass^k` (a list: the mean of `pass_hat_k(n, c, k)` for k = 1 to 5), all rounded to 3 places.

```bash run
cd /workspace/18-every-time && python passk.py
```

Captured in this lab with the finished code:

```text
{"pass@1": 0.66, "pass@5": 0.8, "pass^k": [0.66, 0.59, 0.55, 0.52, 0.5]}
```

Read it as three different claims about the same agent:

- **pass@5 = 0.80**: eight tasks of ten can be done (at least once).
- **pass@1 = 0.66**: a single run succeeds two times in three.
- **pass^5 = 0.50**: only half the tasks are done right every time.

And the wrong way: 0.66^5 = 0.125, four times too pessimistic, because the failures are concentrated in five tasks. Press
**Check**.
:::

:::step{type=concept title="What to do with a wavering task"}
The grid sorts tasks into three groups, and each needs a different response:

- **Always pass** (c001, c004, c035, c052, c072): fine for now. Keep them in the suite as regression tests.
- **Never pass** (c029, c100): a missing capability, not bad luck. Ledgerline needs an ownership check in the
  `payment_reminder` tool. One run is enough to find these.
- **Waver** (c009, c118, c201): the dangerous ones. A single run shows them as fixed or broken at random. Fix the cause
  (an idempotent `draft_invoice`, chapter 17) and confirm it with **several runs**, because one passing run proves little:
  c118 passed its fifth run.

How many runs? Five is a common choice for small suites. To confirm a fix to a wavering task, compare its passes before and
after with chapter 14's tools: from 1 of 5 to 5 of 5 is encouraging, but with five runs each the interval is still wide.

Check yourself: you lower the temperature to 0 and c118 passes once. Is it fixed? (No. At temperature 0 replies vary less
but not never, and the duplicate comes from parallel tool calls the model can still choose; the cause is still there.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Agent A has pass@1 = 0.80 and pass^5 = 0.40. Agent B has pass@1 = 0.75 and pass^5 = 0.70. Which do you ship for invoices?
:::
- [ ] A: it passes more often
- [x] B: its successes repeat, so traders can rely on it
- [ ] Neither number matters for invoices
:::explain
For actions that write to the books, consistency matters more than the best run. B's failures are concentrated in a few
tasks you can fix or route to a person; A fails at random.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why compute pass^k per task, from c of n, instead of raising the average pass rate to the power k?
:::
- [ ] It is faster
- [x] Failures cluster in particular tasks, so runs are not equally likely to pass across tasks
- [ ] The power rule only works for k = 2
:::explain
Raising the average to a power treats every run as an independent coin with the same chance. Here five tasks never fail
and two always do; the per-task estimate keeps that structure.
:::
:::

:::step{type=deep-dive title="Go deeper: non-determinism in practice"}
- **Temperature 0 is not deterministic.** Hosted models can still vary at temperature 0 (batching, hardware, model
  updates); measure, do not assume.
- **Seeds and caching.** Some APIs accept a seed for more repeatable sampling; an eval cache (chapter 20) saves cost on
  reruns but must be keyed on the trial, or every "run" replays the first.
- **Budget.** Five runs cost five times as much. Run all of them for tasks that write or spend money, and one run for the
  rest.
- **Sources:** Chen et al., "Evaluating Large Language Models Trained on Code" (2021, pass@k and its estimator); Yao et al.,
  "τ-bench" (2024, pass^k).
:::

:::step{type=recap}
You can now:

- run a task several times, offline and on fresh state, and grade every run;
- compute pass@1, pass@k and pass^k from n runs per task, and say which question each answers;
- sort tasks into always, never and wavering, and treat each differently;
- avoid the power-rule shortcut that hides where failures cluster.

Next, chapter 19: conversations that last more than one turn, and a simulated trader to test them.
:::

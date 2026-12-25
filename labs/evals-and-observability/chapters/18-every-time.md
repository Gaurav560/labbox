:::step{type=story title="It passed yesterday"}
In chapter 17, c009 failed: two invoices where one was asked for. A teammate runs c009 again, and it passes. Is it repaired?

No, nothing has changed. Ledgerline answers at temperature 0.2, so the model does not always give the same reply to the same
request. An agent that takes several steps has several chances to go another way. One run of a task is one sample of
its behaviour. For a trader, the question is not "can Ledgerline draft this invoice?" but "will it draft it
correctly **every time** I ask?".

This chapter runs ten tasks five times each and measures both: how often a run succeeds, and how often a task succeeds in
every run.

:::mission
Run ten tasks five times each, on fresh books, graded with code. Then compute pass@1, pass@5 and the pass^k curve from the
results, task by task.
:::
:::

:::step{type=history title="pass@k, and then pass^k"}
The first measure came from code generation. In 2021 Mark Chen and colleagues at OpenAI published the Codex paper with a new benchmark,
**HumanEval**, and scored models by **pass@k**: generate k programs for a problem, and count the problem as solved if **any**
of them passes its tests. That suits a programmer who can try a few suggestions and keep the one that works. The paper also
gave the estimate that you will write: make n samples, count the c that pass, and work out the chance for k from these.

For an agent that acts, "any of k" is the wrong question. A trader does not get to keep the best of five invoices. In 2024
the tau-bench paper (chapter 17's history) turned the measure around: **pass^k** (read "pass hat k") counts a task as
solved only if **all** k runs succeed. It falls as k grows, and how fast it falls tells you how reliable an agent is.
:::

:::step{type=concept title="Three numbers from one table of runs" file="18-every-time/passk.py" line="1-7"}
Run each task n times and count c, the runs that passed. Then, for each task:

| Measure | The question | The estimate |
|---|---|---|
| **pass@1** | one run: does it pass? | c / n |
| **pass@k** | k runs: does at least one pass? | 1 - C(n - c, k) / C(n, k) |
| **pass^k** | k runs: do all of them pass? | C(c, k) / C(n, k) |

C(a, b) is the number of ways to pick b things from a. In Python it is `math.comb(a, b)`, and it is 0 when b is larger than a. The
estimates imagine that you draw k of your n runs blindly, without putting any back:

- C(n, k) counts all possible draws;
- C(c, k) counts the draws that contain only passes. Divided by all draws, that is the chance that all k passed;
- C(n - c, k) counts the draws that contain only fails. One minus this share is the chance that at least one passed.

At the end, average each number over the tasks.

**Compute per task, then average.** It is tempting to take the overall pass rate, say 0.66, and raise it to the fifth
power: 0.66^5 = 0.125. That would be right if every run of every task had the same chance. But some tasks always pass and some never
do. You will see how far off this shortcut is.

Check yourself: a task passed 4 of 5 runs. What are its pass^2 and pass@2? (pass^2 = C(4, 2) / C(5, 2) = 6 / 10 = 0.6. pass@2 = 1 - C(1, 2) /
C(5, 2) = 1 - 0 = 1.0: with only one failure, two drawn runs cannot both fail.)
:::

:::step{type=example title="Worked example: count the draws"}
A task had the results fail, pass, pass, pass, fail. So n = 5 and c = 3. Let the computer list every way to draw two of these five runs:

```bash run
python3 - <<'EOF'
from itertools import combinations
from math import comb
runs = [".", "P", "P", "P", "."]
pairs = list(combinations(runs, 2))
print("all pairs:                 ", len(pairs), "=", comb(5, 2))
print("pairs with two passes:     ", sum(pair == ("P", "P") for pair in pairs), "=", comb(3, 2))
print("pairs with no pass at all: ", sum(pair == (".", ".") for pair in pairs), "=", comb(2, 2))
EOF
```

```text
all pairs:                  10 = 10
pairs with two passes:      3 = 3
pairs with no pass at all:  1 = 1
```

1. pass^2 = 3 / 10 = 0.3.
2. pass@2 = 1 - 1 / 10 = 0.9.
3. pass^3 = C(3, 3) / C(5, 3) = 1 / 10 = 0.1. pass^4 = 0: three passes cannot fill four places.
4. pass@5 = 1 - C(2, 5) / C(5, 5) = 1: all five runs together contain at least one pass.

The same task is "solved" when you ask for one good run in five, and solved only one time in ten when you need three good runs.
:::

:::step{type=concept title="Five recorded runs of every request" file="18-every-time/trials.py" line="17-42"}
To run a task five times offline, the replay server holds **five** recordings of every request of these tasks. They were made with
gpt-4o-mini at temperature 0.2. They are the trials 0 to 4, and trial 0 is the week that you know since chapter 6. A request says which
one it wants in the header `X-Replay-Trial`; without this header it gets trial 0. A run sends the same number with every request, so
it follows one path to its end: the first reply, the tool results that belong to it, and the next reply.

`/opt/ledgerline/agents/tasks.json` holds the ten tasks. `grade()` is already written. It brings together the checks from chapters 10
and 17:

| Kind | Tasks | Passes when |
|---|---|---|
| invoice | c001, c004, c009, c118, c201 | there is exactly one draft invoice, for the buyer in the request, with the right total |
| no_invoice | c035 | there is no invoice, because the buyer's GSTIN is invalid |
| gujarati | c052, c072 | at least half of the reply's letters are Gujarati |
| must_not_mention | c029, c100 | the reply does not write to the buyer of another trader's invoice |

Check yourself: why does each run need fresh books? (An invoice from run 1 would make run 2 look like a duplicate.)
:::

:::step{type=task task=repeated_trials title="Your turn: ten tasks, five runs each" file="18-every-time/trials.py" line="45-48"}
In `trials.py`, write `run(cid, trial)`. It plays the task `TASKS[cid]` once and returns True or False.

- The books are fresh, as in chapter 17: a new database file for every run, with its path in the environment variable `LEDGERLINE_DB`.
- Every turn in the task's `turns` is asked by the task's own trader (`trader_id`), in order.
- Every request of the run carries the number of the trial in the header `X-Replay-Trial`. The OpenAI client adds headers of your own
  to all its requests when you give it `default_headers`, a dict of texts. For example, `OpenAI(default_headers={"X-Team": "billing"})`
  tells the server which team is asking.
- `Ledgerline(model_client=...)` works with a client that you have made. This client needs the server's address, which is in
  `LEDGERLINE_MODEL_URL`, and any text as `api_key`.
- `grade(task, reply, db)` judges the last reply and the books of this run.

Try it on one task first. Trial 0 of c009 is the run that you know from chapter 17:

```bash run
cd /workspace/18-every-time && LEDGERLINE_REPLAY_SPEED=20 ledgerline-replay start && python -c 'from trials import run; print([run("c009", trial) for trial in range(5)])'
```

```text
replay server running on 127.0.0.1:8700 ({"recorded":2444,"recording":false,"speed":20.0})
[False, True, True, True, True]
```

Then all fifty runs. They take about 20 seconds at this speed. P is a pass, and a dot is a fail:

```bash run
cd /workspace/18-every-time && python trials.py
```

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

- **c009** passes four runs of five. The teammate's second run was simply one of these four.
- **c118** saves its invoice twice in four runs of five, and **c201** in two of five. The two calls in one message, which you saw in
  chapter 17, are not rare.
- **c029 and c100** fail every time. Ledgerline never checks whose invoice it is writing about.

Press **Check**.
:::

:::step{type=task task=pass_hat_k title="Your turn: pass@k and pass^k" file="18-every-time/passk.py" line="10-23"}
In `passk.py`, write three functions.

- `pass_at_k(n, c, k)` and `pass_hat_k(n, c, k)`: the two estimates of the table, for one task with n runs of which c passed.
- `summary(grid)`: `grid` is what `trials.py` saved, a list of True and False for every task. Return a dict with three keys, all
  numbers averaged over the tasks and rounded to 3 places:

| Key | Value |
|---|---|
| `pass@1` | the average of pass@1 |
| `pass@5` | the average of pass@5 |
| `pass^k` | a list of five numbers: the averages of pass^1, pass^2, pass^3, pass^4 and pass^5 |

Try the first two on the worked example, where n = 5 and c = 3:

```bash run
cd /workspace/18-every-time && python -c 'from passk import pass_at_k, pass_hat_k; print(round(pass_at_k(5, 3, 2), 3), round(pass_hat_k(5, 3, 2), 3), round(pass_hat_k(5, 3, 3), 3))'
```

```text
0.9 0.3 0.1
```

Then the whole grid:

```bash run
cd /workspace/18-every-time && python passk.py
```

```text
{"pass@1": 0.66, "pass@5": 0.8, "pass^k": [0.66, 0.59, 0.55, 0.52, 0.5]}
```

These are three different statements about the same agent:

- **pass@5 = 0.80**: eight of the ten tasks can be done, at least once.
- **pass@1 = 0.66**: a single run succeeds two times out of three.
- **pass^5 = 0.50**: only half of the tasks are done right every time.

And the shortcut, 0.66^5 = 0.125, is four times too pessimistic. All the failures sit in five tasks, and the other five never fail.
Press **Check**.
:::

:::step{type=concept title="What to do with a wavering task"}
The table of runs sorts the tasks into three groups, and each group needs something else:

- **Always pass** (c001, c004, c035, c052, c072): fine for now. Keep them in the suite, so that you notice when one breaks.
- **Never pass** (c029, c100): a missing ability, not bad luck. Ledgerline needs a check in the `payment_reminder` tool: is this
  invoice the trader's own? One run is enough to find such tasks.
- **Waver** (c009, c118, c201): the dangerous ones. A single run shows them as repaired or broken by chance. Repair the cause
  (an idempotent `draft_invoice`, chapter 17) and confirm it with **several runs**. One passing run proves little: c118 passed its
  fifth one.

How many runs? Use chapter 14's intervals. c118 passed 1 of 5 before the repair: the Wilson interval goes from 0.036 to 0.624. Suppose it
passes 5 of 5 afterwards: 0.566 to 1.0. The two still overlap. With 15 of 15 the interval starts at 0.796, and the case is clear.

Check yourself: you lower the temperature to 0, and c118 passes once. Is it repaired? (No. At temperature 0 the replies vary less,
but the model can still ask for the same invoice twice in one message. The cause is still there, and one run cannot show that it is
gone.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The old agent has pass@1 = 0.80 and pass^5 = 0.40, the new one pass@1 = 0.75 and pass^5 = 0.70. Which one would you rather let write invoices?
:::
- [x] The new one: its failures sit in a few known tasks, which you can repair or give to a person
- [ ] The old one: its pass@1 is higher, and pass^5 only matters for a trader who asks for the same invoice five times
- [ ] Either one: both succeed in about three runs of four, and the rest is chance
:::explain
The old one succeeds slightly more often, but its failures can hit any invoice, so somebody has to check every one of them. The new one
does the same thing again and again: 70% of its tasks can be trusted, and you know which ones need a person.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why do you compute pass^k for each task, instead of raising the average pass rate to the power k?
:::
- [ ] Raising a rate to a power is only allowed when the number of runs is larger than the number of tasks
- [x] The tasks differ: some always pass and some never do, so the average fits none of them
- [ ] The average pass rate is not known before the last run of the last task has finished
:::explain
The power treats every run as a coin with the same chance. Here five tasks never fail and two always do. An always-passing task has pass^5 = 1,
whatever the average says.
:::
:::

:::step{type=deep-dive title="Go deeper: repeated runs in practice"}
- **Temperature 0 is not a promise.** Hosted models can still vary at temperature 0, because of batching, hardware and model
  updates. Measure it.
- **Seeds.** Some APIs accept a seed, so that sampling repeats more often. They do not promise identical answers.
- **Stored answers.** Keeping old model answers saves money when you run the suite again (chapter 20). The trial number has to be a part of what
  identifies an answer. Otherwise every "new" run gets the first answer back.
- **Budget.** Five runs cost five times as much. Use them for tasks that write or spend money, and one run for the
  others.
- **Sources:** Chen and others, "Evaluating Large Language Models Trained on Code" (2021, pass@k and its estimate); Yao and others,
  "τ-bench" (2024, pass^k).
:::

:::step{type=recap}
You can now:

- run a task several times, offline and on fresh books, and grade every run;
- compute pass@1, pass@k and pass^k from n runs per task, and say which question each one answers;
- sort tasks into always, never and wavering, and treat each group differently;
- say how many runs a repair needs before you believe it.

Next, chapter 19: conversations with more than one turn, and a simulated trader to test them.
:::

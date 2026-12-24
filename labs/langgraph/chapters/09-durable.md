:::step{type=story title="The SMS gateway went down at night"}
A repair job at the water board has three steps: **book a crew**, **order the parts** (a 200 mm valve and two couplings,
Rs 18,000), and **send the citizen an SMS** with the time. The first two cost money. The third depends on a
government SMS gateway that times out a few times a week.

One night the gateway is down. The job books the crew, orders the parts, and crashes at the SMS. In the morning someone
runs it again, and a program that starts from the beginning books a **second crew** and orders the parts **again**. That
is Rs 18,000 of parts nobody needed, and two crews at the same street.

A job must be **durable**: a failure stops it, and running it again continues from where it stopped. Short failures
should not even stop it: a timeout deserves a second try. LangGraph gives you both, because a graph with a checkpointer
already saves every finished step.

:::mission
Give the SMS step a retry policy, then make `run_job` continue a stopped job instead of starting over, so that no crew
or part is ever booked twice.
:::
:::

:::step{type=history title="Transactions, logs and durable execution"}
:::before{title="Half-done work"}
A program that changes several things and crashes in the middle leaves the world half-changed: money taken from one
account and never added to the other.
:::

In **1981** Jim Gray's paper **"The Transaction Concept"** set out how databases make a group of changes all-or-nothing
and permanent once done, and how they recover after a crash. Databases do it with a **write-ahead log**: write down
what you are about to do, do it, and after a crash read the log to see what finished (IBM's **ARIES**, **1992**, is the
method many databases still build on). Workflows that run for minutes or days got the same treatment later: Uber built
**Cadence** (**2017**), and its authors went on to found **Temporal** (**2019**), which calls the idea **durable
execution**. A LangGraph checkpointer is that log for your graph: every finished step is written down, so a later run
can carry on from it.

:::solved
**Crash, then continue.** A stopped run is a saved state plus "the next step is X", and running it again does only X
and what follows.
:::

:::timeline
- **1981** "The Transaction Concept" (Jim Gray).
- **1992** ARIES: recovery from a write-ahead log.
- **2017** Cadence at Uber; **2019** Temporal.
- **2024** LangGraph: checkpoints after every step.
:::
:::

:::step{type=try title="See the double order first" file="09-durable/job.py" line="45-50"}
Run the unfinished program once, to see the bad night happen. The board's other systems are pretend ones here, in
`board.py`. They write everything they do into the file `board_record.txt`.

`SMS_FAILS=1` in front of the command makes the pretend SMS gateway fail on its first attempt. `J-100` is the number of
the repair job. (The first line of commands only makes sure that you start without old files.)

```bash run
cd /workspace/09-durable && rm -f jobs.db board_record.txt
SMS_FAILS=1 python main.py J-100
```

```text
J-100: starting
  SMS attempt 1
crashed: SmsTimeout: the SMS gateway did not answer in 10 seconds
saved: next step is ('notify_citizen',)
```

The crew is booked, the parts are ordered, the SMS failed. The checkpointer saved the state, and it even knows which step
comes next. Now it is morning, the gateway works again, and someone runs the job a second time:

```bash run
python main.py J-100
```

```text
J-100: continuing at notify_citizen
  SMS attempt 1
done:
  J-100: crew booked (South zone, tomorrow 8:00)
  J-100: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
  J-100: crew booked (South zone, tomorrow 8:00)
  J-100: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
  J-100: SMS sent to the citizen
```

Two crews, and Rs 36,000 of parts instead of Rs 18,000. `main.py` read the saved state and printed "continuing at
notify_citizen", but `run_job` in `job.py` paid no attention to it and started from the beginning. The checkpoint was
there all along. The code that runs the job again has to use it.

Two things are wrong, and you will repair both in this chapter:

1. a single timeout stopped the whole job;
2. the second run started over instead of carrying on.
:::

:::step{type=concept title="Retry policies: try a flaky step again" file="09-durable/job.py" line="31-42"}
A step that fails now and then, for a reason that passes by itself, is called **flaky**. A node can carry a **retry
policy**, which says how to try it again. Here is one on a node that reads the meter at a pump house. The meter's radio
link is bad, and then `read_meter` raises the error `MeterOffline`:

```python
graph.add_node("read_meter", read_meter,
               retry_policy=RetryPolicy(max_attempts=5, initial_interval=1.0, retry_on=MeterOffline))
```

| Setting | Here | Meaning |
|---|---|---|
| `max_attempts` | 5 | five attempts in all: the first one and up to four retries |
| `initial_interval` | 1.0 | wait one second before the first retry |
| `backoff_factor` | 2 (default) | then wait twice as long before each later one: 1 s, 2 s, 4 s |
| `jitter` | `True` (default) | add a random 0 to 1 second to each wait, so that many programs do not retry at the same moment |
| `retry_on` | `MeterOffline` | retry only after this error; any other error stops the run at once |

We ran it with a meter that did not answer three times:

```text
 0.0 s: attempt 1
 1.5 s: attempt 2
 4.2 s: attempt 3
 8.7 s: attempt 4
{'litres': 52000}
```

The waits were about 1.5, 2.7 and 4.5 seconds: the planned 1, 2 and 4, each with its random part. The run then went on as
if nothing had happened.

Only the failing node is tried again, not the graph. A step that finished before it stays finished.

(In LangGraph 1.3.6 the defaults are 3 attempts and 0.5 seconds. Without `retry_on`, LangGraph decides itself: it tries
again after connection errors and after most errors of your own, but not after a `ValueError`, a `TypeError` and other
errors that usually mean a bug. Writing all three settings down makes the policy easy to read.)
:::

:::step{type=task task=retry_sms title="Your turn: try the SMS again" file="09-durable/job.py" line="35-37"}
**The goal:** a short failure of the SMS gateway does not stop the job.

Give the node `notify_citizen` a retry policy with these three settings. `RetryPolicy` and `SmsTimeout` are already
imported:

| What | Value |
|---|---|
| attempts in all | 3 |
| wait before the first retry | half a second |
| the error that is worth a retry | `SmsTimeout` |

**It works when**

- the gateway fails twice: the third attempt sends the SMS;
- the gateway stays down: the job still stops, after exactly three attempts;
- the SMS fails for another reason, for example a citizen without a phone number: one attempt, and the error is shown at
  once.

The usual slip: the policy on the wrong node, for example on `order_parts`, the line above. We tried it: "SMS attempt 1",
then `crashed: SmsTimeout`. A retry policy protects only the node it is given to.

```bash run
cd /workspace/09-durable && SMS_FAILS=2 python main.py J-101
```

You should see three SMS attempts with a short pause between them, and then `done:`.

Press **Check**.
:::

:::step{type=concept title="Continue, do not start over" file="09-durable/job.py" line="45-50"}
When all attempts fail, `invoke` raises the error. But the checkpointer has already saved every step that finished, and
the thread can carry on from there. Here is a small job with two steps, `print_letter` and `post_letter`. The post office
is closed, so the second step fails:

```python
config = {"configurable": {"thread_id": "letter-7"}}
print("before:", app.get_state(config).next)
try:
    app.invoke({"to": "Dam Road 4"}, config)
except PostOfficeClosed as e:
    print("stopped:", e)
print("next:", app.get_state(config).next)

closed = False                               # the next morning
print(app.invoke(None, config))
print("next:", app.get_state(config).next)
```

```text
before: ()
printing the letter
posting the letter
stopped: the post office is closed
next: ('post_letter',)
posting the letter
{'to': 'Dam Road 4', 'done': ['printed', 'posted']}
next: ()
```

Two things to take from it:

- **`get_state(config).next`** names the steps a stopped run still has to do. It is a tuple. For a thread that never ran, and
  for one that finished, it is empty: `()`. An `if` treats an empty tuple as false.
- **`invoke(None, config)`** gives no new input. It means "carry on with the saved run". The letter was printed once and
  posted once.

A **new input** with the same `thread_id` does something else: it starts a fresh run from START. The old state is kept, and
your input is applied to it. That is how the second crew got booked.

How often a checkpoint is written is your choice too. `invoke(..., durability="sync")` saves before the next step starts,
which is safest. `"async"` saves while the next step runs: this is the default, and it is faster. `"exit"` saves only when the
run ends: the fastest, but if the computer itself stops in the middle, the run is lost.

:::diagram{name="lg-durable"}
Two real jobs with the same crash. J-102 ran with a finished `run_job`, J-103 with one that always passes a new input.
:::
:::

:::step{type=task task=resume_job title="Your turn: continue, do not start over" file="09-durable/job.py" line="45-50"}
**The goal:** running the same job again never repeats a step that is already done.

Finish `run_job(app, job)`. It has to tell two situations apart:

| The job | What `run_job` does |
|---|---|
| stopped part-way | carries on with the saved run |
| is new | starts it with the input `{"job": job}`, as now |

In both cases it returns the state that `invoke` gives back.

**It works when** a job that crashed at the SMS has, after its second run, one crew and one parts order in
`board_record.txt`.

The usual slip: passing `None` every time. We tried it: a new job has nothing to carry on with, and LangGraph answers
`EmptyInputError: Received no input for __start__`.

Crash a job first, with a gateway that stays down:

```bash run
cd /workspace/09-durable && SMS_FAILS=9 python main.py J-102
```

Then run it again, with a working gateway:

```bash run
python main.py J-102
```

You should see one SMS attempt, and one crew and one parts order under `done:`.

Press **Check**.
:::

:::step{type=try title="Two timeouts, a crash, and no double order"}
Now the same night again with both parts finished. This block starts with empty files, so that your output looks like ours:

```bash run
rm -f jobs.db board_record.txt
SMS_FAILS=2 python main.py J-101
```

```text
J-101: starting
  SMS attempt 1
  SMS attempt 2
  SMS attempt 3
done:
  J-101: crew booked (South zone, tomorrow 8:00)
  J-101: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
  J-101: SMS sent to the citizen
```

J-101 met two timeouts, and nobody had to do anything: the third attempt worked. For the next job the gateway stays down:

```bash run
SMS_FAILS=9 python main.py J-102
```

```text
J-102: starting
  SMS attempt 1
  SMS attempt 2
  SMS attempt 3
crashed: SmsTimeout: the SMS gateway did not answer in 10 seconds
saved: next step is ('notify_citizen',)
```

Three attempts, then the run stopped. The crew and the parts are saved. In the morning:

```bash run
python main.py J-102
```

```text
J-102: continuing at notify_citizen
  SMS attempt 1
done:
  J-102: crew booked (South zone, tomorrow 8:00)
  J-102: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
  J-102: SMS sent to the citizen
```

The second run did only the SMS. The record of the pretend systems shows what was really done, and it has one crew and one
order for each job:

```bash run
cat board_record.txt
```

```text
J-101: crew booked (South zone, tomorrow 8:00)
J-101: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-101: SMS sent to the citizen
J-102: crew booked (South zone, tomorrow 8:00)
J-102: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-102: SMS sent to the citizen
```

One case is still open. Run `python main.py J-102` a **third** time, and it books everything again: the job is finished, so
`next` is empty, and `run_job` takes it for a new one. A real desk would also look at `get_state(config).values`. It is
empty only for a job that never ran.
:::

:::step{type=predict title="Guess first"}
:::question
`order_parts` itself fails after the parts were ordered but before it returned (a network error while reading the
supplier's answer). The job is resumed. What happens?
:::
- [x] `order_parts` runs again, and may order the parts twice
- [ ] Nothing is ordered again, because LangGraph saw that the order went through
- [ ] The job carries on at the SMS, because the parts were ordered
:::explain
A step is saved only when it finishes. We tried it with a node that ordered and then lost the connection: after the
resume, two orders had been placed. LangGraph cannot see what happened inside a step. Protect the money there with an
**idempotency key**: you send the job's number with the order, and the supplier ignores a second order with the same
number.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `app.invoke(None, config)` do on a thread that stopped at `notify_citizen`?
:::
- [ ] It starts the graph again from START, with an empty state
- [x] It carries on with the saved run, from `notify_citizen`
- [ ] It returns the saved state and runs no step, because there is no input
:::explain
`None` means "no new input": LangGraph loads the saved state and runs its next step. Only on a thread that is already
finished does it run nothing: there is no next step, and you get the saved state back.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why `retry_on=SmsTimeout` instead of retrying every error?
:::
- [ ] Because LangGraph can retry only the errors that your own code defines
- [ ] Because a retry after another error would book the crew and the parts again
- [x] Because a bug fails the same way on every attempt
:::explain
A timeout may be gone a second later. A bug is still there, and trying again only makes you wait for the error. Retry
what is temporary, such as timeouts and rate limits, and let everything else fail at once. (A retry never repeats the
steps before: only the failing node runs again.)
:::
:::

:::step{type=deep-dive title="Go deeper: durable jobs in production"}
**One side effect per node.** A side effect is anything a step changes outside your program: a booking, an order, an SMS.
If one node books a crew and orders parts, a retry of that node does both again. Small nodes with one side effect each
make retries and resumes much safer.

**Idempotency keys.** Small nodes do not help when a step fails after its side effect, as in the first question above. So
send the job's number with every call to another system, and let that system ignore repeats. Then a repeated step cannot
double an order.

**Who resumes?** Something must notice stopped threads and resume them: a nightly script, a queue, or LangGraph's own
server (chapter 21), which keeps runs and retries for you.
:::

:::step{type=recap}
You can now:

- explain durable execution: save each finished step, continue from the last one;
- retry a flaky node with a `RetryPolicy` limited to the errors that may pass;
- continue a stopped run with `invoke(None, config)` instead of starting over;
- spot where a resume can still repeat work, and protect it with small nodes and idempotency keys.

Next, chapter 10: interrupts, so a run can wait for a person's decision.

:::photo{src="/lesson-images/langgraph/lg-09-notes.webp" alt="Handwritten notes titled Durable execution, crash then continue: a checkpointer saves every finished step, a retry policy tries a flaky node again, and after a crash invoke None with the config continues from the step that failed; book_crew saved, order_parts saved, SMS 3 tries and crash, invoke None, only the SMS runs; waits of 1.08 and 1.70 seconds because jitter adds up to 1 second; a new input instead of None gave 2 crews and Rs 36,000; a policy on the wrong node crashed on attempt 1; a step that fails after ordering orders twice" ai="true"}
One page of notes for this chapter. Its waits, 1.08 and 1.70 seconds, come from an earlier run: the random part makes them
different every time.
:::
:::

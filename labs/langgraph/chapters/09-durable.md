:::step{type=story title="The SMS gateway went down at night"}
A repair job at the water board has three steps: **book a crew**, **order the parts** (a 200 mm valve and two couplings,
Rs 18,000), and **send the citizen an SMS** with the time. The first two cost money. The third depends on a
government SMS gateway that times out a few times a week.

One night the gateway is down. The job books the crew, orders the parts, and crashes at the SMS. In the morning someone
runs it again, and a program that starts from the beginning books a **second crew** and orders the parts **again**. That
is Rs 18,000 of parts nobody needed, and two crews at the same street.

A job must be **durable**: a failure stops it, and running it again continues from where it stopped. Short failures
should not even stop it: a timeout deserves a second try. LangGraph gives you both. A node can have a retry policy, which
tries it again. And a graph with a checkpointer saves every finished step, so a later run knows where to go on.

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

**Always name the error.** Without `retry_on`, LangGraph decides itself which errors are worth another try, and its choice is
not what you would expect. We gave a node the policy `RetryPolicy(max_attempts=3)` and let it fail in different ways (LangGraph
1.3.6):

| The node fails with | Attempts |
|---|---|
| an error of your own, such as `MeterOffline` | 3 |
| Python's `ConnectionError`, or `ReadTimeout` of the library `httpx` | 3 |
| Python's `TimeoutError` | **1** |
| `Timeout` or `ConnectionError` of the library `requests` | **1** |
| `ValueError`, `KeyError` and other errors that usually mean a bug | 1 |

So the most ordinary timeouts are not tried again. Python counts them in one family (`OSError`) with "file not found" and "disk
full", and LangGraph leaves that family out, except for `ConnectionError` itself. Name your errors, then you do not depend on
this. Several of them go into a pair of brackets: `retry_on=(TimeoutError, requests.Timeout, requests.ConnectionError)`. With
that, each of the three got its 3 attempts.
:::

:::step{type=task task=retry_sms title="Your turn: try the SMS again" file="09-durable/job.py" line="35-37"}
**The goal:** a short failure of the SMS gateway does not stop the job, and any other failure is seen at once.

Today `notify_citizen` makes one attempt, whatever happens. This is what the board wants:

| The SMS gateway | The job |
|---|---|
| does not answer in time (`SmsTimeout`), once or twice | tries again, and the SMS goes out |
| stays down | stops after three attempts in all, with the error `SmsTimeout`, so that it can carry on there later |
| fails for another reason, for example because the citizen left no phone number | stops after one attempt, with that error |

Before the first retry the job waits half a second. (That is the planned wait. LangGraph adds its random part to it, and makes the
next wait longer.)

Let LangGraph do the repeating. The function `notify_citizen` stays as short as it is, without a loop and without a `try`.
Everything you need is already imported.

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

Two nodes that run at the same time (chapter 5) are saved one by one. We let one of two parallel nodes crash and carried on: only
that one ran again. The other had finished, and its result was already there.

How often a checkpoint is written is your choice too. `invoke(..., durability="sync")` saves before the next step starts,
which is safest. `"async"` saves while the next step runs: this is the default, and it is faster. `"exit"` saves only when the
run ends: the fastest, but if the computer itself stops in the middle, the run is lost.

:::diagram{name="lg-durable"}
Two real jobs with the same crash. J-102 ran with a finished `run_job`, J-103 with one that always passes a new input.
:::
:::

:::step{type=task task=resume_job title="Your turn: continue, do not start over" file="09-durable/job.py" line="45-50"}
**The goal:** a job that stopped part-way goes on where it stopped, and never repeats a step that is already done.

Finish `run_job(app, job)`. It has to tell two situations apart:

| The job | What `run_job` does |
|---|---|
| stopped part-way | carries on with the saved run |
| is new | starts it with the input `{"job": job}`, as now |

In both cases it returns the state that `invoke` gives back. (A job that has **finished** is a third case. Leave it out here.
The next step looks at it.)

**It works when** a job that crashed has, after its second run, one crew and one parts order in `board_record.txt`. It does not
matter at which step it crashed.

Two slips, and what they did when we tried them:

- passing `None` every time: a new job has nothing to carry on with, and LangGraph answers
  `EmptyInputError: Received no input for __start__`;
- asking for one step by its name, `next == ("notify_citizen",)`: a job that crashed at `order_parts` started over, and a second
  crew was booked. Any step can be the one that fails.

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
cd /workspace/09-durable && rm -f jobs.db board_record.txt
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

One case is still open: the job that has finished. Run J-102 a **third** time:

```bash run
python main.py J-102
```

It books everything again. The job is finished, so `next` is empty, and a `run_job` that asks only for `next` takes it for a new
one. `get_state(config).values`, the saved state itself, tells more: it is empty only for a job that never ran. Try it. Write
`.values` in the place of `.next` in `run_job`, and run J-102 once more. We did: nothing was booked, and the program printed the
saved log. `invoke(None, config)` on a finished job has no step to run, so it only returns the state.
:::

:::step{type=try title="A gateway that never answers" file="09-durable/no_answer.py" line="16-38"}
So far the gateway failed loudly. An error came, and the policy could count it. There is a worse failure: the gateway takes the
call, and then there is silence. The pretend gateway in `no_answer.py` does that. `timeout 8` in front of the command stops the
program from outside after 8 seconds, because it would not stop by itself:

```bash run
cd /workspace/09-durable && timeout 8 python no_answer.py wait
```

```text
  calling the SMS gateway ...
```

That is all. No error came, so a retry policy had nothing to do. Every call to another system needs a **time limit**, and there
are two places for one:

- **in the call itself.** Libraries for web calls take a limit: `httpx.post(url, timeout=10)`. Write it down every time. `httpx`
  gives up after 5 seconds if you say nothing. `requests` then waits for ever.
- **on the node.** This limit covers everything that the node does, for example two lookups and a model call together.

`no_answer.py` can also set a limit on its node, and one more thing beside it:

```python
graph.add_node("notify_citizen", notify_citizen, timeout=2,
               retry_policy=RetryPolicy(max_attempts=2, initial_interval=0.5, retry_on=NodeTimeoutError),
               error_handler=phone_instead)
```

| Setting | What it does here |
|---|---|
| `timeout` | stops an attempt after 2 seconds, with the error `NodeTimeoutError` |
| `retry_policy` | says that this error is worth a second attempt |
| `error_handler` | names a function that runs when the last attempt has failed too |

An **error handler** gets the state and the error, and returns an update, like a node. The run does not crash. It takes another way:
here the front desk phones the citizen.

```bash run
python no_answer.py limit
```

```text
  calling the SMS gateway ...
  calling the SMS gateway ...
  notify_citizen gave up: Node 'notify_citizen' exceeded its run timeout of 2.000s (elapsed: 2.002s).
done:
  J-104: no SMS, the front desk phones the citizen
```

Two attempts, about 5 seconds, and the job has ended well.

**Why `async def`?** The node is written with `async def`, it waits with `await`, and the program starts the graph with `ainvoke` in
the place of `invoke`. The limit needs that. An `async` function gives control back while it waits, so LangGraph can end it at that
point. An ordinary function gives nothing back until it is done. We tried `timeout=2` on an ordinary node, and `compile()` refused it:
"Node timeouts are only supported for async nodes". For ordinary nodes, use the limit in the call itself.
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

:::step{type=try title="A restart in the middle of a step" file="09-durable/restart.py" line="22-54"}
That half-finished step also happens without any error. Somebody restarts the computer, or starts a new version of the program.
Every running program first gets a signal, `SIGTERM`, which means "please stop". A Python program that does nothing about it ends
at once, wherever it is.

`restart.py` shows the worst moment. `order_parts` has placed the order and waits for the supplier's receipt, and now the signal
comes. (The program sends it to itself, so you do not have to restart anything.) The second command is the next morning:

```bash run
cd /workspace/09-durable && rm -f jobs.db board_record.txt
python restart.py J-105 sudden
python restart.py J-105
cat board_record.txt
```

```text
J-105: starting
  parts ordered, waiting for the receipt ...
Terminated
J-105: continuing at order_parts
  parts ordered, waiting for the receipt ...
  SMS attempt 1
done
J-105: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-105: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-105: SMS sent to the citizen
```

The order went out, but the step had not finished, so it was not saved. In the morning the parts were ordered a second time.

LangGraph can stop at a better moment, **between** two steps. You give `invoke` a `RunControl`. When the signal comes, your program
asks it to **drain** the run: finish the step that is running, save it, and start no new one.

```python
control = RunControl()
signal.signal(signal.SIGTERM, lambda *_: control.request_drain("the computer is restarted"))
app.invoke({"job": job}, config, control=control)     # stops with GraphDrained
```

```bash run
python restart.py J-106 clean
python restart.py J-106
grep J-106 board_record.txt
```

```text
J-106: starting
  parts ordered, waiting for the receipt ...
stopped cleanly: the computer is restarted. Saved: next step is ('notify_citizen',)
J-106: continuing at notify_citizen
  SMS attempt 1
done
J-106: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-106: SMS sent to the citizen
```

The same signal at the same moment, and one order. The receipt arrived, the step was saved, and `invoke` stopped with the exception
`GraphDrained` before the SMS.

The computer does not wait for ever. After the signal Docker gives a program 10 seconds, and Kubernetes gives it 30. Then it is
stopped by force. A step that needs longer than that can still be cut in the middle, and so can every step when the power fails.
For those cases the order needs its idempotency key.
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

**Many jobs at once.** While an `async` node waits, the same program can work on other runs. Ten jobs, with a gateway that needs one
second for each SMS:

```bash run
cd /workspace/09-durable && python - <<'EOF'
import asyncio, time
from langgraph.graph import END, START, StateGraph
from job import Job

async def send_sms(state: Job) -> dict:
    await asyncio.sleep(1)          # the gateway needs one second
    return {"log": [f"{state['job']}: SMS sent"]}

graph = StateGraph(Job)
graph.add_node("send_sms", send_sms)
graph.add_edge(START, "send_sms")
graph.add_edge("send_sms", END)
app = graph.compile()

async def ten_jobs():
    return await asyncio.gather(*[app.ainvoke({"job": f"J-{n}"}) for n in range(10)])

start = time.monotonic()
states = asyncio.run(ten_jobs())
print(len(states), "jobs in", round(time.monotonic() - start, 1), "seconds")
EOF
```

It printed `10 jobs in 1.0 seconds`. One after the other, with `invoke` and an ordinary node, they took 10. That is why web servers
like `async`. It has one rule: inside an `async` node, every wait needs its `await`. We put a plain `time.sleep(1)` there, and the ten
jobs took 10 seconds again, because the whole program stood still each time. Models have the same pair of methods:
`await model().ainvoke(...)`. The checkpointer has to fit as well. With `ainvoke`, the `SqliteSaver` of chapter 7 stops with "The
SqliteSaver does not support async methods. Consider using AsyncSqliteSaver instead." That one does the same work for `async` code.
:::

:::step{type=recap}
You can now:

- explain durable execution: save each finished step, continue from the last one;
- retry a flaky node with a `RetryPolicy` limited to the errors that may pass;
- continue a stopped run with `invoke(None, config)` instead of starting over;
- give a node a time limit, and an error handler that takes another way when it has failed for good;
- stop a program between two steps, not in the middle of one;
- spot where a resume can still repeat work, and protect it with small nodes and idempotency keys.

Next, chapter 10: interrupts, so a run can wait for a person's decision.

:::photo{src="/lesson-images/langgraph/lg-09-notes.webp" alt="Handwritten notes titled Durable execution, crash then continue: a checkpointer saves every finished step, a retry policy tries a flaky node again, and after a crash invoke None with the config continues from the step that failed; book_crew saved, order_parts saved, SMS 3 tries and crash, invoke None, only the SMS runs; waits of 1.08 and 1.70 seconds because jitter adds up to 1 second; a new input instead of None gave 2 crews and Rs 36,000; a policy on the wrong node crashed on attempt 1; a step that fails after ordering orders twice" ai="true"}
One page of notes for this chapter. Its waits, 1.08 and 1.70 seconds, come from an earlier run: the random part makes them
different every time.
:::
:::

:::step{type=story title="Some processes are just a list of steps"}
The repair job of chapter 9 is three steps in a row: book the crew, order the parts, send the SMS. As a graph it needed a
state class with a reducer, three nodes, four edges and a `compile`. As plain Python it is three function calls. And the
approval of chapter 10 would be one `if`.

LangGraph's **Functional API** keeps the plain Python, and adds what mattered in Part 2: every finished step is saved, a
crashed job is resumed without repeating work, and `interrupt` waits for a person's decision. A function marked `@entrypoint`
is the workflow. The functions marked `@task` are its steps, and their results are saved in the checkpoint.

(A line like `@task` above a function is a **decorator**. It wraps the function: the name stays the same, but calling it now
does more than the function alone.)

Graphs are still the better picture when there are branches, loops and parallel paths to see. For a straight process,
a function is easier to read.

:::mission
Turn the three steps into tasks, so that a resumed job skips what was done. Then add the engineer's approval to the
workflow with `interrupt`.
:::
:::

:::step{type=history title="Futures and workflows as code"}
:::before{title="Waiting for every call"}
A program that calls something slow waits, doing nothing, until the answer comes, and the answer is lost if the program
stops.
:::

In **1977** Henry Baker and Carl Hewitt described **futures**: a call returns at once with a placeholder, and the program
asks for the value when it needs it. In **1988** Barbara Liskov and Liuba Shrira's **promises** brought the idea to
distributed systems; Python added `concurrent.futures` in **2011**. Workflow engines then let developers write durable
workflows as ordinary code (Temporal's workflows are plain functions whose steps are recorded), and in **January 2025**
LangGraph added its **Functional API**: `@task` calls return futures, and their results go into the same checkpoints as
a graph's steps.

:::solved
**Durable workflows in plain functions.** Ifs, loops and variables as usual; saved steps, resumes and interrupts for free.
:::

:::timeline
- **1977** Futures (Baker and Hewitt).
- **1988** Promises (Liskov and Shrira).
- **2011** Python's concurrent.futures.
- **2025** LangGraph's Functional API.
:::

Barbara Liskov, whose promises (with Liuba Shrira) let a program start a remote call and collect its result later. She received the Turing Award in 2008.

:::photo{src="/lesson-images/langgraph/liskov.webp" alt="Barbara Liskov, a woman with short curly hair in a light blue shirt with a flower pattern" credit="Kenneth C. Zirkel" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Barbara_Liskov_MIT_computer_scientist_2010.jpg"}
Barbara Liskov at MIT, 2010.
:::
:::

:::step{type=try title="See the double order again" file="19-functional-api/flow.py" line="28-35"}
`repair_job` in `flow.py` is already an entrypoint with a checkpointer. Its three steps are still ordinary functions. Crash a
job at the SMS, as in chapter 9:

```bash run
cd /workspace/19-functional-api && rm -f jobs.db board_record.txt
SMS_FAILS=1 python main.py start J-300 18000
```

```text
  SMS attempt 1
crashed: SmsTimeout: the SMS gateway did not answer in 10 seconds
```

Then resume it, and look at what the board's systems really did:

```bash run
python main.py resume J-300
cat board_record.txt
```

```text
  SMS attempt 1
  repair_job: ['J-300: crew booked (South zone, tomorrow 8:00)', 'J-300: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)', 'J-300: SMS sent to the citizen']
J-300: crew booked (South zone, tomorrow 8:00)
J-300: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-300: crew booked (South zone, tomorrow 8:00)
J-300: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-300: SMS sent to the citizen
```

Two crews and two orders, although there is a checkpointer. The resume ran the function from its first line, and LangGraph
could not skip anything: nobody had told it what a step is.
:::

:::step{type=concept title="@task and @entrypoint" file="19-functional-api/flow.py" line="14-35"}
Here is a small workflow of the laboratory. It takes a sample of the water, and then measures the chlorine in it. At night
the laboratory is closed, so the second step fails:

```python
@task
def take_sample(place: str) -> str:
    print("  taking a sample at", place)
    return f"bottle from {place}"

@task
def measure(bottle: str) -> str:
    print("  measuring the", bottle)
    if not LAB["open"]:
        raise RuntimeError("the laboratory is closed")
    return "0.4 mg of chlorine"

@entrypoint(checkpointer=InMemorySaver())
def water_test(place: str) -> str:
    print("  water_test starts")
    waiting = take_sample(place)
    print("  a task call gives:", type(waiting).__name__)
    bottle = waiting.result()
    return f"{place}: {measure(bottle).result()}"
```

It is started in the evening and resumed the next morning, with the two calls you know from chapter 9:

```python
config = {"configurable": {"thread_id": "test-7"}}
try:
    water_test.invoke("Dam Road", config)
except RuntimeError as e:
    print("stopped:", e)
LAB["open"] = True
print("the next morning")
print(water_test.invoke(None, config))
```

```text
  water_test starts
  taking a sample at Dam Road
  a task call gives: Future
  measuring the bottle from Dam Road
stopped: the laboratory is closed
the next morning
  water_test starts
  a task call gives: Future
  measuring the bottle from Dam Road
Dam Road: 0.4 mg of chlorine
```

Two things to take from it:

- **A task call does not give the result.** It gives a **future**, an object that will hold the result as soon as it is
  there. `.result()` waits for it and hands it over.
- **A resume runs the function from its first line**: "water_test starts" is printed twice. But nobody took a second sample.
  `take_sample` had finished, so its result came from the checkpoint. Only `measure` had to work again.

That is why everything that changes the world outside (a booking, an order, an SMS) belongs **inside a task**. Code outside
the tasks runs again at every resume.

| With a graph | With a function |
|---|---|
| a state class, nodes and edges | a function and its local variables |
| `compile(checkpointer=...)` | `@entrypoint(checkpointer=...)` |
| the update of a node is saved | the result of a `@task` is saved |
| a branch is a conditional edge | a branch is an `if` |

An entrypoint takes exactly one input. That is why `repair_job` gets one dictionary, `order`, with the job and the estimate
in it.
:::

:::step{type=task task=task_steps title="Your turn: steps that are saved" file="19-functional-api/flow.py" line="14-35"}
**The goal:** a job that crashed at the SMS carries on there. No second crew, no second order.

Change `flow.py` so that all of this is true:

- **After a crash and a resume**, `board_record.txt` has one crew, one parts order and one SMS for the job.
- **Each of the three functions** is a step of its own, under its own name. `main.py` prints a line for every step that did real
  work, and none for a step whose result was saved before.
- **`repair_job` returns what it returns today**: a list with three lines of text, first the crew, then the parts, then the SMS.
- **A timeout still stops the job** with its error. Otherwise there is nothing left to resume.

If you meet `TypeError: Type is not msgpack serializable: Future`: a checkpoint can save texts and numbers, but not the thing that
a step's call gives you.

Crash a job, and resume it:

```bash run
cd /workspace/19-functional-api && rm -f jobs.db board_record.txt
SMS_FAILS=1 python main.py start J-301 18000
```

```bash run
python main.py resume J-301
cat board_record.txt
```

You should see `book_crew` and `order_parts` in the first run, only `send_sms` in the second, and three lines in the record.

Press **Check**.
:::

:::step{type=concept title="interrupt inside a function" file="19-functional-api/flow.py" line="28-35"}
`interrupt` works in an entrypoint as it does in a node (chapter 10). Here somebody has to say when a street's water may be
turned off:

```python
@entrypoint(checkpointer=InMemorySaver())
def close_street(street: str) -> str:
    print("  close_street starts")
    answer = interrupt({"street": street, "question": "When may we close the valve?"})
    print("  the answer:", answer)
    return close_valve(street, answer["time"]).result()

config = {"configurable": {"thread_id": "closing-3"}}
print(close_street.invoke("Station Road", config))
print(close_street.invoke(Command(resume={"time": "10:00"}), config))
```

```text
  close_street starts
{'__interrupt__': [Interrupt(value={'street': 'Station Road', 'question': 'When may we close the valve?'}, id='90f27db42cf57418d7e479c8ca2df225', response_schema=None)]}
  close_street starts
  the answer: {'time': '10:00'}
  closing the valve of Station Road
Station Road: no water from 10:00
```

The first call paused at `interrupt`, and the run was saved. The second call brought the answer. The function ran from its
first line again, and this time `interrupt` returned the answer.

Everything around it is plain Python. An `if` can decide whether to ask at all, and a `return` can end the workflow early.

:::diagram{name="lg-functional"}
The real job J-301: the crashed run, and the resume that takes the saved results.
:::
:::

:::step{type=task task=approval_in_flow title="Your turn: approval in plain Python" file="19-functional-api/flow.py" line="28-35"}
**The goal:** an expensive repair waits for the engineer, and nothing is booked before she has said yes.

Add her decision to `repair_job`:

| The estimate | What happens |
|---|---|
| Rs 50,000 (`APPROVAL_OVER`) or less | no question, the three steps run as now |
| more | the job stops with a question, before the first step |

The question is a dictionary with three keys: `job`, `estimate`, and `question` with the text `Approve this repair?`. Her
answer is a dictionary such as `{"approve": False, "note": "no budget"}`. She may leave the note out.

| Her answer | What `repair_job` returns |
|---|---|
| `approve` is true | the three lines, as now |
| `approve` is false | a list with one line: `J-302: refused (no budget)`, or `J-302: refused ()` without a note |

Two slips:

- asking, but not ending the function after a no. We tried it: the engineer refused J-302, and then the job booked the crew,
  ordered the parts and sent the SMS;
- asking after the first step. The crew is then booked before she has seen the question.

Hand in an expensive job, and refuse it:

```bash run
cd /workspace/19-functional-api && python main.py start J-302 65000
```

```bash run
python main.py decide J-302 no "No budget until April"
```

You should see `__interrupt__` with your question, and then `repair_job: ['J-302: refused (No budget until April)']`.

Press **Check**.
:::

:::step{type=try title="A crash, a resume and an approval, in one short function"}
The whole chapter in one go, with new files. First the crash:

```bash run
cd /workspace/19-functional-api && rm -f jobs.db board_record.txt
SMS_FAILS=1 python main.py start J-301 18000
```

```text
  book_crew: J-301: crew booked (South zone, tomorrow 8:00)
  order_parts: J-301: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
  SMS attempt 1
crashed: SmsTimeout: the SMS gateway did not answer in 10 seconds
```

```bash run
python main.py resume J-301
```

```text
  SMS attempt 1
  send_sms: J-301: SMS sent to the citizen
  repair_job: ['J-301: crew booked (South zone, tomorrow 8:00)', 'J-301: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)', 'J-301: SMS sent to the citizen']
```

The resume ran `repair_job` from the top, but `book_crew` and `order_parts` handed over their saved results. The only new
work was one SMS. The last line is what the function returned: all three lines are in it, also the two from the first run.

Now a job for the engineer:

```bash run
python main.py start J-303 65000
```

```text
  __interrupt__: (Interrupt(value={'job': 'J-303', 'estimate': 65000, 'question': 'Approve this repair?'}, id='8b381e6c97b526eab56399791a206750', response_schema=None),)
```

(The `id` is a new one in every run.) No step has run yet. She says yes:

```bash run
python main.py decide J-303 yes "Go ahead"
```

```text
  book_crew: J-303: crew booked (South zone, tomorrow 8:00)
  order_parts: J-303: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
  SMS attempt 1
  send_sms: J-303: SMS sent to the citizen
  repair_job: ['J-303: crew booked (South zone, tomorrow 8:00)', 'J-303: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)', 'J-303: SMS sent to the citizen']
```

(An estimate of Rs 65,000, and then parts for Rs 18,000? That is not a mistake of yours. The pretend board in `board.py` writes the
same crew and the same parts for every job.)

```bash run
cat board_record.txt
```

```text
J-301: crew booked (South zone, tomorrow 8:00)
J-301: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-301: SMS sent to the citizen
J-303: crew booked (South zone, tomorrow 8:00)
J-303: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)
J-303: SMS sent to the citizen
```

One crew and one order for each job. This is the behaviour of chapters 9 and 10, in a function that you can read from top to
bottom.
:::

:::step{type=predict title="Guess first"}
:::question
`repair_job` calls `board.order_parts(job)` directly, without a task. The SMS fails, and the job is resumed. What happens?
:::
- [ ] Nothing special: the entrypoint has a checkpointer, so the order is saved too
- [x] The parts are ordered a second time
- [ ] The resume stops with an error, because one step has no saved result
:::explain
We tried it: after the resume, the record had two parts orders for the job. The function runs again from its first line, and
only the results of tasks come from the checkpoint. So every side effect belongs in a task.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does a call of a `@task` function give back?
:::
- [ ] The value that the function returned
- [ ] The place in the checkpoint where the value is saved
- [x] A future, and `.result()` takes the value out of it
:::explain
The function may still be working when you get the future. That lets several tasks run at once: start them all, then take each
result.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When is a graph a better choice than an entrypoint?
:::
- [x] When there are branches, loops and parallel paths that people should see
- [ ] When the process has more than three or four steps, even if they run in a row
- [ ] When a step can crash and the run has to be continued later
:::explain
Both save their steps in the same way and run on the same engine, so a crash is no reason. A graph can be drawn, and its
routes can be tested one by one. For a straight list of steps, even a long one, a function is easier to read.
:::
:::

:::step{type=deep-dive title="Go deeper: the Functional API in practice"}
**Parallel tasks.** `futures = [look(s) for s in streets]` starts every task at once, and `[f.result() for f in futures]`
collects the results, like `Send` in chapter 6. We tried it with three tasks of one second each: one second in all.

**The same way twice.** On a resume, LangGraph recognises a finished task by its name and its place in the order of the calls.
We let two steps change places on the resume, and both ran again. So the function must take the same way every time. Put
anything that can change between two runs, such as the current time or a random number, into a task of its own.

**Only inside a run.** A task can be called from an entrypoint, from a node or from another task. On a line of its own in the
file it stops with `RuntimeError: Called get_config outside of a runnable context`.

**Short-term memory.** `return entrypoint.final(value=..., save=...)` hands one value back and saves another one for the
thread's next run, which reads it through a parameter named `previous`.

**Mixing.** An entrypoint can call a compiled graph, and a node can call an entrypoint. Use each where it reads best.
:::

:::step{type=recap}
You can now:

- write a durable workflow as a function with `@entrypoint` and `@task`;
- resume a crashed workflow without repeating finished tasks;
- pause a function for a person's decision with `interrupt`, and end it early after a no;
- keep side effects inside tasks, and choose between a graph and a function.

That ends Part 3. Next, chapter 20: testing graphs.

:::photo{src="/lesson-images/langgraph/lg-19-notes.webp" alt="Handwritten notes titled The Functional API, durable workflows as plain functions: entrypoint makes a function a durable workflow, each task call returns a future whose result is saved, and on resume the function runs from line 1 while finished tasks return their saved results; book_crew saved, order_parts saved, send_sms crash, resume from line 1, only the SMS runs; an order outside a task was placed twice; without .result a Future cannot be saved; with no early return a refused job booked a crew anyway; interrupt works inside a function too" ai="true"}
One page of notes for this chapter.
:::
:::

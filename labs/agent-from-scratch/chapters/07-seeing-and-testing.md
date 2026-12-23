:::step{type=story title="What did it do, and will it still do it?"}
A rescuer says Gearlog "booked the wrong ropes yesterday". What did it do: which tools, in what order, with which
arguments, and what did they return? Today the only record is whatever scrolled past on the terminal.

And when you change the loop next month, how will you know you did not break the step limit or error handling? Running
the real model for every check is slow, costs tokens, and gives slightly different answers each time.

Two tools answer both questions: a **trace** of every step, and **tests** that replace the model with a script.

:::mission
Write each step of a run to a trace file and sum it up; then build a scripted model and write tests that fail when the
loop's step limit or its error handling breaks.
:::
:::

:::step{type=history title="The box that survives"}
In 1953 and 1954, de Havilland Comet airliners, the first jets in passenger service, broke up in the air, and nobody
knew why: there were few witnesses and no record of the last minutes. David Warren, a scientist at Australia's
Aeronautical Research Laboratories, proposed a small recorder that would keep the voices in the cockpit and the readings
of the instruments, and survive the crash. His prototype, the "Flight Memory Unit", was finished in 1958.

By then the United States had already ordered its larger airliners to carry a recorder for speed, height and direction,
from July 1958. In the 1960s Australia became the first country to make the recording of cockpit voices compulsory too.
Today every airliner carries both.

:::photo{src="/lesson-images/agent-from-scratch/flight-recorder.webp" alt="A battered orange sphere with Russian lettering and the number 96, a flight recorder on display" credit="Russianname" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Fliight_recorder_from_TU-M3.jpg"}
An emergency flight recorder from a Soviet aircraft. The lettering reads "onboard emergency recorder".
:::

An agent's trace is its flight recorder: every decision and every result, written as it happens, read after something
goes wrong.
:::

:::step{type=concept title="A trace, one line per event" file="07-seeing-and-testing/tracelog.py" line="1-22"}
`agent.py` now reports every event of a run to `tracelog.record(event)`. An event is a dictionary, and its `kind` says
what happened:

| kind | its other fields |
|---|---|
| `task` | task: what the person asked. `start()` (written) records it when a run begins, and empties the file first |
| `model` | step, tool_calls (the names of the tools it asked for), answer, tokens, ms |
| `tool` | name, arguments, result, ms |

The trace is the file `trace.jsonl`: one JSON object on each line. This form is called JSON Lines. A new event is simply
one more line at the end, and to read the file back you parse it line by line. (The environment variable `GEARLOG_TRACE`
can name another file.)

`ms` are milliseconds. The agent looks at `time.perf_counter()`, a clock made for measuring, before and after each call,
and takes the difference. It counts the tokens in the same way, with `llm.USAGE`.

`summary()` turns the trace into the five numbers you look at first:

| Name | What it holds |
|---|---|
| `steps` | how many `model` events there are |
| `tool_calls` | how many `tool` events there are |
| `errors` | how many of the tools' results are an error. A result is JSON text, as `run_tool` made it |
| `tokens` | the tokens of all `model` events together |
| `ms` | the milliseconds of all events together, as a whole number |

One piece of Python helps with the first function. Two stars spread a dictionary into a new one, so you can put a field
in front of the fields that are already there:

```python
found = {"kind": "rope", "free": 10}
{"id": 7, **found}      # gives {"id": 7, "kind": "rope", "free": 10}
```
:::

:::step{type=task task=step_trace title="Your turn: a trace of every step" file="07-seeing-and-testing/tracelog.py" line="24-33"}
In `tracelog.py`, write two functions.

`record(event)` adds the event to the end of the trace, as one line of JSON. The line holds the event's own fields and
the time, under the name `t`. `start()`, a few lines above, writes such a line for the task. But it opens the file so
that the old content is thrown away. Yours must keep it.

`summary(path)` reads the trace and returns a dictionary with the five numbers from the table. `read(path)` (written)
gives you the events as a list.

```bash run
cd /workspace/07-seeing-and-testing && rm -rf state && echo y | python agent.py "Reserve 5 stretchers for tomorrow's Hampta Pass sweep, or as many as are free." && python tracelog.py
```

Captured in this lab with the finished code:

```text
  step 1: check_stock {"kind":"stretcher","date":"2026-12-05"}
  step 2: reserve_gear {"kind":"stretcher","count":2,"date":"2026-12-05","mission":"Hampta Pass sweep"}
Gearlog wants to reserve_gear {'kind': 'stretcher', 'count': 2, 'date': '2026-12-05', 'mission': 'Hampta Pass sweep'}. Allow? [y/N]   step 3: answers
Reserved the 2 free stretchers for the 2026-12-05 Hampta Pass sweep: STR-02 and STR-03.
{'steps': 3, 'tool_calls': 2, 'errors': 0, 'tokens': 1739, 'ms': 3873}
```

Now look into the trace itself. `grep` prints the lines of the file that contain the word:

```bash run
cd /workspace/07-seeing-and-testing && grep '"model"' trace.jsonl
```

```text
{"t": 1798060869.467, "kind": "model", "step": 1, "tool_calls": ["check_stock"], "answer": null, "ms": 1246.2, "tokens": 494}
{"t": 1798060870.698, "kind": "model", "step": 2, "tool_calls": ["reserve_gear"], "answer": null, "ms": 1230.7, "tokens": 584}
{"t": 1798060872.095, "kind": "model", "step": 3, "tool_calls": [], "answer": "Reserved the 2 free stretchers for the 2026-12-05 Hampta Pass sweep: STR-02 and STR-03.", "ms": 1393.1, "tokens": 661}
```

494, 584, 661: each step costs more than the one before. Each call sends the whole conversation again (chapter 1), now
with one more tool result in it. Your numbers will differ a little. Press **Check**.
:::

:::step{type=concept title="A model you write yourself" file="07-seeing-and-testing/scripted.py" line="1-23"}
To test the loop, the model's replies must be fixed beforehand. The agent reaches the model through one function,
`llm.chat`. So a test can put something else in its place, as long as it can be called in the same way and gives back
the same kind of reply. A **scripted model** plays a list of replies that you wrote:

```python
model = ScriptedModel([call("check_stock", kind="stretcher", date="2026-12-05"), text("Two stretchers are free.")])
```

`call(...)` and `text(...)` (written) build the two kinds of replies: one that asks for a tool, and one that answers.
The scripted model also keeps every request in `model.requests`, so that a test can look at what the agent **sent**. Did
the tool's result reach the model?

**An object you can call.** `model` is an object, and still the agent calls it like a function: `llm.chat(messages,
tools)`. A class allows that with a method named `__call__`. Here is a small one, for a counter at a door:

```python
class Counter:
    def __init__(self):
        self.count = 0

    def __call__(self):
        self.count = self.count + 1
        return self.count

door = Counter()
door()      # 1
door()      # 2
```

Unlike a plain function, it can remember something from one call to the next, in `self`.

**A list that goes on growing.** The agent adds messages to its list all the time. If you keep that list itself, your
record of an early request grows with it. `list(shopping)` makes a copy, and a copy stays as it is.

Check yourself: what can a scripted test not tell you? (Whether the real model will choose well. Scripted tests check
your code, the loop, the tools and the gate; the model's choices are checked by evaluating real runs, chapter 8.)
:::

:::step{type=example title="Worked example: the first test, line by line" file="07-seeing-and-testing/test_agent.py" line="16-36"}
`test_agent.py` has one finished test, `test_answers_from_stock`. Its first line writes the script: first the model asks
for `check_stock`, then it answers. The next line runs the agent and compares its answer. The last two look at what the
agent sent on the **second** call, `model.requests[1]`. In there must be a tool message, and its content must say that 2
stretchers are free.

Around it are a few helpers from pytest, the test tool:

| In the file | What it does |
|---|---|
| `@pytest.fixture(autouse=True)` | runs `fresh()` around every test in this file. What is above `yield` happens before the test, what is below it happens afterwards |
| `tmp_path` | a new, empty folder for this one test. The trace goes there |
| `monkeypatch` | changes something for this one test, and puts it back afterwards |
| `monkeypatch.setattr(llm, "chat", model)` | puts your scripted model in the place of `llm.chat`. The helper `script(...)` does that for you |

You never call `fresh` or make `monkeypatch` yourself. When a test names `monkeypatch` or `tmp_path` in its brackets,
pytest hands it over.
:::

:::step{type=task task=scripted_tests title="Your turn: tests with a scripted model" file="07-seeing-and-testing/test_agent.py" line="32-45"}
First, in `scripted.py`, write `ScriptedModel.__call__`. It keeps a copy of the messages in `self.requests`, and gives
back the next reply of the script. When the script is over, it answers `(the script has ended)`, as often as it is
asked.

Then, in `test_agent.py`, write two tests:

| Name | The story it plays | What it must prove |
|---|---|---|
| `test_recovers_from_an_error` | the model asks for 5 stretchers on 2026-12-05, reads the error, and asks for 2 | the error reached the model, and the books hold exactly the 2 new stretchers |
| `test_stops_after_max_steps` | the model asks for a tool again and again | the agent gives up with its message, and called the model as often as it was allowed to, not once more |

Three things you will need:

- `store.reservations()` gives all bookings as a list, and there are some before your test begins.
- Without a `confirm` function the gate says no (chapter 6). A test that should write hands one over that says yes.
- `agent.run(..., max_steps=3)` sets the limit for one run.

```bash run
cd /workspace/07-seeing-and-testing && python -m pytest -q test_agent.py
```

Captured in this lab with the finished code:

```text
...                                                                      [100%]
3 passed in 0.04s
```

Three tests in a fraction of a second, no network, no tokens. The check also runs your tests against two broken copies
of Gearlog, one that ignores the step limit and one that lets a tool's error escape: your tests must fail on both. Press
**Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A run used 3 steps and 1,739 tokens. After a colleague's change, the same task takes 6 steps. Where do you look in the
trace?
:::
- [ ] At the task event: it shows if the question has changed
- [ ] At the sum of the tokens: it shows which of the steps are the new ones
- [x] At the calls, step by step, and at the results that led to them
:::explain
The trace shows the path. A call that comes twice, or a result that is an error, usually explains the extra steps. The
sum only tells you that something is different.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your tests pass on your agent. Why does the check also run them on two broken copies of it?
:::
- [x] A test is only worth something if it fails when the thing breaks
- [ ] The broken copies show how fast the tests can find a mistake
- [ ] A test has to pass several times before its result can be trusted
:::explain
A test that passes whatever the code does proves nothing. Planting a bug and watching the test catch it is the quickest
proof that it tests something.
:::
:::

:::step{type=deep-dive title="Go deeper: tracing and testing in practice"}
- **OpenTelemetry.** The industry's standard for traces has conventions for calls to models and tools (their names begin
  with `gen_ai`). A trace file like yours is the same idea without the tooling.
- **Your own thinking time counts.** The gate waits for the person inside the tool's `ms`. When you type the y yourself
  instead of using `echo y`, the seconds you take are in the sum.
- **Record and replay.** Instead of writing scripts by hand, record real model replies once and replay them in tests.
- **What to test.** The loop, the gate, the error paths and trimming with scripts; the model's choices with evaluations
  on real runs.
- **Sources:** IEEE Spectrum, "The Inventor of the Black Box Was Told to Drop the Idea and 'Get On With Blowing Up Fuel
  Tanks'" (David Warren); FAA Historical Chronology, 5 August 1957; the JSON Lines format; pytest documentation,
  fixtures and monkeypatch.
:::

:::step{type=recap}
You can now:

- trace every model and tool call with its tokens and time, and sum a run up;
- see why each step costs more than the last;
- test an agent's loop with a scripted model, and prove the tests catch real bugs.

Next, chapter 8: Gearlog, finished, and graded on real requests.
:::

:::step{type=story title="What did it do, and will it still do it?"}
A rescuer says Gearlog "booked the wrong ropes yesterday". What did it do: which tools, in what order, with which
arguments, and what did they return? Today the only record is whatever scrolled past on the terminal.

And when you change the loop next month, how will you know you did not break the step limit or error handling? Running the
real model for every check is slow, costs tokens, and gives slightly different answers each time.

Two tools answer both questions: a **trace** of every step, and **tests** that replace the model with a script.

:::mission
Write each step of a run to a trace file and sum it up; then build a scripted model and write tests that fail when the
loop's step limit or its error handling breaks.
:::
:::

:::step{type=history title="The box that survives"}
In 1953 and 1954, de Havilland Comet airliners, the first jets in passenger service, broke up in the air, and nobody knew
why: there were few witnesses and no record of the last minutes. David Warren, a scientist at Australia's Aeronautical
Research Laboratories, proposed a small recorder that would keep the cockpit voices and instrument readings and survive
the crash. His prototype flew in the late 1950s, and flight recorders became mandatory, first in Australia and then
around the world.

:::photo{src="/lesson-images/agent-from-scratch/flight-recorder.webp" alt="A battered orange sphere with Russian lettering and the number 96, a flight recorder on display" credit="Russianname" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Fliight_recorder_from_TU-M3.jpg"}
An emergency flight recorder from a Soviet aircraft. The lettering reads "onboard emergency recorder".
:::

An agent's trace is its flight recorder: every decision and every result, written as it happens, read after something
goes wrong.
:::

:::step{type=concept title="A trace, one line per event" file="07-seeing-and-testing/tracelog.py" line="1-22"}
`agent.py` now records every event of a run to `trace.jsonl` (the path can be changed with GEARLOG_TRACE), one JSON object
per line (JSON Lines, easy to append and to read back):

| kind | fields |
|---|---|
| task | the task, when the run starts (`start()` clears the file) |
| model | step, tool_calls (names), answer, tokens, ms |
| tool | name, arguments, result, ms |

`summary()` turns a trace into the numbers you check first: model calls (steps), tool calls, tool errors, tokens and
milliseconds. The agent measures tokens from `llm.USAGE` before and after each call, and time with `time.perf_counter()`.
:::

:::step{type=task task=step_trace title="Your turn: a trace of every step" file="07-seeing-and-testing/tracelog.py" line="24-35"}
In `tracelog.py`, write `record(event)` (append `{"t": time.time() rounded to 3, **event}` as one JSON line) and
`summary(path)` (steps, tool_calls, errors, tokens, ms).

```bash run
cd /workspace/07-seeing-and-testing && rm -rf state && echo y | python agent.py "Reserve 5 stretchers for tomorrow's Hampta Pass sweep, or as many as are free." && python tracelog.py
```

Captured in this lab with the finished code:

```text
  step 1: check_stock {"kind":"stretcher","date":"2026-12-05"}
  step 2: reserve_gear {"kind":"stretcher","count":2,"date":"2026-12-05","mission":"Hampta Pass sweep"}
Gearlog wants to reserve_gear {...}. Allow? [y/N]
  step 3: answers
I have reserved 2 stretchers (IDs: STR-02, STR-03) for tomorrow's Hampta Pass sweep.
{'steps': 3, 'tool_calls': 2, 'errors': 0, 'tokens': 1398, 'ms': 4464}
```

Look inside `trace.jsonl`: the three model events used 387, 471 and 540 tokens. Each step costs more than the one before,
because each call sends the whole conversation again (chapter 1), now with one more tool result in it. Press **Check**.
:::

:::step{type=concept title="A model you write yourself" file="07-seeing-and-testing/scripted.py" line="1-17"}
To test the loop, the model's replies must be fixed in advance. `llm.chat` is one function, so a test can replace it with
anything that takes the same arguments and returns the same kind of reply. A **scripted model**:

```python
model = ScriptedModel([call("check_stock", kind="stretcher", date="2026-12-05"), text("Two stretchers are free.")])
```

returns those replies in order (then "(the script has ended)"), and keeps a copy of every request's messages in
`model.requests`, so a test can check what the agent **sent**: did the tool result reach the model?

`test_agent.py` has one test written, `test_answers_from_stock`, and a fixture that gives every test fresh records and
its own trace file. `monkeypatch.setattr(llm, "chat", model)` swaps the model in for one test only.

Check yourself: what can a scripted test not tell you? (Whether the real model will choose well. Scripted tests check
your code, the loop, the tools and the gate; the model's choices are checked by evaluating real runs, chapter 8.)
:::

:::step{type=task task=scripted_tests title="Your turn: tests with a scripted model" file="07-seeing-and-testing/test_agent.py" line="32-46"}
1. In `scripted.py`, write `ScriptedModel.__call__`: save `list(messages)` in `self.requests`, return the next reply, or
   `text("(the script has ended)")` when none are left.
2. In `test_agent.py`, write the two tests described in the TODOs: `test_recovers_from_an_error` (5 stretchers fails, 2
   succeeds; assert the error reached the model and exactly 2 stretchers were reserved) and `test_stops_after_max_steps`.

```bash run
cd /workspace/07-seeing-and-testing && python -m pytest -q test_agent.py
```

Captured in this lab with the finished code:

```text
...                                                                      [100%]
3 passed in 0.03s
```

Three tests in 0.03 seconds, no network, no tokens. The check also runs your tests against two broken copies of Gearlog,
one that ignores the step limit and one that lets a tool's error escape: your tests must fail on both. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A run used 3 steps and 1,398 tokens. A colleague's change makes the same task use 6 steps. What do you check in the trace?
:::
- [ ] Only the final answer
- [x] The model events' tool calls, step by step: which extra calls appeared, and what results led to them
- [ ] The token total only
:::explain
The trace shows the path. A repeated call or an error result usually explains extra steps.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your tests pass on your agent. Why does the check also run them on broken copies?
:::
- [ ] To test the broken copies
- [x] A test that passes whatever the code does proves nothing; it must fail when the behaviour it protects breaks
- [ ] To make the check slower
:::explain
Planting a bug and watching a test catch it is the quickest proof that the test tests something.
:::
:::

:::step{type=deep-dive title="Go deeper: tracing and testing in practice"}
- **OpenTelemetry.** The industry's standard for traces has conventions for model and tool calls (gen_ai spans); a trace
  file like yours is the same idea without the tooling.
- **Record and replay.** Instead of writing scripts by hand, record real model replies once and replay them in tests.
- **What to test.** The loop, the gate, the error paths and trimming with scripts; the model's choices with evaluations
  on real runs.
- **Sources:** Australian Government, history of the black box flight recorder (David Warren); JSON Lines format; pytest
  documentation, monkeypatch.
:::

:::step{type=recap}
You can now:

- trace every model and tool call with its tokens and time, and sum a run up;
- see why each step costs more than the last;
- test an agent's loop with a scripted model, and prove the tests catch real bugs.

Next, chapter 8: Gearlog, finished, and graded on real requests.
:::

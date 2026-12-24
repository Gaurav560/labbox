:::step{type=story title="The change that sent brown water to the wrong team"}
A new developer at the board tidies up the desk graph. The dictionary `TEAMS` looks longer than it needs to be, so they
shorten it. Every example they try by hand still works: leaks go to the repair crew, bills to the billing office. They try
no complaint about brown water. Two days later, such a complaint from a street near the district hospital is still with a
repair crew. The health team should have had it within 4 hours.

Graphs are programs, and programs need **tests**: small pieces of code that run the graph on known inputs and check the
results, every time anything changes. The good news is that most of a graph is plain Python. Routers, reducers and Python
nodes are tested like any function. A model node is tested with a **fake model** that answers from a list. And a pause for
approval is tested with a checkpointer, like the real thing.

In this chapter you write the tests. The check then does to the desk what the new developer did: it plants a bug, and
looks whether your test notices.

:::mission
Write a test which proves that dirty water goes to the health team, and one which proves that a big repair waits for the
engineer and that her no ends the run. Both must be strong enough to fail when a bug is planted.
:::
:::

:::step{type=history title="Bugs, tests and planted mistakes"}
:::before{title="Testing by trying things"}
Programmers checked their work by running it on a few inputs by hand, and stopped when the results looked right.
:::

On **9 September 1947** the operators of the Harvard Mark II found a moth trapped in a relay and taped it into the log
book: "first actual case of bug being found". The word was older, but the page became famous. Testing became a
discipline with Glenford Myers's **"The Art of Software Testing"** (**1979**), and everyday practice with Kent Beck's
**SUnit** (**1994**) and **JUnit** (**1997**): tests written as code, run in a second. In **1971** Richard Lipton
proposed **mutation testing**: change the program on purpose and see whether the tests notice. A test that still
passes after a planted bug is not testing that behaviour, which is exactly how this chapter's checks judge your tests.

:::solved
**Changes without fear.** Every rule of the desk is written down as a test, and a change that breaks one is caught in
seconds, not in a hospital ward.
:::

:::timeline
- **1947** The moth in the Mark II.
- **1971** Mutation testing proposed.
- **1979** "The Art of Software Testing".
- **1994 to 1997** SUnit and JUnit.
:::

The page from the Mark II log book, 9 September 1947, with the moth still taped to it.

:::photo{src="/lesson-images/langgraph/moth.webp" alt="A page of a squared log book with handwritten times and notes, a moth taped to it, and the line: First actual case of bug being found" credit="Naval Surface Warfare Center, Dahlgren" license="Public domain" source="https://commons.wikimedia.org/wiki/File:H96566k.jpg"}
The Harvard Mark II log, 9 September 1947.
:::
:::

:::step{type=concept title="A fake model, and a worked example" file="20-testing/test_desk.py" line="1-18"}
The desk takes its chat model as an argument, `build_graph(llm=None, ...)`. So a test can hand it a fake one:

```python
def fake_llm():
    return GenericFakeChatModel(messages=iter([AIMessage("We have your complaint and will reply soon.")] * 5))

def test_small_repair_is_scheduled():
    state = build_graph(fake_llm()).invoke({"text": "Pipe leaking near the gate", "estimate": 1200})
    assert state["team"] == "repair crew"
    assert state["reply"] == "We have your complaint and will reply soon."
```

`GenericFakeChatModel` answers every call with the next message of its list. Here the list holds the same message five times.
It needs no network, costs nothing, and says the same every time.

The tool that runs the tests is **pytest**. It looks for files named `test_*.py`, and calls every function in them whose name
begins with `test_`. A function that returns normally has **passed**. An `assert` that is not true stops it: then it has
**failed**, and pytest shows the line and both values.

This test runs the **whole graph** and looks at the final state. You can also test smaller pieces:

| What you test | How |
|---|---|
| a router or a reducer | call the function with a small dictionary |
| a node | call it, or run it from the compiled graph: `app.nodes["route"].invoke({"kind": "dirty_water"})` gives `{'team': 'health team'}` |
| a model node | hand in a fake model, or let it talk to a fake server, as the checks of this course do |
| a way through the graph | `invoke` with a known input, assert on the final state |
| a pause | a checkpointer, a thread id, then `Command(resume=...)` |
:::

:::step{type=task task=test_routes title="Your turn: a test for routing" file="20-testing/test_desk.py" line="21-24"}
**The goal:** a test that fails as soon as dirty water goes to anyone but the health team.

Finish `test_dirty_water_goes_to_health`. Think of a complaint that is clearly about dirty water (the words that count are in
`rules.py`). Run the whole desk on it, with the fake model, and assert what must be true at the end.

**It works when** the test passes on the desk as it is, and fails on a desk that sends dirty water to another team.

The usual slip: asserting only that the `kind` is `dirty_water`. That is true on the broken desk as well.

Run your tests:

```bash run
cd /workspace/20-testing && python -m pytest -v
```

You should see `test_dirty_water_goes_to_health PASSED`. But the empty test passed too, before you wrote a line. So see
whether yours notices the mistake. These two lines copy the folder to `/tmp/broken`, make the new developer's change there,
and run your tests on that copy:

```bash run
rm -rf /tmp/broken && cp -r . /tmp/broken
(cd /tmp/broken && sed -i 's/"dirty_water": "health team", //' desk.py && grep "^TEAMS" desk.py && python -m pytest -q)
```

Here `FAILED test_desk.py::test_dirty_water_goes_to_health` is good news. Your own `desk.py` has not changed.

Press **Check**. It does the same with two broken desks.
:::

:::step{type=concept title="Testing a pause" file="20-testing/test_desk.py" line="27-32"}
A test for a pause does what the person's program does: it starts the run, looks at the question, and answers it. Here is one
for the meter desk of chapter 10. A reading over 50,000 litres waits for a clerk, and only a right reading gets a bill:

```python
def test_strange_reading_waits_for_the_clerk():
    app = build_meter_desk(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "house-12"}}
    state = app.invoke({"house": 12, "litres": 91000}, config)
    assert state["__interrupt__"][0].value["litres"] == 91000    # it stopped, and it shows the number
    assert app.get_state(config).next == ("check_reading",)      # it waits at the right node

    state = app.invoke(Command(resume={"right": False}), config)
    assert "bill" not in state                                   # a wrong reading gets no bill
```

The last line is the important one. It says what must **not** happen. We planted a bug in the meter desk, so that it always
writes a bill, and ran the test again:

```text
>       assert "bill" not in state                                   # a wrong reading gets no bill
        ^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: assert 'bill' not in {'house': 12, 'litres': 91000, 'right': False, 'bill': 'House 12: 91000 litres'}
```

Without that line the test would have passed, and house 12 would have got a bill for 91,000 litres.

:::diagram{name="lg-mutation"}
Real pytest results for this chapter's desk: four tests, on the correct desk and with the planted bug.
:::
:::

:::step{type=task task=test_interrupts title="Your turn: a test for the pause" file="20-testing/test_desk.py" line="27-32"}
**The goal:** a test that fails when a big repair no longer waits for the engineer, or when her no is not respected.

Finish `test_big_repair_waits_for_engineer`. Hand in a repair of Rs 65,000, and refuse it with
`{"approve": False, "note": "no budget"}`. The test has to prove three things:

| When | What must be true |
|---|---|
| after the first call | the run stopped with a question, and the question shows the `estimate`, 65000 |
| after her answer | the `status` is `refused: no budget` |
| after her answer | nobody wrote a `reply` to the citizen |

You may also assert at which node the run waits, as in the example.

**It works when** the test passes on the desk as it is, and fails on every desk that breaks one of the three.

The usual slip: building the graph without a checkpointer. The run still stops with its question, but nothing is saved. We
tried it: `get_state` answers `ValueError: No checkpointer set`, and a resume `RuntimeError: Cannot use Command(resume=...)
without checkpointer`.

```bash run
cd /workspace/20-testing && python -m pytest -v
```

Now two broken desks. In the first one, only repairs over Rs 5 lakh wait for the engineer. In the second one, the citizen
gets a reply whatever she says:

```bash run
rm -rf /tmp/broken && cp -r . /tmp/broken
(cd /tmp/broken && sed -i 's/50_000/500_000/' desk.py && grep "^APPROVAL" desk.py && python -m pytest -q)
```

```bash run
rm -rf /tmp/broken && cp -r . /tmp/broken
(cd /tmp/broken && sed -i 's/ if state\["status"\] == "approved" else END//' desk.py && grep -A1 "^def after" desk.py && python -m pytest -q)
```

Both times `test_big_repair_waits_for_engineer` should fail, and each time at another line of your test.

Press **Check**.
:::

:::step{type=try title="One red test, and a bug that no test sees"}
With both tests written:

```bash run
cd /workspace/20-testing && python -m pytest -v
```

```text
...
collecting ... collected 3 items

test_desk.py::test_small_repair_is_scheduled PASSED                      [ 33%]
test_desk.py::test_dirty_water_goes_to_health PASSED                     [ 66%]
test_desk.py::test_big_repair_waits_for_engineer PASSED                  [100%]

============================== 3 passed in 0.52s ===============================
```

Three tests in half a second, with no model and no network. On the new developer's desk one of them failed, as you saw in your first
task. Here is one of our runs on that desk:

```text
TEAMS = {"billing": "billing office"}
.F.                                                                      [100%]
=================================== FAILURES ===================================
_______________________ test_dirty_water_goes_to_health ________________________

    def test_dirty_water_goes_to_health():
        state = build_graph(fake_llm()).invoke({"text": "Brown water from the tap", "estimate": 0})
        assert state["kind"] == "dirty_water"
>       assert state["team"] == "health team"
E       AssertionError: assert 'repair crew' == 'health team'
E         
E         - health team
E         + repair crew

test_desk.py:24: AssertionError
=========================== short test summary info ============================
FAILED test_desk.py::test_dirty_water_goes_to_health - AssertionError: assert...
1 failed, 2 passed in 0.40s
```

The change is caught before it reaches anyone. pytest names the line, and shows both values.

Look at what did **not** catch it. The two other tests still passed (the two dots around the `F`), because they never send
brown water. So what happens when the next change hits a rule that none of your tests looks at? Take the other entry out of
`TEAMS`, the one for the bills:

```bash run
rm -rf /tmp/broken && cp -r . /tmp/broken
(cd /tmp/broken && sed -i 's/, "billing": "billing office"//' desk.py && grep "^TEAMS" desk.py && python -m pytest -q)
```

```text
TEAMS = {"dirty_water": "health team"}
...                                                                      [100%]
3 passed in 0.39s
```

Three green dots, and on this desk every complaint about a bill now goes to the repair crew. Your tests did nothing wrong. None of
them sends a bill. Green means only: the rules that somebody wrote a test for still hold. Every rule needs a test of its own.
:::

:::step{type=predict title="Guess first"}
:::question
Your routing test asserts only `state["kind"] == "dirty_water"`. You run it on the desk that sends dirty water to the repair crew.
What happens?
:::
- [ ] The test fails, because the complaint went to the wrong team
- [ ] pytest reports an error, because the state holds no team
- [x] The test passes
:::explain
We tried it, and all three tests passed. The kind is still right. The mistake is in the team, and nothing in that test looks at
the team. A test checks only what it asserts.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why use a fake model in tests?
:::
- [x] Then a test that fails means that the code has changed
- [ ] A real model gives answers that no assert can compare with anything
- [ ] The fake model shows how good the answers of the real one will be
:::explain
The fake one says the same every time. With a real model, a test could fail because it chose other words today. Its answers are
judged separately, with evaluations.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a planted bug (a mutation) tell you about a test?
:::
- [ ] How many lines of the program the test has run
- [x] Whether the test would notice that kind of mistake
- [ ] Whether the program has other bugs that nobody has found yet
:::explain
A test can run every line and still assert nothing. If it passes on the right code and on the wrong code, it protects nothing.
:::
:::

:::step{type=deep-dive title="Go deeper: testing graphs in production"}
**Run a part of a graph.** With a checkpointer, a test can start in the middle: `app.update_state(config, values,
as_node="route")` writes a state as if `route` had just finished, and `app.invoke(None, config)` goes on from there. And
`app.invoke(values, config, interrupt_after=["triage"])` stops after one node.

**Evaluations.** Tests check your code. Evaluations check the model's answers, on many real examples (the LangChain course,
chapter 26). A project needs both.

**Record real failures.** Every hand-over from chapter 14 and every wrong team is a test that waits to be written.
:::

:::step{type=recap}
You can now:

- test routers, nodes and whole paths of a graph with pytest;
- replace the model with a fake one to keep tests fast and repeatable;
- test a pause and its resume with a checkpointer;
- judge a test by planting a bug and seeing whether it fails.

Next, chapter 21: running Harsh as a server.

:::photo{src="/lesson-images/langgraph/lg-20-notes.webp" alt="Handwritten notes titled Testing graphs, graphs are programs, test them: routers, reducers and Python nodes are tested like any function, a fake model answers model nodes from a list, and a pause is tested with a checkpointer and Command resume; fake model, invoke a known input, assert the final state, plant a bug, the right test fails; 3 tests in 0.19 seconds with no model and no network; with the planted bug only the routing test failed; a test of kind only passed with the bug; assert what must not happen too, no reply" ai="true"}
One page of notes for this chapter. Its time, 0.19 seconds, comes from an earlier run.
:::
:::

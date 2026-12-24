:::step{type=story title="A storm night"}
After a monsoon storm, complaints arrive in a burst: a pipe burst outside the bakery, no water in Tilak Nagar, brown
water in Old Market, a leak at the Gandhi Chowk tank, a broken meter cover. Each needs the same triage, and the number of
complaints is not known until the night is over. A graph with a fixed number of nodes cannot have "one triage node per
complaint" drawn in advance.

`Send` solves that: a function looks at the state and returns **one task per item**, each running the same node with
its own small input, all at once. Their results flow back into the shared state through a reducer.

The repairs then split: anything over Rs 50,000 needs the executive engineer's approval; smaller ones go straight to
tomorrow's schedule. A node that decides **where to go next** and **what to write** at the same moment can return a
`Command`, which does both.

:::mission
Fan out one triage per complaint with `Send` and collect the results, then write a planning node that routes each repair
with a `Command`.
:::
:::

:::step{type=history title="Fork, join, and commands"}
:::before{title="One thing at a time"}
Early programs did one thing at a time, even when the work split naturally into independent pieces.
:::

In **1963** Melvin Conway described **fork and join**: split a computation into parts that run at the same time, then
wait for them all. Google's **MapReduce** (**2004**) made the same shape (map each item, then reduce the results) the way
to process the web's data. In LangGraph, `Send` is the fork, and a reducer on the results is the join. Separately, the
**Command** pattern (described in the "Design Patterns" book of **1994**) wraps an instruction and its data in one object;
LangGraph's `Command` carries "go here" and "change this" together.

:::solved
**As many parallel tasks as the data needs**, decided at run time, and nodes that can steer the graph themselves.
:::

:::timeline
- **1963** Fork and join (Conway).
- **1994** The Command pattern.
- **2004** MapReduce.
:::
:::

:::step{type=concept title="Send: one task per item" file="06-send-command/graph.py" line="14-37"}
A function used as a conditional edge may return `Send` objects instead of node names. Each `Send(node, input)` starts
that node once, with **its own input**. Here is a desk that looks at the water meter of every house in a street. Nobody
knows in advance how many houses there are:

```python
def one_each(state: Street) -> list[Send]:
    work = []
    for house, litres in state["readings"].items():
        work.append(Send("look_at_house", {"house": house, "litres": litres}))
    return work

graph.add_conditional_edges(START, one_each, ["look_at_house"])
```

With the readings `{"12": 380, "14": 910, "16": 420}` this made three `Send`s. The node `look_at_house` ran three times in
the same step, each time with one house and its litres, not with the whole street. Every run returned a list with one
note, and the reducer of `notes` joined the lists:

```text
['house 12: normal', 'house 14: very high', 'house 16: normal']
```

Harsh's storm night has the same shape. The node is `triage_one`, and its own small state is `OneComplaint`: one complaint,
under the key `text`. Each run returns `{"tickets": [ticket]}`, and `tickets` has the `operator.add` reducer, so the
results are collected into one list, whatever the order they finish in. Then `summarise` runs once, with all of them.

:::diagram{name="lg-send"}
The real storm night: five Sends in one step, then a Command per repair.
:::
:::

:::step{type=task task=fan_out title="Your turn: one triage per complaint" file="06-send-command/graph.py" line="24-27"}
**The goal:** every complaint of the night gets its own triage, all at the same time.

Finish `fan_out(state)`. It returns a list with one `Send` for each complaint in `state["complaints"]`. Each one starts
`triage_one`, and gives it the complaint in the shape that `OneComplaint` describes.

**It works when** two complaints give two `Send`s, and a night with four complaints ends with four tickets and the
summary `4 complaints, 1 urgent`.

The usual slip: returning node names, `["triage_one"]`, as in chapter 3. Then `triage_one` runs once, with the whole
night's state, which has no `text`. We tried it: `KeyError: 'text'`. Each run needs its own small input, and only
`Send` carries one.

Run the storm night:

```bash run
cd /workspace/06-send-command && python main.py
```

The first lines show the five tickets, each with its severity, its kind and an estimate.

Press **Check**.
:::

:::step{type=concept title="Command: go there, and write this" file="06-send-command/graph.py" line="56-60"}
So far nodes returned updates, and edges decided where to go. A node can do both by returning a `Command`. This one belongs
to the night watch at the pumps, and reads the pressure in the pipes:

```python
def read_pressure(state: Watch) -> Command[Literal["open_valve", "write_log"]]:
    if state["bar"] < 1.0:
        return Command(goto="open_valve", update={"note": "pressure too low"})
    return Command(goto="write_log", update={"note": "pressure normal"})
```

`goto` is the name of the next node, `update` is the change to the state. The next node already sees the update. We ran it
with 0.6 and with 2.1 bar, and each of the two next nodes added its own words to the note:

```text
{'bar': 0.6, 'note': 'pressure too low, valve opened'}
{'bar': 2.1, 'note': 'pressure normal, logged'}
```

The return type lists where the node may go, so the graph's diagram and `compile()` know the possible paths, and the graph
needs no edge out of this node. We tried `plan`, the node in your file, without the `Command[Literal[...]]` annotation: it
still ran correctly, but the diagram drew `plan --> __end__` instead of the two dotted arrows to `engineer_approval` and
`schedule`.

Use `Command` when the decision and the update come from the same work (here, reading the pressure); use a conditional edge
when the decision is a separate question.
:::

:::step{type=task task=command_goto title="Your turn: route the repair" file="06-send-command/graph.py" line="56-60"}
**The goal:** an expensive repair goes to the executive engineer, a cheaper one straight to tomorrow's schedule, and the
status says which.

Finish `plan(state)`. The code there now sends every repair to `schedule`, whatever it costs. It should decide by
`state["estimate"]`:

| estimate | next node | `status` to write |
|---|---|---|
| more than `APPROVAL_OVER` | `engineer_approval` | `waiting for the engineer` |
| `APPROVAL_OVER` or less | `schedule` | `scheduled` |

The usual slip: a `Command` with `goto` but without `update`. The run reaches `schedule`, which adds " for tomorrow" to a
status nobody wrote. We tried it: `KeyError: 'status'`.

Run it again. The repair for Rs 65,000 should now wait for the engineer:

```bash run
cd /workspace/06-send-command && python main.py
```

Press **Check**.
:::

:::step{type=try title="Five complaints at once, and a rule that forgot something"}
```bash run
cd /workspace/06-send-command && python main.py
```

```text
  high    leak         Rs 18,000  Pipe burst outside the bakery on Station Road
  high    no_water     Rs 65,000  No water in Tilak Nagar since the storm
  urgent  dirty_water  Rs 40,000  Brown water in Old Market
  high    leak         Rs 18,000  Leak at the Gandhi Chowk tank
  normal  billing      Rs      0  Meter cover broken, bill looks wrong
5 complaints, 1 urgent

leak, Rs 18,000: scheduled for tomorrow

no_water, Rs 65,000: waiting for the engineer (sent to the executive engineer)

dirty_water, Rs 40,000: scheduled for tomorrow

leak, Rs 18,000: scheduled for tomorrow
```

Five `Send`s, five triages in one step, one list of tickets, one summary. The `Command` sent the Rs 65,000 repair to the
engineer and scheduled the others. (The meter complaint has an estimate of Rs 0, so `main.py` plans no repair for it.)

Now read the third repair. The brown water in Old Market is **urgent**: chapter 1 promised a response within four
hours, because people may drink it. `plan` scheduled it "for tomorrow", because `plan` only looks at the cost. Every line
of code did what it was told; the rule was incomplete. A real plan node checks severity first (urgent goes to an
emergency crew today, whatever it costs) and cost second. Graphs make such gaps easy to fix, because the decision lives
in one small function, but only if someone reads the results.
:::

:::step{type=predict title="Guess first"}
:::question
`tickets` loses its `operator.add` reducer. What happens when five `triage_one` runs return in the same step?
:::
- [x] The run stops: one key cannot take five updates in a step
- [ ] Only the ticket that finished last is kept in the state
- [ ] LangGraph sees five lists and joins them into one by itself
:::explain
We tried it: `InvalidUpdateError: At key 'tickets': Can receive only one value per step`. Parallel updates to the
same key always need a reducer (chapter 5).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does each `Send` carry?
:::
- [ ] The whole state, so that the node can read everything
- [x] The name of a node, and that run's own input
- [ ] A text message that the node prints while it runs
:::explain
That is what makes it map-reduce: small inputs out, results reduced back in.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When is `Command` a better choice than a conditional edge?
:::
- [ ] Whenever a node can lead to more than two different nodes
- [ ] Whenever the next node has to run in the same step
- [x] When one piece of work gives the decision and the update
:::explain
If deciding is a separate question, keep it a routing function; if it falls out of the node's work, a Command is simpler.
:::
:::

:::step{type=deep-dive title="Go deeper: Send and Command in practice"}
**Orchestrator and workers.** Replace `fan_out`'s list with a model that splits a task into parts ("plan the storm
response by area"), and you have the orchestrator-workers pattern.

**Limits.** A thousand complaints means a thousand parallel node runs, and with model nodes, a thousand calls at once.
Batch them, or cap concurrency (`max_concurrency` in the config).

**Command across graphs.** In multi-agent systems (Part 3), a `Command` can send control to a node in the parent graph:
that is how one agent hands over to another.
:::

:::step{type=recap}
You can now:

- fan out one task per item with `Send`, each with its own input;
- collect parallel results with a reducer;
- route and update in one return value with `Command`;
- read results critically, after an urgent complaint was scheduled for tomorrow.

That ends Part 1. Next, chapter 7: checkpointers and threads, so a graph remembers and can pause.

:::photo{src="/lesson-images/langgraph/lg-06-notes.webp" alt="Handwritten notes titled Send and Command, one task per item and nodes that steer: Send starts a node once per item, each with its own small input, all in one step, and a reducer collects the results; a Command returns where to go next and what to update, together; 5 complaints, 5 Sends to triage_one, operator.add makes 5 tickets, plan returns a Command, engineer or schedule; node names instead of Send gave KeyError text; no reducer gave InvalidUpdateError; no Literal on plan gave a wrong diagram; urgent brown water was scheduled for tomorrow" ai="true"}
One page of notes for this chapter.
:::
:::

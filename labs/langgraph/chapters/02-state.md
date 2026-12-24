:::step{type=story title="Two nodes, one field"}
Harsh's graph is growing. A new node, `check_location`, raises the severity of complaints near a hospital or a school:
a leak outside a school is more serious than one in an empty lane. And the auditors want a **log**: a line from every
node that touched a complaint, in order.

Both bring a question chapter 1 did not answer. When `classify` sets `severity` to "urgent" and `check_location` later
returns `severity: "high"`, which one wins? And when two nodes each return `log: [...]`, does the second list replace the
first?

By default the last update wins, and here that is wrong both times: an urgent complaint must not become merely high,
and the log must keep every line. A **reducer** says how an update joins the state.

:::mission
Make the log a list that grows with every node, and give severity a reducer of your own that only ever keeps the more
serious value.
:::
:::

:::step{type=concept title="Reducers: how an update joins the state" file="02-state/graph.py" line="19-24"}
Each key of the state can have a reducer. You write it with `Annotated`, from Python's `typing` module.
`Annotated[type, extra]` attaches something extra to a type, and LangGraph reads that extra as the key's reducer. Here
is the state of another desk, the one that collects the readings of a water meter during one day:

```python
class Meter(TypedDict, total=False):
    note: str                                       # no reducer: a new value replaces the old one
    readings: Annotated[list[int], operator.add]    # a reducer: the two lists are joined
```

Two nodes ran on this state. The first returned `{"note": "read at 7", "readings": [410]}`, the second
`{"note": "read at 19", "readings": [455]}`. This was the final state:

```text
{'note': 'read at 19', 'readings': [410, 455]}
```

`note` holds only the last text. `readings` holds both numbers, because its reducer joined the lists.

A reducer is a function with two arguments, the current value and the update. It returns the new value. `operator.add` is
Python's `+` written as a function, and for lists `+` means "join". LangGraph also brings `add_messages`, made for message
lists (`create_agent` uses it): it adds messages, and replaces one that has the same id. And you can write a reducer of
your own: `severity` in this file has one, `higher`.

| Key | Update | No reducer | With the reducer |
|---|---|---|---|
| log | `["check_location: ..."]` | only that line | every line so far, plus this one |
| severity | `"high"` after `"urgent"` | high | urgent |

:::diagram{name="lg-reducer"}
The same two real updates, joined without and with reducers.
:::
:::

:::step{type=task task=log_reducer title="Your turn: a log that grows" file="02-state/graph.py" line="19-24"}
**The goal:** the log keeps a line from every node that touched the complaint.

Both nodes already return a list with one line under `log`. In `Ticket`, give the key `log` a reducer that joins these
lists. `operator` and `Annotated` are already imported at the top of the file.

**It works when** a small leak behind the school ends with two lines in its log:
`['classify: leak', 'check_location: near a hospital or school']`.

The usual slip: brackets after the reducer, `operator.add()`. That calls the function instead of naming it, so Python
stops before the graph is even built. We tried it: `TypeError: add expected 2 arguments, got 0`. The reducer must be the
function itself.

Run it:

```bash run
cd /workspace/02-state && python main.py
```

Every log should now have two lines. One thing is still wrong: brown water near the hospital says `severity high`,
although dirty water is urgent. That is the next task.

Press **Check**.
:::

:::step{type=history title="Reduce, from Lisp to Redux"}
:::before{title="Loops that overwrite"}
Combining many values into one (a total, a list, the latest status) used to be a hand-written loop every time, easy to
get wrong when two parts of a program updated the same value.
:::

"Reduce" (also called fold) is an old idea. In the **1960s** Kenneth Iverson's language **APL** wrote the sum of a list as
`+/`. Lisp and other functional languages have it too, and Python has `functools.reduce`. Google's **MapReduce** paper
(**2004**), which names Lisp as its inspiration, made "map, then reduce" the way to process the web's data on thousands
of machines. In **2015** Dan Abramov's **Redux** made reducers the way web apps manage state: every change
is an action, and a reducer turns (state, action) into the next state. LangGraph's reducers are the same idea, one per
key of the state.

:::solved
**One rule per field, applied everywhere.** Whichever node updates `severity`, and in whatever order, the result follows
the same rule. That matters most in chapter 5, when nodes run at the same time.
:::

:::timeline
- **1960s** Reduce in APL.
- **2004** MapReduce.
- **2015** Redux reducers.
:::
:::

:::step{type=concept title="A reducer of your own" file="02-state/graph.py" line="9-16"}
The board wants one rule for severity: never lower it. No ready-made reducer does that, so you write one. It is a plain
function. First an easier one, for a desk that keeps the longest power cut of the day, in hours:

```python
def longest(current: int, new: int) -> int:
    return max(current, new)

class Outages(TypedDict, total=False):
    hours: Annotated[int, longest]
```

One node reported 9 hours, a later one 4. The state kept 9. LangGraph had called `longest(0, 9)` and then `longest(9, 4)`:
it calls the reducer once for each update, always with the value that is in the state at that moment.

For severity, two things are different.

**Severities are words.** `max` compares words by their letters: `max("normal", "high")` gives `normal`, only because n
comes after h. To compare something else, give `max` a **key**: a function that says what to compare. With a list that is
in the right order, such as `SIZES = ["small", "medium", "large"]`, the call `max("small", "large", key=SIZES.index)`
compares the positions, 0 and 2, and gives `large`. This file has such a list too: `ORDER`.

**The first time there is no current value.** LangGraph then starts from an empty one: 0 for a number, the empty string
for a text. We logged the calls for severity, and the first one was `higher("", "urgent")`. The empty string is not in
`ORDER`, so your function has to deal with it before it compares anything.
:::

:::step{type=task task=severity_reducer title="Your turn: severity only goes up" file="02-state/graph.py" line="12-16"}
**The goal:** a severity that can only go up.

Finish `higher(current, new)`. It returns the more serious of the two, and it works when there is no current value yet:

| current | new | returns |
|---|---|---|
| `""` | `high` | `high` |
| `normal` | `high` | `high` |
| `urgent` | `high` | `urgent` |
| `high` | `high` | `high` |

The usual slip: forgetting the first row. We tried it: the first call asks for the position of `""` in `ORDER`, and the run
stops with `ValueError: '' is not in list`.

Run it again, and look at the complaint near the hospital:

```bash run
python main.py
```

It should say `severity urgent` now. The other two stay as they were.

Press **Check**.
:::

:::step{type=try title="A log of every step, and an urgent complaint that stays urgent"}
```bash run
python main.py
```

```text
> Small leak in the lane behind the school.
  severity high, log ['classify: leak', 'check_location: near a hospital or school']
> Brown water near the district hospital.
  severity urgent, log ['classify: dirty_water', 'check_location: near a hospital or school']
> Meter reading looks wrong.
  severity normal, log ['classify: billing', 'check_location: nothing special']
```

Every log has a line from each node, in order: `operator.add` joined them.

The second complaint shows the custom reducer at work. `classify` set it to **urgent** (dirty water); then
`check_location` saw the hospital and returned **high**. Without a reducer the later update wins, and a complaint about
brown water near a hospital would have dropped from urgent to high (we tried it: `high`). With `higher`, it stays urgent.
Neither node knows about the other; the rule lives in the state.
:::

:::step{type=predict title="Guess first"}
:::question
You remove the reducer from `log` again and run the graph. What does the final log hold?
:::
- [ ] Both lines, because a list always grows when it is updated
- [ ] Only the line from classify, because the first update wins
- [x] Only the line from check_location: the last update won
:::explain
We tried it: the log was `['check_location: near a hospital or school']`. Without a reducer, an update replaces the
value, whatever its type. Every list that should grow needs `operator.add` (or `add_messages`).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does a reducer receive?
:::
- [x] The current value and the update
- [ ] The whole state and the name of the key
- [ ] The update and the name of the node that sent it
:::explain
`(current, update) -> new value`, once per key, every time a node updates that key.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why put the "never lower the severity" rule in a reducer, not in `check_location`?
:::
- [ ] Because a node cannot read the severity that is already in the state
- [x] Because then every node follows it, also the ones written later
- [ ] Because a reducer runs faster than a test inside a node
:::explain
A rule about a field belongs with the field, so a new node cannot forget it. `check_location` could read the severity and
test it, but then every other node that sets severity would need the same test.
:::
:::

:::step{type=deep-dive title="Go deeper: designing state"}
**Messages.** For chat-like state use `Annotated[list, add_messages]`, with `add_messages` from `langgraph.graph.message`:
it appends messages, and replaces a message that has the same id. It can also remove messages, which is how a summary
can stand in for old ones (chapter 8).

**Input and output schemas.** A graph can accept a smaller input (only `text`) and return a smaller output than its
internal state, with `StateGraph(State, input_schema=..., output_schema=...)`, so callers never see working fields. We
tried both in LangGraph 1.3.6: with an output schema that has only `severity`, a run returned `{'severity': 'urgent'}`.

**Keep state small.** The state is saved after every step (Part 2). Store ids and short values, not whole files or
long documents.
:::

:::step{type=recap}
You can now:

- explain how updates join the state, and why the last one wins by default;
- make a list grow with `Annotated[list, operator.add]`;
- write a reducer of your own for a field with a rule;
- put a field's rule in the state, where every node follows it.

Next, chapter 3: branches and loops, so each complaint goes to the right team.

:::photo{src="/lesson-images/langgraph/lg-02-notes.webp" alt="Handwritten notes titled Reducers, how an update joins the state: a reducer is a function of the current value and the update, set per key with Annotated, and without one the last update replaces the old value; classify sends urgent, check_location sends high, higher keeps urgent, the log uses operator.add and keeps both lines; without a log reducer only the last line; without a severity reducer urgent became high; the first call is higher with an empty string and urgent; operator.add with brackets is a TypeError before the graph runs" ai="true"}
One page of notes for this chapter.
:::
:::

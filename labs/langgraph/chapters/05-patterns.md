:::step{type=story title="Two jobs that should not wait for each other"}
Before a crew is sent, Harsh needs two facts about the street: its **zone** (which crew) and its **history** (how many
complaints this year: six on Station Road means the old main may be failing). The two lookups do not depend on each
other, so waiting for one before starting the other wastes time. They should run **in parallel**, and the assignment
should wait for both.

The board also writes public notices for planned shutdowns, and they must be complete: which area, the date, the hours,
why, and "store water the day before". A model writes a draft; a second model call checks it against that list; if
something is missing, the writer tries again with the feedback.

Both are standard **workflow patterns**, and naming them makes graphs easier to design and to talk about.

:::mission
Run two lookups in parallel and join them, then build a writer and a grader in a loop that ends when the notice is good,
or after three drafts.
:::
:::

:::step{type=history title="Five patterns, named in 2024"}
:::before{title="Everything called an agent"}
In 2023 almost any program that called a model more than once was called an "agent", whatever its shape, which made
designs hard to compare.
:::

In **December 2024** Anthropic's essay **"Building effective agents"** separated **workflows** (code decides the path)
from **agents** (a model decides), and named five workflow patterns that kept appearing in real systems. LangGraph's
documentation teaches the same five, each a small graph:

| Pattern | Shape | In Harsh |
|---|---|---|
| Prompt chaining | step after step | triage, then reply (chapter 4) |
| Routing | a branch picks one path | dirty water to the health team (chapter 3) |
| Parallelization | several nodes at once, then a join | zone and history lookups (this chapter) |
| Orchestrator-workers | one node splits work, workers do the parts | one triage per complaint (chapter 6) |
| Evaluator-optimizer | write, grade, rewrite | public notices (this chapter) |

:::solved
**Shapes with names.** "This is an evaluator loop with three rounds" says more than a page of description, and each
shape has known costs and limits.
:::

:::timeline
- **2023** Many "agents" of many shapes.
- **2024** Workflows and agents separated; five patterns named.
:::
:::

:::step{type=concept title="Fan out, then join" file="05-patterns/graph.py" line="37-46"}
Two edges that leave the same place mean that both nodes run in the **same step**. The night desk of the board uses this:
before it writes a note, it reads the water pressure and looks up the crew on duty.

```python
graph.add_edge(START, "read_pressure")
graph.add_edge(START, "find_crew")
graph.add_edge(["read_pressure", "find_crew"], "write_note")   # a list: write_note waits for all of them
```

We ran it and printed the number of the step beside each node:

```text
1 find_crew
1 read_pressure
2 write_note
```

Both lookups ran in step 1. The list in the last edge is a **join**: `write_note` runs once, after both have finished.

Here both branches are one node long, so two separate edges would happen to work too. When one branch has more steps than
the other, separate edges run the last node as soon as the shorter branch is done, and again later; the list always waits
for every node in it. We tried this on Harsh's graph, with one extra step after the history lookup: separate edges ran
`assign` twice, the list once.

The two lookups of this chapter write different keys (`zone`, `past`), so there is no conflict. If parallel nodes update
the **same** key, that key needs a reducer (chapter 2), or LangGraph refuses the update.

:::diagram{name="lg-join"}
The real Station Road run, and what we measured about joins.
:::
:::

:::step{type=task task=parallel_branches title="Your turn: two lookups at once" file="05-patterns/graph.py" line="37-46"}
**The goal:** the zone and the history are looked up at the same time, and `assign` runs once, when both are known.

`build_parallel()` already has its three nodes, `zone_lookup`, `history_lookup` and `assign`, and the edge from `assign` to
`END`. Add the edges that are missing: both lookups start the run together, and `assign` waits for the two of them.

**It works when** Station Road gets the plan `South zone crew and a survey of the old main (repeated complaints)`: the zone
comes from one lookup, the survey from the other.

The usual slip: leaving out one of the two edges at the start. There is no error. We tried it without the edge to
`history_lookup`: that node never ran, `assign` waited for it, and the run ended with a zone but no `plan`.

Watch your graph run:

```bash run
cd /workspace/05-patterns && python - <<'EOF'
from graph import build_parallel

app = build_parallel()
for step in app.stream({"street": "Station Road"}, stream_mode="updates"):
    print(step)
EOF
```

```text
{'history_lookup': {'past': 6}}
{'zone_lookup': {'zone': 'South'}}
{'assign': {'plan': 'South zone crew and a survey of the old main (repeated complaints)'}}
```

The two lookups may change places. `assign` should come last, and only once.

Press **Check**.
:::

:::step{type=concept title="Write, grade, write again" file="05-patterns/graph.py" line="74-90"}
The notice loop has two model nodes and one decision:

1. `write_notice` drafts the notice (with the grader's feedback, from the second draft on) and counts the drafts in
   `drafts`.
2. `grade_notice` asks a model for a `Grade`: is every required item there, and if not, what is missing. The answer goes
   into `good` (true or false) and `feedback`.
3. `next_step` decides whether to write again or to stop.

The loop has two ways out. One is a good notice. The other is a ceiling on the number of drafts, `MAX_DRAFTS`. The ceiling
matters as much as the grade: a grader that is never satisfied would otherwise keep the loop going until the budget runs
out.
:::

:::step{type=task task=evaluator_loop title="Your turn: when to stop" file="05-patterns/graph.py" line="86-90"}
**The goal:** the loop ends as soon as it should, and never later than that.

Finish `next_step(state)`. It runs after every grade and returns where to go:

| `good` | `drafts` | go to |
|---|---|---|
| true | any number | `END` |
| false | fewer than `MAX_DRAFTS` | `write_notice` |
| false | `MAX_DRAFTS` have been written | `END` |

The usual slip: joining the two reasons to stop with `and` instead of `or`. We tried it. A draft that was good at once did
not stop the loop: it went on to the third draft, and paid for two writing calls and two grading calls it did not need.
And a notice that never becomes good does not stop the loop at all.

Run both graphs. The second one calls the model four to six times:

```bash run
cd /workspace/05-patterns && python main.py
```

Look at the lines that begin with `--- grade`. The loop should end as soon as one says `good=True`, and after draft 3 at the latest.

Press **Check**.
:::

:::step{type=try title="A join, a rewrite, and a loop that gives up"}
```bash run
cd /workspace/05-patterns && python main.py
```

One of our runs (your notice will be worded differently):

```text
Station Road: {'street': 'Station Road', 'zone': 'South', 'past': 6, 'plan': 'South zone crew and a survey of the old main (repeated complaints)'}
  steps: [['history_lookup'], ['zone_lookup'], ['assign']]
Tilak Nagar: {'street': 'Tilak Nagar', 'zone': 'East', 'past': 1, 'plan': 'East zone crew'}
  steps: [['history_lookup'], ['zone_lookup'], ['assign']]

--- draft 1:
**Water Shutdown Notice**

Residents of Ujjwal Nagar: Water supply will be shut off on Thursday, 3 December, from 10:00 to 16:00 in Old Market and Tilak Nagar while the valve at the Tilak Nagar tank is replaced.
--- grade: good=False The notice does not tell residents to store water the day before.
--- draft 2:
**Water Shutdown Notice**

Residents of Ujjwal Nagar: Water supply to Old Market and Tilak Nagar will be shut off on Thursday, 3 December, from 10:00 to 16:00 while the valve at the Tilak Nagar tank is replaced. Please store water on Wednesday, 2 December.
--- grade: good=True 
```

The parallel graph: both lookups ran in the first step (the stream reports them one by one, but neither waited for the
other), and `assign` ran once, with both facts. Station Road's six past complaints added a survey of the old main.

The notice loop: the grader rejected draft 1 for exactly the right reason, the writer added the sentence, and draft 2
passed. The pattern works.

Does it always? Run the program again, two or three times. We ran the loop ten times with the same facts. Five notices
passed. The other five ended like this one, after three drafts:

```text
--- draft 3:
**Water Shutdown Notice**

Water supply will be interrupted in Old Market and Tilak Nagar on Thursday, 3 December, from 10:00 to 16:00, while the valve at the Tilak Nagar tank is replaced. Residents are advised to store water in advance.
--- grade: good=False The notice does not say to store water the day before; it only advises storing water in advance.
```

Three times the grader asked for "the day before". Three times the writer wrote "in advance". Then the ceiling ended the
loop. There are two lessons in this.

**The ceiling stops the loop. It does not make the notice good.** The final state still says `good: False`. A program that
publishes `draft` without looking at `good` publishes a notice that was refused. After a loop like this, look at the grade,
and give a refused notice to a person.

**Ask why the writer did not repair it.** Look at `write_notice`. The writer gets the facts and the feedback, but not its
own last draft, so it cannot see what "it only says in advance" is about. And it never sees the list that the grader
checks against. We tried both repairs, ten notices each:

| What the writer is given | Good notices | Model calls for ten notices |
|---|---|---|
| the facts and the feedback (this code) | 5 of 10 | 52 |
| the facts, its own last draft and the feedback | 9 of 10 | 42 |
| the facts, and the grader's list from the start | 10 of 10 | 20 |

The best repair is one sentence, before the loop even starts: tell the writer what a good notice needs. Try it. In
`graph.py`, add the list from `GRADE` to the end of `WRITE` ("A good notice says: which area, ..."), and run the program
again. In our ten runs the first draft passed every time.

A grader is a model too, so its verdict is evidence, not proof. In another run it refused the first draft because "it only says to
store water in advance", and it accepted the second one, which said no more than that. What Python can check (is the name of each
area in the text?), check in Python.
:::

:::step{type=predict title="Guess first"}
:::question
Both parallel lookups return `{"note": ...}` for the same key, which has no reducer. What happens?
:::
- [ ] The update that arrives last wins, as it does in a sequence
- [ ] LangGraph keeps both values and makes a list out of them
- [x] The run stops with an error, because the two updates clash
:::explain
We tried it: `InvalidUpdateError: At key 'note': Can receive only one value per step`. In a sequence the last update
wins; in the same step there is no "last". A reducer says how to combine them.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `add_edge(["a", "b"], "c")` mean?
:::
- [x] c runs once, after both a and b have finished
- [ ] c runs twice, once after a and once more after b
- [ ] c runs as soon as one of the two, a or b, has finished
:::explain
A list of start nodes is a join: the next node waits for every node in the list.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The loop stopped after three drafts, and the state says `good: False`. What should the program do with the notice?
:::
- [ ] Publish it, because the third draft is always the best one
- [x] Keep it back and show it to a person
- [ ] Start the loop again until the grader accepts some draft
:::explain
The ceiling only limits the cost. It says nothing about the text, so the program has to look at `good` before it uses
`draft`. Starting again would take the ceiling away: a loop that fails for a good reason would run for ever.
:::
:::

:::step{type=deep-dive title="Go deeper: patterns in practice"}
**Parallel model calls.** Two nodes in the same step run at the same time: the step takes as long as the slower one,
not the sum. (Measured with two nodes that each wait one second: the step took 1.00 seconds.)

**Python checks first.** In an evaluator loop, put cheap exact checks (required words, length, dates) before the model
grader; only text that passes them costs a grading call.

**Patterns combine.** The finished Harsh in Part 4 begins with a router. Two of its branches are agents, which go round in a loop
of model and tools. A third one stops and waits until the engineer has answered.
:::

:::step{type=recap}
You can now:

- name the five workflow patterns and recognise them in a graph;
- run nodes in parallel and join them with a list edge;
- build an evaluator-optimizer loop with a ceiling;
- look at the grade after the loop, because the ceiling ends the loop without making the text good;
- and give the writer the list the grader checks against, which made ten notices in ten good.

Next, chapter 6: `Send` for one task per item, and `Command` for nodes that choose where to go.

:::photo{src="/lesson-images/langgraph/lg-05-notes.webp" alt="Handwritten notes titled Workflow patterns, parallel branches and a grader loop: nodes that start from the same step run at the same time, a list edge is a join where the next node waits for all of them, and a grader loop writes, grades and writes again with a ceiling; two lookups at once, the join where assign runs once, write a notice, grade it, stop when good or after 3 drafts; two 1-second nodes in one step took 1.00 seconds; separate edges with uneven branches ran assign twice; the grader missed the area in 3 of 4 runs; 28 November 2026 is a Saturday, fixed" ai="true"}
One page of notes for this chapter. Its result about the grader (3 of 4 runs) comes from an earlier version of this chapter,
with another model and another date in the facts.
:::
:::

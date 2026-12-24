:::step{type=story title="The right team, and a street spelt three ways"}
Not every complaint goes to a repair crew. Brown or smelly water goes to the **health team**, who take a water sample
within four hours. A wrong bill goes to the **billing office**. Everything else goes to the **repair crew** of the
street's zone.

And the street is often spelt in a way the board's map does not know: "Gandi Chowk", "stn road", "tilaknagar". Harsh
should try the street as written, then try a corrected spelling, and only then ask the citizen to confirm it. That is a
**loop**, and it needs a limit, or a street nobody can find would be looked up forever.

In a graph, both are **conditional edges**: after a node, a function reads the state and returns the name of the next
node.

:::mission
Route each complaint to its team with a conditional edge, then loop back to try a corrected street spelling, at most
twice, before asking the citizen.
:::
:::

:::step{type=history title="Branches, loops and a famous letter"}
:::before{title="Processes in people's heads"}
Factories and offices once ran on habit: who did what next, and what happened when something went wrong, was known only
to the people doing it.
:::

In **1921** Frank and Lillian Gilbreth presented **process charts** to the American Society of Mechanical Engineers:
steps drawn as symbols joined by arrows, with decisions where the path splits. Flowcharts became how programmers
planned programs too, until code with jumps everywhere became unreadable. In **1968** Edsger Dijkstra's letter **"Go To
Statement Considered Harmful"** argued that programs should use only clear structures: sequence, choice and loop. A
LangGraph graph is a flowchart again, but with the same discipline: each branch is a named function, and each loop has a
condition you can read.

:::solved
**Paths you can see.** Every possible route through Harsh is in the graph's diagram, and each decision is one small
function you can test.
:::

:::timeline
- **1921** The Gilbreths' process charts.
- **1968** "Go To Statement Considered Harmful".
- **2024** Conditional edges in LangGraph.
:::

Lillian Gilbreth, an engineer and psychologist, worked with her husband Frank on the process charts of 1921, and went on to study how people work for decades after his death in 1924.

:::photo{src="/lesson-images/langgraph/lillian-gilbreth.webp" alt="A black and white portrait of Lillian Gilbreth, a woman with short wavy hair, looking to one side" credit="Unknown photographer (uploaded by Richard Arthur Norton)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Lillian_Moller_Gilbreth,_1921.jpg"}
Lillian Moller Gilbreth, 1921.
:::
:::

:::step{type=concept title="Conditional edges" file="03-branches/graph.py" line="49-53"}
A normal edge always leads to the same node. A **conditional edge** asks a function first. That function is called a
**routing function**: it reads the state and returns the name of the next node. Here is one from another desk, where a
clerk opens the day's letters:

```python
def where_to(state: Letter) -> str:
    if state["stamp"] == "urgent":
        return "duty_officer"
    return "letter_tray"

graph.add_conditional_edges("open_letter", where_to, ["duty_officer", "letter_tray"])
```

After `open_letter` runs, LangGraph calls `where_to(state)` and goes to the node it names. We ran it on two letters. Each
took its own branch, and the node at the end of that branch wrote the `where`:

```text
{'stamp': 'urgent', 'where': 'read by the duty officer now'}
{'stamp': 'ordinary', 'where': 'waits in the tray until Monday'}
```

In your file the line with `add_conditional_edges` is already written, at the end of `build_graph()`. It leads from the
node `route` to one of the three teams, and asks `choose_team`. The node `route` itself changes nothing: it is only the
place where the paths split.

The list of possible targets is optional but worth giving: it puts every branch in the graph's diagram, and `compile()`
checks that each target exists. We tried both. A misspelled target stopped the build: `ValueError: At 'route' node,
'choose_team' branch found unknown target 'health_teem'`. And with no list at all, the diagram could not know the
branches and drew a wrong picture: `route --> __end__`, as if `route` were the last step.

You will also see routers without a list, but with a more exact return type: `-> Literal["duty_officer", "letter_tray"]`. `Literal`,
from `typing`, means "one of these exact texts", and LangGraph reads the targets from it. We tried it on `choose_team`: the diagram was
right, and `compile()` refused a misspelled name in the same way.

A routing function only **decides**: it returns a name and changes nothing. Updates belong in nodes.

Edsger Dijkstra, whose 1968 letter asked for programs built only from sequence, choice and loop. A routing function is a choice you can name, read and test on its own.

:::photo{src="/lesson-images/langgraph/dijkstra.webp" alt="Edsger Dijkstra, an older man with grey hair, a beard and glasses, in a checked shirt and an orange sweater vest" credit="Hamilton Richards" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Edsger_Wybe_Dijkstra.jpg"}
Edsger W. Dijkstra in 2002.
:::
:::

:::step{type=task task=route_by_kind title="Your turn: route by kind" file="03-branches/graph.py" line="49-53"}
**The goal:** each complaint goes to the team that can solve it.

Finish `choose_team(state)`. It reads the complaint's `kind` from the state and returns the name of a node:

| kind | the node that handles it |
|---|---|
| `dirty_water` | `health_team` |
| `billing` | `billing_office` |
| anything else: `leak`, `no_water`, `other` | `repair_crew` |

You can write it with `if`, or with a small dictionary and its `.get(key, default)`, which returns the default when the
key is not in the dictionary.

The usual slip: a name that is almost right, such as `"health team"` with a space. We tried it: the run stopped with
`KeyError: 'health team'`. The router must return a node's name exactly.

The whole program shows the teams only after the next task. Until then, call your function on its own:

```bash run
cd /workspace/03-branches && python - <<'EOF'
from graph import choose_team

for kind in ["dirty_water", "billing", "leak"]:
    print(kind, "->", choose_team({"kind": kind}))
EOF
```

You should see three lines, each with the node from the table.

Press **Check**.
:::

:::step{type=concept title="A loop is an edge back, with a limit" file="03-branches/graph.py" line="27-38"}
An edge may lead back to a node that has already run, even to the node it starts from. That is all a loop is. A clerk who
rings a caretaker, three times at most, looks like this:

```python
def after_ring(state: Call) -> str:
    if not state["answered"] and state["rings"] < 3:
        return "ring"          # back to the same node: this is the loop
    return "write_note"
```

The node `ring` counts each attempt in `rings`. When the caretaker answered the second call, the run made 2 rings. When
nobody answered at all, it made 3 and went on to the note.

Harsh needs the same for a street name. The node `find_zone` makes one attempt and counts it in `tries`: the first try uses
the street as written, later tries use the corrected spelling from `SPELLINGS`. After each attempt, the routing function
`after_find_zone` decides:

:::trace{title="The street 'Gandi Chowk'"}
| Step | tries | zone | after_find_zone says |
|---|---|---|---|
| find_zone (as written) | 1 | not found | tries < 2: back to find_zone |
| find_zone (corrected: gandhi chowk) | 2 | North | found: go to route |
:::

The limit, `MAX_TRIES`, is what makes this a loop and not a trap. A street that is not on the map at all ("Shivaji
Path") stops after two tries and goes to `ask_citizen`, where a person takes over.

:::diagram{name="lg-route"}
The four complaints of this chapter's run: how many tries each took, and where each ended.
:::
:::

:::step{type=task task=retry_loop title="Your turn: try again, then ask" file="03-branches/graph.py" line="35-38"}
**The goal:** a street that is found goes on, a misspelt street gets a second try, and a street nobody can find goes to a
person.

Finish `after_find_zone(state)`. It runs after every attempt, and returns one of three names:

| after this attempt | go to |
|---|---|
| `zone` has a value: the street was found, on whichever try | `route` |
| `zone` is empty, and fewer than `MAX_TRIES` attempts were made | `find_zone` |
| `zone` is empty, and all attempts are used up | `ask_citizen` |

`state["tries"]` already counts the attempt that has just ended.

The usual slip: `<=` instead of `<`. We tried it: "Shivaji Path" took 3 tries instead of 2. With a model call inside
the loop, that is one paid call more than you planned, on every lost street.

Run four complaints through the graph:

```bash run
cd /workspace/03-branches && python main.py
```

"Gandi Chowk" should reach the health team after 2 tries. "Shivaji Path" should end at the front desk, also after 2.

Press **Check**.
:::

:::step{type=try title="Four complaints, four paths"}
```bash run
cd /workspace/03-branches && python main.py
```

```text
> Brown water from the tap (Gandi Chowk): dirty_water, tries 2 -> health team, North zone: water sample within 4 hours
> No water since morning (Station Road): no_water, tries 1 -> repair crew, South zone
> Bill is double this month (tilaknagar): billing, tries 2 -> billing office
> Pipe leaking (Shivaji Path): leak, tries 2 -> front desk: please confirm the street name
...
	find_zone -.-> ask_citizen;
	find_zone -.-> route;
	route -.-> billing_office;
	route -.-> health_team;
	route -.-> repair_crew;
	ask_citizen --> __end__;
	billing_office --> __end__;
	health_team --> __end__;
	repair_crew --> __end__;
	find_zone -.-> find_zone;
...
```

(The diagram is shortened at both ends with "...".) Every path ran once:

- "Gandi Chowk" was not found as written, the loop tried "gandhi chowk", and the dirty water went to the health team in
  the North zone.
- "Station Road" was found on the first try: one attempt, no loop.
- "tilaknagar" needed the correction, then went to billing.
- "Shivaji Path" is not on the map: two tries, then the front desk asks the citizen.

In the diagram, dotted arrows (`-.->`) are conditional edges and solid ones (`-->`) always run. The last dotted arrow,
`find_zone -.-> find_zone`, is the loop.
:::

:::step{type=predict title="Guess first"}
:::question
You forget the `tries < MAX_TRIES` test and always return "find_zone" when no zone is found. What happens with
"Shivaji Path"?
:::
- [x] It loops until LangGraph's recursion limit stops the run
- [ ] After a few rounds it goes on to ask_citizen by itself
- [ ] LangGraph notices the repeated state and ends the run quietly
:::explain
We tried it. LangGraph 1.3.6 stopped the run with `GraphRecursionError: Recursion limit of 10007 reached without hitting
a stop condition`, after about 1.8 seconds of plain Python. (The default is 10,007 steps in this version. You can set your
own for a run with `invoke(..., {"recursion_limit": 25})`, which stopped the same loop in 0.01 seconds.) With a model
call in the loop, 10,007 steps would be 10,007 paid calls. A loop needs a way out. The recursion limit is a last-resort
safety net; your condition is the real one.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What should a routing function do?
:::
- [ ] Write the name of the next node into the state
- [x] Read the state and return the next node's name
- [ ] Call the function of the next node and return its update
:::explain
Deciding and changing are kept apart: routers decide, nodes change the state.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why list the possible targets in `add_conditional_edges`?
:::
- [ ] Because without the list the graph does not compile at all
- [ ] Because the router may then return any name, even a wrong one
- [x] So the diagram is right and compile() can check the targets
:::explain
Without the list (or a return type that names the targets), LangGraph cannot know where the function might send a run until it
runs. The graph still compiles, but its picture is wrong, and a misspelled name is found only when a complaint takes that branch.
:::
:::

:::step{type=deep-dive title="Go deeper: branching in practice"}
**Routing by a model.** A router can ask a model ("which team?") instead of using rules, as chapter 4 does for
classification. Keep a rule-based fallback for when the model's answer is not one of the targets.

**Many branches at once.** A routing function can return a list of node names; they then all run, in the same step
(chapter 5's parallel pattern). Their updates must not clash: when we returned `["health_team", "repair_crew"]`,
both wrote `team` in the same step and the run stopped with `InvalidUpdateError: At key 'team': Can receive only one
value per step`. A key that several branches write needs a reducer (chapter 2).

**Testing routers.** A router is a plain function of the state: test it with small dictionaries, without running the
graph, as the hidden checks do.
:::

:::step{type=recap}
You can now:

- branch with `add_conditional_edges` and a routing function;
- build a loop as an edge back to a node, with a limit in the state;
- read conditional and normal edges in a graph's diagram;
- keep routers deciding and nodes updating.

Next, chapter 4: nodes that call a model.

:::photo{src="/lesson-images/langgraph/lg-03-notes.webp" alt="Handwritten notes titled Branches and loops, a router decides and nodes change the state: a conditional edge calls a routing function after a node, which reads the state and returns the name of the next node, and a loop is an edge back with a limit; find_zone tries the street, the router reads zone and tries, found goes to route, the router picks the team, the team node replies; with no limit the run stopped at step 10,007; a wrong name gives KeyError; no target list gives a wrong diagram; two branches writing one key give InvalidUpdateError" ai="true"}
One page of notes for this chapter.
:::
:::

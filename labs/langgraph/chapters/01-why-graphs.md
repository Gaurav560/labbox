:::step{type=story title="A complaint desk that must not get lost"}
The Ujjwal Nagar Water Board gets about two hundred complaints a day: brown water from the tap, no water since
morning, a pipe burst outside the school, a bill three times too high. Each one goes through the same journey:
understand it, decide how serious it is, find the street's zone, send it to the right team, get approval for big
repairs, tell the citizen, check later that it was fixed.

In this course you build **Harsh**, the board's complaint-to-repair desk. Harsh is not one clever prompt: it is a
**workflow** with steps, decisions, loops, pauses for a person's approval, and memory that survives a restart. Some
steps call a model; many are plain Python. **LangGraph** is the library for exactly that: you draw the workflow as a
**graph**, and LangGraph runs it, step by step, with its state saved along the way.

You already know agents from the LangChain course; here you build what is underneath them.

Most towns in India keep their water in tanks like this one, raised on columns so the water reaches every tap by gravity. Every leak, dry tap and brown glass of water in such a town ends up as a complaint at a desk like Harsh.

:::photo{src="/lesson-images/langgraph/watertank.webp" alt="A round concrete water tank on tall columns, with a spiral staircase winding up one side, against a cloudy sky" credit="Vraj Acharya, WELL Labs" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Overhead_water_tank_rural_Raichur_Karnataka_India_water_tower.jpg"}
An overhead water tank in a village in Raichur district, Karnataka.
:::
:::mission
Build Harsh's first graph: a complaint goes in, is classified, and gets a first reply. Then watch it run, step by step.
:::
:::

:::step{type=concept title="Three words: state, nodes, edges" file="01-why-graphs/graph.py" line="9-21"}
A LangGraph graph has three parts:

| Part | Here | What it is |
|---|---|---|
| **State** | `Ticket`: text, kind, reply | a dictionary that travels through the graph |
| **Nodes** | `classify`, `write_reply` | plain Python functions: they read the state and return an **update** (only the keys they change) |
| **Edges** | START -> classify -> write_reply -> END | which node runs next |

```python
def classify(state: Ticket) -> dict:
    return {"kind": kind_of(state["text"])}     # an update: LangGraph merges it into the state
```

`kind_of` lives in `rules.py`, next to this file. It looks for words such as `brown` or `burst` in the complaint and
returns the kind, for example `dirty_water` or `leak`. It is plain Python. In chapter 4 a model takes over that job.

`Ticket` is a `TypedDict`: an ordinary Python dictionary whose keys and value types are written down, so editors and
LangGraph know its shape. `total=False` means a key may be missing at first (`kind` and `reply` arrive later).

A node never changes the state directly; it returns what should change. That one rule is what lets LangGraph save the
state after every step, show you each step, pause, and resume: the rest of this course depends on it.

Nodes and edges are older than computers. In a paper dated 1736, Leonhard Euler solved a puzzle about a city's bridges by looking only at which pieces of land each bridge joins. Drawn as dots and lines, as people did later, that is a graph. Graph theory counts his paper as its beginning.

:::photo{src="/lesson-images/langgraph/euler.webp" alt="A painted portrait of Leonhard Euler in a dark coat and a cloth cap, looking slightly to one side" credit="Jakob Emanuel Handmann" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Leonhard_Euler_-_Jakob_Emanuel_Handmann_(Kunstmuseum_Basel).jpg"}
Leonhard Euler, painted by Jakob Emanuel Handmann in 1753.
:::
:::

:::step{type=history title="From state machines to Pregel"}
:::before{title="Logic hidden in nested ifs"}
A process with many steps and decisions, written as nested `if`s and loops, works until someone has to change it: no
picture shows what happens when, and no step can be paused or replayed.
:::

Engineers have drawn processes as states and transitions for a long time: George Mealy (**1955**) and Edward Moore
(**1956**) described **finite state machines**, still used in everything from vending machines to network protocols. In
**2010** Google published **Pregel**, a system that ran computations on huge graphs in rounds called **super-steps**:
every active node runs, sends messages, and waits for the next round. LangGraph, released by LangChain in **January
2024**, takes its execution model from Pregel (its runtime is even called `pregel`), and LangGraph **1.0** arrived in
**October 2025**.

:::solved
**A workflow you can see, run, pause and replay.** The graph is the picture, and the picture is the program.
:::

:::timeline
- **1955 to 1956** Mealy and Moore: finite state machines.
- **2010** Pregel at Google.
- **2024** LangGraph.
- **2025** LangGraph 1.0.
:::

The city of Euler's puzzle was Konigsberg, built on both banks of the river Pregel and on two islands joined by seven bridges. Google named its graph system after that river, and LangGraph's runtime carries the name on.

:::photo{src="/lesson-images/langgraph/konigsberg.webp" alt="An old engraved bird's-eye map of Konigsberg, with the river winding through the city around two islands and bridges crossing it" credit="Merian-Erben" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Image-Koenigsberg,_Map_by_Merian-Erben_1652.jpg"}
Konigsberg and the river Pregel, engraved by the Merian heirs, 1652.
:::
:::

:::step{type=example title="Worked example: a one-node graph"}
The smallest useful graph. It belongs to another desk of the board, the one that reads water meters: it divides the
litres of one day by the number of people in the house. Only read it:

```python
class Reading(TypedDict, total=False):
    litres: int
    people: int
    per_person: int

def divide(state: Reading) -> dict:
    return {"per_person": state["litres"] // state["people"]}

graph = StateGraph(Reading)         # a builder, made with the state's shape
graph.add_node("divide", divide)    # a name, and the function that runs
graph.add_edge(START, "divide")     # where a run begins
graph.add_edge("divide", END)       # where it ends
app = graph.compile()               # checks the graph and returns one that can run

app.invoke({"litres": 900, "people": 2})
```

`invoke` runs the graph once and returns the final state. We ran it, and got:

```text
{'litres': 900, 'people': 2, 'per_person': 450}
```

`START` and `END` are two names that LangGraph gives you: the place where a run begins and the place where it stops. An
edge can also join two nodes. If this graph had a second node called `compare`, the edge from `divide` to it would be
`graph.add_edge("divide", "compare")`.

`StateGraph(...)` is only the builder. It cannot run: `graph.invoke(...)` stops with `AttributeError: 'StateGraph' object
has no attribute 'invoke'`. `compile()` checks the graph and returns something you can `invoke` and `stream`, like a
LangChain model or agent. It finds some mistakes for you. We tried an edge to a misspelled node, `add_edge(START, "clasify")`,
and `compile()` stopped with this error:

```text
ValueError: Found edge ending at unknown node `clasify`
```
:::

:::step{type=task task=first_graph title="Your turn: Harsh's first graph" file="01-why-graphs/graph.py" line="24-28"}
**The goal:** a complaint goes into the graph, and comes out with a kind and a first reply.

Finish `build_graph()`. The graph needs:

- two nodes named `classify` and `write_reply`. Each runs the function of the same name, higher up in this file;
- one path through them: the run begins at `classify`, goes on to `write_reply`, and ends there;
- and the function must return a graph that can run, not the builder.

**It works when** `build_graph().invoke({"text": "Brown water from the tap"})` returns a state with the kind
`dirty_water` and a reply that promises 4 hours.

The usual slip: forgetting the edge in the middle, from `classify` to `write_reply`. There is no error. We tried it: the
graph compiled, ran, and stopped after `classify`, so the final state had a `kind` but no `reply`.

`main.py` sends three complaints through your graph. Run it:

```bash run
cd /workspace/01-why-graphs && python main.py
```

You should see three complaints, each with its kind and its reply. The line `steps: []` further down is still empty:
that is the next task.

Press **Check**.
:::

:::step{type=concept title="Watching a graph run" file="01-why-graphs/graph.py" line="31-35"}
`invoke` returns the final state. `stream` returns the run **step by step**. With `stream_mode="updates"`, each item is
a dictionary from the node that just ran to the update it returned:

```python
for update in app.stream({"text": "Pipe burst near the school"}, stream_mode="updates"):
    print(update)
```

This printed one line for each node, as soon as that node had finished:

```text
{'classify': {'kind': 'leak'}}
{'write_reply': {'reply': 'Complaint received (leak). We will respond within 24 hours.'}}
```

You will use streams to show progress, to debug a graph, and (later) to see exactly where a run paused.
:::diagram{name="lg-run"}
The real run on "Pipe burst near the school": each update, and the state after it.
:::
:::

:::step{type=task task=trace_steps title="Your turn: the steps of a run" file="01-why-graphs/graph.py" line="31-35"}
**The goal:** `steps(text)` returns the names of the nodes that ran for this complaint, in the order they ran.

Read the names from the run itself: stream the graph that `build_graph()` returns, and keep the key of every update. Do
not write the two names into the function. Check also runs `steps` on a graph whose nodes have other names.

**It works when** `steps("Pipe burst near the school")` returns `['classify', 'write_reply']`.

The usual slip: `stream_mode="values"`. Then each item is the whole state, not an update, and its keys are the
state's keys. We tried it. The keys of the three items were `['text']`, `['text', 'kind']` and `['text', 'kind', 'reply']`:
no node names at all.

Run `main.py` again. The line `steps:` now shows your list:

```bash run
cd /workspace/01-why-graphs && python main.py
```

Press **Check**.
:::

:::step{type=try title="Three complaints, and the graph's own picture"}
Read what your program prints from top to bottom:

```bash run
cd /workspace/01-why-graphs && python main.py
```

```text
> The water from our tap is brown and smells bad.
  {'text': 'The water from our tap is brown and smells bad.', 'kind': 'dirty_water', 'reply': 'Complaint received (dirty water). We will respond within 4 hours.'}
> There is no water in Gandhi Chowk since morning.
  {'text': 'There is no water in Gandhi Chowk since morning.', 'kind': 'no_water', 'reply': 'Complaint received (no water). We will respond within 24 hours.'}
> My bill shows 900 litres a day, we are two people.
  {'text': 'My bill shows 900 litres a day, we are two people.', 'kind': 'billing', 'reply': 'Complaint received (billing). We will respond within 72 hours.'}

steps: ['classify', 'write_reply']

---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	classify(classify)
	write_reply(write_reply)
	__end__([<p>__end__</p>]):::last
	__start__ --> classify;
	classify --> write_reply;
	write_reply --> __end__;
...
```

(The last lines, left out here, only set the colours of the picture.) Each final state holds everything the run learned: the text it started
with, the kind `classify` added, the reply `write_reply` added. The promised hours come from the board's rules in
`rules.py`: 4 for dirty water, which can make people ill; 72 for a bill.

The last part is the graph describing itself: `get_graph().draw_mermaid()` prints a Mermaid diagram, the same format
GitHub and many documentation tools draw. As the graphs in this course grow, this picture is how you check that the
graph you built is the graph you meant.
:::

:::step{type=predict title="Guess first"}
:::question
`classify` returns `{"kind": "leak"}`. What happens to `text`, which it did not return?
:::
- [ ] It is deleted, because the update replaces the whole state
- [x] It stays: an update changes only the keys it contains
- [ ] It becomes None until a later node sets it again
:::explain
Nodes return updates, and LangGraph merges them into the state. Chapter 2 shows how to control that merge.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `compile()` do?
:::
- [ ] Turns the Python functions into faster machine code
- [ ] Runs the graph once with an empty state, as a test
- [x] Checks the graph and returns one that can run
:::explain
A graph is only a description until it is compiled. The compiled graph has `invoke` and `stream`. Compiling also catches
some mistakes, such as an edge to a node that does not exist.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why do nodes return updates instead of changing the state themselves?
:::
- [x] So LangGraph can merge, save and show every step
- [ ] Because returning a small dictionary is faster than changing one
- [ ] Because a Python function cannot change a dictionary it was given
:::explain
Python would let a function change the dictionary. The rule is LangGraph's: with one clean update for each step, it always
knows which step changed what. Pausing, replaying, time travel and human approval all rest on that.
:::
:::

:::step{type=deep-dive title="Go deeper: graphs and agents"}
**create_agent is a graph.** LangChain's `create_agent` builds a LangGraph graph with two nodes, `model` and `tools`, and a
loop between them. (We listed the nodes of one that has a tool: `['__start__', 'model', 'tools', '__end__']`.) In Part 3 you build that graph yourself.

**Workflows and agents.** In a **workflow** the graph's edges decide what happens next; in an **agent** a model
decides. LangGraph does both, and most real systems mix them: fixed steps where the rules are known, a model where they
are not.

**When not to use a graph.** Two steps in a fixed order need no graph: a function calling a function is clearer. Graphs
pay off with branches, loops, pauses, parallel work, or state that must survive a restart.
:::

:::step{type=recap}
You can now:

- describe a graph as state, nodes and edges;
- build and compile a `StateGraph`, and run it with `invoke`;
- watch a run step by step with `stream(stream_mode="updates")`;
- print a graph's own diagram with `draw_mermaid()`.

Next, chapter 2: state that grows. Reducers decide how each update joins the state.

:::photo{src="/lesson-images/langgraph/lg-01-notes.webp" alt="Handwritten notes titled Graphs, state, nodes and edges: a graph is a state that travels through nodes, and each node is a Python function that reads the state and returns only the keys it changes; START, classify adds kind, write_reply adds reply, END, final state text, kind, reply; an edge to a misspelled node stops compile; a missing middle edge gives no error and no reply; stream_mode updates gives the node names; draw_mermaid prints the graph picture" ai="true"}
One page of notes for this chapter.
:::
:::

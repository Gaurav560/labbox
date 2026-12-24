:::step{type=story title="Every office has its own way"}
The water board is not one desk. The **billing office** checks meter readings: a bill that is more than three times the
average is held until an inspector has looked at the meter. The **repair office** books crews and orders parts, and it has
words of its own: it speaks of **jobs**, not tickets. Each office has built a graph for its own process, and changes it
without asking the front desk.

Harsh's desk graph should **use** those processes, not copy them. LangGraph lets a compiled graph be used inside
another graph, as a node: a **subgraph**. There are two ways to connect one, depending on whether the two graphs speak
the same language.

:::mission
Add the billing office's graph as a node that shares the desk's keys, then call the repair office's graph from a node
that translates a ticket into a job and the job's log back into the ticket.
:::
:::

:::step{type=history title="Subroutines and modules"}
:::before{title="One long program"}
Early programs were written top to bottom. The same steps were copied wherever they were needed, and a fix had to be
made in every copy.
:::

In **1951**, on Cambridge's EDSAC, David Wheeler wrote **subroutines** that any program could jump into and return from
(the "Wheeler jump"); with Maurice Wilkes and Stanley Gill he published the first book of them the same year. In
**1972** David Parnas's paper **"On the Criteria To Be Used in Decomposing Systems into Modules"** argued that each
module should hide its own decisions behind a small interface, so it can change without breaking the rest. A subgraph is
both: a process you call by name, and an office that keeps its details to itself.

:::solved
**Graphs built from graphs.** Each office owns its graph; the desk composes them, and a change inside one office stays
inside it.
:::

:::timeline
- **1951** Subroutines on EDSAC.
- **1972** Parnas: modules that hide their decisions.
- **2024** LangGraph subgraphs.
:::

EDSAC at the University of Cambridge, where the first library of subroutines was written: racks of valves, and programs that could call each other's parts.

:::photo{src="/lesson-images/langgraph/edsac.webp" alt="Two men standing among tall racks of vacuum tubes and wiring in a plain room, a black and white photo" credit="Computer Laboratory, University of Cambridge" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:EDSAC_(12).jpg"}
EDSAC, Cambridge, around 1949.
:::
:::

:::step{type=concept title="Shared keys: the graph is the node" file="16-subgraphs/desk.py" line="36-47"}
A compiled graph can be a node of another graph. The outer graph is called the **parent**, the inner one the **subgraph**.
Here the board's laboratory has a finished graph with two steps, and the night desk uses it:

```python
class Test(TypedDict, total=False):      # the laboratory's state
    street: str
    chlorine: float
    result: str

class Night(TypedDict, total=False):     # the night desk's state
    street: str
    result: str
    note: str

graph = StateGraph(Night)
graph.add_node("test_water", laboratory)     # laboratory is a compiled graph: it is the node
graph.add_node("write_note", write_note)
```

```python
for update in app.stream({"street": "Canal Road"}, stream_mode="updates"):
    print(update)
```

```text
{'test_water': {'street': 'Canal Road', 'result': 'chlorine too low'}}
{'write_note': {'note': 'Canal Road: chlorine too low'}}
```

LangGraph compares the **names of the keys**. `street` is in both states, so the laboratory gets it. `result` is in both, so
it comes back. `chlorine` is only in the laboratory's state. It stays there, and the desk never sees it.

In your file, the billing office's graph has the state `Bill` with `phone`, `readings` and `verdict`. The desk's `Ticket` also
has `phone` and `verdict`.
:::

:::step{type=task task=add_subgraph title="Your turn: a graph as a node" file="16-subgraphs/desk.py" line="39-41"}
**The goal:** a ticket about a bill is checked by the billing office's own graph.

In `build_graph`, the node `billing` is still an empty function, which returns nothing. Put the billing office's graph in its
place. `build_billing`, imported at the top of the file, builds that graph and returns it, compiled.

**It works when** the ticket about the bill of Rs 2,400 comes back with a `verdict` that begins with `held:`.

The usual slip: `build_billing` without the brackets. LangGraph then takes the **builder function** for the node, and calls
it with the state. We tried it: `TypeError: build_billing() takes 0 positional arguments but 1 was given`.

```bash run
cd /workspace/16-subgraphs && python main.py
```

The first two tickets should now have lines that begin with `billing /`, and a verdict. The third one is for the repair office.
Its node still does nothing: that is the next task.

Press **Check**.
:::

:::step{type=concept title="Different words: translate in and out" file="16-subgraphs/desk.py" line="30-33"}
Two graphs do not always share their keys. The weather office answers for a `place`, in `mm` of rain. The night desk says
`street` and `rain`. Then the node is an ordinary function that calls the other graph and translates both ways:

```python
def ask_weather(state: Night) -> dict:
    answer = WEATHER.invoke({"place": state["street"]})    # street goes in as place
    return {"rain": answer["mm"]}                          # mm comes back as rain
```

For Canal Road, `WEATHER.invoke` returned `{'place': 'Canal Road', 'mm': 38}`, the whole state of the weather graph. The
function took one value out of it, so the state of the desk was:

```text
{'street': 'Canal Road', 'rain': 38}
```

The other office can rename anything inside its graph. Only this function has to know both languages.

| | Shared keys | Different keys |
|---|---|---|
| Add as | the compiled graph itself | a function that calls `invoke` on it |
| What goes in | the keys with the same names | what the function passes |
| What comes back | the keys with the same names | what the function returns |

The repair office's graph has the state `Job`, with the keys `job` and `log`. The desk has `ticket` and `repair_log`.

:::diagram{name="lg-subgraph"}
Two tickets of this chapter: billing shares its keys, repairs is translated both ways.
:::
:::

:::step{type=task task=map_state title="Your turn: translate in and out" file="16-subgraphs/desk.py" line="30-33"}
**The goal:** a ticket about a leak or about missing water starts the repair office's job, and the job's log lands in the
ticket.

Finish `repairs(state)`. `REPAIRS`, at the top of the file, is the repair office's compiled graph.

| The desk says | The repair office says |
|---|---|
| `ticket`, for example `"T-4492"` | `job`: this goes in |
| `repair_log` | `log`, a list of lines: this comes back |

**It works when** the burst pipe, T-4492, ends with two lines in its `repair_log`: the crew and the parts.

The usual slips, both tried:

- returning what `REPAIRS.invoke` gives you, as it is. Its keys are `job` and `log`. The desk knows neither, so LangGraph
  leaves them out without an error, and the ticket has no `repair_log`;
- adding the graph directly, as with billing: `add_node("repairs", build_repairs())`. The repair graph then looks for its own
  key: `KeyError: 'job'`.

```bash run
cd /workspace/16-subgraphs && python main.py
```

The third ticket should now have lines that begin with `repairs /`, and a `repair_log`.

Press **Check**.
:::

:::step{type=try title="Three tickets, two offices, every inner step"}
```bash run
cd /workspace/16-subgraphs && python main.py
```

```text
> T-4490: My bill is Rs 2,400, usually Rs 600.
  {'triage': {'kind': 'billing'}}
  billing / {'load_readings': {'readings': [610, 590, 640, 600, 620, 605, 2410]}}
  billing / {'check_jump': {'verdict': 'held: 2410 litres a day against an average of 611; a meter inspector will visit'}}
  {'billing': {'phone': '98220', 'verdict': 'held: 2410 litres a day against an average of 611; a meter inspector will visit'}}

> T-4491: The meter bill looks high this month.
  {'triage': {'kind': 'billing'}}
  billing / {'load_readings': {'readings': [380, 410, 395, 400, 420, 390, 405]}}
  billing / {'check_jump': {'verdict': 'correct: 405 litres a day, close to the average of 399'}}
  {'billing': {'phone': '70300', 'verdict': 'correct: 405 litres a day, close to the average of 399'}}

> T-4492: Pipe burst outside the school gate.
  {'triage': {'kind': 'leak'}}
  repairs / {'book_crew': {'log': ['T-4492: crew booked']}}
  repairs / {'order_parts': {'log': ['T-4492: parts ordered']}}
  {'repairs': {'repair_log': ['T-4492: crew booked', 'T-4492: parts ordered']}}
```

`main.py` streams with one more argument, `subgraphs=True`. It shows every step at every level. The lines with `billing /`
come from inside the billing graph. The line after them is the result, as the desk sees it: `phone` and `verdict`, the shared
keys. `readings` stayed inside.

The first bill was held. 2,410 litres a day is 3.9 times the average of 611, and the rule's limit is three times. The second
bill was fine.

The third ticket went to repairs. `repairs` is a plain function that calls `REPAIRS.invoke`, and still its inner steps appear
under `repairs /`. LangGraph notices when a graph is called inside a node, and links it to the run.
:::

:::step{type=predict title="Guess first"}
:::question
The billing office renames `verdict` to `decision` in its own graph. What happens to the desk?
:::
- [ ] LangGraph sees the new name and copies the value into the desk's `verdict`
- [x] The desk gets no `verdict`, and no error tells it so
- [ ] The desk graph stops with an error, because its key `verdict` was never written
:::explain
We tried it with a billing graph that writes `decision`. The desk's final state had no `verdict`, and there was no error.
Shared keys are matched by name, and nothing else. If an office may change its names, call its graph from a function that
translates.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When can a compiled graph be added directly with `add_node`?
:::
- [ ] Always, because LangGraph translates the names of the keys by itself
- [ ] Only when neither of the two graphs was compiled with a checkpointer
- [x] When it reads and writes keys that the parent has too
:::explain
Otherwise, call it from a function that turns the parent's state into its input, and its output into an update for the parent.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did `readings` not appear in the desk's state?
:::
- [x] The desk's state has no key of that name
- [ ] LangGraph deletes the lists of a subgraph when it ends
- [ ] A subgraph can hand back texts and numbers, but no lists
:::explain
It stays inside the billing graph. That is the module of 1972: an office keeps its details to itself.
:::
:::

:::step{type=deep-dive title="Go deeper: subgraphs in practice"}
**Persistence.** Compile only the parent with a checkpointer, its subgraphs then use the same one. An `interrupt` inside a
subgraph pauses the whole run. We tried it with a subgraph of two steps that pauses in its second: after the answer, only the
second step ran again, not the first.

**Teams.** Different teams can own different subgraphs, test them on their own (chapter 20), and release them
separately, as long as the shared keys or the translating function stay the same.

**Agents as subgraphs.** An agent from `create_agent` is a compiled graph too; chapter 17 uses two of them as
specialists.
:::

:::step{type=recap}
You can now:

- use a compiled graph as a node when it shares keys with the parent;
- call a graph with other keys from a node that translates in and out;
- stream every inner step with `subgraphs=True`;
- choose between the two by how closely the graphs should be tied.

Next, chapter 17: several agents, and a supervisor that hands work between them.

:::photo{src="/lesson-images/langgraph/lg-16-notes.webp" alt="Handwritten notes titled Subgraphs, graphs built from graphs: a compiled graph can be a node, added directly if it shares keys with the parent, or called from a function that translates in and out if it speaks other words; desk ticket T-4492, the repairs function, the ticket becomes a job, the repair graph runs, the log becomes repair_log; build_billing without brackets gave TypeError; repairs added directly gave KeyError job; a renamed key left verdict silently None; readings stayed inside the billing graph" ai="true"}
One page of notes for this chapter.
:::
:::

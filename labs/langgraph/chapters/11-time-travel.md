:::step{type=story title="The rust that went to the wrong team"}
"The tap water tastes of rust since the storm." Harsh's keyword rules (chapter 1) look for dirty, smell, brown, muddy,
worms. Rust is not on the list, so the complaint was triaged as **other**, severity **normal**, and sent to the repair
crew with a promise of **72 hours**. Rusty water after a storm can mean a broken main letting dirt in: it is a health
complaint, and the promise should have been 4 hours.

The auditor asks two questions the next day. **What exactly happened**, step by step? And can it be **fixed from the
step that went wrong**, without asking the citizen to complain again?

Both answers are already saved. A checkpointer keeps not only the latest state of a thread, but a checkpoint after
**every** step. You can read them all, go back to any one, change what a node decided, and run the graph on from there.
LangGraph calls this **time travel**.

:::mission
Find the checkpoint between triage and routing in a thread's history, then correct triage's answer there and run the
rest of the graph again.
:::
:::

:::step{type=history title="Recorders and histories"}
:::before{title="Only the wreckage"}
In the early 1950s, when an airliner crashed, investigators had only the wreckage and witnesses. What the crew saw and
did in the last minutes was lost.
:::

After the de Havilland Comet crashes of **1953 and 1954**, the Australian scientist **David Warren** proposed a device that
records the voices in the cockpit and the instruments. A first working prototype was finished in **1958**: the **flight
recorder**, now required in every airliner. Software took the same path: **Git** (**2005**) keeps every version of every
file, and **event sourcing** stores every change to an application's data, so its state at any past moment can be rebuilt.
A LangGraph thread's checkpoints are a flight recorder for one run: every step, in order, with the full state at that
moment.

:::solved
**Answers instead of guesses.** What did triage decide, and when? Read the checkpoint. Was it wrong? Change it there and
run on.
:::

:::timeline
- **1953 to 1954** The Comet crashes.
- **1958** Warren's flight recorder prototype.
- **2005** Git: every version kept.
- **2024** LangGraph: a checkpoint after every step.
:::

A modern flight data recorder, painted orange so it can be found in wreckage. The French label reads "flight recorder, do not open". Investigators read it back step by step, the way you read a thread's history.

:::photo{src="/lesson-images/langgraph/fdr.webp" alt="A bright orange box with a cylinder on its side labelled in French: flight recorder, do not open" credit="NTSB" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Fdr_sidefront.jpg"}
A flight data recorder, photographed by the US National Transportation Safety Board.
:::
:::

:::step{type=concept title="A thread's history" file="11-time-travel/ticket.py" line="44-48"}
`app.get_state_history(config)` gives you every checkpoint of a thread, the **newest first**. Here is a small graph of the
meter desk: `read_photo` reads the number in a photo of the meter, and `make_bill` turns litres into rupees. The photo of
house 12 shows 9100, but `read_photo` read 91000:

```python
config = {"configurable": {"thread_id": "house-12"}}
app.invoke({"house": 12}, config)
for snapshot in app.get_state_history(config):
    print(snapshot.metadata["step"], snapshot.next, snapshot.values)
```

```text
2 () {'house': 12, 'litres': 91000, 'rupees': 910}
1 ('make_bill',) {'house': 12, 'litres': 91000}
0 ('read_photo',) {'house': 12}
-1 ('__start__',) {}
```

Read it from the bottom up: the input arrives, `read_photo` is about to run, `make_bill` is about to run, the end. Each
checkpoint is a `StateSnapshot`. These are the fields you need:

| Field | In the second line | Meaning |
|---|---|---|
| `values` | `{'house': 12, 'litres': 91000}` | the state at that moment |
| `next` | `('make_bill',)` | the nodes that were about to run, as a tuple: `()` at the end |
| `config` | a dictionary with the thread id and a `checkpoint_id` | the address of exactly this checkpoint |
| `metadata` | `{'step': 1, 'source': 'loop'}` and more | the number of the step, and what made the checkpoint: `input`, `loop` (a node ran) or `update` |

So the wrong number was already there before `make_bill` ran. The bill was calculated correctly from a wrong reading.
:::

:::step{type=task task=find_checkpoint title="Your turn: find the moment" file="11-time-travel/ticket.py" line="44-48"}
**The goal:** find the moment just before a given node ran, in the history of one thread.

Finish `snapshot_before(app, thread, node)`. `thread` is the id of the thread, `node` is a name such as `"route"`.

| The history | What it returns |
|---|---|
| has checkpoints at which `node` was about to run | the newest of them, as a snapshot |
| has none | `None` |

A thread can hold more than one run, for example two complaints from the same phone. That is why "the newest" matters.

The usual slip: comparing the tuple `('route',)` with the text `"route"`. They are never equal. We tried it: no
checkpoint was found, and the function returned `None`.

See what your function finds in the thread of the rust complaint:

```bash run
cd /workspace/11-time-travel && python - <<'EOF'
from ticket import build_graph, snapshot_before

app = build_graph()
app.invoke({"text": "The tap water tastes of rust since the storm."}, {"configurable": {"thread_id": "C-311"}})
found = snapshot_before(app, "C-311", "route")
print(found.next, found.values)
EOF
```

```text
('route',) {'text': 'The tap water tastes of rust since the storm.', 'kind': 'other', 'severity': 'normal'}
```

This is the auditor's first answer. Triage had already decided `other` and `normal` when `route` started.

Press **Check**.
:::

:::step{type=concept title="Change the past, run on" file="11-time-travel/ticket.py" line="51-56"}
Back to house 12 and its bill of 910 rupees. `before_bill` is the checkpoint from the second line of its history. Two calls
repair the bill:

```python
fixed = app.update_state(before_bill.config, {"litres": 9100}, as_node="read_photo")
print(app.invoke(None, fixed))
```

```text
{'house': 12, 'litres': 9100, 'rupees': 91}
```

1. **`update_state`** writes values into the state **at that checkpoint**, as if a node had returned them. `as_node` names
   the node it pretends to be. The result is saved as a **new** checkpoint, and `update_state` returns the config of that new
   checkpoint: `fixed`.
2. **`invoke(None, fixed)`** carries on from there, as in chapter 9. The update counts as the answer of `read_photo`, so
   the edges of the graph say what comes next: `make_bill`.

Nothing is overwritten. This is the history now:

```text
3 loop () {'house': 12, 'litres': 9100, 'rupees': 91}
2 update ('make_bill',) {'house': 12, 'litres': 9100}
2 loop () {'house': 12, 'litres': 91000, 'rupees': 910}
1 loop ('make_bill',) {'house': 12, 'litres': 91000}
0 loop ('read_photo',) {'house': 12}
-1 input ('__start__',) {}
```

The old run is still there. The corrected run is a second **branch** that starts from step 1, like a branch in Git. The
thread's current state is the newest checkpoint, the corrected one.

(You can leave `as_node` out here. LangGraph then takes the node that wrote last before that checkpoint, which is also
`read_photo`. Writing it down says what you mean.)

:::diagram{name="lg-fork"}
The real history of thread C-311: the first run, and the branch that the correction made.
:::
:::

:::step{type=task task=correct_and_rerun title="Your turn: correct a step and run on" file="11-time-travel/ticket.py" line="51-56"}
**The goal:** put the right answer in the place of triage's answer, and let the rest of the graph run again from that
moment.

Finish `correct(app, thread, fields)`. Its first line already finds the checkpoint just before `route`. `fields` holds what
triage should have said, for example `{"kind": "dirty_water", "severity": "urgent"}`.

- Write the fields into that checkpoint, as if they came from the node `triage`.
- Run the graph on from the corrected checkpoint, and return the state.

**It works when** the complaint about rust goes to the health team with 4 hours, and the history shows the correction as a
new branch from the checkpoint before `route`.

The usual slip: running on from the old checkpoint instead of the corrected one. We tried it: "repair crew ... 72 hours"
again. The same happens when you give the fields to `invoke`: that is a new input, so triage runs again and puts "other"
back.

```bash run
cd /workspace/11-time-travel && python main.py
```

Look for the line `corrected: dirty_water, urgent`. It should name the health team and 4 hours.

Press **Check**.
:::

:::step{type=try title="A wrong answer, its history, and a branch"}
Run the program again and read its output slowly. It is the auditor's report:

```bash run
cd /workspace/11-time-travel && python main.py
```

```text
first run: other, normal -> Your complaint is with the repair crew. We will respond within 72 hours.

history (newest first):
  step  3  loop   next=()             kind=other
  step  2  loop   next=('reply',)     kind=other
  step  1  loop   next=('route',)     kind=other
  step  0  loop   next=('triage',)    kind=-
  step -1  input  next=('__start__',) kind=-

corrected: dirty_water, urgent -> Your complaint is with the health team. We will respond within 4 hours.

history after the correction (newest first):
  step  4  loop   next=()             kind=dirty_water
  step  3  loop   next=('reply',)     kind=dirty_water
  step  2  update next=('route',)     kind=dirty_water
  step  3  loop   next=()             kind=other
  step  2  loop   next=('reply',)     kind=other
  step  1  loop   next=('route',)     kind=other
  step  0  loop   next=('triage',)    kind=-
  step -1  input  next=('__start__',) kind=-
```

Read the first history from the bottom up: the input arrived (step -1), triage was about to run (0), triage had
decided "other" and route was next (1), then reply (2), then the end (3). The line of step 1 answers the auditor's first
question: the mistake was triage's, not route's.

After the correction there are eight checkpoints. The `update` at step 2 is your correction, made from the step 1
checkpoint. Route and reply then ran again on it (steps 3 and 4). The old steps 2 and 3, with "other", are still there.
Nothing was deleted, so the auditor can see what happened and how it was put right. The citizen gets the health team and 4
hours.

This repairs one complaint. The next person who writes "rust" is still sent to the wrong team, until someone adds "rust"
and "taste" to the dirty-water words in `rules.py`, or uses the model of chapter 4 for triage. Time travel repairs one
thread. Only a change to the program repairs all the threads after it.
:::

:::step{type=predict title="Guess first"}
:::question
You call `update_state(snapshot.config, {...}, as_node="route")` instead of `as_node="triage"`. What runs next?
:::
- [ ] `route`, because that checkpoint was saved just before `route`
- [ ] Nothing, because an update alone never makes a node run again
- [x] `reply`, because the update counts as the answer of `route`
:::explain
`as_node` says which node the update pretends to come from, and the edges after that node decide what runs next. We tried
it: `reply` ran and stopped with `KeyError: 'team'`. On this branch `route` never ran, so nobody had set a team.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What happens to the old checkpoints when you correct a step?
:::
- [x] They stay, and the correction starts a new branch
- [ ] They are replaced by the corrected ones from that point on
- [ ] They stay until the corrected run has finished, then they are removed
:::explain
A new checkpoint is always added, and none is changed. That is why the history can serve as an audit: it shows the
mistake and the correction.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `invoke(None, config)` do with a config that names a past checkpoint?
:::
- [ ] It runs the whole graph again from START, with the state of that moment
- [x] It runs the graph on from that checkpoint
- [ ] It returns the state of that checkpoint and runs nothing
:::explain
The input `None` means "carry on", and the config says from where. On a past checkpoint that nobody corrected, the same
steps simply run once more.
:::
:::

:::step{type=deep-dive title="Go deeper: time travel in practice"}
**Debugging agents.** When an agent run goes wrong, find the checkpoint just before the bad model call, change the
messages (or the prompt in the state), and run on from there, instead of reproducing the whole conversation.

**Replays cost money.** Running on from a checkpoint calls the later model nodes again; their answers may differ from
the first time.

**Cleaning up.** History grows with every step of every thread. Decide how long you must keep it for your audits, and
remove older threads: `saver.delete_thread(thread_id)` deletes one thread with all its checkpoints.
:::

:::step{type=recap}
You can now:

- read a thread's history, step by step, with `get_state_history`;
- find the checkpoint just before a node;
- correct a node's answer with `update_state(..., as_node=...)` and run on from there;
- explain why the old branch stays, and why the graph itself still needs fixing.

Next, chapter 12: stores, for facts that outlive one thread.

:::photo{src="/lesson-images/langgraph/lg-11-notes.webp" alt="Handwritten notes titled Time travel, read the history, fix a step, run on: a checkpointer keeps a checkpoint after every step, get_state_history lists them newest first, and update_state changes one and starts a new branch from it; find the checkpoint before route, update_state as triage, a new branch with dirty_water, invoke None with the config, health team and 4 hours; rust was not a dirty-water word so the promise was 72 hours; next equal to the string route never matches, use the tuple; invoke with fields and a config starts over and gives other again; 8 checkpoints after the fix, nothing lost" ai="true"}
One page of notes for this chapter.
:::
:::

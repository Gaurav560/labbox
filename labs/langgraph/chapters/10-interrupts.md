:::step{type=story title="Rs 65,000 needs a signature"}
Chapter 6 sent big repairs to a node called `engineer_approval`, which only wrote "waiting for the engineer". Nobody
actually waited. At the water board, any repair over **Rs 50,000** needs the executive engineer's approval, and she
answers when she can: in ten minutes, or tomorrow morning after a site visit.

So the graph must **stop** at the approval step, show her what she needs to decide (the work, the street, the estimate,
a short brief), save itself, and end the process. When she answers, hours later and maybe on another server, the same
run must **continue** from that step with her decision, and go to the schedule or to a refusal.

LangGraph calls this an **interrupt**: a node pauses the run and hands a question to the outside world, and the answer
comes back as the value the node was waiting for.

:::mission
Pause big repairs at the approval node with `interrupt`, then resume each paused job with the engineer's decision,
in separate runs, the way it happens at the board.
:::
:::

:::step{type=history title="Machines that stop and call a person"}
:::before{title="Machines that carried on regardless"}
Early factory machines kept running when something went wrong. A broken thread on a loom produced metres of faulty
cloth before anyone noticed.
:::

In **1924** Sakichi Toyoda built the **Type G automatic loom**, which **stopped itself** when a thread broke, so that a
person could fix the cause before it went on. Toyota made the idea a rule of its factories: any worker could pull the
**andon** cord and stop the line until someone came. Banks built the same thing into their software as **maker-checker**:
one clerk enters a big payment, and it waits until a second person approves it. LangGraph's `interrupt` is that stop:
the graph does the routine work and waits for a person exactly where judgement is needed.

:::solved
**Automation with a person in charge.** The graph prepares everything, a person decides, and the work continues on
their answer, however long they take.
:::

:::timeline
- **1924** The Type G loom stops itself when a thread breaks.
- **1950s** Toyota's production line: stop and call a person.
- **2024** LangGraph: `interrupt` and `Command(resume=...)`.
:::

The first Type G loom ever built, now in a museum. When a thread broke, it stopped and waited for a person, instead of weaving on.

:::photo{src="/lesson-images/langgraph/loom.webp" alt="A black cast-iron weaving loom with orange parts, gear wheels at the side and a roll of white cloth at the front, on a red museum stand" credit="Morio" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:1924_Non-Stop_Shuttle_Change_Toyoda_Automatic_Loom,_Type_G_1.jpg"}
The first Toyoda automatic loom, Type G, 1924.
:::
:::

:::step{type=concept title="interrupt: pause here, with a question" file="10-interrupts/repair.py" line="41-46"}
`interrupt(value)` stops the run inside a node and hands `value` to the outside world. Here it is in a small graph of the
meter desk. House 12 used 91,000 litres in one month, and a clerk must say whether that can be right:

```python
def check_reading(state: Reading) -> dict:
    print("asking the clerk")
    answer = interrupt({"house": state["house"], "litres": state["litres"],
                        "question": "Can this reading be right?"})
    return {"right": answer["right"], "clerk": answer["name"]}

app = graph.compile(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "house-12"}}
state = app.invoke({"house": 12, "litres": 91000}, config)
print(state["__interrupt__"][0].value)
print("next:", app.get_state(config).next)
```

```text
asking the clerk
{'house': 12, 'litres': 91000, 'question': 'Can this reading be right?'}
next: ('check_reading',)
```

1. The run stops at `interrupt`. The checkpointer saves the thread, and `check_reading` is still the next step.
2. `invoke` returns the state so far, plus the key `"__interrupt__"`: a list of questions. Each one carries your dictionary
   in `.value`, for the program to show to a person.
3. Later the run is resumed with the person's answer. Then `interrupt(...)` **returns that answer** inside the node, and the
   node goes on. In this example `answer` will be a dictionary with the keys `right` and `name`.

The value can be anything that JSON can hold. Give the person everything they need to decide, so they never have to look it
up.

Without a checkpointer the run also stops, but nothing is saved, so nobody can continue it. The later answer fails with
`RuntimeError: Cannot use Command(resume=...) without checkpointer`.

**Never put `interrupt` inside a `try` that catches every error.** It stops the node by raising an exception, and LangGraph waits
for that exception outside of your node. Here the clerk's question is inside such a `try`:

```python
    try:
        answer = interrupt({"house": state["house"], "question": "Can this reading be right?"})
        return {"right": answer["right"], "clerk": answer["name"]}
    except Exception:                                # catches the pause too
        return {"right": True, "clerk": "nobody"}
```

```text
{'house': 12, 'litres': 91000, 'right': True, 'clerk': 'nobody'}
```

The run did not stop. Nobody was asked, and the state says that the reading is right. There was no error and no warning. Leave
`interrupt` outside, and put only the line that can fail into the `try`, with the name of its error:

```python
    answer = interrupt({"house": state["house"], "question": "Can this reading be right?"})
    try:
        write_to_register(answer)
    except RegisterOffline:
        ...
```
:::

:::step{type=task task=pause_for_engineer title="Your turn: wait for the engineer" file="10-interrupts/repair.py" line="41-46"}
**The goal:** a repair that needs approval stops at the approval step, and the engineer sees what she has to decide.

Finish the node `approval`. It hands her a dictionary with these four keys:

| Key | What it holds |
|---|---|
| `job`, `estimate`, `brief` | the values with the same names in the state |
| `question` | the text `Approve this repair?` |

Her answer will be a dictionary such as `{"approve": True, "note": "Before the festival"}`. From it the node returns an
update for the state with two keys: `approved` and `note`. She may leave the note out. Then `note` is an empty text.

**It works when**

- a repair of Rs 65,000 stops with a question that has all four keys;
- after her answer, the state holds her decision and her note;
- a repair of Rs 1,200 is still scheduled without a pause.

The usual slip: leaving out the brief or the estimate. She then sees a question with nothing to decide on, and must look
the job up elsewhere. The graph was meant to save her that work.

Try it with the first job. (The first command removes the file of earlier tries.)

```bash run
cd /workspace/10-interrupts && rm -f repairs.db
python main.py start J-201 "Replace 40 m of the cast-iron main" "Station Road" 65000
```

You should see `J-201 is waiting for the engineer: Rs 65,000`, and then the brief that the model wrote. After that the
command ends. No program is running now: the job waits in the file `repairs.db`.

Press **Check**.
:::

:::step{type=concept title="Command(resume=...): the answer comes back" file="10-interrupts/repair.py" line="73-77"}
A paused thread continues when you invoke it with a `Command` that carries the answer, and with the same thread id. This is
the clerk's answer for house 12:

```python
answer = {"right": False, "name": "Ravi"}
print(app.invoke(Command(resume=answer), config))
```

```text
asking the clerk
{'house': 12, 'litres': 91000, 'right': False, 'clerk': 'Ravi'}
```

LangGraph loaded the thread and **ran the paused node again from its first line**: "asking the clerk" is printed a second
time. This time `interrupt(...)` did not stop. It returned the answer, and the node finished. Then a graph goes on as
usual. In the graph of the repairs, `after_approval` reads `approved` and picks `schedule` or `refuse`.

"From its first line" matters. Everything in the node before `interrupt` runs twice: once before the pause and once after
the answer. Keep that part free of side effects (no SMS, no order), or move them to a node of their own.

:::diagram{name="lg-interrupt"}
The real job J-201: two processes, and the approval node starting twice.
:::
:::

:::step{type=task task=resume_with_decision title="Your turn: resume with her decision" file="10-interrupts/repair.py" line="73-77"}
**The goal:** the engineer's answer reaches the job that is waiting for it, and only that job.

Finish `decide(app, job, approve, note)`:

- `job` is the job's number, and the job's number is also its thread id;
- the answer that `approval` waits for is a dictionary with two keys, `approve` and `note`;
- `decide` returns the state that `invoke` gives back, because `main.py` prints from it.

**It works when** "yes" with a note schedules the job, "no" with a note refuses it, and each answer goes to its own job.

Two slips, and what they did when we tried them:

- a plain dictionary in place of the `Command`: a dictionary is a **new input**, not an answer. The job ran again from
  START (a second brief, a second model call), stopped at the same approval, and was still waiting;
- a thread id that never paused: the graph ran from START with an empty state, `KeyError: 'estimate'`.

Answer the job from the last task:

```bash run
cd /workspace/10-interrupts && python main.py decide J-201 yes "Before the festival, please"
```

You should see `J-201: scheduled (Before the festival, please)`.

Press **Check**.
:::

:::step{type=try title="Three repairs, two decisions, and an answer that came twice"}
Every command is a separate process, as if the engineer answered the next morning. Start with an empty file, and hand in
three repairs. (The model's words differ a little from run to run.)

```bash run
cd /workspace/10-interrupts && rm -f repairs.db
python main.py start J-201 "Replace 40 m of the cast-iron main" "Station Road" 65000
```

```text
  (the approval node starts)
J-201 is waiting for the engineer: Rs 65,000
  brief: Replace 40 m of the cast-iron water main on Station Road. The estimate is Rs 65,000, but no reason is given for why the repair is needed now.
```

```bash run
python main.py start J-202 "Replace a cracked meter cover" "Old Market" 1200
```

```text
J-202: scheduled
```

```bash run
python main.py start J-203 "Clean and chlorinate the tank" "Gandhi Chowk" 54000
```

```text
  (the approval node starts)
J-203 is waiting for the engineer: Rs 54,000
  brief: Clean and chlorinate the water tank at Gandhi Chowk for an estimated Rs 54,000. The work is needed to maintain safe water quality.
```

The small repair went straight to the schedule, without a brief and without a call to the model. The two big ones paused, and
their processes ended. Now the engineer answers both:

```bash run
python main.py decide J-201 yes "Before the festival, please"
python main.py decide J-203 no "Not now, we cleaned it in October"
```

```text
  (the approval node starts)
J-201: scheduled (Before the festival, please)
  (the approval node starts)
J-203: refused: Not now, we cleaned it in October
```

Each decision, in a new process, found the right job in `repairs.db`. "(the approval node starts)" is printed again for each
answer: the node really runs from its first line twice.

One more thing can happen at a real desk: she answers the same job again.

```bash run
python main.py decide J-201 no "I changed my mind"
```

```text
J-201: scheduled (Before the festival, please)
```

Her "no" went nowhere. The job was already decided, so no question was open, and LangGraph only gave back the saved state. It
raised no error, and she would believe that her "no" had counted. An app for approvals asks first whether the job is still
waiting:

```python
if not app.get_state(config).next:
    raise ValueError(f"{job} is already decided")
```
:::

:::step{type=try title="A reason that nobody gave"}
Now read the two briefs as the engineer would. The model was given three facts: the work, the street and the estimate.
Nobody gave a reason. The brief of J-201 says so. The brief of J-203 does not: "**The work is needed to maintain safe water
quality.**" That is a guess, and it reads like a fact. The tank had been cleaned in October.

The guess comes from the instruction in `BRIEF`: it asks for "why it is needed now", and no reason was given. We asked for
the brief of each job ten times:

| The job | A reason that nobody gave |
|---|---|
| replace 40 m of the cast-iron main | 1 of 10 briefs |
| clean and chlorinate the tank | 10 of 10 briefs, and three of them began a sentence with "Approve the work now" |

When the work itself suggests a reason, the model writes the reason down. An engineer who approves on such a brief decides on
a guess. The repair is one sentence at the end of `BRIEF` in `repair.py`: "Use only the facts given. If no reason is given,
write: No reason given." Add it in the editor, or let this command do it, and hand in the same work as a new job:

```bash run
cd /workspace/10-interrupts
sed -i 's/no greeting\./no greeting. Use only the facts given. If no reason is given, write: No reason given./' repair.py
python main.py start J-204 "Clean and chlorinate the tank" "Gandhi Chowk" 54000
```

```text
  (the approval node starts)
J-204 is waiting for the engineer: Rs 54,000
  brief: Clean and chlorinate the tank on Gandhi Chowk. No reason given.
```

With that sentence, 20 of 20 briefs said "No reason given." Now she knows what to ask for. Two more things help her: pass
the real reason to the model as a fourth fact when you have it, and show the work and the street from the state beside the
brief, so that she never has to rely on the model's words alone.
:::

:::step{type=predict title="Guess first"}
:::question
`approval` sends the engineer an SMS ("A repair needs your approval") before calling `interrupt`. She approves. How many
SMS did she get?
:::
- [ ] One, because the node carries on after `interrupt` when she answers
- [x] Two, because the node runs again from its first line
- [ ] None, because the run was paused before the SMS went out
:::explain
Your runs of J-201 and J-203 show why: "(the approval node starts)" is printed again when the answer comes, so an SMS
sent there would be sent again. Put side effects in a node of their own before the approval (it runs once and is saved), or
in a node after it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `interrupt` need a checkpointer?
:::
- [ ] Because without one `interrupt` is ignored, and the run goes straight on
- [ ] Because her answer goes to the checkpointer, and not back to the graph
- [x] Because the paused run must be found again when she answers
:::explain
The answer may come a day later, in another process. That process loads the paused run from the checkpointer. Without one
the run still stops, but it is gone, and the answer fails with `RuntimeError: Cannot use Command(resume=...) without
checkpointer`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The brief of J-203 gave a reason that nobody had given. What helps?
:::
- [x] Give the model the real facts, and tell it to say when one is missing
- [ ] Set the temperature to 0, so that the model stops making up reasons
- [ ] Ask for a longer brief, so that there is room to explain the reason
:::explain
When the prompt asks for something the facts do not contain, a model may fill the gap with something that sounds likely.
The temperature was already 0 in all these runs. With the extra sentence, 20 of 20 briefs said that no reason was given.
:::
:::

:::step{type=deep-dive title="Go deeper: people in the loop"}
**Edit, not just approve.** The resume value can carry changes: `{"approve": True, "estimate": 58000}` lets the engineer
lower the estimate, and the node writes it into the state.

**Several questions at once.** Parallel nodes can each interrupt. The result lists all the questions, each with an `id`, and
`Command(resume={id: answer, ...})` answers them together. A single answer for two questions is refused with a
`RuntimeError`, so an answer can never reach the wrong question.

**Static breakpoints.** `compile(interrupt_before=["schedule"])` pauses before a node without changing its code. It is
useful for debugging; for real approvals, `interrupt` inside the node is clearer.

**A new version while jobs wait.** A paused job can wait for days. In the meantime somebody releases a new `repair.py`, and
LangGraph always runs the newest code, for old jobs too. Most changes do no harm: a new key, another edge, a better prompt. A new
name does harm. First the name of a node. Try it with a job that waits at `approval`:

```bash run
cd /workspace/10-interrupts && python main.py start J-205 "Replace the main valve" "Dam Road" 72000
sed -i 's/"approval"/"engineer"/g' repair.py
python main.py decide J-205 yes "Go ahead"
```

The last command ends with `KeyError: 'status'`, and that error comes from `main.py`. LangGraph itself raised none. The saved job
waits at a node called `approval`, the new graph has no such node, so nothing ran. The engineer said yes, and no crew will come.
Give the node its old name back, and the same answer works:

```bash run
sed -i 's/"engineer"/"approval"/g' repair.py
python main.py decide J-205 yes "Go ahead"
```

Before you rename or remove a node, look for jobs that still wait there. Or keep the old node in the graph until the last of them
is finished.

The same is true for a key of the state, because LangGraph finds a saved value by the name of its key. We renamed `estimate` to
`cost` in `repair.py` while J-205 waited, and then said yes. `state["cost"]` stopped the run with `KeyError: 'cost'`. The 72,000
rupees were still saved, but under the old name. With `state.get("cost")` it is worse: no error at all, and a crew is booked for a
repair whose cost nobody knows. So let the new version read both names until the last waiting job is finished:
`state.get("cost", state.get("estimate"))`, with both keys in the state class.

**A newer form of the result.** With `invoke(..., version="v2")` you get an object instead of a dictionary: the state is in
`result.value` and the questions are in `result.interrupts`. In LangGraph 1.3.6 the form with `"__interrupt__"` is still the
default, and this course uses it. You will meet both in other people's code.

**Agents.** `HumanInTheLoopMiddleware` (the LangChain course) is built on this same `interrupt`.
:::

:::step{type=recap}
You can now:

- pause a run inside a node with `interrupt`, handing out a question;
- resume a paused thread with `Command(resume=...)`, from another process;
- remember that the paused node runs again from its first line, and keep side effects out of it;
- keep `interrupt` out of a `try` that catches every error, and notice an answer that comes too late;
- find a guess in a model's brief, and tell the model to use only the facts it was given.

Next, chapter 11: time travel through a thread's checkpoints.

:::photo{src="/lesson-images/langgraph/lg-10-notes.webp" alt="Handwritten notes titled Interrupts, stop, ask a person, continue: interrupt with a value pauses a run inside a node and hands out a question, and Command with resume continues the same thread later, with interrupt returning that answer; write_brief, approval interrupt, saved and the process ends, Command resume yes, approval again then schedule; the paused node runs again from its first line; a plain dict makes the job start over and wait again; with no checkpointer the resume fails; the brief invented a reason until told not to" ai="true"}
One page of notes for this chapter.
:::
:::

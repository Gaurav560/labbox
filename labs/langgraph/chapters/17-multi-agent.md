:::step{type=story title="Two problems in one message"}
"My number is 98220. My August bill is Rs 2,400 instead of about Rs 600, and the meter outside is dripping."

That is two problems for two offices. Billing should check the meter readings and hold the bill. Repairs should send a crew
for the dripping meter. One agent with every tool of every office could do both. But its instructions would grow with the
rules of every office, and so would the list of tools from which it has to choose.

The board works in another way. A **supervisor** reads the case and hands it to the right specialist. It gets a report back,
and decides what is still missing. Each specialist is an agent with its own short instruction and its own few tools. This is a
**multi-agent** system, and in LangGraph it is a graph whose nodes are agents.

:::mission
Write the supervisor's routing with `Command`, then make each specialist report back to the supervisor under its own
name.
:::
:::

:::step{type=history title="A society of agents"}
:::before{title="One program that knows everything"}
Expert systems of the 1970s and 1980s put all their knowledge in one big set of rules, which became harder to change
with every rule added.
:::

In the **1970s** the **Hearsay-II** speech recogniser at Carnegie Mellon used a **blackboard**: separate specialist
programs (sounds, words, grammar) read and wrote one shared board, each adding what it knew. In **1986** Marvin Minsky's
book **"The Society of Mind"** argued that intelligence itself is many simple agents working together. Language-model
systems rediscovered the idea in **2023** (Microsoft's AutoGen, CrewAI, and others); in LangGraph, the shared state is
the blackboard, and `Command` is how one agent hands over to the next.

:::solved
**Small specialists, each easy to change**, and a supervisor that decides who acts next.
:::

:::timeline
- **1970s** Hearsay-II: specialists around a blackboard.
- **1986** "The Society of Mind".
- **2023** Multi-agent frameworks for language models.
:::

Marvin Minsky, who argued in 1986 that a mind is a society of many simple agents, each doing one small job.

:::photo{src="/lesson-images/langgraph/minsky.webp" alt="Marvin Minsky, an older man with glasses, seen in profile, looking down" credit="Joi Ito" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Marvin_Minsky_(1).jpg"}
Marvin Minsky.
:::
:::

:::step{type=concept title="The supervisor routes with Command" file="17-multi-agent/team.py" line="23-42"}
A supervisor is one call to a model. The answer says who acts next, and Python turns that into the next step. The night watch
uses the same idea for its round of the pumps:

```python
class Look(BaseModel):
    next: Literal["canal_road", "dam_road", "DONE"]
    reason: str

def choose(state: Round) -> Command[Literal["canal_road", "dam_road", "__end__"]]:
    look = model().with_structured_output(Look).invoke([SystemMessage(WATCH)] + state["messages"])
    print("the model says:", look.next, "|", look.reason)
    if look.next == "DONE":
        return Command(goto=END)
    return Command(goto=look.next)
```

`WATCH` is the instruction of this supervisor, and `Round` is the state: the messages of the round so far. We called it twice, once
after the first pump and once after both:

```text
the model says: dam_road | canal_road has been checked; dam_road is the remaining pump.
Command(goto='dam_road')
the model says: DONE | Both canal_road and dam_road have been checked.
Command(goto='__end__')
```

`DONE` is a word for the model, not the name of a node. The code has to translate it into `END`.

In your file the class is `Route`, and the word for the end is `FINISH`. One thing is new: a **turn limit**. The supervisor
decides again after every report, so a model controls a loop, and a model may never say FINISH. `turns` in the state counts
how often a specialist was sent. After `MAX_TURNS` of them the run ends, whatever the model says.

The graph has only one edge, from `START` to `supervisor`. Every other move is a `Command`. The return types,
`Command[Literal[...]]`, tell LangGraph and its diagram where each node can go.
:::

:::step{type=task task=supervisor_route title="Your turn: the supervisor decides" file="17-multi-agent/team.py" line="37-42"}
**The goal:** the supervisor's choice becomes the next step of the run, and the run always ends.

Finish `supervisor`. The model's choice is in `route.next`:

| `route.next` | turns so far | Where next | Update of the state |
|---|---|---|---|
| `FINISH` | any | `END` | none |
| `billing` or `repairs` | fewer than `MAX_TURNS` | that specialist | `turns`, one more than before |
| `billing` or `repairs` | `MAX_TURNS` | `END` | none |

At the first call the state has no `turns` yet. Count a missing one as 0.

The usual slip: going to `route.next` in every case. There is no node called FINISH, and LangGraph does not stop with an
error. We tried it: it printed a warning, "wrote to unknown channel branch:to:FINISH, ignoring it", and the run was over. A
silent end is harder to notice than a crash.

Call your supervisor twice, once at the start of a case and once when all turns are used:

```bash run
cd /workspace/17-multi-agent && python - <<'EOF'
from team import MAX_TURNS, supervisor

case = {"messages": [("user", "My number is 98220. My August bill is Rs 2,400 instead of about Rs 600.")]}
print(supervisor(case))
print(supervisor({**case, "turns": MAX_TURNS}))
EOF
```

One of our runs:

```text
  supervisor -> billing: The citizen reports an unusually high August bill, which requires billing to review the bill and meter readings.
Command(update={'turns': 1}, goto='billing')
  supervisor -> billing: The citizen reports an unusually high August bill, which requires billing to review the charges and meter readings.
Command(goto='__end__')
```

The second time the model wanted billing too, and the limit ended the run.

Press **Check**.
:::

:::step{type=concept title="A specialist is an agent in a node" file="17-multi-agent/team.py" line="45-54"}
Each specialist is an agent from `create_agent` (the LangChain course), with its own instruction and its own tools. A lot
happens inside it. These are all the messages of one run of the billing agent alone:

```text
HumanMessage  My number is 98220. My August bill is Rs 2,400 instead of about Rs 600.
AIMessage     asks for meter_readings, recent_bills
ToolMessage   [610, 590, 640, 600, 620, 605, 2410]
ToolMessage   June: Rs 610, July: Rs 590, August: Rs 2400
AIMessage     asks for hold_bill
ToolMessage   Bill for 98220 held: August bill of Rs 2,400 is far above recent bills around Rs 590–610, and the latest meter reading jumped to 2,410 litres/day from 605; hold pending meter inspection.
AIMessage     Your August bill is Rs 2,400, compared with Rs 590 in July and Rs 610 in June; the meter reading also jumped from 605 to 2,410 litres/day. I’ve held the August bill pending a meter inspection.
```

The supervisor needs only the last one. So the node around the agent does two things, and both are already in your file:

- `agent.invoke(...)` runs the agent's own loop, with its own tools, on the conversation so far;
- `report` is a copy of its last answer, signed with the name of the specialist: `AIMessage(text, name="billing")`.

Everything else stays inside the agent's run. The shared conversation gets one signed report from each specialist. That keeps
it short, and the supervisor can see who said what.

:::diagram{name="lg-supervisor"}
One run of the finished team, and what we saw in ten.
:::
:::

:::step{type=task task=specialist_report title="Your turn: report back" file="17-multi-agent/team.py" line="48-53"}
**The goal:** after a specialist has worked, the supervisor reads its report and decides again.

`node` has the report, but only sends the run back, without it. Change what the node returns: the run goes to `supervisor`,
**and** the report joins the shared `messages`.

**It works when** the final conversation holds the citizen's message, one report from `billing` and one from `repairs`.

Two slips, and what they did when we tried them:

- an update without a `Command`, `{"messages": [report]}`. No edge leads out of a specialist, so the run ended there: billing
  reported, and nobody ever heard about the dripping meter;
- a `Command` without the report, as in the starter. The supervisor saw no progress and sent billing four times, until the turn
  limit ended the run.

```bash run
cd /workspace/17-multi-agent && python main.py
```

You should see the supervisor's decisions, and then the two reports.

Press **Check**.
:::

:::step{type=try title="Two problems handled, and sometimes twice"}
You have seen one run of your team. A model decides at every turn, so the next run may go another way. Start it once more, and
compare the lines of the supervisor with those of your first run:

```bash run
cd /workspace/17-multi-agent && python main.py
```

One of our runs:

```text
> My number is 98220. My August bill is Rs 2,400 instead of about Rs 600, and the meter outside is dripping.
  supervisor -> billing: The unusually high August bill needs billing review. The dripping meter also needs repairs, so that can be handled afterward.
  supervisor -> repairs: The billing specialist reviewed the unusually high August bill and held it pending a meter inspection. The reported dripping meter still needs a repair specialist to inspect and address it.
  supervisor -> FINISH: Billing reviewed the unusually high August bill and held it pending inspection; repairs booked a visit to address the dripping meter.
  [billing] Your June and July bills were Rs 610 and Rs 590; August is Rs 2,400, and the latest meter reading jumped to 2,410 litres/day from a previous range of 590–640. I’ve held the August bill pending a meter inspection, noting your report that the meter is dripping.
  [repairs] I booked repair visit V-701 for the dripping outside meter on Thursday, 9:00–12:00.
```

Two problems, two specialists, one bill held and one visit booked. The supervisor then said FINISH.

Not every run is like this. We ran it ten times. Eight runs went this way. In one, billing was sent twice and reported the
same hold two times. And one ended like this:

```text
  supervisor -> billing: The unusually high August bill needs billing review; the dripping meter can be handled by repairs afterward.
  supervisor -> repairs: The citizen reports a dripping meter, which needs a repair visit. The billing specialist has already reviewed the unusually high August bill and held it pending inspection; repairs should check the meter before billing can resolve the charge.
  supervisor -> billing: The dripping meter has a repair visit booked, but the unusually high August bill has not yet been reviewed or resolved by billing.
  supervisor -> repairs: The bill has been reviewed and held pending inspection, but the dripping meter still needs a repair specialist. The earlier repair booking was made, though billing later indicated the number may be incomplete; repairs should confirm or arrange the visit.
  supervisor -> billing: The dripping meter has been handled by repairs with a booked visit (V-702). The unusually high August bill remains unresolved; billing needs to review it.
  [billing] Your August bill is Rs 2,400, compared with Rs 590 in July and readings around 590–640 litres/day previously; the latest reading jumped from 605 to 2,410 litres/day. I’ve held the August bill pending a meter inspection because of the unusual increase and your report that the meter is dripping.
  [repairs] I booked repair visit V-701 for the dripping outside meter on Thursday, 9:00–12:00.
  [billing] I can check your bills and meter readings, but I can’t arrange repairs. Please share your number in the billing system’s required format if 98220 isn’t complete.
  [repairs] I booked repair visit V-702 for the dripping outside meter at the address linked to 98220, Thursday 9:00–12:00.
```

Read the supervisor's third line. Billing's report was in the conversation, and still it says that the bill "has not yet been
reviewed". So billing was asked again, did not know what more to do, and wrote something about an incomplete number. The
supervisor took that for a new problem, and repairs booked a **second visit**, V-702, for the same meter. The fifth line shows
the turn limit at work: the supervisor wanted billing once more, and the run ended.

Two crews for one meter cost the board real money. And nothing crashed, so nobody would notice.
:::

:::step{type=try title="Tell the supervisor when a job is done" file="17-multi-agent/team.py" line="13-15"}
What does `SUPERVISOR` say about a report? Only that FINISH comes when every problem "has been handled by a specialist". It
does not say what counts as handled. Add one sentence at its end: "A report from a specialist means that its part is done, so
never send the same problem to a specialist twice." This command does it, and runs the case again:

```bash run
cd /workspace/17-multi-agent
sed -i 's/handled by a specialist\."/handled by a specialist. A report from a specialist means that its part is done, so never send the same problem to a specialist twice."/' team.py
python main.py
```

We ran this version 14 times. All 14 runs went billing, repairs, FINISH, with one visit each.

We tried another idea too: the supervisor writes a **task** for the specialist, and the specialist sees only that task, not
the whole conversation. In six runs, billing was still sent twice in one. And in another the supervisor turned "the meter is
dripping" into "inspect and repair the dripping outside meter **and check its reading**". Nobody had asked for that, and repairs
booked it. A fact that passes through one more model can change on the way. When the code already knows a fact, such as the
citizen's phone number, pass it on from the state, in code.

A sentence in an instruction makes a second visit unlikely. Only code makes it impossible: the tool `book_visit` could look
into its list first, and answer "already booked".
:::

:::step{type=try title="The same offices in two other shapes" file="17-multi-agent/shapes.py" line="24-55"}
A supervisor is one way to let agents work together. Two others are just as common. `shapes.py` has both, with the same offices, the
same tools and the same case.

**Subagents: an agent as a tool.** One agent, the desk, talks to the citizen. For its model, an office is a tool like any other. But
inside this tool a whole agent runs:

```python
@tool
def ask_billing(task: str) -> str:
    """The billing office: bills and meter readings. The task must name the citizen's phone number and the problem."""
    return billing.invoke({"messages": [("user", task)]})["messages"][-1].content

desk = create_agent(model(), tools=[ask_billing, ask_repairs], system_prompt=DESK)
```

```bash run
cd /workspace/17-multi-agent && python shapes.py subagents
```

```text
  asks:
    ask_billing({'task': 'Citizen phone number 98220: Please investigate the August bill of Rs 2,400, which the citizen says should be about Rs 600.'})
    ask_repairs({'task': 'Citizen phone number 98220: Please address the dripping meter outside.'})
  [ask_billing] The August bill is Rs 2,400, compared with Rs 610 in June and Rs 590 in July; the latest meter reading also jumped to 2,410 litres/day from 605. I’ve held the August bill pending a meter inspection.
  [ask_repairs] Booked repair visit V-701 for the dripping meter outside at phone 98220, Thursday 9:00–12:00.
  [desk] The billing office found a sharp meter-reading jump and has held your August bill pending inspection. A repair visit for the dripping outside meter is booked for Thursday, 9:00–12:00 (V-701).
  (7 calls to the model, 8.1 seconds)
```

The desk asked both offices at once, and made one answer out of two reports. The citizen hears one voice. (In some runs the desk asks
one office, reads its report, and only then asks the other. That is one call more: 8.) But an office sees only the task that the desk
wrote for it, never the citizen's own words, and it remembers nothing afterwards. So everything it needs must be in the task. That is
why the description of the tool asks for the phone number.

**Handoff: an agent passes the case on.** Here nobody sits in the middle. The office that has the case gives it to the next one, with
a tool that returns a `Command`:

```python
@tool
def hand_over_to_repairs(report: str) -> Command:
    """Hand the case over to the repair office (leaks, broken parts, visits). In report, say what you found and did."""
    return Command(goto="repairs", graph=Command.PARENT, update={"messages": [AIMessage(report, name="billing")]})
```

An agent from `create_agent` is a graph of its own, and here it stands as a node in a bigger graph (chapter 16). `goto="repairs"` alone
would look for that node inside the agent. `graph=Command.PARENT` says: in the graph around me. With this step, billing's own run is
over.

```bash run
cd /workspace/17-multi-agent && python shapes.py handoff
```

```text
  [billing] Citizen reports the outside meter is dripping; billing review found August Rs 2,400 versus June Rs 610 and July Rs 590, with readings rising from 590–640 litres/day to 2,410 litres/day. Held the August bill pending meter inspection; please investigate the dripping meter.
  asks:
    book_visit({'phone': '98220', 'problem': 'The outside meter is dripping; August bill is Rs 2,400 instead of about Rs 600.'})
  [book_visit] Visit V-701 booked for 98220: The outside meter is dripping; August bill is Rs 2,400 instead of about Rs 600., Thursday 9:00 to 12:00
  [repairs] Booked repair visit V-701 for the dripping outside meter at 98220, Thursday 9:00–12:00.
  (5 calls to the model, 7.4 seconds)
```

Only five calls, because no model sits in the middle and decides. But nobody checks either whether everything is done. At first we gave
billing this tool and nothing more. In 3 of 10 runs it held the bill and stopped there. Nobody heard of the dripping meter, and one
report even ended with "I can't arrange repairs because I handle billing only". Then we added one sentence to its instruction, `PASS_ON` in
the file. After that, all 14 of our runs booked the visit.

We ran every shape at least ten times, the supervisor with the sentence from the last step:

| | Supervisor | Subagents | Handoff |
|---|---|---|---|
| Who decides what comes next | the supervisor, after every report | the desk | the office that has the case |
| Who speaks to the citizen | every office | the desk, with one answer | every office |
| Calls to the model | 8 | 7 or 8 | 5 |
| Seconds | 11 to 13 | 7 to 10 | 7 to 11 |
| Fits when | code must count the turns and end the run | the problems can be handled side by side | the citizen goes on talking to the office that has the case |

For most cases LangChain's own pages advise something simpler than a handoff: one agent, whose instruction and tools change with a field in the
state. And in older code you may meet the ready-made package `langgraph-supervisor`. LangChain does not look after it any more, and
advises the subagents of this step in its place.
:::

:::step{type=predict title="Guess first"}
:::question
The supervisor's model keeps choosing "billing" and never says FINISH. What ends the run?
:::
- [ ] The billing agent, because it has nothing left to report after its first turn
- [ ] LangGraph itself, because it does not run the same node twice in a row
- [x] The test for `MAX_TURNS` in the supervisor
:::explain
Every loop that a model controls needs a limit in code, here four turns. LangGraph's recursion limit stands behind it, but it
is much higher.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a specialist add only its final answer to the shared messages?
:::
- [x] The supervisor needs the result, not every step on the way to it
- [ ] The messages of a tool cannot be stored in a state that other nodes read
- [ ] The specialist would otherwise forget its own tools at its next turn
:::explain
In our run the billing agent wrote seven messages, and one of them was the report. Each agent keeps its working notes, and the
team shares the conclusions. A short conversation is also cheaper: the supervisor reads all of it at every turn.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In one of ten runs, two visits were booked for the same meter. What went wrong first?
:::
- [ ] The tool `book_visit` was called twice inside one run of the repairs agent
- [x] The supervisor did not treat billing's report as the end of that problem
- [ ] The turn limit was too low, so the supervisor could not say FINISH in time
:::explain
It sent billing again, although the report was there. The second visit grew out of that. One clear sentence about what a
report means made 14 of 14 runs clean.
:::
:::

:::step{type=deep-dive title="Go deeper: shapes of multi-agent systems"}
**Handoffs between many agents** are also called a swarm. Every agent then needs a tool for every colleague, and only the messages show
who had the case when. Keep the number of agents small, and count the turns in the state, as `MAX_TURNS` does.

**Hierarchies:** a supervisor of supervisors, each a subgraph (chapter 16), for large teams.

**Start with one agent.** Split into specialists when one prompt has grown too long or too many tools confuse it; every
extra agent is extra calls and extra places for work to be done twice.
:::

:::step{type=recap}
You can now:

- route between agents with a supervisor and `Command`;
- wrap an agent as a node that reports back under its own name;
- end a loop that a model controls with a turn limit;
- use an agent as a tool of another agent, or let one agent hand the case over to the next, and say what each shape costs;
- find work that was done twice, and stop it: first with a clear instruction, then with a check in the tool.

Next, chapter 18: streaming progress and tokens to the citizen's screen.

:::photo{src="/lesson-images/langgraph/lg-17-notes.webp" alt="Handwritten notes titled Multi-agent systems, a supervisor and its specialists: a supervisor model picks who acts next, and each specialist is a small agent with its own prompt and tools that reports back under its own name; supervisor to billing, billing holds the bill, supervisor to repairs, repairs books a visit, supervisor says FINISH; the same message ran clean once and sent billing twice once; tasks only gave a made-up number and the wrong citizen; goto FINISH gave a warning and then a silent end; pass known facts in code, not in model text" ai="true"}
One page of notes for this chapter. The runs that it describes were made with an earlier model.
:::
:::

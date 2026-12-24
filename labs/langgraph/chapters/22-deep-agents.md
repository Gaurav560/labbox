:::step{type=story title="A plan for the monsoon"}
Every May the board must decide which streets get work before the rains: which mains to replace, which tanks to clean,
which crew goes where, and in what order. The facts are in three files: a year of complaints (149 rows), the register of
the pipes, and the list of the crews. A plan means reading, counting, comparing, and writing a document. That is a long
task with many steps, not one question with one answer.

The agents of Part 3 keep everything in one conversation, and on a task like this it fills up fast. **Deep Agents** is a
library for such tasks, built on LangGraph. It adds three things:

- **files**, which the agent reads and writes, so that it does not have to keep everything in its messages;
- **subagents**, helpers that get a piece of the work, each with a fresh, small context of its own;
- **permissions**, which say what the agent may touch.

`create_deep_agent` returns an ordinary compiled LangGraph graph. So `invoke`, `stream`, checkpointers and interrupts work
as you know them.

:::mission
Build the planner as a deep agent that works on the real files in `data/`. Give it a data-analyst as a helper, with a tool
that counts exactly. Then read the plan it writes, the way an engineer would: what is wrong in it?
:::
:::

:::step{type=history title="Agents that work like engineers"}
:::before{title="One long conversation"}
Early agents kept every file they read and every result they got in one growing list of messages, until the important
parts were lost in the middle or the context ran out.
:::

Unix (**1970s**) made the file the common interface between small programs, each doing one job well. The agents of **2025**
took the same road. LangChain looked at three of them that managed long tasks, OpenAI's Deep Research, Manus and Anthropic's
Claude Code, and found the same four parts in each: a tool for planning, helper agents, files, and a long, careful prompt. In
**July 2025** it released **Deep Agents**, a LangGraph library with these parts ready to use.

:::solved
**Long tasks in small pieces.** Notes go into files, pieces of the work go to helpers with their own context, and the main
agent keeps only what it needs.
:::

:::timeline
- **1970s** Unix: small programs, files between them.
- **2025** Deep Research, Manus and Claude Code.
- **July 2025** Deep Agents for LangGraph.
:::
:::

:::step{type=concept title="A deep agent, its files and its limits" file="22-deep-agents/planner.py" line="27-30"}
The board's letters desk has a long notice and needs a short text message for the phones. This is its deep agent:

```python
desk = create_deep_agent(
    model=model(),
    system_prompt="You are the letters desk. Read /notice.md, let the sms-writer shorten it, and save its message as /sms.txt.",
    subagents=[WRITER],
    backend=FilesystemBackend(root_dir="letters", virtual_mode=True),
)
```

`WRITER` is the helper; you see it two steps further on. The folder `letters/` held one file, `notice.md`, with four
sentences. We ran the desk and printed every call:

```text
  [desk] read_file({'file_path': '/notice.md'})
  [desk] task({'subagent_type': 'sms-writer', 'description': 'Shorten the notice into one concise SMS while preserving key details: Old Market residents, Friday 12 June, water outage 9:00–14:00, fill buckets Thursday evening, run water for a minute before cooking after service returns. Return only the message text.'})
  [sms-writer] Old Market residents: Water off Fri 12 June, 9am–2pm. Fill buckets Thursday evening; when service returns, run water for 1 minute before cooking.
  [desk] write_file({'file_path': '/sms.txt', 'content': 'Old Market residents: Water off Fri 12 June, 9am–2pm. Fill buckets Thursday evening; when service returns, run water for 1 minute before cooking.'})
  [desk] Prepared and saved the message to `/sms.txt`.
```

After the run there were two files in `letters/` on our disk: `notice.md` and `sms.txt`. Nobody had written a tool for that:

| Part | What it gives the agent |
|---|---|
| nothing to do, always there | the tools `ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob` and `grep` for files, and `task` to give work away |
| `subagents`, a list | the helpers that `task` can give work to |
| `backend` | where the files are. `FilesystemBackend` is a real folder: the agent sees `letters/` as `/`, so `/sms.txt` is `letters/sms.txt` |
| `virtual_mode=True` | the folder is the agent's whole world. A path that leads out of it is refused |
| `permissions` | rules about single files |

Your planner already has a permission, `NO_RAW_DATA`: it may not read `/complaints_2025.csv`. That is a design decision.
It could read the 149 rows and count them itself, but models count badly. We gave the rows to the model alone, five times.
Station Road's 41 leaks became 34, 35, 34, 34 and 34, and of the twelve counts at least seven were wrong every time. So the
planner has to ask a helper, who counts with Python.

All this has a price. The planner's first call takes 2,257 tokens before it has read a single file, and almost all of them
are the descriptions of its eight tools. They travel with every call.
:::

:::step{type=task task=deep_agent title="Your turn: a planner with files and a helper" file="22-deep-agents/planner.py" line="27-30"}
**The goal:** the planner can give work to the analyst, and what it writes lands in a real folder.

Finish `build_agent`. The planner needs two more things in the call:

- its helper. The dict is ready, a few lines higher: `ANALYST`;
- its files. They are the files in the folder `root`, the argument of `build_agent`, and nothing outside that folder may be
  in reach.

**It works when** a planner built with `build_agent("data")` writes `/helpers.md`, and you find the file as
`data/helpers.md` on your disk.

Two slips to know. `subagents` is a list, also with one helper. Without the square brackets, Python stops with
`AttributeError: 'str' object has no attribute 'get'`. And without a backend nothing stops at all: the planner says that it has
written its file, and there is none in `data/`. It exists only in the state of the run.

Try it with a small job, about 5,000 of your 200,000 tokens a day:

```bash run
cd /workspace/22-deep-agents && python - <<'PY'
from planner import build_agent

job = ("No plan yet. The description of your task tool lists the helpers that you can give work to. "
       "Write their names into /helpers.md, one per line. Then stop.")
result = build_agent().invoke({"messages": [("user", job)]})
print(result["messages"][-1].content)
PY
cat data/helpers.md && rm data/helpers.md
```

You should see a short answer, and then the file:

```text
general-purpose
data-analyst
```

`data-analyst` is your helper. `general-purpose` is one that every deep agent gets, with the same file tools as the planner. If it
stands there alone, the planner does not have your analyst yet.

(Our first version of this job said only "the helpers that you can give work to". Both times we ran it, the planner read `/crews.md`
and wrote down the board's four crews. That was not even wrong: crews can be given work too. So say exactly which list you mean.)

Press **Check**.
:::

:::step{type=concept title="A subagent is a dict" file="22-deep-agents/planner.py" line="14-20"}
This is the helper of the letters desk:

```python
WRITER = {
    "name": "sms-writer",
    "description": "Turns a long notice into one text message for phones.",
    "system_prompt": "Turn the notice into one text message of at most 20 words. Answer with the message only.",
    "tools": [],
}
```

- `name` and `description` are for the agent that gives the work. It reads them in the description of its `task` tool, and
  picks a helper by them.
- `system_prompt` is for the helper itself.
- `tools` is the list of the helper's own tools. The writer needs none. (The file tools come on top, every helper has them, and
  the permissions hold for every helper too.)

The main agent calls `task(description="...", subagent_type="sms-writer")`. The helper then runs as an agent of its own. It
sees only that description, not the conversation. And the main agent gets only the helper's last answer.

The board's analyst needs a tool of its own, because it must count. The tool is ready in `analysis.py`: `count_complaints`
reads the CSV file with Python's `csv` module, so its numbers are exact. No model takes part, so you can call it for free:

```bash run
cd /workspace/22-deep-agents && python -c "from analysis import count_complaints; print(count_complaints.invoke({}))"
```

```text
Station Road, leak: 41
Tilak Nagar, no_water: 22
Gandhi Chowk, dirty_water: 22
Old Market, dirty_water: 15
Shivaji Nagar, leak: 10
Station Road, no_water: 8
Old Market, billing: 6
Nehru Colony, billing: 6
Lakshmi Road, leak: 6
Ganesh Peth, no_water: 5
Gandhi Chowk, leak: 4
Tilak Nagar, dirty_water: 4
total: 149
```

Keep these numbers in sight. You will need them to judge the plan.
:::

:::step{type=task task=analyst_subagent title="Your turn: the analyst's tool" file="22-deep-agents/planner.py" line="14-20"}
**The goal:** when the planner asks for numbers, the analyst counts them with Python.

`ANALYST` has a name, a description and an instruction, but no tools of its own. Give it `count_complaints`, which the file
already imports.

**It works when** the analyst answers "How many leaks on Station Road?" with a call of `count_complaints`, and gets 41.

This one is easy to forget, because nothing crashes without it. We left the tool out, twice. Both times the analyst searched
the folder, found no complaints that it may read, and said so. The planner wrote its plan all the same, without a single
complaint in it.

Now let the planner do the real job. It takes about 15 seconds and 16,000 tokens, a twelfth of your day. Keep the plan, you will
judge it in the next step:

```bash run
cd /workspace/22-deep-agents && python main.py
```

You should see the planner read two files and give one job to the analyst. The analyst counts, and the planner writes
`/plan.md`. The plan itself follows. (It can happen that the model stops early, and there is no plan. Then start it again.)

Press **Check**.
:::

:::step{type=try title="Every number is right, and the plan is still wrong"}
One of our runs began like this:

```text
> Prepare the monsoon readiness plan for 2026.
  [planner] read_file({'file_path': '/pipes.csv'})
  [planner] read_file({'file_path': '/crews.md'})
  [planner] task({'subagent_type': 'data-analyst', 'description': 'For the 2026 monsoon readiness plan, report complaints by street an...'})
  [analyst] count_complaints({})
  [planner] write_file({'file_path': '/plan.md', 'content': '# Ujjwal Nagar Water Board, 2026 Monsoon Readiness\n\nComplete the fo...'})
```

The work went the way we built it: two small files, one question to the analyst, one exact count, one document. We ran the
planner twelve times. This is one of the twelve plans, complete:

```text
# Ujjwal Nagar Water Board, 2026 Monsoon Readiness

Complete the following before June, in priority order. Pipe ages are as of 2026; replacement durations use 20 crew-days/km. Complaint counts are from 2025.

1. **Station Road, South crew 1:** Replace 1,200 m of cast iron, laid 1978, age 48 years, last major work 1996. It has 49 complaints, including 41 leaks and 8 no-water reports. Replacement needs about 24 crew-days, within the crew’s 25 free days. Start first due to the highest leak burden and oldest pipe.
2. **Old Market, North crew:** Replace 800 m of cast iron, laid 1972, age 54 years, last major work 2004. It has 21 complaints, including 15 dirty-water reports. Replacement needs about 16 crew-days, but the crew has only 18 free days, so schedule immediately and protect the full allocation.
3. **Gandhi Chowk, North crew:** Clean the tank and inlet, 4 days. The steel tank inlet was laid in 1985, age 41 years, last major work 2019. There are 26 complaints, including 22 dirty-water reports. Do this after Old Market, within the North crew’s remaining 2 days.

The North crew’s 18 days exactly cover Old Market replacement and inlet cleaning. Other streets have fewer or less directly relevant complaints; reassess after these urgent works and plan further renewal beyond available pre-June crew capacity.
```

It reads well. Before you go on, look for three mistakes in it. You have the counts from `count_complaints`. The crews and the
pipes are here:

```bash run
cd /workspace/22-deep-agents && cat data/crews.md data/pipes.csv
```

**Every number that you can look up is right.** The counts came from Python. The ages (48, 54, 41) and the days (24, 16, 4)
are easy sums, and the model did them well in all twelve plans. The mistakes are between the numbers:

1. **A sum that nobody made.** "The North crew's 18 days exactly cover" both jobs. But 16 days and 4 days are 20.
2. **A street that is missing.** Tilak Nagar had 26 complaints, 22 times no water at all. That is more than Old Market. The
   plan does not name it; it says that the other streets have "fewer or less directly relevant complaints".
3. **A comparison that is false.** Station Road does not have the "oldest pipe". It was laid in 1978, Old Market's in 1972.

:::diagram{name="lg-deep-agent"}
The run, and four points of its plan: two are right, and two are not.
:::

| In our twelve plans | |
|---|---|
| counts, ages and days of each job | right in all twelve |
| Tilak Nagar is not named | five plans |
| the North crew's 20 days fit into 18 | two plans |

Now read your own plan again with these three questions: does the sum of each crew fit, is a street missing, and is every
"oldest" and "most" true?

```bash run
cd /workspace/22-deep-agents && cat data/plan.md
```

**What helps?** A missing street can be repaired with one more sentence in the prompt: the planner must say what it leaves out.

```bash run
cd /workspace/22-deep-agents && sed -i 's/in what order\. At most/in what order. End with every street that you leave out, its number of complaints, and the reason. At most/' planner.py && grep -n "leave out" planner.py
```

We ran the planner eight times with that sentence, and all eight plans named Tilak Nagar with its 26 complaints and a reason. (If you
want to see it, run `python main.py` once more. It costs 16,000 tokens again.) The sum was another matter.
Only three of the eight plans said clearly that the two jobs of the North crew do not fit. One wrote: "North crew's 4+16 days fit
its 18 days."

So the chapter ends where the analyst began. Counts, sums and comparisons that must be right belong to code, not to the
model. And a person reads the plan before a crew drives out.
:::

:::step{type=predict title="Guess first"}
:::question
You delete the permission rule that refuses the file. The prompt still says "You may not read /complaints_2025.csv". What changes?
:::
- [ ] The planner now reads all 149 rows itself in every run, because that way is shorter
- [x] Perhaps nothing that you can see, but the rule is now only a request
- [ ] The analyst can no longer count, because it worked with the same permission
:::explain
We tried it twice, and both times the planner still asked the analyst, as its prompt says. But nothing forces it to any more. A
prompt is a request, and a model follows it most of the time. A permission is checked by code at every call: the file is
refused, whatever the model wants. Keep both.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the planner get back when the analyst has finished?
:::
- [ ] All messages of the analyst's run, with the calls and their results
- [ ] A file in `data/`, which it then has to open with `read_file`
- [x] Only the analyst's last answer
:::explain
The calls and their results stay in the helper's own context. That is the point of a subagent: the main agent's context stays
small, however much the helper had to read.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `virtual_mode=True` do in `FilesystemBackend(root_dir="data", virtual_mode=True)`?
:::
- [x] It keeps the agent inside `data/`, whatever path the model writes
- [ ] It keeps the files in memory, so that nothing on your disk is changed
- [ ] It lets the agent read every file of the machine, but write only in `data/`
:::explain
With it, `/pipes.csv` is `data/pipes.csv`, and a path like `/../../etc/hostname` is refused: "Path traversal not allowed". We also
tried `virtual_mode=False`. Then `/pipes.csv` means a file at the top of the machine, which does not exist, and `/etc/hostname`
can be read. An agent that writes files should never have that much room.
:::
:::

:::step{type=deep-dive title="Go deeper: Deep Agents in practice"}
**A limit.** A deep agent may take 9,999 steps, so nothing stops one that goes round in circles. We met one. To repair the sum we gave
the planner a tool that adds up the days of a crew. The sum was then right in all six plans that we got. But the planner had
begun to ask the analyst the same question again and again: the runs needed 9 to 38 model calls instead of 5 or 6, and we stopped
the seventh after 64. A limit is one more argument, `middleware=[ModelCallLimitMiddleware(run_limit=12)]`, from
`langchain.agents.middleware`. After twelve calls the run ends with the message "Model call limits exceeded: run limit (12/12)". It counts
the planner's own calls only. A helper needs its own limit, in its dict, under `"middleware"`.

**Planning tools.** `TodoListMiddleware`, also from LangChain, adds a tool `write_todos`, for agents that should keep a visible list
of their steps. It has a price too: the descriptions of the tools grow by about 40 percent, on every call.

**Other backends.** `StateBackend` is the default: the files live in the graph's state, and each checkpoint saves them.
`StoreBackend` keeps them in a LangGraph store, which all threads share. `CompositeBackend` puts several backends together, each at
its own path.

**Approvals.** `interrupt_on={"write_file": True}` pauses before every write until a person approves it. It is `interrupt` from
chapter 10, so it needs a checkpointer and a thread.
:::

:::step{type=recap}
You can now:

- build a deep agent with files, a helper and permissions;
- keep an agent's files on the disk, inside one folder;
- give a helper the exact tool that its job needs;
- read an agent's document like an engineer: check the sums, look for what is missing, and test every "oldest" and "most".

Next, chapter 23: a research team, built from the parts of this course.

:::photo{src="/lesson-images/langgraph/lg-22-notes.webp" alt="Handwritten notes titled Deep Agents, files, helpers and permissions for long tasks: create_deep_agent gives an agent file tools, subagents it can hand work to, and permissions on what it may touch, and returns an ordinary LangGraph graph; read pipes and crews, task to the data-analyst, the analyst counts with Python, write /plan.md, a person checks it; complaint counts from Python were all right; pipe ages and crew days were wrong, twice; without virtual_mode it could read /etc; a prompt is a request, a permission is a rule" ai="true"}
One page of notes, made with an earlier, smaller model: it got the ages and the days wrong. Today's model gets them right, and
leaves a street out instead. `virtual_mode=True` has become the default since then.
:::
:::

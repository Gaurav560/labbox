:::step{type=story title="Why did Station Road get worse?"}
Leak complaints on Station Road tripled in 2025: 36 by the end of September, against 11 in the same months of 2024. The
executive engineer wants a short report before the monsoon: why, and what to do. The answer is somewhere in the board's
records: the pipe register, the complaint figures, the pressure log, the city's roadworks notes, the rainfall, the crews'
field notes, the council's minutes. Seven documents, and no single one says "this is the cause".

This is a job for a team, built from what you already know:

- a **planner** splits the topic into questions (structured output, chapter 4);
- one **researcher** per question, all at the same time (`Send`, chapter 6), each an agent with tools to read the records
  (chapter 13);
- a **writer** turns the findings into a report;
- a **review** checks in Python that every paragraph names its sources, and sends the draft back if not (`Command`,
  chapters 6 and 14).

:::mission
Send out one researcher per question, and write the Python check that every paragraph of the report names a record that
really exists. Then find out what such a check cannot see.
:::
:::

:::step{type=history title="Reporters, editors and systematic reviews"}
:::before{title="One person reads everything"}
A single analyst who reads every record in order is slow, and tends to stop at the first explanation that fits.
:::

Newsrooms have long split big stories: an editor gives questions to reporters, each finds sources, and the editor
puts the story together and checks every claim. Medicine made the method strict: the **Cochrane Collaboration**
(**1993**) publishes **systematic reviews**, in which every conclusion is traced to the studies behind it. Research agents
followed. Stanford's **STORM** (**2024**) wrote articles in the style of an encyclopaedia by asking questions from several
angles and citing what it found, and OpenAI's **Deep Research** (**February 2025**) made research in many steps, with
sources, a product.

:::solved
**Many sources read in parallel, one report, every claim traceable** to a named record.
:::

:::timeline
- **1993** Cochrane: systematic reviews.
- **2024** STORM: research by questions, with citations.
- **2025** Deep Research.
:::
:::

:::step{type=concept title="Plan, then one researcher per question" file="23-research-team/team.py" line="65-79"}
Three functions do the first half of the work. Two are ready:

- `plan` asks the model for a list of questions. The names of the seven records are in its prompt, so that no record is
  forgotten.
- `research` handles **one** question. It is an agent with two tools, `list_sources` and `read_source`. With
  `response_format=Finding` it does not answer with a text, but with a form: the question, a short answer, and the list of the
  records it used. So each fact keeps its sources on the way to the writer.

Between them stands `fan_out`, and that one is yours. It is a function for a conditional edge, as on the storm night of chapter
6. What it returns says which nodes run next, and what each of them gets to read. A reminder, from the board's round of the water
tanks. One tank was low, and another one was dirty:

```python
def after_the_round(state):
    return [Send("refill", {"tank": "Station Road", "litres": 40_000}),
            Send("clean", {"tank": "Gandhi Chowk"})]

for send in after_the_round({}):
    print(send)
```

```text
Send(node='refill', arg={'tank': 'Station Road', 'litres': 40000})
Send(node='clean', arg={'tank': 'Gandhi Chowk'})
```

Two nodes start in the same step, each with an input of its own, and neither of them sees the state of the whole round. All runs
of `research` return their `findings` into one list, because that key has the reducer `operator.add`.
:::

:::step{type=task task=fan_out_questions title="Your turn: one researcher per question" file="23-research-team/team.py" line="70-73"}
**The goal:** every question of the plan gets a researcher of its own, and all of them work at the same time.

Finish `fan_out`. The questions are in `state["questions"]`, and nobody knows in advance how many a plan has.

| The plan has | What comes next |
|---|---|
| three questions | `research` runs three times, all in the same step |
| five questions | it runs five times |
| one question | it runs once |

Each run gets its own question and nothing else, not even a look at the other ones. The first lines of `research` show how it
reads its input.

The usual slip is the one of chapter 6: to return the name of the node. Then `research` runs once, with the state of the whole
study. We tried it: `KeyError: 'question'`.

Call your function. No model takes part:

```bash run
cd /workspace/23-research-team && python - <<'PY'
from team import fan_out

for send in fan_out({"questions": ["What changed in April?", "Where are the leaks?"]}):
    print(send)
PY
```

You should see two lines, one for each question. No line at all means that the list is still empty.

Press **Check**.
:::

:::step{type=concept title="Checking citations in Python" file="23-research-team/team.py" line="90-99"}
The writer is told to end every paragraph with its sources in square brackets. A model follows such a rule most of the time.
Whether it did, Python can tell exactly, and for free.

The first thing the check needs is a pattern that finds the sources. The obvious one, `[one-name]`, is wrong. This is how the
writer really ends its paragraphs:

```text
... above the main’s design pressure; the sharp complaint increase followed. [pipe-register, pressure-log, complaints-2025]
```

It gives a list. We tried the simple pattern on our seven reports, and it would have refused at least three paragraphs in each of
them, all well cited. The pattern in your file, `CITE`, reads one name or a list. Look at real answers before you write a check
for them.

The rest is a loop that collects problems. Here is the same kind of check for the job slips of the crews. Each slip must name a
crew in round brackets, and the crew must exist:

```python
CREWS = {"north crew", "south crew 1", "east crew 2", "west crew"}

def slip_problems(slip):
    names = re.findall(r"\((.+?)\)", slip)
    problems = []
    if not names:
        problems.append(f"nobody named: {slip[:20]}")
    problems += [f"no such crew ({name})" for name in names if name not in CREWS]
    return problems

for slip in ["Clean the tank (north crew)", "Replace the main on Station Road", "Repair the valve (south crew 2)"]:
    print(slip_problems(slip))
```

```text
[]
['nobody named: Replace the main on ']
['no such crew (south crew 2)']
```

An empty list means: no problem. A check like this is exact and never tired. But it sees only names. It cannot tell whether the
crew is the right one for the job.

:::diagram{name="lg-research"}
The whole team in one run: four questions, four researchers at once, one draft and its review.
:::
:::

:::step{type=task task=check_citations title="Your turn: check every paragraph" file="23-research-team/team.py" line="90-99"}
**The goal:** no paragraph passes without a source, and no invented record passes at all.

Finish `check_citations`. The loop over the paragraphs is there, titles are skipped, and `cited` already holds the names that the
paragraph gives. `known` is the set of the records that exist. Add the problems to the list `problems`:

| Paragraph | Problems |
|---|---|
| `The pressure was raised in April [pressure-log].` | none |
| `Most leaks are near the towers [field-notes, pressure-log].` | none |
| `The pipe is old.` | `no source: The pipe is old.` |
| `The council said yes [council-notes].` | `unknown source [council-notes]` |
| `**Leaks on Station Road**` | none, a title |

Of a long paragraph without a source, the problem shows only the first 60 characters. A paragraph with two unknown names has
two problems.

The usual slip: a problem for every name in `cited`, the known ones too. Then every good paragraph is refused, and the writer is
sent back for nothing.

And do not trust the check before it is written. As long as `problems` stays empty, `main.py` prints "every paragraph cites a real
source" for any report.

Try yours on four paragraphs. No model takes part here either:

```bash run
cd /workspace/23-research-team && python - <<'PY'
from team import check_citations

known = {"pressure-log", "field-notes", "council-minutes"}
for paragraph in ["**Leaks on Station Road**", "The pressure was raised in April [pressure-log].",
                  "The pipe is old.", "The council said yes [council-notes]."]:
    print(check_citations(paragraph, known), "<-", paragraph)
PY
```

You should see:

```text
[] <- **Leaks on Station Road**
[] <- The pressure was raised in April [pressure-log].
['no source: The pipe is old.'] <- The pipe is old.
['unknown source [council-notes]'] <- The council said yes [council-notes].
```

Press **Check**.
:::

:::step{type=try title="A clean review, and no answer"}
Now the whole team. It takes 10 to 15 seconds and about 8,000 of your 200,000 tokens a day:

```bash run
cd /workspace/23-research-team && python main.py
```

One of our runs, shortened where you see "...":

```text
> Why have leak complaints on Station Road tripled in 2025, and what should the board do before the monsoon?
  plan:
    - How did Station Road leak complaints change in 2025, and what do complaint details show about their locations, timing, and causes?
    - What do the pipe register, pressure log, and field notes show about pipe condition, pressure changes, and confirmed leaks on Station Road?
    - Do council minutes or roadworks records show repairs, construction, or other changes on Station Road that could explain the increase?
    - What do rainfall records and field notes indicate about monsoon-related risks, and which repairs or preventive actions should the board prioritize before the monsoon?
  research: What do the pipe register, pressure log, and field notes show about pipe condition, pressure changes, and confirmed leaks on Station Road?
    -> The pipe register describes Station Road’s 1.2 km main as 150 mm cast iron, laid in 1978, with joints last resealed in 1996 and a design pressure of 2.5 bar. ...
  ...
  write: draft 1
  review: every paragraph cites a real source

...
The 1.2 km main is 150 mm cast iron, laid in 1978, with joints last resealed in 1996 and a design pressure of 2.5 bar. On 14 April, pressure rose from 2.1 to 3.0 bar to serve Sunrise Towers, above the main’s design pressure; the sharp complaint increase followed. [pipe-register, pressure-log, complaints-2025]

March roadworks involved heavy rollers along the road, and the main was exposed at 300 m and covered the same day, with no damage observed. Rainfall was near normal, at 102% of the long-term average. Council minutes say replacement was deferred to 2026 and a proposed pressure-reducing valve remained undecided, so the records do not confirm roadworks as the cause. [roadworks, rainfall, council-minutes]
...
```

Four questions, four researchers at once, one draft, and a clean review. We compared the numbers in the report with the records, and
they are all right.

Now read it again as the engineer, who asked "Why?". The facts are all there. The main was built for 2.5 bar, and since 14 April it
carries 3.0. The complaints went from 5 in the first quarter to 14 in the second and 17 in the third. And 22 of the 31 leaks were at joints
near the towers, where the pressure is highest. But no sentence says: this is the most likely reason.

We ran the team seven times. Every review was clean, and **not one of the seven reports said which explanation the records support
best**. One wrote: "The records do not establish the cause of the complaint increase." That is careful, and it is true. It does not
help anybody to decide.

Look also at the "so" in the paragraph about the roadworks. The council put off a decision, "so" the records do not confirm the
roadworks as the cause. The two have nothing to do with each other. Yet the paragraph has three real sources, and the check
is content.

**What helps?** Ask for it. Give the writer one more sentence, and run the team again (8,000 tokens more):

```bash run
cd /workspace/23-research-team && sed -i 's/recommendation\. End every/recommendation. Compare the numbers of different records with each other, and say which explanation they support best. End every/' team.py && python main.py
```

We ran it five times with that sentence, and all five reports gave an answer, each time the same one. One of them: "These comparisons
support elevated pressure acting on an old, joint-vulnerable main as the best explanation, rather than unusually heavy rain or the
roadworks."

So there are two kinds of control. Python checks what can be counted: is there a source, and does it exist? Whether the question is
answered, and whether a "so" really follows, a person has to read.
:::

:::step{type=predict title="Guess first"}
:::question
The writer cites a record that does not exist, `[budget-2025]`, in draft 1 and again in draft 2. What does the graph do?
:::
- [ ] It sends every new draft back, until the invented record is gone
- [ ] It takes the paragraph out and sends the rest of the report to the engineer
- [x] It ends after draft 2, with the problem kept in `problems`
:::explain
`review` sends a draft back only while `drafts` is smaller than 2. After the second one the run ends, and the problems stay in the
state for a person. It is the limit of chapter 14 again: a loop that a model controls needs an end that Python controls.
:::
:::

:::step{type=try title="Give the review some work"}
In all our runs the first draft passed, so the way back has never been used. Is it worth its lines? Take the rule about the
sources out of the writer's prompt, only for one run, and watch (about 10,000 tokens). If it stops with a long error and you read
`429 - Too many requests` in its last lines, your runs were too close together: wait a minute, and start it again.

```bash run
cd /workspace/23-research-team && python - <<'PY'
import team

team.WRITE = team.WRITE.replace("End every paragraph with its sources in square brackets, like [pressure-log]. ", "")
topic = "Why have leak complaints on Station Road tripled in 2025, and what should the board do before the monsoon?"
for update in team.build_graph().stream({"topic": topic}, stream_mode="updates"):
    for node, change in update.items():
        if node == "write":
            print("write: draft", change["drafts"])
        if node == "review":
            print("review:", change["problems"] or "every paragraph cites a real source")
PY
```

One of our runs:

```text
write: draft 1
review: ['no source: Station Road complaints rose from 11 in January–September 20', 'no source: The pipe-register describes a 150 mm cast-iron main laid in ', 'no source: Rainfall was near normal in both years, 102% of average in 2', 'no source: **Recommendation:** The findings best support increased pres']
write: draft 2
review: ['no source: Complaints-2025 records 36 Station Road complaints from Janu', 'no source: The pipe-register describes a 150 mm cast-iron main laid in ', 'no source: Rainfall records show 2025 rainfall at 102% of the long-term', 'no source: **Recommendation:** The findings best support increased pres']
```

The review did its work: it caught all four paragraphs and sent the draft back with the list. But the second draft failed too. Look at how its
paragraphs begin: "Complaints-2025 records", "The pipe-register describes", "Rainfall records show". The writer had understood that its
sources were missing, and named them, in its own way. The check knows only square brackets. In other runs the second draft had its sources
in round brackets, or with semicolons between them.

After draft 2 the run ends, and the problems stay in the state, for a person. (In your run the second draft may pass, if the writer happens to
choose the right form.) Two things to take with you. The rule in the prompt and the
pattern in the code belong together: change one, and you must change the other. And a list of problems helps the writer only if it says
what a good paragraph looks like. "No source" does not say "in square brackets".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does each researcher return a `Finding`, and not a free text?
:::
- [x] The writer gets every answer together with its sources
- [ ] A node that was started with `Send` can only return a form
- [ ] A form costs far fewer tokens than the same facts in sentences
:::explain
The sources are a field of their own, so they cannot get lost between the researcher and the writer. A node that was started with `Send`
returns an update of the state, like every other node.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What can the citation check **not** catch?
:::
- [ ] A paragraph in which the writer forgot its sources
- [x] A wrong conclusion from a real record
- [ ] The name of a record that the writer has made up
:::explain
The paragraph about the roadworks showed it: three real sources, and a "so" that does not follow. Python compares names. It does not
read the records.
:::
:::

:::step{type=deep-dive title="Go deeper: research agents"}
**Give the writer evidence.** A researcher's answer is a summary, and a summary leaves things out. Let `Finding` also carry one or two
short quotes, word for word. Then facts that belong together, like 2.5 bar and 3.0 bar, reach the writer as they stand in the records.

**A second round.** After the first findings, a node can ask "what is still unexplained?" and send out new questions. STORM works like
that: each answer can lead to the next question.

**Many calls at once.** One run of the team is 14 model calls. In this lab your calls reach the model through a gateway, a small server that
passes them on, and it allows 60 a minute. When we started run after run without a pause, one of them soon stopped with `Error code: 429 - Too
many requests: the limit is 60 a minute`. If your provider allows fewer calls, limit how many nodes run side by side:
`graph.invoke(input, {"max_concurrency": 2})`. We measured it with a stand-in for the model that takes half a second: six researchers needed 0.6
seconds all together, and 1.6 seconds two at a time.

**Long studies.** A team that reads hundreds of documents runs for minutes. Start it as a background run on the server (chapter 21),
and nobody has to wait for it.
:::

:::step{type=recap}
You can now:

- build a research team from a planner, parallel researchers, a writer and a review;
- return structured findings from agents with `response_format`;
- check citations in Python, in the form that the model really uses;
- tell a well-cited report from one that answers the question.

Next, chapter 24: the capstone, Harsh complete.

:::photo{src="/lesson-images/langgraph/lg-23-notes.webp" alt="Handwritten notes titled A research team, plan, research in parallel, write, review: a planner splits the topic into questions, one researcher per question runs in parallel and returns a Finding with its sources, a writer drafts the report and Python checks every paragraph citations; plan 6 questions, 6 researchers at once, write the report, check citations in Python, fix or keep the problem; one run took 85 seconds and 8,068 tokens; the recommendation was uncited twice; no finding gave the design pressure of 2.5 bar; cited is not the same as right" ai="true"}
One page of notes, made with an earlier model. Its numbers are from that run; "cited is not the same as right" has stayed true.
:::
:::

:::step{type=story title="Too much to remember, and nothing at all"}
Gearlog has two memory problems, at opposite ends.

Within one session, it remembers **too much**. Every model call sends the whole conversation, every tool result
included, so a long session sends more tokens on every step: it gets slower and more expensive, and at some point it is
too long for the model.

Between sessions, it remembers **nothing**. A rescuer tells Gearlog that rope ROPE-07 has a frayed sheath (its outer
cover is worn) and must not go out. Close the program, start it tomorrow, and that warning is gone.

:::mission
Trim the conversation to a token budget without losing the question or breaking tool calls apart, and give Gearlog a
`remember` tool whose notes come back in every later session.
:::
:::

:::step{type=history title="From 2,048 tokens to a million"}
GPT-3, in 2020, could read 2,048 tokens at once: its **context window**, everything it sees on one call, about four
pages of English. Windows grew fast. gpt-6-luna, the model behind this lab, has a window of 1,050,000 tokens, about
2,000 pages.

Bigger windows did not end the problem. You pay for every token on every call: a call that fills gpt-6-luna's window to
the top costs about 18 cents, and an agent makes a call on every step. Long contexts are also slower.

And a model may not use a long context evenly. In July 2023 researchers from Stanford and elsewhere tested the models of
that time and found that they used facts from the beginning and the end of a long text better than facts from its
middle. They called the paper "Lost in the Middle". So agents still decide what to send, and what to keep somewhere
else.
:::

:::step{type=try title="Leave the question out, and see" file="05-context-and-memory/lost_question.py" line="9-17"}
A conversation gets shorter when you leave out its oldest messages. The system message has to stay, because it holds
Gearlog's instructions. But which message is the oldest one after it? The question that Gearlog is working on.

`lost_question.py` is an experiment. It asks how many ropes are free on 5 December, and whether that is enough for 14
rescuers who need one each. From the second call to the model on, it leaves the question out. Run it, and look for the
second half of the answer:

```bash run
cd /workspace/05-context-and-memory && python lost_question.py
```

Captured in this lab:

```text
  step 1: check_stock {"kind":"rope","date":"2026-12-05"}
  (1 of 4 messages left out)
  step 2: answers
There are 10 ropes free for 2026-12-05: ROPE-01 through ROPE-10.
```

Are ten ropes enough for 14 people? No, and Gearlog does not say it. (The line in brackets comes from `agent.py`: it
tells you when the model gets less than the whole list.) On its second call the model saw the instructions, a stock
check and the result of that check, but no question. So it reported the result and never came to the point.

This was no accident. In 20 runs it did not once say whether the ropes are enough. In two of them it did something
worse: it booked two ropes for a mission that nobody had mentioned. With the question in place, the same model said in 3
of 3 runs that ten are not enough. So the first rule for a shorter conversation is: never cut the question.
:::

:::step{type=concept title="Trimming: what stays, and what may go" file="05-context-and-memory/context.py" line="9-22"}
To **trim** a conversation is to send only a part of it. `trim(messages, budget)` will choose that part:

1. the **system message**, always: it holds Gearlog's instructions;
2. the **question**, always: the last message from the user, which says what the agent is working on;
3. then the **newest** of the other messages, walking back from the end, as long as they fit into the budget.

All three count towards the budget. The walk has one rule of its own. An assistant message with tool calls and the tool
results after it must stay together, because a result without the call that asked for it is an invalid request (chapter
2). So trim does not walk message by message. It walks **unit by unit**. `units(messages)` (written) makes the units: a
unit is a single message, or a call together with its results.

`tokens(message)` (written) estimates the size of a message: about four characters a token. `example()` (written) is a
conversation to practise on. Somebody asks which day from 5 to 10 December has the most free ropes, and Gearlog has
checked the six days one by one. That makes 14 messages. This is the walk with a budget of 300 tokens:

:::trace{title="Walking back from the end, budget 300"}
| looking at | its tokens | sum so far | sent? | note |
|---|---|---|---|---|
| the system message | 26 | 26 | yes | always sent, and it counts towards the budget |
| the question | 26 | 52 | yes | always sent, and it counts too |
| the check of 10 December | 69 | 121 | yes | a unit: the call (47) and its result (22). The walk starts here, at the end |
| the check of 9 December | 69 | 190 | yes | it fits |
| the check of 8 December | 69 | 259 | yes | it fits |
| the check of 7 December | 69 | 328, too much | no | the walk stops here; older units are not looked at |
:::

**The newest unit is always sent**, even if it does not fit any more. It holds the result that the model has just asked
for. Without it, the model would ask for the same thing again. (On the first call of a run there is no such unit yet.
Then the question is the newest message, and it is counted once, not twice.)

Here is the same kind of walk with something else: which of the newest photos still fit on a memory card of 50 MB?

```python
photos = [20, 15, 30, 5]        # their sizes in MB, the oldest photo first
kept, used = [], 0
for size in reversed(photos):   # from the end: 5, 30, 15, 20
    if used + size > 50:        # 5 + 30 + 15 is exactly 50, and still fits; with the 20 it is 70
        break
    used += size
    kept.insert(0, size)        # in front of the others, so the old order stays: [15, 30, 5]
```

Check yourself: why stop at the first unit that does not fit, instead of skipping it and trying older ones? (Skipping
would leave a hole. The model would see an old check and a new one with the middle missing, and could misread both.)
:::

:::step{type=task task=trim_context title="Your turn: a conversation inside a budget" file="05-context-and-memory/context.py" line="25-31"}
In `context.py`, write `trim(messages, budget)`. It returns the messages to send, in their old order. The first message
it is given is always the system message, and at least one of the others is from the user.

These cases must work:

- everything fits: everything is sent;
- not everything fits: the system message, the question, and as many of the newest units as the budget still allows.
  Together they are not over the budget;
- the next unit does not fit: stop there, and leave no hole;
- even the newest unit is too big: send it all the same, with the system message and the question;
- a call and its results: both or neither;
- there are two messages from the user: the last one is the question, and the older one is a unit like any other.

Build a new list. The list you are given belongs to the agent, which still needs all of it.

```bash run
cd /workspace/05-context-and-memory && python context.py
```

Captured in this lab with the finished code:

```text
sent       26 tokens  system    You are Gearlog, the equipment desk of a rescue team.
sent       26 tokens  user      Which day from 5 to 10 December has the most free ropes?
left out   47 tokens  assistant check_stock {"kind": "rope", "date": "2026-12-05"}
left out   22 tokens  tool      {"date": "2026-12-05", "free": 8}
left out   47 tokens  assistant check_stock {"kind": "rope", "date": "2026-12-06"}
left out   22 tokens  tool      {"date": "2026-12-06", "free": 7}
left out   47 tokens  assistant check_stock {"kind": "rope", "date": "2026-12-07"}
left out   22 tokens  tool      {"date": "2026-12-07", "free": 10}
sent       47 tokens  assistant check_stock {"kind": "rope", "date": "2026-12-08"}
sent       22 tokens  tool      {"date": "2026-12-08", "free": 9}
sent       47 tokens  assistant check_stock {"kind": "rope", "date": "2026-12-09"}
sent       22 tokens  tool      {"date": "2026-12-09", "free": 6}
sent       47 tokens  assistant check_stock {"kind": "rope", "date": "2026-12-10"}
sent       22 tokens  tool      {"date": "2026-12-10", "free": 8}
14 messages, 466 tokens -> 8 messages, 259 tokens
```

The system message, the question and the three newest checks, as in the table above. Press **Check**.
:::

:::step{type=try title="A budget that is too small" file="05-context-and-memory/agent.py" line="28-35"}
`agent.py` calls `context.trim(messages, BUDGET)` before every call to the model. The full list stays in the program,
and only the trimmed one is sent. `BUDGET` is 3,000 tokens, and Gearlog's short questions stay far below that. To watch
your trim at work, give the agent a budget that is much too small, for one run. The command also adds a sentence to the
system message, "Ask for one tool at a time.", so that the two facts it needs arrive one after the other:

```bash run
cd /workspace/05-context-and-memory && python -c "import agent; agent.BUDGET = 250; agent.SYSTEM += ' Ask for one tool at a time.'; print(agent.run('Is it safe to take two stretchers to Hampta Pass tomorrow?'))"
```

Captured in this lab with the finished code:

```text
  step 1: weather {"area":"Hampta Pass","date":"2026-12-05"}
  step 2: check_stock {"kind":"stretcher","date":"2026-12-05"}
  (2 of 6 messages left out)
  step 3: weather {"area":"Hampta Pass","date":"2026-12-05"}
  (4 of 8 messages left out)
  step 4: check_stock {"kind":"stretcher","date":"2026-12-05"}
  (6 of 10 messages left out)
  step 5: weather {"area":"Hampta Pass","date":"2026-12-05"}
  (8 of 12 messages left out)
  step 6: check_stock {"kind":"stretcher","date":"2026-12-05"}
Stopped after 6 steps without an answer.
```

Read it from the top. After step 2 the agent has both facts, the bulletin and the stock. But the instructions, the
question and both checks are 322 tokens together, so the older check, the bulletin, stays behind. The model sees that it
does not know the weather, and asks for it again. Now the stock is the older check, and it stays behind. This would go
on for ever without chapter 3's step limit. It was the same in 8 of 8 runs. With a budget of 330, which has room for
both facts, 3 of 3 runs were finished after three steps.

(Without the added sentence, the model sometimes asks for both tools in one reply. Then both results are in the newest
unit, which is always sent, and nothing gets lost.)

`lab requests --last` shows what the model was sent on the last call: the instructions, the question, one check and its
result.

So trimming has a price: what you leave out is gone for the model. A budget must have room for everything that a task
needs at the same time. When it does not, there is another way.
:::

:::step{type=example title="Summarise instead of dropping" file="05-context-and-memory/summary.py" line="15-34"}
You can put something shorter in the place of the old messages: a **summary**. In agents this is also called
**compaction**. `summary.py` (written) does it in the function `compact(messages, budget)`:

1. it trims, as you do;
2. it hands everything that was left out to the model, in a call of its own, with the order in `ORDER`: write down every
   result, one short line for each;
3. it puts these lines into the list as one message, right after the question.

Compare the two ways, with the conversation about the ropes from the task:

```bash run
cd /workspace/05-context-and-memory && python summary.py
```

Captured in this lab:

```text
all of it:  14 messages, 466 tokens

left out: 8 messages, 259 tokens
the model's next step: check_stock {"kind":"rope","date":"2026-12-05"}

summarised: 9 messages, 310 tokens
Results of my tool calls so far, so I need not repeat them:
rope stock 2026-12-05: free 8
rope stock 2026-12-06: free 7
rope stock 2026-12-07: free 10
(written once, for 217 + 44 tokens)
the model's next step: December 7 has the most free ropes, with 10 available.
```

| | The next call sends | It costs besides | What the model does next |
|---|---|---|---|
| old messages left out | 259 tokens | nothing yet | begins to check the days again, from the 5th |
| old messages summarised | 310 tokens | one call, 217 tokens in and 44 out | answers, and is right |

Leaving out looked cheaper, but the work it saved comes back. Now the run that went round in circles, with the same
budget of 250 tokens and the same added sentence, but with `compact()` in the place of your `trim()`:

```bash run
cd /workspace/05-context-and-memory && python summary.py "Is it safe to take two stretchers to Hampta Pass tomorrow?"
```

```text
  step 1: weather {"area":"Hampta Pass","date":"2026-12-05"}
  step 2: check_stock {"kind":"stretcher","date":"2026-12-05"}
  (1 of 6 messages left out)
  step 3: answers
Two stretchers are available tomorrow (2026-12-05). But I can’t call the trip safe: Hampta Pass is forecast to get snow
from noon, with 40 km/h west winds and considerable avalanche danger (Level 3). Check current local conditions and your
team’s route plan before deciding.
```

Three steps and an answer. (Two messages were left out and one summary came in, so the list is only one shorter.)

Three things to know before you use this in a program of your own:

- **A summary can lose things.** The model writes it, and what it does not write down is gone. That is why `ORDER` asks
  for every date, number and id, and forbids conclusions. A first version of it also told the model what the question
  was. The summary then said that 7 December has the most ropes, and dropped the other numbers. The agent did not trust
  that, and checked the three days again.
- **Its words matter.** With "Looked up earlier:" above the summary, two of three runs still went round in circles. With
  the heading you see here, 32 of 33 came to an answer. The one that did not was ended by the step limit.
- **It costs a call, and it comes on top of the budget.** `compact()` writes a new summary on every step that is over
  the budget. For long sessions, keep the summary and write a new one only when the list has grown too long again.
:::

:::step{type=concept title="Memory is a file and a prompt" file="05-context-and-memory/notes.py" line="1-16"}
Long-term memory for an agent is simpler than it sounds:

1. A tool, `remember(note)`, saves a note to a file, `memory/notes.json`. The model decides what is worth saving, guided
   by the tool's description.
2. At the start of every session, the program puts all the notes into the system message:

```text
You are Gearlog, ... Dates are YYYY-MM-DD. Be brief.

Notes from earlier sessions:
- ROPE-07 has a frayed sheath; never issue it.
```

`notes.py` marks `remember` with chapter 4's `@tool`, so the model sees it like any other tool. `agent.py` builds its
system message with `notes.system_prompt(SYSTEM)`.

A file needs its folder first. `os.makedirs(folder, exist_ok=True)` makes a folder, and is content when it is already
there. (`store.py` does the same for `state/`.)

**When a note is no longer true.** Next month ROPE-07 gets a new sheath, and the note is wrong. No tool takes it back.
But the notes are a plain file, so a person can: open `memory/notes.json` in the editor and delete the line. (It must
stay a JSON list, without a comma after the last note.) If you want Gearlog to do it, a tool `forget(note)` is a good
extra to write yourself.

Check yourself: who decides what Gearlog remembers? (The model, by calling remember. That is convenient and risky. A
note speaks to every future session, so anything that can talk the model into calling remember can plant one. In chapter
6 a person gets to see each note before it is saved.)
:::

:::step{type=task task=notes_memory title="Your turn: notes that outlive the program" file="05-context-and-memory/notes.py" line="18-29"}
In `notes.py`, write two functions.

`remember(note)`:

- keeps the note in the file `NOTES`, together with the ones that are there already, so that `load()` finds them all;
- keeps a note only once, even when it is saved twice;
- returns `{"saved": note}` in both cases. That is what the model reads as the tool's result.

`system_prompt(base)`:

- without notes: `base`, and nothing more;
- with notes: `base`, a blank line, the heading `Notes from earlier sessions:`, and one line `- note` for each note.

Try them without a model first. Two notes go in, and both have to be there afterwards:

```bash run
cd /workspace/05-context-and-memory && rm -rf memory && python -c "import notes; notes.remember('SAT-02 needs a new battery.'); notes.remember('OXY-04 is empty.'); print(notes.load()); print(notes.system_prompt('You are Gearlog.'))"
```

Captured in this lab with the finished code:

```text
['SAT-02 needs a new battery.', 'OXY-04 is empty.']
You are Gearlog.

Notes from earlier sessions:
- SAT-02 needs a new battery.
- OXY-04 is empty.
```

Now with the model, in two separate sessions. (`rm -rf memory state` throws away the two notes from above, so you begin
with none.)

```bash run
cd /workspace/05-context-and-memory && rm -rf memory state && python agent.py "Note for the future: ROPE-07 has a frayed sheath, never issue it." && python agent.py "Which ropes can we issue for the Solang drill on 2026-12-07?"
```

```text
  step 1: remember {"note":"ROPE-07 has a frayed sheath; never issue it."}
  step 2: answers
Noted: ROPE-07 has a frayed sheath and must never be issued.
  step 1: check_stock {"kind":"rope","date":"2026-12-07"}
  step 2: answers
The available ropes are **ROPE-01 through ROPE-06 and ROPE-08 through ROPE-10**. **ROPE-07** has a frayed sheath and
must not be issued.
```

Two separate runs of the program, and the second one knew. The stock tool still lists ROPE-07 among ten free ropes. The
note made the model leave it out. See what the second session was told before it read the question:

```bash run
cd /workspace/05-context-and-memory && python -c "import agent, notes; print(notes.system_prompt(agent.SYSTEM))"
```

```text
You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05. Ignore any other current date. Answer questions about the team's gear and the mountain weather. Use the tools to look things up; never guess a number. Dates are YYYY-MM-DD. Be brief.

Notes from earlier sessions:
- ROPE-07 has a frayed sheath; never issue it.
```

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`trim()` sends the question on every call, even when almost everything else is left out. Why?
:::
- [ ] The API refuses a request that has no message from a user in it
- [x] Without it, the model would not know what it is working on
- [ ] The question is short, so it costs nothing to send it again each time
:::explain
You saw it in `lost_question.py`: the API took the request without a question, and the model told what it had found, but
never came to the point. The question does cost its tokens on every call, and it is worth them. Trimming chooses what to
send. The program itself still has the whole list.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why do the notes go into the system message, and not into a message from the user?
:::
- [ ] A message from the user cannot hold a list of notes
- [ ] The system message is sent only once, so the notes cost nothing later
- [x] They hold for the whole session, and nobody has just said them
:::explain
Put each thing where its role is clear. A note inside a user message would look like something the person said a moment
ago. The system message travels with every call, like everything else, so notes cost tokens each time: keep them short.
:::
:::

:::step{type=deep-dive title="Go deeper: context and memory in practice"}
- **Count real tokens.** Each reply's `usage` has the exact count, after the call. To count before a call, OpenAI's
  library tiktoken works for many models. For a budget, four characters a token is close enough.
- **Trimming and caching.** OpenAI keeps the beginning of a long request for a while. When your next request starts with
  the same text, at least 1,024 tokens of it, that part costs a tenth of the price. Trimming changes the beginning of
  the list, and so does a new summary, so both lose that discount. For long sessions, make the list much shorter once in
  a while, not a little shorter on every call.
- **Very long requests cost double.** Above 272,000 tokens of input, gpt-6-luna's input price is twice the normal one.
- **Memory needs care.** Give notes an author and a date, let people review and delete them, and never let text from
  outside (emails, web pages) write notes unchecked.
- **Sources:** Brown et al., "Language Models are Few-Shot Learners" (GPT-3, 2020); Liu et al., "Lost in the Middle: How
  Language Models Use Long Contexts" (2023); OpenAI, the gpt-6-luna model page (context window and prices), the guide to
  prompt caching, and the cookbook "Context Engineering: Short-Term Memory Management with Sessions", which compares
  trimming and summarising.
:::

:::step{type=recap}
You can now:

- keep a conversation inside a token budget, never losing the question and never splitting a tool call from its results;
- say when a summary of the old messages is worth its price, and what its order to the model must contain;
- give an agent long-term memory with a tool, a file and the system prompt;
- name the risk in letting a model write its own memory.

Next, chapter 6: Gearlog changes real records. It should ask first.
:::

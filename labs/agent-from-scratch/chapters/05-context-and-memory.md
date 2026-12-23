:::step{type=story title="Too much to remember, and nothing at all"}
Gearlog has two memory problems, at opposite ends.

Within one session, it remembers **too much**. Every model call sends the whole conversation, every tool result
included, so a long session sends more tokens on every step: it gets slower and more expensive, and at some point it is
too long for the model.

Between sessions, it remembers **nothing**. A rescuer tells Gearlog that rope ROPE-07 has a frayed sheath (its outer
cover is worn) and must not go out. Close the program, start it tomorrow, and that warning is gone.

:::mission
Trim the conversation to a token budget without breaking tool calls apart, and give Gearlog a `remember` tool whose
notes come back in every later session.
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

:::step{type=concept title="Trimming without breaking pairs" file="05-context-and-memory/context.py" line="1-23"}
To **trim** a conversation is to send only a part of it. `trim(messages, budget)` will choose that part:

1. the **system message**, always, because it holds Gearlog's instructions;
2. then the **newest** messages that fit into the budget, walking back from the end.

One rule makes it subtle. An assistant message with tool calls and the tool results after it must stay together, because
a result without the call that asked for it is an invalid request (chapter 2). So trim does not walk message by message.
It walks **unit by unit**. `units(messages)` (written) makes the units: a unit is a single message, or a call together
with its results.

`tokens(message)` (written) estimates the size of a message: about four characters a token. Here is the walk for the
example at the end of `context.py`, a conversation of 21 messages with a budget of 400 tokens:

:::trace{title="Walking back from the end, budget 400"}
| looking at | its tokens | sum so far | sent? | note |
|---|---|---|---|---|
| the system message | 16 | 16 | yes | always kept, and it counts towards the budget |
| message 19 | 65 | 81 | yes | the newest message: the walk starts at the end |
| message 18 | 65 | 146 | yes | it fits |
| message 17 | 65 | 211 | yes | it fits |
| message 16 | 65 | 276 | yes | it fits |
| message 15 | 65 | 341 | yes | it fits |
| message 14 | 65 | 406, too much | no | the walk stops here; older messages are not looked at |
:::

The newest unit is always sent, even if it is over the budget all by itself. Without it, the model would not see the
question.

`agent.py` now sends `context.trim(messages, BUDGET)` on every call, with a `BUDGET` of 3,000 tokens. The full list
stays in the program, so nothing is lost for later steps.

Check yourself: why stop at the first unit that does not fit, instead of skipping it and trying older ones? (Skipping
would leave a hole. The model would see an old message and a new one with the middle missing, and could misread both.)
:::

:::step{type=task task=trim_context title="Your turn: a conversation inside a budget" file="05-context-and-memory/context.py" line="25-30"}
In `context.py`, write `trim(messages, budget)`. It returns the messages to send, in their old order. The first message
it is given is always the system message.

These cases must work:

- everything fits: everything is sent;
- not everything fits: the system message, and as many of the newest units as the budget allows. Together they are not
  over the budget;
- the next unit does not fit: stop there, and leave no hole;
- even the newest unit alone is too big: send it all the same;
- a call and its results: both or neither.

Build a new list. The list you are given belongs to the agent, which still needs all of it.

```bash run
cd /workspace/05-context-and-memory && python context.py
```

Captured in this lab with the finished code:

```text
21 messages, 1316 tokens -> 6 messages, 341 tokens
```

The system message and the five newest messages, as in the table above. Press **Check**.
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

Check yourself: who decides what Gearlog remembers? (The model, by calling remember. That is convenient and risky. A
note speaks to every future session, so anything that can talk the model into calling remember can plant one.)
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

```bash run
cd /workspace/05-context-and-memory && rm -rf memory state && python agent.py "Note for the future: ROPE-07 has a frayed sheath, never issue it." && python agent.py "Which ropes can we issue for the Solang drill on 2026-12-07?"
```

Captured in this lab with the finished code:

```text
  step 1: remember {"note":"ROPE-07 has a frayed sheath; never issue it."}
  step 2: answers
Noted: ROPE-07 has a frayed sheath and must never be issued.
  step 1: check_stock {"kind":"rope","date":"2026-12-07"}
  step 2: answers
There are 9 ropes available to issue for the Solang drill on 2026-12-07: ROPE-01 through ROPE-06 and ROPE-08 through
ROPE-10. ROPE-07 has a frayed sheath and must not be issued.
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
After trimming, the model no longer sees the first question of a long session. Is that question lost?
:::
- [ ] Yes: trim() takes it out of the conversation to make room for new ones
- [x] No: the program still has the whole list, and only sends less of it
- [ ] No: the model has read it on an earlier call and still remembers it
:::explain
Trimming chooses what to send, not what to keep. The model remembers nothing by itself (chapter 1), so what is not sent
is not there for it. A summary of the dropped messages is a common next step.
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
  the list, so it loses that discount. For long sessions, trim seldom and by a lot, not a little on every call.
- **Very long requests cost double.** Above 272,000 tokens of input, gpt-6-luna's input price is twice the normal one.
- **Summarise instead of dropping.** Replace old messages with a summary written by the model when the details matter
  later.
- **Memory needs care.** Give notes an author and a date, let people review and delete them, and never let text from
  outside (emails, web pages) write notes unchecked.
- **Sources:** Brown et al., "Language Models are Few-Shot Learners" (GPT-3, 2020); Liu et al., "Lost in the Middle: How
  Language Models Use Long Contexts" (2023); OpenAI, the gpt-6-luna model page (context window and prices) and the guide
  to prompt caching.
:::

:::step{type=recap}
You can now:

- keep a conversation inside a token budget, never splitting a tool call from its results;
- give an agent long-term memory with a tool, a file and the system prompt;
- name the risk in letting a model write its own memory.

Next, chapter 6: Gearlog changes real records. It should ask first.
:::

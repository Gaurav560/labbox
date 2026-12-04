:::step{type=story title="Too much to remember, and nothing at all"}
Gearlog has two memory problems, at opposite ends.

Within one session, it remembers **too much**. Every model call sends the whole conversation, every tool result
included, so a long session sends more tokens on every step: it gets slower, dearer, and at some point too long for the
model at all.

Between sessions, it remembers **nothing**. A rescuer tells Gearlog that rope ROPE-07 has a frayed sheath and must not
go out. Close the program, start it tomorrow, and that warning is gone.

:::mission
Trim the conversation to a token budget without breaking tool calls apart, and give Gearlog a `remember` tool whose notes
come back in every later session.
:::
:::

:::step{type=history title="From 2,048 tokens to a book"}
GPT-3, in 2020, could read 2,048 tokens at once: its **context window**, everything it sees on one call, about four pages
of English. Every agent then was a careful juggling act. Windows grew fast: gpt-4o-mini, the model behind this lab, reads
128,000 tokens, a short book.

Bigger windows did not end the problem. Every token is paid for on every call, long contexts are slower, and models pay
less attention to the middle of a very long context than to its start and end. So agents still decide what to send,
and what to keep somewhere else.
:::

:::step{type=concept title="Trimming without breaking pairs" file="05-context-and-memory/context.py" line="1-23"}
`tokens(message)` (written) estimates a message's size: about four characters a token. `trim(messages, budget)` keeps:

1. the **system message**, always (it holds Gearlog's instructions);
2. then the **newest** messages that fit in the budget, walking back from the end.

One rule makes it subtle: an assistant message with tool calls and the tool results after it must stay together. A
tool result without the call that asked for it is an invalid request (chapter 2). `units(messages)` (written) groups
them: each unit is a single message, or a call with its results.

So trim walks back **unit by unit**, stops at the first unit that does not fit, and always keeps the newest unit even
if it alone is over budget (without it the model would not see the question).

`agent.py` now sends `context.trim(messages, BUDGET)` on every call, with `BUDGET = 3000` tokens; the full list stays in
memory, so nothing is lost for later steps.

Check yourself: why stop at the first unit that does not fit, instead of skipping it and trying older ones? (Skipping
would leave a hole: the model would see an old turn and a new one with the middle missing, and misread both.)
:::

:::step{type=task task=trim_context title="Your turn: a conversation inside a budget" file="05-context-and-memory/context.py" line="25-30"}
In `context.py`, write `trim(messages, budget)` as described.

```bash run
cd /workspace/05-context-and-memory && python context.py
```

Captured in this lab with the finished code:

```text
21 messages, 1316 tokens -> 6 messages, 341 tokens
```

The system message plus the five newest messages fit in 400 tokens. Press **Check**.
:::

:::step{type=concept title="Memory is a file and a prompt" file="05-context-and-memory/notes.py" line="1-16"}
Long-term memory for an agent is simpler than it sounds:

1. A tool, `remember(note)`, that saves a note to a file (`memory/notes.json`). The model decides what is worth saving,
   guided by the tool's description.
2. At the start of every session, the notes go into the system prompt:

```text
You are Gearlog, ... Be brief.

Notes from earlier sessions:
- ROPE-07 has a frayed sheath, never issue it.
```

`notes.py` registers `remember` with chapter 4's `@tool`, so the model sees it like any other tool, and `agent.py` builds
its system message with `notes.system_prompt(SYSTEM)`.

Check yourself: who decides what Gearlog remembers? (The model, by calling remember. That is convenient and risky: a
note is an instruction to every future session, so anything that can make the model call remember can plant one.)
:::

:::step{type=task task=notes_memory title="Your turn: notes that outlive the program" file="05-context-and-memory/notes.py" line="18-30"}
In `notes.py`, write `remember(note)` (add it once, save the list as JSON, make the folder first, return
`{"saved": note}`) and `system_prompt(base)` (base unchanged when there are no notes; otherwise a blank line, the heading
and one `- note` line each).

```bash run
cd /workspace/05-context-and-memory && rm -rf memory state && python agent.py "Note for the future: ROPE-07 has a frayed sheath, never issue it." && python agent.py "Which ropes can we issue for the Solang drill on 2026-12-07?"
```

Captured in this lab with the finished code:

```text
  step 1: remember {"note":"ROPE-07 has a frayed sheath, never issue it."}
  step 2: answers
Noted: ROPE-07 has a frayed sheath and will not be issued.
  step 1: check_stock {"kind":"rope","date":"2026-12-07"}
  step 2: answers
For the Solang drill on 2026-12-07, the following ropes can be issued: ROPE-01, ROPE-02, ROPE-03, ROPE-04, ROPE-05,
ROPE-06, ROPE-08, ROPE-09, and ROPE-10. Note that ROPE-07 has a frayed sheath and should not be issued.
```

Two separate runs of the program: the second one knew. The stock tool still lists ROPE-07 as free, and the note made
the model leave it out. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
After trimming, the model no longer sees the first question of a long session. What else is still true?
:::
- [ ] The answers to it are lost for ever
- [x] The full conversation is still in the program's list; only what is sent on this call is shorter
- [ ] The model remembers it anyway
:::explain
Trimming chooses what to send, not what to keep. A summary of the dropped turns is a common next step.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why do notes go into the system prompt rather than into a user message?
:::
- [ ] User messages cannot hold lists
- [x] They are standing facts for the whole session, like the instructions, and should not look like something the person just said
- [ ] System prompts are free
:::explain
Put each thing where its role is clear. Everything still costs tokens on every call, so keep notes short.
:::
:::

:::step{type=deep-dive title="Go deeper: context and memory in practice"}
- **Count real tokens.** tiktoken counts exactly for OpenAI models; four characters a token is fine for a budget.
- **Summarise instead of dropping.** Replace old turns with a model-written summary when the details matter later.
- **Memory needs care.** Give notes an author and a date, let people review and delete them, and never let text from
  outside (emails, web pages) write notes unchecked.
- **Sources:** Brown et al., "Language Models are Few-Shot Learners" (GPT-3, 2020); Liu et al., "Lost in the Middle: How
  Language Models Use Long Contexts" (2023); OpenAI model documentation (gpt-4o-mini context window).
:::

:::step{type=recap}
You can now:

- keep a conversation inside a token budget, never splitting a tool call from its results;
- give an agent long-term memory with a tool, a file and the system prompt;
- name the risk in letting a model write its own memory.

Next, chapter 6: Gearlog changes real records. It should ask first.
:::

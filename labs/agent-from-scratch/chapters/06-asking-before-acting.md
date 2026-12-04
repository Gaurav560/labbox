:::step{type=story title="The model asked, so it ran"}
Today, when the model asks for `reserve_gear`, it runs. The model is usually right, and sometimes it is not: it
misreads a date, reserves the wrong kind, or follows a sentence it should not have obeyed. Reading tools can be wrong
harmlessly; **writing** tools change the team's records, and a stretcher booked for the wrong day is missing when a call
comes in.

So Gearlog will ask a person before every write, and it will have a dry-run mode that shows what it would do and does
nothing.

:::mission
Put a gate in front of every tool that writes: a person confirms each call, a no is reported to the model in words it will
respect, and a dry run writes nothing.
:::
:::

:::step{type=history title="The checklist"}
On 30 October 1935 the US Army Air Corps tested Boeing's Model 299, the most advanced bomber of its day, at Wright Field
in Ohio. It climbed, stalled and crashed; both pilots died. The cause was not the aircraft: the crew had taken off with
the elevator lock, a device that holds the controls still on the ground, still engaged. The plane had too many steps for
memory alone.

:::photo{src="/lesson-images/agent-from-scratch/boeing-299-crash.webp" alt="The burnt wreck of a large four-engined aircraft lying in a grass field, its tail still upright" credit="U.S. Air Force" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Boeing_Model_299_crash.jpg"}
The wreck of the Boeing Model 299 at Wright Field, 30 October 1935.
:::

The answer was a short card for the pilots: check these items before taking off. The aircraft went on to fly as the
B-17, and checklists spread to every cockpit and operating theatre. A confirmation step in an agent is the same idea: a
pause, before the action that cannot be undone, where a person looks.
:::

:::step{type=concept title="A gate in front of writes" file="06-asking-before-acting/guard.py" line="1-17"}
`tools.py` now has a fourth tool, `log_callout(area, summary)`, and a set `WRITES = {"reserve_gear", "log_callout"}`: the
tools that change records.

`guard.gate(name, arguments, confirm, dry_run)` is called before every tool call in `agent.py`. It returns `None` to let
the call run, or a JSON text to use **instead of** running it:

| Situation | What gate returns |
|---|---|
| a reading tool | `None`: run it, no question |
| dry run | `{"dry_run": true, "would_call": ..., "arguments": ..., "note": ...}`: nothing written |
| `confirm` says yes | `None`: run it |
| `confirm` says no, or there is no confirm function | `{"error": "not done: the quartermaster said no to ... Do not try again; tell the person it was not done."}` |

`confirm(name, args)` is any function that returns True or False. On the command line it is `agent.ask`, which prints the
call and waits for y or n (and treats the end of input as a no). With **no** confirm function, the answer is no: an agent
that writes must be given permission explicitly.

The words in these results matter. They are the model's only view of what happened, so they also tell it what to do next.
:::

:::step{type=task task=confirm_writes title="Your turn: no yes, no write" file="06-asking-before-acting/guard.py" line="18-27"}
In `guard.py`, finish `gate()`: for a tool in WRITES, ask `confirm(name, parsed(arguments))`; no confirm function or a no
returns the error as JSON text; a yes returns None. (Leave the dry run for the next task.)

```bash run
cd /workspace/06-asking-before-acting && rm -rf state && echo n | python agent.py "Reserve two ropes for the Solang drill on 2026-12-07."
```

Captured in this lab with the finished code:

```text
  step 1: reserve_gear {"kind":"rope","count":2,"date":"2026-12-07","mission":"Solang drill"}
Gearlog wants to reserve_gear {'kind': 'rope', 'count': 2, 'date': '2026-12-07', 'mission': 'Solang drill'}. Allow? [y/N]
  step 2: answers
The reservation for two ropes for the Solang drill on 2026-12-07 was not done as the quartermaster said no.
```

A real lesson from building this chapter: the first version of the error said only "not done: the quartermaster did not
confirm reserve_gear". The model read that as a problem to work around: it checked the stock and **asked for the same
reservation again**. Adding "Do not try again; tell the person it was not done." fixed it. With `echo y` the two ropes
are reserved (ROPE-01 and ROPE-02). Press **Check**.
:::

:::step{type=task task=dry_run title="Your turn: a dry run" file="06-asking-before-acting/guard.py" line="18-27"}
Before asking anyone, when `dry_run` is true, return `{"dry_run": True, "would_call": name, "arguments": parsed(arguments),
"note": "a dry run: nothing was written. Tell the person what would have been done."}` as JSON text.

```bash run
cd /workspace/06-asking-before-acting && rm -rf state && python -c "import agent; print(agent.run('Book every free stretcher for tomorrow for the Hampta Pass sweep.', dry_run=True))"; ls state || echo "nothing written"
```

Captured in this lab, first without the note:

```text
  step 1: check_stock {"kind":"stretcher","date":"2026-12-05"}
  step 2: reserve_gear {"kind":"stretcher","count":2,"date":"2026-12-05","mission":"Hampta Pass sweep"}
  step 3: answers
I found 2 free stretchers for tomorrow (IDs: STR-02, STR-03). However, the reservation process is currently in a dry run
state and cannot be completed. Please check the system or try again later.
```

"Try again later" sends the person away for nothing. With the note, the same run ends: "the reservation was a dry run,
meaning nothing was actually booked. Please confirm if you'd like me to proceed with the reservation." Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a missing confirm function mean no, rather than yes?
:::
- [ ] It is faster
- [x] A safe default: code that forgets to pass a confirm function should fail closed, not write freely
- [ ] Python requires it
:::explain
Fail closed. A test or a script that should write must say so explicitly (chapter 8's --yes).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The gate is in your code, not in the system prompt ("always ask before reserving"). Why?
:::
- [ ] Prompts are too long
- [x] A prompt is a request the model may not follow; code in front of the tool runs every time
- [ ] The model cannot read system prompts
:::explain
Put rules that must hold in code. The model asked for a second reservation after a no, which a prompt alone would not
have stopped.
:::
:::

:::step{type=deep-dive title="Go deeper: human approval in practice"}
- **Approve the right things.** Asking for every call trains people to press y without reading. Ask only for writes, and
  show what will change in plain words.
- **Least privilege.** Give each task only the tools it needs: a question about the weather needs no reserve_gear at all.
- **Undo.** Where possible, make writes reversible (draft first, confirm later) so a mistake costs little.
- **Sources:** Gawande, *The Checklist Manifesto* (2009); US Air Force, history of the Model 299 and B-17.
:::

:::step{type=recap}
You can now:

- gate every writing tool behind a person's confirmation, failing closed;
- run an agent in dry-run mode that writes nothing;
- write tool results that steer the model's next move.

Next, chapter 7: see every step, and test the loop without a model.
:::

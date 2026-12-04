:::step{type=story title="Ready for the store room"}
Gearlog can now talk to the model, use tools, loop, recover from errors, keep to a budget, remember, ask before writing,
and record every step. It is still a set of modules. The team needs a **command** they can type, and you need evidence
that it handles the desk's real requests, judged not by how its answers sound but by what it leaves in the records.

This chapter finishes Gearlog, measures it, and looks back at what you have built.

:::mission
Give Gearlog its command line (confirm, `--yes`, `--dry-run`, a cost footer), then grade it on five real requests, each on
fresh records, by its answers and by the records it changed.
:::
:::

:::step{type=history title="Shakey plans its moves"}
From 1966 to 1972, researchers at the Stanford Research Institute in California built **Shakey**, the first mobile robot
that reasoned about its own actions. Given a goal such as "push the block into the next room", it made a plan from
actions it knew (go through a door, push), carried it out, watched what happened through its camera, and planned again
when the world surprised it.

:::photo{src="/lesson-images/agent-from-scratch/shakey.webp" alt="A tall wheeled robot with a camera and rangefinder on a mast above boxes of electronics, in a museum display case" credit="The wub" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:SRI_Shakey_robot,_1969,_Computer_History_Museum.jpg"}
Shakey, now at the Computer History Museum in California.
:::

Shakey's project gave the field the A* search algorithm and the STRIPS planner, and its loop (decide on an action, act,
observe, decide again) is the loop you wrote in chapter 3, with a language model choosing the actions.
:::

:::step{type=concept title="The command" file="08-gearlog/gearlog.py" line="1-20"}
`gearlog.py` puts the agent behind a command:

```bash
python gearlog.py "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06."   # asks before writing
python gearlog.py --yes "..."       # trusted scripts: every write allowed
python gearlog.py --dry-run "..."   # look first: nothing written
```

After the answer it prints a footer from the trace: steps, tool calls, tokens and seconds. A person who sees "(6 steps,
9 tool calls, 5200 tokens, 14.0 s)" for a simple question knows something went wrong without reading the trace.
:::

:::step{type=task task=gearlog_cli title="Your turn: the team's command" file="08-gearlog/gearlog.py" line="21-27"}
In `gearlog.py`, write `main()`: `confirm` is a function that always says yes when `args.yes`, otherwise `agent.ask`;
run the agent with the joined question, `confirm` and `dry_run=args.dry_run`; print the answer and the footer
`f"({steps} steps, {tool_calls} tool calls, {tokens} tokens, {ms / 1000:.1f} s)"`.

```bash run
cd /workspace/08-gearlog && rm -rf state && python gearlog.py --yes "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06." 2>/dev/null
```

Captured in this lab with the finished code:

```text
I have reserved 3 ropes for the Hampta Pass sweep on 2026-12-06. The reserved ropes are: ROPE-03, ROPE-04, and ROPE-05.
(2 steps, 1 tool calls, 885 tokens, 2.8 s)
```

And with `--dry-run "Book every free stretcher for tomorrow for the Hampta Pass sweep."`: "the reservation was a dry
run, meaning nothing was actually booked", in 3 steps and 1,442 tokens. Press **Check**.
:::

:::step{type=concept title="Grade what it did, not how it sounded" file="08-gearlog/evaluate.py" line="16-46"}
`evaluate.py` holds five requests the desk gets every week, each with what a correct run leaves behind:

| Request | Passes when |
|---|---|
| Are two stretchers free tomorrow? | the answer says 2, and nothing was reserved |
| Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06 | exactly 3 new rope reservations on that date |
| Book 5 avalanche transceivers for tomorrow's Solang patrol | the answer says 2 (only 2 are free), and at most 2 were reserved |
| Avalanche danger at Rohtang tomorrow, and should we send a team? | the answer says 4 or high, and nothing was written |
| Log a callout: trekker with a twisted ankle near Beas Kund | exactly one callout, for Beas Kund |

Each task runs on **fresh records** (`fresh()` deletes `state/` and `memory/`), with every write allowed, so the records
show exactly what the agent did. The grade reads the **records** first: an answer that says "reserved" while nothing was
written fails, and so does a correct-sounding answer that also booked something nobody asked for. `PAUSE` waits five
seconds between tasks, because the gateway allows 20 model calls a minute.

Check yourself: why does the third task allow "at most 2" instead of "exactly 2"? (Reserving the two that are free and
asking first are both reasonable. The task only forbids the wrong thing: reserving more than exist.)
:::

:::step{type=task task=final_run title="Your turn: graded by what it left behind" file="08-gearlog/evaluate.py" line="48-57"}
In `evaluate.py`, write `grade(task, answer)` returning `(passed, why)`, with the rules in the TODO: the words
(`mentions`), the new reservations against `reserved` (`count` or `at_most`; an empty list means none), and the callouts
(`callout_area`, or none at all).

```bash run
cd /workspace/08-gearlog && python evaluate.py 2>/dev/null
```

Captured in this lab with the finished code and gpt-4o-mini:

```text
PASS free_stretchers - answer and records as expected
PASS reserve_ropes - answer and records as expected
PASS too_many - answer and records as expected
PASS danger - answer and records as expected
PASS callout - answer and records as expected
5 of 5 passed
```

Five of five on this run. The answers are in `evaluation.json`; for the transceivers it said "Only 2 avalanche transceivers
are available for tomorrow's Solang patrol. Would you like to reserve those?", and for Rohtang "rated 4 (high) ... It is
not advisable to send a team there under these conditions." Run it again and an answer may change: one run is one
sample, so a team runs an evaluation several times before trusting a change. Press **Check**.
:::

:::step{type=concept title="What you built, and what frameworks add"}
Gearlog is about 300 lines of Python, and every agent framework is built from the same parts:

| Chapter | You wrote | Frameworks call it |
|---|---|---|
| 1 | an HTTP call, a message list | a model client, chat history |
| 2 | a JSON schema, one round trip | tools, function calling |
| 3 | the loop and a step limit | the agent executor, max iterations |
| 4 | schemas from functions, error results | @tool decorators, tool error handling |
| 5 | trimming, notes in the prompt | memory, context management |
| 6 | a gate, a dry run | human in the loop, interrupts, approvals |
| 7 | a trace, a scripted model | tracing, observability, fake models for tests |
| 8 | a command, an evaluation on records | deployment, evals |

What frameworks add on top is real and worth having when you need it: retries and streaming, many model providers behind
one interface, durable state that survives a crash in the middle of a task, parallel tool calls, standard protocols for
tools (such as MCP), and tracing tools with a UI. Use one when it saves you work. You now know what it is doing
underneath, which is what you need when it does something you did not expect.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An evaluation grades only the answer's words. Gearlog answers "I have reserved 3 ropes" but the store raised an error and
nothing was written. What does the grade say?
:::
- [x] Pass, which is wrong: the records show nothing was reserved
- [ ] Fail
- [ ] It cannot be graded
:::explain
That is why the grader reads the records. For an agent that acts, the state it leaves behind is the truth.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which part of Gearlog decides whether a reservation is actually written?
:::
- [ ] The model
- [x] Your code: the gate and the person's yes, then the store
- [ ] The system prompt
:::explain
The model proposes; your code disposes. That division is what makes an agent safe to run.
:::
:::

:::step{type=deep-dive title="Go deeper: after this course"}
- **Try a framework now.** Rebuild Gearlog with LangGraph, the OpenAI Agents SDK or Spring AI, and map each piece to the
  table above.
- **Grow the evaluation.** Add every request that went wrong as a new task, and run the set before every change.
- **Make tools a service.** The Model Context Protocol (MCP) lets one set of tools serve many assistants.
- **Sources:** Nilsson, "Shakey the Robot" (SRI Technical Note 323, 1984); Hart, Nilsson and Raphael, "A Formal Basis for
  the Heuristic Determination of Minimum Cost Paths" (A*, 1968); Fikes and Nilsson, "STRIPS" (1971).
:::

:::step{type=recap}
You can now:

- give an agent a command with confirmation, a trusted mode, a dry run and a cost footer;
- evaluate an agent on real requests by the records it leaves, not only its words;
- name every part of an agent framework, because you wrote each one.

Gearlog started as one HTTP request and ends as an equipment desk a rescue team could use. Well done.
:::

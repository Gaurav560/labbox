:::step{type=story title="Questions that need two looks"}
"Is it safe to take two stretchers to Hampta Pass tomorrow?" needs two facts: are two stretchers free, and what does
tomorrow's avalanche bulletin say? Chapter 2's `answer_once` allows one round of tools. A real question can take one, two
or five, and only the model knows, as it goes, what it needs next.

So the program keeps going: call the model, run whatever it asks for, send the results, call it again, until it answers.
That loop **is** an agent. Everything else in this course is about making it safe, cheap and testable.

:::mission
Turn the single round into a loop that runs until the model answers, and give it a step limit so a stuck model cannot run
for ever.
:::
:::

:::step{type=history title="Reason, then act"}
In October 2022, before tool calling existed in any API, Shunyu Yao and colleagues at Princeton and Google published
**ReAct** ("Synergizing Reasoning and Acting in Language Models"). Their prompt had the model alternate between a
*thought*, an *action* (such as searching Wikipedia) and the *observation* that came back, again and again, until it could
answer. It beat models that only reasoned or only acted on question-answering and decision-making benchmarks.

Today's agents are that pattern with structured tool calls: the reply is the action, the tool result is the observation,
and the loop around them is a few lines of your code.
:::

:::step{type=concept title="The loop, in full" file="03-the-loop/agent.py" line="1-23"}
`agent.py` has a second tool now: `weather(area, date)`, the mountain bulletin with its avalanche danger level (1 low to 5
very high). The loop:

```text
messages = [system, task]
repeat:
    reply = chat(messages, tools)
    no tool calls?  -> return reply's content        (the answer)
    append reply (with its tool calls)
    for each call: append a tool message with its result
```

Two things to notice:

- **Several calls in one reply.** A model can ask for two or more tools at once when they do not depend on each other.
  Run them all, one tool message each, before calling the model again.
- **It must end.** A model can keep asking for tools: confused, or stuck repeating itself. Each call costs money and time,
  so an agent has a **step limit**: at most `MAX_STEPS` model calls, then it stops and says so.

`show(step, reply)` (written) prints each step to stderr, so you can watch the agent work.

Check yourself: with a limit of 6 steps, how many tools can the agent run at most? (More than 6: each step can ask for
several tools at once. The limit counts model calls.)
:::

:::step{type=task task=agent_loop title="Your turn: call, run, repeat" file="03-the-loop/agent.py" line="25-30"}
In `agent.py`, write `run(task)`: the loop above, with `show(step, reply)` after each model call. Steps count from 1.

```bash run
cd /workspace/03-the-loop && python agent.py
```

Captured in this lab with the finished code:

```text
  step 1: weather {"area": "Hampta Pass", "date": "2026-12-05"}, check_stock {"kind": "stretcher", "date": "2026-12-05"}
  step 2: answers
Tomorrow at Hampta Pass, there will be snow starting from noon, with winds at 40 km/h from the west, and an avalanche
danger level of 3 (considerable).

However, there are 2 stretchers available for use (IDs: STR-02, STR-03).

While you can take two stretchers, please consider the avalanche risk before proceeding.
```

The model asked for both tools in one step, then answered from both results. Try a wider question:

```bash run
cd /workspace/03-the-loop && python agent.py "Which kinds of gear have nothing free on 2026-12-05?"
```

Captured: one step with five `check_stock` calls, one per kind, then "all types of gear have some pieces available".
Press **Check**.
:::

:::step{type=task task=step_limit title="Your turn: stop a model that never stops" file="03-the-loop/agent.py" line="25-30"}
Make the loop run at most `max_steps` times (the argument, default `MAX_STEPS`). If it gets there without an answer,
return `f"Stopped after {max_steps} steps without an answer."`.

The check uses a model that asks for `check_stock` for ever, and counts the calls: 6 with the default, 2 with
`max_steps=2`. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What makes this program an agent rather than a chatbot?
:::
- [ ] It uses a large model
- [x] The model decides which tools to call and when, and the loop keeps going until the model says it is done
- [ ] It has a system prompt
:::explain
The control flow is chosen by the model at run time. Your code provides the tools, the loop and the limits.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The agent stops after 6 steps on a question that really needs 8 tool calls. Is the limit wrong?
:::
- [ ] Yes, raise it to 100
- [x] Not necessarily: 8 independent calls fit in a few steps if the model asks for them together; check the trace first
- [ ] Yes, remove it
:::explain
Steps are model calls, not tool calls. Raise the limit only when real tasks need it, and keep one.
:::
:::

:::step{type=deep-dive title="Go deeper: loops in practice"}
- **Budgets beyond steps.** Production agents also cap tokens and wall-clock time per task, and stop when the same call
  repeats with the same arguments.
- **Parallel tools.** You run a reply's calls one after another; frameworks may run independent calls at the same time to
  save waiting.
- **Sources:** Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models" (2022); OpenAI API reference,
  parallel function calling.
:::

:::step{type=recap}
You can now:

- write the agent loop: call, run every requested tool, send results, repeat until an answer;
- handle several tool calls in one reply;
- cap the loop with a step limit and a clear message.

Next, chapter 4: more tools, written once, and what happens when one fails.
:::

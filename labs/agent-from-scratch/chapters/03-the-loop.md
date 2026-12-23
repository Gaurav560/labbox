:::step{type=story title="Questions that need two looks"}
"Is it safe to take two stretchers to Hampta Pass tomorrow?" needs two facts: are two stretchers free, and what does
tomorrow's avalanche bulletin say? Chapter 2's `answer_once` allows one round of tools. A real question can take one,
two or five, and only the model knows, as it goes, what it needs next.

So the program keeps going: call the model, run whatever it asks for, send the results, call it again, until it answers.
That loop **is** an agent. Everything else in this course is about making it safe, cheap and testable.

:::mission
Turn the single round into a loop that runs until the model answers, and give it a step limit so a stuck model cannot
run for ever.
:::
:::

:::step{type=history title="Reason, then act"}
In October 2022, before tool calling existed in any API, Shunyu Yao and colleagues at Princeton and Google published
**ReAct** ("Synergizing Reasoning and Acting in Language Models"). Their prompt had the model alternate between a
*thought*, an *action* (such as searching Wikipedia) and the *observation* that came back, again and again, until it
could answer.

How well did it work? In ALFWorld, a text game in which the model walks through a house and finds things, its best run
solved 71% of the tasks, against 45% for the best run of a model that acted without the thoughts. On questions from
Wikipedia the picture was less clear. It beat acting alone, but on one of the two test sets a model that only reasoned
did a little better, and the best results came from combining the two.

Today's agents are that pattern with structured tool calls: the tool call is the action, the tool result is the
observation, and the loop around them is a few lines of your code.
:::

:::step{type=concept title="Round and round, until it answers" file="03-the-loop/agent.py" line="1-23"}
`agent.py` has a second tool now: `weather(area, date)`, the mountain bulletin with its avalanche danger level (1 is
low, 5 is very high). Watch what happens to the list of messages while Gearlog works on the question about Hampta Pass:

:::trace{title="One question, three calls to the model"}
| model call | messages sent | the reply | your code adds | messages in the list now | note |
|---|---|---|---|---|---|
| 1 | 2 | asks for check_stock | the request and its result | 4 | the list began with the system message and the question |
| 2 | 4 | asks for weather | the request and its result | 6 | two stretchers are free; now the model wants to see the bulletin |
| 3 | 6 | an answer in words | nothing | 6 | no tool call in this reply, so the loop ends and the words are the answer |
:::

Each round is chapter 2's round. The only new thing is that it repeats, and nobody knows beforehand how often: a
question can be answered at once, or after five rounds.

One reply can ask for two or more tools at once, when they do not depend on each other. Then the list grows by the
request and one result for each call, before the model is asked again.

`show(step, reply)` (written) prints what the model did on each step, so you can watch the agent work. It prints to
**stderr**, the second output channel every program has. Messages about the work go there, and the answer goes to
stdout, so another program could read the answer alone. Your terminal shows both.
:::

:::step{type=concept title="A loop that must end" file="03-the-loop/agent.py" line="15"}
A model can keep asking for tools: because it is confused, or because it repeats itself. Each call costs money and time.
So an agent has a **step limit**: at most `MAX_STEPS` calls to the model for one task. Then it stops and says so.

Here is the same idea in a small function that has nothing to do with models. It drives along a list of places until it
reaches the camp, but it makes only so many stops:

```python
def drive(places, max_stops=3):
    for stop in range(1, max_stops + 1):
        if places[stop - 1] == "camp":
            return f"reached the camp at stop {stop}"
    return f"gave up after {max_stops} stops"
```

There are two ways out. The `return` inside the loop leaves at once when the goal is reached. The line after the loop
runs only when every stop was used up.

Check yourself: with a limit of 6 steps, how many tools can the agent run at most? (More than 6: each step can ask for
several tools at once. The limit counts calls to the model, not tools.)
:::

:::step{type=task task=agent_loop title="Your turn: call, run, repeat" file="03-the-loop/agent.py" line="25-30"}
In `agent.py`, write `run(task)`. It asks the model again and again, runs every tool the model asks for, and returns the
text of the first reply that asks for none.

- Call `show(step, reply)` after each call to the model. Steps count from 1.
- The tools' descriptions are in `tools.SCHEMAS`, and `tools.run(name, arguments)` runs one call, as in chapter 2.
- One conversation, one list: it starts with the system message and the task, and everything that happens is added to
  it.

(The step limit is the next task. If you build it in now, that is fine.)

```bash run
cd /workspace/03-the-loop && python agent.py
```

Captured in this lab with the finished code:

```text
  step 1: check_stock {"kind":"stretcher","date":"2026-12-05"}
  step 2: weather {"area":"Hampta Pass","date":"2026-12-05"}
  step 3: answers
Two stretchers are available tomorrow (2026-12-05): STR-02 and STR-03. But Hampta Pass is forecast to get snow from noon,
with 40 km/h westerly winds and considerable avalanche danger (level 3). I wouldn’t consider the trip safe based on that
bulletin.
```

Yours may take two steps instead of three. In 13 runs the model went tool by tool 10 times, as here, and asked for both
tools at once 3 times. Your loop has to handle both. Now a wider question:

```bash run
cd /workspace/03-the-loop && python agent.py "Which kinds of gear have nothing free on 2026-12-05?"
```

Captured in this lab. (Step 1 is one long line; here it is broken to fit.)

```text
  step 1: check_stock {"kind": "stretcher", "date": "2026-12-05"}, check_stock {"kind": "rope", "date": "2026-12-05"},
check_stock {"kind": "transceiver", "date": "2026-12-05"}, check_stock {"kind": "oxygen", "date": "2026-12-05"},
check_stock {"kind": "satphone", "date": "2026-12-05"}
  step 2: answers
None. Every listed gear kind has at least one free on 2026-12-05.
```

Five tools in one step, and the answer is right. Press **Check**.
:::

:::step{type=task task=step_limit title="Your turn: stop a model that never stops" file="03-the-loop/agent.py" line="25-30"}
Now the limit. `run()` has a second argument, `max_steps`, which is `MAX_STEPS` (6) when nobody gives it. For one task
it may call the model at most that many times. If there is still no answer after that, it returns this text, with the
number that was used:

`Stopped after 6 steps without an answer.`

You can see it with a real question and a limit that is too small for it:

```bash run
cd /workspace/03-the-loop && python -c "import agent; print(agent.run('How many stretchers are free tomorrow?', max_steps=1))"
```

Captured in this lab with the finished code:

```text
  step 1: check_stock {"kind":"stretcher","date":"2026-12-05"}
Stopped after 1 steps without an answer.
```

The model used its only step to ask for the tool, so it never got to answer. (With the usual limit of 6 the same
question takes two steps.) The check uses a pretend model that asks for `check_stock` for ever, and counts the calls.
Press **Check**.

You may see one more thing if you play with your agent: a question about gear the team does not have, such as "How many
kayaks are free tomorrow?", sometimes stops the whole program with a `ValueError`. That is not your mistake. The model
asked for a kind that the store does not know, and nothing catches the store's complaint yet. Chapter 4 repairs it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What makes this program an agent rather than a chatbot?
:::
- [ ] It sends a system message that gives the model a role and rules
- [ ] It uses a larger model, one that can plan several steps ahead by itself
- [x] The model chooses the next step, and the loop goes on until it answers
:::explain
The way through a task is chosen by the model while the program runs. Your code provides the tools, the loop and the
limits. A chatbot can have a system message and a large model too.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The agent stops after 6 steps on a question that needs 8 tool calls. What do you look at first?
:::
- [ ] The limit: 8 tool calls need at least 8 steps, so it has to be higher
- [x] The steps: does it ask for several tools at once, or one by one?
- [ ] The tools: one that is called 8 times should be split into smaller ones
:::explain
Steps are calls to the model, not tool calls. Eight calls that do not depend on each other fit into one or two steps
when the model asks for them together. Raise the limit only when real tasks need it, and always keep one.
:::
:::

:::step{type=deep-dive title="Go deeper: loops in practice"}
- **Budgets beyond steps.** Agents in daily use also cap the tokens and the time for one task, and stop when the same
  call comes back with the same arguments.
- **Parallel tools.** You run a reply's calls one after another. Frameworks may run independent calls at the same time
  to save waiting. If your tools must not run together, `"parallel_tool_calls": false` in the request asks for at most
  one call per reply.
- **Sources:** Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models" (2022), tables 1 and 3; OpenAI's
  function calling guide, "Parallel function calling".
:::

:::step{type=recap}
You can now:

- write the agent loop: call, run every requested tool, send results, repeat until an answer;
- handle several tool calls in one reply;
- cap the loop with a step limit and a clear message.

Next, chapter 4: more tools, written once, and what happens when one fails.
:::

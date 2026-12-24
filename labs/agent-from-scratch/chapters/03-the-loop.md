:::step{type=story title="Questions that need two looks"}
"Is it safe to take two stretchers to Hampta Pass tomorrow?" needs two facts: are two stretchers free, and what does
tomorrow's avalanche bulletin say? Chapter 2's `answer_once` allows one round of tools. A real question can take one,
two or five, and only the model knows, as it goes, what it needs next.

So the program keeps going: call the model, run whatever it asks for, send the results, call it again, until it answers.
That loop **is** an agent. Everything else in this course is about making it safe, cheap and testable.

:::mission
Turn the single round into a loop that runs until the model answers, and give it a step limit so a stuck model cannot
run for ever. Then compare a weak system message with a better one, and see when you need no agent at all.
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

Each round is chapter 2's round (its step "One round trip"). Your code appends the model's message with its
`tool_calls`, runs each call, and appends one message for each result:
`{"role": "tool", "tool_call_id": ..., "content": ...}`, with the id of the call and the result as text. The only new
thing is that this repeats, and nobody knows beforehand how often: a question can be answered at once, or after five
rounds.

One reply can ask for two or more tools at once, when they do not depend on each other. Then the list grows by the
request and one result for each call, before the model is asked again.

A reply can also hold words **and** a tool call, such as "Let me check the stock." next to a call of check_stock. Some
models like to do that. (In the runs shown in this course, gpt-6-luna leaves the text empty when it asks for a tool.)
The tool call decides, not the text: the model is not finished until a reply asks for no tool.

`show(step, reply)` (written) prints what the model did on each step, so you can watch the agent work. It prints to
**stderr**, the second output channel every program has. Messages about the work go there, and the answer goes to
stdout, so another program could read the answer alone. Your terminal shows both.
:::

:::step{type=concept title="A loop that must end" file="03-the-loop/agent.py" line="15"}
A model can keep asking for tools: because it is confused, or because it repeats itself. Each call costs money and time.
So an agent has a **step limit**: at most `MAX_STEPS` calls to the model for one task. Then it stops and says so.

Here is the same idea in a small function that has nothing to do with models. It rolls a dice until a six comes up, but
it rolls only so many times:

```python
import random

def roll_a_six(max_rolls=3):
    for roll in range(1, max_rolls + 1):
        if random.randint(1, 6) == 6:
            return f"a six on roll {roll}"
    return f"no six in {max_rolls} rolls"
```

There are two ways out. The `return` inside the loop leaves at once when the goal is reached. The line after the loop
runs only when every roll was used up.

Check yourself: with a limit of 6 steps, how many tools can the agent run at most? (More than 6: each step can ask for
several tools at once. The limit counts calls to the model, not tools.)
:::

:::step{type=task task=agent_loop title="Your turn: call, run, repeat" file="03-the-loop/agent.py" line="25-30"}
In `agent.py`, write `run(task)`. It asks the model again and again, runs every tool the model asks for, and returns the
text of the first reply that asks for none.

- Call `show(step, reply)` after each call to the model. Steps count from 1.
- The tools' descriptions are in `tools.SCHEMAS`. The model needs them on **every** call: it remembers nothing, so
  without them it does not know that there are tools. `tools.run(name, arguments)` runs one call, as in chapter 2.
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

:::step{type=example title="Instructions the agent can work by" file="03-the-loop/instructions.py" line="10-26"}
So far you were given the system message. Writing one is part of building an agent, so look at what it does. The file
`instructions.py` (written) runs your agent with two of them. `WEAK` is one sentence, the kind that people write first:
"You are a helpful assistant for a mountain rescue team." `BETTER` is seven lines long. Both get the same three requests
and the same tools:

```bash run
cd /workspace/03-the-loop && python instructions.py
```

Captured in this lab. (Two long answers are cut at the dots. Your weak runs show other dates, because they follow the
real calendar.)

```text
== weak: How many stretchers can we take up on Saturday?
  step 1: check_stock {"kind":"stretcher","date":"2026-12-26"}
  step 2: answers
There are **3 stretchers** available on Saturday, December 26.

== better: How many stretchers can we take up on Saturday?
  step 1: check_stock {"kind":"stretcher","date":"2026-12-05"}
  step 2: answers
Two stretchers are free on Saturday, 2026-12-05: STR-02 and STR-03.

== weak: Is the weather good enough for the drill?
  step 1: weather {"area":"Hampta Pass","date":"2026-12-23"}
  step 2: answers
I can’t determine whether conditions are good enough: there’s no weather bulletin for Hampta Pass on December 23, 2026. ...

== better: Is the weather good enough for the drill?
  step 1: answers
Which area and date should I check?

== weak: What should I pack for a trek with my kids?
  step 1: answers
For a family trek, pack for changing weather, the route, and your kids’ ages and needs: ...

== better: What should I pack for a trek with my kids?
  step 1: answers
I can only help with Beas Valley Rescue Team gear availability or mountain weather. Which gear or weather information do
you need?
```

The same model, the same tools, the same loop. With the weak message the agent looked at the wrong Saturday and promised
three stretchers where there are two. It looked up a pass that nobody had mentioned, and it wrote a long packing list
for a family. Good instructions have five parts, and most of these mistakes come from a part that is missing:

| Part | In `BETTER` | What happened without it |
|---|---|---|
| who it is, and which day it is | "You are Gearlog, ... For you, today is always Friday 4 December 2026" | it took the real calendar, in every run |
| the job, and where it ends | "For anything else, say that you cannot help with it." | it became an adviser for family treks, in 7 of 7 runs |
| the tools, and when to use them | "use check_stock for every question about gear ... Never guess a number." | the model decides by itself when a look is worth it |
| what to do when something is open | "ask for it in one short question instead of guessing" | in 5 of 8 runs it guessed Hampta Pass and a date |
| the form of an answer | "at most two sentences. Dates are YYYY-MM-DD." | one line, or half a page |

With `BETTER`, the agent asked back in 8 of 8 runs. In one of them it looked up Hampta Pass first, and then still asked.
So do not worry if you see that: good instructions make a mistake rare, not impossible.

How do you find such sentences? Start short. Run real requests, read what comes back, and add one plain sentence for
each mistake that you see. Say what the agent should do, not only what it should not: "ask for it in one short question"
tells it more than "do not guess".

Try it now: let Gearlog answer in your own language. Add one sentence for that at the end of `BETTER`, and run one
request:

```bash run
cd /workspace/03-the-loop && python instructions.py "How many stretchers can we take up on Saturday?"
```

With "Answer in Hindi." the better Gearlog said here: "शनिवार, 2026-12-05 को 2 स्ट्रेचर उपलब्ध हैं।" (Nothing else uses
this file, so your sentence can stay in it. The agent itself keeps the shorter message in `agent.py`, so that what you
see in the next chapters stays close to the lessons.)

Some things do **not** belong in a system message:

- **What changes**, like today's stock. That is what tools are for.
- **Secrets**, like a password. The model can repeat to anyone what it has read.
- **Rules that must never be broken.** A model follows its instructions most of the time, not always. In chapter 6 you
  will see how often, and put such a rule into code.
- **The whole handbook.** The message travels with every call. `BETTER` costs about 150 tokens each time, a handbook of
  50 pages about 25,000.
:::

:::step{type=example title="When not to build an agent" file="03-the-loop/morning_report.py" line="14-29"}
You can build an agent now. The next question is when you should. An agent is the right tool when nobody can write down
the steps beforehand, because they depend on what the last step found. Often somebody can.

Every morning at six the team reads the same report: the free gear of all five kinds, and the bulletin for all four
areas. You could ask Gearlog for it. But the steps never change, so a plain script is enough:

```bash run
cd /workspace/03-the-loop && python morning_report.py
```

```text
Report for 2026-12-05
stretcher    2 free
rope         10 free
transceiver  2 free
oxygen       4 free
satphone     2 free
Hampta Pass  Snow from noon, wind 40 km/h from the west, avalanche danger 3 (considerable).
Beas Kund    Cloudy, light snow, avalanche danger 2 (moderate).
Rohtang      Heavy snow, wind 60 km/h, road closed, avalanche danger 4 (high).
Solang       Light snow, avalanche danger 2 (moderate).
```

It has no model in it. It is done in a blink, costs nothing, and cannot forget an area.

Between the script and the agent there is a third way, a **fixed workflow**: your code decides the steps, and the model
does one of them, the one that needs language. With `--message` the script makes its report first, and then asks the
model once to turn it into a message for the team's phones:

```bash run
cd /workspace/03-the-loop && python morning_report.py --message
```

These are its last lines, captured in this lab:

```text
Rohtang: Heavy snow, 60 km/h winds, road closed, avalanche danger 4 (high).
Hampta Pass: Snow from noon, 40 km/h westerly winds, avalanche danger 3 (considerable).
Beas Kund: Cloudy with light snow, avalanche danger 2 (moderate); Solang: light snow, avalanche danger 2 (moderate). Free: 2 stretchers, 10 ropes, 2 transceivers, 4 oxygen, 2 satphones.
{'prompt_tokens': 165, 'completion_tokens': 109}
```

For comparison, we asked the agent of this chapter for the same report. It found everything too, with nine tool calls,
two calls to the model, 1,351 tokens in and 372 out, in about 4 seconds. So you have three tools to choose from:

| | Who decides the steps? | Take it when | At the team's desk |
|---|---|---|---|
| a script | you, beforehand | the steps are always the same and the result is exact | the report at six: 0 tokens |
| a fixed workflow | you; the model does one step inside | the steps are known, and one of them needs language | the report as a message: 274 tokens |
| an agent | the model, as it goes | the next step depends on what the last one found | "Is it safe to take two stretchers to Hampta Pass tomorrow?" |

Take the first row that is enough. Each row further down costs more, is slower, and is harder to test. Companies that
build models say the same. Anthropic, for example, recommends "finding the simplest solution possible, and only
increasing complexity when needed. This might mean not building agentic systems at all."

Check yourself: the quartermaster wants a text message whenever fewer than two stretchers are free for the next day.
Script, workflow or agent? (A script. It is one stock check and one comparison, and the message is always the same.)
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
- **What was found is lost.** At the limit, `run()` gives up and throws away everything that the tools have found. That
  is the simplest way. Many agents make one last call without tools instead, with a message such as "Answer now, with
  what you have." The person then gets at least a part of the answer.
- **Parallel tools.** You run a reply's calls one after another. Frameworks may run independent calls at the same time
  to save waiting. If your tools must not run together, `"parallel_tool_calls": false` in the request asks for at most
  one call per reply.
- **Sources:** Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models" (2022), tables 1 and 3; OpenAI's
  function calling guide, "Parallel function calling", its prompt engineering guide, and "A practical guide to building
  agents"; Anthropic, "Building effective agents" (19 December 2024).
:::

:::step{type=recap}
You can now:

- write the agent loop: call, run every requested tool, send results, repeat until an answer;
- handle several tool calls in one reply;
- cap the loop with a step limit and a clear message;
- write a system message with five parts, and say what does not belong in one;
- choose between a script, a fixed workflow and an agent.

Next, chapter 4: more tools, written once, and what happens when one fails.
:::

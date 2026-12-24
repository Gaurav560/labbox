:::step{type=story title="The same loop, without writing it"}
Your `agent_loop` from chapter 10 works. In a real application it would also need streaming, memory between messages,
a way to pause for a person's approval, retries when the model is busy, and limits on how many times each tool can
run. Writing all that well is a lot of work, and every team would write it differently.

LangChain's `create_agent` is that loop, finished: one function that takes a model, tools and instructions, and
returns an agent you `invoke`. Underneath it is a small **LangGraph** graph: a program drawn as boxes (**nodes**)
joined by arrows (**edges**). Here there are two nodes, `model` and `tools`, and one arrow leads back:

```text
question ---> [ model ] --- no tool call ---> answer
               |     ^
    tool calls |     | tool results
               v     |
              [ tools ]
```

That is your loop from chapter 10 as a drawing. Everything later in this course (memory, streaming, middleware, human
approval) plugs into it.

:::mission
Build Navin as an agent with `create_agent`, then read a finished run to list the tools it used.
:::
:::

:::step{type=concept title="create_agent" file="11-create-agent/agent.py" line="1-12"}
Here is a complete agent, for another job. It helps farmers catch the bus to the market, and it has one tool:

```python
from langchain.agents import create_agent
from langchain.tools import tool


@tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    return "14:20"


agent = create_agent("openai:ai-chat",                    # the model: provider, colon, name
                     tools=[next_bus],                    # the tools it may call: the functions themselves
                     system_prompt="You help farmers get to the market. Answer in one short sentence.")
result = agent.invoke({"messages": [{"role": "user", "content": "When does the next bus leave Pimpalgaon?"}]})
print(result["messages"][-1].content)                     # the last message is the answer
```

It prints (a real run):

```text
The next bus from Pimpalgaon leaves at 2:20 PM.
```

The input and the output of `invoke` have the same shape, a **state**: a dict the graph passes from node to node, here
with a list of `messages`. The result holds every message of the run, like the list your `agent_loop` grew: the question,
the model's tool calls, the tool results, the answer. Only the instructions are missing in it. `create_agent` sends the
`system_prompt` along with every call of the model, but it does not keep it in the list.

| Chapter 10 (by hand) | Chapter 11 (`create_agent`) |
|---|---|
| `model.bind_tools(tools)` | done for you |
| your loop, `max_steps` | the graph loops between `model` and `tools`, up to a recursion limit you should set |
| exceptions turned into error messages | **not** by default: a tool's exception stops the run (chapter 22 changes that) |
| no streaming | call `stream` instead of `invoke` (chapter 16) |
| no memory, no approval by a person | `checkpointer` and `middleware`, one more argument each (chapters 15, 22 and 25) |
:::

:::step{type=history title="Agents, from experiments to a library function"}
:::before{title="Every framework its own agent"}
In 2023 "agent" frameworks multiplied: AutoGPT, BabyAGI, LangChain's own `AgentExecutor` with a dozen agent types.
Each parsed the model's text in its own way, and many broke when models changed.
:::

When models gained reliable **tool calling** (chapter 10's history), the loop became simple and standard: call the
model, run the tools it asks for, repeat. In **2024** LangChain built **LangGraph** to run such loops as graphs with
saved state, and in **October 2025** LangChain 1.0 made `create_agent` the one way to build an agent, replacing the
old agent types. You will build the same kind of graph yourself in the LangGraph course.

:::solved
**One agent, many add-ons.** A standard loop that memory, streaming, approvals and guardrails can attach to.
:::

:::timeline
- **2023** Many agent frameworks; LangChain's AgentExecutor.
- **2024** LangGraph: agents as graphs with state.
- **2025** LangChain 1.0: `create_agent`.
:::
:::

:::step{type=task task=first_agent title="Your turn: Navin as an agent" file="11-create-agent/agent.py" line="9-12"}
`navin_agent()` gives back nothing yet. Make it build Navin and return it. Navin differs from the bus helper in three
places:

- the model is still `ai-chat` from the provider `openai`, the lab's model;
- it has two tools, `mandi_price` and `storage_cost`. They come from `coop_tools.py` and are already imported at the top
  of the file;
- its instructions are in `SYSTEM`.

When it works, Navin can look up a rate and work out a storage charge, and you did not write a loop.

Two slips to avoid. Pass the tools themselves, without brackets behind the name: a tool is not called by you, it is
called by the agent (`mandi_price()` stops with `TypeError: 'StructuredTool' object is not callable`). And give the
agent back: without `return`, your function builds it and throws it away.

See your agent answer before you press Check:

```bash run
cd /workspace/11-create-agent && python -c 'from agent import navin_agent; print(navin_agent().invoke({"messages": [{"role": "user", "content": "What is the onion rate today?"}]})["messages"][-1].content)'
```

```text
Today’s onion rate is ₹1,850 per quintal.
```

Press **Check**.
:::

:::step{type=concept title="Reading a run" file="11-create-agent/agent.py" line="15-19"}
A finished run is a list of messages, and each kind says something:

| Message | Means |
|---|---|
| `HumanMessage` | the member's question |
| `AIMessage` with `tool_calls` | the model asked for tools (mostly without any text) |
| `ToolMessage` | one tool's result, with the `tool_call_id` it answers |
| `AIMessage` without `tool_calls` | the answer |

Let us look inside the bus helper's run. For every message, this prints its kind and the tool calls in it:

```python
for m in result["messages"]:
    calls = getattr(m, "tool_calls", None) or []
    print(type(m).__name__, calls)
```

```text
HumanMessage []
AIMessage [{'name': 'next_bus', 'args': {'stop': 'Pimpalgaon'}, 'id': 'call_iOtB6LRDddWGXeyQs4b3gmCp', 'type': 'tool_call'}]
ToolMessage []
AIMessage []
```

`tool_calls` is a **list**, because a model can ask for several tools at once, and each call is a dict with a `name`, the
`args` and an `id`. Only the model's messages have it: `m.tool_calls` on a question stops with
`AttributeError: 'HumanMessage' object has no attribute 'tool_calls'`. Python's `getattr(m, "tool_calls", None)` asks
politely: it gives the attribute if there is one, and `None` if not. `or []` then turns `None` into an empty list, so
that a loop over it simply does nothing.

Listing the tools a run used is useful far beyond this chapter: for logs, for tests ("did it look up the rate, or
guess?"), and for cost (every tool round is another model call).
:::

:::step{type=task task=tools_used title="Your turn: which tools did it use?" file="11-create-agent/agent.py" line="15-19"}
Finish `tools_used(result)`. It gets a finished run and returns the **names** of the tools the model asked for, as a
list:

- in the order in which they were asked for;
- every call counts: if `mandi_price` was called twice, it is in the list twice;
- a run without a tool call gives an empty list.

One message can hold several calls, so you need a loop over the messages, and inside it a loop over each message's
calls.

Then run the program. It asks two questions:

```bash run
cd /workspace/11-create-agent && python main.py
```

Press **Check**.
:::

:::step{type=try title="One tool, and a run that stops" file="11-create-agent/main.py" line="5-12"}
Run it three or four times. The first question goes the same way every time. The second does not:

```text
$ python main.py
> What does it cost to keep 25 crates of tomatoes for a week?
Keeping 25 crates for a week costs ₹350.
  tools: ['storage_cost'], 4 messages

> What is the garlic rate today?
The run stopped. ValueError: The co-op has no rate for garlic: it trades onion, tomato and grapes.
```

**The first question:** four messages (question, tool call, tool result, answer), one tool, and ₹350, which is
25 × 7 × 2. The model turned "a week" into `days=7` by itself.

**The garlic question** has two endings. In the run above the model called `mandi_price("garlic")`. The tool knows no
such crop and raises `ValueError`. Your chapter 10 loop caught such an error and told the model about it.
`create_agent` does **not**: the exception goes through the agent, out of `invoke`, and stops the run. `main.py` catches
it with `try` and `except`, to print one line; without that, Python prints a long traceback that ends with the same
`ValueError`. In a service with members, that is an error page instead of an answer.

In other runs you see this ending:

```text
> What is the garlic rate today?
I can only check today’s rates for onions, tomatoes, and grapes. Please contact the cooperative office for the garlic rate.
  tools: [], 2 messages
```

**No tool at all.** The model read `mandi_price`'s description, "crop is onion, tomato or grapes", and decided from it
that a call would not help. A good tool description steers the model even when the tool is never run.

How often does each happen? We asked the garlic question 20 times: 13 runs stopped with the error, 7 were answered.
Remember that when you test an agent. One good run proves little, because the model may take the other path next time.
Chapter 22 adds the missing piece: middleware that turns a tool's error into a message the model can read, so both paths
end in an answer.
:::

:::step{type=example title="See a run from the inside: a trace" file="11-create-agent/show_trace.py" line="35-41"}
The messages tell you what was said in a run. They do not tell you which part was slow, what each call of the model cost, or
where exactly an error began. For that there is the **trace**: a record of every part of a run, with its start and its end,
what went in and what came out. When a member says "yesterday it took ten seconds", the trace is where you look first.

LangChain reports every part of a run when it starts and when it ends. Whoever wants to listen goes into the second argument
of `invoke`, under the name `callbacks`. `show_trace.py` is finished. It listens with an object that LangChain has for this
job, and it prints what was heard when the run is over:

```python
record = RunCollectorCallbackHandler()
agent.invoke({"messages": [{"role": "user", "content": question}]}, {"callbacks": [record]})
show(record.traced_runs[0])          # the whole run; its parts are in it
```

```bash run
cd /workspace/11-create-agent && python show_trace.py
```

A real run (your times will differ):

```text
> What does it cost to keep 25 crates of tomatoes for a week?
 3.00 s  LangGraph
 1.47 s     model
 1.46 s        ChatOpenAI     251 tokens in, 22 out
 0.00 s     tools
 0.00 s        storage_cost   {'crates': 25, 'days': 7} -> 350
 1.53 s     model
 1.53 s        ChatOpenAI     285 tokens in, 17 out

> Look up today's garlic rate with your tool.
The run stopped with an error. Where did it begin?
 1.31 s  LangGraph            ERROR ValueError('The co-op has no rate for garlic: it...
 1.30 s     model
 1.30 s        ChatOpenAI     245 tokens in, 19 out
 0.00 s     tools             ERROR ValueError('The co-op has no rate for garlic: it...
 0.00 s        mandi_price    ERROR ValueError('The co-op has no rate for garlic: it...
```

A line that stands further to the right is a part of the line above it. `LangGraph` is the whole run. `model` and `tools` are
the two boxes of the drawing at the beginning of this chapter, and under each box you see the call that was made in it.

Three things you can read at one look:

- **Where the time goes.** The two calls of the model take 3 seconds together, the tool takes almost nothing. If Navin is too
  slow, a faster tool will not help. Fewer calls of the model will.
- **What each call costs.** The second call reads 285 tokens instead of 251. The tool call and the tool's result came on top of
  what the first call read.
- **Where an error begins.** Three lines say `ERROR`. Go to the one that is furthest to the right: `mandi_price` raised it.
  The lines above only stopped because of it.

Now trace a question that needs both tools. Run it three or four times and count the lines with `ChatOpenAI`:

```bash run
cd /workspace/11-create-agent && python show_trace.py "What is the onion rate, and what does it cost to keep 40 crates for 10 days?"
```

You will probably see both of these. The model asks for both tools at once, or for one after the other:

| | calls of the model | tokens read | time |
|---|---|---|---|
| both tools at once | 2 | 257 + 331 = 588 | 2.86 s |
| one after the other | 3 | 257 + 290 + 324 = 871 | 4.32 s |

The answer is the same, and a member never sees the difference. The trace shows it.

**On your own computer**, nobody reads traces in a terminal for long. A service collects them, draws them and lets you search
them. LangChain's own service is **LangSmith** (Langfuse and Arize Phoenix are two others, which can run on a server of your
own). The sender is part of LangChain, so your code stays as it is. Make a free account and an API key at
smith.langchain.com. There choose **+ Agent**, **Connect**, **Connect an existing agent**, and give your agent a name and an id.
Then set four variables before you start your program:

```bash
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY="<your key>"
export LANGSMITH_AGENT_ID="<the id you gave>"
export LANGSMITH_AGENT_ENVIRONMENT="local"
```

(An account outside the US region also needs `LANGSMITH_ENDPOINT`, for the EU `https://eu.api.smith.langchain.com`.) Before
you switch it on for real members, think of what a trace holds: every question, word for word. It leaves your server. So ask
first whether it may. In this lab nothing is sent, because the machine has no way to the internet.
:::

:::step{type=predict title="Guess first"}
:::question
A member writes "Hello!". How many messages will the result hold?
:::
- [ ] One: only the answer
- [x] Two: the greeting and the answer
- [ ] Four: a greeting needs a tool call and its result too
:::explain
An agent calls tools only when the model decides it needs them. A greeting needs none: we tried it, and got two messages.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `agent.invoke` return?
:::
- [ ] The text of the answer, ready to print
- [ ] The results of the tools, so that you can write the answer yourself
- [x] The final state, with every message of the run
:::explain
It is a dict with a `messages` list. The last message is the answer; the ones before it are the story of how the agent
got there.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The garlic question often stops the whole run with a `ValueError`. Why?
:::
- [x] The tool raised it, and `create_agent` lets a tool's exception through
- [ ] The model did not know a garlic price, so it refused to go on with the run
- [ ] The agent reached its recursion limit before the model had an answer
:::explain
By default nobody catches what a tool raises. In chapter 10 you caught it yourself; chapter 22 lets a middleware do it.
:::
:::

:::step{type=deep-dive title="Go deeper: what create_agent builds"}
**A graph.** `agent.get_graph().draw_mermaid()` prints the graph as text: a `model` node, a `tools` node, and edges that
loop until the model answers without tool calls.

**Recursion limit.** Instead of your `max_steps`, the graph counts steps (each model call is one, each round of tools is
one) and stops at `recursion_limit`. An agent from `create_agent` comes with a limit of **9,999** steps, which is as
good as none. Set your own for every run: `agent.invoke(state, {"recursion_limit": 10})`. When it is reached, the run
stops with `GraphRecursionError: Recursion limit of 10 reached without hitting a stop condition.` Chapter 22 adds
finer limits, for model calls and for tools.

**Models as objects.** Instead of a name you can pass a configured model, `create_agent(init_chat_model(...,
temperature=0), ...)`, to set its parameters.
:::

:::step{type=recap}
You can now:

- build an agent with `create_agent`: model, tools, system prompt;
- invoke it with a state of messages and read the answer;
- read a run's messages and list the tools it used;
- say what happens when a tool raises an error inside an agent, and why one good test run is not enough;
- look at a run as a trace: where the time went, what each call of the model read, and where an error began.

Next, chapter 12: writing tools well, and tools that know which member is asking.
:::

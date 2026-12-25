:::step{type=story title="Look it up, do not make it up"}
In chapter 7 Harsh promised a crew to a citizen who had never reported anything: the model had the conversation and
nothing else. The board's ticket system knows the truth: which tickets a phone number has, who has each one, and when
they visit. Harsh should **look things up** before answering.

But which lookups, and how many, depends on the question. "Any update?" needs the citizen's tickets, then the status of
each. "Is the brown water safe?" may need none. The model should decide, call a tool, read the result, and decide again,
until it can answer. That loop, a model choosing tools until it is done, is what people call an **agent**.

In the LangChain course you wrote this loop in plain Python, and then `create_agent` built it for you. Here you build it as
a graph: two nodes, a decision, and an edge back. After this chapter you know what `create_agent` does inside, and you can
add your own steps to the loop.

:::mission
Give the model the ticket tools, then route its tool requests to a tool node and back, until it answers.
:::
:::

:::step{type=history title="Reason, act, observe"}
:::before{title="Models that only talked"}
A language model on its own can only write text. It cannot look up a ticket, and it does not know when it should.
:::

In **October 2022** the paper **"ReAct: Synergizing Reasoning and Acting in Language Models"** (Yao and others) showed a
model alternating between thinking, acting (calling a tool) and reading the result, until it could answer. In
**June 2023** OpenAI added **function calling** to its API, so a model could ask for a tool in a fixed format instead of
free text. LangGraph's `create_react_agent` (**2024**) and LangChain 1.0's `create_agent` (**October 2025**) package that
loop, and both are LangGraph graphs underneath: a model node, a tool node, and one conditional edge. (LangGraph 1.0 marked
the older one as deprecated, which means "still works, use the other one from now on". You will meet it in older examples.)

:::solved
**Answers from data.** The model decides what to look up; your tools decide what is true.
:::

:::timeline
- **2022** ReAct: reason, act, observe.
- **2023** Function calling in the API.
- **2024** `create_react_agent` in LangGraph.
- **2025** `create_agent` in LangChain 1.0.
:::

The loop is older than language models. Shakey, built at the Stanford Research Institute from 1966 to 1972, was the first mobile robot to plan its own actions: look with its camera, decide on a step, take it, and look again.

:::photo{src="/lesson-images/langgraph/shakey.webp" alt="A tall boxy robot with a camera head on a wheeled metal base, in a museum glass case, with a black and white photo of its builder behind it" credit="The wub" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:SRI_Shakey_robot,_1969,_Computer_History_Museum.jpg"}
Shakey the robot (SRI, 1969) at the Computer History Museum.
:::
:::

:::step{type=concept title="The model node" file="13-agent-graph/agent.py" line="20-25"}
A tool is a plain Python function with the `@tool` decorator. Its name, its arguments and the text in triple quotes tell the
model what it does. The meter desk has one tool, and `bind_tools` tells the model about it:

```python
@tool
def read_meter(house: int) -> str:
    """The last meter reading of a house, in litres."""
    return f"House {house}: 9100 litres on 1 December"

desk = init_chat_model("openai:ai-chat", temperature=0).bind_tools([read_meter])
answer = desk.invoke("What does the meter of house 12 show?")
print(repr(answer.content))
print(answer.tool_calls)
```

```text
''
[{'name': 'read_meter', 'args': {'house': 12}, 'id': 'call_88HCF5UpwLC5qn4XtL3WqYWE', 'type': 'tool_call'}]
```

The answer has no text. It is a **request**: "please call `read_meter` with house 12". The model never runs anything
itself. Every answer of the model (an `AIMessage`) is one of these two:

- text for the reader, and then `tool_calls` is an empty list;
- a request for one or more tools in `tool_calls`.

`bind_tools` does not change the model you call it on. It returns a new one that knows the tools: here, `desk`.
:::

:::step{type=task task=agent_node title="Your turn: give the model its tools" file="13-agent-graph/agent.py" line="20-25"}
**The goal:** in every call, Harsh's model knows that it may ask for the board's ticket tools.

The two tools are ready in `tickets.py`: `find_tickets(phone)` lists a citizen's tickets, and `ticket_status(ticket_id)`
tells how one ticket is going. Both are in the list `TOOLS`. Change the call in the node `agent`, so that the model knows
them. It stays one call for each visit of the node, and the system message and the conversation stay as they are.

**It works when** the request that reaches the model describes both tools.

Two slips to avoid:

- the starter's own line, without the tools. Nothing fails, but the model does not know that any tool exists. We tried it
  with "My number is 98220. Any update on my complaints?", and three times out of three it answered "Please share your full
  phone number so I can check your complaints", although the number was in the message;
- `bind_tools` on a line of its own, without using what it returns.

See what the node returns now:

```bash run
cd /workspace/13-agent-graph && python - <<'EOF'
from agent import agent

answer = agent({"messages": [("user", "My number is 98220. Any update on my complaints?")]})["messages"][0]
print("text: ", repr(answer.content))
print("tools:", answer.tool_calls)
EOF
```

There should be no text, and a request for `find_tickets` with the phone 98220. Nobody carries the request out yet: that is
the next task.

Press **Check**.
:::

:::step{type=concept title="The loop: two nodes and one decision" file="13-agent-graph/agent.py" line="28-43"}
`ToolNode` is a node that LangGraph has ready for you. It reads the tool calls in the last message, runs each tool, and
returns one `ToolMessage` for each call. Several calls run at the same time. This is the meter desk as a complete graph:

```python
graph = StateGraph(MessagesState)
graph.add_node("clerk", clerk)                    # one call to the model that knows read_meter
graph.add_node("meter", ToolNode([read_meter]))
graph.add_edge(START, "clerk")
graph.add_conditional_edges("clerk", wants_reading, ["meter", END])
graph.add_edge("meter", "clerk")
```

`wants_reading` is a routing function, as in chapter 3. It looks at the last message: is it a request for a tool, or an
answer? These are the messages of one run:

```text
HumanMessage What does the meter of house 12 show?
AIMessage    [{'name': 'read_meter', 'args': {'house': 12}, 'id': 'call_RGntpEwJW5726UoQRxcFYj0o', 'type': 'tool_call'}]
ToolMessage  House 12: 9100 litres on 1 December
AIMessage    The meter for house 12 showed **9,100 litres** on 1 December.
```

The clerk ran twice: once to ask, once to answer. The last edge, from `meter` back to `clerk`, makes this a loop. The model
can ask for one tool, read the result, ask for another, and so on, until it answers.

(LangGraph also has this decision ready, under the name `tools_condition`. You write your own here, because chapter 14
needs a different one.)

:::diagram{name="lg-agent-loop"}
One run of Harsh's loop, node by node: two rounds through the tools, and then the answer.
:::
:::

:::step{type=task task=tool_loop title="Your turn: loop through the tools" file="13-agent-graph/agent.py" line="28-43"}
**The goal:** the tools that the model asks for are run, their results go back to the model, and this repeats until the
model answers.

There are two places to work in:

1. **`should_continue(state)`** decides after each call to the model:

   | The last message | Return |
   |---|---|
   | asks for tools | `"tools"` |
   | is an answer | `END` |

2. **`build_graph()`** has both nodes, but the run always ends after `agent`. Replace that edge: `should_continue` chooses
   the way after `agent`, and the results of `tools` go back to `agent`.

**It works when** "98220" leads to a lookup and then to an answer that uses it, also when the model asks for tools several
times in a row.

The usual slip: looking at the first message of the conversation instead of the last. We tried it: the first message comes
from the citizen, and the run stopped with `AttributeError: 'HumanMessage' object has no attribute 'tool_calls'`.

```bash run
cd /workspace/13-agent-graph && python main.py
```

You should see lines that begin with `[tools]`, and after them an answer from `[agent]`.

Press **Check**.
:::

:::step{type=try title="Three messages, two lookups at once, and advice from nowhere"}
Run the conversation again and follow the loop. (The wording can differ from run to run.)

```bash run
cd /workspace/13-agent-graph && python main.py
```

```text
> Any update on my complaints?
  [agent] Please send me your phone number so I can check your open complaints.
> 98220
  [agent] asks for find_tickets({'phone': '98220'})
  [tools] find_tickets -> T-4471: no_water at Tilak Nagar, lane 3, opened Monday 9:10 | T-4475: dirty_water at Tilak Nagar, lane 3, opened Tuesday 21:40
  [agent] asks for ticket_status({'ticket_id': 'T-4471'}), ticket_status({'ticket_id': 'T-4475'})
  [tools] ticket_status -> T-4471: crew assigned; East zone crew 2; Wednesday 8:00 to 11:00
  [tools] ticket_status -> T-4475: water sample taken; health team; lab result by Wednesday 18:00
  [agent] Your no-water complaint, T-4471, has East zone crew 2 assigned, with a visit scheduled Wednesday 8:00 to 11:00. Your dirty-water complaint, T-4475, has had a water sample taken, the lab result is expected by Wednesday 18:00.
> Is the brown water safe to drink until the result comes?
  [agent] I can’t confirm whether it’s safe from the complaint information I have. Until the lab result is available, please use another safe water source or boil the water before drinking.
```

- Without a phone number, the model asked for one instead of guessing. The system message allows that. (In one later run it
  asked twice, in two sentences that were almost the same. That is the model, not your code.)
- With the number, it called `find_tickets` and read two ticket numbers. Then it asked for **both** statuses in one
  message, and `ToolNode` ran them together.
- The answer has only facts from the tools. Compare chapter 7: an empty promise has become "East zone crew 2, Wednesday 8:00
  to 11:00".

We ran the program five times. The lookups were the same every time. But the way is the model's choice, and small things
change it. With a slightly different last sentence in the system message, the model looked up ticket T-4475 once more before it
answered the last question, also five times out of five.

Now look at that last answer. No tool says anything about drinking the water. In two of the five runs Harsh said that the
citizen may boil it. In the other three it named only other water. That is a health question with two different answers,
and nobody at the board can say where they came from. Tools give Harsh facts about tickets, but advice needs a source too.
Chapter 15 gives it the board's rulebook.
:::

:::step{type=try title="A tool that asks a live service" file="13-agent-graph/live.py" line="12-27"}
"Is there water in Station Road right now?" The tickets do not know that. The board's pressure sensors do, but they are another
program on another computer, and Harsh has to ask it over the network. That is a new kind of tool. `find_tickets` looks into a
dictionary, and it always answers. A **live service** can be slow. It can hang, and it can be switched off.

The lab has no internet, so `pressure_service.py` plays the other computer: a small web server with the sensors of two streets. A
third sensor, in Mill Lane, hangs: whoever asks for it waits for a minute. And this is the tool, in `live.py`:

```python
@tool
def pressure_now(street: str) -> str:
    """The water pressure in a street at this moment, from the live sensors. Below 1 bar, hardly any water comes out of a tap."""
    try:
        reply = httpx.get("http://127.0.0.1:8090/pressure", params={"street": street}, timeout=2)
        reply.raise_for_status()
    except httpx.TimeoutException:
        return f"The sensor in {street} did not answer within 2 seconds. Its pressure is not known right now."
    except httpx.HTTPStatusError as e:
        return f"The sensor service has no measurement for {street} (error {e.response.status_code})."
    except httpx.HTTPError:
        return "The sensor service cannot be reached. The pressure is not known right now."
    return f"{street}: {reply.json()['bar']} bar, measured {reply.json()['measured']}."

TOOLS.append(pressure_now)  # bind_tools and ToolNode both read this list
```

Your loop stays as it is. The new tool only joins the list. Harsh now gets three questions: about a sensor that works, about the one
that hangs, and once more about the first one, after the whole service was switched off.

```bash run
cd /workspace/13-agent-graph && python live.py
```

```text
> Is there water in Station Road right now?
  [tools] pressure_now -> Station Road: 0.4 bar, measured 10 seconds ago.
  [agent] Station Road is at 0.4 bar right now, so hardly any water is coming out of taps. (3.2 seconds)
> Is there water in Mill Lane right now?
  [tools] pressure_now -> The sensor in Mill Lane did not answer within 2 seconds. Its pressure is not known right now.
  [agent] I can’t confirm right now, the Mill Lane sensor didn’t respond. (4.5 seconds)
(now the service is off)
> Is there water in Station Road right now?
  [tools] pressure_now -> The sensor service cannot be reached. The pressure is not known right now.
  [agent] I can’t confirm right now, the live sensor service isn’t reachable. (2.6 seconds)
```

Every answer is honest, and no citizen waited longer than five seconds. Two things in the tool take care of that:

- **A time limit.** `timeout=2` says how long an answer may wait for this service. We took the limit and the `try` out and asked for
  Mill Lane again. `httpx` gives up by itself after 5 seconds, so the run stopped with `httpx.ReadTimeout: timed out`. The other
  well-known library, `requests`, has no limit of its own. With it, the run hung for the whole minute.
- **A sentence for the model, in the place of an error.** An error inside a tool is not caught by `ToolNode`. It ends the whole run,
  and the citizen gets no answer at all. So the tool catches what can go wrong on a network, and it says in plain words what Harsh
  may pass on: the pressure is not known.

Catch only the errors that you expect, here the ones of `httpx`. A bare `except Exception` would also hide your own mistakes, and it
would swallow an `interrupt` (chapter 10).

`ToolNode` has a safety net for all the rest: `ToolNode(TOOLS, handle_tool_errors=True)` turns every error into a message for the
model. We tried it here, without the `try`: "Error: ReadTimeout('timed out') Please fix your mistakes." That keeps the run alive, but
it does not tell the model what happened. Your own sentence does. (One kind of error becomes a message without being asked for:
**wrong arguments**, for example a missing ticket number. The model reads "ticket_id: Field required. Please fix the error and try
again." and asks once more.)
:::

:::step{type=try title="Where did the five seconds go?" file="13-agent-graph/watch.py" line="13-34"}
Harsh needed almost five seconds for Mill Lane. Which part was slow? `stream` shows what every node returned, but not how long it
took, and not what happened inside it. For that, programs keep a **trace**: the record of one run, with every piece of work in it, when
the piece began, when it ended, and to which other piece it belongs.

LangGraph and LangChain report every piece while they run, to any object that you hand over under `callbacks`. LangChain has one that
simply keeps the whole record:

```python
record = RunCollectorCallbackHandler()
config = {"configurable": {"thread_id": "98220"}, "callbacks": [record]}
```

`watch.py` runs your graph with it. Then its function `show` prints one line for every piece. What belongs to a piece stands below it,
further to the right:

```bash run
cd /workspace/13-agent-graph && python watch.py "Is there water in Mill Lane right now?"
```

```text
I can’t confirm right now, the Mill Lane sensor didn’t respond.
 5.11 s  LangGraph
 1.76 s      agent
 1.26 s          ChatOpenAI  294 tokens in, 19 out
 0.00 s          should_continue
 2.05 s      tools
 2.05 s          pressure_now  {'street': 'Mill Lane'}
 1.29 s      agent
 1.29 s          ChatOpenAI  345 tokens in, 18 out
 0.00 s          should_continue
```

Read it from the left to the right. The whole run took 5.11 seconds. The tool took 2.05 of them, and that is the sensor that never
answered. Almost all the rest are two calls to the model, one to ask for the tool and one to answer. Your own code, `should_continue`,
costs nothing. So if the citizens wait too long, there are two places to work on: the time limit, and the number of calls.

The tokens tell something too. The second call read 345 instead of 294, because the tool's result is now a part of the conversation.
Try a question about two complaints, and watch the numbers grow with every round:

```bash run
cd /workspace/13-agent-graph && python watch.py "My number is 98220. Any update on my complaints?"
```

We read 298, 374 and 490 tokens there.

A trace helps most when something breaks. This was the end of the run with the unprotected tool from the last step:

```text
 5.03 s      tools    STOPPED: ReadTimeout('timed out')
 5.03 s          pressure_now  {'street': 'Mill Lane'}  STOPPED: ReadTimeout('timed out')
```

**On your own computer** the same record can go to a web page, where you open every line and read what went in and what came out.
LangChain's service for this is **LangSmith**. Your code stays as it is. You make an account on `smith.langchain.com` and an API key,
register your program there once (**+ Agent**, then **Connect an existing agent**) with an id such as `harsh-desk`, and set four
variables before you start your program:

```bash
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY=your-key
export LANGSMITH_AGENT_ID=harsh-desk
export LANGSMITH_AGENT_ENVIRONMENT=local
```

From then on every message goes to that service, with the names, phone numbers and streets in it. Decide first whether you may send
them. There are open tools as well, which keep the record on your own machine. The course **Evals and observability** works with one of
them, and shows how to learn from hundreds of traces.
:::

:::step{type=predict title="Guess first"}
:::question
You forget the edge from `tools` back to `agent`. What happens after the first tool call?
:::
- [ ] The model reads the result anyway, because both nodes share the state
- [x] The run ends with the tool's result, and the citizen gets no answer
- [ ] LangGraph refuses to compile, because the node `tools` has no edge out
:::explain
We tried it: the run ended with the `find_tickets` result as its last message. A node with no outgoing edge ends the
run. The edge back is what makes it a loop.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Who runs `find_tickets`?
:::
- [ ] The model itself, while it is writing its answer
- [ ] OpenAI's servers, because the tool was sent to them with the request
- [x] `ToolNode`, in your own process, after the model asked for it
:::explain
The model only writes a request. Your code decides whether and how to run it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is `create_agent` from the LangChain course, underneath?
:::
- [x] A LangGraph graph like this one, with more around it
- [ ] One single call to the model, which gets all the tools at once
- [ ] A plain Python loop, which has nothing to do with LangGraph
:::explain
A model node, a tool node, a decision and an edge back. `create_agent` adds middleware, structured output and more around the
same loop.
:::
:::

:::step{type=deep-dive title="Go deeper: agents by hand"}
**Why build it yourself?** Your own loop can add nodes anywhere: a check before the answer is sent (chapter 14), a
retrieval grader (chapter 15), an approval before a tool with side effects (chapter 10).

**Limits.** An agent can loop for ever if the model keeps asking for tools. LangGraph's recursion limit stops it with an
error: `invoke(..., {"recursion_limit": 10})`. A counter in the state can stop it more gently, as in chapter 14.

**LangGraph's own report.** `app.stream(..., stream_mode="debug")` tells about every step with a time of its own: a `task` when a
node starts, with its input, a `task_result` when it ends, with what it returned, and a `checkpoint` when the state was saved. It says
nothing about the calls inside a node. That is why this chapter used the callbacks.
:::

:::step{type=recap}
You can now:

- give a model tools with `bind_tools` and read its `tool_calls`;
- run tool calls with `ToolNode`;
- build the agent loop: a model node, a tool node, a conditional edge and an edge back;
- see that tools fix facts, and that advice still needs a source;
- write a tool that asks a live service, with a time limit and a clear sentence for the model;
- see a whole run as a tree, with the time and the tokens of every call.

Next, chapter 14: reflection, a second look before the answer is sent.

:::photo{src="/lesson-images/langgraph/lg-13-notes.webp" alt="Handwritten notes titled The agent loop, a model node, a tool node, one edge back: bind_tools lets the model ask for tools, ToolNode runs the calls, and a conditional edge goes to the tools while the model asks and to END when it answers; agent asks for find_tickets, tools return two tickets, agent asks for both statuses, tools run both, agent answers and the run ends; 3 runs gave 2 paths because the model chooses each turn; with no bind_tools it asked for the number again; with no edge back the run ends on a tool result; a tool error stops the run by default" ai="true"}
One page of notes for this chapter. Its "3 runs, 2 paths" were counted with an earlier model.
:::
:::

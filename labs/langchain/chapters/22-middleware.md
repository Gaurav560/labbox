:::step{type=story title="Ready for real members"}
Navin works. Before the whole co-op uses it, the volunteer who runs the server lists what worries them:

- A tool error (a crop the co-op does not trade) stops the whole run with a Python exception (chapter 11).
- A confused model could go on for a long time, calling tools and costing money. The only limit so far is 9,999 steps
  (chapter 11).
- A member who chats all season makes every call longer and more expensive, until the conversation no longer fits the context
  window (chapters 2 and 15).

Each worry could be fixed inside the agent loop, if you wrote the loop. With `create_agent` you do not change the loop. You
add **middleware**: small pieces of code that run at fixed points, around every model call and every tool call. Each such
point is a **hook**. LangChain ships ready-made middleware for exactly these three problems.

:::mission
Let tool errors reach the model as messages (while internal errors stay private), stop runaway runs after five model
calls, and summarise long conversations automatically.
:::
:::

:::step{type=concept title="Where middleware runs"}
An agent run is a loop: before the agent, the model call, the tool calls, again, after the agent. Middleware hooks into
those points:

| Hook | Runs | Built-in example |
|---|---|---|
| `before_agent` | once, when a run starts | a guard that refuses a message (chapter 24) |
| `before_model` | before each model call | summarising old messages; counting model calls |
| `wrap_model_call` | around each model call | retries, a fallback model, a prompt made per member (chapter 23) |
| `wrap_tool_call` | around each tool call | turning tool errors into messages; retries; audit logs |
| `after_model`, `after_agent` | after each call, after the run | checking what the model wrote |

:::diagram{name="lc-middleware"}
The hooks of one run in which the model asks for a tool, and what the middleware of this chapter does at each.
:::

You pass a list, `create_agent(..., middleware=[a, b, c])`. Before a call the hooks run from the first middleware in the list to
the last, and after it from the last back to the first, like layers around the call. For the three of this chapter any order
works. Nothing else in Navin changes.
:::

:::step{type=history title="Middleware, from web servers to agents"}
:::before{title="Every feature inside the application"}
Early web applications handled logging, sign-in checks and compression inside every page's code, copied again and again.
:::

In **2007** Ruby's **Rack** defined a simple way to stack small components around a web application, each one able to
look at a request before it reached the app and at the response after; Python's **WSGI** (2003) had allowed the same
pattern. Express, Django and almost every web framework since call these components **middleware**. When agents needed
the same thing (logging, limits, retries, safety checks around every step), LangChain 1.0 (**October 2025**) brought the
idea to `create_agent`.

:::solved
**Cross-cutting rules in one place.** A limit, a log or a check is written once and applies to every step of every run.
:::

:::timeline
- **2003** WSGI, Python's web server interface.
- **2007** Rack: stacked middleware for Ruby web apps.
- **2025** Middleware in LangChain 1.0 agents.
:::
:::

:::step{type=concept title="Tool errors: you decide what the model may see" file="22-middleware/bus_errors.py" line="16-20"}
`ToolErrorMiddleware` catches the exceptions of your tools. It then asks a function of yours, with the error and the request:

- the function gives back a **text**: it becomes the tool's result, and the model can explain it to the member;
- the function gives back **`None`**: the exception goes on as before, and the run stops.

`bus_errors.py` is finished. The timetable of the bus stand does not answer, so its tool raises a `TimeoutError`. The program
asks the same question twice, without the middleware and with it:

```bash run
cd /workspace/22-middleware && python bus_errors.py
```

A real run (the model's words will differ):

```text
Without middleware:
  the run stopped with TimeoutError: timetable-db.internal:5432 did not answer
With ToolErrorMiddleware(explain):
  HumanMessage: When does the next bus leave Pimpalgaon?
  AIMessage: [{'name': 'next_bus', 'args': {'stop': 'Pimpalgaon'}, 'id': 'call_x0eshRsg816M3TCaw3b8PKKp', 'type': 'tool_call'}]
  ToolMessage: The timetable does not answer at the moment. Try again in a few minutes.
  AIMessage: The timetable is unavailable right now; please try again in a few minutes.
```

This is the function that decided:

```python
def explain(error: Exception, request) -> str | None:
    if isinstance(error, TimeoutError):
        return "The timetable does not answer at the moment. Try again in a few minutes."
    return None
```

`isinstance(error, TimeoutError)` asks: is this error of the kind `TimeoutError`? And the middleware gets the function itself,
its name without brackets: `middleware=[ToolErrorMiddleware(explain)]`. It calls the function later, when there is an
error.

Look at the error's own text in the first run: the address of a database. The member should never read that, and so the model
should not read it either. Errors can carry worse, such as a password or the place of a file. That is why this
middleware lets nothing through by itself: only what your function turns into a text reaches the model. Everything else
stops the run, and belongs into the log of your program.
:::

:::step{type=task task=tool_errors title="Your turn: which errors the model may see" file="22-middleware/agent.py" line="11-14"}
`on_tool_error(error, request)` gives back `None` for every error, so every error still stops Navin. Make it decide.

The co-op writes its `ValueError`s for people: "The co-op has no rate for garlic." Such a text may go to the model, behind
the name of the tool. All other errors are internal.

| Tool | The error | Give back |
|---|---|---|
| `mandi_price` | `ValueError("The co-op has no rate for garlic.")` | `mandi_price failed: The co-op has no rate for garlic.` |
| `book_storage` | `ValueError("A booking needs at least 1 crate.")` | `book_storage failed: A booking needs at least 1 crate.` |
| any | every other error | `None` |

The name of the tool is in `request.tool_call`. That is the dictionary of a tool call that you know from chapter 10, with
`name`, `args` and `id`.

The usual slip: a text for **every** error, because it looks friendlier. Then the address of the database goes to the model,
and from there to the member.

See it work before you press Check. This line plays the middleware. It calls your function with two errors and a stand-in for
the request:

```bash run
cd /workspace/22-middleware && python -c 'from types import SimpleNamespace; from agent import on_tool_error; request = SimpleNamespace(tool_call={"name": "mandi_price", "args": {"crop": "garlic"}, "id": "call_1"}); print(on_tool_error(ValueError("The co-op has no rate for garlic."), request)); print(on_tool_error(ConnectionError("db.internal:5432 refused"), request))'
```

```text
mandi_price failed: The co-op has no rate for garlic.
None
```

Press **Check**.
:::

:::step{type=concept title="A ceiling on calls, and summaries" file="22-middleware/bus_limits.py" line="17-30"}
Two more middlewares take care of the other two worries. `bus_limits.py` is finished, and shows both with very small numbers,
so that you see them work at once:

```bash run
cd /workspace/22-middleware && python bus_limits.py
```

A real run (the model's words will differ):

```text
A run that may ask the model once:
  HumanMessage: When does the next bus leave Pimpalgaon?
  AIMessage: [{'name': 'next_bus', 'args': {'stop': 'Pimpalgaon'}, 'id': 'call_WzjJM9wE6muOQW2tfme3sZPO', 'type': 'tool_call'}]
  ToolMessage: 14:20
  AIMessage: Model call limits exceeded: run limit (1/1)
A conversation that is summarised from 4 messages on, and keeps the newest one:
  > I am Meera. I wait in Pimpalgaon with 12 crates of tomatoes.
    Meera, take your 12 crates of tomatoes from Pimpalgaon to the market by bus.
    (2 messages in the thread)
  > My brother Anil waits in Ozar.
    Meera, you can pick up Anil in Ozar on the way to the market with your 12 crates of tomatoes.
    (4 messages in the thread)
  > In which village is my brother?
    Your brother Anil is waiting in Ozar.
    (3 messages in the thread)
The thread begins with this message now:

Here is a summary of the conversation to date:

## SESSION INTENT
Help Meera transport 12 crates of tomatoes from Pimpalgaon to the market, potentially picking up her brother Anil in Ozar.

## SUMMARY
- Meera is in Pimpalgaon with 12 crates of tomatoes.
- Anil is waiting in Ozar.
- The prior suggestion was to take the tomatoes by bus and pick up Anil in Ozar along the way. No route or transport feasibility was established.

## ARTIFACTS
None.

## NEXT STEPS
Clarify the destination market and whether a bus can accommodate the crates and stop in Ozar; then suggest a practical route and transport plan.
```

**The first part** has `ModelCallLimitMiddleware(run_limit=1, exit_behavior="end")`. The model asked for the bus, the tool
answered, and then the model was not asked a second time. The last message was written by the middleware. (For real members
you would replace it with a friendlier sentence.)

**The second part** has `SummarizationMiddleware("openai:ai-chat", trigger=("messages", 4), keep=("messages", 1))`. The thread
grew to 2 and then to 4 messages. With the third question there were 5. So a model was asked first to write a summary of the
older 4, and the summary took their place. Meera's own words about her brother are gone from the thread, and the answer is
still right, because the summary has them.

| Middleware | Setting | What it means |
|---|---|---|
| `ModelCallLimitMiddleware` | `run_limit` | the most model calls for **one** question |
| | `thread_limit` | the most model calls for the **whole** conversation, for ever |
| | `exit_behavior` | `"end"`: the run ends with a message. `"error"`: it stops with an exception |
| `SummarizationMiddleware` | the first argument | the model that writes the summary |
| | `trigger` | from how many messages on. A pair, a word and a number |
| | `keep` | how many of the newest messages stay as they are. A pair too |

A summary has a price. It is one more model call each time, and what it leaves out is gone for the model. In return every
later call is shorter.
:::

:::step{type=task task=limits_and_summaries title="Your turn: add the middleware" file="22-middleware/agent.py" line="17-24"}
`navin_agent()` builds Navin without any middleware. Give it all three:

| Worry | What should happen |
|---|---|
| a tool raises an error | your `on_tool_error` decides what the model reads |
| the model asks for tools again and again | after **5** model calls for one question the run ends, with a message and not with an exception |
| a conversation gets long | from **8** messages on, `openai:ai-chat` writes a summary, and the newest **4** messages stay as they are |

Two usual slips. `ToolErrorMiddleware(on_tool_error())` with brackets behind the name calls your function right away, without an
error to look at, and stops. And `thread_limit=5` in place of `run_limit=5`: Navin would answer a few questions and then
refuse this member for ever.

See it work before you press Check. `main.py` is a conversation with six turns:

```bash run
cd /workspace/22-middleware && python main.py
```

Press **Check**.
:::

:::step{type=try title="An error explained, and a conversation summarised"}
First the error. This shows every message of one run:

```bash run
cd /workspace/22-middleware && python -c 'from agent import navin_agent; [print(type(m).__name__, "|", m.content or m.tool_calls) for m in navin_agent().invoke({"messages": [{"role": "user", "content": "Please look up the garlic rate of today with your tool."}]}, {"configurable": {"thread_id": "try"}})["messages"]]'
```

A real run (your words will differ):

```text
HumanMessage | Please look up the garlic rate of today with your tool.
AIMessage | [{'name': 'mandi_price', 'args': {'crop': 'garlic'}, 'id': 'call_avsdqmk66GJ0wm0OTrpGarRj', 'type': 'tool_call'}]
ToolMessage | mandi_price failed: The co-op has no rate for garlic: it trades onion, tomato and grapes.
AIMessage | Sorry, we don’t have a garlic rate. Our co-op lists rates for onions, tomatoes, and grapes.
```

The tool raised a `ValueError`, your function turned it into a message, and the model explained it. In chapter 11 the same
error stopped the run.

Now the conversation with Ravi, also a real run:

```text
$ python main.py
> Please look up today's garlic rate with your tool.
Sorry, our co-op tool has no garlic rate. It only lists onion, tomato, and grape rates.
  (4 messages kept in the thread)

> Hello, I am Ravi. I grow onions in Lasalgaon.
Hello Ravi! We help members who grow onions, grapes, and tomatoes near Nashik. What would you like to know?
  (6 messages kept in the thread)

> What is the onion rate today?
Today’s onion rate is ₹1,850 per quintal.
  (6 messages kept in the thread)

> And what does storing 40 crates for 10 days cost?
Storing 40 crates for 10 days costs ₹800.
  (6 messages kept in the thread)

> And for 20 days?
Storing 40 crates for 20 days costs ₹1,600.
  (6 messages kept in the thread)

> Thank you. What did I say I grow?
You said you grow onions.
  (8 messages kept in the thread)

the thread now starts with: HumanMessage 'Here is a summary of the conversation to date:\n\n## SESSION INTENT\nHelp Ravi, an onion grower in Lasalgaon, with today’s onion mandi rate and storage costs.\n\n## '
```

Watch the number of messages: 4, 6, 6, 6, 6, 8. Before every model call the middleware counts them, and with 8 or more it asks for
a summary first.

- **Turn 1** used the tool, and that makes 4 messages: the question, the tool call, the result, the answer. **Turn 2** needed no
  tool, so 2 more.
- **Turn 3** began with 6. The question, the tool call and the result made 9. So a summary was written before the model went on.
  It took the place of the older 5, the newest 4 stayed, and with the answer there were 6 again. Turns 4 and 5 did the same.
- **Turn 6** needed no tool. The model was asked once, with 7 messages in the thread, and the answer is the eighth.

So after a turn there are never more than 8, however long Ravi talks. Your numbers can be different ones, because the model
decides in which turn it uses a tool.

The last line shows what stands at the beginning of the thread now: a message with the summary, in the place of the first ones.
Ravi's introduction is gone, and Navin still knows his crop.
:::

:::step{type=predict title="Guess first"}
:::question
A tool cannot reach the database and stops with a `ConnectionError` that names the server's address. What happens with your
`on_tool_error`?
:::
- [x] The run stops, and the model never reads the address
- [ ] The model explains the problem to the member in simple words
- [ ] The tool is called again, until the database answers
:::explain
For every error that is not a `ValueError` your function gives back `None`. The error goes on as if there were no middleware, and
your program can write it into its log. Nothing is tried again. For that there is `ToolRetryMiddleware`.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`ModelCallLimitMiddleware(run_limit=5, exit_behavior="end")` stops a run. What does the member get?
:::
- [ ] An exception, which your program has to catch
- [x] A message that says that the limit was reached
- [ ] The best answer that the model could find in five calls
:::explain
You saw the text: `Model call limits exceeded: run limit (1/1)`. It comes from the middleware, not from the model. With
`exit_behavior="error"` it would be an exception.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A conversation has been summarised twice. The member asks about something from the very first message. What can the model know
about it?
:::
- [ ] Everything, because the checkpointer keeps all messages
- [ ] Nothing, because old messages are deleted without a trace
- [x] What the two summaries kept of it
:::explain
The first summary took the place of the oldest messages, and the second was written from the first one and what came after it.
(The checkpointer does keep the older states of the thread. But the model is only sent the newest one.)
:::
:::

:::step{type=deep-dive title="Go deeper: more built-in middleware"}
**Retries.** A timetable that does not answer now may answer in two seconds. `ToolRetryMiddleware(max_retries=2)` runs a failed
tool again, after about one second, and then once more after about two. We tried it with the bus stand's timetable. Two things need
care:

- When the last try fails too, it gives the error's own text to the model. The model read "TimeoutError: timetable-db.internal:5432 did
  not answer", the address that nobody should see. With `on_failure="error"` the error goes on instead. Put `ToolErrorMiddleware` in
  front of it in the list, and your function has the last word again.
- A second try of a booking can be a second booking. So name the tools that may be repeated: `tools=["next_bus"]`.

`ModelRetryMiddleware` does the same for the calls of the model. It writes the error into the answer, unless you give it
`on_failure="error"` too.

**A second model.** `ModelFallbackMiddleware("openai:...", "anthropic:...")` asks these models, one after the other, when the agent's own
model fails.

**Per-tool limits.** `ToolCallLimitMiddleware(tool_name="book_storage", run_limit=1)` allows one booking per run.

**Count tokens, not messages.** Eight messages are a good number for a lesson. For real members the length matters:
`trigger=("tokens", 4000)`. Chapter 27 does it this way.

**What a summary never sees.** It reads only the newest 4,000 tokens of the messages that it replaces. We put five very long
messages into a thread, and the two oldest never reached the summary, without any warning. The setting is
`trim_tokens_to_summarize`.

**Context editing.** `ContextEditingMiddleware` clears old tool results from the conversation, a lighter alternative to
summaries when tool results are long.
:::

:::step{type=recap}
You can now:

- explain where middleware runs in the agent loop;
- turn chosen tool errors into messages and keep the rest private;
- limit the model calls of a run, and summarise long threads;
- read the cost and the loss of a summary.

Next, chapter 23: writing your own middleware.

:::photo{src="/lesson-images/langchain/lc-22-notes.webp" alt="Handwritten notes about middleware: Middleware runs at fixed hooks around every model call and tool call. ToolErrorMiddleware turns the errors you choose into messages. Other errors stop the run and stay out of the model's sight. ModelCallLimitMiddleware ends a run after 5 model calls. SummarizationMiddleware replaced older messages with a summary. Our thread stayed at 8 messages or fewer." ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="Middleware the co-op writes itself"}
The built-in middleware covered the common problems. Two of the co-op's needs are its own:

- Ravi prefers Marathi, Asha English. Navin should know who it is talking to and answer in their language, without a
  separate agent for each member.
- The co-op's auditor wants a record of every tool Navin runs, for whom, with which arguments. Rates and bookings
  touch money; "the AI did it" is not an answer an auditor accepts.

Both are a few lines of **your own middleware**, written as decorated functions. A **decorator** is the `@name` line
above a function: it hands the function to `name`, which returns a wrapped version. Here `@dynamic_prompt` builds the
system prompt before each model call, and `@wrap_tool_call` wraps every tool call.

:::mission
Write a dynamic prompt made for each member, and an audit hook that records every tool call before it runs.
:::
:::

:::step{type=history title="Cross-cutting concerns"}
:::before{title="The same lines in every function"}
Logging, permission checks and timing were once copied into every function that needed them, and forgotten in some.
:::

In **1997** Gregor Kiczales and colleagues at Xerox PARC described needs like these, which "cross-cut" a whole program
(today they are called **cross-cutting concerns**), and proposed **aspect-oriented programming** to write each one once
and apply it around many functions. Python's **decorators** (Python 2.4, 2004) gave a light version of the idea: `@something` above a function
wraps it with extra behaviour. LangChain's middleware decorators are the same idea for an agent: you write a function,
the decorator places it at the right point of every run.

:::solved
**Written once, applied everywhere.** The audit cannot be forgotten in one tool, because it is not in any tool.
:::

:::timeline
- **1997** Aspect-oriented programming at Xerox PARC.
- **2004** Decorators in Python 2.4.
- **2025** Middleware decorators for LangChain agents.
:::

The entrance of **Xerox PARC** in Palo Alto, where aspect-oriented programming was proposed in 1997, one of many ideas from the lab that shaped how software is built.

:::photo{src="/lesson-images/langchain/xerox-parc.webp" alt="The entrance of the Xerox PARC research centre: a low modern building among trees, with a sign at the front" credit="Coolcaesar at English Wikipedia" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AParcentrance.jpg"}
The entrance to Xerox PARC in Palo Alto, California.
:::
:::

:::step{type=concept title="A prompt made for each call" file="23-custom-middleware/bus_prompt.py" line="8-18"}
Until now the system prompt was one fixed text. `@dynamic_prompt` replaces it by a function that runs **before every model
call** and gives back the system prompt for this one call. `bus_prompt.py` is finished. The bus stand's helper has to know what
time it is, and that is different in every run:

```python
@dynamic_prompt
def prompt_with_the_time(request: ModelRequest) -> str:
    now = request.runtime.context["now"]
    return f"{PROMPT} The time is {now}."


agent = create_agent("openai:ai-chat", tools=[], context_schema=dict, middleware=[prompt_with_the_time])
```

```bash run
cd /workspace/23-custom-middleware && python bus_prompt.py
```

A real run (the words will differ):

```text
14:05 | No, the 14:20 bus hasn’t left yet.
14:40 | Yes, the 14:20 bus has already left.
```

One agent, the same question twice, and two different right answers, because the instructions were different.

`request` is what is about to be sent to the model. Through `request.runtime.context` you reach the **context**, the values that
your program passed to this run with `context=...` (chapter 12). Here it is a dictionary with the time. In the next task it is
a `Member`, so you read its parts with a dot, as in `member.name`.

The decorator turns the function into middleware, and the agent gets it in the list, by its name. You never call it yourself.
The same hook can add the date (chapter 13's "next Monday") or the facts that Navin has saved about a member (chapter 27).
:::

:::step{type=task task=member_prompt title="Your turn: a prompt for each member" file="23-custom-middleware/agent.py" line="20-25"}
`member_prompt(request)` gives back `SYSTEM` for everyone. Make the prompt say who is asking, and in which language to answer:

| The member in the context | The prompt |
|---|---|
| `Member("M-104", "Ravi", "Marathi")` | `SYSTEM`, and then ` You are talking to Ravi. Answer in Marathi.` |
| `Member("M-221", "Asha", "English")` | `SYSTEM`, and then ` You are talking to Asha. Answer in English.` |

The first line of the function reads the member for you.

Two usual slips. A space is missing after `SYSTEM`, and the model reads "guess them yourself.You are talking to Ravi." Or the
word `Marathi` stands in the text itself, and then Asha gets Marathi too.

See it work before you press Check. `main.py` asks the same question for both members. (The audit log at the end stays empty
until the next task.)

```bash run
cd /workspace/23-custom-middleware && python main.py
```

Press **Check**.
:::

:::step{type=concept title="Wrapping every tool call" file="23-custom-middleware/bus_timer.py" line="20-32"}
`@wrap_tool_call` turns a function into middleware that stands **around** each tool call. It gets two things:

- `request`: the call. `request.tool_call` is the dictionary with the tool's `name`, its `args` and an `id`.
- `handler`: the way on to the tool. `handler(request)` runs the tool and gives you its result, a `ToolMessage`.

What you give back is what the model reads. `bus_timer.py` is finished, and has two such wrappers:

```python
@wrap_tool_call
def take_the_time(request, handler):
    start = time.perf_counter()
    result = handler(request)
    print(f"  {request.tool_call['name']} took {time.perf_counter() - start:.1f} seconds and gave {result.content}")
    return result


@wrap_tool_call
def strike(request, handler):
    return ToolMessage(content="The bus drivers are on strike today.", tool_call_id=request.tool_call["id"])
```

```bash run
cd /workspace/23-custom-middleware && python bus_timer.py
```

A real run (the words will differ):

```text
take_the_time
  next_bus took 0.5 seconds and gave 14:20
  answer: The next bus from Pimpalgaon leaves at 2:20 PM.
strike
  answer: No buses are running today because the drivers are on strike.
```

The first wrapper does something before the tool runs and something after it, and hands the result on. The second one never
calls `handler`, so the tool does not run at all. The model gets the wrapper's own message, with the `id` of the call that it
answers, and believes it. That is how you **block** a tool.

So the wrapper is a gate. You decide whether the call goes through, and you always hand something back. If you forget the
`return`, the run stops with `NotImplementedError: Unsupported message type: <class 'NoneType'>`. And every call of `handler`
runs the tool once more. For a tool that books something, that would be a second booking.

:::diagram{name="lc-wrap-tool"}
One real tool call of this chapter, with `audit_tools` around it. You write it in the next task.
:::
:::

:::step{type=task task=audit_tools title="Your turn: the audit log" file="23-custom-middleware/agent.py" line="28-32"}
`audit_tools(request, handler)` lets every tool run and writes nothing down. Make it append one line to `AUDIT` for each call:

| The call | The line |
|---|---|
| Asha (M-221) asks, and the model calls `storage_cost` with 25 crates and 8 days | `M-221 storage_cost {'crates': 25, 'days': 8}` |
| Ravi (M-104) asks, the model calls `mandi_price` with `garlic`, and the tool fails | `M-104 mandi_price {'crop': 'garlic'}` |

A line is **one** text: the member's id, the name of the tool and its arguments, with a space between them. The member is in
`request.runtime.context`, as in the first task. The last line of the function is right already.

The usual slip is in the second row. If you run the tool first and write the line afterwards, a call that fails leaves no trace.
An auditor wants to see the attempts too.

See it work before you press Check. Now the audit log at the end has two lines:

```bash run
cd /workspace/23-custom-middleware && python main.py
```

Press **Check**.
:::

:::step{type=try title="Marathi for Ravi, English for Asha, and an audit log"}
A real run (your words will differ):

```text
$ python main.py
[Ravi, Marathi] रवि, २५ क्रेट ८ दिवस ठेवण्याचा खर्च ₹४०० आहे.

[Asha, English] Storing 25 crates for 8 days costs ₹400.

audit log:
   M-104 storage_cost {'crates': 25, 'days': 8}
   M-221 storage_cost {'crates': 25, 'days': 8}
```

The same question, the same agent, two members. Ravi's answer says in Marathi: "Ravi, keeping 25 crates for 8 days costs ₹400."
Even the digits are Marathi ones: `४००` is 400. We asked for Ravi 8 times, and all 8 answers were in Marathi with the right
amount. Both amounts came from the tool, 25 × 8 × 2.

The audit log has a line for each tool call, with who asked. No tool had to be changed for it. If the co-op adds a tenth tool
next year, its calls are in the log from the first day.
:::

:::step{type=example title="Which tools may the model see now?" file="23-custom-middleware/bus_ticket.py" line="38-43"}
So far an agent offered the same tools from the first message to the last. Sometimes that is too much. A traveller who has no
ticket cannot cancel one, so why should the model know a tool for it? Every tool that is offered costs tokens, and it is one more
thing that can be chosen by mistake.

`@wrap_model_call` stands around every call of the **model**, as `@wrap_tool_call` stands around every call of a tool. In
`request.tools` are the tools that are about to be offered, and `request.override(...)` makes a copy of the request with
something changed in it. `bus_ticket.py` is finished:

```python
@wrap_model_call
def tools_for_now(request, handler):
    tools = [t for t in request.tools if t.name != "cancel_seat" or request.state.get("ticket")]
    print("    offered:", ", ".join(t.name for t in tools))
    return handler(request.override(tools=tools))
```

How does the wrapper know who has a ticket? From **a field of our own in the state**. Until now the state held the messages and
nothing else. A small class adds what your agent needs, and `create_agent` gets it as `state_schema=BusState`:

```python
class BusState(AgentState):
    ticket: NotRequired[str | None]        # NotRequired: at the beginning the field is not there
```

A tool fills the field. For that it gives back a `Command` instead of a text. `update` says what changes in the state: the
ticket, and the message that the model should read as the tool's result:

```python
    answer = ToolMessage(f"Booked: ticket {ticket}, the {bus} bus.", tool_call_id=runtime.tool_call_id)
    return Command(update={"ticket": ticket, "messages": [answer]})
```

The program is one conversation with three messages. Ticket T-30 belongs to somebody else:

```bash run
cd /workspace/23-custom-middleware && python bus_ticket.py
```

A real run (the words will differ):

```text
> Please cancel ticket T-30 for me.
    offered: book_seat
  I can only book seats on the Pimpalgaon-to-Lasalgaon bus, not cancel tickets.
    in the state: None
> Then book me a seat on the 14:20 bus.
    offered: book_seat
    offered: book_seat, cancel_seat
  Your seat on the 14:20 bus is booked; your ticket is T-31.
    in the state: T-31
> I am ill. Please cancel my seat.
    offered: book_seat, cancel_seat
    offered: book_seat
  Your seat is cancelled.
    in the state: None
sold: {'T-30': '14:20'}
```

- **First message.** The model cannot cancel anything, however nicely it is asked. It does not even know that such a tool exists.
- **Second message.** The wrapper runs before every call of the model. So the new tool is there at once, in the same run, as soon
  as the ticket stands in the state.
- **Third message.** Look at `cancel_seat` in the file. It has no parameter for the number. It reads the ticket from
  `runtime.state`, and only the two tools ever write there. That is the rule from chapter 12 again: what your code knows for
  certain is not asked of the model.

You know three places now where an agent finds something that is not in the messages:

| | Who writes it | How long it lasts |
|---|---|---|
| the **context** (chapter 12) | your app, when it starts a run | one run |
| the **state** | the agent, its tools and its middleware | one conversation, if there is a checkpointer (chapter 15) |
| the **store** (chapter 27) | the tools | as long as you like |

The model sees nothing of all three, unless a tool or a prompt tells it.

**The same wrapper can choose the model.** A long conversation goes to a strong model, a short one to a quick and cheap one. This
lab has only one chat model, so these lines are for a project of your own:

```python
QUICK = init_chat_model("openai:gpt-6-luna", reasoning_effort="none")
STRONG = init_chat_model("<another provider:model>")

@wrap_model_call
def pick_model(request, handler):
    return handler(request.override(model=STRONG if len(request.messages) > 10 else QUICK))
```

Before you pay for the strong one, measure whether the quick one is good enough for your questions. Chapter 26 shows how.
:::

:::step{type=predict title="Guess first"}
:::question
In `audit_tools` you write the line into `AUDIT`, but in the last line you forget the word `return` in front of
`handler(request)`. What happens?
:::
- [ ] Nothing bad: the tool runs, and its result goes to the model all the same
- [x] The tool runs, and then the whole run stops with an error
- [ ] The tool does not run, because nobody waits for its result
:::explain
`handler(request)` ran the tool. But your wrapper handed back `None`, and the agent cannot use that as a message. With a booking
this would be the worst case: the crates are booked, and the member sees an error.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A member asks one question, and the model needs one tool call for it. How often does the `@dynamic_prompt` function run?
:::
- [ ] Once, when the agent is created
- [ ] Once, when the question comes in
- [x] Twice, once before each model call
:::explain
The model is asked once before the tool and once after it, and each time the prompt is made new. That is why it can use
things that change: the time, the member, or a fact that was saved a moment ago.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the audit line belong **before** `handler(request)`, and not after it?
:::
- [x] So that a call is recorded too when its tool stops with an error
- [ ] So that the tool can read the line while it is working
- [ ] So that the model waits until the line has been checked
:::explain
A tool that fails raises an error, and everything after `handler(request)` is skipped. Failed attempts are often the most
interesting lines of an audit.
:::
:::

:::step{type=deep-dive title="Go deeper: writing middleware"}
**Classes for bigger middleware.** Subclass `AgentMiddleware` to combine several hooks with shared settings, as the
built-in middleware does.

**State.** A middleware class can bring its own field for the state along (`state_schema` in the class), for example a counter.
Then every agent that uses the middleware has the field, too.

**Order matters.** We checked it with two middlewares, A and then B in the list. `before_model` ran A, B. `after_model` ran B, A.
And A's `wrap_tool_call` stood around B's. So put guards first (chapter 24): then a message that is refused never reaches the
rest.
:::

:::step{type=recap}
You can now:

- build a system prompt for each call with `@dynamic_prompt` and the context of the run;
- wrap every tool call with `@wrap_tool_call`: `handler` runs the tool, and the wrapper always hands a message back;
- block a tool with a message of your own;
- offer the model only the tools that make sense at the moment, with `@wrap_model_call` and a field of your own in the state;
- serve every member from one agent, in their own language;
- keep an audit of every tool call, outside the tools.

Next, chapter 24: guardrails. Aadhaar numbers that never reach the model, messages that are refused before the model is asked,
and a stranger who gives your agent orders.

:::photo{src="/lesson-images/langchain/lc-23-notes.webp" alt="Handwritten notes about custom middleware: A decorator wraps a function with extra behaviour. dynamic_prompt builds the system prompt before every model call. One agent answered Ravi in Marathi and Asha in English. wrap_tool_call runs around each tool call; handler(request) runs the tool. A wrapper that returns nothing stops the run. To block a call, return your own ToolMessage." ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="What happened inside c060?"}
In chapter 1 you saw c060's reply and the list of tools it used. You did not see the order, how long each step took, how
many tokens each model call read, or which call decided to answer anyway. For one answer you could print the messages
and puzzle it out. For a week of traffic, or for a trader on the phone saying "it is slow today", you need a record of
every step, kept the same way for every request, that a tool can search and draw.

That record is a **trace**, and the steps in it are **spans**. Almost every observability tool speaks the same format for
them, OpenTelemetry, and since 2024 OpenTelemetry has names for the steps of an AI application: a model call, a tool call,
an agent turn. In this chapter you add those spans to Ledgerline by hand, so that you know exactly what each one means
before a library starts adding them for you.

:::mission
Record a span for every model call with the GenAI attribute names (operation, provider, model, finish reason, tokens);
then put tool calls and model calls inside one agent span per turn, so each trader message becomes one trace.
:::
:::

:::step{type=history title="From Dapper to OpenTelemetry"}
In 2010 Google published a paper about **Dapper**, the tracing system it ran inside its own services. One search request
touched hundreds of programs, and Dapper followed it through all of them: every unit of work got a start time, an end time,
a name, and the id of the work that caused it. Those units are spans; a request's spans, joined by their parent ids, form a
tree, the trace.

Open-source copies followed (Twitter's Zipkin in 2012, Uber's Jaeger, built in 2015), then two competing standards, OpenTracing
and OpenCensus, which merged in 2019 into **OpenTelemetry**. OpenTelemetry's **semantic conventions** fix the names, so
that "the model that answered" is `gen_ai.response.model` in every tool. The GenAI conventions are still marked
"Development", which means that names may change. In June 2026 they moved into a project of their own, and that project's
first release, 0.1.0 on 21 November 2026, renamed several of them. You will meet that in chapter 3. This course uses the
names of 0.1.0.

:::photo{src="/lesson-images/evals-and-observability/clocking-off-1940.webp" alt="A crowd of women factory workers in overalls and caps gathered at a row of clocks, punching their time cards" credit="Ministry of Information Photo Division" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Munitions_Production_in_Britain,_1940-_Clocking_Off_D673.jpg"}
Munitions workers clocking off at an ordnance factory in Britain, 1940. A time card holds the same three things a span does: who, when it started, when it ended.
:::
:::

:::step{type=concept title="A span, and the GenAI names" file="02-spans-by-hand/ledgerline/agent.py" line="30-54"}
A span has a **name**, a **kind**, a start and an end, **attributes** (key and value), and a parent.

Here is one in Python, only to read. When Ledgerline searches the handbook, it first asks an embedding model to turn the
question into a list of numbers (`ledgerline/handbook.py`). A span around that call would look like this:

```python
with TRACER.start_as_current_span("embeddings lab-embed", kind=SpanKind.CLIENT, attributes={
        "gen_ai.operation.name": "embeddings", "gen_ai.request.model": "lab-embed"}) as span:
    reply = client.embeddings.create(model="lab-embed", input=query)              # the work being timed
    span.set_attribute("gen_ai.usage.input_tokens", reply.usage.prompt_tokens)    # known only now
```

`start_as_current_span` starts the clock, and makes this span the **current** one: any span started inside the `with`
block becomes its child. The block's end stops the clock, also when the block is left by a `return` or by an error.
`TRACER` comes from `ledgerline/telemetry.py`.

The GenAI conventions name three kinds of step that Ledgerline has:

| Step | Span name | Kind | Attributes |
|---|---|---|---|
| one model call | `chat {model}` | CLIENT (another service does the work) | `gen_ai.operation.name` = chat, `gen_ai.provider.name`, `gen_ai.request.model`, then `gen_ai.response.model`, `gen_ai.response.finish_reasons`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` |
| one tool call | `execute_tool {tool}` | INTERNAL | `gen_ai.operation.name` = execute_tool, `gen_ai.tool.name`, `gen_ai.tool.call.id` |
| one agent turn | `invoke_agent {agent}` | INTERNAL | `gen_ai.operation.name` = invoke_agent, `gen_ai.agent.name` |

Two rules from the conventions matter here. Set what you know **before** the call (the request) when the span starts,
and what you learn **after** it (the response, the tokens) on the span before it ends. And do not record the messages'
text by default: prompts and replies can hold traders' details, so the conventions make content an opt-in. Ledgerline's
spans carry counts and names, not words.

Check yourself: Ledgerline asks for `lab-chat`. Why record both `gen_ai.request.model` and `gen_ai.response.model`? (What
you asked for and what answered can differ: an alias, a router or a gateway can change it. Cost and quality belong to
the model that answered.)
:::

:::step{type=example title="Worked example: a span around one function"}
Only to read; it is not in your project. A span around the GSTIN check:

```python
from opentelemetry.trace import SpanKind

with TRACER.start_as_current_span("validate gstin", kind=SpanKind.INTERNAL, attributes={"ledgerline.gstin_state": g[:2]}) as span:
    result = gstin.validate(g)
    span.set_attribute("ledgerline.gstin_valid", result["valid"])
```

1. Attributes that are not in the conventions get your own prefix (`ledgerline.`), so they never clash with standard ones.
2. A value set after the work (`gstin_valid`) is as normal as one set at the start.
3. If `validate` raised an exception, the `with` block would record it on the span, mark the span as an error, and let the
   exception continue: tracing never swallows errors.
:::

:::step{type=task task=chat_span title="Your turn: a span for every model call" file="02-spans-by-hand/ledgerline/agent.py" line="38-41"}
`show_spans.py` asks Ledgerline one recorded question (c012), keeps its spans in memory instead of sending them to a server,
and prints them as a tree. It needs the replay server:

```bash run
ledgerline-replay start
```

```bash run
cd /workspace/02-spans-by-hand && python show_spans.py
```

Before you write anything, it prints the reply and nothing else: the model was called twice, and nothing recorded it. Change
`Ledgerline.answer` so that **every call of the model leaves one span**:

1. Name, kind and attributes are the first row of the table in the step before the example. The model's name is in `MODEL`.
   The provider is `openai`: the gateway speaks OpenAI's API, and so does the client.
2. Three of the seven attributes are known before the call, four only when the reply is here. The model that answered is in
   `reply.model`. The token counts are in `reply.usage`, under OpenAI's own names: `prompt_tokens` for what the model read,
   `completion_tokens` for what it wrote. The finish reasons are a **list**, one for each choice in `reply.choices`.
3. The span times the model call and nothing else. The rest of the round stays outside it.

Run it again. Captured in this lab, with this task done and the next one not yet:

```text
reply: The GST on a saree priced at Rs 1,001 is 12%.
chat lab-chat [CLIENT] 1253 ms {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat", "gen_ai.response.model": "lab-chat", "gen_ai.response.finish_reasons": ["tool_calls"], "gen_ai.usage.input_tokens": 431, "gen_ai.usage.output_tokens": 22}
chat lab-chat [CLIENT] 1142 ms {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat", "gen_ai.response.model": "lab-chat", "gen_ai.response.finish_reasons": ["stop"], "gen_ai.usage.input_tokens": 483, "gen_ai.usage.output_tokens": 18}
```

Look at the response model: the LabBox gateway answers as `lab-chat`, the alias, not the provider's model name. Behind a
gateway, `gen_ai.response.model` is whatever the gateway says, which is one more reason to record both. Look also at the left
edge: neither span is indented. Each of them has no parent, so each is a trace of its own, and nothing says that the two
belong to the same question. The next task repairs that. Press **Check**.
:::

:::step{type=task task=tool_spans title="Your turn: one turn, one trace" file="02-spans-by-hand/ledgerline/agent.py" line="36-54"}
One message from a trader should become **one trace**, with everything Ledgerline did for it inside:

1. One agent span for each call of `answer`, the last row of the table. The agent is called `ledgerline`. It covers all the
   rounds of the loop, and both ways out of it: the reply, and the apology after six rounds.
2. One span for each tool call, the second row of the table. In the loop, `call.function.name` is the tool and `call.id` is
   the id that the model gave to this call.
3. The chat spans and the tool spans are all **children of the agent span**. A chat span ends when the model's reply is
   there, so no tool runs inside one.

Nothing has to pass a parent along. Ask yourself which span is the current one at the moment each new span starts.

```bash run
cd /workspace/02-spans-by-hand && python show_spans.py
```

Captured in this lab with the finished code:

```text
reply: The GST on a saree priced at Rs 1,001 is 12%.
invoke_agent ledgerline [INTERNAL] 2383 ms {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "ledgerline"}
  chat lab-chat [CLIENT] 1240 ms {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat", "gen_ai.response.model": "lab-chat", "gen_ai.response.finish_reasons": ["tool_calls"], "gen_ai.usage.input_tokens": 431, "gen_ai.usage.output_tokens": 22}
  execute_tool lookup_rate [INTERNAL] 0 ms {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "lookup_rate", "gen_ai.tool.call.id": "call_iiNZYE5J3Q1W5ut4YcqNS3ya"}
  chat lab-chat [CLIENT] 1143 ms {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat", "gen_ai.response.model": "lab-chat", "gen_ai.response.finish_reasons": ["stop"], "gen_ai.usage.input_tokens": 483, "gen_ai.usage.output_tokens": 18}
```

Read the tree. The first model call ended with `tool_calls` and had read 431 tokens. The tool took no measurable time. The
second call read 483 tokens (the same 431, the model's own tool call, and the tool's result) and ended with `stop`. One trader
message, two model calls, and the second paid again for everything the first one had read. The trader waited 2.4 seconds, and
the model had almost all of them. (The replay server waits as long as the real answers took, so these times are real; yours
will differ by a few milliseconds.) Press **Check**. It also plays a turn in which the model asks for two tools at once, and one
that ends with the apology, and looks for the right spans there.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is the model call's span kind CLIENT, and the tool call's INTERNAL?
:::
- [ ] CLIENT marks the calls that cost money; INTERNAL marks the ones that are free
- [x] The model call waits for another service; the tool runs inside Ledgerline's own process
- [ ] CLIENT marks what the trader, our client, gets to see; INTERNAL marks what stays hidden
:::explain
The kind says where the work happens. A CLIENT span waits for a remote service (here the gateway, and the model behind it).
An INTERNAL span is work in this process. It has nothing to do with the price, or with who reads the result.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The tool spans appear as separate traces, outside the agent span. What went wrong?
:::
- [ ] They have the wrong kind: an INTERNAL span needs a CLIENT span as its parent
- [ ] They carry no `gen_ai.tool.call.id`, so nothing connects them to the agent
- [x] They started outside the agent span's `with` block, where it is not the current span
:::explain
`start_as_current_span` makes a span the parent of everything that starts inside its block. A span that starts elsewhere has
no parent, and begins a trace of its own. The kind and the call's id describe a span; they never decide its parent.
:::
:::

:::step{type=deep-dive title="Go deeper: spans in practice"}
- **Errors.** `span.record_exception(e)` and `span.set_status(Status(StatusCode.ERROR))` mark a failed step; the `with`
  block does both for an exception that escapes it. A tool that returns `{"error": ...}` without raising needs its own
  attribute, like `error.type`.
- **Content capture.** The conventions have opt-in attributes for the messages (`gen_ai.input.messages`,
  `gen_ai.output.messages`). Chapter 5 turns them on and keeps traders' PAN numbers out.
- **Cardinality.** Span names stay low-cardinality (`chat lab-chat`, not `chat for trader T101`); details go into
  attributes, so tools can group spans by name.
- **Sources:** OpenTelemetry semantic conventions for generative AI (now in the `semantic-conventions-genai` repository):
  model spans, agent spans, `execute_tool`; Sigelman et al., "Dapper, a Large-Scale Distributed Systems Tracing
  Infrastructure", Google technical report, 2010.
:::

:::step{type=recap}
You can now:

- say what a span and a trace are, and why one standard (OpenTelemetry) names them;
- record a CLIENT span per model call with the GenAI request and response attributes, and the token counts;
- nest tool and model spans inside one agent span, so one trader message is one trace;
- read a trace tree and see where the time and the tokens went.

Next, chapter 3: sending those spans to a Collector, and on to a real trace UI, Phoenix.
:::

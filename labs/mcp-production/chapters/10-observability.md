:::step{type=story title="Which call was slow?"}
The platform team's dashboard shows that Opsdesk's `/mcp` endpoint got slow on Tuesday evening. Fine, but slow at
**what**? Every MCP request is the same `POST /mcp`: a quick `search_incidents` and a 12-second archive export look
identical to a web server's metrics. And when an assistant's answer was wrong, nobody can tell which tools it called,
in what order, or which of them failed.

Logs (like `export_logs`'s one line per export) tell you what one server did. **Traces** tell you what one request did, across every program it
touched: the assistant, its model call, Opsdesk, Opsdesk's own model call. Each piece of work is a **span** (a name, a
start, a duration, attributes, a status), spans nest inside each other, and all the spans of one request share a
**trace id**.

The 2026-07-28 specification itself points here: it deprecates MCP's own logging and says to use OpenTelemetry for
observability. Spring Boot 4 has an OpenTelemetry starter. It records HTTP requests already; it knows
nothing about MCP tools. That part is yours.

:::mission
Record a span for every tool call, named and tagged with OpenTelemetry's MCP conventions, with failed calls marked;
then continue the caller's trace when a request brings its trace context in `_meta`.
:::
:::

:::step{type=history title="A box that remembers the flight"}
In 1953 and 1954 several de Havilland Comet airliners, the first jets in passenger service, broke up in the air, and
investigators had almost nothing to tell them what had happened in the last minutes. David Warren, a chemist at
Australia's Aeronautical Research Laboratories in Melbourne, proposed a device that would record the crew's voices and
the instruments' readings, in a box built to survive the crash. His prototype was working by 1958.

:::photo{src="/lesson-images/mcp-servers/flight-recorder-warren.webp" alt="An elderly man in glasses sitting behind an open orange box with tape reels inside, and an older recorder in a case beside it" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Dave_Warren_with_BlackBox_Prototype.jpg"}
David Warren with his prototype flight recorder. The "black box" records what happened while it happens, so that people who were not there can understand it later.
:::

A trace is a flight recorder for a request: written while it runs, read by someone else, later, when something went
wrong.
:::

:::step{type=concept title="Spans for tools" file="10-observability/src/main/java/com/opsdesk/SpanLog.java" line="1-42"}
OpenTelemetry's semantic conventions for MCP (still marked "development") say how to name and tag MCP spans, so every
tracing tool can read them the same way:

| On the span | For Opsdesk |
|---|---|
| name: method and target | `tools/call search_incidents` |
| `mcp.method.name` | `tools/call` |
| `gen_ai.operation.name` | `execute_tool` |
| `gen_ai.tool.name` | `search_incidents` |
| `error.type` | `tool_error` when the tool answered `isError` |

Where to start the span? Neither Spring AI's MCP modules nor the MCP Java SDK record tool spans (we looked in the jars),
and wrapping each of seventeen tool methods by hand invites the one you forget. Opsdesk instead wraps **every tool once,
at start-up**, through the same `InMemorySyncToolRepository` you used in chapter 4: find each tool, remove it, add it
back with a handler that starts a span, calls the original, and ends the span.

One detail from the SDK: a handler answers either a `Result` (done) or a `Streaming` body that runs later, for tools
that report progress such as `export_logs`. A span ended when the handler returns would measure nothing for those, so
the wrapper times the stream too.

Two things are given. `SpanLog` is a `SpanExporter` that writes every finished span to the log, so you can see traces
without a tracing system (in production, spans go to an OpenTelemetry collector). And `finish(span, outcome)` in
`ToolTracing` marks `tool_error` and ends the span.

A minimal span with the OpenTelemetry API, only to read:

```java
Span span = tracer.spanBuilder("tools/call search_incidents").setAttribute("gen_ai.tool.name", "search_incidents").startSpan();
try (Scope ignored = span.makeCurrent()) {
    // the work; spans started in here become its children
} finally {
    span.end();
}
```

Check yourself: why mark `isError` results as errors, when the HTTP request returned 200? (A tool error is a failure
the engineer and the model saw; the HTTP layer cannot know. Dashboards counting failed tool calls need it on the span.)
:::

:::step{type=task task=otel_spans title="Your turn: a span per tool call" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="37-57"}
In `ToolTracing`:

1. `wrapEveryTool()`, annotated `@EventListener(ApplicationReadyEvent.class)`: for each tool in
   `tools.list(null, null).tools()`, `find` it, `remove` it, and `add(McpSyncTool.of(original.definition(),
   original.requiredCapabilities(), traced(original)))`.
2. `traced(original)` returns a handler `(ctx, request) -> ...` that starts a span named `"tools/call " + name` with the
   three attributes (and `mcp.protocol.version`), parent `parent(request.meta())`, runs `original.handler().call(...)`
   inside `span.makeCurrent()`, and then: for a `McpSyncResponse.Result`, `finish(span, result)`; for a
   `McpSyncResponse.Streaming`, return a new streaming response whose body runs the original body inside the span and
   then calls `finish`. An exception: record it, set status `ERROR`, end, rethrow.
3. In `application.properties`: `management.tracing.sampling.probability=1.0`.

The third step matters. We left it out in this lab: three calls, zero spans. Spring Boot keeps **one trace in ten** by
default, a sensible setting for a busy production server and a puzzling one for your first trace.

Restart Opsdesk, call a few tools, and read the log. Captured in this lab with the finished code (spans from Spring
Security and the HTTP layer left out):

```text
span name="tools/call search_incidents" trace=b974af735300cb70f1f8bafcdc34b235 span=9e388d84254d7b4b parent=9a7457821ca8eadc ms=11 status=UNSET attributes=ReadOnlyArrayMap{gen_ai.operation.name=execute_tool,gen_ai.tool.name=search_incidents,mcp.method.name=tools/call,mcp.protocol.version=2026-07-28}
span name="tools/call get_incident" trace=1ac5dd4b4d8e52a56b624038debc7de6 span=078bb4c3b5e52eb0 parent=692fa2a6009fe2a6 ms=1 status=ERROR attributes=ReadOnlyArrayMap{error.type=tool_error,gen_ai.operation.name=execute_tool,gen_ai.tool.name=get_incident,mcp.method.name=tools/call,mcp.protocol.version=2026-07-28}
span name="tools/call export_logs" trace=db99ee436a142283041406ca4d96ae9c span=100b2228c336658f parent=f71f17bc026141f3 ms=105 status=UNSET attributes=ReadOnlyArrayMap{gen_ai.operation.name=execute_tool,gen_ai.tool.name=export_logs,mcp.method.name=tools/call,mcp.protocol.version=2026-07-28}
```

The failed lookup is `ERROR` with `tool_error`; the streaming export measured its whole run, 105 ms for two hours of
logs. Each tool span's parent is Spring Security's `secured request` span, inside the HTTP span: the whole request in
one tree. Press **Check**. It collects spans in memory while it calls tools.
:::

:::step{type=concept title="Joining the caller's trace" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="56-74"}
A trace is most useful when it spans the whole story: the engineer's question, the assistant, the model's choice,
Opsdesk's work. That needs the caller's trace id to travel with the request. The W3C **Trace Context** standard writes it
as one string, `traceparent`:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
   trace id (16 bytes)              parent span id   sampled
```

Over HTTP it usually travels as a header, and Spring's HTTP instrumentation reads that header by itself. But MCP is not
only HTTP: stdio has no headers, and gateways may not pass them on. So OpenTelemetry's MCP conventions carry trace
context **inside the request**, in `params._meta`, under the keys `traceparent` and `tracestate`. A client puts it there;
a server takes it out and continues the trace.

OpenTelemetry's propagator API does the parsing: `otel.getPropagators().getTextMapPropagator().extract(Context.current(),
meta, META)`, where `META` (given) reads keys from the map.

Check yourself: a request has `traceparent` both as an HTTP header and in `_meta`, with different values. Which should
the tool span follow? (The `_meta` one: it was set by the MCP client for this MCP request; the header may belong to a
proxy in between.)
:::

:::step{type=task task=trace_context title="Your turn: continue the trace" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="57-62"}
In `parent(meta)`: if `meta` has a `traceparent`, return the extracted context; otherwise `Context.current()`.

Restart Opsdesk and call a tool with trace context in `_meta`:

```bash run
cd /workspace/10-observability && export OPSDESK_TOKEN=$(bash token.sh) && bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"SEARCH"},"_meta":{"traceparent":"00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"}}' search_incidents
```

Captured in this lab with the finished code, its span:

```text
span name="tools/call search_incidents" trace=4bf92f3577b34da6a3ce929d0e0e4736 span=d1382572d23f1d69 parent=00f067aa0ba902b7 ms=0 status=UNSET attributes=ReadOnlyArrayMap{gen_ai.operation.name=execute_tool,gen_ai.tool.name=search_incidents,mcp.method.name=tools/call,mcp.protocol.version=2026-07-28}
```

The trace id and the parent are the caller's: in a shared tracing system, this span now appears inside the
assistant's trace. Press **Check**. It sends a traceparent in `_meta` and looks for the span.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk records three tool calls, and the log shows no tool spans at all. The wrapping code is right. What is the most
likely cause?
:::
- [ ] Tools do not run on the request thread
- [x] Sampling: Spring Boot keeps one trace in ten unless told otherwise
- [ ] The tool spans need an OTLP collector to exist
:::explain
We hit exactly this in the lab. Spans that are not sampled are never exported. In production a low rate saves money; in
a lab or a test, set the probability to 1.0.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why wrap every tool through the repository, rather than add span code to each tool method?
:::
- [ ] Spans inside tool methods are not allowed
- [x] One wrapper covers every tool, including ones added later, and keeps tracing out of business code
- [ ] It makes tools faster
:::explain
A wrapper at one place cannot be forgotten by the next tool's author. The same idea gave chapter 7 one place for
scopes.
:::
:::

:::step{type=deep-dive title="Go deeper: observability in practice"}
- **Send spans somewhere.** Set `management.opentelemetry.tracing.export.otlp.endpoint` to an OpenTelemetry collector,
  and view traces in any tracing tool. `SpanLog` is for learning.
- **What not to record.** Arguments and results can hold customers' data (card numbers in exported logs). Record tool names, ids,
  outcomes and timings; record arguments only after deciding they are safe.
- **Who.** Adding the caller (`enduser.id` from the token's subject, chapter 7) makes "who ran the slow export" a
  search instead of a guess; weigh it against your company's privacy rules.
- **Metrics from spans.** Tool call counts, error rates and durations per tool are the first dashboard an MCP server
  needs; Micrometer can produce them next to the spans.
- **Noise.** Spring Security's spans (`authorize request`, `security filterchain ...`) are useful when debugging access,
  and can be turned off when they are not.
- **Spec and docs:** MCP specification 2026-07-28, "Deprecated features" (Logging, use OpenTelemetry); OpenTelemetry,
  "Semantic conventions for MCP" and "Context propagation"; W3C Trace Context; Spring Boot, "Tracing".
:::

:::step{type=recap}
You can now:

- explain traces and spans, and why a server's own metrics cannot tell tool calls apart;
- wrap every MCP tool once with a span, named and tagged with the MCP conventions, including streaming tools;
- mark tool errors on spans, and set sampling knowingly;
- continue a caller's trace from `_meta.traceparent`.

Next, chapter 11: shipping Opsdesk. A registry entry, a container image, and renaming a tool without breaking anyone.
:::

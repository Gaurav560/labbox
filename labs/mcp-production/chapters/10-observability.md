:::step{type=story title="Which call was slow?"}
The platform team's dashboard shows that Opsdesk's `/mcp` endpoint got slow on Tuesday evening. Fine, but slow at **what**? Every MCP
request is the same `POST /mcp`. For a web server's numbers, a quick `search_incidents` and a long export of logs look the same. And when
an assistant's answer was wrong, nobody can say which tools it had called, in which order, and which of them had failed.

**Logs** tell you what one program did, line by line. **Traces** tell you what happened to one request, in every program that it touched:
the assistant, its model, Opsdesk, and the model that Opsdesk itself calls. Each piece of work is a **span**: it has a name, a start, a
duration, a status, and some facts about it (its **attributes**). Spans sit inside each other, and all spans of one request have the same
**trace id**.

The 2026-07-28 specification points this way too: it deprecates MCP's own logging and says to use OpenTelemetry. OpenTelemetry is the
common standard for traces, with libraries for all the big languages. Spring Boot has a starter for it, and this chapter's Opsdesk already
uses it. It records HTTP requests without any code of yours. It knows nothing about tools. That part is yours.

:::mission
Record a span for every tool call, named and tagged with OpenTelemetry's rules for MCP, with failed calls marked; then continue the
caller's trace when a request brings its trace context in `_meta`.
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

:::step{type=concept title="What belongs on a tool's span" file="10-observability/src/main/java/com/opsdesk/SpanLog.java" line="15-42"}
OpenTelemetry has rules for the names on spans, its **semantic conventions**. When everybody follows them, every tracing tool can read
every program's spans. The rules for MCP are young: version 0.1.0, still marked "development", so names may change. This is what they
ask of a server, for a call of `search_incidents`:

| On the span | Value |
|---|---|
| name: the method, then the tool | `tools/call search_incidents` |
| kind | `SERVER` |
| `mcp.method.name` | `tools/call` |
| `gen_ai.operation.name` | `execute_tool` |
| `gen_ai.tool.name` | `search_incidents` |
| `mcp.protocol.version` | `2026-07-28` |
| `error.type` | `tool_error`, and only when the tool answered `isError` |

Where should the code for it go? Neither Spring AI's MCP modules (2.1.1) nor the MCP Java SDK (2.2.1) record spans for tools: we looked
into their jars. You could write it into each of the 18 tool methods, and forget it in the nineteenth. Instead, Opsdesk wraps **every tool
once, when it has started**, in the same `InMemorySyncToolRepository` that you know from chapter 4.

Two things are given:

- `SpanLog` writes each finished span into the log, one line each. So you can see traces here without a tracing system. In production, the
  spans go to an OpenTelemetry collector.
- `finish(span, outcome)` in `ToolTracing` looks at a tool's answer, marks an `isError` with `tool_error`, and ends the span.

Check yourself: why mark an `isError` answer as an error, when the HTTP request got a 200? (The engineer and the model saw a failure, and
the HTTP layer cannot know. A dashboard that counts failed tool calls needs it on the span.)
:::

:::step{type=example title="Worked example: when is a tool done?"}
Before you wrap 18 tools, look at two. This class measures how long `get_incident` and `export_logs` take. Only to read; it is not in your
project:

```java
@Component
public class Stopwatch {

    private static final Logger log = LoggerFactory.getLogger(Stopwatch.class);
    private final InMemorySyncToolRepository tools;

    public Stopwatch(InMemorySyncToolRepository tools) {
        this.tools = tools;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void start() {
        watch("get_incident");
        watch("export_logs");
    }

    private void watch(String name) {
        McpSyncTool original = tools.find(null, name);
        tools.remove(name);
        tools.add(McpSyncTool.of(original.definition(), original.requiredCapabilities(), (ctx, request) -> {
            long start = System.currentTimeMillis();
            McpSyncResponse<CallToolOutcome> response = original.handler().call(ctx, request);
            log.info("{}: the handler returned after {} ms", name, System.currentTimeMillis() - start);
            if (response instanceof McpSyncResponse.Streaming<CallToolOutcome> streaming) {
                return McpSyncResponse.streaming(notifier -> {
                    CallToolOutcome outcome = streaming.body().run(notifier);
                    log.info("{}: the work was done after {} ms", name, System.currentTimeMillis() - start);
                    return outcome;
                });
            }
            return response;
        }));
    }
}
```

We called both, and asked the export for 12 hours of logs:

```text
get_incident: the handler returned after 0 ms
export_logs: the handler returned after 1 ms
export_logs: the work was done after 498 ms
```

1. **Out and in again.** `find` gives the tool, `remove` takes it out, `add` puts the new one in its place. The new tool has the same
   definition and the same required capabilities, so clients notice nothing. (Without the second one, `rollback_deploy` would forget that
   it needs a client that can show a form.)
2. **The handler** is the code that runs for a call. The new one calls the original and hands its answer on.
3. **There are two kinds of answer.** Most tools answer with a `Result`: here is the outcome, the work is done. Tools that report their
   progress, such as `export_logs`, answer with a `Streaming`. That is not the work, it is a **body** that MCP runs afterwards. After 1 ms
   the handler had returned, and nothing was exported yet.
4. So the wrapper returns a new stream. Its body runs the original body, and then the work really is done.
:::

:::step{type=example title="Worked example: one span"}
And this is how OpenTelemetry's Java library records a span, here around the reading of a runbook. Also only to read:

```java
Span span = tracer.spanBuilder("read runbook").setAttribute("runbook.name", "checkout").startSpan();
try (Scope ignored = span.makeCurrent()) {
    return read("checkout.md");
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

1. The **builder** takes everything that is known at the start: the name, attributes, and with `setSpanKind(...)` and `setParent(...)` also
   the kind and the parent. Without `setParent`, the parent is the span that is current right now.
2. `makeCurrent()` makes this span the current one, until the `try` block ends. A span that starts in there becomes its child, without
   being told.
3. An exception is written on the span, and then thrown on. The caller must still see it.
4. A span that nobody ends is never recorded. Here `finally` is the right place, because the work is over when this method returns. You
   have just seen a case where it is not.
:::

:::step{type=task task=otel_spans title="Your turn: a span per tool call" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="39-58"}
In `ToolTracing`, wrap **every** tool when Opsdesk is ready, so that each call leaves exactly one span:

| What | How it should be |
|---|---|
| name and kind | `tools/call `, then the tool's name; `SpanKind.SERVER` |
| attributes | the three names in the table two steps back, and `mcp.protocol.version`, which `ctx` knows |
| parent | what `parent(request.meta())` answers. That method is there already; for now it gives the current span |
| the tool's work | runs inside the span, for both kinds of answer |
| an exception | stands on the span, which gets the status `ERROR` and ends; then it goes on to the caller |
| the end | `finish(span, outcome)`, when the work is really done |

`tools.list(null, null).tools()` gives you the definitions of all tools. For clients, nothing may change.

One line is missing in `application.properties` too. Spring Boot keeps only **one trace in ten** and drops the others. That is sensible for
a busy server, and puzzling in a lab: the first time, we called three tools and found no span at all. The setting is
`management.tracing.sampling.probability`, the share of traces to keep, from 0.0 to 1.0. Keep them all.

Press **Check**. It calls `search_incidents` three times, looks up an incident that does not exist, exports 12 hours of logs, and collects
the spans in memory.
:::

:::step{type=try title="Try it: read a trace"}
Stop the programs of chapter 9 (**Ctrl+C** in both terminals) and start this chapter's. First the sign-in service:

```bash run
cd /workspace/10-observability/signin && mvn -q -o spring-boot:run
```

Then Opsdesk, in the second terminal. This time its log also goes into a file, so that you can search it:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/10-observability && mvn -q -o spring-boot:run | tee /tmp/opsdesk.log
```

In the third, call three tools. The second call asks for an incident that does not exist:

```bash run
cd /workspace/10-observability && export OPSDESK_TOKEN=$(bash token.sh)
bash modern.sh tools/list | jq '.result.tools | length'
bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' search_incidents | jq .result.isError
bash modern.sh tools/call '{"name":"get_incident","arguments":{"id":"INC-9999"}}' get_incident | jq .result.isError
bash modern.sh tools/call '{"name":"export_logs","arguments":{"service":"CHECKOUT","hours":12}}' export_logs | jq .result.isError
```

```text
18
false
true
false
```

Look at one span as `SpanLog` writes it. (Spans are sent in batches, so it can take five seconds until they are in the log.)

```bash run
sleep 6; grep -o 'span name="tools/call get_incident.*' /tmp/opsdesk.log | tail -n 1
```

```text
span name="tools/call get_incident" trace=1cc2cae14f7d7d23d35abe383863bcae span=d156bd9958ea3fbc parent=cc373c06543384e1 ms=5 status=ERROR attributes=ReadOnlyArrayMap{error.type=tool_error,gen_ai.operation.name=execute_tool,gen_ai.tool.name=get_incident,mcp.method.name=tools/call,mcp.protocol.version=2026-07-28}
```

`parent` is the id of the span around it. `spans.sh` reads all lines, puts each span under its parent, and shows the last three traces:

```bash run
cd /workspace/10-observability && bash spans.sh
```

```text
trace 05c5abaf30e500dad3f442a904ce1a34
  http post /mcp  46 ms
    security filterchain before  5 ms
      authenticate bearertoken  1 ms
      authorize request  0 ms
    secured request  39 ms
      tools/call search_incidents  19 ms
    security filterchain after  0 ms
trace 1cc2cae14f7d7d23d35abe383863bcae
  http post /mcp  43 ms
    security filterchain before  17 ms
      authenticate bearertoken  8 ms
      authorize request  0 ms
    secured request  15 ms
      tools/call get_incident  5 ms  ERROR tool_error
    security filterchain after  2 ms
trace f11d31a8d5679ad782f5a19be172819a
  http post /mcp  626 ms
    security filterchain before  8 ms
      authenticate bearertoken  3 ms
      authorize request  2 ms
    secured request  591 ms
      tools/call export_logs  567 ms
    security filterchain after  6 ms
    security filterchain before  2 ms
      authorize request  0 ms
    secured request  6 ms
    security filterchain after  1 ms
```

Now "slow at what?" has an answer. In the last trace, the export itself took almost all of the time. In the second, the failed lookup says
`ERROR tool_error`, although its HTTP request was a success. The other spans are Spring's: the request, and Spring Security's work on it. (A
streamed answer passes Spring Security once more at its end.)
:::

:::step{type=concept title="Joining the caller's trace" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="53-69"}
A trace is most useful when it holds the whole story: the engineer's question, the assistant, the model's choice, Opsdesk's work. For that,
the caller's trace id must travel with the request. The W3C standard **Trace Context** writes it as one string, the `traceparent`:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
   trace id                         parent span id   flags
```

The flags say whether the caller records this trace: `01` is yes, `00` is no.

Over HTTP, this string usually travels in a header, and Spring reads that header by itself. But MCP is not only HTTP. Over stdio there are no
headers, and a gateway in between may not pass them on. So OpenTelemetry's rules for MCP put it **into the request**, in `params._meta`, and
the MCP specification of 2026-07-28 names the keys: `traceparent`, `tracestate` and `baggage`. The client writes them, and the server takes
them out and continues the trace.

You do not have to build or parse that string. OpenTelemetry's **propagator** does it, for any kind of box that has keys and values. This is
the client's side, an assistant that is about to call a tool. (Only to read; it is not in your project.)

```java
Map<String, Object> meta = new HashMap<>();
otel.getPropagators().getTextMapPropagator()
        .inject(Context.current(), meta, (map, key, value) -> map.put(key, value));
```

`inject` takes the context to write, the box to write into, and a small function that says how to put a key into such a box. We ran it, and
then `meta` held this:

```text
{traceparent=00-dd770881ba6a54a6f8877a885edd7206-673371694a300536-03}
```

(The flags are `03` here: yes, recorded, and also "the trace id is random", a newer flag.)

A server needs the way back. It is called `extract`: it takes a context to start from, the box, and an object that knows how to **read** keys
from such a box. It returns the context with the caller's span as the current one. If the box has no `traceparent`, you get back the context
that you gave.

Check yourself: a request has a `traceparent` in the HTTP header and another one in `_meta`. Which one should the tool's span follow? (The one
in `_meta`. The MCP client wrote it for exactly this MCP request. The header may be from a proxy in between.)
:::

:::step{type=task task=trace_context title="Your turn: continue the trace" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="53-69"}
Make `parent(meta)` answer with the right context for a tool's span:

| The request | The span belongs |
|---|---|
| has a `traceparent` in `_meta` | into the caller's trace, under the caller's span |
| has none | where it is now: into the trace of its own HTTP request |

The object that reads keys from `_meta` is there already, at the end of the class: `META`.

Press **Check**. It sends one request with a `traceparent` in `_meta` and one without, and looks where the two spans are.
:::

:::step{type=try title="Try it: in somebody else's trace"}
Restart Opsdesk in the second terminal (**Ctrl+C**, then the same command):

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/10-observability && mvn -q -o spring-boot:run | tee /tmp/opsdesk.log
```

In the third, be an assistant that sends its trace context along:

```bash run
cd /workspace/10-observability && export OPSDESK_TOKEN=$(bash token.sh)
bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"SEARCH"},"_meta":{"traceparent":"00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"}}' search_incidents | jq .result.isError
bash spans.sh
```

```text
false
trace ceea24a99feb18b5455aeb67610ea556
  http post /mcp  302 ms
    security filterchain before  129 ms
      authenticate bearertoken  110 ms
      authorize request  2 ms
    secured request  150 ms
    security filterchain after  2 ms
trace 4bf92f3577b34da6a3ce929d0e0e4736
  (the caller's span 00f067aa0ba902b7)
    tools/call search_incidents  43 ms
```

There are two traces now. The HTTP request has one of its own, because it brought no header. The tool's span is in the caller's: the trace id
and the parent are the ones from `_meta`. In a tracing system that both programs use, this span appears in the middle of the assistant's work.

The caller also decides **whether** it is recorded. End the `traceparent` with `-00` and call again: the tool answers as before, and there is
no span for it, although Opsdesk keeps all of its own traces.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk gets three tool calls, and its log shows no span for any of them. The wrapping code is right. What is the most likely cause?
:::
- [x] Spring Boot keeps only one trace in ten by default
- [ ] Tools run on another thread than the request does
- [ ] Without a collector, OpenTelemetry records no spans
:::explain
It happened to us in this lab. A trace that is not chosen is never written anywhere. On a busy server, a
low share saves money. In a lab or a test, keep them all.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why wrap every tool in the repository, and not write the span into each tool's method?
:::
- [ ] A span inside a tool's method would have the wrong trace id
- [ ] The SDK ends every span when the tool's method returns
- [x] One wrapper covers all tools, and also the next one that somebody writes
:::explain
Spans inside the methods would work. But somebody has to think of them each time. One wrapper in one place cannot be forgotten by the author
of the next tool, and the tools' own code stays about incidents. Chapter 7 had the same idea: one place for the scopes.
:::
:::

:::step{type=deep-dive title="Go deeper: observability in practice"}
- **Send the spans somewhere.** Set `management.opentelemetry.tracing.export.otlp.endpoint` to an OpenTelemetry collector, and look at the
  traces in any tracing tool. `SpanLog` is for learning.
- **Log lines know their trace.** Since this chapter, every line that Opsdesk logs for a request has the trace id and the span id in
  brackets. So you can go from a slow trace to its log lines, and back.
- **What not to record.** Arguments and results can hold customers' data (card numbers in exported logs). Record tool names, ids, outcomes
  and times. Record arguments only after you have decided that they are safe.
- **Who.** With the caller on the span (`enduser.id`, from the token's subject), "who ran the slow export?" is a search and not a guess. Weigh
  it against your company's privacy rules.
- **A link between the two traces.** When the caller sends its context in `_meta`, the conventions want the span of the HTTP request as a
  **link** on the tool's span (`addLink` on the builder). Then you can still get from one trace to the other.
- **Numbers.** Calls, errors and durations per tool are the first dashboard that an MCP server needs. The conventions have a name for the
  durations: `mcp.server.operation.duration`. Spring Boot sends its own numbers to a collector once a minute. The lab has none, so
  `application.properties` switches that off (`management.otlp.metrics.export.enabled`).
- **Less noise.** `management.observations.enable.spring.security=false` switches Spring Security's spans off. Then a tool's span stands
  directly under its HTTP request.
- **Spec and docs:** MCP specification 2026-07-28, "Deprecated features"; OpenTelemetry's "Semantic conventions for Model Context Protocol",
  now in its own GenAI repository; W3C, "Trace Context"; Spring Boot reference, "Tracing".
:::

:::step{type=recap}
You can now:

- explain traces and spans, and why a web server's own numbers cannot tell tool calls apart;
- wrap every MCP tool once with a span, named and tagged with the MCP conventions, also for tools that stream;
- mark tool errors on spans, and choose knowingly how many traces to keep;
- continue a caller's trace from `traceparent` in `_meta`.

Next, chapter 11: shipping Opsdesk. A registry entry, a container image, and renaming a tool without breaking anyone.
:::

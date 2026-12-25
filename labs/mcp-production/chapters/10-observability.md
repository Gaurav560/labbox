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
caller's trace when a request brings its trace context in `_meta`. At the end, read the numbers of all tools in one table, with an alert.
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

They also ask for `jsonrpc.request.id`, the number of the request. It is missing on Opsdesk's spans: the layer that you are going to write
is given the tool's name and its arguments, and not the request around them.

Where should the code for it go? Neither Spring AI's MCP modules (2.1.1) nor the MCP Java SDK (2.2.1) record spans for tools: we looked
into their jars. You could write it into each of the 18 tool methods, and forget it in the nineteenth. Instead, Opsdesk wraps **every tool
once, when it has started**, in the same `InMemorySyncToolRepository` that you know from chapter 4.

Two things are given:

- `SpanLog` writes each finished span into the log, one line each. So you can see traces here without a tracing system. In production, the
  spans go to an OpenTelemetry collector.
- `finish(span, outcome)` in `ToolTracing` looks at a tool's answer, marks an `isError` with `tool_error`, and ends the span.

Check yourself: why mark an `isError` answer as an error, when the HTTP request got a 200? (The engineer and the model saw a failure, and
the HTTP layer cannot know. Whoever searches for failed calls later needs it on the span.)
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
            McpSyncResponse<McpSchema.CallToolOutcome> response = original.handler().call(ctx, request);
            log.info("{}: the handler returned after {} ms", name, System.currentTimeMillis() - start);
            if (response instanceof McpSyncResponse.Streaming<McpSchema.CallToolOutcome> streaming) {
                return McpSyncResponse.streaming(notifier -> {
                    McpSchema.CallToolOutcome outcome = streaming.body().run(notifier);
                    log.info("{}: the work was done after {} ms", name, System.currentTimeMillis() - start);
                    return outcome;
                });
            }
            if (response instanceof McpSyncResponse.Result<McpSchema.CallToolOutcome> result) {
                McpSchema.CallToolOutcome outcome = result.result();
                log.info("{}: the work was done by then, with a {}", name, outcome.getClass().getSimpleName());
            }
            return response;
        }));
    }
}
```

We called both, and asked the export for 12 hours of logs:

```text
get_incident: the handler returned after 0 ms
get_incident: the work was done by then, with a CallToolResult
export_logs: the handler returned after 0 ms
export_logs: the work was done after 492 ms
```

1. **Out and in again.** `find` gives the tool, `remove` takes it out, `add` puts the new one in its place. The new tool has the same
   definition and the same required capabilities, so clients notice nothing. (Without the second one, `rollback_deploy` would forget that
   it needs a client that can show a form.)
2. **The handler** is the code that runs for a call. The new one calls the original and hands its answer on.
3. **There are two kinds of answer.** Most tools answer with a `Result`: the work is done, and `result()` gives you the **outcome**, the
   thing that the caller will see. Tools that report their progress, such as `export_logs`, answer with a `Streaming`. That is not the work,
   it is a **body** that MCP runs afterwards. After 0 ms the handler had returned, and nothing was exported yet. (The compiler does not
   take it for granted that these two are all: a `switch` over them needs a `default`.)
4. So the wrapper returns a new stream. Its body runs the original body. When that comes back with the outcome, the work really is done.
:::

:::step{type=example title="Worked example: one span"}
And this is how a span is recorded, here around the reading of a runbook file. Also only to read:

```java
String runbook(String name) {
    Span span = tracer.spanBuilder().name("read runbook").tag("runbook.name", name).start();
    try (Tracer.SpanInScope ignored = tracer.withSpan(span)) {
        return read(name);
    } catch (RuntimeException e) {
        span.error(e);
        throw e;
    } finally {
        span.end();
    }
}
```

We called it twice, the second time with the name of a file that does not exist. `SpanLog` wrote (the parent is all zeros, because nothing
else was going on):

```text
span name="read runbook" trace=28150d92fdfc3b06ac0a70689396edf2 span=dfdd16391ea776e4 parent=0000000000000000 ms=3 status=UNSET attributes=ReadOnlyArrayMap{runbook.name=checkout-gateway-timeouts.md}
span name="read runbook" trace=f046f605ec8e269a731d42d6a300eed7 span=97c985b0fbfbf782 parent=0000000000000000 ms=8 status=ERROR attributes=ReadOnlyArrayMap{runbook.name=checkout.md}
```

1. The **tracer** is Spring's own, from its library Micrometer Tracing. OpenTelemetry's library works behind it, so these are OpenTelemetry's
   spans. One word is different: what OpenTelemetry calls an attribute is a **tag** here.
2. The **builder** takes everything that is known at the start: the name, the tags, and with `kind(...)` the kind. The new span's parent is
   the span that is current right now.
3. `withSpan(span)` makes this span the **current** one until the `try` block ends. Whatever starts a span in there gets this one as its
   parent, without being told. That is true for your code, and also for what Spring records by itself, such as a call to a model.
4. `error(e)` writes the exception on the span and sets the status `ERROR`. Then the exception is thrown on. The caller must still see it.
5. A span that nobody ends is never recorded. Here `finally` is the right place, because the work is over when this method returns. You
   have just seen a case where it is not.

OpenTelemetry's own API for Java does the same with other names, and you will meet it in its documentation. One of them is a trap in a
Spring application: `makeCurrent()`. Spring does not look there. We tried it in Opsdesk, and the spans of a model call stood **beside** the
tool's span and not under it. Then the tool looks slow, and nothing under it says why.
:::

:::step{type=task task=otel_spans title="Your turn: a span per tool call" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="37-56"}
In `ToolTracing`, wrap **every** tool when Opsdesk is ready, so that each call leaves exactly one span:

| What | How it should be |
|---|---|
| builder | the one that `spanBuilder(request.meta())` answers with. That method is there already; for now its parent is the current span |
| name and kind | `tools/call `, then the tool's name; `Span.Kind.SERVER` |
| tags | the three names from "What belongs on a tool's span", and `mcp.protocol.version` with `ctx.protocolVersion()` |
| the tool's work | runs inside the span, for both kinds of answer, so that what Spring records meanwhile stands under it |
| an exception | stands on the span, and the span ends; then the exception goes on to the caller |
| the end | `finish(span, outcome)`, when the work is really done. For a `Result`, the outcome is `result.result()`; for a `Streaming`, it is what the body returns |

`tools.list(null, null).tools()` gives you the definitions of all tools. For clients, nothing may change.

One line is missing in `application.properties` too. Spring Boot keeps only **one trace in ten** and drops the others. That is sensible for
a busy server, and puzzling in a lab: the first time, we called three tools and found no span at all. The setting is
`management.tracing.sampling.probability`, the share of traces to keep, from 0.0 to 1.0. Keep them all.

Press **Check**. It calls `search_incidents` three times, looks up an incident that does not exist, exports 12 hours of logs, and collects
the spans in memory. It also brings four small tools of its own: two do a bit of work, and two break on purpose.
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

In the third, call four tools. The second call asks for an incident that does not exist, and the last one lets a model write a summary:

```bash run
cd /workspace/10-observability && export OPSDESK_TOKEN=$(bash token.sh)
bash modern.sh tools/list | jq '.result.tools | length'
bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' search_incidents | jq .result.isError
bash modern.sh tools/call '{"name":"get_incident","arguments":{"id":"INC-9999"}}' get_incident | jq .result.isError
bash modern.sh tools/call '{"name":"export_logs","arguments":{"service":"CHECKOUT","hours":12}}' export_logs | jq .result.isError
bash modern.sh tools/call '{"name":"summarise_incident","arguments":{"id":"INC-2041"}}' summarise_incident | jq .result.isError
```

```text
18
false
true
false
false
```

Look at one span as `SpanLog` writes it. (Spans are sent in batches, so it can take five seconds until they are in the log.)

```bash run
sleep 6; grep -o 'span name="tools/call get_incident.*' /tmp/opsdesk.log | tail -n 1
```

```text
span name="tools/call get_incident" trace=cf377a169e0795aeb656c335b6b3cf85 span=571bf9d7cc9b1ab1 parent=0a873fc3be05d75a ms=61 status=ERROR attributes=ReadOnlyArrayMap{error.type=tool_error,gen_ai.operation.name=execute_tool,gen_ai.tool.name=get_incident,mcp.method.name=tools/call,mcp.protocol.version=2026-07-28}
```

`parent` is the id of the span around it. `spans.sh` reads all lines, puts each span under its parent, and shows the last traces, here
four of them:

```bash run
cd /workspace/10-observability && bash spans.sh 4
```

```text
trace 5fbc1840f6922f8b1792ef4e7267c363
  http post /mcp  47 ms
    security filterchain before  3 ms
      authenticate bearertoken  2 ms
      authorize request  0 ms
    secured request  42 ms
      tools/call search_incidents  21 ms
    security filterchain after  0 ms
trace cf377a169e0795aeb656c335b6b3cf85
  http post /mcp  76 ms
    security filterchain before  11 ms
      authenticate bearertoken  9 ms
      authorize request  0 ms
    secured request  63 ms
      tools/call get_incident  61 ms  ERROR tool_error
    security filterchain after  0 ms
trace e294752843bb62562c185ebc3da705aa
  http post /mcp  548 ms
    security filterchain before  2 ms
      authenticate bearertoken  1 ms
      authorize request  0 ms
    secured request  533 ms
      tools/call export_logs  526 ms
    security filterchain after  1 ms
    security filterchain before  1 ms
      authorize request  0 ms
    secured request  0 ms
    security filterchain after  0 ms
trace f261aafe65ee5182e3c602ccb20e5e8b
  http post /mcp  2421 ms
    security filterchain before  8 ms
      authenticate bearertoken  4 ms
      authorize request  0 ms
    secured request  2412 ms
      tools/call summarise_incident  2407 ms
        spring_ai chat_client  2392 ms
          tool _calling   2390 ms
            call  2388 ms
              chat ai-chat  2362 ms
                POST  1584 ms
    security filterchain after  0 ms
```

Now "slow at what?" has an answer. In the third trace, the export itself took almost all of the time. In the last one it was not Opsdesk at
all: it waited for the model. The spans under `summarise_incident` are Spring AI's own, from the question to the model (`chat ai-chat`) down
to its HTTP request (`POST`). They stand there because your span was the current one. In the second trace, the failed lookup says
`ERROR tool_error`, although its HTTP request was a success. The other spans are Spring's too: the request, and Spring Security's work on it.
(A streamed answer passes Spring Security once more at its end.)
:::

:::step{type=concept title="Joining the caller's trace" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="51-64"}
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

You do not have to build or parse that string. A **propagator** does it, for any kind of box that has keys and values. This is the client's
side, an assistant that is about to call a tool. (Only to read; it is not in your project.)

```java
Map<String, Object> meta = new HashMap<>();
propagator.inject(tracer.currentSpan().context(), meta, (map, key, value) -> map.put(key, value));
```

`inject` takes the ids of a span (its `context()`), the box to write into, and a small function that says how to put a key into such a box.
We ran it, and then `meta` held this:

```text
{traceparent=00-519eadac1b62c8f52d9c75f6f41fd3f2-f24ebd1c72f47835-03}
```

(The flags are `03` here: yes, recorded, and also "the trace id is random", a newer flag.)

A server needs the way back. It is called `extract`: it takes the box, and an object that knows how to **read** keys from such a box. It
answers with a span **builder**, like the one from `tracer.spanBuilder()`, with one difference: its parent is the caller's span, the one that
`traceparent` names. If the box has no `traceparent`, there is no difference, and the parent is the current span as before.

Check yourself: a request has a `traceparent` in the HTTP header and another one in `_meta`. Which one should the tool's span follow? (The one
in `_meta`. The MCP client wrote it for exactly this MCP request. The header may be from a proxy in between.)
:::

:::step{type=task task=trace_context title="Your turn: continue the trace" file="10-observability/src/main/java/com/opsdesk/ToolTracing.java" line="51-64"}
Make `spanBuilder(meta)` answer with a builder that puts the tool's span where it belongs:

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
trace 9e9a371d3958e9fbf5cdc1513f354908
  http post /mcp  176 ms
    security filterchain before  82 ms
      authenticate bearertoken  72 ms
      authorize request  1 ms
    secured request  83 ms
    security filterchain after  0 ms
trace 4bf92f3577b34da6a3ce929d0e0e4736
  (the caller's span 00f067aa0ba902b7)
    tools/call search_incidents  31 ms
```

There are two traces now. The HTTP request has one of its own, because it brought no header. The tool's span is in the caller's: the trace id
and the parent are the ones from `_meta`. In a tracing system that both programs use, this span appears in the middle of the assistant's work.

The caller also decides **whether** it is recorded. End the `traceparent` with `-00` and call again: the tool answers as before, and there is
no span for it, although Opsdesk keeps all of its own traces.
:::

:::step{type=try title="Try it: numbers for every tool, and one alert" file="10-observability/src/main/java/com/opsdesk/ToolNumbers.java" line="40-73"}
A trace tells you what happened in **one** call. Other questions are about many calls. How often is each tool used? How many of its calls
fail? Is it slower than last week? Nobody reads thousands of traces for that. You could not even count them, because a busy server keeps only
some.

For such questions there are **metrics**: numbers that grow with every call and need no more room for a million calls than for ten.
`ToolNumbers` is given. It wraps every tool, as your `ToolTracing` does, but with a clock in place of the span: a `Timer` from Micrometer,
the library behind Spring's numbers. For each tool and each kind of error, the timer keeps how many calls there were, how long they took in
all, and how long the slowest one took. OpenTelemetry's rules have a name for this too: `mcp.server.operation.duration`, with the tags that
you know from your spans.

Spring Boot shows its numbers under the address `/actuator/metrics`. (`spring-boot-starter-actuator` is new in this chapter's `pom.xml`, and
`application.properties` opens the pages `health` and `metrics`. Like everything in Opsdesk, they want a token.) Ask for one tool:

```bash run
cd /workspace/10-observability && export OPSDESK_TOKEN=$(bash token.sh)
curl -s -H "Authorization: Bearer $OPSDESK_TOKEN" "http://localhost:8080/actuator/metrics/mcp.server.operation.duration?tag=gen_ai.tool.name:search_incidents" | jq -c '.baseUnit, .measurements[]'
```

```text
"seconds"
{"statistic":"COUNT","value":1.0}
{"statistic":"TOTAL_TIME","value":0.030731986}
{"statistic":"MAX","value":0.030731986}
```

The times are in seconds. Opsdesk has counted one call of this tool since you restarted it. If you tried the `-00` of the last step, it is
two: the numbers count every call, also those that leave no trace.

`numbers.sh` asks for every tool and makes a table. First give it something to count: an assistant that gets five ids wrong, and then one
right.

```bash run
cd /workspace/10-observability && export OPSDESK_TOKEN=$(bash token.sh)
for N in 9001 9002 9003 9004 9005 2041; do bash modern.sh tools/call "{\"name\":\"get_incident\",\"arguments\":{\"id\":\"INC-$N\"}}" get_incident | jq .result.isError; done
bash numbers.sh
```

```text
true
true
true
true
true
false
tool                    calls  failed     average     slowest
get_incident                6       5        3 ms       13 ms  ALERT: 83% of the calls failed
search_incidents            1       0       31 ms       31 ms
```

These columns are the first **dashboard** that an MCP server needs. On Tuesday evening, the platform team could see that `/mcp` was slow. Here
they would see which tool. The last column is an **alert**: a rule over the numbers that calls a person. This one says "at least 5 calls, and
more than 20% of them failed". Each part has its reason:

- **A share, and not a number.** Ten failed calls out of five thousand are an ordinary day. Ten out of ten are a broken tool.
- **At least 5 calls.** One failed call out of one is 100% too. Nobody should be woken up for one wrong id.
- **Average and slowest, side by side.** (For a rule about time.) If only the slowest grows, a few calls are in trouble, and a trace shows
  you why. If the average grows, the whole tool is slow. `ToolNumbers` forgets the slowest call after 20 to 30 minutes, so that one bad moment in
  the morning does not stand on the dashboard all day.

An alert says "look here". It does not say "Opsdesk is broken". In our case the tool did its work, and the assistant asked for incidents that
do not exist. If that happens every day, the reason may be the tool's description, and you know from chapter 8 how to find out.

`numbers.sh` counts from the moment Opsdesk started, and each copy of Opsdesk counts for itself. In production a system such as Prometheus
collects the numbers from every copy several times a minute, adds them up and draws them over time. It checks the rule over the last few
minutes, so that yesterday's failures do not ring today.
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
- **One trace in ten.** We sent Opsdesk twenty calls at a time, without a pause, for 75 seconds. With every trace kept, its log grew to 407 MB. With one
  in ten it was 43 MB. The calls were about as fast in both cases. What you save is room, and the money for it.
- **What not to record.** Arguments and results can hold customers' data (card numbers in exported logs). Record tool names, ids, outcomes
  and times. Record arguments only after you have decided that they are safe.
- **Who.** With the caller on the span (`enduser.id`, from the token's subject), "who ran the slow export?" is a search and not a guess. Weigh
  it against your company's privacy rules.
- **A link between the two traces.** When the caller sends its context in `_meta`, the conventions want the span of the HTTP request as a
  **link** on the tool's span (`addLink(new Link(...))` on the builder). Then you can still get from one trace to the other.
- **Send the numbers somewhere, too.** The same collector takes them: Spring Boot sends all its numbers there once a minute. The lab has no
  collector, so `application.properties` switches that off (`management.otlp.metrics.export.enabled`). If your company uses Prometheus, add
  `io.micrometer:micrometer-registry-prometheus` to the `pom.xml` and `prometheus` to the pages that are open. Then
  `/actuator/prometheus` shows all numbers in the form that Prometheus collects.
- **Less noise.** `management.observations.enable.spring.security=false` switches Spring Security's spans off. Then a tool's span stands
  directly under its HTTP request.
- **Spec and docs:** MCP specification 2026-07-28, "Deprecated features"; OpenTelemetry's "Semantic conventions for Model Context Protocol",
  now in its own GenAI repository; W3C, "Trace Context"; Spring Boot reference, "Tracing" and "Metrics"; Micrometer Tracing, "Using
  Micrometer Tracing Directly".
:::

:::step{type=recap}
You can now:

- explain traces and spans, and why a web server's own numbers cannot tell tool calls apart;
- wrap every MCP tool once with a span, named and tagged with the MCP conventions, also for tools that stream;
- mark tool errors on spans, and choose knowingly how many traces to keep;
- continue a caller's trace from `traceparent` in `_meta`;
- count calls, failures and times per tool, read them with `curl`, and write an alert rule that rings for a good reason.

Next, chapter 11: shipping Opsdesk. A registry entry, a container image, and renaming a tool without breaking anyone.
:::

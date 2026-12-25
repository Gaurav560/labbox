:::step{type=story title="Spans that leave the program"}
In chapter 2 your spans lived in memory and died with `show_spans.py`. Ledgerline in production is a web service that
runs for weeks; its spans have to go somewhere that keeps them, searches them and draws them. And "somewhere" changes:
today a trace UI beside the lab machine, tomorrow a second tool to compare, next month the company's tracing system.

So programs do not send spans straight to a tool. They send them, in one standard format (OTLP), to a small program next
to them, the **OpenTelemetry Collector**, which receives, processes and forwards them wherever its configuration says.
Change the destination, and Ledgerline's code does not change at all.

This chapter sets up that path: Ledgerline, then the Collector, then three destinations at once, one of them **Phoenix**,
an open-source trace and evaluation UI running beside your lab machine. Then you switch on the official OpenAI
instrumentation library and find out how its spans differ from yours.

:::mission
Configure the Collector to receive Ledgerline's spans and send them to Phoenix, a file and the console at once; then
compare the official OpenAI instrumentation's spans and metrics with your own.
:::
:::

:::step{type=history title="A sorting car on the move"}
From the 1860s until 1977, American mail was sorted on moving trains. Railway Post Office clerks took sacks in at one
station, sorted every letter into pigeonholes by destination while the train ran, and threw the right sacks off at the
right stations, without stopping the train.

:::photo{src="/lesson-images/evals-and-observability/railway-mail-clerks.webp" alt="Postal clerks in a narrow railway carriage sorting letters into rows of wooden pigeonholes, mail sacks hanging behind them" credit="Smithsonian Institution" license="No known copyright restrictions" source="https://commons.wikimedia.org/wiki/File:Railway_Post_Office_Clerks_at_Work_(2551070908).jpg"}
Railway Post Office clerks sorting mail inside a moving mail car. Letters came in one door and left, sorted, for many destinations: what a Collector does with spans.
:::

The Collector is that car. Ledgerline hands it every span; the Collector sends a copy to each destination that its
configuration names. The sender never needs to know where the mail goes.
:::

:::step{type=concept title="Receivers, processors, exporters" file="03-collector/collector.yaml" line="1-7"}
A Collector configuration has four parts:

| Part | Does | In this course |
|---|---|---|
| **receivers** | take data in | `otlp`: OTLP over HTTP on 127.0.0.1:4318, where Ledgerline sends |
| **processors** | change it on the way | none in this chapter; later `redaction`, `transform`, sampling |
| **exporters** | send it out | `debug` (the console), `otlp_http/phoenix`, `file` (its one setting is `path`) |
| **service.pipelines** | join them | one `traces` pipeline: receivers, then processors if there are any, then exporters |

Three details trip people up.

- **Names with a slash.** A component's type comes before the slash and an optional name of your own after it:
  `otlp_http/phoenix` is an `otlp_http` exporter called phoenix, so you could have two.
- **An old name.** This Collector is version 0.167, built for this course with only what it needs (`otelcol-labbox
  components` lists it all). It calls the HTTP exporter `otlp_http`. Older guides say `otlphttp`; that still works, with a
  warning.
- **Sending in groups.** One request for every few spans is slow. So an exporter that sends over the network can wait a
  moment, and send what has gathered as one request. This is called **batching**, and you switch it on in the exporter's
  `sending_queue`. In most configurations on the web a processor called `batch` does this job. The Collector project
  deprecated that processor on 11 November 2026, and plans to remove it in May 2027. It still runs in our version, and
  the Collector prints a warning when it finds one.

`ledgerline/telemetry.py` changed for this chapter: with no exporter given, `setup()` now sends spans over OTLP to
`http://127.0.0.1:4318/v1/traces`. A `BatchSpanProcessor` does it in the background, every five seconds, so a slow
destination never slows a trader's answer.

Phoenix runs as a **service** beside your lab machine, at `http://phoenix:6006`: it receives OTLP on `/v1/traces` and
serves its web UI on the same port. Its own docs call its licence Elastic License 2.0: free to self-host, but not an
OSI open-source licence.

Check yourself: tomorrow the platform team adds a second trace store. What changes in Ledgerline's code? (Nothing: one
more exporter in the Collector's configuration, added to the pipeline.)
:::

:::step{type=example title="Worked example: a pipeline with one exporter"}
Only to read; it is not your configuration. The market's accounts program sends its spans to its own Collector, on port 4320,
and that one passes them on to an archive:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4320
exporters:
  otlp_http/archive:
    endpoint: http://archive:4318
    sending_queue:
      batch:
        enabled: true
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp_http/archive]
```

1. The exporter's `endpoint` is only the address. The exporter adds the path, `/v1/traces`, by itself.
2. With `batch` enabled, the exporter sends after 200 milliseconds, or sooner when 8,192 spans have gathered.
3. A receiver or an exporter that no pipeline names does nothing. The Collector does not complain about it.
4. The `debug` exporter prints to the console: `verbosity: basic` gives one line for each delivery, `detailed` every span
   with all its attributes.
5. `otelcol-labbox validate --config file.yaml` checks a configuration without starting anything: run it first, every
   time. It prints nothing when all is well.
:::

:::step{type=task task=collector_pipeline title="Your turn: one pipeline, three destinations" file="03-collector/collector.yaml" line="1-7"}
Write `collector.yaml`: one pipeline for traces, from Ledgerline to three places at once.

1. **In**: OTLP over HTTP, at the address where `ledgerline/telemetry.py` sends.
2. **Out to the console**: one line for each delivery.
3. **Out to Phoenix**: an `otlp_http` exporter with the name `phoenix`, at `http://phoenix:6006`, that sends in groups. Its
   own `sending_queue` does the grouping, not the old `batch` processor.
4. **Out to a file**: `./traces.jsonl`.

There is nothing to change on the way, so this pipeline needs no processor. Check the configuration and start the Collector:

```bash run
cd /workspace/03-collector && otelcol-labbox validate --config collector.yaml && otelcol-labbox --config collector.yaml
```

It is ready when the last line says `Everything is ready. Begin running and processing data.` It goes on running in this
terminal, so leave it there (Ctrl+C stops it). Open a second terminal tab, and ask three recorded questions with tracing on.
That takes about ten seconds:

```bash run
ledgerline-replay start
```

```bash run
cd /workspace/03-collector && python ask_traced.py
```

Now look at the Collector's tab. Captured in this lab with the finished configuration (the resource details cut):

```text
2026-12-23T21:09:44.313Z	info	Traces	{"resource": {...}, "otelcol.component.id": "debug", "otelcol.component.kind": "exporter", "otelcol.signal": "traces", "resource spans": 1, "spans": 6}
2026-12-23T21:09:47.833Z	info	Traces	{"resource": {...}, "otelcol.component.id": "debug", "otelcol.component.kind": "exporter", "otelcol.signal": "traces", "resource spans": 1, "spans": 6}
```

Two deliveries, because Ledgerline sends what it has every five seconds: together twelve spans for three trader messages.
`traces.jsonl` holds the same twelve as JSON, one delivery per line. If you see `Exporting failed. Will retry the request
after interval.`, Phoenix is still starting (it needs a minute or two after your lab machine starts). The Collector keeps
trying for five minutes, so nothing is lost. Press **Check**.
:::

:::step{type=try title="Your traces in Phoenix"}
Phoenix runs beside your lab machine, not in it. This command makes it reachable on your machine's port 6006, in the
background:

```bash run
phoenix-ui
```

```text
Phoenix is on port 6006 now: open the Phoenix preview tab.
```

Open the **Phoenix** preview tab, then the project `default`. Each row is one trader message, the newest on top: click the
first `invoke_agent ledgerline`, the e-way bill question. Captured in this lab, its trace:

:::photo{src="/lesson-images/evals-and-observability/phoenix-trace.webp" alt="The Phoenix trace view: on the left a tree with invoke_agent ledgerline over two chat lab-chat spans and an execute_tool search_handbook span; on the right the agent span's attributes" credit="Phoenix 22.1, captured in this lab" license="Own work" source="this course"}
The e-way bill question's trace in Phoenix: 3.1 seconds in all, two model calls (455 and 792 tokens) around a handbook search of 634 ms. Phoenix reads the gen_ai names itself: the agent, LLM and tool icons come from your spans. (The picture was taken with version 22.1; the 23.2 in your lab looks the same.)
:::

Two things to notice. Phoenix understood your hand-made spans: it marked `invoke_agent` as an agent, `chat` as an LLM call
and `execute_tool` as a tool, and added its own `openinference.span.kind` attribute. And "Total Cost: $0": Phoenix does not
know what `lab-chat` costs. In chapter 4 you work it out yourself.

When you have looked around, stop the Collector with Ctrl+C in its tab. Chapter 5 starts another one, on the same port.
:::

:::step{type=concept title="The library's spans are not quite yours" file="03-collector/compare_names.py" line="1-27"}
Writing spans by hand taught you what they mean. In practice most teams switch on an **instrumentation library** that
wraps a client and records its calls by itself. Every OpenTelemetry library of this kind is switched on the same way, with
an "instrumentor", before the first call. For the HTTP client httpx, for example:

```python
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

HTTPXClientInstrumentor().instrument()      # from here on, every httpx request leaves a span
```

For the OpenAI client, OpenTelemetry's own library is `opentelemetry-instrumentation-genai-openai` (version 1.4b0 in this
lab: "b" for beta). You import `OpenAIInstrumentor` from `opentelemetry.instrumentation.genai.openai`.

Libraries follow the conventions, but each release follows **one version** of them, and the conventions are moving. In June
2026 the GenAI conventions moved into their own project (`semantic-conventions-genai`), and its first release (0.1.0, on
21 November 2026) renamed the metrics. For example, the one metric `gen_ai.client.token.usage` became separate input and
output metrics under `gen_ai.client.inference.*`. A library released before that still sends the old names, and says so
nowhere obvious.

The library itself moved too. Until July 2026 it was called `opentelemetry-instrumentation-openai-v2`; most guides still
name that one. Its last release does not even import any more next to the newest version of its own helper package,
`opentelemetry-util-genai`: a module it needs is gone. We met that while building this course. Version skew is not a theory;
it broke our install before it changed a single name.

The habit this teaches: **look at what a library actually sends** before you build dashboards and alerts on its names.
`compare_names.py` does exactly that, side by side.

Check yourself: a dashboard draws the metric `gen_ai.client.inference.operation.input_tokens`, and stays empty. Traders are
asking, and the answers arrive. Likely cause? (The library that sends the metrics is an older release: it still uses
`gen_ai.client.token.usage`. The dashboard follows the new conventions, the library the old ones, and nobody gets an error.)
:::

:::step{type=task task=version_skew title="Your turn: what the library sends" file="03-collector/compare_names.py" line="24-27"}
`compare_names.py` already keeps spans in memory, and metrics in an in-memory reader. Finish it, so that it shows what the
library sends for one question, next to what you send:

1. Switch the OpenAI instrumentation on, then ask `QUESTION` once, as trader T101. Each model call now leaves two chat spans.
   `s.instrumentation_scope.name` tells you who made a span: yours say `ledgerline`, the library's say something else.
2. Take the first chat span of each, and compare the **names** of their `gen_ai.*` attributes.
3. Write `skew.json` with three sorted lists: `only_hand` (names that only your span has), `only_instrumentation` (names that
   only the library's span has) and `metrics` (the name of every metric that the reader collected).
   `reader.get_metrics_data()` holds them three levels deep: `resource_metrics`, in each of those `scope_metrics`, in each
   of those `metrics`.
4. Print the same, and under it the finish reasons of your span and of the library's.

```bash run
cd /workspace/03-collector && python compare_names.py
```

Captured in this lab with the finished code:

```text
{
 "only_hand": [],
 "only_instrumentation": [
  "gen_ai.request.temperature",
  "gen_ai.response.id"
 ],
 "metrics": [
  "gen_ai.client.inference.duration",
  "gen_ai.client.inference.operation.input_tokens",
  "gen_ai.client.inference.operation.output_tokens",
  "gen_ai.client.inference.usage.input_tokens",
  "gen_ai.client.inference.usage.output_tokens"
 ]
}
finish reasons: ['tool_calls'] by hand, ['tool_call'] from the library
```

Everything you recorded, the library recorded too, plus two more attributes. The metrics are the other half of the story.
With the older library this same script printed two metrics, `gen_ai.client.operation.duration` and
`gen_ai.client.token.usage`. One update of a library, not one changed line in Ledgerline, and every chart on the old names
goes empty.

The last line shows a skew that a comparison of names cannot find. Your span has OpenAI's own word, `tool_calls`; the
library writes `tool_call`. A chart that counts one of the two misses the other. So look at values too. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Phoenix is down for ten minutes. What happens to Ledgerline's answers?
:::
- [x] Nothing: Ledgerline hands its spans to the Collector, and only the Collector waits for Phoenix
- [ ] They get slower, because every span has to wait until Phoenix has confirmed it
- [ ] They stop after five minutes, when the Collector's queue for Phoenix is full
:::explain
Tracing must never slow or break the product. Ledgerline sends its spans in the background, to the Collector. The Collector
tries Phoenix again for five minutes, then drops what it could not deliver. The console and the file still get everything.
Traders notice nothing; you lose some traces in Phoenix.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your hand-made chat span and the library's chat span both exist for every model call. Is that a problem in production?
:::
- [ ] No: the two spans have different scopes, so every tool knows that they describe one call
- [x] Yes: every model call is counted twice, so tokens and costs come out double
- [ ] Yes: a trace cannot hold two spans with the same name, so one of the two is lost
:::explain
Pick one source of model-call spans. This chapter keeps both only to compare them; a real service either instruments by
hand or uses the library, and keeps its agent and tool spans either way. Tools add up the tokens of every chat span they
get; they do not look for twins.
:::
:::

:::step{type=deep-dive title="Go deeper: Collectors in practice"}
- **Where it runs.** Next to each service (as here, an "agent" deployment) or as a shared "gateway" Collector for a whole
  cluster; often both.
- **Processing in the middle.** The Collector can drop attributes, mask personal data (chapter 5), sample (keep 10% of
  traces), and compute metrics from spans (chapter 22), all without touching application code.
- **Heavier stores.** Langfuse, a popular open-source LLM observability platform, needs Postgres, ClickHouse, Redis and S3,
  and its self-hosting guide asks for a 4-core, 16 GB machine: too much beside a lab machine. Phoenix runs as one container.
  The Collector lets you switch without changing Ledgerline.
- **Sources:** OpenTelemetry Collector documentation (configuration, components); "Deprecating the Collector Batch
  Processor" (OpenTelemetry blog, 11 November 2026); `opentelemetry-instrumentation-genai-openai` on PyPI;
  semantic-conventions-genai 0.1.0 changelog; Phoenix documentation (self-hosting, OTLP).
:::

:::step{type=recap}
You can now:

- explain why programs send spans to a Collector, not straight to a tool;
- write a Collector pipeline from an OTLP receiver to several exporters at once, and let an exporter send in groups;
- read a trace in Phoenix, and see how it reads the GenAI names;
- compare what an instrumentation library emits with what you expect, and spot convention versions that disagree.

Next, chapter 4: what each trace cost, and how long traders waited.
:::

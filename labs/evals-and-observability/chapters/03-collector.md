:::step{type=story title="Spans that leave the program"}
In chapter 2 your spans lived in memory and died with `show_spans.py`. Ledgerline in production is a web service that
runs for weeks; its spans have to go somewhere that keeps them, searches them and draws them. And "somewhere" changes:
today a trace UI beside the lab machine, next month the company's tracing system, tomorrow a second tool to compare.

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

The Collector is that car. Ledgerline hands it every span; the Collector batches them and sends a copy to each destination
its configuration names. The sender never needs to know where the mail goes.
:::

:::step{type=concept title="Receivers, processors, exporters" file="03-collector/collector.yaml" line="1-8"}
A Collector configuration has four parts:

| Part | Does | In this course |
|---|---|---|
| **receivers** | take data in | `otlp`: OTLP over HTTP on 127.0.0.1:4318, where Ledgerline sends |
| **processors** | change it on the way | `batch` (send in groups); later `redaction`, `transform`, sampling |
| **exporters** | send it out | `debug` (the console), `otlp_http/phoenix`, `file` |
| **service.pipelines** | join them | one `traces` pipeline: receivers, then processors, then exporters |

Two details trip people up. A component's type comes before the slash and an optional name after it: `otlp_http/phoenix`
is an `otlp_http` exporter called phoenix, so you could have two. And the names changed in 2026: this Collector (version
0.166, built for this course with only what it needs) calls the HTTP exporter `otlp_http`; older guides say `otlphttp`.
The lab's `otelcol-labbox components` lists what this build has.

`ledgerline/telemetry.py` changed for this chapter: with no exporter given, `setup()` now sends spans over OTLP to
`http://127.0.0.1:4318/v1/traces`, in batches (`BatchSpanProcessor`), so a slow destination never slows a trader's answer.

Phoenix runs as a **service** beside your lab machine, at `http://phoenix:6006`: it receives OTLP on `/v1/traces` and
serves its web UI on the same port. Its own docs call its licence Elastic License 2.0: free to self-host, but not an
OSI open-source licence.

Check yourself: tomorrow the platform team adds a second trace store. What changes in Ledgerline's code? (Nothing: one
more exporter in the Collector's configuration, added to the pipeline.)
:::

:::step{type=example title="Worked example: a pipeline with one exporter"}
Only to read; it is not your configuration:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318
exporters:
  debug:
    verbosity: detailed
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
```

1. `verbosity: detailed` prints every span with all its attributes; `basic` prints one line per batch.
2. No processors is allowed, but every span is then sent alone; `batch` is the usual first processor.
3. `otelcol-labbox validate --config file.yaml` checks a configuration without starting anything: run it first, every
   time.
:::

:::step{type=task task=collector_pipeline title="Your turn: one pipeline, three destinations" file="03-collector/collector.yaml" line="1-8"}
Write `collector.yaml`:

1. A receiver `otlp` with an `http` protocol on `127.0.0.1:4318`.
2. A processor `batch: {}`.
3. Three exporters: `debug` (`verbosity: basic`), `otlp_http/phoenix` (`endpoint: http://phoenix:6006`, with no path: the
   exporter adds `/v1/traces` itself) and `file` (`path: ./traces.jsonl`).
4. `service.pipelines.traces` joining them all.

Validate it, start it in one terminal tab, and in a second ask three recorded questions with tracing on:

```bash run
cd /workspace/03-collector && otelcol-labbox validate --config collector.yaml && otelcol-labbox --config collector.yaml
```

```bash run
cd /workspace/03-collector && ledgerline-replay start && python ask_traced.py
```

Captured in this lab with the finished configuration, the Collector's debug line (the resource details cut):

```text
2026-12-04T08:55:30.697Z	info	Traces	{"otelcol.component.id": "debug", "otelcol.component.kind": "exporter", "otelcol.signal": "traces", "resource spans": 1, "spans": 12}
```

Twelve spans for three trader messages. `traces.jsonl` holds the same twelve as OTLP JSON, one batch per line. Press
**Check**.
:::

:::step{type=try title="Your traces in Phoenix"}
Start `phoenix-ui &` in a terminal (it forwards your machine's port 6006 to the Phoenix service) and open the **Phoenix**
preview tab, project `default`. Captured in this lab, the e-way bill question's trace:

:::photo{src="/lesson-images/evals-and-observability/phoenix-trace.webp" alt="The Phoenix trace view: on the left a tree with invoke_agent ledgerline over two chat lab-chat spans and an execute_tool search_handbook span; on the right the agent span's attributes" credit="Phoenix 22.1, captured in this lab" license="Own work" source="this course"}
The e-way bill question's trace in Phoenix: 3.1 seconds in all, two model calls (455 and 792 tokens) around a handbook search of 634 ms. Phoenix reads the gen_ai names itself: the agent, LLM and tool icons come from your spans.
:::

Two things to notice. Phoenix understood your hand-made spans: it marked `invoke_agent` as an agent, `chat` as an LLM call
and `execute_tool` as a tool, and added its own `openinference.span.kind` attribute. And "Total Cost: $0": Phoenix does not
know what `lab-chat` costs. Chapter 4 fixes that.
:::

:::step{type=concept title="The library's spans are not quite yours" file="03-collector/compare_names.py" line="1-29"}
Writing spans by hand taught you what they mean. In practice most teams switch on an **instrumentation library** that
wraps the OpenAI client and records model calls by itself. OpenTelemetry's own is `opentelemetry-instrumentation-openai-v2`
(version 2.4b0 in this lab: "b" for beta).

Libraries follow the conventions, but each follows **a version** of them, and the conventions are moving: in June 2026 they
moved into their own project (`semantic-conventions-genai`), and its first release (0.1.0) renamed the metrics, for
example `gen_ai.client.token.usage` became separate input and output metrics under `gen_ai.client.inference.*`. Most
libraries released before that still emit the old names, and say so nowhere obvious.

We found one more surprise while building this course: version 2.4b0 of the instrumentation does not even import with the
newest version of its own helper package, `opentelemetry-util-genai` (1.2b0 and 1.3b0 removed a module it needs). The lab
pins the helper to 1.1b0. Version skew is not a theory; it broke our install before it changed a single name.

The habit this teaches: **look at what a library actually emits** before you build dashboards and alerts on its names.
`compare_names.py` does exactly that, side by side.

Check yourself: a dashboard queries `gen_ai.client.inference.input_tokens`, and shows nothing for Ledgerline. Likely
cause? (The instrumentation emits the older `gen_ai.client.token.usage`: the dashboard follows the new conventions, the
library the old ones.)
:::

:::step{type=task task=version_skew title="Your turn: what the library sends" file="03-collector/compare_names.py" line="24-29"}
`compare_names.py` already sends spans to memory and collects metrics with an in-memory reader. Finish it:

1. Switch the instrumentation on **before** importing Ledgerline: `from opentelemetry.instrumentation.openai_v2 import
   OpenAIInstrumentor`, then `OpenAIInstrumentor().instrument()`.
2. Ask `QUESTION` once, as trader T101. Now each model call has two chat spans: yours (scope `ledgerline`) and the
   library's (another scope; read `s.instrumentation_scope.name`).
3. Take the first of each, compare their `gen_ai.*` attribute names, and write `skew.json` with `only_hand` and
   `only_instrumentation` (sorted lists), and `metrics`: the sorted names of every metric the reader collected
   (`reader.get_metrics_data()`, then resource metrics, scope metrics, metrics).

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
  "gen_ai.client.operation.duration",
  "gen_ai.client.token.usage"
 ]
}
```

Everything you recorded, the library recorded too, plus two more attributes. Its scope turned out to be
`opentelemetry.util.genai.handler`, not the package's name. And its metrics are the pre-June names. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Phoenix is down for ten minutes. What happens to Ledgerline's answers?
:::
- [ ] Ledgerline stops answering until Phoenix is back
- [x] Nothing: Ledgerline sends spans to the Collector in batches; the Collector cannot deliver to Phoenix, and the other exporters still work
- [ ] The spans are delivered twice when Phoenix comes back
:::explain
Tracing must never slow or break the product. The batch processor in Ledgerline and the Collector in between keep a trace
store's outage away from traders. The Collector retries for a while, then drops what it cannot deliver.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your hand-made chat span and the library's chat span both exist for every model call. Is that a problem in production?
:::
- [ ] No, more spans are always better
- [x] Yes: every model call is counted twice, so tokens and costs add up double
- [ ] No, Phoenix removes duplicates
:::explain
Pick one source of model-call spans. This chapter keeps both only to compare them; a real service either instruments by
hand or uses the library, and keeps its agent and tool spans either way.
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
- **Sources:** OpenTelemetry Collector documentation (configuration, components); `opentelemetry-instrumentation-openai-v2`
  on PyPI; semantic-conventions-genai 0.1.0 changelog; Phoenix documentation (self-hosting, OTLP).
:::

:::step{type=recap}
You can now:

- explain why programs send spans to a Collector, not straight to a tool;
- write a Collector pipeline from an OTLP receiver through a batch processor to several exporters at once;
- read a trace in Phoenix, and see how it reads the GenAI names;
- compare what an instrumentation library emits with what you expect, and spot convention versions that disagree.

Next, chapter 4: what each trace cost, and how long traders waited.
:::

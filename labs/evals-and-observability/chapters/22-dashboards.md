:::step{type=story title="Someone has to be told"}
Online evals produce numbers every hour: pass rates, waiting times, costs. Nobody reads a log of numbers all day. A team needs
two things from them: a **dashboard** that shows at a glance how Ledgerline is doing, and **alerts** that tell a person,
at the right moment and not more often, that something needs them.

Both start from data that you already have. Every answer of Ledgerline is a trace (chapter 2), with spans for the whole answer,
each model call and each tool call. In this chapter you turn these spans into metrics and compute the dashboard's numbers the way
Prometheus does. Then you write two alert rules and test them, so that you know when they fire and when they stay quiet.

:::mission
Configure the Collector's span_metrics connector to turn the week's traces into histograms of durations, and compute calls, p50
and p95 for each operation from them. Then write two alert rules and make them pass their unit tests.
:::
:::

:::step{type=history title="From Borgmon to Prometheus"}
Google's clusters were run by a system called Borg, and watched by one called Borgmon. It collected numbers from every
server and evaluated rules over them. Engineers who left Google missed it. In 2012 two of them, Matt T. Proud and Julius Volz, built
an open-source system in the same spirit at SoundCloud in Berlin, and called it **Prometheus**. It fetches metrics as plain text over HTTP,
stores them as time series, and has its own query language, PromQL. In 2016 it became the second project of the Cloud
Native Computing Foundation, after Kubernetes.

Many tools read and write its text format today. The `prometheus` exporter of the OpenTelemetry Collector, which you use here, is one of them.
Grafana draws dashboards from it, and Alertmanager sends its alerts to a chat, an email address or a phone.
:::

:::step{type=concept title="Spans in, histograms out" file="22-dashboards/collector.yaml" line="1-21"}
You know the Collector's pipelines from chapter 3: receivers, processors, exporters. A **connector** joins two of them. It is an
exporter of the first pipeline and a receiver of the second. The **span_metrics** connector takes spans and gives back metrics:

| Metric, as Prometheus sees it | What it counts |
|---|---|
| `traces_span_metrics_calls_total` | the spans |
| `traces_span_metrics_duration_milliseconds_bucket` | for each bound `le` ("less than or equal"), the spans that took at most that long |

The second one is a **histogram**, and its counts are cumulative: the bucket up to 5 seconds also holds everything from the bucket up to 4 seconds.
You choose the bounds. You also choose **dimensions**: attributes of the span by which the counts are split.

This is how a web shop could configure it, for pages that take 10 to 1000 milliseconds, split by the HTTP method:

```yaml
connectors:
  span_metrics:
    metrics_flush_interval: 15s
    histogram:
      explicit:
        buckets: [10ms, 50ms, 200ms, 1s]
    dimensions:
      - name: http.request.method
```

`connectors:` is a section of its own, beside `receivers:` and `exporters:`. Every bound needs its unit. In the metrics the dots of a dimension
become underscores, so the label is `http_request_method`.

The week has one more property that you have to know. It was recorded in six processes, so every series appears six times, once for each
`instance`. A dashboard has to add the six up, bucket by bucket, **before** it takes a quantile.

Check yourself: why not take the p95 of every process and average them? (Say one process gave 99 answers in 1 second each, and
another gave one answer in 10 seconds. The average of the two p95 values is 5.5 seconds, but 99 of 100 traders waited 1
second. Added counts describe all answers together. Averaged quantiles describe nothing.)
:::

:::step{type=example title="Worked example: a quantile from buckets"}
Only to read. A histogram does not keep the durations themselves, only the counts. Here are 100 answers in cumulative buckets:

| `le`, in ms | 1000 | 2000 | 5000 | +Inf |
|---|---|---|---|---|
| Count | 10 | 60 | 95 | 100 |

Prometheus estimates the p50 like this:

1. The rank is 0.5 x 100 = 50: we look for the fiftieth fastest answer.
2. The first bucket whose count reaches 50 is the one up to 2000, with 60. It starts where the one before it ends: at 1000 ms, with 10
   answers already counted.
3. So 50 answers lie between 1000 and 2000 ms, and ours is number 40 of them. Assume that they are spread evenly:
   1000 + (2000 - 1000) x 40 / 50 = **1800 ms**.

The first bucket starts at 0. The last one, `+Inf`, has no upper end. When the rank falls there, as rank 99 does for the p99, Prometheus gives the last
finite bound, here 5000 ms. So the highest finite bound must be above everything that you want to measure.
:::

:::step{type=task task=span_metrics title="Your turn: metrics from traces" file="22-dashboards/dashboard.py" line="72-80"}
**First `collector.yaml`.** Add the `span_metrics` connector for Ledgerline:

- the bounds are 250 ms, 500 ms, then 1, 2, 3, 4, 5, 6, 8, 10 and 15 seconds (the answers of the week took 0.9 to 7.5 seconds);
- the counts are split by `gen_ai.operation.name`: whole answers (`invoke_agent`), model calls (`chat`) and tools (`execute_tool`);
- it sends its numbers every second. The default is once a minute, and the script does not wait that long.

The spans have to go from `otlp` into the connector. Its metrics need a second pipeline, named `metrics`, that ends in `prometheus`.

**Then `dashboard.py`.** The script starts the Collector with your configuration, sends it the week's traces and reads the metrics back. `all_samples` is
a list of `(name, labels, value)`. This is one of them, without the labels that do not matter here. It says that one of the six processes
made 88 model calls of at most 2 seconds:

```text
('traces_span_metrics_duration_milliseconds_bucket', {'gen_ai_operation_name': 'chat', 'instance': '02713f65-e253-4bbf-9c80-0809f627e833', 'le': '2000'}, 88.0)
```

- `buckets(all_samples, operation)` returns the histogram of one operation over all processes, as a list of `(bound, count)`, the smallest bound first.
  A bound is a number of milliseconds. For `+Inf` it is `float("inf")`.
- `histogram_quantile(q, cumulative)` takes such a list and estimates a quantile as in the worked example, rounded to 1 place.

```bash run
cd /workspace/22-dashboards && python dashboard.py
```

When only the first part is done, the script stops with "buckets() returned nothing", and you know that the Collector has started. In the end it prints:

```text
operation       calls      p50      p95  exact p50  exact p95
invoke_agent      313   2932.6   5630.6     2943.2     5605.4
chat              628   1548.1   2843.8     1277.3     2626.9
execute_tool      356    168.6    924.4       10.1      769.5
```

The last two columns are the exact values, from the spans themselves (chapter 4). For whole answers the histogram is within 1% of them. That is good enough
for a dashboard and an alert, and it stores twelve counts instead of every single duration.

For model calls the p50 is 21% too high: 281 of the 489 calls between 1 and 2 seconds are faster than 1.3 seconds, but the estimate spreads them
evenly. For tools it says 168.6 ms where the truth is 10.1: most tool calls take less than 20 ms, and the first bucket is 250 ms wide. **A
histogram sees only as finely as its buckets.** Tools would need small bounds of their own. Press **Check**.
:::

:::step{type=try title="A dashboard to look at" file="22-dashboards/board.py" line="32-52"}
Your `dashboard.py` prints numbers. A team wants to see them as lines, day after day. Which lines? Four questions are enough to begin with:

| Question | What answers it |
|---|---|
| How many ask? | answers a day |
| How long do they wait? | the p50 and the p95 of whole answers |
| What does it cost? | tokens and money a day |
| Is it right? | the share of conversations that pass your checks |

The first three are on the dashboard of every web service. The fourth is yours to bring, because no server knows it: a wrong answer takes as long as
a right one, and it does not look like an error.

Phoenix draws a dashboard for every project. `board.py` is written already, and gives it two weeks to draw: the recorded week with prompt v1, and then
the same questions with chapter 20's repaired v2. The times and the tokens are the recorded ones of the model calls (the tools' time is left out). The
days are moved, so that the second week ends yesterday. For every conversation it also sends what the code checks say:

```bash run
cd /workspace/22-dashboards && phoenix-ui && python board.py
```

```text
Phoenix is on port 6006 now: open the Phoenix preview tab.
week 1, v1: 300 conversations, 236 pass the code checks
week 2, v2_fixed: 300 conversations, 273 pass the code checks
```

Phoenix needs about half a minute to store the 1,833 spans. Then, in the **Phoenix** preview tab:

1. Open **Dashboards**, and choose the project `two-weeks` at the top left.
2. Click **Last 7 Days** at the top right, type `15d`, and press Enter.

These four charts answer the four questions. `code checks` is far down on the page:

| Chart | Week 1, prompt v1 | Week 2, after the release |
|---|---|---|
| Traces | 43 to 47 answers a day | 43 to 47 answers a day |
| Trace latency, P50 | 2.5 to 2.9 seconds | 2.6 to 2.9 seconds |
| Cost | about 1 cent a day | about 1 cent a day |
| `code checks` | 0.72 to 0.88 | 0.86 to 0.95 |

Cover the last chart with your hand. The others show two healthy weeks that look alike. Nobody would guess that in the first of them one conversation in
five went wrong.

**One day is not a trend.** In the first week the line falls from 0.88 to 0.72, and nobody had changed anything. A day has 43 conversations, and chapter 14's
interval for so few is about 12 points to each side. In the same way the P95 climbs above 7 seconds on the first day of the second week, and is back the
day after: with 45 answers a day, it rests on the two or three slowest ones. So look at the level of a week, not at the step from one day to the next. The
alert rules in the next steps wait for the same reason.

**From a line to the conversations.** Open **Tracing**, then `two-weeks`. Set the time to `15d` again, put this into the filter box in place of
`parent_id is None`, and press Enter:

```text
evals["code checks"].label == "other_trader"
```

On the right, **Stats** counts 50 traces: 25 from each week. The release mended the language and the rates. It did not touch these: Ledgerline still writes
reminders and e-way bills for the invoices of other traders. Click one and read it. Chapter 26 comes back to them.

Two things to know when you build this for your own app:

- **Prices are found by name.** Phoenix has a price list inside. It knows `gpt-4o-mini`, but not our gateway's alias `lab-chat`, so `board.py` sends the
  name of the model as well. When a dashboard shows $0, look at the name first.
- **Every road needs the redaction.** These spans go to Phoenix without passing the Collector, so `masked()` takes the PANs out here. Chapter 14's
  `experiments.py` does the same.
:::

:::step{type=concept title="Alerts that people trust" file="22-dashboards/rules.yml" line="1-19"}
An alert rule has a condition in PromQL and a time for which it must hold. This one opens a ticket when the median search of the handbook takes more
than 2 seconds, for 15 minutes:

```yaml
- alert: HandbookSearchSlow
  expr: histogram_quantile(0.5, sum by (le) (rate(traces_span_metrics_duration_milliseconds_bucket{span_name="execute_tool search_handbook"}[5m]))) > 2000
  for: 15m
  labels:
    severity: ticket
```

Read the condition from the inside out:

| Part | What it does |
|---|---|
| `..._bucket{span_name="execute_tool search_handbook"}` | picks the series with this label: all buckets, all processes |
| `rate( ... [5m])` | how fast each counter grew during the last 5 minutes, per second |
| `sum by (le) ( ... )` | adds the processes up and keeps one number for each bound |
| `histogram_quantile(0.5, ... )` | the quantile, as your own function computes it |
| `> 2000` | keeps the result only when it is above 2000 ms. When something is left, the rule is true |

`rate` matters because the counters only grow. A quantile over all answers since the start would hardly move in a bad hour. A quantile over the last
minutes moves when traders feel it.

Two habits keep alerts useful:

- **Alert on what traders feel**, not on every number inside: answers that are too slow (the p95 of whole answers), and answers that are wrong too
  often. For the second we use the judged pass rate of chapter 21: a metric with the name `ledgerline_judge_pass_lower` holds the lower end of its interval.
  It is a **gauge**, a number that goes up and down.
- **Wait before you fire** (`for:`), so that one slow minute wakes nobody. A `page` calls a person now, also at night. A `ticket` waits for working
  hours. (`severity` is only a label. Alertmanager reads it and decides where the alert goes.) A pass rate that drifts down is a ticket.

A limit on the lower end depends on the sample. In chapter 21, a normal week, the lower end was 0.724 with all 1,000 answers judged, but 0.686 with the 20%
sample. A limit of 0.70 fits the first. With the second it would open a ticket every week. Choose the limit and the size of the sample together.

**Test alerts like code.** `tests.yml` is ready. It feeds made-up series to your rules, one value a minute, and says what must fire and when:

| Test | What has to happen |
|---|---|
| slow from the start | nothing after 8 minutes, a page after 13 |
| normal, and almost too slow (p95 is 7.8 s) | nobody is paged |
| only a tool is slow | nobody is paged |
| one small process is slow, with 1 answer of 100 | nobody is paged |
| a good day, then slow | a page after half an hour |
| the pass rate falls | a ticket, after two hours below the limit |

Check yourself: a rule without `for:` fires as soon as it is true once. What happens at 3 in the morning when one batch of slow answers passes within a
minute? (Somebody is woken for nothing. After a few such nights the team mutes the alert, and then it also misses the real one.)
:::

:::step{type=task task=alert_rules title="Your turn: alert rules, tested" file="22-dashboards/rules.yml" line="1-19"}
In `rules.yml`, replace the two placeholders and say how long each condition has to hold:

- `LedgerlineSlowAnswers` is true when the p95 of whole answers is above 8 seconds: over the last 10 minutes, and over all processes together. The
  spans of whole answers have the name `invoke_agent ledgerline`. It has to hold for 10 minutes.
- `LedgerlinePassRateLow` is true when the lower end of the judged pass rate is below 0.70. It has to hold for 2 hours.

`promtool` comes with Prometheus. It checks the rules and runs the tests, without a server:

```bash run
cd /workspace/22-dashboards && promtool check rules rules.yml && promtool test rules tests.yml
```

```text
Checking rules.yml
  SUCCESS: 2 rules found

Processing test file: tests.yml
  SUCCESS

```

Does the first test really watch the 10 minutes? This breaks a copy of your rules and tests the copy:

```bash run
cd /workspace/22-dashboards && mkdir -p /tmp/broken && sed 's/for: 10m/for: 1m/' rules.yml > /tmp/broken/rules.yml && cp tests.yml /tmp/broken/ && promtool test rules /tmp/broken/tests.yml
```

```text
Processing test file: /tmp/broken/tests.yml


  FAILED:
    name: slow from the start,
    alertname: LedgerlineSlowAnswers, time: 8m, 
        exp:[], 
        got:[
            0:
              Labels:{alertname="LedgerlineSlowAnswers", severity="page"}
              Annotations:{summary="p95 answer time above 8 s for 10 minutes"}
            ]
```

`exp` is what the test expects at that time: nothing. `got` is what your rule did: it paged somebody after 8 minutes.

A test sees only what its author thought of. With `[5m]` in place of `[10m]` in your rule, all seven tests still pass. So **Check** has one more test, for the
time that `rate` looks back. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your tool calls take 2 to 30 ms. The first bucket of the histogram ends at 250 ms. What does the dashboard show as their p50?
:::
- [ ] About 16 ms, because the estimate takes the middle between the fastest and the slowest call
- [ ] 0 ms, because no bucket has a bound as small as these calls
- [x] About 125 ms, because all calls lie in the first bucket and count as spread evenly over it
:::explain
The histogram knows only that every call took at most 250 ms. Half of them, spread evenly, gives 125. Give fast operations small buckets of their own.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the rule for slow answers use `rate(...[10m])` and not the counters themselves?
:::
- [x] The counters hold every answer since the start, so one bad hour would hardly move the quantile
- [ ] PromQL refuses to compute a quantile from plain counters, so every rule has to turn them into a rate first
- [ ] It makes the rule wait for 10 minutes before it fires, so that a short peak pages nobody
:::explain
The rate gives the answers of the last ten minutes. The waiting is the job of `for:`. Without a rate PromQL would compute a quantile too, but one of the whole
past: that is what the test "a good day, then slow" catches.
:::
:::

:::step{type=deep-dive title="Go deeper: dashboards and alerts in practice"}
**Prometheus and Grafana on your own computer.** In production, Prometheus runs beside the Collector, fetches `:8889` every few seconds and evaluates
`rules.yml`. Grafana draws the same quantiles as lines. Your two files work there as they are, apart from one address. This lab's machine has neither program, so
this part is for your own computer, with Docker on it. We tried it in December 2026 with the versions below.

Copy your `collector.yaml` and `rules.yml` into a new folder. In the copy of `collector.yaml`, write `0.0.0.0` in place of both `127.0.0.1`: inside a container
`127.0.0.1` is only the container itself, and nobody else could reach the Collector. Then add two files. `prometheus.yml` says where the numbers are, and which rules to watch:

```yaml
global:
  scrape_interval: 5s
rule_files: [rules.yml]
scrape_configs:
  - job_name: ledgerline
    static_configs:
      - targets: ["collector:8889"]
```

`compose.yaml` starts the three programs. Each can reach the others by the name of its service, as in `collector:8889`:

```yaml
services:
  collector:
    image: otel/opentelemetry-collector-contrib:0.167.0
    command: ["--config=/etc/collector.yaml"]
    volumes: ["./collector.yaml:/etc/collector.yaml"]
    ports: ["127.0.0.1:4320:4320"]
  prometheus:
    image: prom/prometheus:v3.17.0
    volumes: ["./prometheus.yml:/etc/prometheus/prometheus.yml", "./rules.yml:/etc/prometheus/rules.yml"]
    ports: ["127.0.0.1:9090:9090"]
  grafana:
    image: grafana/grafana:13.4.1
    ports: ["127.0.0.1:3000:3000"]
```

Run `docker compose up -d` in that folder, and let your app send its spans to `http://localhost:4320/v1/traces`. (Does its span have another name? Then write that
one in `rules.yml` in place of `invoke_agent ledgerline`.) Now look:

1. `http://localhost:9090/alerts` lists your two rules as inactive. The one on the pass rate stays so until your job of chapter 21 sends `ledgerline_judge_pass_lower`.
2. Open Grafana at `http://localhost:3000`. The first time, the name and the password are both `admin`, and it asks for a new password.
3. Click **Connections**, **Data sources**, **Add data source**, **Prometheus**. The URL is `http://prometheus:9090`. **Save & test** has to answer
   "Successfully queried the Prometheus API."
4. Click **Dashboards**, **New**, **New dashboard**, then the small chart with the blue plus, then **Configure visualization**. Set the time at the top to **Last 15 minutes**.
5. Switch **Builder** to **Code**. Paste the condition of your first rule without its limit `> 8000`, and press Shift+Enter. The p95 is a line now. Choose
   **Time series** on the right, then **Save**.

`docker compose stop` stops all three. `docker compose down` deletes the containers, and your dashboard with them. The messages to a chat or a phone come from
one more program, Alertmanager.

More from practice:

- **From a peak to a trace.** A histogram bucket can carry the ids of a few example traces, called **exemplars**. Then a peak on the dashboard leads straight
  to a slow trace in Phoenix. The connector adds them with `exemplars: { enabled: true }`.
- **Tokens are metrics too.** The library of chapter 3 sends `gen_ai.client.inference.duration` and counters such as
  `gen_ai.client.inference.usage.input_tokens` by itself. Older releases of it use other names (chapter 3), so when a chart goes empty after an update, look at the names first.
- **Not too many dimensions.** Every combination of labels is a series of its own. Split by a trader's id, and 10,000 traders make 10,000 times as many
  series. Keep such ids in the traces, and split metrics by things that have few values.
- **Sources:** Beyer, Jones, Petoff and Murphy (editors), "Site Reliability Engineering" (2016), the chapters on monitoring and on alerting from time series
  (Borgmon); Prometheus documentation (overview, histogram_quantile, unit testing for rules); OpenTelemetry Collector contrib, README of the span metrics connector.
:::

:::step{type=recap}
You can now:

- turn traces into metrics with the Collector's span_metrics connector;
- compute quantiles from histogram buckets as Prometheus does, and choose buckets that can see what you measure;
- put the four questions on one dashboard (how many, how long, how much, and is it right), and go from a line to the conversations behind it;
- write alert rules on what traders feel, with times that keep them quiet when nothing is wrong;
- test alert rules without a server, before they wake anybody.

Next, chapter 23: what traders tell you directly, and how to compare two versions on live traffic.
:::

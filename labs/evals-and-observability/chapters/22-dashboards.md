:::step{type=story title="Someone has to be told"}
Online evals produce numbers every hour: pass rates, latencies, costs. Nobody reads a log of numbers all day. A team needs
two things from them: a **dashboard** that shows at a glance how Ledgerline is doing, and **alerts** that tell a person,
at the right moment and not more often, that something needs them.

Both start from data you already have. Every answer Ledgerline gave is a trace (chapter 2), with spans for the whole answer,
each model call and each tool. This chapter turns those spans into metrics, computes the dashboard's numbers the way
Prometheus does, and writes two alert rules with tests, so they are known to fire when they should and stay quiet when they
should not.

:::mission
Configure the Collector's span_metrics connector to turn the week's traces into latency histograms, and compute calls, p50
and p95 per operation from them; then write two alert rules and make them pass promtool's unit tests.
:::
:::

:::step{type=history title="From Borgmon to Prometheus"}
Inside Google, the monitoring system for its Borg clusters, Borgmon, scraped numbers from every server and evaluated rules
over them. Engineers who left Google missed it. In 2012 two of them, Matt T. Proud and Julius Volz, started an open-source
system in the same spirit at SoundCloud in Berlin, and called it **Prometheus**. It scrapes plain-text metrics over HTTP,
stores them as time series, and has its own query language, PromQL. In 2016 it became the second project of the Cloud
Native Computing Foundation, after Kubernetes.

Its text format is now what most tools speak, including the OpenTelemetry Collector's prometheus exporter you use here.
Grafana draws dashboards from it; Alertmanager routes its alerts to chat, email or a phone.
:::

:::step{type=concept title="Spans in, histograms out" file="22-dashboards/collector.yaml" line="1-21"}
A **connector** in the Collector is the exporter of one pipeline and the receiver of another. The **span_metrics**
connector reads every span that passes through it and keeps, per span name and the dimensions you choose:

- a **calls** counter (`traces_span_metrics_calls_total`);
- a **duration histogram** (`traces_span_metrics_duration_milliseconds_bucket`): for each bucket bound `le` ("less than or
  equal"), how many spans were at most that long. The counts are cumulative: the 5 s bucket includes everything in the
  4 s bucket.

So the config needs a traces pipeline that **exports to** span_metrics, and a metrics pipeline that **receives from**
span_metrics and exports to prometheus (served on :8889). Choose buckets for the durations you care about: whole answers
take 1 to 15 seconds, so the bounds here are 250 ms to 15 s. Add `gen_ai.operation.name` as a dimension, so you can split
answers (`invoke_agent`), model calls (`chat`) and tools (`execute_tool`).

One detail of this week's data: it was recorded in six processes (the week ran in shards), so every series appears six
times, once per `service.instance.id`. A dashboard must add them up, per bucket, before taking a quantile: `sum by (le)` in
PromQL.

Check yourself: why must the per-instance counts be summed before the quantile, not the quantiles averaged? (A quantile of
a combined distribution is not the average of quantiles. Summing the bucket counts combines the distributions correctly.)
:::

:::step{type=example title="Worked example: a quantile from buckets"}
Only to read. 100 answers in these cumulative buckets: `le=1000: 10, le=2000: 60, le=5000: 95, le=+Inf: 100`. For p50:

1. Rank = 0.5 x 100 = 50.
2. The first bucket whose count reaches 50 is `le=2000` (60). The one before it ends at 1000 ms with 10.
3. Assume the 50 answers in that bucket are spread evenly: 1000 + (2000 - 1000) x (50 - 10) / (60 - 10) = **1800 ms**.

For p99, rank 99 falls in the +Inf bucket, which has no upper bound, so Prometheus returns the last finite bound, 5000 ms.
That is why the top bucket must be above anything you want to measure.
:::

:::step{type=task task=span_metrics title="Your turn: metrics from traces" file="22-dashboards/dashboard.py" line="67-78"}
1. In `collector.yaml`, add a `connectors:` section with `span_metrics` (`metrics_flush_interval: 1s`, the explicit
   buckets in the TODO, `dimensions: [{name: gen_ai.operation.name}]`), make the traces pipeline export to
   `span_metrics`, and add a `metrics` pipeline from `span_metrics` to `prometheus`.
2. In `dashboard.py`, write `buckets(all_samples, operation)` (sum by `le`, sorted, `+Inf` as `float("inf")`) and
   `histogram_quantile(q, cumulative)`, as in the worked example.

```bash run
cd /workspace/22-dashboards && python dashboard.py
```

Captured in this lab with the finished code:

```text
operation       calls      p50      p95  exact p50  exact p95
invoke_agent      313   2932.6   5630.6     2943.2     5605.4
chat              628   1548.1   2843.8     1277.3     2626.9
execute_tool      356    168.6    924.4       10.1      769.5
```

For whole answers, the histogram is within 1% of the exact values from chapter 4: good enough for a dashboard and an alert,
at a fraction of the storage. For tools it is badly off: p50 168.6 ms where the truth is 10.1, because most tool calls take
under 20 ms and the first bucket is 250 ms wide. **A histogram can only see as finely as its buckets.** Tools would need
their own, smaller bounds. Press **Check**.
:::

:::step{type=concept title="Alerts people can trust" file="22-dashboards/rules.yml" line="1-21"}
An alert is a PromQL condition plus a duration. Two habits keep alerts useful:

- **Alert on what traders feel**, not on every internal number: answers too slow (p95 of whole answers), and answers too
  often wrong (the online judge's corrected pass rate from chapter 21, exported as a gauge, `ledgerline_judge_pass_lower`:
  the lower end of its interval). A slow tool matters only if it makes answers slow.
- **Wait before firing** (`for:`), so one slow minute pages nobody. Pages (`severity: page`) wake someone; tickets
  (`severity: ticket`) wait for working hours. A pass rate that drifts down is a ticket.

The slow-answer rule in PromQL:

```text
histogram_quantile(0.95, sum by (le) (rate(traces_span_metrics_duration_milliseconds_bucket{span_name="invoke_agent ledgerline"}[10m]))) > 8000
```

`rate(...[10m])` turns the ever-growing counters into answers per second over the last ten minutes, so the quantile is of
**recent** answers, not of everything since the start.

**Test alerts like code.** `tests.yml` (written) feeds made-up series to the rules and states what must fire when:
slow answers must page after 10 minutes and not before, normal traffic and slow tools must page nobody, and a pass rate of
0.66 must open a ticket only after two hours below 0.70. `promtool test rules` runs them in a second, offline.

Check yourself: a rule without `for:` fires on a single bad evaluation. What happens at 3 a.m. when one batch of slow
answers passes in a minute? (Someone is woken for nothing, and after a few nights the team mutes the alert.)
:::

:::step{type=task task=alert_rules title="Your turn: alert rules, tested" file="22-dashboards/rules.yml" line="1-21"}
In `rules.yml`, replace both placeholder expressions and add the durations:

1. LedgerlineSlowAnswers: the expression above, `for: 10m`.
2. LedgerlinePassRateLow: `ledgerline_judge_pass_lower < 0.70`, `for: 2h`.

```bash run
cd /workspace/22-dashboards && promtool check rules rules.yml && promtool test rules tests.yml
```

Captured in this lab with the finished rules:

```text
Checking rules.yml
  SUCCESS: 2 rules found

  SUCCESS
```

Try breaking one: change `for: 10m` to `for: 1m`, run the tests again, and read the failure. The 8-minute test catches it:
the alert fires too soon. Put it back, and press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your tool spans take 2 to 30 ms. The span_metrics buckets start at 250 ms. What does the dashboard's p50 for tools show?
:::
- [ ] The right value, rounded
- [x] A value inside the first bucket, driven by the bucket's width, not by the tools
- [ ] Zero
:::explain
Interpolation assumes values are spread across the bucket. With every value in the first bucket, the quantile is a share
of 250 ms. Give fast operations their own small buckets.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the slow-answer rule use `rate(...[10m])` instead of the raw bucket counters?
:::
- [ ] Counters cannot be used in PromQL
- [x] The counters grow for ever; rate gives the recent answers, so a slowdown now is not drowned by a good week
- [ ] rate is faster to compute
:::explain
A quantile over all answers since the start would barely move during a bad hour. Over a window, it moves when traders feel
it.
:::
:::

:::step{type=deep-dive title="Go deeper: dashboards and alerts in practice"}
- **Run Prometheus and Grafana** beside the Collector: Prometheus scrapes `:8889` and evaluates `rules.yml`; Grafana draws
  the same quantiles; Alertmanager sends pages and tickets. The rule files you tested here work unchanged.
- **Exemplars.** A histogram bucket can carry the trace id of one example span, so a spike on the dashboard links straight
  to a slow trace in Phoenix.
- **Cost and tokens** are metrics too: the GenAI semantic conventions define `gen_ai.client.token.usage` and
  `gen_ai.client.operation.duration`, which instrumentation like chapter 3's emits directly.
- **Sources:** Prometheus documentation (histograms and summaries, histogram_quantile, unit testing rules); OpenTelemetry
  Collector, span metrics connector; the Prometheus project's history page.
:::

:::step{type=recap}
You can now:

- turn traces into metrics with the Collector's span_metrics connector;
- compute quantiles from histogram buckets the way Prometheus does, and choose buckets that can see what you measure;
- write alert rules on what traders feel, with durations that keep them quiet on noise;
- test alert rules offline before they wake anyone.

Next, chapter 23: what traders tell you directly, and how to compare two versions on live traffic.
:::

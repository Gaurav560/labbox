:::step{type=story title="Find out before the passengers do"}
Until now you have watched Busboard by asking: `kubectl get pods`, `curl`, a look at the Preview tab. That works while
you are looking. At 2 am nobody is looking, and the first sign of trouble is a passenger at Clock Tower staring at a
board that has not changed in ten minutes.

A production team wants the opposite: the system tells **them**, first. That takes three kinds of signal, which
together are called **observability**:

| Signal | Answers | Here |
|---|---|---|
| **logs** | what exactly happened in this request? | Busboard's JSON logs, read with `kubectl logs` and `jq` |
| **events** | what did Kubernetes do, and why? | `kubectl events` (chapter 10) |
| **metrics** | how much, how fast, how often, over time? | numbers scraped by **Prometheus**, and alerts on them |

:::mission
Read the API's logs across all its pods, ship API 1.3.0 with Prometheus metrics, run Prometheus in its own namespace,
ask it how busy and how fast the API is, and write two alerts, one of which you will watch fire when the feed stops.
:::
:::

:::step{type=try title="Logs across copies"}
The API logs one JSON line per request (chapter 5 turned that on). `-l` reads every pod with a label at once;
`--prefix` says which pod each line came from. Twenty requests through the Gateway, each with its own request id:

```bash run
for i in $(seq 20); do curl -s -o /dev/null -H "Host: board.varunpur.local" -H "X-Request-ID: stop-$i" 127.0.0.1/api/arrivals; done; kubectl logs -n busboard -l app.kubernetes.io/component=api --prefix --since=1m | grep stop-1 | head -2
```

```text
[pod/api-769bf745df-9w46r/api] {"time": "2026-12-09T18:55:32", "level": "info", "msg": "request", "method": "GET", "path": "/api/arrivals", "status": 200, "ms": 1.2, "request_id": "stop-10"}
[pod/api-769bf745df-9w46r/api] {"time": "2026-12-09T18:55:32", "level": "info", "msg": "request", "method": "GET", "path": "/api/arrivals", "status": 200, "ms": 1.2, "request_id": "stop-12"}
```

JSON lines are made for `jq`. Pick fields, or summarise:

```bash run
kubectl logs -n busboard -l app.kubernetes.io/component=api --since=1m | jq -c 'select(.path == "/api/arrivals") | {time, status, ms, request_id}' | tail -3
kubectl logs -n busboard -l app.kubernetes.io/component=api --since=1m | jq -s 'map(select(.path == "/api/arrivals")) | {requests: length, slowest_ms: (map(.ms) | max), errors: (map(select(.status >= 500)) | length)}'
```

```text
{"time":"2026-12-09T18:55:32","status":200,"ms":1.9,"request_id":"stop-15"}
{"time":"2026-12-09T18:55:32","status":200,"ms":1.5,"request_id":"stop-17"}
{"time":"2026-12-09T18:55:32","status":200,"ms":1.2,"request_id":"stop-19"}
{
  "requests": 20,
  "slowest_ms": 2.3,
  "errors": 0
}
```

One trap: with a label selector, `kubectl logs` shows only the **last 10 lines of each pod** unless you pass `--tail`
(here, 10 requests from each of the two pods made exactly 20). For more, `--tail=-1` means all.

`kubectl logs` reads what the node still has: when a pod is deleted, its logs go with it. Real clusters ship every
container's output to a central store (Loki, Elasticsearch, a cloud's logging service) with a collector on each
node. The JSON shape is what makes those stores useful: you search fields, not text.
:::

:::step{type=concept title="Metrics, Prometheus and four golden signals"}
An air traffic controller does not wait for a pilot to call with a problem: the radar shows every aircraft, all the time, and an alarm sounds when two come too close. Metrics and alerts give a service the same kind of screen.

:::photo{src="/lesson-images/kubernetes/radar-scope.webp" alt="A round radar display in a dark control room, with aircraft positions and lines drawn on a dark blue background" credit="Lance Cpl. Donald Dugger, U.S. Marine Corps" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AAir_Traffic_Control_Plays_a_Key_Role_at_MCAS_Iwakuni_%289602424%29.jpg"}
An air traffic control radar screen: everything at once, all the time.
:::

A log line describes one event; a **metric** is a number sampled over time: requests so far, the 95th percentile
latency, the age of the arrivals. **Prometheus**, the CNCF's second project after Kubernetes, works by **scraping**:
every 15 seconds it asks each target's `/metrics` for its current numbers and stores them as time series. You ask it
questions in **PromQL**.

Busboard's API had no `/metrics`, so this chapter ships **API 1.3.0** (`20-observability/api-1.3.0`), instrumented with
the standard `prometheus-client` library:

| Metric | Type | Means |
|---|---|---|
| `busboard_requests_total{path, status}` | counter (only goes up) | requests served |
| `busboard_request_seconds{path}` | histogram (counts in buckets) | how long requests took |
| `busboard_arrivals_age_seconds` | gauge (goes up and down) | how old the arrivals in Redis are |

The first two cover three of the "four golden signals" Google's SRE book recommends watching for any service:
**traffic**, **errors** and **latency** (the fourth is **saturation**, which `kubectl top` and chapter 11's limits
show). The third is Busboard's own: the board's real health is fresh arrivals. The paths are a fixed list, so a
stranger requesting `/random-1`, `/random-2` and so on cannot create endless series and exhaust Prometheus' memory: that
is called a **cardinality** explosion.

Prometheus finds its targets through the Kubernetes API (it needs only permission to list pods) and keeps those whose
pods carry an annotation:

```yaml
  template:
    metadata:
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8080"
        prometheus.io/path: /metrics
```

The annotations are only a convention that `prometheus/prometheus.yml` (in this chapter's folder) follows, with its
`relabel_configs`. The Prometheus Operator replaces it with `ServiceMonitor` objects on larger clusters.
:::

:::step{type=task task=prometheus_scraping title="Your turn: Prometheus scraping the API" file="20-observability/k8s/api.yaml" line="28-32"}
1. Build API 1.3.0 (its tests now include one for `/metrics`):

```bash run
cd /workspace/20-observability && docker build -q -t busboard-api:1.3.0 --build-arg VERSION=1.3.0 api-1.3.0
```

2. In `20-observability/k8s/api.yaml` (the API at 1.3.0), replace the TODO with the three annotations above, under the
   pod template's `metadata`.
3. Prometheus will live in the namespace `monitoring`, and Busboard's NetworkPolicy (chapter 18) admits only web and
   Traefik to the API. In `k8s/api-policy.yaml`, replace the TODO with one more `from` entry: pods labelled
   `app.kubernetes.io/name: prometheus` in the namespace labelled `kubernetes.io/metadata.name: monitoring`.
4. The canary of chapter 15 has done its job: 1.3.0 replaces every copy, and `k8s/route.yaml` sends all of `/api` to
   `api` again. Apply everything, start Prometheus, and ask it for its targets:

```bash run
cd /workspace/20-observability && kubectl apply -f k8s/route.yaml && kubectl delete deployment,service api-canary -n busboard && kubectl apply -f k8s/api-policy.yaml -f k8s/api.yaml -f k8s/monitoring.yaml && kubectl create configmap prometheus-config -n monitoring --from-file=prometheus/ && kubectl rollout status deployment/api -n busboard --timeout=180s >/dev/null && kubectl rollout status deployment/prometheus -n monitoring --timeout=180s && sleep 20 && kubectl exec -n monitoring deploy/prometheus -- wget -qO- "localhost:9090/api/v1/targets?state=active" | jq -r '.data.activeTargets[] | "\(.labels.pod) \(.health) \(.lastError)"'
```

```text
...
deployment "prometheus" successfully rolled out
api-769bf745df-9w46r up 
api-769bf745df-qqnlc up 
```

Both API pods, `up`, no error. (`monitoring.yaml` makes the namespace restricted too, a ServiceAccount that may only
list pods, and Prometheus as uid 65534 on a read-only file system, keeping two hours of data. It uses 42 MiB here.)

The usual slips:

- **Targets `down` with `context deadline exceeded`**: the NetworkPolicy does not admit Prometheus yet.
- **No targets at all**: the annotations are on the Deployment's own `metadata` instead of the pod template's.
- **`configmaps "prometheus-config" already exists`**: update it with the `--dry-run=client -o yaml | kubectl apply
  -f -` idiom, then `kubectl rollout restart deployment/prometheus -n monitoring`.

Press **Check**.
:::

:::step{type=try title="Asking Prometheus"}
PromQL queries go to `/api/v1/query`. A small helper, then three questions, after a minute of steady traffic through
the Gateway (about ten requests a second):

```bash run
q() { kubectl exec -n monitoring deploy/prometheus -- wget -qO- "localhost:9090/api/v1/query?query=$1" | jq -r '.data.result[] | "\(.metric.pod // "all") \(.value[1] | tonumber | . * 1000 | round / 1000)"'; }
q 'sum%20by%20(pod)%20(rate(busboard_requests_total%7Bpath%3D%22/api/arrivals%22%7D%5B1m%5D))'
q 'histogram_quantile(0.95,%20sum%20by%20(le)%20(rate(busboard_request_seconds_bucket%7Bpath%3D%22/api/arrivals%22%7D%5B1m%5D)))'
```

```text
api-769bf745df-qqnlc 4.356
api-769bf745df-9w46r 4.356
all 0.005
```

(The `%20`, `%7B` and so on are spaces and braces written for a URL.) Read in plain words:

| Query | Means | Answer |
|---|---|---|
| `sum by (pod) (rate(busboard_requests_total{path="/api/arrivals"}[1m]))` | requests per second, per pod, over the last minute | 4.4 each: Traefik's round robin, even |
| `histogram_quantile(0.95, sum by (le) (rate(busboard_request_seconds_bucket{...}[1m])))` | the time 95% of requests stayed under | 5 ms |

`rate()` needs samples on both sides of the traffic: the first time this page asked, right after a burst of 300
requests in three seconds, it answered 0.04 per second, because the burst fell between two scrapes. Metrics show
trends, sampled every 15 seconds; logs show each request. You need both.
:::

:::step{type=concept title="Alerts"}
An **alerting rule** is a PromQL expression with a duration: when the expression is true for every evaluation during
`for:`, the alert **fires**. Before that it is **pending**, which filters out blips.

```yaml
      - alert: FeedStale
        expr: max(busboard_arrivals_age_seconds) > 30
        for: 30s
        labels:
          severity: page
        annotations:
          summary: "The board's arrivals are {{ $value }} s old: is the feed running?"
```

Good alerts describe **symptoms users feel** (arrivals older than 30 seconds; no API answering), not causes (a pod
restarted, CPU at 80%), and every one that pages a person should need a person. Prometheus only decides that an alert
fires; a separate program, **Alertmanager**, groups alerts, silences them during maintenance and sends them to email,
Slack or a phone. This chapter stops at firing.
:::

:::step{type=task task=alert_rules title="Your turn: two alerts, one proven" file="20-observability/prometheus/rules.yml" line="5-6"}
1. In `20-observability/prometheus/rules.yml`, replace the two TODOs with two rules:
   - `BusboardApiDown`: `sum(up{job="busboard-api"}) == 0 or absent(up{job="busboard-api"})`, `for: 1m`, label
     `severity: page`, a `summary` annotation (the `absent` catches "no targets at all", where `sum` gives nothing);
   - `FeedStale`: as in the concept step.
2. Update the ConfigMap, restart Prometheus so it reads it, and let `promtool` check the file as loaded:

```bash run
cd /workspace/20-observability && kubectl create configmap prometheus-config -n monitoring --from-file=prometheus/ --dry-run=client -o yaml | kubectl apply -f - && kubectl rollout restart deployment/prometheus -n monitoring && kubectl rollout status deployment/prometheus -n monitoring && kubectl exec -n monitoring deploy/prometheus -- promtool check rules /etc/prometheus/rules.yml
```

```text
...
Checking /etc/prometheus/rules.yml
  SUCCESS: 2 rules found
```

3. Stop the feed and watch the alert's state every ten seconds:

```bash run
kubectl scale deployment/feed -n busboard --replicas=0; s=$(date +%s); for i in $(seq 14); do sleep 10; st=$(kubectl exec -n monitoring deploy/prometheus -- wget -qO- localhost:9090/api/v1/alerts | jq -r '[.data.alerts[] | select(.labels.alertname=="FeedStale") | .state] | first // "inactive"'); age=$(kubectl exec -n monitoring deploy/prometheus -- wget -qO- "localhost:9090/api/v1/query?query=max(busboard_arrivals_age_seconds)" | jq -r '.data.result[0].value[1]'); printf "%4ss  age %6s  FeedStale %s\n" $(( $(date +%s) - s )) "$age" "$st"; [ "$st" = firing ] && break; done; kubectl scale deployment/feed -n busboard --replicas=1
```

```text
deployment.apps/feed scaled
  10s  age    7.7  FeedStale inactive
  20s  age   19.1  FeedStale inactive
  30s  age   22.7  FeedStale inactive
  40s  age   37.7  FeedStale pending
  51s  age   49.1  FeedStale pending
  61s  age   52.7  FeedStale pending
  71s  age   67.7  FeedStale firing
deployment.apps/feed scaled
```

The age grew in steps of 15 seconds (one scrape each), passed 30 at about 40 seconds (**pending**), stayed above it for
`for: 30s` and **fired** at 71 seconds, with its summary filled in: "The board's arrivals are 64.1 s old: is the feed
running?". From a stopped feed to an alert, a little over a minute, with nobody looking.

Check runs the same drill (feed stopped, then restored, always) and accepts pending or firing.

Press **Check**.
:::

:::step{type=history title="Prometheus and the CNCF"}
Prometheus was started at SoundCloud in 2012 by former Google engineers Matt Proud and Julius Volz, inspired by
Borgmon, Google's internal monitoring system for Borg. It was announced publicly in 2015, joined the CNCF in **2016**
as its **second project**, after Kubernetes, and graduated in 2018, again second. Kubernetes itself exposes Prometheus
metrics from every component, which is why the two grew up together.

The "four golden signals" come from Google's *Site Reliability Engineering* book (2016). OpenTelemetry, a CNCF project
formed in 2019 from two earlier ones (OpenTracing and OpenCensus), now standardises how programs emit metrics, logs and
**traces** (the path of one request through many services), and Prometheus 3 (2024) reads OpenTelemetry's metrics
directly.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Busboard's API count requests by a fixed list of paths, and put everything else under "other"?
:::
- [ ] To make the metrics page shorter
- [x] Each distinct label value is a new time series; letting any requested path become a label lets anyone create endless series and exhaust Prometheus
- [ ] Prometheus cannot store paths
:::explain
That is a cardinality explosion. Labels should have a small, known set of values: paths from a fixed list, status
codes, pod names.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
FeedStale has `for: 30s`. The arrivals pass 30 seconds old at 40 s after the feed stops. When does the alert fire?
:::
- [ ] At 40 s
- [x] About 30 s later, after the condition has held at every evaluation for the whole `for:` (here at 71 s)
- [ ] Never: `for:` only delays notifications
:::explain
While the condition holds but `for:` has not elapsed, the alert is pending. That filters out short blips at the cost of
some delay.
:::
:::

:::step{type=recap}
You can now:

- read logs across all of a Deployment's pods with `-l` and `--prefix`, filter JSON logs with `jq`, and remember the
  10-lines-per-pod default;
- instrument a service with counters, histograms and gauges, and keep label values bounded;
- run Prometheus in its own namespace, with discovery by pod annotations and a NetworkPolicy that admits it;
- ask Prometheus for request rates and percentiles in PromQL;
- write alerting rules on symptoms, check them with `promtool`, and watch one go pending, then firing.

Next, chapter 21: Kustomize. Busboard's manifests are scattered over twenty chapter folders; you gather them into one
base with an overlay per environment, and a configuration change that rolls out by itself.
:::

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
| **metrics** | how much, how fast, how often, over time? | numbers collected by **Prometheus**, and alerts on them |

:::tip
**This chapter starts** with the board as chapter 19 left it. Did you skip chapters, or is this a new machine? Then the page adds
what is missing, in one to four minutes. Is a task of chapter 19 still open? Then put the cluster to this start yourself:
`bash /lab/setup/busboard.sh 20`. Your files in `/workspace` stay.
:::

:::mission
Read the API's logs across all its pods, ship API 1.3.0 with metrics, run Prometheus in its own namespace, ask it how busy and
how fast the API is, see the answer drawn, and write two alerts, one of which you will watch fire when the feed stops.
:::
:::

:::step{type=try title="Logs across copies"}
The API logs one JSON line per request (chapter 5 turned that on). `-l` reads every pod with a label at once;
`--prefix` says which pod each line came from. Twenty requests through the Gateway, each with its own request id:

```bash run
for i in $(seq 20); do curl -s -o /dev/null -H "Host: board.varunpur.local" -H "X-Request-ID: stop-$i" 127.0.0.1/api/arrivals; done; kubectl logs -n busboard -l app.kubernetes.io/component=api --prefix --since=1m | grep stop-1 | head -2
```

```text
[pod/api-6f74675896-8x5wc/api] {"time": "2026-12-24T00:53:44", "level": "info", "msg": "request", "method": "GET", "path": "/api/arrivals", "status": 200, "ms": 3.6, "request_id": "stop-11"}
[pod/api-6f74675896-8x5wc/api] {"time": "2026-12-24T00:53:44", "level": "info", "msg": "request", "method": "GET", "path": "/api/arrivals", "status": 200, "ms": 10.8, "request_id": "stop-13"}
```

JSON lines are made for `jq`. `grep` picks the lines of your twenty requests. `jq` takes fields out of each line, or adds all of
them up (with `-s` it reads the lines as one list):

```bash run
kubectl logs -n busboard -l app.kubernetes.io/component=api --tail=-1 --since=10m | grep '"stop-' | jq -c '{time, status, ms, request_id}' | tail -3
kubectl logs -n busboard -l app.kubernetes.io/component=api --tail=-1 --since=10m | grep '"stop-' | jq -s '{requests: length, slowest_ms: (map(.ms) | max), errors: (map(select(.status >= 500)) | length)}'
```

```text
{"time":"2026-12-24T00:53:44","status":200,"ms":3.2,"request_id":"stop-14"}
{"time":"2026-12-24T00:53:44","status":200,"ms":5.9,"request_id":"stop-16"}
{"time":"2026-12-24T00:53:44","status":200,"ms":3.4,"request_id":"stop-18"}
{
  "requests": 18,
  "slowest_ms": 31.6,
  "errors": 0
}
```

You sent twenty requests, and 18 are counted. Where are the other two? With the canary of chapter 15: it still gets one request in ten, and
its pod has a component label of its own. A selector can also name a list of values:

```bash run
kubectl logs -n busboard -l "app.kubernetes.io/component in (api, api-canary)" --tail=-1 --since=10m | grep -c '"stop-'
```

```text
20
```

One trap: with a label selector, `kubectl logs` shows only the **last 10 lines of each pod**, unless you say something else. `--tail=-1`
means all of them, and `--since=10m` keeps those of the last ten minutes.

`kubectl logs` reads what the node still has: when a pod is deleted, its logs go with it. Real clusters send every container's
output to a central store (Loki, Elasticsearch, a cloud's logging service), with a collector on each node, like chapter 19's
DaemonSet. The store keeps the logs of deleted pods too, and it answers questions about all of them at once. In Loki, the errors of
the whole namespace are one line:

```text
{namespace="busboard"} | json | status >= 500
```

The JSON shape is what makes that possible: `| json` turns every field of a line into something that you can ask for, as `jq` did just
now.
:::

:::step{type=concept title="Metrics, Prometheus and four golden signals" file="20-observability/api-1.3.0/app/main.py" line="82-84"}
An air traffic controller does not wait for a pilot to call with a problem: the radar shows every aircraft, all the time, and an
alarm sounds when two come too close. Metrics and alerts give a service the same kind of screen.

:::photo{src="/lesson-images/kubernetes/radar-scope.webp" alt="A round radar display in a dark control room, with aircraft positions and lines drawn on a dark blue background" credit="Lance Cpl. Donald Dugger, U.S. Marine Corps" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AAir_Traffic_Control_Plays_a_Key_Role_at_MCAS_Iwakuni_%289602424%29.jpg"}
An air traffic control radar screen: everything at once, all the time.
:::

A log line describes one event. A **metric** is a number that is measured again and again: requests so far, the time an answer
took, the age of the arrivals. **Prometheus**, the CNCF's second project after Kubernetes, collects such numbers. Again and again it
asks each of its **targets** for a page with their current numbers, usually at the path `/metrics`, and keeps them with the time.
That is called **scraping**. Prometheus does it once a minute, unless its configuration says otherwise; the one in this chapter says
every 15 seconds. A number over time is a **time series**. You ask Prometheus questions in its own language, **PromQL**.

Busboard's API had no `/metrics`, so this chapter ships **API 1.3.0** (`20-observability/api-1.3.0`). It uses the standard
library `prometheus-client`. Three lines in `app/main.py` make the metrics:

```python
REQUESTS = Counter("busboard_requests_total", "Requests served", ["path", "status"])
DURATION = Histogram("busboard_request_seconds", "Time to answer a request", ["path"])
ARRIVALS_AGE = Gauge("busboard_arrivals_age_seconds", "How old the arrivals in Redis are (-1: there are none)")
```

| Type | How it behaves | Here |
|---|---|---|
| **counter** | only goes up | requests served, one counter for each path and status |
| **histogram** | counts how many requests took up to 5 ms, up to 10 ms, up to 25 ms and so on | how long the answers took |
| **gauge** | goes up and down | how old the arrivals in Redis are, in seconds |

After each request, the first is raised by one and the second notes its time; the gauge is measured when Prometheus asks.

Google's book on running services (*Site Reliability Engineering*) names **four golden signals** to watch for any service. The first
two metrics give you three of them: **traffic**, **errors** and **latency** (how long an answer takes). The fourth is
**saturation**, how full something is; `kubectl top` and chapter 11's limits show that. The third metric is Busboard's own. For
passengers, "the board works" means one thing: fresh arrivals.

The words in square brackets, like `path` and `status`, are **labels**: they say what a number is about. Every new value of a label is a new time series. The API therefore
counts by a fixed list of paths, and everything else as `other`. Otherwise a stranger who asks for `/random-1`, `/random-2` and so on
could create endless series, until Prometheus runs out of memory. That is known as a **cardinality** explosion.

**How does Prometheus find its targets?** It asks the Kubernetes API for the pods (its only permission) and keeps those that carry a
certain annotation. The library's search service answers on port 9200, with its numbers at `/stats`:

```yaml
  template:
    metadata:
      labels:
        app: search
      annotations:
        prometheus.io/scrape: "true"      # "yes, ask me"
        prometheus.io/port: "9200"
        prometheus.io/path: /stats
```

An annotation is always a text, so the port and `true` stand in quotes. The three names mean nothing to Kubernetes. They are a
convention, and `prometheus/prometheus.yml` in this chapter's folder follows it, in its `relabel_configs`. Larger clusters often use the
Prometheus Operator, which has an object of its own for that (`ServiceMonitor`).
:::

:::step{type=task task=prometheus_scraping title="Your turn: Prometheus scraping the API" file="20-observability/k8s/api.yaml" line="28-32"}
1. Build API 1.3.0. It is chapter 12's API plus `/metrics`:

```bash run
cd /workspace/20-observability && docker build -q -t busboard-api:1.3.0 --build-arg VERSION=1.3.0 api-1.3.0
```

```text
sha256:ec3a5c86cd93899090f44dc4f2813e932908594f266724c2bd9e2a47a3a29e1f
```

2. `20-observability/k8s/api.yaml` runs this version already. At its TODO, let the pods say that they want to be scraped. The API
   answers on port 8080, and its numbers are at `/metrics`.
3. Prometheus will live in the namespace `monitoring`, and Busboard's NetworkPolicy lets only `web` and Traefik in. In
   `k8s/api-policy.yaml`, at the TODO, let Prometheus in, too. Its pods carry the label `app.kubernetes.io/name: prometheus`. The
   entry above, for Traefik, is about a pod in another namespace as well.
4. Apply the folder. The canary of chapter 15 has done its job: 1.3.0 replaces every copy, and `k8s/route.yaml` sends all of `/api`
   to `api` again. So the canary can go:

```bash run
cd /workspace/20-observability && kubectl apply -f k8s/ && kubectl delete deployment,service api-canary -n busboard --ignore-not-found
```

```text
networkpolicy.networking.k8s.io/api configured
deployment.apps/api configured
namespace/monitoring created
serviceaccount/prometheus created
clusterrole.rbac.authorization.k8s.io/prometheus-discovery created
clusterrolebinding.rbac.authorization.k8s.io/prometheus-discovery created
deployment.apps/prometheus created
service/prometheus created
httproute.gateway.networking.k8s.io/board configured
deployment.apps "api-canary" deleted from busboard namespace
service "api-canary" deleted from busboard namespace
```

5. Give Prometheus its configuration, wait for both, and ask it for its targets:

```bash run
cd /workspace/20-observability && kubectl create configmap prometheus-config -n monitoring --from-file=prometheus/ --dry-run=client -o yaml | kubectl apply -f - && kubectl rollout status deployment/api -n busboard --timeout=120s | tail -1 && kubectl rollout status deployment/prometheus -n monitoring --timeout=120s | tail -1
```

```text
configmap/prometheus-config created
deployment "api" successfully rolled out
deployment "prometheus" successfully rolled out
```

```bash run
sleep 20; kubectl exec -n monitoring deploy/prometheus -- wget -qO- "localhost:9090/api/v1/targets?state=active" | jq -r '.data.activeTargets[] | "\(.labels.pod) \(.health) \(.lastError)"'
```

```text
api-7774d4ccb5-hqgbj up
api-7774d4ccb5-rfvzg up
```

Both API pods are `up`, and there is no error after the word. (`monitoring.yaml` makes the namespace `restricted`, a ServiceAccount
that may only read pods, and Prometheus as an ordinary user on a read-only file system. It keeps two hours of data, and uses
about 55 MiB of memory here.)

The usual slips:

- **`down`, with `connect: connection refused`**: the NetworkPolicy still keeps Prometheus out. (The same words can mean that nothing listens
  on this port. Here the API does: its probes ask the same port, and the pods are ready.)
- **No targets at all**: the annotations stand in the Deployment's own `metadata`, at the top of the file. They belong to the pod
  template, beside its labels.
- **A very long message that ends with `cannot convert int64 to string`**: the port needs quotes.

Press **Check**.
:::

:::step{type=try title="What Prometheus reads"}
`/metrics` is a page of plain text. Send 30 requests, so that there is something to count, and look at the page of one API pod, through
the NodePort:

```bash run
for i in $(seq 30); do curl -s -o /dev/null -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals; done; curl -s 127.0.0.1:30081/metrics | grep -E '^busboard_(requests_total|arrivals)|^busboard_request_seconds_bucket.le="(0.0(05|1|25|5)|.Inf)",path="/api/arrivals"'
```

```text
busboard_requests_total{path="other",status="200"} 3.0
busboard_requests_total{path="/api/arrivals",status="200"} 15.0
busboard_request_seconds_bucket{le="0.005",path="/api/arrivals"} 7.0
busboard_request_seconds_bucket{le="0.01",path="/api/arrivals"} 14.0
busboard_request_seconds_bucket{le="0.025",path="/api/arrivals"} 14.0
busboard_request_seconds_bucket{le="0.05",path="/api/arrivals"} 15.0
busboard_request_seconds_bucket{le="+Inf",path="/api/arrivals"} 15.0
busboard_arrivals_age_seconds 2.0
```

Every line is one time series: a name, its labels in braces, and its value at this moment.

- **The counter**: this pod served 15 of your 30 requests. The other pod has a page of its own, with the other 15. Prometheus reads both, and can
  add them up. The requests with `path="other"` are Prometheus' own visits to `/metrics`.
- **The histogram**: `le` stands for "less than or equal". Seven requests took up to 5 milliseconds (0.005 s), 14 up to 10, and all 15 up to 50.
  Every line includes the ones before it, and `+Inf` counts all of them.
- **The gauge**: the arrivals in Redis were 2 seconds old.

(The whole page is longer: the library also reports about Python itself. `grep` keeps Busboard's own lines.)
:::

:::step{type=try title="Asking Prometheus"}
Now some steady traffic through the Gateway: 600 requests, one after the other, with a tenth of a second between them. That takes
between one and two minutes:

```bash run
for r in $(seq 6); do for i in $(seq 100); do curl -s -o /dev/null -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals; sleep 0.1; done; echo "$((r * 100)) requests sent"; done
```

```text
100 requests sent
200 requests sent
300 requests sent
400 requests sent
500 requests sent
600 requests sent
```

Now ask how many requests each pod served per second, over the last minute. `promtool`, which comes with Prometheus, sends the
question:

```bash run
kubectl exec -n monitoring deploy/prometheus -- promtool query instant http://localhost:9090 'sum by (pod) (rate(busboard_requests_total{path="/api/arrivals"}[1m]))'
```

```text
{pod="api-7774d4ccb5-hqgbj"} => 3.222222222222222 @[1798072343.009]
{pod="api-7774d4ccb5-rfvzg"} => 3.1999999999999997 @[1798072343.009]
```

Read a PromQL query from the inside out:

| Piece | Means |
|---|---|
| `busboard_requests_total{path="/api/arrivals"}` | the counters of this path: one for each pod and status |
| `...[1m]` | their values during the last minute |
| `rate(...)` | how fast they grew, per second |
| `sum by (pod) (...)` | added up, so that one number per pod is left |

So each of the two pods served 3.2 requests a second, and the Gateway shared them out fairly. Together that is 6.4 a second, and it fits: the
600 requests took a minute and a half here. (Behind the `@` stands the time of the answer, in seconds since 1970.)

The second question is about speed. How long did the slowest requests take, if you leave out the worst 5 of 100? That is the
**95th percentile**, and the histogram knows it:

```bash run
kubectl exec -n monitoring deploy/prometheus -- promtool query instant http://localhost:9090 'histogram_quantile(0.95, sum by (le) (rate(busboard_request_seconds_bucket{path="/api/arrivals"}[1m])))'
```

```text
{} => 0.021479166666666667 @[1798072343.913]
```

The answer is in seconds: 95 of 100 requests were answered in under 21 milliseconds, on a computer that was busy with other things, too. It is
an estimate. The histogram only knows how many requests took between 10 and 25 ms, and Prometheus assumes that they are spread evenly in
there.

One thing to remember: Prometheus knows only what it saw at its last visit. When this course was written, 300 requests in under four
seconds gave a rate of 0 right after the burst, and of 6.7 a second twelve seconds later: Prometheus had come by in between. (Not 5, as 300
in a minute would be: `rate` counts from the first visit in that minute to the last one, and those are only 45 seconds apart.) The burst was
not lost, because a counter keeps everything until the next scrape. A gauge does not. If the arrivals grow old and fresh again between
two visits, nobody ever knows. Metrics show trends, and logs show each request. You need both.

**The same as a picture.** Numbers over time are easier to see than to read, and Prometheus has a page that draws them. It has no
login, so this chapter's files open no port to the outside for it. Open a door yourself, and only for as long as you look, with the
`port-forward` of chapter 10:

```bash run
timeout 15m kubectl port-forward -n monitoring service/prometheus 30090:9090 --address 0.0.0.0 > /dev/null & tunnel=$!; sleep 3; curl -s 127.0.0.1:30090/-/healthy
```

```text
Prometheus Server is Healthy.
```

(`--address 0.0.0.0` lets the door listen on every address of this machine. The Preview comes from outside, and a port-forward
listens only to programs on the same machine by default. `timeout 15m` closes the door after a quarter of an hour, should you forget it.
`kill $tunnel` in the same terminal closes it at once.)

Open the **Preview** tab and choose **Prometheus** in the list at its top. The page asks your first question for the last 15 minutes,
and draws the answer: two lines, one for each API pod. They run along the bottom, and where your 600 requests were, both climb a hill of
the same height, in steps, because Prometheus comes by only every 15 seconds. Above the graph stands the question. Change `[1m]` to `[5m]` and
press **Execute**: the hills are lower now (look at the scale on the left), and they stay up for five minutes after the last request, because
every point is an average over five minutes. Under **Table** stand the numbers of this moment, as in the terminal.

The screens on the wall of an operations room usually come from **Grafana**. It keeps no numbers of its own. It asks Prometheus the same
PromQL questions that you just asked, again every few seconds, and puts the graphs next to each other on a **dashboard** that the
whole team opens. It can ask a log store like Loki in the same place. On a cluster of your own, one Helm chart (chapter 22) brings
Prometheus, Alertmanager, and Grafana with ready dashboards for nodes and pods. (Loki has a chart of its own.)

```bash
helm install monitoring oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack --version 96.9.5 -n monitoring --create-namespace
kubectl get secret monitoring-grafana -n monitoring -o jsonpath="{.data.admin-password}" | base64 -d; echo
kubectl port-forward -n monitoring service/monitoring-grafana 3000:80
```

Then `http://localhost:3000` asks for the user `admin` and the password of the second line. (It is too much for this machine: leave
it for your own computer.)
:::

:::step{type=concept title="Alerts"}
An **alerting rule** is a question in PromQL that Prometheus asks itself again and again: once a minute by default, and every 15 seconds
here (`evaluation_interval` in `prometheus.yml`). The library sends its overdue letters every night, and wants to know when a night was
missed:

```yaml
      - alert: OverdueLettersLate
        expr: time() - max(library_letters_last_success_seconds) > 90000
        for: 15m
        labels:
          severity: page
        annotations:
          summary: "The last overdue letters went out {{ $value }} s ago. Did the nightly job run?"
```

`time()` is now, and the metric holds the time of the last success, so the difference is how long ago that was. A comparison such as
`> 90000` keeps the series for which it is true, and drops the others. If something is left, the condition holds.

The alert does not fire at once. `for` says how long the condition has to hold, so that a short blip wakes nobody:

:::trace{title="The life of an alert with `for: 15m`"}
| moment | the condition | the alert is |
|---|---|---|
| the letters go out every night | false | **inactive** |
| 25 hours without a letter | true for the first time | **pending**: the clock of `for` starts |
| 15 minutes later | true at every look since then | **firing**: somebody is told |
| the job runs again | false | inactive again |
:::

`labels` sort the alerts (`severity: page` means: wake somebody up). In `annotations` stands the text for a human, and
`{{ $value }}` in it becomes the number that was found.

One question is harder than it looks: "does anybody answer at all?" For every target Prometheus keeps a series `up`:

| Expression | Gives |
|---|---|
| `up{job="library-search"}` | one number per target: 1 if its last scrape worked, 0 if not |
| `sum(up{job="library-search"})` | how many of them work. With no target at all: nothing, not even a 0 |
| `absent(up{job="library-search"})` | 1 if there is no such series, and nothing if there is one |
| `a or b` | what `a` gives, and what `b` gives if `a` has none |

If all targets are gone, their `up` is gone, too, and a rule that only adds them up stays silent. That is the worst moment for silence.

Good alerts describe **what users feel** (old arrivals, no answer), and not causes (a pod restarted, CPU at 80%). And each one that
wakes a person should need a person. Prometheus only decides that an alert fires. A separate program, **Alertmanager**, takes
it from there. It puts alerts that belong together into one message, stays quiet during maintenance, and says who gets what:

```yaml
route:
  receiver: team-chat                      # everything goes to the chat
  group_by: [alertname]
  routes:
    - matchers: ['severity="page"']        # and these ring a phone
      receiver: on-call-phone
receivers:
  - name: team-chat
    slack_configs: [...]
  - name: on-call-phone
    pagerduty_configs: [...]
```

So the label `severity: page` in a rule is more than a word: it decides which way an alert takes. This chapter stops at firing.
:::

:::step{type=task task=alert_rules title="Your turn: two alerts, one proven" file="20-observability/prometheus/rules.yml" line="5-6"}
1. In `20-observability/prometheus/rules.yml`, write two rules. Both have the label `severity: page` and a `summary` that tells a
   tired person what is wrong:
   - `BusboardApiDown`: for one minute, no copy of the API has answered Prometheus. Either every target of the job `busboard-api` is
     down, or there is no such target at all;
   - `FeedStale`: for 30 seconds, the arrivals have been older than 30 seconds. Every API pod reports the age; take the largest. Put
     the age into the summary.
2. Load the new rules. Prometheus reads its files when it starts, and with a broken one it does not start at all. So let `promtool` check
   the file first, in a container of its own. Only if it is content, the ConfigMap is updated and Prometheus restarted:

```bash run
cd /workspace/20-observability && docker run --rm -i --entrypoint promtool prom/prometheus:v3.17.0 check rules < prometheus/rules.yml && kubectl create configmap prometheus-config -n monitoring --from-file=prometheus/ --dry-run=client -o yaml | kubectl apply -f - && kubectl rollout restart deployment/prometheus -n monitoring && kubectl rollout status deployment/prometheus -n monitoring --timeout=120s | tail -1
```

```text
Checking standard input
  SUCCESS: 2 rules found

configmap/prometheus-config configured
deployment.apps/prometheus restarted
deployment "prometheus" successfully rolled out
```

3. Stop the feed, and watch the alert. `watch-alert.sh` asks Prometheus every ten seconds for the age of the arrivals and for the state of
   the alert, and stops when it fires. The last command starts the feed again:

```bash run
kubectl scale deployment/feed -n busboard --replicas=0; bash /workspace/20-observability/watch-alert.sh; kubectl scale deployment/feed -n busboard --replicas=1
```

```text
deployment.apps/feed scaled
  10s  age    6.4  FeedStale inactive
  20s  age   13.6  FeedStale inactive
  30s  age   28.6  FeedStale inactive
  40s  age   36.4  FeedStale inactive
  51s  age   43.6  FeedStale pending
  61s  age   58.6  FeedStale pending
  71s  age   66.4  FeedStale pending
  81s  age   81.4  FeedStale firing
The board's arrivals are 73.6 s old: is the feed running?
deployment.apps/feed scaled
```

Read it line by line:

- **The age grows in jumps.** Prometheus visits each of the two pods every 15 seconds, at different moments, and `max` takes the larger
  number. Between two visits the last number stays. (If your first line says `null`, Prometheus has only just started, and has not visited
  the pods yet.)
- **At 40 seconds the age is over 30, and the alert is still inactive.** Prometheus looks at the rule every 15 seconds, too, and has not
  looked again yet.
- **At 51 seconds it is pending.** Now the 30 seconds of `for` run.
- **At 81 seconds it fires**, and below it stands your summary, as a person would get it. Its number is the age at Prometheus' last look at
  the rule, so it can be a little behind the line above.

So a passenger would have looked at old arrivals for 80 seconds before anybody knew. With a shorter `for` and more frequent scrapes it is
faster, and it also wakes people up for small blips. That choice is part of writing an alert. (The last line starts the feed again.)

One gap is left, for you to think about. When Redis has no arrivals at all, or does not answer, the API reports an age of -1, and -1
is not over 30. A rule for that case would need a second condition.

The usual slips:

- **`could not parse expression`**: the YAML is fine, and the PromQL is not. The two numbers at the start of the line are the line and the place
  in your file.
- **`did not find expected key`**, or `expected '-' indicator`: here it is the YAML, close to the line that it names. Compare the indent with
  the library's rule, and put a summary that contains `{{` in quotes.
- **`SUCCESS: 0 rules found`**: below `rules:` stand only the two TODOs.
- **The age stays under 5 seconds**, and the alert inactive: is the feed really stopped? `kubectl get pods -n busboard`.

Press **Check**. It tries your two rules with made-up numbers first. Then it stops the feed itself, waits until `FeedStale` wakes up, and starts the
feed again. That takes about a minute, and up to four if the alert stays asleep.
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
Why does Busboard's API count requests by a fixed list of paths, and everything else as "other"?
:::
- [ ] Prometheus reads only paths that it knows from its configuration
- [x] Each new label value is one more series, and strangers could make many
- [ ] A long page of metrics would slow each request of a passenger down
:::explain
That is a cardinality explosion. Labels should have a small, known set of values: paths from a fixed list, status codes, names
of pods.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The rule `sum(up{job="busboard-api"}) == 0` is the whole alert. Someone deletes the API's Deployment. What does it do?
:::
- [ ] It fires after its `for`, because the sum of no targets is 0
- [ ] It fires at once, because the job `busboard-api` is unknown now
- [x] It stays silent: with no targets, there is no sum to compare
:::explain
Without targets there are no series `up`, and `sum` of nothing is nothing. The second half of the rule, with `absent`, is for this
case.
:::
:::

:::step{type=recap}
You can now:

- read logs across all of a Deployment's pods with `-l` and `--prefix`, filter JSON logs with `jq`, and remember the
  10-lines-per-pod default;
- say what a counter, a histogram and a gauge are for, read a `/metrics` page, and keep the values of a label few;
- run Prometheus in its own namespace, with discovery by pod annotations and a NetworkPolicy that admits it;
- ask Prometheus for request rates and percentiles, read a PromQL query from the inside out, see it drawn, and say what
  Grafana and Loki add;
- write alerting rules on symptoms, also for "nobody answers", check them with `promtool`, and watch one go pending, then
  firing.

Next, chapter 21: Kustomize. Busboard's manifests are scattered over twenty chapter folders; you gather them into one
base with an overlay per environment, and a configuration change that rolls out by itself.
:::

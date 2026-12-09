:::step{type=story title="Ready too soon, alive too long"}
This course has met the same small lie three times. In chapter 0 the API pod was "Ready" one second before uvicorn
listened, and a request was refused. In chapter 7 Postgres was "Ready" while it was still creating its files. In
chapter 8 a request right after a rollout got no answer at all. Each time Kubernetes reported ready because a process
had started, which is all it knew: nobody had told it how to ask the program itself.

The opposite problem is worse. A program can be running and useless (stuck in a loop, deadlocked, out of
connections), and Kubernetes will happily send it traffic for ever, because its process is alive.

The answer to both is **probes**: small checks the kubelet runs against each container, again and again, to ask three
different questions. Asking the wrong question is one of the most common ways teams turn a small outage into a big one,
and you will do exactly that first, on purpose.

:::mission
Learn the three probes and what each does on failure, watch a liveness probe that checks the database restart healthy
API pods in a loop during a database outage, then give the API the right probes and survive the same outage without a
single restart.
:::
:::

:::step{type=concept title="Three questions"}
| Probe | Asks | On failure, the kubelet... | Busboard's API |
|---|---|---|---|
| **startup** | has the program finished starting? | keeps asking; the other two probes wait until it passes; after `failureThreshold` failures, restarts the container | `/health`: is uvicorn up at all? |
| **readiness** | can this copy serve requests **right now**? | removes the pod from its Services' endpoints (no traffic), **does not restart** it; adds it back when the probe passes again | `/health/ready`: are Postgres and Redis reachable? |
| **liveness** | is this program **broken beyond repair** without a restart? | **restarts** the container | `/health`: does the process answer at all? |

Railways once checked trains the same way. A wheel tapper walked the length of a train and struck each wheel with a long hammer: a sound wheel rang clear, a cracked one sounded dull. A small question, asked again and again, that tells healthy from broken without taking anything apart. That is a probe.

:::photo{src="/lesson-images/kubernetes/wheel-tapper.webp" alt="A railway worker in blue overalls walking beside a long passenger train at a station, checking along the wheels" credit="Monkeypuzzle" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AWheel_tapper.jpg"}
A wheel tapper at work beside a train in Bulgaria.
:::

A probe can make an HTTP request (`httpGet`, a status from 200 to 399 passes), open a TCP connection (`tcpSocket`),
run a command in the container (`exec`, exit code 0 passes), or call the standard gRPC health check (`grpc`). Its
timing fields:

| Field | Default | Means |
|---|---|---|
| `periodSeconds` | 10 | how often to ask |
| `timeoutSeconds` | 1 | an answer slower than this counts as a failure |
| `failureThreshold` | 3 | how many failures in a row before acting |
| `successThreshold` | 1 | successes in a row to count as passing again (readiness only) |
| `initialDelaySeconds` | 0 | wait before the first question (a startup probe is the better tool) |

So a liveness probe acts after about `periodSeconds x failureThreshold` seconds of failures, and a startup probe
allows up to `periodSeconds x failureThreshold` seconds for the program to start.

The rule that matters most: **liveness asks only about the process itself**. A restart fixes a stuck process; it
cannot fix a database that is down, a full disk or a slow network. If liveness depends on anything outside the
container, an outage of that thing makes Kubernetes restart every healthy copy at once, again and again: a **cascading
failure**, which the Kubernetes documentation itself warns about.

One more thing the API image carries: the Docker course gave it a `HEALTHCHECK`. Kubernetes ignores image
healthchecks, and on this cluster they are even switched off when the container is made:

```bash run
docker inspect -f "{{json .Config.Healthcheck.Test}}" $(docker ps -q --filter name=k8s_api_api | head -1)
```

```text
["NONE"]
```

Probes replace it.
:::

:::step{type=predict title="Guess first" file="09-probes/k8s/api.yaml" line="34-41"}
:::question
`09-probes/k8s/api.yaml` has a liveness probe on `/health/ready`, which answers 503 when Postgres is down. You stop
Postgres for 90 seconds. What happens to the two API pods?
:::
- [ ] Nothing: they keep running and report not ready
- [x] Each is restarted every 15 seconds or so, and soon waits in CrashLoopBackOff, though nothing is wrong with them
- [ ] They are deleted and replaced by new pods
:::explain
Three failures 5 seconds apart, and the kubelet restarts the container. The restarted API also cannot reach Postgres,
so it fails again. Restarting cannot fix Postgres.
:::
:::

:::step{type=try title="The cascade, on purpose"}
Apply the starter's Deployment, with its liveness probe copied from a blog post, then stop Postgres (scale its
StatefulSet to zero) and watch for 90 seconds:

```bash run
cd /workspace/09-probes && kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard >/dev/null && kubectl scale statefulset/db -n busboard --replicas=0 && for t in 30 60 90; do sleep 30; echo "--- after ${t}s"; kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers; done
```

```text
deployment.apps/api configured
statefulset.apps/db scaled
--- after 30s
api-65c9d4dbd4-5kkpb   1/1   Running   2 (2s ago)   32s
api-65c9d4dbd4-rzvr4   1/1   Running   2 (1s ago)   31s
--- after 60s
api-65c9d4dbd4-5kkpb   0/1   CrashLoopBackOff   3 (2s ago)   62s
api-65c9d4dbd4-rzvr4   0/1   CrashLoopBackOff   3 (1s ago)   61s
--- after 90s
api-65c9d4dbd4-5kkpb   1/1   Running   4 (32s ago)   92s
api-65c9d4dbd4-rzvr4   1/1   Running   4 (31s ago)   91s
```

Four restarts each in 90 seconds, and a spell of CrashLoopBackOff in the middle, for API pods with nothing wrong. The
events say why:

```bash run
kubectl get events -n busboard --field-selector reason=Unhealthy -o custom-columns=MESSAGE:.message --sort-by=.lastTimestamp | tail -1; kubectl get events -n busboard --field-selector reason=Killing -o custom-columns=MESSAGE:.message --sort-by=.lastTimestamp | tail -1
```

```text
Liveness probe failed: HTTP probe failed with statuscode: 503
Container api failed liveness probe, will be restarted
```

On a real system the damage is worse than the numbers: every restart drops the requests in flight, empties caches,
and when the database comes back, all the restarted copies connect at the same moment. Start Postgres again before
going on:

```bash run
kubectl scale statefulset/db -n busboard --replicas=1 && kubectl rollout status statefulset/db -n busboard
```
:::

:::step{type=task task=api_probes title="Your turn: started, ready, alive" file="09-probes/k8s/api.yaml" line="34-41"}
1. In `09-probes/k8s/api.yaml`, replace the TODO and the copied `livenessProbe` with three probes, each an `httpGet`
   on port 8080:
   - `startupProbe` on `/health`, `periodSeconds: 2`, `failureThreshold: 30` (up to a minute to start);
   - `readinessProbe` on `/health/ready`, `periodSeconds: 5`, `timeoutSeconds: 4`, `failureThreshold: 2` (the check
     itself waits up to 3 seconds for Postgres, so 1 second would be too short);
   - `livenessProbe` on `/health`, `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3` (restart only after
     30 seconds of no answer at all).
2. Apply and wait:

```bash run
cd /workspace/09-probes && kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard && kubectl get pods -n busboard -l app.kubernetes.io/component=api
```

```text
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
NAME                   READY   STATUS        RESTARTS      AGE
api-65c9d4dbd4-rzvr4   1/1     Terminating   4 (45s ago)   105s
api-75c87d8fd4-bgqjr   1/1     Running       0             3s
api-75c87d8fd4-qrqsl   1/1     Running       0             6s
```

(Shortened: the rollout printed each waiting line several times.) The rollout now waits for each new pod to be
**ready** (`/health/ready` passing) before removing an old one, which is the end of chapter 8's lost request.

The usual slips:

- **Pods stuck `0/1 Running`**: the readiness probe fails. `kubectl describe pod` shows `Readiness probe failed:` with
  the status or error; a wrong path or port is the usual cause.
- **`Startup probe failed` and restarts**: the startup probe's path or port is wrong, so the program never "starts".
- **`unknown field "spec.template.spec.containers[0].readinessprobe"`**: probe names are case-sensitive:
  `readinessProbe`.

Press **Check**.
:::

:::step{type=try title="The same outage, with the right probes"}
Stop Postgres again, look after 25 seconds, and ask the board:

```bash run
kubectl scale statefulset/db -n busboard --replicas=0; sleep 25; kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers; kubectl get endpointslices -n busboard -l kubernetes.io/service-name=api -o jsonpath="{range .items[*].endpoints[*]}{.addresses[0]} ready={.conditions.ready}{'\n'}{end}"
```

```text
statefulset.apps/db scaled
api-75c87d8fd4-bgqjr   0/1   Running   0     40s
api-75c87d8fd4-qrqsl   0/1   Running   0     43s
10.252.0.83 ready=false
10.252.0.84 ready=false
```

Both pods **`0/1 Running`, zero restarts**: alive, not ready, and out of the Service (their endpoints say
`ready=false`). Now start Postgres and time the recovery:

```bash run
s=$(date +%s); kubectl scale statefulset/db -n busboard --replicas=1; until [ "$(kubectl get deploy api -n busboard -o jsonpath={.status.readyReplicas})" = 2 ]; do sleep 1; done; echo "api ready again $(( $(date +%s) - s )) s after db was scaled back"; kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers
```

```text
statefulset.apps/db scaled
api ready again 9 s after db was scaled back
api-75c87d8fd4-bgqjr   1/1   Running   0     2m9s
api-75c87d8fd4-qrqsl   1/1   Running   0     2m12s
```

Nine seconds, no restarts, nothing to do by hand. That is the drill Check runs.

But look at what a passenger saw during the outage. While both API pods were out of the Service, the board's request
through nginx waited a full minute, and nginx gave up:

```text
<center><h1>504 Gateway Time-out</h1></center>
```

nginx's own log: `upstream timed out (110: Operation timed out) while connecting to upstream ... upstream:
"http://10.253.254.127:80/api/arrivals"`. With no ready endpoint behind a Service, kube-proxy rejects new connections;
how a client experiences that varies. When this page was written, `redis-cli` reported `Connection refused` at once,
while busybox `wget` and nginx waited for their own timeouts (8 and 60 seconds). Either way: nobody was served.

And here is the uncomfortable part. Most of the board did not need Postgres at all: arrivals come from Redis. The
readiness probe asked "are **all** my dependencies up?", so a database outage took the **whole board** down, arrivals
included. Readiness that depends on a shared dependency has the same shape as the liveness mistake, milder: every
copy fails together. The better question for readiness is narrower, "can I serve **my main traffic**?", and a
feature that needs the database should fail on its own (`/api/stops` with an error) while the rest keeps working.
That needs a change in the API's code; chapter 12 ships it, as API 1.2.0, in a rolling update.
:::

:::step{type=task task=outage_drill title="Your turn: survive the outage" file="09-probes/k8s/api.yaml" line="34-41"}
With the probes in place, press **Check**. It runs the drill itself:

1. counts the API pods' restarts;
2. scales `db` to zero, waits until the API goes NotReady (up to 40 seconds), then waits 15 seconds more;
3. scales `db` back to one, always, even if something fails;
4. waits up to 90 seconds for both API pods to be ready again;
5. counts the restarts again: they must not have changed.

It takes about a minute. If it reports restarts, your liveness probe still depends on the database.

Press **Check**.
:::

:::step{type=history title="Probes, from liveness to startup"}
Liveness and readiness probes were in Kubernetes 1.0. For years they were the only two, and slow starters were a
problem: a Java service that took 90 seconds to start needed a liveness probe with a 90-second `initialDelaySeconds`,
which also meant a deadlocked process went unnoticed for 90 seconds after every restart. The **startup probe**,
stable in Kubernetes **1.20** (December 2020), separated the two: be patient once, at start, then strict.

Probes over **gRPC** became stable in 1.27 (2023), so gRPC services no longer needed a small extra HTTP server or a
helper program just to be probed.

The warning about cascading failures is old wisdom from large systems: Google's site reliability engineering book
(2016) devotes a chapter to cascading failures, and the Kubernetes documentation on probes says plainly that
liveness probes "should be used with caution" and must not depend on external services. It is still one of the most
common causes of outages in clusters, because the wrong probe works perfectly every day until the database blinks.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the kubelet do when a pod's **readiness** probe fails?
:::
- [ ] Restarts the container
- [x] Takes the pod out of its Services' endpoints, without restarting it, and puts it back when the probe passes
- [ ] Deletes the pod so the ReplicaSet makes a new one
:::explain
Readiness controls traffic, liveness controls restarts. A not-ready pod keeps running, receives nothing through
Services, and returns by itself when it passes again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must a liveness probe never check the database?
:::
- [ ] Database checks are too slow for probes
- [x] When the database is down, every copy fails at once and is restarted in a loop; restarting cannot fix the database, and the restarts make the outage worse
- [ ] The kubelet cannot reach the database
:::explain
Liveness answers "would a restart help?". For a missing dependency, it never does.
:::
:::

:::step{type=recap}
You can now:

- tell the three probes apart by what the kubelet does on failure: startup (wait, then restart), readiness (no
  traffic), liveness (restart);
- write `httpGet` probes with `periodSeconds`, `timeoutSeconds` and `failureThreshold`, and work out how long each
  allows;
- explain why Kubernetes ignores an image's `HEALTHCHECK`;
- recognise a cascading failure caused by a liveness probe on a dependency, and fix it;
- run an outage drill and read its result: NotReady with zero restarts, recovery by itself;
- see the limit of readiness on a shared dependency (the whole board went dark), which chapter 12 fixes in code.

Next, chapter 10: debugging. A copy of Busboard arrives broken in six different ways, and you find each fault with
`describe`, events, logs, `exec`, ephemeral containers and port-forward.
:::

:::step{type=story title="Ready too soon, alive too long"}
This course has met the same small lie three times. In chapter 0 the API pod was "Ready" one second before uvicorn
listened, and a request was refused. In chapter 7 Postgres was "Ready" while it was still creating its files. In
chapter 8 the new nginx was "Ready" the moment its process started, whether it answered or not. Each time Kubernetes
reported ready because a process had started, which is all it knew: nobody had told it how to ask the program itself.

The opposite problem is worse. A program can be running and useless (stuck in a loop, deadlocked, out of
connections), and Kubernetes will happily send it traffic for ever, because its process is alive.

The answer to both is **probes**: small checks the kubelet runs against each container, again and again, to ask three
different questions. Asking the wrong question is one of the most common ways teams turn a small outage into a big one,
and you will do exactly that first, on purpose.

:::tip
**This chapter starts** with the whole of Busboard in the namespace `busboard`: web, API, feed, Redis and Postgres, as chapter 8
left them. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of
chapter 8 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 9`. Your files in `/workspace` stay.
:::

:::mission
Learn the three probes and what each does on failure, watch a liveness probe that checks the database restart healthy
API pods in a loop during a database outage, then give the API the right probes and survive the same outage without a
single restart. Postgres and nginx get the one probe that each of them needs.
:::
:::

:::step{type=concept title="Three questions"}
| Probe | Asks | On failure, the kubelet... | Busboard's API |
|---|---|---|---|
| **startup** | has the program finished starting? | keeps asking; the other two probes wait until it passes; after `failureThreshold` failures, restarts the container | `/health`: is uvicorn up at all? |
| **readiness** | can this copy serve requests **right now**? | removes the pod from its Services' endpoints (no traffic), **does not restart** it; adds it back when the probe passes again | `/health/ready`: are Postgres and Redis reachable? |
| **liveness** | is this program **broken beyond repair** without a restart? | **restarts** the container | `/health`: does the process answer at all? |

Railways once checked trains the same way. A wheel tapper walked the length of a train and struck each wheel with a long
hammer: a sound wheel rang clear, a cracked one sounded dull. A small question, asked again and again, that tells healthy
from broken without taking anything apart. That is a probe.

:::photo{src="/lesson-images/kubernetes/wheel-tapper.webp" alt="A railway worker in blue overalls walking beside a long passenger train at a station, checking along the wheels" credit="Monkeypuzzle" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AWheel_tapper.jpg"}
A wheel tapper at work beside a train in Bulgaria.
:::

A probe has four ways to ask. The API answers over HTTP, so its probes make a request (`httpGet`; a status from 200 to 399
passes). A later step of this chapter shows the other three, for programs that do not speak HTTP. The timing fields are the
same for all of them:

| Field | Default | Means |
|---|---|---|
| `periodSeconds` | 10 | how often to ask |
| `timeoutSeconds` | 1 | an answer slower than this counts as a failure |
| `failureThreshold` | 3 | how many failures in a row before acting |
| `successThreshold` | 1 | successes in a row to count as passing again (readiness only) |
| `initialDelaySeconds` | 0 | wait before the first question (a startup probe is the better tool) |

So a liveness probe acts after about `periodSeconds x failureThreshold` seconds of failures, and a startup probe
allows up to `periodSeconds x failureThreshold` seconds for the program to start.

Here are all three on the public library's search service. It listens on port 9200, answers `/ping` as long as its process
runs, and `/ready` when its index is loaded, which can take two minutes:

```yaml
      containers:
        - name: search
          image: library-search:4.0
          startupProbe:                 # has it started? every 5 s, for up to 24 x 5 s = 2 minutes
            httpGet:
              path: /ping
              port: 9200
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:               # can it serve now? out of the Service after 3 x 10 s
            httpGet:
              path: /ready
              port: 9200
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
          livenessProbe:                # is the process itself alive? a restart after 3 x 20 s without an answer
            httpGet:
              path: /ping
              port: 9200
            periodSeconds: 20
            failureThreshold: 3
```

The rule that matters most: **liveness asks only about the process itself**. A restart fixes a stuck process; it
cannot fix a database that is down, a full disk or a slow network. If liveness depends on anything outside the
container, an outage of that thing makes Kubernetes restart every healthy copy at once, again and again: a **cascading
failure**, which the Kubernetes documentation warns about.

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

:::step{type=predict title="Guess first" file="09-probes/k8s/api.yaml" line="36-41"}
:::question
`09-probes/k8s/api.yaml` has a liveness probe on `/health/ready`, which answers 503 when Postgres is down. You stop
Postgres for 90 seconds. What happens to the two API pods?
:::
- [ ] They keep running, and only report that they are not ready
- [x] They are restarted again and again, though nothing is wrong with them
- [ ] They are deleted, and new pods wait until Postgres is back
:::explain
Three failures 5 seconds apart, and the kubelet restarts the container. The restarted API also cannot reach Postgres,
so it fails again. Restarting cannot fix Postgres.
:::
:::

:::step{type=try title="The cascade, on purpose"}
Apply the starter's Deployment, with its liveness probe copied from a blog post, then stop Postgres (scale its
StatefulSet to zero) and look at the API's pods every 25 seconds:

```bash run
cd /workspace/09-probes && kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard --timeout=90s && kubectl scale statefulset/db -n busboard --replicas=0
for t in 25 50 75 100; do sleep 25; echo "--- after ${t} s"; kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers; done
```

```text
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
statefulset.apps/db scaled
--- after 25 s
api-5cb47c86d5-frp42   1/1   Running   1 (11s ago)   32s
api-5cb47c86d5-ldjt6   1/1   Running   1 (13s ago)   29s
--- after 50 s
api-5cb47c86d5-frp42   1/1   Running   3 (3s ago)   57s
api-5cb47c86d5-ldjt6   1/1   Running   3 (8s ago)   54s
--- after 75 s
api-5cb47c86d5-frp42   0/1   CrashLoopBackOff   3 (16s ago)   82s
api-5cb47c86d5-ldjt6   0/1   CrashLoopBackOff   3 (18s ago)   79s
--- after 100 s
api-5cb47c86d5-frp42   1/1   Running   4 (41s ago)   107s
api-5cb47c86d5-ldjt6   1/1   Running   5 (3s ago)    104s
```

Four and five restarts in 100 seconds, and a spell of `CrashLoopBackOff` in between, for API pods with nothing wrong. The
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
kubectl scale statefulset/db -n busboard --replicas=1 && kubectl rollout status statefulset/db -n busboard --timeout=120s
```
:::

:::step{type=task task=api_probes title="Your turn: started, ready, alive" file="09-probes/k8s/api.yaml" line="34-41"}
1. In `09-probes/k8s/api.yaml`, replace the TODO and the copied `livenessProbe` with three probes. All of them ask over
   HTTP on port 8080. What each has to do:

   | Probe | Asks | How often, and how patient |
   |---|---|---|
   | startup | has uvicorn started? | every 2 seconds, for up to one minute |
   | readiness | can this copy serve right now, with Postgres and Redis? | every 5 seconds; out of the Service after 2 failures in a row. The route itself waits up to 3 seconds for Postgres, so give it 4 seconds to answer |
   | liveness | does the process answer at all? | every 10 seconds, with 2 seconds to answer; a restart only after about 30 seconds without any answer |

   Which of the API's two paths, `/health` or `/health/ready`, belongs to which question? The table in the first step says
   what each of them tests. The number of tries follows from the times.
2. Apply and wait:

```bash run
cd /workspace/09-probes && kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard && kubectl get pods -n busboard -l app.kubernetes.io/component=api
```

```text
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
NAME                   READY   STATUS        RESTARTS      AGE
api-5cb47c86d5-frp42   1/1     Terminating   5 (18s ago)   2m4s
api-699bdc4dfc-ppnqz   1/1     Running       0             10s
api-699bdc4dfc-sjg99   1/1     Running       0             5s
```

The rollout now waits until each new pod is **ready** (`/health/ready` passes) before it removes an old one, so nobody is
sent to an API that is still starting. That is one half of the gap behind chapter 8's lost request. The other half is the old
pod: a request can still be on its way there when it stops. No probe helps against that. Chapter 12 measures that half, and
closes it.

The usual slips:

- **Pods stuck `0/1 Running`**: the readiness probe fails. `kubectl describe pod` shows `Readiness probe failed:` with
  the status or error; a wrong path or port is the usual cause.
- **`Startup probe failed` and restarts**: the startup probe's path or port is wrong, so the program never "starts".
- **`unknown field "spec.template.spec.containers[0].readinessprobe"`**: probe names are case-sensitive:
  `readinessProbe`.

Press **Check**.
:::

:::step{type=try title="The same outage, with the right probes"}
Stop Postgres again, and look at the API's pods and at the addresses behind its Service after 25 seconds:

```bash run
kubectl scale statefulset/db -n busboard --replicas=0; sleep 25
kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers
kubectl get endpointslices -n busboard -l kubernetes.io/service-name=api -o jsonpath="{range .items[*].endpoints[*]}{.addresses[0]} ready={.conditions.ready}{'\n'}{end}"
```

```text
statefulset.apps/db scaled
api-699bdc4dfc-ppnqz   0/1   Running   0     75s
api-699bdc4dfc-sjg99   0/1   Running   0     70s
10.252.0.220 ready=false
10.252.0.221 ready=false
```

Both pods **`0/1 Running`, zero restarts**: alive, not ready, and out of the Service (their endpoints say
`ready=false`). Postgres is still down. Ask the board now, as a passenger's phone would, and read what nginx wrote down:

```bash run
curl -s -w "-> %{http_code} after %{time_total} s\n" 127.0.0.1:30080/api/arrivals | grep -e "<title>" -e "->"
kubectl logs -n busboard deploy/web --tail=20 | grep -o "connect() failed.*upstream," | tail -1
```

```text
<head><title>502 Bad Gateway</title></head>
-> 502 after 3.053105 s
connect() failed (113: Host is unreachable) while connecting to upstream,
```

Nobody was served. nginx tried the Service, found no pod behind it, and gave up after three seconds with **502 Bad
Gateway**, which means "the server behind me does not answer". (The three seconds, and `Host is unreachable`, are this
cluster's way of saying that a Service is empty; chapter 4 has the table.)

Now start Postgres and time the recovery. (The loop is silent until both copies are ready. If that takes more than two minutes, stop it
with **Ctrl+C** and look at the pods: do they have the three new probes?)

```bash run
start=$(date +%s); kubectl scale statefulset/db -n busboard --replicas=1
until [ "$(kubectl get deploy api -n busboard -o jsonpath={.status.readyReplicas})" = 2 ]; do sleep 1; done
echo "the api is ready again $(( $(date +%s) - start )) s after db was scaled back"
kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers
```

```text
statefulset.apps/db scaled
the api is ready again 12 s after db was scaled back
api-699bdc4dfc-ppnqz   1/1   Running   0     90s
api-699bdc4dfc-sjg99   1/1   Running   0     85s
```

A few seconds, no restarts, nothing to do by hand. Check runs the same drill at the end of the next task.

But one thing should bother you. Most of the board did not need Postgres at all: arrivals come from Redis. The readiness
probe asked "are **all** my dependencies up?", so a database outage took the **whole board** down, arrivals included. Readiness that depends on a shared dependency has the same shape as the liveness mistake, milder: every
copy fails together. The better question for readiness is narrower, "can I serve **my main traffic**?", and a
feature that needs the database should fail on its own (`/api/stops` with an error) while the rest keeps working.
That needs a change in the API's code; chapter 12 ships it, as API 1.2.0, in a rolling update.
:::

:::step{type=concept title="Four ways to ask, and who needs which probe"}
Postgres does not speak HTTP, and many programs do not. Each of the other three ways fits a different kind of program. The
library has one of each. (Every probe here stands in a container of its own, at the depth of `image`.)

```yaml
          readinessProbe:               # the message queue: a command inside its container asks it
            exec:
              command: ["rabbitmq-diagnostics", "-q", "check_port_connectivity"]
            periodSeconds: 10
            timeoutSeconds: 8

          readinessProbe:               # the mail relay: can a connection be opened?
            tcpSocket:
              port: 25
            periodSeconds: 10

          livenessProbe:                # the search suggestions, a gRPC service
            grpc:
              port: 50051
            periodSeconds: 10
```

| Way | It passes when... | Choose it for |
|---|---|---|
| `httpGet` | the answer has a status from 200 to 399 | everything that speaks HTTP |
| `exec` | the command ends with exit code 0 | a program that brings a small tool for asking it: `pg_isready` for Postgres, `rabbitmq-diagnostics` for RabbitMQ |
| `grpc` | the program's standard gRPC health check says that it serves | gRPC services that have this check built in |
| `tcpSocket` | the port accepts a connection | the rest. It is the weakest question: an open port says little about the program behind it |

An `exec` command is a list of words, the program first and then its arguments, one by one. No shell reads it, so `&&` and `$NAME`
mean nothing in there.

**Not every container needs all three probes.** A probe answers a question, so first see whether the question comes up:

| Ask yourself | Yes | No |
|---|---|---|
| Does anybody send it requests? | a readiness probe | none: there is nobody to keep away |
| Can it hang while its process stays alive, so that only a restart helps? | a liveness probe, on the process alone | none: a program that *ends* when it breaks is started again by the kubelet anyway |
| Does it need long to start, and has it a liveness probe? | a startup probe, so that liveness waits | none |

For Busboard that means:

| Program | Probes | Why |
|---|---|---|
| API | all three | you have just written them |
| Postgres | readiness | it takes its time to start, and the API and the migrations wait for it. **No liveness probe**: a busy database that answers late is not broken, and a restart would cut off everybody who waits |
| nginx | readiness | passengers are sent to it. It replaces a worker process that crashes by itself |
| feed | none | nobody calls it. When its program ends, the kubelet starts it again |
| Redis | none here | it answers a moment after it starts, and the API's readiness probe asks it all day |

(A feed that runs and sends nothing new would pass every one of these probes. It takes another kind of question to notice that:
"how old is the newest arrival?" Chapter 20 asks it, with an alert.)
:::

:::step{type=task task=outage_drill title="Your turn: survive the outage" file="09-probes/k8s/db.yaml" line="51"}
Two programs still count as ready the moment their process runs. Give each of them its one probe, and then let Check stop
Postgres.

1. In `09-probes/k8s/db.yaml`, replace the TODO with a **readiness** probe that runs Postgres' own tool, `pg_isready`, in the
   container. It has to ask over the network, at the container's own address (`-h 127.0.0.1`, two words of the command). Ask
   every 5 seconds, with 3 seconds to answer. No liveness probe for Postgres.
2. In `09-probes/k8s/web.yaml`, replace the TODO with a **readiness** probe for nginx: chapter 8's `/healthz` on port 8080, every 5
   seconds.
3. Apply both files, and read what the cluster made of them:

```bash run
cd /workspace/09-probes && kubectl apply -f k8s/db.yaml -f k8s/web.yaml && kubectl rollout status statefulset/db -n busboard --timeout=120s && kubectl rollout status deployment/web -n busboard --timeout=60s
for w in statefulset/db deployment/web; do echo "$w"; kubectl describe $w -n busboard | grep -E "Readiness|Liveness"; done
```

```text
service/db unchanged
statefulset.apps/db configured
deployment.apps/web configured
service/web unchanged
service/web-preview unchanged
Waiting for partitioned roll out to finish: 0 out of 1 new pods have been updated...
Waiting for 1 pods to be ready...
Waiting for 1 pods to be ready...
Waiting for 1 pods to be ready...
partitioned roll out complete: 1 new pods have been updated...
deployment "web" successfully rolled out
statefulset/db
    Readiness:  exec [pg_isready -h 127.0.0.1] delay=0s timeout=3s period=5s successThreshold=1 failureThreshold=3
deployment/web
    Readiness:    http-get http://:8080/healthz delay=0s timeout=1s period=5s successThreshold=1 failureThreshold=3
```

   Every number you wrote is in there, and the defaults for those you left out: one good answer makes a pod ready
   (`successThreshold=1`), and three bad ones in a row make it NotReady (`failureThreshold=3`).

4. Press **Check**. It reads your two probes in the cluster, and then runs the drill:

   - it counts how often the API's pods were restarted;
   - it scales `db` to zero, waits until the API goes NotReady (up to 40 seconds), then waits 15 seconds more;
   - it scales `db` back to one, always, even if something fails;
   - it waits up to 90 seconds for both API pods to be ready again;
   - it counts the restarts again: they must not have changed.

   That takes about a minute.

Why `-h 127.0.0.1`? On its very first start, Postgres' image runs a temporary server to create the database. It cannot be
reached over the network, only through a file inside the container (a Unix socket), and `pg_isready` without an address asks there: it
would say "ready" while nobody else can connect.

The usual slips:

- **`db-0` stays `0/1 Running`**: the end of `kubectl describe pod db-0 -n busboard` says what became of the command. With
  `pg_isready -h db` it is `command timed out`: the name `db` leads only to pods that are ready, so this pod would wait for itself.
  `127.0.0.1` means "this container".
- **The probe is corrected and applied, and `db-0` is still the old one, `0/1`**: a StatefulSet waits until a pod is ready before it
  replaces it, and this one never will be. Delete it: `kubectl delete pod db-0 -n busboard`. The new pod has the new probe.
- **`unknown field ... readinessProbe.command`**: `command` stands below `exec`.
- **Check reports restarts of the API**: its liveness probe still asks for the database. Look at the first task again.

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
(2016) devotes a chapter to them. The Kubernetes documentation says that liveness probes "should be used with caution",
and that they must "truly indicate unrecoverable application failure, for example a deadlock"; what a program needs from
other services belongs in the readiness probe. The mistake is easy to miss, because the wrong probe works perfectly every
day, until the database blinks.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the kubelet do when a pod's **readiness** probe fails?
:::
- [ ] It restarts the container, and sends traffic to it again after the start
- [ ] It deletes the pod, so that the ReplicaSet makes a new one in its place
- [x] It takes the pod out of its Services until the probe passes again
:::explain
Readiness controls traffic, liveness controls restarts. A pod that is not ready keeps running, receives nothing through
Services, and returns by itself when it passes again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must a liveness probe never check the database?
:::
- [x] When it is down, every copy is restarted, and no restart repairs it
- [ ] A question to a database takes longer than a probe is allowed to wait
- [ ] The kubelet asks from the node, and from there it cannot reach the database
:::explain
Liveness answers one question: "would a restart help?". For a missing dependency it never does, and the restarts make the
outage worse. (The kubelet only asks the program; the program asks the database. And `timeoutSeconds` can be raised.)
:::
:::

:::step{type=recap}
You can now:

- tell the three probes apart by what the kubelet does on failure: startup (wait, then restart), readiness (no
  traffic), liveness (restart);
- write `httpGet` probes with `periodSeconds`, `timeoutSeconds` and `failureThreshold`, and work out how long each
  allows;
- choose between `httpGet`, `exec`, `tcpSocket` and `grpc`, and say which probes a program needs, and which it does not;
- explain why Kubernetes ignores an image's `HEALTHCHECK`;
- recognise a cascading failure caused by a liveness probe on a dependency, and fix it;
- run an outage drill and read its result: NotReady with zero restarts, recovery by itself;
- see the limit of readiness on a shared dependency (the whole board went dark), which chapter 12 fixes in code.

Next, chapter 10: debugging. A copy of Busboard arrives broken in four different ways, and you find each fault with
`describe`, events, logs, `exec`, ephemeral containers and port-forward.
:::

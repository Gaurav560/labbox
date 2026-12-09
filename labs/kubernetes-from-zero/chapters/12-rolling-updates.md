:::step{type=story title="A release at nine in the morning"}
Chapter 9 ended with a known flaw: when Postgres is down, every API copy reports "not ready", and the whole board goes
dark, though arrivals never need the database. The fix is a few lines of code, and it ships as **Busboard API 1.2.0**.

Shipping it is the interesting part. The board is used at every stop all day; there is no quiet hour for
maintenance. The release must replace both running copies **without one passenger seeing an error**. And if a
release is bad (it happens to every team), the bad version must never take the board down, and must be undone in one
command. Deployments were built for exactly this, and this chapter measures how well they do it.

:::mission
Build API 1.2.0, tune the Deployment's rolling update until a restart under constant traffic loses no request, then
push a bad hotfix on purpose, watch Kubernetes stop it by itself, and roll it back.
:::
:::

:::step{type=concept title="What 1.2.0 changes"}
`12-rolling-updates/api-1.2.0` is the API's source with one change, in `app/main.py`:

| | 1.1.0 | 1.2.0 |
|---|---|---|
| `/health/ready` is 200 when | Postgres **and** Redis answer | Redis answers (the board's arrivals need nothing else) |
| `/api/stops` when Postgres is down | an error from deep in the code (500) | a clear 503: "stops are unavailable: the database does not answer" |

Readiness now asks "can this copy serve its main traffic?", which chapter 9 showed is the right question. A missing
database breaks only the one feature that needs it. Build the image on this machine's Docker (the build runs the
API's tests, as always):

```bash run
cd /workspace/12-rolling-updates && docker build -q -t busboard-api:1.2.0 --build-arg VERSION=1.2.0 api-1.2.0 && docker images busboard-api --format "{{.Repository}}:{{.Tag}} {{.Size}}"
```

```text
sha256:94535cff157724eda997dddcf7b622c657d5b805879e2e247df2d972a511a093
busboard-api:1.2.0 203MB
busboard-api:1.1.0 203MB
```

(This chapter's setup also removed chapter 11's hog and its namespace, to give their memory back.)
:::

:::step{type=concept title="How a rolling update moves"}
When a Deployment's pod template changes (a new image, a new setting, even a restart), it makes a new ReplicaSet and
moves the copies over in steps, governed by four fields:

| Field | Default | Means |
|---|---|---|
| `strategy.rollingUpdate.maxSurge` | 25% | how many pods **above** `replicas` may exist during the update |
| `strategy.rollingUpdate.maxUnavailable` | 25% | how many pods **below** `replicas` may be unavailable during the update |
| `minReadySeconds` | 0 | how long a new pod must stay ready before it counts as available (and an old one may go) |
| `progressDeadlineSeconds` | 600 | if the update makes no progress for this long, mark it failed (`ProgressDeadlineExceeded`) |

Percentages are of `replicas`, rounded: surge up, unavailable down. With 2 replicas, the defaults give a surge of 1
and 0 unavailable, so each step is "start one new, wait until it is available, stop one old". For Busboard, write the
numbers out (`maxSurge: 1`, `maxUnavailable: 0`), so they do not change meaning when `replicas` does.

A pod being stopped goes through a sequence that matters here:

1. The pod is marked for deletion. At the same moment, two things start **in parallel**: the endpoint controller
   removes it from the Service's endpoints (then every node's kube-proxy updates its rules), and the kubelet starts
   stopping the container.
2. The kubelet runs the container's **`preStop`** hook, if there is one, and waits for it.
3. The kubelet sends `SIGTERM`. uvicorn stops accepting new connections and finishes the ones in flight.
4. After `terminationGracePeriodSeconds` (30 by default) from the start, anything still running gets `SIGKILL`.

Step 1 is a race. If the container stops listening before every node has stopped sending it new connections, those
connections fail. A `preStop` pause of a few seconds keeps the old pod serving while the cluster catches up; since
Kubernetes 1.30 it can be written without a shell or a `sleep` binary in the image:

```yaml
          lifecycle:
            preStop:
              sleep:
                seconds: 5
```
:::

:::step{type=try title="Measured: what loses requests"}
How many requests does a plain restart lose? A small pod asked `/health/ready` five times a second, 150 times, while
the API was restarted (`kubectl rollout restart`). Each line is one complete restart, on this cluster, while this page
was written:

| Settings | Failed requests, of 150 |
|---|---|
| defaults (`minReadySeconds: 0`), no `preStop` | 2, 3, 2, 4 |
| `minReadySeconds: 5`, no `preStop` | 0, 0 |
| `minReadySeconds: 5`, `preStop` sleep of 5 s | 0, 0 |

The defaults lost a few requests every time, as wget timeouts. With `minReadySeconds: 5`, a new pod had to be ready for
five seconds before the old one was stopped, long enough for every rule on the node to include it, and nothing was
lost. On this one-node cluster that was the decisive setting. On large clusters, where rules and load balancers take
longer to catch up when a pod **leaves**, the `preStop` pause is the usual protection, so Busboard has both: they cost
a few seconds per pod and nothing else.
:::

:::step{type=predict title="Guess first" file="12-rolling-updates/k8s/api.yaml" line="13-17"}
:::question
After the update, `kubectl rollout history` lists one more revision. What happened to the old ReplicaSet?
:::
- [ ] It was deleted when the update finished
- [x] It was kept with 0 pods, so the Deployment can roll back to it in one step
- [ ] It still runs one pod, as a backup
:::explain
Old ReplicaSets are scaled to zero and kept, up to `revisionHistoryLimit` (5 here). A rollback simply scales an old one
up again.
:::
:::

:::step{type=task task=zero_downtime_update title="Your turn: 1.2.0, with no request lost" file="12-rolling-updates/k8s/api.yaml" line="11-34"}
1. Build `busboard-api:1.2.0` as above, if you have not.
2. In `12-rolling-updates/k8s/api.yaml`, fill the four TODOs:
   - under `spec`: `minReadySeconds: 5`, `progressDeadlineSeconds: 60`, and a `strategy` of `type: RollingUpdate`
     with `maxSurge: 1` and `maxUnavailable: 0`;
   - the image `busboard-api:1.2.0`;
   - the `preStop` sleep of 5 seconds, in the container;
   - the `change-cause`: a reason that mentions 1.2 (for example, "1.2.0: readiness needs only the cache").
3. Apply and follow it:

```bash run
cd /workspace/12-rolling-updates && kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard && curl -s 127.0.0.1:30081/version; echo
```

```text
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
{"version":"1.2.0"}
```

(Shortened: each waiting line repeated a few times while `minReadySeconds` ran.) The old versions are kept:

```bash run
kubectl rollout history deployment/api -n busboard | tail -3; kubectl get rs -n busboard -l app.kubernetes.io/component=api
```

```text
17        requests and limits
18        1.2.0: readiness needs only the cache

NAME             DESIRED   CURRENT   READY   AGE
api-554f76db94   0         0         0       2m38s
api-588f88b8cc   2         2         2       14s
api-658c54f979   0         0         0       3m55s
api-78948549f8   0         0         0       3m20s
api-7964f769fb   0         0         0       2m1s
api-7dc6b6fc69   0         0         0       83s
```

Your revision numbers will be smaller: every rollout counts, including each `rollout restart`, and this page's cluster
had been restarted many times for the measurements. Five old ReplicaSets and the current one: `revisionHistoryLimit`
at work.

4. The payoff of 1.2.0: stop Postgres again, as in chapter 9, and ask the board:

```bash run
kubectl scale statefulset/db -n busboard --replicas=0; sleep 20; kubectl get pods -n busboard -l app.kubernetes.io/component=api --no-headers; curl -s -o /dev/null -w "/api/arrivals -> %{http_code}\n" 127.0.0.1:30080/api/arrivals; curl -s -w " -> %{http_code}\n" 127.0.0.1:30080/api/stops; kubectl scale statefulset/db -n busboard --replicas=1
```

```text
statefulset.apps/db scaled
api-7b7b9c879c-794lq   1/1   Running   0     49s
api-7b7b9c879c-sxsxp   1/1   Running   0     57s
/api/arrivals -> 200
{"error":"stops are unavailable: the database does not answer"} -> 503
statefulset.apps/db scaled
```

Both API pods stay ready, the board keeps running, and only the stops list says, honestly, that it cannot answer.

Check restarts the API itself while asking it five times a second, and expects `failed=0`.

Press **Check**.
:::

:::step{type=try title="A bad hotfix"}
Late one evening someone ships a "hotfix" straight to the cluster: Redis has moved to a new Service, `cache-v2`. It has
not (there is no such Service), so the new pods can never reach Redis, and their readiness probe never passes.

```bash run
kubectl set env deployment/api -n busboard REDIS_URL=redis://cache-v2:6379/0; kubectl annotate deployment/api -n busboard --overwrite kubernetes.io/change-cause="hotfix: cache moved to cache-v2"; s=$(date +%s); kubectl rollout status deployment/api -n busboard --timeout=120s; echo "rollout status gave up after $(( $(date +%s) - s )) s"
```

```text
deployment.apps/api env updated
deployment.apps/api annotated
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
error: deployment "api" exceeded its progress deadline
rollout status gave up after 61 s
```

Look at what is running, at the Deployment's own verdict, and at the board:

```bash run
kubectl get pods -n busboard -l app.kubernetes.io/component=api; kubectl get deploy api -n busboard -o jsonpath="{range .status.conditions[*]}{.type}={.status} {.reason}{'\n'}{end}"; for i in 1 2 3; do curl -s -o /dev/null -w "board %{http_code} " 127.0.0.1:30080/api/arrivals; done; echo
```

```text
NAME                   READY   STATUS    RESTARTS   AGE
api-588f88b8cc-9kgcg   1/1     Running   0          75s
api-588f88b8cc-djwd8   1/1     Running   0          82s
api-84f54d8cfd-s5cg2   0/1     Running   0          61s
Available=True MinimumReplicasAvailable
Progressing=False ProgressDeadlineExceeded
board 200 board 200 board 200
```

This is the rolling update's quiet strength. The new pod never became ready (`Readiness probe failed: HTTP probe
failed with statuscode: 503`, 13 times in a minute), so with `maxUnavailable: 0` no old pod was ever stopped. The two
1.2.0 pods kept serving, the board never noticed, and after 60 seconds without progress the Deployment declared the
update failed: `Progressing=False, ProgressDeadlineExceeded`, while `Available=True`. A bad release **stalls with zero
downtime**, as long as the readiness probe is honest. Kubernetes does not roll back by itself; it stops and waits for
you.
:::

:::step{type=task task=bad_release_survived title="Your turn: try it, and roll it back" file="12-rolling-updates/k8s/api.yaml" line="1-12"}
1. Push the bad hotfix yourself, exactly as in the step above, and wait for the progress deadline (about a minute).
2. Roll back to the version before it:

```bash run
kubectl rollout undo deployment/api -n busboard && kubectl rollout status deployment/api -n busboard && kubectl rollout history deployment/api -n busboard | tail -3
```

```text
Warning: resource deployments/api was previously managed with 'kubectl apply'. Rolling back will not update the kubectl.kubernetes.io/last-applied-configuration annotation, which may cause unexpected behavior on future 'kubectl apply' operations. Consider using 'kubectl apply' with your previous configuration file instead.
deployment.apps/api rolled back
deployment "api" successfully rolled out
19        hotfix: cache moved to cache-v2
20        1.2.0: readiness needs only the cache
```

The undo scaled the previous ReplicaSet up (it reappears as a new revision number, 20) and the bad one down to zero,
where it stays as evidence:

```bash run
kubectl get rs -n busboard -l app.kubernetes.io/component=api -o custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,IMAGE:.spec.template.spec.containers[0].image,REDIS_URL:.spec.template.spec.containers[0].env[0].value
```

```text
NAME             DESIRED   IMAGE                REDIS_URL
api-554f76db94   0         busboard-api:1.1.0   <none>
api-588f88b8cc   2         busboard-api:1.2.0   <none>
api-78948549f8   0         busboard-api:1.1.0   <none>
api-7964f769fb   0         busboard-api:1.1.0   <none>
api-7dc6b6fc69   0         busboard-api:1.1.0   <none>
api-84f54d8cfd   0         busboard-api:1.2.0   redis://cache-v2:6379/0
```

Read kubectl's warning carefully: it is the most important line of this chapter for real teams. `rollout undo`
changes the cluster but not your files, so `api.yaml` and the cluster now agree only by luck (here they do, because the
hotfix was never in the file). The lasting way to roll back is to **revert the change in version control and apply
the file**, which chapter 21's tooling and GitOps workflows build on. `undo` is the emergency brake; the file is the
truth. (`kubectl rollout pause` and `resume` exist too: pause, make several changes, resume, and they roll out as one.)

Press **Check**.
:::

:::step{type=history title="From scripts to strategies"}
Rolling updates in Kubernetes 1.0 were a client-side script (`kubectl rolling-update`, chapter 3); the Deployment of
1.2 (2016) made them a server-side, resumable process, and `progressDeadlineSeconds` followed so that a stuck update
would say so instead of waiting for ever. `kubectl rollout restart` arrived in 1.15 (2019) after years of people
editing a dummy annotation to force new pods, which is exactly what the command does for you.

A rolling update is one of several release strategies. **Blue-green** runs the whole new version beside the old one
and switches all traffic at once; **canary** sends a small share of traffic to the new version first and grows it if
its error rate stays low. Kubernetes itself only does rolling updates, and tools build the rest on top: Argo Rollouts
and Flagger automate canaries from metrics, and the Gateway API's weighted routes (chapter 15) can split traffic
between two Services by percentage.
:::

The canary's name comes from coal mines, where miners carried a caged canary underground: the small bird felt bad air long before the men did, and its distress was their warning. A canary release sends a small share of traffic to the new version first, for the same reason.

:::photo{src="/lesson-images/kubernetes/canary-in-coal-mine.webp" alt="A miner in a cap with a breathing apparatus holding up a small cage with a canary inside" credit="George McCaa, U.S. Bureau of Mines" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ACanary_coal_mine.jpg"}
A mining foreman shows the canary used to test for carbon monoxide, 1928.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A new version's pods never become ready. With `maxSurge: 1`, `maxUnavailable: 0`, what do users see?
:::
- [ ] An outage, until someone rolls back
- [x] Nothing: no old pod is stopped until a new one is available, so the old version keeps serving and the update stalls at its deadline
- [ ] Errors for half of the requests
:::explain
maxUnavailable 0 means capacity never drops below `replicas`. The update cannot progress, is marked
ProgressDeadlineExceeded, and waits for a fix or a rollback.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You rolled back with `kubectl rollout undo`. What else should you do?
:::
- [ ] Nothing: the rollback is permanent
- [x] Revert the change in the manifest in version control too, or the next apply may bring the bad version back
- [ ] Delete the bad ReplicaSet, or it will start again
:::explain
undo changes the cluster, not the files (kubectl warns about it). The file is the truth; make it match.
:::
:::

:::step{type=recap}
You can now:

- build and ship a new version of a service as a rolling update;
- set `maxSurge`, `maxUnavailable`, `minReadySeconds` and `progressDeadlineSeconds` on purpose, and explain each;
- explain the stopping sequence (endpoints and `SIGTERM` in parallel, `preStop`, the grace period) and why requests
  can be lost during a restart;
- measure lost requests under traffic, and close the gap (`minReadySeconds`, a `preStop` sleep);
- recognise a stalled release (`ProgressDeadlineExceeded` with `Available=True`), and roll back with `rollout undo`;
- read revisions with `rollout history` and `change-cause`, and keep version control the truth after a rollback;
- name the other release strategies (blue-green, canary) and the tools that do them.

Next, chapter 13: autoscaling. The API scales itself from two copies to four under load, and back, and you see why
requests from chapter 11 are what makes that work.
:::

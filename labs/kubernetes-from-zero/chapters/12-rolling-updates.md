:::step{type=story title="A release at nine in the morning"}
Chapter 9 ended with a known flaw: when Postgres is down, every API copy reports "not ready", and the whole board goes
dark, though arrivals never need the database. The fix is a few lines of code, and it ships as **Busboard API 1.2.0**.

Shipping it is the interesting part. The board is used at every stop all day; there is no quiet hour for
maintenance. The release must replace both running copies **without one passenger seeing an error**. And if a
release is bad (it happens to every team), the bad version must never take the board down, and must be undone in one
command. Deployments were built for exactly this, and this chapter measures how well they do it.

:::tip
**This chapter starts** with Busboard as chapter 11 left it: the API in version 1.1.0, every container with its requests and limits.
The hog and its namespace are gone. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in a minute
or two. Is a task of chapter 11 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 12`. Your
files in `/workspace` stay.
:::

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
database breaks only the one feature that needs it. Build the image on this machine's Docker:

```bash run
cd /workspace/12-rolling-updates && docker build -q -t busboard-api:1.2.0 --build-arg VERSION=1.2.0 api-1.2.0 && docker images busboard-api --format "{{.Repository}}:{{.Tag}} {{.Size}}"
```

```text
sha256:6eea461b3c6f596a644d9ab0443e5748a033c301d403bf7028760a44c3858cc9
busboard-api:1.2.0 179MB
busboard-api:1.1.0 179MB
```

Both versions are on the machine now, and nothing in the cluster has changed: an image is only a file until a manifest names
it. (The API's tests are a stage of their own in the Dockerfile. To run them:
`docker build --target test /workspace/12-rolling-updates/api-1.2.0`.)

Chapter 0's `build.sh` cannot do this job. It always builds from `busboard/api`, which is the source of 1.1.0: with
`build.sh api 1.2.0` you would get the old program with a new number on it.
:::

:::step{type=concept title="How a rolling update moves"}
When a Deployment's pod template changes (a new image, a new setting, even a restart), it makes a new ReplicaSet and
moves the copies over in steps. Four fields say how:

| Field | Default | Means |
|---|---|---|
| `strategy.rollingUpdate.maxSurge` | 25% | how many pods **above** `replicas` may exist during the update |
| `strategy.rollingUpdate.maxUnavailable` | 25% | how many pods **below** `replicas` may be unavailable during the update |
| `minReadySeconds` | 0 | how long a new pod must stay ready before it counts as available (and an old one may go) |
| `progressDeadlineSeconds` | 600 | if the update makes no progress for this long, mark it failed (`ProgressDeadlineExceeded`) |

Percentages are of `replicas`, rounded: surge up, unavailable down. With 2 replicas, the defaults give a surge of 1
and 0 unavailable, so each step is "start one new, wait until it is available, stop one old". Here is such an update, moment
by moment:

:::trace{title="Two copies move from version 1 to version 2 (surge 1, unavailable 0)"}
| moment | what the Deployment does | old pods | new pods | who gets the requests |
|---|---|---|---|---|
| 1 | nothing yet: both copies run version 1 | 2 ready | 0 | the two old pods |
| 2 | makes a ReplicaSet for version 2, with one pod (the surge) | 2 ready | 1 starting | the two old pods |
| 3 | waits: the new pod says that it is ready | 2 ready | 1 ready | two old pods, one new |
| 4 | the new pod is available, so one old pod may go | 1 ready, 1 stopping | 1 ready | one old, one new |
| 5 | starts the second new pod | 1 ready | 1 ready, 1 starting | one old, one new |
| 6 | the second new pod is available, so the last old one may go | 1 stopping | 2 ready | the two new pods |
| 7 | keeps the old ReplicaSet, with 0 pods | 0 | 2 ready | the two new pods |
:::

There are never fewer than two pods that serve. The new pods have to earn their place: with a readiness probe that says "no",
the update stays at moment 2.

Three of the fields stand under the Deployment's `spec`, and the two numbers of the strategy one level deeper. The library
runs ten copies of its search service and wants to be done sooner, so it lets three new pods start at a time:

```yaml
spec:
  replicas: 10
  minReadySeconds: 20
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 3
      maxUnavailable: 0
  selector: ...
```

Written out as numbers, they do not change their meaning when `replicas` does.
:::

:::step{type=concept title="How a pod stops"}
An old pod that has to go passes through a sequence that matters for the passengers:

1. The pod is marked for deletion. At the same moment, two things start **in parallel**: the endpoint controller
   removes it from the Service's endpoints (then every node's kube-proxy updates its rules), and the kubelet starts
   stopping the container.
2. The kubelet runs the container's **`preStop`** hook, if there is one, and waits for it.
3. The kubelet sends `SIGTERM`. uvicorn stops accepting new connections and finishes the ones in flight.
4. After `terminationGracePeriodSeconds` (30 by default) from the start, anything still running gets `SIGKILL`.

Step 1 is a race. If the container stops listening before every node has stopped sending it new connections, those
connections fail. A `preStop` pause of a few seconds keeps the old pod serving while the cluster catches up. The library's
search pods wait ten seconds:

```yaml
      containers:
        - name: search
          image: library-search:4.1
          lifecycle:
            preStop:
              sleep:
                seconds: 10
```

`lifecycle` belongs to the container, like `resources`. The `sleep` form exists since Kubernetes 1.30, and needs neither a
shell nor a `sleep` program in the image.
:::

:::step{type=try title="Measure what a restart loses" file="12-rolling-updates/measure.sh" line="17-25"}
Chapter 8 lost a request right after a rollout, and chapter 9's readiness probes closed one half of that gap: nobody is sent to a
pod that is still starting. How many requests does a restart lose now? `measure.sh` finds out. It starts a small pod that asks the
API's `/health/ready` five times a second, 150 times, and restarts the API at the same time (`kubectl rollout restart`: the same
template, new pods). The API still has chapter 11's settings, so this measures the defaults:

```bash run
bash /workspace/12-rolling-updates/measure.sh
```

```text
Asking the API five times a second, and restarting it now:
deployment.apps/api restarted
Waiting for deployment "api" rollout to finish: 0 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 2 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
What the asking pod saw:
50 requests, 0 failed
second 20: wget: download timed out
100 requests, 1 failed
150 requests, 1 failed
```

The rollout was perfect: no pod crashed, two copies were ready at every moment, and still somebody got an error. Your seconds
and your number will differ a little; one to four failures are usual here.

The log says what happened, and it is the race of the step before. An old pod had stopped, but the node's rules still sent a
request to it. `download timed out` is a request to an address where nobody was any more. You may also see
`Connection refused`: then the pod was still there, and its program had already closed the port.

Which setting closes the gap? The same measurement, three times for each setting, on this cluster. The script can restart the web
front as well (`measure.sh web`), and nginx loses requests in the same way:

| Settings | the API: failed, of 150 | the web front: failed, of 150 |
|---|---|---|
| as chapter 11 left them | 3, 3, 2 | 2, 2, 2 |
| `minReadySeconds: 5` | 2, 2, 2 | not measured |
| a `preStop` sleep of 5 s | 0, 0, 0 | 0, 0, 0 |
| both | 0, 0, 0 | not measured |

The pause does it. While an old pod sleeps those 5 seconds, its program still answers, and by the time it stops, nobody sends
it requests any more.

`minReadySeconds` protects against something else: a new version that starts, says "ready", and crashes a few seconds later. An
old pod goes only when the new one has been ready for that long. Busboard gets both. Together they cost a few seconds for
each pod, and nothing else.
:::

:::step{type=predict title="Guess first" file="12-rolling-updates/k8s/api.yaml" line="13-16"}
:::question
After the update, `kubectl rollout history` lists one more version. What happened to the old ReplicaSet?
:::
- [ ] It was deleted together with its last pod
- [ ] It still runs one pod, as a spare copy
- [x] It was kept, with 0 pods, for a way back
:::explain
Old ReplicaSets are scaled to zero and kept, up to `revisionHistoryLimit` (5 here). A rollback simply scales an old one
up again.
:::
:::

:::step{type=task task=zero_downtime_update title="Your turn: 1.2.0, with no request lost" file="12-rolling-updates/k8s/api.yaml" line="11-34"}
1. Build `busboard-api:1.2.0` as above, if you have not.
2. `12-rolling-updates/k8s/api.yaml` is chapter 11's file with four TODOs. The finished file should:
   - run version 1.2.0 of the image;
   - update one pod at a time: one extra pod may exist, and never fewer than two may serve. Write plain numbers, no
     percentages;
   - count a new pod as available only when it has been ready for 5 seconds, and call an update failed when it makes no
     progress for one minute;
   - let an old pod wait 5 seconds before it is told to stop;
   - give the reason for this version in its `change-cause`. Mention 1.2 in it.
3. Apply it and follow the update. (`k8s/web.yaml` comes along, and there is nothing to do in it: it is chapter 11's web front, with
   the same pause added for its nginx.)

```bash run
cd /workspace/12-rolling-updates && kubectl apply -f k8s/web.yaml -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard && sleep 2 && curl -s 127.0.0.1:30081/version; echo
```

```text
deployment.apps/web configured
service/web unchanged
service/web-preview unchanged
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
{"version":"1.2.0"}
```

The waiting lines repeat while each new pod serves its 5 seconds. Why `sleep 2` once more? The pods that this update stopped
were made before the pause existed, so they went without it, and a request in that second could still be lost. From the next
update on, every pod knows the pause.

The versions that went before are kept:

```bash run
kubectl rollout history deployment/api -n busboard; kubectl get rs -n busboard -l app.kubernetes.io/component=api
```

```text
deployment.apps/api
REVISION  CHANGE-CAUSE
1         requests and limits
2         requests and limits
3         1.2.0: readiness needs only the cache

NAME             DESIRED   CURRENT   READY   AGE
api-6dd4ffd956   0         0         0       73s
api-7744b975b8   2         2         2       24s
api-859ddcfc5d   0         0         0       2m46s
```

Revision 1 is chapter 11's API. Revision 2 is your measurement: `rollout restart` writes a time stamp into the pod template, and
a changed template is a new version. Revision 3 is 1.2.0. Each revision is one ReplicaSet, and the old ones stay, with 0 pods, up
to the `revisionHistoryLimit` of the file (5). They are your way back.

4. Measure the same restart once more, now with your settings:

```bash run
bash /workspace/12-rolling-updates/measure.sh
```

```text
Asking the API five times a second, and restarting it now:
deployment.apps/api restarted
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 2 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
What the asking pod saw:
50 requests, 0 failed
100 requests, 0 failed
150 requests, 0 failed
```

Not one of the 150 requests failed, with every pod of the API replaced. Check does the same measurement, and expects the
same result. And the web front, where chapter 8 lost its request?

```bash run
bash /workspace/12-rolling-updates/measure.sh web
```

```text
Asking the web front five times a second, and restarting it now:
deployment.apps/web restarted
Waiting for deployment "web" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "web" rollout to finish: 1 old replicas are pending termination...
deployment "web" successfully rolled out
What the asking pod saw:
50 requests, 0 failed
100 requests, 0 failed
150 requests, 0 failed
```

The usual slips:

- **`unknown field "spec.maxSurge"`**, at the end of a very long message: `maxSurge` and `maxUnavailable` stand below
  `strategy`, `rollingUpdate`.
- **`ErrImageNeverPull`** in `kubectl get pods`: the image `busboard-api:1.2.0` is not on this machine yet. Build it (the
  first step of this chapter).
- **`unknown field "spec.template.spec.lifecycle"`**: `lifecycle` belongs into the container, at the depth of `image`.

Press **Check**.
:::

:::step{type=try title="What 1.2.0 is good for"}
Now for the reason to ship it. Stop Postgres again, as in chapter 9, and ask the board:

```bash run
kubectl scale statefulset/db -n busboard --replicas=0; sleep 20; kubectl get pods -n busboard -l app.kubernetes.io/component=api; curl -s -o /dev/null -w "/api/arrivals -> %{http_code}\n" 127.0.0.1:30080/api/arrivals; curl -s -w " -> %{http_code}\n" 127.0.0.1:30080/api/stops; kubectl scale statefulset/db -n busboard --replicas=1
```

```text
statefulset.apps/db scaled
NAME                   READY   STATUS    RESTARTS   AGE
api-6b996b67cc-k64gk   1/1     Running   0          50s
api-6b996b67cc-xmpbr   1/1     Running   0          62s
/api/arrivals -> 200
{"error":"stops are unavailable: the database does not answer"} -> 503
statefulset.apps/db scaled
```

Both API pods stay ready, the board keeps running, and only the stops list says, honestly, that it cannot answer.
:::

:::step{type=try title="A bad hotfix"}
Late one evening someone ships a "hotfix" straight to the cluster: Redis has moved to a new Service, `cache-v2`, they say.
It has not (there is no such Service), so the new pods can never reach Redis. Be that person for a minute:

```bash run
kubectl set env deployment/api -n busboard REDIS_URL=redis://cache-v2:6379/0; sleep 3
kubectl annotate deployment/api -n busboard --overwrite kubernetes.io/change-cause="hotfix: cache moved to cache-v2"
```

```text
deployment.apps/api env updated
deployment.apps/api annotated
```

(`kubectl set env` changes a variable in the Deployment's template, without a file. The three seconds are for Kubernetes: it first notes
down that an update has begun, and a second change that comes too early can make it lose that note. Then it would never call the update
failed.) Watch what the Deployment says about its update for a bit more than a minute:

```bash run
for i in $(seq 7); do sleep 10; echo "$((i * 10)) s: $(kubectl get deploy api -n busboard -o jsonpath='{.status.conditions[?(@.type=="Progressing")].reason}')"; done; kubectl rollout status deployment/api -n busboard
```

```text
10 s: ReplicaSetUpdated
20 s: ReplicaSetUpdated
30 s: ReplicaSetUpdated
40 s: ReplicaSetUpdated
50 s: ReplicaSetUpdated
60 s: ProgressDeadlineExceeded
70 s: ProgressDeadlineExceeded
error: deployment "api" exceeded its progress deadline
```

After 60 seconds without progress, your `progressDeadlineSeconds`, it calls the update failed. Now look at the pods, at both
of the Deployment's verdicts, and at the board:

```bash run
kubectl get pods -n busboard -l app.kubernetes.io/component=api; kubectl get deploy api -n busboard -o jsonpath="{range .status.conditions[*]}{.type}={.status} {.reason}{'\n'}{end}"; for i in 1 2 3; do curl -s -o /dev/null -w "board %{http_code} " 127.0.0.1:30080/api/arrivals; done; echo
```

```text
NAME                   READY   STATUS    RESTARTS   AGE
api-6b996b67cc-k64gk   1/1     Running   0          2m7s
api-6b996b67cc-xmpbr   1/1     Running   0          2m19s
api-7cd9f4bf58-bq6sc   0/1     Running   0          71s
Available=True MinimumReplicasAvailable
Progressing=False ProgressDeadlineExceeded
board 200 board 200 board 200
```

Read the two verdicts together. `Progressing=False`: the update is stuck. The new pod runs, looks for `cache-v2`, finds nothing,
and never says "ready". `Available=True`: the old version still serves. With `maxUnavailable: 0` no old pod may stop before a new
one is available, so both of them are still there, and no passenger noticed anything. An honest readiness probe and two lines of
settings turned an outage into a failed update.

Kubernetes does not take the change back by itself. It waits, for a repair, or for somebody who says "back". That is you, in a
minute.
:::

:::step{type=concept title="The way back"}
A Deployment keeps its old ReplicaSets, so an old version is one command away. The library shipped version 4.1 of its search
service on Monday and wants 4.0 back on Tuesday:

```bash
kubectl rollout history deployment/search -n library                  # which versions are there?
kubectl rollout undo deployment/search -n library                     # back to the one before this
kubectl rollout undo deployment/search -n library --to-revision=7     # or to a certain one
```

`undo` copies the template of the older ReplicaSet back into the Deployment. What follows is an ordinary rolling update, with
the same care for the passengers: the old ReplicaSet grows again, and the bad one goes down to 0 pods.

One thing `undo` does not touch: your files. It changes the cluster only, and kubectl prints a long warning about that. If the
bad change came from a manifest, the next `kubectl apply` of that manifest ships it again. So the lasting way back is to take the
change out of the file, in version control, and to apply the file. `undo` is the emergency brake; the file is the truth. (Chapter
21's tools and the GitOps way of working build on that.)
:::

:::step{type=task task=bad_release_survived title="Your turn: take the hotfix back"}
The bad hotfix of the step before still hangs in your cluster: one pod that will never be ready, and an update that failed.

1. Bring the API back to the version that ran before the hotfix, with one command, and wait until the rollout is done.
2. Look at what the command left behind:

```bash run
kubectl rollout history deployment/api -n busboard | tail -4; kubectl get rs -n busboard -l app.kubernetes.io/component=api -o custom-columns=NAME:.metadata.name,PODS:.spec.replicas,IMAGE:.spec.template.spec.containers[0].image,REDIS_URL:.spec.template.spec.containers[0].env[0].value
```

```text
4         1.2.0: readiness needs only the cache
6         hotfix: cache moved to cache-v2
7         1.2.0: readiness needs only the cache

NAME             PODS   IMAGE                REDIS_URL
api-6b996b67cc   2      busboard-api:1.2.0   <none>
api-6dd4ffd956   0      busboard-api:1.1.0   <none>
api-7744b975b8   0      busboard-api:1.2.0   <none>
api-7cd9f4bf58   0      busboard-api:1.2.0   redis://cache-v2:6379/0
api-85676cdcb9   0      busboard-api:1.2.0   <none>
api-859ddcfc5d   0      busboard-api:1.1.0   <none>
```

Your numbers depend on how often you restarted the API. Read the end of the list: the version from before the hotfix is the newest
again. Its old number is gone, because the same ReplicaSet was taken up again under a new one. In the second table, the ReplicaSet
with `cache-v2` still exists, with 0 pods. It does nothing, and it tells you tomorrow what exactly was tried tonight.

(No ReplicaSet with `cache-v2` in the list? Then the hotfix was never pushed, or five newer versions have come after it: run
the first block of "A bad hotfix", and take it back after that.)

Press **Check**.
:::

:::step{type=try title="The cluster and the file"}
Does `k8s/api.yaml` agree with the cluster again? Ask, as in chapter 1:

```bash run
cd /workspace/12-rolling-updates && kubectl diff -f k8s/api.yaml && echo "no difference"
```

```text
no difference
```

The undo brought back what the file says. (No output at all from `diff` means: nothing in the file would change the cluster.)

There is a second way to take such a change back, and it starts from the file. `kubectl apply` would not have helped here: it
removes only what an earlier version of **the file** had put there, and the variable `REDIS_URL` never stood in it.
`kubectl replace` is stricter. It makes the object exactly what the file says, and whatever the file does not mention goes.
(`--save-config` leaves the note that the next `apply` compares with. Without it, `apply` would warn, as in chapter 8.)

```bash run
cd /workspace/12-rolling-updates && kubectl replace --save-config -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard
```

```text
deployment.apps/api replaced
Waiting for deployment spec update to be observed...
Waiting for deployment spec update to be observed...
Waiting for deployment "api" rollout to finish: 0 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
```

One more rolling update, although `diff` found nothing? The restarts of this chapter had left their time stamp in the pod
template (`kubectl.kubernetes.io/restartedAt`), and that is not in the file either. `diff` and `apply` leave alone what others
have added. `replace` took the stamp away, and that is a change of the template, too. The board did not notice any of it.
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

The canary's name comes from coal mines, where miners carried a caged canary underground: the small bird felt bad air
long before the men did, and its distress was their warning. A small share of the traffic does the same job for a release.

:::photo{src="/lesson-images/kubernetes/canary-in-coal-mine.webp" alt="A miner in a cap with a breathing apparatus holding up a small cage with a canary inside" credit="George McCaa, U.S. Bureau of Mines" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ACanary_coal_mine.jpg"}
A mining foreman shows the canary used to test for carbon monoxide, 1928.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A new version's pods never become ready. With `maxSurge: 1` and `maxUnavailable: 0`, what do users see?
:::
- [ ] An outage, which lasts until someone rolls the update back
- [x] Nothing: the old pods go on serving, and the update stalls
- [ ] Errors for half of the requests: one of the two pods is new
:::explain
With `maxUnavailable: 0`, no old pod is stopped before a new one is available. The new pod is not ready, so the Service sends
it nothing. The update makes no progress, is marked `ProgressDeadlineExceeded`, and waits for a repair or a rollback.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A bad change came from `api.yaml`, and you rolled it back with `kubectl rollout undo`. What else has to be done?
:::
- [x] Take the change out of `api.yaml`, or the next apply ships it again
- [ ] Delete the bad ReplicaSet, or it will start its pods again later
- [ ] Nothing: `undo` puts the old numbers into the file as well
:::explain
`undo` changes the cluster, not the files; kubectl's warning says so. The file is the truth, so make it match. The bad
ReplicaSet stays at 0 pods, and does nothing by itself.
:::
:::

:::step{type=recap}
You can now:

- build and ship a new version of a service as a rolling update;
- set `maxSurge`, `maxUnavailable`, `minReadySeconds` and `progressDeadlineSeconds` on purpose, and explain each;
- explain the stopping sequence (endpoints and `SIGTERM` in parallel, `preStop`, the grace period) and why requests
  can be lost during a restart;
- measure how many requests a restart loses, and close the gap with a `preStop` pause;
- recognise a stalled release (`ProgressDeadlineExceeded` with `Available=True`), and take it back with `rollout undo`;
- read revisions with `rollout history` and `change-cause`, and keep version control the truth after a rollback;
- name the other release strategies (blue-green, canary) and the tools that do them.

Next, chapter 13: autoscaling. The API scales itself from two copies to four under load, and back, and you see why
requests from chapter 11 are what makes that work.
:::

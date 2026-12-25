:::step{type=story title="Who gets the memory?"}
Busboard's cluster is a machine of 2 GB. Every pod you have made so far shares it on trust: none of them says how much
it needs, and none has a ceiling. That works until it does not. The day the feed has a memory leak, it can eat the
node's memory until the kernel starts killing processes, and the kernel does not know which of them matter: it might
kill Postgres to save the leaking feed.

Kubernetes lets every container state two numbers per resource. A **request**: what it needs, reserved for it. A
**limit**: the most it may use. With those, the scheduler places pods where they fit, the kernel enforces a ceiling
per container, and when memory runs short, Kubernetes knows whom to sacrifice first. They are also where most of the
money in Kubernetes is won or lost, as you will see.

:::tip
**This chapter starts** with the whole board of chapters 1 to 9 running in the namespace `busboard`, and with a pod named `hog` in a
namespace of its own, `ch11`. Chapter 10's broken copy is gone, to give its memory back. Did you skip chapters, or is this a new
machine? Then the page adds what is missing, in a minute or two. Is a task of chapter 10 still open? Then put the cluster to this
start yourself: `bash /lab/setup/busboard.sh 11`. Your files in `/workspace` stay.
:::

:::mission
Measure what Busboard really uses, give every container requests and limits, see what a memory limit does (a kill)
and what a CPU limit does (a slowdown), set defaults and a quota for the namespace, and save a program that keeps
dying at its limit by resizing it while it runs.
:::
:::

:::step{type=concept title="Requests reserve, limits cap"}
| | **request** | **limit** |
|---|---|---|
| means | "reserve this for me" | "never let me use more than this" |
| used by | the **scheduler**: a pod goes only to a node whose unreserved room fits its requests | the **kernel**, through the container's cgroup (Docker course, chapter 1) |
| CPU | a share of CPU time that it gets even when every program wants the CPU at once | a hard ceiling per 100 ms period: beyond it, the process is **throttled** (made to wait) |
| memory | room the scheduler will not promise to others | a hard ceiling: beyond it, the process is **killed** (OOMKilled, exit 137) |

The difference between the last two rows is the most important fact in this chapter. Running out of CPU makes a program
**slow**; running out of memory makes it **dead**. That is why most teams always set a memory limit, and many set no
CPU limit at all on services that must answer fast (so they can use idle CPU), keeping only a CPU request.

Units: CPU in **cores** or **millicores** (`250m` is a quarter of a core), memory in bytes with binary suffixes
(`64Mi` is 64 x 2^20 bytes; `64M` would be 64 x 10^6, slightly less).

In a manifest the numbers stand in a block named `resources`. This is the search service of the public library again:

```yaml
      containers:
        - name: search
          image: library-search:4.0
          resources:
            requests:            # reserved for it on the node
              cpu: 200m
              memory: 400Mi
            limits:              # the most it may use
              memory: 700Mi
```

`resources` belongs to one container, so it stands at the same depth as that container's `image`. A pod with two
containers has two such blocks, and the scheduler adds them up. This container has no CPU limit, on purpose.

A request works like a berth on an Indian train. The reservation chart pasted on each coach lists every berth that is taken; the berth is held for its passenger whether or not anyone sits in it yet, and a train is full when its berths are reserved, not when its seats are occupied. The scheduler fills a node the same way.

:::photo{src="/lesson-images/kubernetes/railway-reservation-chart.webp" alt="A long printed reservation chart pasted on the side of a blue Indian Railways coach, under a sign reading Reservation in Hindi and English" credit="Balablitz" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AReservation_Chart_IR.jpg"}
The reservation chart of the Chozhan Express: every berth listed, taken or not.
:::

Here is that rule with numbers. The library has one node that can hand out 4,000 MiB, and each copy of its search service
requests 1,500 MiB:

:::trace{title="A node fills up by its reservations"}
| moment | what happens | reserved on the node | left to reserve | really used |
|---|---|---|---|---|
| 1 | the node is new and empty | 0 MiB | 4,000 MiB | 300 MiB |
| 2 | `search-a` requests 1,500 MiB: it fits, and the pod starts | 1,500 MiB | 2,500 MiB | 900 MiB |
| 3 | `search-b` requests 1,500 MiB: it fits, too | 3,000 MiB | 1,000 MiB | 1,500 MiB |
| 4 | `search-c` requests 1,500 MiB: more than is left, so it stays Pending | 3,000 MiB | 1,000 MiB | 1,500 MiB |
| 5 | someone deletes `search-b`, and its reservation goes with it | 1,500 MiB | 2,500 MiB | 900 MiB |
| 6 | the scheduler places the waiting `search-c` | 3,000 MiB | 1,000 MiB | 1,500 MiB |
:::

At moment 4 the node has 2,500 MiB of memory that nobody uses, and still it is full. The scheduler looks only at the
reservations.

From requests and limits, each pod gets a **QoS class**, which decides who goes first when a node runs short of
memory:

| QoS class | When | When memory runs short |
|---|---|---|
| **Guaranteed** | every container has requests **equal** to limits, for CPU and memory | killed last (the kubelet gives it an OOM score adjustment of -997) |
| **Burstable** | at least one request or limit, not Guaranteed | in between |
| **BestEffort** | no requests or limits at all | killed first (adjustment 1000) |

The adjustment is a number that the kubelet gives to the kernel with each container. When memory runs out, the kernel
gives every process a score, from how much memory it uses plus this number, and kills the one with the highest score. You
will see these numbers on Busboard's own containers in a moment.
:::

:::step{type=try title="Measure before you reserve"}
Which numbers are right for Busboard? Measure first. metrics-server, a part of this cluster, samples every container's
real use, and `kubectl top` shows it:

```bash run
kubectl top node; kubectl top pods -n busboard --containers
```

```text
NAME   CPU(cores)   CPU(%)   MEMORY(bytes)   MEMORY(%)
lab    95m          4%       1016Mi          49%
POD                     NAME       CPU(cores)   MEMORY(bytes)
api-699bdc4dfc-sqgzd    api        3m           69Mi
api-699bdc4dfc-sxxrg    api        3m           70Mi
cache-664f9d989-qqm7d   redis      2m           16Mi
db-0                    postgres   3m           41Mi
feed-59cc49546-zkp4b    feed       1m           29Mi
web-66d597cf6f-qgmvd    nginx      0m           17Mi
```

(If it answers `Metrics API not available`, metrics-server is still starting: wait half a minute and run it again.)

All of Busboard together uses about 240 MiB and next to no CPU. (The node's own line includes k3s, Docker and the system;
its percentage is of what pods may be given, 2 GiB here.) A `top` sample is one moment, averaged over about 15 seconds. Real
teams set requests near what a container uses on a **busy** day (often the 95th percentile over a week, from monitoring,
chapter 20), and memory limits with headroom above the peak. For Busboard, on this quiet machine:

| Container | measured | request (CPU, memory) | memory limit | why |
|---|---|---|---|---|
| api | 70 MiB | 50m, 96Mi | 192Mi | Python grows under load; two copies |
| cache | 16 MiB | 25m, 32Mi | 64Mi | small data, but Redis rewrites its file now and then |
| feed | 29 MiB | 25m, 48Mi | 96Mi | room for a burst, not for a leak |
| web | 17 MiB | 10m, 16Mi | 32Mi | nginx is frugal. A little more than its request does no harm: only the limit is a wall |
| db | 41 MiB | 250m, 256Mi | 256Mi (and CPU 250m) | **Guaranteed**: the last to be killed; `shared_buffers` is 32 MB |

Until they have such numbers, all of Busboard's pods are in the class BestEffort. Docker shows what the kubelet told the
kernel about three of their containers:

```bash run
for c in api feed postgres; do echo "$c $(docker inspect -f '{{.HostConfig.OomScoreAdj}}' $(docker ps -q --filter name=k8s_${c}_ | head -1))"; done
```

```text
api 1000
feed 1000
postgres 1000
```

1000 is the highest value there is. When this node runs out of memory, Postgres is no safer than the feed.

Why it matters in money: clusters are bought by their **requests**, because a node is "full" when its requests are,
however idle it is. Surveys of thousands of clusters keep finding the same gap. Cast AI, a company that sells tools against it, measured
an average CPU **utilisation of 10%** in over 2,100 organisations (memory 23%) in its report of 2025, and 8% (memory 20%) in the one of
2026. Datadog found in 2025 that most workloads use less than a quarter of the CPU that they request. Requests set from measurement, not
from fear, are one of the cheapest savings in the field.
:::

:::step{type=predict title="Guess first"}
:::question
A container with a memory limit of 64 MiB tries to hold 100 MB. A container with a CPU limit of 100m runs a loop that
never rests. What happens to each?
:::
- [ ] Both are killed, each at the moment it passes its limit
- [x] The first is killed, and the second runs on, only slower
- [ ] Both run on, and each limit shows up as a warning event
:::explain
Memory cannot be taken back from a program, so the kernel kills it. CPU time can simply be withheld, so the kernel makes
the loop wait. The next step shows both.
:::
:::

:::step{type=try title="One kill, one slowdown" file="11-resources/spin.yaml" line="14-28"}
**The kill.** This chapter's setup made a namespace `ch11` with a pod `hog`: a Python program that takes 10 MB a second up
to 100 MB, in a pod limited to 64 MiB (`11-resources/hog.yaml`). It has been dying ever since:

```bash run
kubectl get pod hog -n ch11; kubectl logs hog -n ch11 --previous | tail -2; kubectl get pod hog -n ch11 -o jsonpath="{.status.containerStatuses[0].lastState.terminated.reason} exit {.status.containerStatuses[0].lastState.terminated.exitCode}{'\n'}"
```

```text
NAME   READY   STATUS    RESTARTS      AGE
hog    1/1     Running   3 (27s ago)   62s
holding 40 MB
holding 50 MB
OOMKilled exit 137
```

It got to 50 MB (plus Python itself), asked for the next 10, and the kernel killed it: `OOMKilled`, exit 137 (128 +
9, `SIGKILL`). "OOM" stands for "out of memory". The kubelet starts it again, it dies again, and the waits between the
tries grow (`CrashLoopBackOff`, chapter 2). Restarting cannot help a program whose normal work needs more than its limit.

**The slowdown.** `11-resources/spin.yaml` is a program that never rests: it counts rounds, and prints every 5 seconds how
many it managed. Its CPU limit is a tenth of a core. Start it, let it run for half a minute, and read its log:

```bash run
kubectl apply -f /workspace/11-resources/spin.yaml && kubectl wait --for=condition=Ready pod/spin -n ch11 --timeout=60s && sleep 26; kubectl logs spin -n ch11; kubectl get pod spin -n ch11
```

```text
pod/spin created
pod/spin condition met
4,417,363 rounds in 5 seconds
3,805,860 rounds in 5 seconds
3,729,501 rounds in 5 seconds
4,571,423 rounds in 5 seconds
4,655,854 rounds in 5 seconds
NAME   READY   STATUS    RESTARTS   AGE
spin   1/1     Running   0          28s
```

About four million rounds in 5 seconds, and nothing in `kubectl get pods` looks unusual: `Running`, no restarts. Now look at the kernel's own books, in the container's cgroup:

```bash run
kubectl exec spin -n ch11 -- sh -c "cat /sys/fs/cgroup/cpu.max; grep nr_ /sys/fs/cgroup/cpu.stat"; kubectl top pod spin -n ch11
```

```text
10000 100000
nr_periods 267
nr_throttled 248
nr_bursts 0
NAME   CPU(cores)   MEMORY(bytes)
spin   100m         4Mi
```

`cpu.max` reads "10,000 microseconds of every 100,000": a tenth of a core. `nr_periods` counts the periods of 100
milliseconds so far, and `nr_throttled` those in which the loop used up its share and had to wait for the next one: 248 of
267. Nothing was killed, nothing logged an error, and the program simply ran at a tenth of its speed. That is how a
CPU limit shows up in production: no crash, just waiting. On a web service, a CPU limit that is too low looks like "the API
is slow sometimes", and `nr_throttled` is where the answer is.

(metrics-server needs a sample or two of a new pod. If `kubectl top` finds nothing about `spin`, ask it again a little
later.)
:::

:::step{type=concept title="Rules for a whole namespace"}
Numbers on each container help only as long as nobody forgets them. Two kinds of object make rules for a whole namespace:

- A **LimitRange** looks at each container on its own. It fills in numbers for a container that states none, and it can
  refuse numbers that are too small or too large.
- A **ResourceQuota** looks at the namespace as a whole. It adds up what all of its pods reserve, and refuses a new pod
  that would go over the cap.

Here are both for the public library's namespace:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: library-defaults
  namespace: library
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 20m
        memory: 100Mi
      default:
        cpu: 500m
        memory: 300Mi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: library-quota
  namespace: library
spec:
  hard:
    requests.memory: 6Gi
    limits.cpu: "8"
    persistentvolumeclaims: "5"
```

| Field | Means |
|---|---|
| `limits` | a list of rules. `type` says what a rule is about: here each `Container` (with a capital C) |
| `defaultRequest` | the **request** of a container that states none |
| `default` | the **limit** of a container that states none. The name does not say so, which catches many people |
| `hard` | the caps. `requests.memory` is one key with a dot in its name: the requests of all pods together. `requests.cpu`, `limits.memory` and `limits.cpu` work the same way |
| `persistentvolumeclaims` | a quota can also count objects: here at most five claims. `pods` is another such key |

(A plain number such as `"8"` is quoted by custom. `8` without quotes is accepted, too.)

Nobody needs to remember these names. `kubectl explain`, which you know from chapter 1, prints them:

```bash run
kubectl explain limitrange.spec.limits | sed -n '/^FIELDS/,$p'
```

```text
FIELDS:
  default	<map[string]Quantity>
    Default resource requirement limit value by resource name if resource limit
    is omitted.

  defaultRequest	<map[string]Quantity>
    DefaultRequest is the default resource requirement request value by resource
    name if resource request is omitted.

  max	<map[string]Quantity>
    Max usage constraints on this kind by resource name.

  maxLimitRequestRatio	<map[string]Quantity>
    MaxLimitRequestRatio if specified, the named resource must have a request
    and limit that are both non-zero where limit divided by request is less than
    or equal to the enumerated value; this represents the max burst for the
    named resource.

  min	<map[string]Quantity>
    Min usage constraints on this kind by resource name.

  type	<string> -required-
    Type of resource that this limit applies to.
```

Two things to know before you use them. Both rules act when a pod is **made**; pods that run already stay as they are. And
in a namespace whose quota caps memory requests, a container must have a memory request: one without it is refused. The
LimitRange's defaults save such pods, so the two are usually set together.
:::

:::step{type=task task=resources_everywhere title="Your turn: resources for every container" file="11-resources/k8s/api.yaml" line="31"}
`11-resources/k8s/` holds Busboard's five manifests as they stand, each with a TODO where its numbers go, and
`limits.yaml`, in which nothing but a TODO stands so far.

1. In each of `api.yaml`, `cache.yaml`, `feed.yaml`, `web.yaml` and `db.yaml`, give the container its requests and its
   memory limit. The numbers are in the table of "Measure before you reserve". `db` is the only one with a CPU limit, too:
   with requests equal to limits for CPU and memory, it is Guaranteed.
2. In `limits.yaml`, write two objects for the namespace `busboard`, with a line `---` between them:
   - a LimitRange named `busboard-defaults`: a container that states nothing gets a request of 50m CPU and 64 MiB, and a
     memory limit of 128 MiB. It gets no CPU limit;
   - a ResourceQuota named `busboard-quota`: all pods together may request 1 CPU and 1 GiB of memory, their memory limits
     may add up to 1500 MiB, and there may be at most 20 pods.
3. Apply the rules first, then the rest of the folder, and watch the pods being replaced:

```bash run
cd /workspace/11-resources && kubectl apply -f k8s/limits.yaml && kubectl apply -f k8s/ && for d in api cache feed web; do kubectl rollout status deployment/$d -n busboard --timeout=90s; done; kubectl rollout status statefulset/db -n busboard --timeout=90s
```

```text
limitrange/busboard-defaults created
resourcequota/busboard-quota created
deployment.apps/api configured
deployment.apps/cache configured
service/cache unchanged
service/db unchanged
statefulset.apps/db configured
deployment.apps/feed configured
limitrange/busboard-defaults unchanged
resourcequota/busboard-quota unchanged
deployment.apps/web configured
service/web unchanged
service/web-preview unchanged
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
deployment "cache" successfully rolled out
deployment "feed" successfully rolled out
deployment "web" successfully rolled out
partitioned roll out complete: 1 new pods have been updated...
```

Every template changed, so every pod was replaced, Postgres, too: for a few seconds the board had no database. The class of
each pod shows whether your numbers arrived:

```bash run
kubectl get pods -n busboard -o custom-columns=NAME:.metadata.name,QOS:.status.qosClass,STATUS:.status.phase
```

```text
NAME                     QOS          STATUS
api-699bdc4dfc-z8hs9     BestEffort   Running
api-859ddcfc5d-hg5p4     Burstable    Running
api-859ddcfc5d-qz7mx     Burstable    Running
cache-66745c5d68-dblkh   Burstable    Running
db-0                     Guaranteed   Running
feed-6b94fd89d7-swlrp    Burstable    Running
migrate-cbkjl            BestEffort   Succeeded
web-6d56fc448f-hd6ds     Burstable    Running
```

`db-0` is Guaranteed, and the rest Burstable. Two pods here are older than your numbers and keep the class they were made
with: `migrate` has finished and runs nothing, and the API pod with BestEffort is a copy of the version before, which is
just being stopped. You may have caught one like it, or none.

The usual slips:

- **`unknown field "spec.default"`**, or **`must be a standard limit type`**: compare `limits.yaml` with the library's.
  `default` and `defaultRequest` belong to an entry of the list `limits`, and the type is `Container`, with a capital C.
- **`resources` one level too high**, next to `containers` instead of inside one: kubectl accepts it, because a pod may also
  state resources for all of its containers together (since Kubernetes 1.34). Then the LimitRange gives the container its
  defaults, they do not fit under the pod's numbers, and the new pod is refused.
- **A rollout that never finishes**: `kubectl events -n busboard --types=Warning` says why. `must be greater than or equal
  to aggregate container requests` is the slip above. `exceeded quota` means that the quota has no room for the new pod. Often one
  pod takes all of it: `cpu: 50` asks for 50 cores, where `50m` was meant. That pod stays `Pending` for ever, and the quota counts
  it, even after you have corrected the file. Delete that pod, then start the others again:
  `kubectl rollout restart deployment -n busboard`.
- **`db-0` is Burstable**: its CPU limit is missing, or a limit differs from its request.

Press **Check**.
:::

:::step{type=try title="The two rules at work"}
**The LimitRange.** Make a pod that asks for nothing, and look at what it has:

```bash run
kubectl run defaults-test -n busboard --image=busybox:1.37 --restart=Never -- sleep 30; kubectl get pod defaults-test -n busboard -o jsonpath="{.spec.containers[0].resources}{'\n'}"; kubectl delete pod defaults-test -n busboard --grace-period=1
```

```text
pod/defaults-test created
{"limits":{"memory":"128Mi"},"requests":{"cpu":"50m","memory":"64Mi"}}
pod "defaults-test" deleted from busboard namespace
```

The API server filled in the defaults while it stored the pod.

**The quota.** It keeps the sums:

```bash run
kubectl describe resourcequota busboard-quota -n busboard | tail -6
```

```text
Resource         Used   Hard
--------         ----   ----
limits.memory    832Mi  1500Mi
pods             6      20
requests.cpu     410m   1
requests.memory  544Mi  1Gi
```

All of Busboard together may reserve 1 GiB of memory, and has reserved 544 MiB of it. `11-resources/greedy.yaml` is a pod
that asks for 600 MiB more:

```bash run
kubectl apply -f /workspace/11-resources/greedy.yaml
```

```text
Error from server (Forbidden): error when creating "/workspace/11-resources/greedy.yaml": pods "greedy" is forbidden: exceeded quota: busboard-quota, requested: requests.memory=600Mi, used: requests.memory=544Mi, limited: requests.memory=1Gi
```

544 and 600 are more than 1024, so the pod is refused at the door, before anything runs. A quota for each namespace is how several teams share one cluster without
taking each other's room.

**The scheduler's view.** The same sums for the whole node, with the pods of every namespace:

```bash run
kubectl describe node lab | sed -n '/^  Resource/,/^  memory/p'; kubectl top node
```

```text
  Resource           Requests     Limits
  --------           --------     ------
  cpu                720m (36%)   350m (17%)
  memory             780Mi (38%)  1098Mi (53%)
NAME   CPU(cores)   CPU(%)   MEMORY(bytes)   MEMORY(%)
lab    261m         13%      1067Mi          52%
```

The percentages are of the 2 CPUs and 2 GiB that this node hands out. 36% of its CPU is promised, and 13% is in use. A new
pod has to fit into what is not **promised**, however idle the node is: this is moment 4 of the table above.

(The memory line of `kubectl top node` also counts k3s and Docker, which are not pods. The kubelet keeps room for such
programs outside of the 2 GiB, with its setting `systemReserved`.)

**The kernel's view.** And the numbers from before, now that every container says what it needs:

```bash run
for c in api feed postgres; do echo "$c $(docker inspect -f '{{.HostConfig.OomScoreAdj}}' $(docker ps -q --filter name=k8s_${c}_ | head -1))"; done
```

```text
api 997
feed 999
postgres -997
```

Postgres has -997 now: when the node's memory runs out, the kernel takes everything else first. The other two moved only a
little. For a Burstable container the kubelet starts at 1000 and goes down by the share of the machine's memory that the
container requests, and it counts the whole server behind your machine here, so the shares are tiny.
:::

:::step{type=concept title="Resizing a running pod"}
For most of Kubernetes' life, a pod's resources were fixed when the pod was made. With `kubectl apply` they still are: other
numbers for a running pod are refused (`pod updates may not change fields other than ...`), so new numbers meant a new pod.

Since **Kubernetes 1.35** (December 2025), **in-place pod resize** is stable. A pod has a second entrance just for its
numbers, called `resize`. The API calls such an entrance a **subresource**: a part of an object with an address of its own.
Send a change there, and the kubelet rewrites the container's cgroup while the container keeps running.

Try it on the loop. A tenth of a core becomes half a core:

```bash run
kubectl patch pod spin -n ch11 --subresource resize --patch '{"spec":{"containers":[{"name":"spin","resources":{"requests":{"cpu":"500m"},"limits":{"cpu":"500m"}}}]}}'; sleep 16; kubectl logs spin -n ch11 --tail=4; kubectl exec spin -n ch11 -- cat /sys/fs/cgroup/cpu.max; kubectl get pod spin -n ch11
```

```text
pod/spin patched
3,441,887 rounds in 5 seconds
12,192,456 rounds in 5 seconds
18,758,257 rounds in 5 seconds
20,750,835 rounds in 5 seconds
50000 100000
NAME   READY   STATUS    RESTARTS   AGE
spin   1/1     Running   0          90s
```

Four million rounds in 5 seconds became twenty million, five times as many, just as the number says (the second line is from
the 5 seconds in which the change came). `cpu.max` went from 10,000 to 50,000 microseconds per period, and `RESTARTS` is
still 0: the same container, the same process, now with more CPU. `kubectl events -n ch11 --for pod/spin` lists it as
`ResizeStarted` and `ResizeCompleted`.

Read the patch from the outside in: it is a piece of the pod's manifest, written as JSON. `spec`, `containers`, the `name` of
the container it is about, and below `resources` the numbers that change. What it does not mention (the memory of `spin`)
stays as it is.

Two things to know:

- Leave out `--type merge`. kubectl's own patch form finds the container by its name and changes only what you wrote. With
  a plain JSON merge patch your list replaces the pod's whole list, so everything you did not repeat counts as removed, and
  the server refuses it (`resource requests cannot be removed`).
- For a pod made by a Deployment, a resize lasts only as long as that pod. The Deployment's template still has the old
  numbers, and the next new pod gets them. Resizing is for emergencies, for experiments, and for tools that right-size
  running pods; the lasting repair goes into the manifest.

The loop has done its work, and it would keep half a core busy. Take it away:

```bash run
kubectl delete -f /workspace/11-resources/spin.yaml
```

```text
pod "spin" deleted from ch11 namespace
```
:::

:::step{type=task task=hog_resize title="Your turn: save the hog" file="11-resources/hog.yaml" line="24-29"}
The hog needs about 110 MB and may use 64 MiB. Do not change `hog.yaml` and do not delete the pod: resize it where it runs.

1. Give the container `hog` of the pod `hog`, in the namespace `ch11`, a memory request and a memory limit of 256 MiB, both
   in one patch. The step before did the same with the CPU of `spin`.
2. Then watch it recover:

```bash run
kubectl get pod hog -n ch11; for i in $(seq 20); do kubectl logs hog -n ch11 | grep "all 100 MB held" && break; echo "not yet"; sleep 3; done; kubectl exec hog -n ch11 -- cat /sys/fs/cgroup/memory.max; kubectl get pod hog -n ch11
```

```text
NAME   READY   STATUS             RESTARTS      AGE
hog    0/1     CrashLoopBackOff   4 (14s ago)   2m7s
not yet
not yet
not yet
not yet
all 100 MB held
268435456
NAME   READY   STATUS    RESTARTS      AGE
hog    1/1     Running   5 (26s ago)   2m19s
```

268,435,456 bytes is 256 MiB, and it is the same pod that the setup made: only its container was started once more. That
happened at once, although the hog was waiting in its back-off (chapter 2), with a minute to go: a resize wakes a waiting
container.

If the loop above prints "not yet" twenty times, the resize has not arrived: `kubectl events -n ch11 --for pod/hog` shows
`ResizeStarted` and `ResizeCompleted` when it has. If you deleted the hog by accident, `sh /lab/setup/11-resources.sh`
plants a fresh one.

Did you give it more than 256 MiB first, and want to go back? This cluster can make a memory limit larger while the container
runs, and not smaller: the events then show `ResizeError` and `cannot decrease memory limits`. Plant a fresh hog with the same
script, wait until it has restarted once, and give that one 256 MiB.

Press **Check**.
:::

:::step{type=history title="Requests, limits and a long-awaited resize"}
Limits came with Kubernetes 1.0 (July 2015), and so did LimitRange and ResourceQuota. The API of 1.0 had a field for
requests, too, with a remark beside it: "honored only for Persistent Volumes as of now". The scheduler began to use requests
in **1.1**, four months later, and the QoS classes came with them. The idea was older: Borg, Google's own system, had run
its machines on reservations and ceilings for a decade.

Under the kubelet the kernel changed as well. The move to **cgroup v2** (stable in 1.25, 2022) gave it better memory
accounting, and since 1.35 a kubelet refuses to start on a cgroup v1 node unless it is told to.

In-place resize was proposed in 2019 and took six years to finish, because changing a running container's cgroup
touches the scheduler, the kubelet and the container runtime at once: alpha in 1.27 (2023), beta in 1.33, stable in
**1.35** (December 2025). It is what lets tools such as the Vertical Pod Autoscaler right-size pods without restarting
them.

The money side became an industry of its own: FinOps teams, cost tools like OpenCost (a CNCF project), and yearly
benchmarks that keep finding most clusters reserving far more than they use.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The API is "slow sometimes", never crashes, and its CPU limit is 200m. Where do you look first?
:::
- [x] At `nr_throttled` in its cgroup: a CPU limit makes a program wait
- [ ] At its last state: an `OOMKilled` there would explain slow moments
- [ ] At its memory request: with too little reserved, it is slowed down
:::explain
CPU over the limit means waiting, not dying. A growing `nr_throttled`, with `kubectl top` near the limit, is the signature of
a CPU limit set too low. An OOMKilled container restarts, and this one never does; a request slows nothing down.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes a pod Guaranteed, and why give that class to Postgres?
:::
- [ ] A memory limit on every container; then nothing can kill it for memory
- [ ] A high priority; then the scheduler places it before all other pods
- [x] Requests equal to limits, for CPU and memory; then it is killed last
:::explain
Guaranteed pods get the lowest adjustment (-997), so when the node's memory runs out, BestEffort and Burstable pods go first.
A Guaranteed pod can still be killed: by its own limit, or when nothing else is left.
:::
:::

:::step{type=recap}
You can now:

- explain requests (reservations, used by the scheduler) and limits (ceilings, enforced by the kernel);
- predict what each limit does: memory over the limit kills (OOMKilled, 137), CPU over the limit throttles
  (`nr_throttled`);
- read and choose QoS classes: Guaranteed, Burstable, BestEffort;
- measure with `kubectl top`, set requests and limits from what you measured, and say why that saves money;
- give a namespace defaults with a LimitRange and a cap with a ResourceQuota, and read a quota's refusal;
- resize a running pod in place through its `resize` subresource, and know when that is the right tool.

Next, chapter 12: rolling updates. API 1.2.0 ships with a better readiness check, without one second of downtime, and
a bad release is stopped by Kubernetes itself and rolled back.
:::

:::step{type=story title="Who gets the memory?"}
Busboard's cluster is a machine of 2 GB. Every pod you have made so far shares it on trust: none of them says how much
it needs, and none has a ceiling. That works until it does not. The day the feed has a memory leak (the Docker course
planted one), it can eat the node's memory until the kernel starts killing processes, and the kernel does not know
which of them matter: it might kill Postgres to save the leaking feed.

Kubernetes lets every container state two numbers per resource. A **request**: what it needs, reserved for it. A
**limit**: the most it may use. With those, the scheduler places pods where they fit, the kernel enforces ceilings
per container, and when memory runs short, Kubernetes knows who to sacrifice first. They are also where most of the
money in Kubernetes is won or lost, as you will see.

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
| CPU | a share of CPU time, guaranteed under contention | a hard ceiling per 100 ms period: beyond it, the process is **throttled** (made to wait) |
| memory | room the scheduler will not promise to others | a hard ceiling: beyond it, the process is **killed** (OOMKilled, exit 137) |

The asymmetry in the last two rows is the most important fact in this chapter. Running out of CPU makes a program
**slow**; running out of memory makes it **dead**. That is why most teams always set a memory limit, and many set no
CPU limit at all on latency-sensitive services (so they can use idle CPU), keeping only a CPU request.

Units: CPU in **cores** or **millicores** (`250m` is a quarter of a core), memory in bytes with binary suffixes
(`64Mi` is 64 x 2^20 bytes; `64M` would be 64 x 10^6, slightly less).

A request works like a berth on an Indian train. The reservation chart pasted on each coach lists every berth that is taken; the berth is held for its passenger whether or not anyone sits in it yet, and a train is full when its berths are reserved, not when its seats are occupied. The scheduler fills a node the same way.

:::photo{src="/lesson-images/kubernetes/railway-reservation-chart.webp" alt="A long printed reservation chart pasted on the side of a blue Indian Railways coach, under a sign reading Reservation in Hindi and English" credit="Balablitz" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AReservation_Chart_IR.jpg"}
The reservation chart of the Chozhan Express: every berth listed, taken or not.
:::

From requests and limits, each pod gets a **QoS class**, which decides who goes first when a node runs short of
memory:

| QoS class | When | When memory runs short |
|---|---|---|
| **Guaranteed** | every container has requests **equal** to limits, for CPU and memory | killed last (the kubelet gives it an OOM score adjustment of -997) |
| **Burstable** | at least one request or limit, not Guaranteed | in between |
| **BestEffort** | no requests or limits at all | killed first (adjustment 1000) |

Right now every Busboard pod is BestEffort. Chapter 0 of this course found the kubelet setting exactly those numbers
on this machine's containers.
:::

:::step{type=try title="Measure before you reserve"}
Chapter 10's staging copy is no longer needed; this chapter's setup removed it to give its memory back. metrics-server
(on in this cluster) samples every container's real use:

```bash run
kubectl top node; kubectl top pods -n busboard --containers
```

```text
NAME   CPU(cores)   CPU(%)   MEMORY(bytes)   MEMORY(%)   
lab    48m          2%       1080Mi          70%         
POD                      NAME       CPU(cores)   MEMORY(bytes)   
api-75c87d8fd4-bgqjr     api        2m           61Mi            
api-75c87d8fd4-qrqsl     api        2m           60Mi            
cache-6bb74ffc5d-xbpzz   redis      1m           5Mi             
db-0                     postgres   2m           20Mi            
feed-59cc49546-hdk6z     feed       1m           33Mi            
web-66d597cf6f-5td9n     nginx      0m           12Mi            
```

All of Busboard together uses about 190 MiB and next to no CPU. (The node's 1,080 MiB includes k3s itself, Docker
and the system; the percentage is of what pods may be given, 1.5 GiB here.) A `top` sample is one moment, averaged
over about 15 seconds. Real teams set requests near what a container uses on a **busy** day (often the 95th
percentile over a week, from monitoring, chapter 20), and memory limits with headroom above the peak. For Busboard,
on this quiet machine:

| Container | measured | request (CPU, memory) | memory limit | why |
|---|---|---|---|---|
| api | 61 MiB | 50m, 96Mi | 192Mi | Python grows under load; two copies |
| cache | 5 MiB | 25m, 32Mi | 64Mi | small data, but Redis rewrites its file now and then |
| feed | 33 MiB | 25m, 48Mi | 96Mi | room for a burst, not for a leak |
| web | 12 MiB | 10m, 16Mi | 32Mi | nginx is frugal |
| db | 20 MiB | 250m, 256Mi | 256Mi (and CPU 250m) | **Guaranteed**: the last to be killed; `shared_buffers` is 32 MB |

Why it matters in money: clusters are bought by their **requests**, because a node is "full" when its requests are,
however idle it is. Surveys of thousands of clusters keep finding the same gap. Cast AI's 2025 benchmark of over 2,100
organisations measured an average CPU **utilisation of 10%** of what was provisioned (memory 23%); their later report
found 8% CPU and 69% of CPU over-provisioned. Datadog found most workloads using under a quarter of their requested
CPU. Requests set from measurement, not from fear, are one of the cheapest savings in the field.
:::

:::step{type=predict title="Guess first"}
:::question
A container with a memory limit of 64 MiB tries to hold 100 MB. A container with a CPU limit of 100m runs a busy loop.
What happens to each?
:::
- [ ] Both are killed when they pass their limits
- [x] The first is killed (OOMKilled, exit 137); the second keeps running, slowed to a tenth of a CPU
- [ ] Both keep running; limits are warnings
:::explain
Memory cannot be taken back from a program, so the kernel kills it. CPU time can simply be withheld, so the kernel
throttles. The next step shows both.
:::
:::

:::step{type=try title="One kill, one slowdown"}
This chapter's setup made a namespace `ch11` with a pod `hog`: a Python program that takes 10 MB a second up to 100
MB, in a pod limited to 64 MiB (`11-resources/hog.yaml`). It has been dying ever since:

```bash run
kubectl get pod hog -n ch11; kubectl logs hog -n ch11 | tail -2; kubectl get pod hog -n ch11 -o jsonpath="{.status.containerStatuses[0].lastState.terminated.reason} exit {.status.containerStatuses[0].lastState.terminated.exitCode}{'\n'}"
```

```text
NAME   READY   STATUS    RESTARTS     AGE
hog    1/1     Running   1 (6s ago)   15s
holding 40 MB
holding 50 MB
OOMKilled exit 137
```

It got to 50 MB (plus Python itself), asked for the next 10, and the kernel killed it: `OOMKilled`, exit 137 (128 +
9, `SIGKILL`). The kubelet restarts it, it dies again, and it will settle into CrashLoopBackOff. Restarting cannot
help a program whose normal work needs more than its limit.

CPU is different. A busy loop limited to a tenth of a core, measured after 30 seconds (the same `kubectl run` pattern
as before, with `limits: {cpu: 100m}`):

```text
NAME   CPU(cores)   MEMORY(bytes)   
spin   100m         0Mi             
```

and inside it, the cgroup's ceiling and its counters:

```text
10000 100000
nr_periods 302
nr_throttled 302
```

`cpu.max` reads "10,000 microseconds of every 100,000": a tenth of a core. Every one of the 302 periods so far ended
with the loop throttled, made to wait for the next period. Nothing was killed, nothing logged an error, and the
program simply ran at a tenth of its speed. That is how a CPU limit shows up in production: no crash, just latency.
On a web service, a too-low CPU limit looks like "the API is slow sometimes", and `nr_throttled` is where the answer is.
:::

:::step{type=task task=resources_everywhere title="Your turn: resources for every container" file="11-resources/k8s/api.yaml" line="31"}
`11-resources/k8s/` holds Busboard's five manifests as they stand, each with a TODO naming its values (from the
table above), and `limits.yaml`.

1. In each of `api.yaml`, `cache.yaml`, `feed.yaml`, `web.yaml` and `db.yaml`, replace the TODO with a `resources`
   block, for example for the API:

```yaml
          resources:
            requests:
              cpu: 50m
              memory: 96Mi
            limits:
              memory: 192Mi
```

   `db` gets `limits` for both CPU and memory, equal to its requests, so that it is Guaranteed.
2. Fill `limits.yaml` with two objects, separated by `---`:
   - a **LimitRange** `busboard-defaults`: for every container that says nothing, `defaultRequest` of `50m` and
     `64Mi`, and a `default` (limit) memory of `128Mi`;
   - a **ResourceQuota** `busboard-quota`: `requests.cpu: "1"`, `requests.memory: 1Gi`, `limits.memory: 1500Mi`,
     `pods: "20"`: the most all of Busboard's pods may reserve together.
3. Apply the folder and wait for everything to roll:

```bash run
cd /workspace/11-resources && kubectl apply -f k8s/limits.yaml && kubectl apply -f k8s/ && for d in api cache feed web; do kubectl rollout status deployment/$d -n busboard --timeout=180s >/dev/null; done && kubectl rollout status statefulset/db -n busboard --timeout=180s >/dev/null; kubectl get pods -n busboard -o custom-columns=NAME:.metadata.name,QOS:.status.qosClass,STATUS:.status.phase
```

```text
NAME                     QOS          STATUS
api-64dbb4766c-ptsg2     Burstable    Running
api-64dbb4766c-zhzsq     Burstable    Running
api-75c87d8fd4-qrqsl     BestEffort   Running
cache-7d4fc4fd59-l6ptj   Burstable    Running
db-0                     Guaranteed   Running
feed-6b94fd89d7-dg9jf    Burstable    Running
migrate-4dl2v            BestEffort   Succeeded
web-6d56fc448f-2rgbh     Burstable    Running
```

(`api-75c87d8fd4-qrqsl` was an old API pod on its way out; the finished `migrate` pod keeps its old class and runs
nothing.) The quota adds up the reservations:

```bash run
kubectl describe resourcequota busboard-quota -n busboard | tail -6
```

```text
Resource         Used   Hard
--------         ----   ----
limits.memory    832Mi  1500Mi
pods             7      20
requests.cpu     410m   1
requests.memory  544Mi  1Gi
```

What the two new objects do, each in one try:

```bash run
kubectl run defaults-test -n busboard --image=busybox:1.37 --restart=Never -- sleep 30 >/dev/null; kubectl get pod defaults-test -n busboard -o jsonpath="{.spec.containers[0].resources}{'\n'}"; kubectl delete pod defaults-test -n busboard --wait=false
```

```text
{"limits":{"memory":"128Mi"},"requests":{"cpu":"50m","memory":"64Mi"}}
```

The pod asked for nothing, and the LimitRange filled in the defaults when it was created. (That matters: with a quota
on memory, a pod without requests would otherwise be refused.) And a pod that asks for too much:

```text
Error from server (Forbidden): error when creating "STDIN": pods "greedy" is forbidden: exceeded quota: busboard-quota
, requested: requests.memory=600Mi, used: requests.memory=544Mi, limited: requests.memory=1Gi
```

refused at the door, before anything runs. A quota per namespace is how one cluster is shared safely between teams.

The usual slips:

- **`must specify limits.memory`** (or requests): a pod in a namespace with a quota lacks a value and there is no
  LimitRange default for it. Apply `limits.yaml` too.
- **A rollout that never finishes**: the quota is full, so the new pod cannot be created during the rolling update;
  `kubectl describe rs` shows `exceeded quota`. Raise the quota or lower requests.
- **`db-0` Burstable**: its CPU limit is missing, or a value differs from its request.

Press **Check**.
:::

:::step{type=concept title="Resizing a running pod"}
For most of Kubernetes' life, a pod's resources were fixed at creation: changing them meant a new pod. Since
**Kubernetes 1.35** (December 2025), **in-place pod resize** is stable: you change a running container's CPU and
memory through the pod's `resize` subresource, the kubelet rewrites its cgroup, and the container keeps running.

```bash
kubectl patch pod NAME -n NS --subresource resize --patch \
  '{"spec":{"containers":[{"name":"CONTAINER","resources":{"requests":{"memory":"256Mi"},"limits":{"memory":"256Mi"}}}]}}'
```

The busy loop from before, resized from a tenth to half a core while running:

```text
pod/spin patched
NAME   CPU(cores)   MEMORY(bytes)   
spin   500m         0Mi             
50000 100000
restarts 0
```

`cpu.max` went from 10,000 to 50,000 microseconds per period, `kubectl top` from 100m to 500m, and the container never
restarted. The events record it as `ResizeStarted` and `ResizeCompleted`.

Two things to know. Use this patch form (a "strategic merge" patch, kubectl's default): a JSON merge patch replaces the
whole list of containers and is refused. And for pods made by a Deployment, a resize lasts only as long as that pod:
the Deployment's template still says the old values, and the next new pod gets them. Resizing is for emergencies,
experiments and tools (autoscalers that right-size running pods); the lasting fix goes in the manifest.
:::

:::step{type=task task=hog_resize title="Your turn: save the hog" file="11-resources/hog.yaml" line="24-29"}
The hog needs about 110 MB. Do not change `hog.yaml` and do not delete the pod: resize it where it runs.

1. Resize `hog` in the namespace `ch11` to a memory request and limit of `256Mi`, with the patch from the concept
   step (its container is named `hog`).
2. Watch it recover:

```bash run
kubectl get pod hog -n ch11; s=$(date +%s); kubectl patch pod hog -n ch11 --subresource resize --patch '{"spec":{"containers":[{"name":"hog","resources":{"requests":{"memory":"256Mi"},"limits":{"memory":"256Mi"}}}]}}'; until kubectl logs hog -n ch11 | grep -q "all 100 MB held"; do sleep 2; done; echo "holding all 100 MB $(( $(date +%s) - s )) s after the resize"; kubectl exec hog -n ch11 -- cat /sys/fs/cgroup/memory.max
```

```text
NAME   READY   STATUS      RESTARTS      AGE
hog    0/1     OOMKilled   1 (14s ago)   23s
pod/hog patched
holding all 100 MB 12 s after the resize
268435456
```

268,435,456 bytes is 256 MiB, and it is the same pod the setup made. How long the recovery takes depends on where the
hog was in its back-off when you resized it: 12 seconds here, early on; if it has been crashing for a while, up to
five minutes for its next try (chapter 2's back-off).

If you deleted the hog by accident, `sh /lab/setup/11-resources.sh` plants a fresh one.

Press **Check**.
:::

:::step{type=history title="Requests, limits and a long-awaited resize"}
Requests and limits came with Kubernetes 1.0, borrowed straight from Borg, which had run Google's machines on
reservations and ceilings for a decade. QoS classes, LimitRange and ResourceQuota followed in the first releases, and the move to **cgroup v2** (stable in 1.25, 2022) gave the kubelet better memory accounting:
since 1.35, a kubelet refuses to start on a cgroup v1 node by default.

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
- [ ] Its OOMKilled count
- [x] `nr_throttled` in its cgroup's `cpu.stat`: a CPU limit slows a program down, it never kills it
- [ ] Its memory request
:::explain
CPU over the limit means waiting, not dying. Growing `nr_throttled` with `kubectl top` near the limit is the
signature of a CPU limit set too low.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes a pod Guaranteed, and why give that class to Postgres?
:::
- [ ] Any memory limit; because databases are important
- [x] Requests equal to limits for both CPU and memory in every container; it is the last to be killed when the node runs short of memory
- [ ] A PriorityClass; so it is scheduled first
:::explain
Guaranteed pods get the lowest OOM score adjustment (-997). When memory runs out, BestEffort and then Burstable pods go
first.
:::
:::

:::step{type=recap}
You can now:

- explain requests (reservations, used by the scheduler) and limits (ceilings, enforced by the kernel);
- predict what each limit does: memory over the limit kills (OOMKilled, 137), CPU over the limit throttles
  (`nr_throttled`);
- read and choose QoS classes: Guaranteed, Burstable, BestEffort;
- measure with `kubectl top` and set requests and limits from measurement, and know why it matters for cost;
- set namespace defaults with a LimitRange and a cap with a ResourceQuota, and read a quota refusal;
- resize a running pod in place through its `resize` subresource, and know when that is the right tool.

Next, chapter 12: rolling updates. API 1.2.0 ships with a better readiness check, without one second of downtime, and
a bad release is stopped by Kubernetes itself and rolled back.
:::

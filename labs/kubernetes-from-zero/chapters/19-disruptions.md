:::step{type=story title="The kernel update at 3 am"}
Chapter 0 began with a question: the server needs a kernel update, which means a reboot, so who keeps the board running
while it reboots? On a real cluster the answer is a routine called **draining**: mark the node as closed to new pods,
move every pod off it, do the maintenance, open it again. Clusters drain nodes all the time: for upgrades, for kernel
patches, and when an autoscaler removes a node it no longer needs.

A drain is a **planned** disruption, and that is the difference that matters. A crash cannot be negotiated with. A
drain can, and Kubernetes lets each application state how much planned disruption it can bear: "never fewer than one
API copy", "never take the database down on purpose". It also lets you say where pods should run, which pods matter
most, and how long each gets to stop cleanly.

:::mission
Protect Busboard against planned disruptions with budgets, watch a drain refuse to evict the database, give the API a
clean-stop grace period, make it spread across nodes without breaking on this one-node cluster, and give the database
the highest priority in Busboard.
:::
:::

:::step{type=concept title="Evictions and budgets"}
Railways do their planned work at night, in blocks agreed in advance, and never on a line that has no other way round. A disruption budget is that agreement, written down for each application.

:::photo{src="/lesson-images/kubernetes/night-track-maintenance.webp" alt="Railway workers in orange vests doing maintenance on tracks at night under floodlights at a station" credit="Tbatb" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AMaintenance_of_Tracks_in_TRA_Hsinchu_Station.jpg"}
Planned work at night on the tracks of Hsinchu station: disruption, by agreement.
:::

Two kinds of disruption:

| Kind | Examples | Can Kubernetes negotiate? |
|---|---|---|
| **involuntary** | a node's hardware fails, the kernel kills a process for memory, a node loses its network | no |
| **voluntary** | `kubectl drain`, a node autoscaler removing a node, an upgrade replacing nodes | yes, through **evictions** |

A voluntary disruption does not delete pods directly; it asks the API to **evict** them, one at a time, and an
eviction can be refused. A **PodDisruptionBudget** (PDB) is how an application refuses:

| Field | Means |
|---|---|
| `selector` | which pods the budget protects |
| `minAvailable` | at least this many must stay available (a number or a percentage) |
| `maxUnavailable` | at most this many may be unavailable at once |

Busboard's two budgets: the API keeps `minAvailable: 1` (with two copies, one may be evicted at a time); the database
gets `maxUnavailable: 0` (never evicted on purpose: a human decides when Postgres stops).

What a budget does **not** cover: involuntary failures, and plain deletes. `kubectl delete pod`, a Deployment's rolling
update and a StatefulSet's update remove pods directly, without asking. When this page was written, the database rolled
to a new version with its `maxUnavailable: 0` budget in place, because a StatefulSet update deletes and recreates; only
evictions read budgets.
:::

:::step{type=try title="A drain that stops at the database"}
With both budgets applied, ask for them, then try to evict `db-0` (a dry run: nothing is really evicted):

```bash run
kubectl get pdb -n busboard; kubectl create --raw /api/v1/namespaces/busboard/pods/db-0/eviction -f - <<'EVICT'
{"apiVersion":"policy/v1","kind":"Eviction","metadata":{"name":"db-0","namespace":"busboard"},"deleteOptions":{"dryRun":["All"]}}
EVICT
```

```text
NAME   MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
api    1               N/A               1                     3s
db     N/A             0                 0                     3s
Error from server (TooManyRequests): Cannot evict pod as it would violate the pod's disruption budget.
```

`ALLOWED DISRUPTIONS` is the budget's live answer: one API pod may go, no database pod may. The refusal is HTTP 429,
"Too Many Requests", meaning "not now, try later". Now the whole drain, also as a server dry run (draining the only node
for real would stop everything):

```bash run
kubectl drain lab --ignore-daemonsets --delete-emptydir-data --dry-run=server --timeout=20s 2>&1 | grep -E "cordoned|db-0|budget|timeout" | head -5
```

```text
node/lab cordoned (server dry run)
evicting pod busboard/db-0 (server dry run)
error when evicting pods/"db-0" -n "busboard" (will retry after 5s): Cannot evict pod as it would violate the pod's disruption budget.
evicting pod busboard/db-0 (server dry run)
error when evicting pods/"db-0" -n "busboard" (will retry after 5s): Cannot evict pod as it would violate the pod's disruption budget.
```

The drain **cordons** the node first (no new pods), evicts everything it may (the API one pod at a time, Traefik,
CoreDNS...), and keeps retrying `db-0` every five seconds; after 20 seconds it gives up with `global timeout reached`. In real life that is the moment an operator
stops the database on purpose, or moves it, and then lets the drain finish. That is the point: the database never
disappears because a script ran.

(On a real cluster, after the maintenance, `kubectl uncordon <node>` opens the node again. A dry run changes nothing, so
`lab` was never cordoned.)
:::

:::step{type=concept title="Stopping cleanly"}
When a pod is evicted or deleted, the sequence of chapter 12 runs: the `preStop` hook, then `SIGTERM`, then, after
`terminationGracePeriodSeconds` (30 by default), `SIGKILL`. The Docker course's chapter on signals showed why the
program must handle `SIGTERM` (uvicorn does: it stops accepting, finishes requests in flight, and exits).

The grace period should be **long enough** for the `preStop` pause plus the slowest request to finish, and **short
enough** that a drain does not wait for ever on a stuck process. For the API: 5 seconds of `preStop`, requests that
take well under a second, so **20 seconds** is generous. Postgres is the opposite case: it may need longer to finish a
checkpoint, which is one reason databases are stopped by people.
:::

:::step{type=task task=disruption_budgets title="Your turn: budgets and a grace period" file="19-disruptions/k8s/pdb.yaml" line="1-3"}
1. Fill `19-disruptions/k8s/pdb.yaml` with two PodDisruptionBudgets in `busboard` (`apiVersion: policy/v1`, Busboard's
   label): `api` with `minAvailable: 1` and a selector on `component: api`, and `db` with `maxUnavailable: 0` and a
   selector on `component: db`.
2. In `19-disruptions/k8s/api.yaml` (chapter 17's hardened API), replace the first TODO with
   `terminationGracePeriodSeconds: 20`.
3. Apply both, and try the eviction above:

```bash run
cd /workspace/19-disruptions && kubectl apply -f k8s/pdb.yaml -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard --timeout=180s && kubectl get pdb -n busboard
```

The usual slips:

- **`ALLOWED DISRUPTIONS` 0 for the API**: it has fewer ready pods than it should (look at `kubectl get pods`), or the
  selector matches more pods than you think.
- **A budget that can never be met** (`minAvailable: 2` with two replicas, or `maxUnavailable: 0` on a Deployment): a
  drain then hangs for ever on that application. On the database it is a deliberate choice; on stateless pods it is a
  mistake that blocks every node upgrade.

Press **Check**.
:::

:::step{type=concept title="Where pods run"}
The scheduler places each pod on a node that fits its requests (chapter 11). You can steer it:

| Tool | Says | Typical use |
|---|---|---|
| `nodeSelector` / node **affinity** | "only on nodes with these labels" (required) or "rather on them" (preferred) | GPUs, a disk type, a zone |
| pod **anti-affinity** | "not on the same node (or zone) as pods with these labels" | spread copies so one failure does not take all |
| pod **affinity** | "on the same node as..." | keep chatty services together |
| **taints** and **tolerations** | a node repels pods, except those that tolerate it | dedicated nodes, maintenance |
| **PriorityClass** | how important a pod is: schedule it first, and evict lower ones to make room (**preemption**) | databases, system components |
| **topologySpreadConstraints** | spread pods evenly across zones or nodes | large services |

Each affinity rule comes in two strengths: `requiredDuringScheduling...` (a hard rule: if no node fits, the pod waits)
and `preferredDuringScheduling...` (a wish with a weight: honoured when possible). The `...IgnoredDuringExecution`
part means a running pod is never moved when labels change later.

Busboard's API should spread its two copies over two nodes, so that losing a node loses one copy. Written as required,
on this one-node cluster:

```text
NAME                   READY   STATUS    RESTARTS   AGE
api-56f47b46bd-m52fk   0/1     Pending   0          15s
api-86f878bdd4-n76f6   1/1     Running   0          13m
api-86f878bdd4-wghrq   1/1     Running   0          13m
```

and the scheduler's reason:

```text
0/1 nodes are available: 1 node(s) didn't match pod anti-affinity rules. preemption: 0/1 nodes are available: 1 No preemption victims found for incoming pod.
```

The first new pod cannot go anywhere (the only node already has API pods), so the rollout waits, and the old pods keep
serving: rolling updates are safe even against your own mistakes. As **preferred** (weight 100), the same rule says
"spread when you can"; on one node both copies run, and on a three-node cluster they would land on different nodes.

**Taints** work the other way round: the node pushes pods away. While this page was written, the node was tainted for
a moment, `kubectl taint nodes lab maintenance=planned:NoSchedule`, and a new pod stayed Pending with "1 node(s) had
untolerated taint(s)" until the taint was removed (`...NoSchedule-`, with a minus). Pods that must run anyway (log
collectors, for example) carry a matching **toleration**.

A cluster comes with two PriorityClasses, for its own components:

```bash run
kubectl get priorityclass
```

```text
NAME                      VALUE        GLOBAL-DEFAULT   AGE    PREEMPTIONPOLICY
system-cluster-critical   2000000000   false            120m   PreemptLowerPriority
system-node-critical      2000001000   false            120m   PreemptLowerPriority
```

Ordinary pods have priority 0. A class of 1,000,000 for Busboard's database puts it ahead of every ordinary pod, and
below the cluster's own parts.
:::

:::step{type=task task=scheduling title="Your turn: spread, priority, and a message" file="19-disruptions/k8s/api.yaml" line="32-34"}
1. Try required anti-affinity once, to see the message for yourself, with a patch:

```bash run
kubectl patch deployment api -n busboard -p '{"spec":{"template":{"spec":{"affinity":{"podAntiAffinity":{"requiredDuringSchedulingIgnoredDuringExecution":[{"labelSelector":{"matchLabels":{"app.kubernetes.io/component":"api"}},"topologyKey":"kubernetes.io/hostname"}]}}}}}}'; sleep 15; kubectl get events -n busboard --field-selector reason=FailedScheduling -o jsonpath='{range .items[*]}{.message}{"\n"}{end}' | tail -1
```

   Paste the message after `failed_scheduling:` in `19-disruptions/answers.txt`.
2. In `19-disruptions/k8s/api.yaml`, replace the second TODO with **preferred** anti-affinity:

```yaml
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app.kubernetes.io/component: api
                topologyKey: kubernetes.io/hostname
```

   Applying the file replaces the patch's required rule (apply sets the whole `affinity` to what the file says).
3. Fill `19-disruptions/k8s/priority.yaml`: a PriorityClass `busboard-critical` (`apiVersion: scheduling.k8s.io/v1`,
   no namespace) with `value: 1000000`, `globalDefault: false` and `preemptionPolicy: PreemptLowerPriority`. In
   `db.yaml`, replace the TODO with `priorityClassName: busboard-critical`.
4. Apply and wait:

```bash run
cd /workspace/19-disruptions && kubectl apply -f k8s/priority.yaml && kubectl apply -f k8s/api.yaml -f k8s/db.yaml && kubectl rollout status deployment/api -n busboard --timeout=180s && kubectl rollout status statefulset/db -n busboard --timeout=180s && kubectl get pod db-0 -n busboard -o jsonpath="{.spec.priorityClassName} {.spec.priority}{'\n'}"
```

```text
...
partitioned roll out complete: 1 new pods have been updated...
busboard-critical 1000000
```

A pod's priority is copied into it when it is created, which is why the StatefulSet's rollout matters. And notice the
rollout itself: the database restarted, budget or not, because an update is not an eviction.

Press **Check**.
:::

:::step{type=history title="From pets on servers to drains"}
Draining existed from the first releases of Kubernetes (`kubectl drain` and `cordon`), but early drains simply deleted
pods. **PodDisruptionBudgets** and the Eviction API arrived in 1.4 and 1.5 (2016) and became stable as `policy/v1` in
**1.21** (2021). **Pod priority and preemption** became stable in **1.14** (2019); before them, a cluster full of
low-value batch jobs could leave an important service with nowhere to start.

These pieces exist because of how large fleets are run. Google's Borg paper (2015) showed that a large share of task evictions
were not failures at all but planned: machines taken out for upgrades, and higher-priority work preempting lower. A
system that runs on many machines must treat moving work as normal, and let each application say how much movement it
can bear. That is exactly what a PDB is.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A node is drained. The API has two pods and a budget of `minAvailable: 1`. What happens to the API?
:::
- [ ] Both pods are evicted at once
- [x] One pod is evicted; the second waits until the first's replacement is running elsewhere, then it may be evicted too
- [ ] The drain fails: the API's pods cannot be evicted
:::explain
The budget allows one disruption at a time. As soon as a replacement is ready on another node, another eviction is
allowed. On this one-node cluster the replacement would have nowhere to go, which is why the drain here was a dry run.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is preferred anti-affinity the right choice for the API on a cluster that may shrink to one node?
:::
- [ ] Preferred rules are faster to evaluate
- [x] Required rules leave pods Pending when they cannot be met; preferred rules spread when possible and still run when not
- [ ] Required anti-affinity is not allowed for Deployments
:::explain
"Required" is a hard constraint. On one node, the second copy can never be placed, and rollouts stall. "Preferred"
expresses the wish without making it a failure.
:::
:::

:::step{type=recap}
You can now:

- tell involuntary from voluntary disruptions, and explain that budgets govern evictions only;
- write PodDisruptionBudgets with `minAvailable` and `maxUnavailable`, and read `ALLOWED DISRUPTIONS`;
- run a drain as a dry run, and read why it stops at a protected pod;
- set `terminationGracePeriodSeconds` with the stopping sequence in mind;
- steer scheduling with affinity, anti-affinity, taints and tolerations, and know required from preferred;
- give a workload a PriorityClass, and know that priority is fixed when a pod is created.

That completes Part 4: exposed and protected. Next, chapter 20 opens Part 5: seeing what the cluster does, with logs,
events and metrics, and the numbers that tell you something is wrong before passengers do.
:::

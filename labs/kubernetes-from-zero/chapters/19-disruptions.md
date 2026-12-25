:::step{type=story title="The kernel update at 3 am"}
Chapter 0 began with a question: the server needs a kernel update, which means a reboot, so who keeps the board running
while it reboots? On a real cluster the answer is a routine called **draining**: mark the node as closed to new pods,
move every pod off it, do the maintenance, open it again. Clusters drain nodes all the time: for upgrades, for kernel
patches, and when an autoscaler removes a node it no longer needs.

A drain is a **planned** disruption, and that is the difference that matters. A crash cannot be negotiated with. A
drain can, and Kubernetes lets each application state how much planned disruption it can bear: "never fewer than one
API copy", "never take the database down on purpose". It also lets you say where pods should run, which pods matter
most, and how long each gets to stop cleanly.

:::tip
**This chapter starts** with the board of chapter 18, with all of its doors closed but the needed ones. Did you skip chapters, or is
this a new machine? Then the page adds what is missing, in one to four minutes. Is a task of chapter 18 still open? Then put the
cluster to this start yourself: `bash /lab/setup/busboard.sh 19`. Your files in `/workspace` stay.
:::

:::mission
Protect Busboard against planned disruptions with budgets, watch a drain stop in front of the database, and give the API time for a
clean stop. Choose a node by its label, and run one pod on every node. Then make the API spread across nodes without breaking on
this one-node cluster, and give the database the highest priority in Busboard.
:::
:::

:::step{type=concept title="Evictions and budgets"}
Railways do their planned work at night, in blocks agreed in advance, and never on a line that has no other way round. A
disruption budget is that agreement, written down for each application.

:::photo{src="/lesson-images/kubernetes/night-track-maintenance.webp" alt="Railway workers in orange vests doing maintenance on tracks at night under floodlights at a station" credit="Tbatb" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AMaintenance_of_Tracks_in_TRA_Hsinchu_Station.jpg"}
Planned work at night on the tracks of Hsinchu station: disruption, by agreement.
:::

Two kinds of disruption:

| Kind | Examples | Can Kubernetes negotiate? |
|---|---|---|
| **involuntary** | a node's hardware fails, the kernel kills a process for memory, a node loses its network | no |
| **voluntary** | `kubectl drain`, a node autoscaler removing a node, an upgrade replacing nodes | yes, through **evictions** |

A voluntary disruption does not delete pods directly. It asks the API to **evict** them, one at a time, and the API may say no.
A **PodDisruptionBudget** (PDB) is how an application says no in advance. The library runs four copies of its search service,
and two of them carry the load on an ordinary day:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: search
  namespace: library
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: search
```

| Field | Means |
|---|---|
| `selector` | which pods the budget protects |
| `minAvailable` | at least this many of them must stay available (a number or a percentage) |
| `maxUnavailable` | the same from the other side: at most this many may be unavailable at once. A budget has one of the two |

This is how a drain and a budget get along. A small cluster has the nodes A and B, two API pods run on A, and their budget says
"at least one":

:::trace{title="Node A is drained. The budget: at least one API pod"}
| moment | what the drain does | API pods on A | API pods on B | may one more go? |
|---|---|---|---|---|
| 1 | closes node A for new pods | 2 ready | 0 | yes, 2 are ready |
| 2 | asks to evict the first pod: allowed | 1 ready, 1 stopping | 1 starting | no, only 1 is ready |
| 3 | asks to evict the second: refused. It asks again every 5 seconds | 1 ready | 1 starting | no |
| 4 | asks again: allowed, because the new pod is ready by now | 1 ready | 1 ready | yes, 2 are ready |
| 5 | waits until the second pod has stopped | 1 stopping | 1 ready, 1 starting | no |
| 6 | is done: node A is empty and may restart | 0 | 2 ready | yes |
:::

Nobody planned these steps. The budget and the readiness probe made the order.

What a budget does **not** cover: failures, and plain deletes. `kubectl delete pod`, a Deployment's rolling update and a
StatefulSet's update remove pods without asking. Only evictions read budgets.
:::

:::step{type=concept title="Stopping cleanly"}
When a pod is evicted or deleted, the sequence of chapter 12 runs: first the `preStop` hook, then `SIGTERM`, and whatever still
runs after the **grace period** gets `SIGKILL`. The program has to do its part: uvicorn, the API's server, stops accepting
connections at `SIGTERM`, finishes the requests in flight and exits.

The grace period counts from the very beginning, so it has to be **long enough** for the `preStop` pause and the slowest request
together, and **short enough** that a drain does not wait for ever for a stuck program. It belongs to the pod, not to a container:

```yaml
    spec:
      terminationGracePeriodSeconds: 60     # the library's importer needs up to a minute to finish its book
      containers:
        - name: import
```

Without the field it is 30 seconds. The API needs 5 seconds of pause, and its requests take well under a second, so 20 seconds
are plenty. Postgres is the opposite case: it may need longer, to write its memory to the disk. That is one reason why people, and
not scripts, stop databases.
:::

:::step{type=task task=disruption_budgets title="Your turn: budgets and a grace period" file="19-disruptions/k8s/pdb.yaml" line="1-3"}
1. Write `19-disruptions/k8s/pdb.yaml`: two PodDisruptionBudgets in `busboard`, with Busboard's label
   `app.kubernetes.io/part-of: busboard`:
   - `api`, for the pods with the component `api`: at least one of them stays available;
   - `db`, for the pods with the component `db`: none may be unavailable because of an eviction. A human decides when Postgres stops.
2. In `19-disruptions/k8s/api.yaml`, at the first TODO, give each API pod 20 seconds to stop.
3. Apply both, and look at the budgets:

```bash run
cd /workspace/19-disruptions && kubectl apply -f k8s/pdb.yaml -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard --timeout=180s | tail -1 && kubectl get pdb -n busboard
```

```text
poddisruptionbudget.policy/api created
poddisruptionbudget.policy/db created
deployment.apps/api configured
deployment "api" successfully rolled out
NAME   MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
api    1               N/A               1                     26s
db     N/A             0                 0                     26s
```

`ALLOWED DISRUPTIONS` is the budget's answer at this moment: how many of its pods may be evicted now.

The usual slips:

- **`ALLOWED DISRUPTIONS` is 0 for the API**: has it fewer ready pods than it should (`kubectl get pods -n busboard`)? Or does the
  selector match nothing? `api-canary` is a component of its own.
- **`minAvailable and maxUnavailable cannot be both set`**: one budget, one of the two.
- **A budget that can never be met**, like `minAvailable: 2` with two copies: a drain then waits for ever. For the database that is
  what we want. For everything else it blocks each upgrade of a node.

Press **Check**.
:::

:::step{type=try title="A drain that stops at the database"}
Ask for an eviction yourself, first of an API pod, then of the database. An eviction is a small object that is sent to the pod's
address `/eviction`. With `dryRun` the API server answers as always, and evicts nobody:

```bash run
for pod in $(kubectl get pods -n busboard -l app.kubernetes.io/component=api -o name | head -1 | cut -d/ -f2) db-0; do echo "== $pod"; echo '{"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": "'$pod'", "namespace": "busboard"}, "deleteOptions": {"dryRun": ["All"]}}' | kubectl create --raw /api/v1/namespaces/busboard/pods/$pod/eviction -f -; echo; done
```

```text
== api-6f74675896-7jg7j
{"kind":"Status","apiVersion":"v1","metadata":{},"status":"Success","code":201}

== db-0
Error from server (TooManyRequests): Cannot evict pod as it would violate the pod's disruption budget.
```

The API's pod may go: `Success`. One of the two may be missing, and nothing else is missing now. For `db-0` the budget says no.
`TooManyRequests` is the API's polite form of it: not now, ask again later.

Now a whole drain, again as a dry run. (A real one would stop everything here, because there is no other node to go to.) It
gives up after 12 seconds, so that you do not wait for ever:

```bash run
kubectl drain lab --ignore-daemonsets --delete-emptydir-data --dry-run=server --timeout=12s 2>&1 | grep -E "cordoned|busboard|timeout" | grep -v throttling
```

```text
node/lab cordoned (server dry run)
evicting pod busboard/feed-75c4bf494f-5snld (server dry run)
evicting pod busboard/api-canary-75784f7f66-6wjvf (server dry run)
evicting pod busboard/api-6f74675896-7jg7j (server dry run)
evicting pod busboard/web-84c45db44b-khxlg (server dry run)
evicting pod busboard/api-6f74675896-thvkm (server dry run)
evicting pod busboard/backup-now-f5846 (server dry run)
evicting pod busboard/cache-6cdbd5d755-2992q (server dry run)
evicting pod busboard/db-0 (server dry run)
evicting pod busboard/restore-kjtjp (server dry run)
evicting pod busboard/migrate-gqjff (server dry run)
error when evicting pods/"db-0" -n "busboard" (will retry after 5s): Cannot evict pod as it would violate the pod's disruption budget.
evicting pod busboard/db-0 (server dry run)
error when evicting pods/"db-0" -n "busboard" (will retry after 5s): Cannot evict pod as it would violate the pod's disruption budget.
evicting pod busboard/db-0 (server dry run)
error when evicting pods/"db-0" -n "busboard" (will retry after 5s): Cannot evict pod as it would violate the pod's disruption budget.
evicting pod busboard/db-0 (server dry run)
There are pending pods in node "lab" when an error occurred: error when evicting pods/"db-0" -n "busboard": global timeout reached: 12s
error: unable to drain node "lab" due to error: error when evicting pods/"db-0" -n "busboard": global timeout reached: 12s, continuing command...
error when evicting pods/"db-0" -n "busboard": global timeout reached: 12s
```

First the drain closes the node (`cordoned`), then it asks for the eviction of every pod, the finished Jobs included. All of them
may go, except one. For `db-0` it asks again every 5 seconds, gets the same answer each time, and gives up when its time is over,
with an error. In real life the maintenance stops here, and somebody has to decide: take a fresh backup, wait for a quiet hour, stop
Postgres on purpose (`kubectl scale statefulset/db --replicas=0`), and start the drain again. That pause is what the budget is for.

A dry run evicts nobody, so every question finds two ready API pods, and both of them get a yes. In a real drain the second one
would wait until there is a new pod on another node, as in the table above.

(Two words in the command: `--ignore-daemonsets` leaves pods alone that belong to a node and have no other place to go; you will make
one yourself in a moment. And `--delete-emptydir-data` agrees that the `emptyDir`s of evicted pods are lost. After the maintenance of a
real node, `kubectl uncordon <node>` opens it again. A dry run changes nothing, so `lab` was never closed.)

**An upgrade of the cluster is a row of drains.** Kubernetes brings out a new minor version about three times a year, and repairs only the
newest three. So every cluster has to move up regularly, always in the same order:

1. **The control plane first**, one minor version at a time: from 1.37 to 1.38, and never straight to 1.39.
2. **Then the nodes, one after the other**: drain it, give it the new kubelet or replace it by a new node, open it again. Old and new nodes
   get along in the meantime: a kubelet may be up to three minor versions older than the API server.
3. **Then the clients**, such as `kubectl`, which should be at most one minor version away from the server.

This command shows where your cluster stands:

```bash run
kubectl version; kubectl get nodes
```

```text
Client Version: v1.37.4
Kustomize Version: v5.8.1
Server Version: v1.37.4+k3s1
NAME   STATUS   ROLES           AGE   VERSION
lab    Ready    control-plane   18m   v1.37.4+k3s1
```

Here all of it is one program, k3s, so one new k3s is the whole upgrade. In a managed cluster the provider upgrades the control plane,
and drains and replaces the nodes for you. What stays your work in every cluster are the three things that make it harmless: more than one
copy, budgets as above, and files without API versions that the next release no longer serves (chapter 14).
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
| **DaemonSet** (instead of a Deployment) | one pod on every node | log collectors, parts of the network |

Each affinity rule comes in two strengths. `requiredDuringScheduling...` is a hard rule: if no node fits, the pod waits.
`preferredDuringScheduling...` is a wish, with a weight from 1 to 100: honoured when possible. The end of the name,
`...IgnoredDuringExecution`, says that a running pod is never moved when labels change later.

The library's website asks its search service on every page, so its pods would rather run in the same data centre:

```yaml
    spec:
      affinity:
        podAffinity:                                          # near these pods. Away from them: podAntiAffinity
          preferredDuringSchedulingIgnoredDuringExecution:    # a wish: a list, each with a weight
            - weight: 50
              podAffinityTerm:
                labelSelector:                                # which pods
                  matchLabels:
                    app: search
                topologyKey: topology.kubernetes.io/zone      # what counts as "the same place": here, the zone
```

`topologyKey` is the name of a **node's** label. Two nodes with the same value there are one place. Every node has the label
`kubernetes.io/hostname` with its own name, so with that key each node is a place of its own.

A hard rule has the same term, without a weight around it:

```yaml
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: search
              topologyKey: topology.kubernetes.io/zone
```
:::

:::step{type=try title="Pods that ask, and a node that pushes away" file="19-disruptions/practice/pickers.yaml" line="1-26"}
The simplest of these tools is `nodeSelector`: a list of labels that a node must have. The practice file has two such pods.
`wants-ssd` asks for a node with the label `disk: ssd`, and `wants-tape` for one with `disk: tape`:

```yaml
spec:
  nodeSelector:
    disk: ssd
  containers: ...
```

Give your node the first label, and no node the second:

```bash run
kubectl label node lab disk=ssd && kubectl apply -f /workspace/19-disruptions/practice/pickers.yaml && kubectl wait --for=condition=Ready pod/wants-ssd -n default --timeout=60s; kubectl get pods wants-ssd wants-tape -n default; kubectl describe pod wants-tape -n default | tail -1
```

```text
node/lab labeled
pod/wants-ssd created
pod/wants-tape created
pod/wants-ssd condition met
NAME         READY   STATUS    RESTARTS   AGE
wants-ssd    1/1     Running   0          7s
wants-tape   0/1     Pending   0          7s
  Warning  FailedScheduling  6s    default-scheduler  0/1 nodes are available: 1 node(s) didn't match Pod's node affinity/selector. preemption: 0/1 nodes are available: 1 Preemption is not helpful for scheduling.
```

One runs. The other is **Pending**, and will be until some node has that label. The reason stands at the end of `kubectl describe
pod`: `didn't match Pod's node affinity/selector`. Now give the node a tape drive instead of the SSD, as far as labels go:

```bash run
kubectl label node lab disk=tape --overwrite && kubectl wait --for=condition=Ready pod/wants-tape -n default --timeout=60s; kubectl get pods wants-ssd wants-tape -n default; kubectl delete -f /workspace/19-disruptions/practice/pickers.yaml --grace-period=1; kubectl label node lab disk-
```

```text
node/lab labeled
pod/wants-tape condition met
NAME         READY   STATUS    RESTARTS   AGE
wants-ssd    1/1     Running   0          12s
wants-tape   1/1     Running   0          12s
pod "wants-ssd" deleted from default namespace
pod "wants-tape" deleted from default namespace
node/lab unlabeled
```

Both run. `wants-ssd` was not sent away when its label went: the scheduler reads labels when it looks for a place, and never again.

A **taint** works the other way round: the node pushes pods away, except those with a matching **toleration**. In
`practice/visitors.yaml`, `visitor` is an ordinary pod, and `cleaner` tolerates the taint of a node under maintenance:

```yaml
spec:
  tolerations:
    - key: maintenance
      operator: Equal
      value: planned
      effect: NoSchedule
```

Taint your node, and let them knock:

```bash run
kubectl taint nodes lab maintenance=planned:NoSchedule && kubectl apply -f /workspace/19-disruptions/practice/visitors.yaml && kubectl wait --for=condition=Ready pod/cleaner -n default --timeout=60s; kubectl get pods visitor cleaner -n default; kubectl get pod visitor -n default -o jsonpath="{.status.conditions[?(@.type=='PodScheduled')].message}{'\n'}"
```

```text
node/lab tainted
pod/visitor created
pod/cleaner created
pod/cleaner condition met
NAME      READY   STATUS    RESTARTS   AGE
visitor   0/1     Pending   0          3s
cleaner   1/1     Running   0          3s
0/1 nodes are available: 1 node(s) had untolerated taint(s). preemption: 0/1 nodes are available: 1 Preemption is not helpful for scheduling.
```

`visitor` waits, and the scheduler says why: `untolerated taint(s)`. `cleaner` runs. So does the whole of Busboard:
`NoSchedule` keeps new pods away and leaves those alone that are there already. (Its stricter sister, `NoExecute`, sends running pods
away, too.) A drain closes a node in the same way: it puts a taint on it.

Take the taint away again, with a minus at its end:

```bash run
kubectl taint nodes lab maintenance=planned:NoSchedule- && kubectl wait --for=condition=Ready pod/visitor -n default --timeout=60s; kubectl get pods visitor cleaner -n default; kubectl delete -f /workspace/19-disruptions/practice/visitors.yaml --grace-period=1
```

```text
node/lab untainted
pod/visitor condition met
NAME      READY   STATUS    RESTARTS   AGE
visitor   1/1     Running   0          9s
cleaner   1/1     Running   0          9s
pod "visitor" deleted from default namespace
pod "cleaner" deleted from default namespace
```

The visitor did not have to be started again. A Pending pod waits for a node that takes it, and the scheduler tries again whenever
something changes.
:::

:::step{type=try title="One copy on every node: a DaemonSet" file="19-disruptions/practice/log-collector.yaml" line="3-41"}
Some programs belong to the node and not to an application: a log collector, a program that measures the node, a part of the
network. Every node needs exactly one of them, also a node that joins next month. No number of `replicas` says that. The object
for it is the **DaemonSet**.

`practice/log-collector.yaml` is one: a program that looks into the folder where the node keeps the logs of its containers. The
file looks like a Deployment's, with two differences. There is no `replicas`, because the number of nodes is the number of pods. And
the volume is a `hostPath`, a folder of the node itself:

```yaml
      volumes:
        - name: logs
          hostPath:
            path: /var/log/pods
```

Start it, and look at what it found. Then delete its pod, and see what happens:

```bash run
kubectl apply -f /workspace/19-disruptions/practice/log-collector.yaml && kubectl rollout status daemonset/log-collector -n default --timeout=60s; kubectl get daemonset -A; sleep 2; kubectl logs daemonset/log-collector -n default | head -4
kubectl delete pod -n default -l app=log-collector --grace-period=1; sleep 2; kubectl wait --for=condition=Ready pod -n default -l app=log-collector --timeout=60s; kubectl get pods -n default -l app=log-collector
```

```text
daemonset.apps/log-collector created
Waiting for daemon set "log-collector" rollout to finish: 0 of 1 updated pods are available...
daemon set "log-collector" successfully rolled out
NAMESPACE     NAME                     DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR   AGE
default       log-collector            1         1         1       1            1           <none>          3s
kube-system   svclb-traefik-73810695   1         1         1       1            1           <none>          3m34s
lab keeps the logs of these pods:
     10 busboard
      1 default
      5 kube-system
pod "log-collector-27hbl" deleted from default namespace
pod/log-collector-frtml condition met
NAME                  READY   STATUS    RESTARTS   AGE
log-collector-frtml   1/1     Running   0          4s
```

The collector counts the pods of each namespace that have a folder with logs on this node. (One that was deleted a moment ago can still
be among them.)

One node, so `DESIRED` is 1. On a cluster of fifty nodes the same file runs fifty pods, and the fifty-first comes by itself with the
next node. The deleted pod was back within seconds, on the same node: that is the promise of a DaemonSet, and the reason why a drain
leaves its pods alone. (The other one in the list belongs to k3s. It keeps ports 80 and 443 of the node open for Traefik, chapter 15.)

The collector lives in `default`, and not in `busboard`, for a reason that you know from chapter 17: a folder of the node is one of
the things that the level `restricted` refuses. Whoever may mount folders of the node can read much more than logs.

```bash run
kubectl delete -f /workspace/19-disruptions/practice/log-collector.yaml
```
:::

:::step{type=concept title="Who goes first"}
When there is no room for everybody, the **priority** of a pod decides. A pod with a high priority is placed first, and if no node
has room for it, the scheduler evicts pods with a lower priority to make some. That is called **preemption**.

A priority is a number with a name, in an object called **PriorityClass**. It belongs to the whole cluster, so it has no namespace.
A cluster comes with two, for its own components:

```bash run
kubectl get priorityclass
```

```text
NAME                      VALUE        GLOBAL-DEFAULT   AGE    PREEMPTIONPOLICY
system-cluster-critical   2000000000   false            3h7m   PreemptLowerPriority
system-node-critical      2000001000   false            3h7m   PreemptLowerPriority
```

Ordinary pods have priority 0. `GLOBAL-DEFAULT` would give a class to every pod that asks for none, and `PREEMPTIONPOLICY` says
whether its pods may push others out. The library's class for its nightly jobs says no to both. They go before ordinary pods in the
queue, and push nobody away:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: library-night
value: 1000
globalDefault: false
preemptionPolicy: Never        # without this line: PreemptLowerPriority
description: "Nightly imports: before ordinary pods, but they never push one out."
```

A pod asks for a class in its `spec`, beside `containers`: `priorityClassName: library-night`.
:::

:::step{type=predict title="Guess first" file="19-disruptions/k8s/api.yaml" line="30-34"}
:::question
The API gets the hard rule "never two API pods on the same node", and this cluster has one node. What does the rolling update do?
:::
- [ ] It stops one old pod, and then has only one copy left
- [ ] It ignores the rule, because no node can follow it
- [x] It waits: the new pod stays Pending, the old ones serve
:::explain
The first new pod finds no node, because the only one has API pods already. Chapter 12's settings do the rest: no old pod goes
before a new one is available.
:::
:::

:::step{type=task task=scheduling title="Your turn: spread, priority, and a message" file="19-disruptions/k8s/api.yaml" line="30-34"}
The two API pods should run on two nodes, so that one broken machine takes only one of them. First see what the hard rule does here:

```bash run
kubectl patch deployment api -n busboard -p '{"spec":{"template":{"spec":{"affinity":{"podAntiAffinity":{"requiredDuringSchedulingIgnoredDuringExecution":[{"labelSelector":{"matchLabels":{"app.kubernetes.io/component":"api"}},"topologyKey":"kubernetes.io/hostname"}]}}}}}}'; sleep 15; kubectl get pods -n busboard -l app.kubernetes.io/component=api; kubectl get events -n busboard --field-selector reason=FailedScheduling -o jsonpath='{range .items[*]}{.message}{"\n"}{end}' | tail -1
```

1. The last line is the scheduler's reason. Copy it into `19-disruptions/answers.txt`, after `failed_scheduling:`. You will read
   such lines often.
2. Take the experiment back, as in chapter 12. The patch is not in any file, so `kubectl apply` would not remove it:

```bash run
kubectl rollout undo deployment/api -n busboard && kubectl rollout status deployment/api -n busboard --timeout=120s | tail -1
```

```text
Warning: resource deployments/api was previously managed with 'kubectl apply'. Rolling back will not update the kubectl.kubernetes.io/last-applied-configuration annotation, which may cause unexpected behavior on future 'kubectl apply' operations. Consider using 'kubectl apply' with your previous configuration file instead.
deployment.apps/api rolled back
deployment "api" successfully rolled out
```

   (The warning says what chapter 12 said: `undo` changes the cluster, and not your files.)

3. In `19-disruptions/k8s/api.yaml`, at the second TODO, write the same rule as a **wish**: rather no two API pods (component `api`)
   on one node, with the highest weight, 100.
4. In `19-disruptions/k8s/priority.yaml`, write a PriorityClass `busboard-critical` with the value 1000000. It is nobody's default,
   and its pods may push others out. In `db.yaml`, let the database ask for it.
5. Apply and wait:

```bash run
cd /workspace/19-disruptions && kubectl apply -f k8s/priority.yaml && kubectl apply -f k8s/api.yaml -f k8s/db.yaml && kubectl rollout status deployment/api -n busboard --timeout=180s | tail -1 && kubectl rollout status statefulset/db -n busboard --timeout=180s | tail -1 && kubectl get pod db-0 -n busboard -o jsonpath="{.spec.priorityClassName} {.spec.priority}{'\n'}"
```

```text
priorityclass.scheduling.k8s.io/busboard-critical created
deployment.apps/api configured
service/db unchanged
statefulset.apps/db configured
deployment "api" successfully rolled out
partitioned roll out complete: 1 new pods have been updated...
busboard-critical 1000000
```

On this one node both API pods run side by side, because a wish does not block anything. On three nodes the scheduler would spread
them. And look at what the database just did: it restarted, although its budget says "never". An update is not an eviction. A pod
gets its priority when it is made, so the restart was needed.

The usual slips:

- **`no PriorityClass with name busboard-critical was found`**: the class has to exist before a pod asks for it. Apply
  `priority.yaml` first.
- **`may not be changed in an update`**, or `field is immutable`: a PriorityClass keeps its value and its policy for good. Delete it with
  `kubectl delete priorityclass busboard-critical`, and apply the corrected file. If the database runs with the old number already, make
  its pod anew: `kubectl rollout restart statefulset/db -n busboard`.
- **An API pod stays Pending**: the hard rule is still there. Run the `undo` of point 2.
- **`unknown field "...preferredDuringSchedulingIgnoredDuringExecution[0].labelSelector"`**: in a wish, the selector and the
  `topologyKey` stand one level deeper, in `podAffinityTerm`.

Press **Check**.
:::

:::step{type=history title="From pets on servers to drains"}
`kubectl drain` and `cordon` came with Kubernetes **1.2** (March 2016). The first drains simply deleted the pods. The Eviction API and
**PodDisruptionBudgets** followed in the same year, and since **1.5** (December 2016) `kubectl drain` asks for evictions, so that a budget
counts. Budgets became stable as `policy/v1` in **1.21** (2021). **Pod priority and preemption** became stable in **1.14** (2019); before
them, a cluster full of low-value batch jobs could leave an important service with nowhere to start.

These pieces exist because of how large fleets are run. Google's Borg paper (2015) showed that a large share of task evictions
were not failures at all but planned: machines taken out for upgrades, and higher-priority work preempting lower. A
system that runs on many machines must treat moving work as normal, and let each application say how much movement it
can bear. That is exactly what a PDB is.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A node is drained. The API has two pods there, and a budget with `minAvailable: 1`. What happens to them?
:::
- [x] One goes; the other waits until a new one is ready elsewhere
- [ ] Both go at once, because the drain has marked the node closed
- [ ] Neither goes: a budget keeps its pods on the node they are on
:::explain
The budget allows one disruption at a time. As soon as the replacement is ready on another node, the next eviction is allowed. On
a cluster with one node, the replacement has nowhere to go. That is why the drain in this chapter was a dry run.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The database has a budget of `maxUnavailable: 0`. Which of these still restarts it?
:::
- [ ] An autoscaler that wants to remove its node, since it has few pods
- [x] A new version of its StatefulSet: an update does not ask the budget
- [ ] A drain of its node, as soon as its timeout is over
:::explain
Budgets answer evictions, and nothing else. Autoscalers and drains evict, so they stop here. An update deletes the pod and makes
a new one, and so does `kubectl delete pod`.
:::
:::

:::step{type=recap}
You can now:

- tell involuntary from voluntary disruptions, and explain that budgets govern evictions only;
- write PodDisruptionBudgets with `minAvailable` and `maxUnavailable`, and read `ALLOWED DISRUPTIONS`;
- run a drain as a dry run, and read why it stops at a protected pod;
- set `terminationGracePeriodSeconds` with the stopping sequence in mind;
- say how a cluster is upgraded: the control plane first, then drained nodes one by one, one minor version at a time;
- steer scheduling with node labels and `nodeSelector`, affinity and anti-affinity, taints and tolerations, and know required from
  preferred;
- run one pod on every node with a DaemonSet;
- give a workload a PriorityClass, and know that priority is fixed when a pod is created.

That completes Part 4: exposed and protected. Next, chapter 20 opens Part 5: seeing what the cluster does, with logs,
events and metrics, and the numbers that tell you something is wrong before passengers do.
:::

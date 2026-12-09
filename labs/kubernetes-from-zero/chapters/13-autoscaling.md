:::step{type=story title="Diwali evening at Railway Station"}
On festival evenings, half of Varunpur wants a bus at the same hour. Every screen at every stop asks the API every
three seconds, passengers refresh the board on their phones, and the load on Busboard's API can be ten times a quiet
Tuesday. Two copies are plenty on a Tuesday. On Diwali they are not.

Someone could watch a dashboard and run `kubectl scale` at six in the evening and again at eleven. Or the cluster can
do it: measure how hard the API is working, add copies when it is working too hard, and remove them when the crowd
goes home. That is the **HorizontalPodAutoscaler** (HPA), and the measurement it uses is the request you set in
chapter 11.

:::mission
Give the API an autoscaler between two and four copies, make a crowd and watch it scale out and back, and see why an
autoscaler without CPU requests can measure nothing.
:::
:::

:::step{type=concept title="How the HPA decides"}
Mumbai's suburban railway runs extra trains at the peak and fewer at night: capacity follows the crowd, not the clock alone. An autoscaler does that for a Deployment, by measuring how hard each copy works.

:::photo{src="/lesson-images/kubernetes/rush-hour-crowd.webp" alt="A dense crowd of commuters pouring down a staircase onto a railway platform in Mumbai, photographed in black and white" credit="Rajarshi MITRA from Mumbai, India" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3AThe_flood_gates_have_opened%21_%2815152032129%29.jpg"}
Rush hour at a Mumbai suburban station: capacity has to follow the crowd.
:::

Every 15 seconds the HPA controller asks metrics-server for the CPU use of each of the API's pods, and compares it
with each pod's **CPU request**:

```text
utilization = actual CPU used / CPU requested         (averaged over the pods)
desired copies = ceil( current copies x utilization / target )
```

With a request of `50m` and a target of 60%, the HPA aims at each pod using about 30 millicores. If two pods each use
143m (286% of their request), it wants `ceil(2 x 286 / 60) = 10` copies, and settles for `maxReplicas`. It ignores
differences under 10% (the tolerance), so it does not flap on noise.

| Field | Busboard's value | Means |
|---|---|---|
| `scaleTargetRef` | Deployment `api` | what to scale: anything with a `replicas` field |
| `minReplicas`, `maxReplicas` | 2, 4 | the floor (resilience) and the ceiling (cost, and this machine's 2 GB) |
| `metrics` | CPU, 60% average utilization | what to measure, and the target |
| `behavior.scaleDown.stabilizationWindowSeconds` | 30 | before scaling down, use the highest recommendation of the last 30 s |

Scaling **up** happens at once. Scaling **down** waits out the stabilization window, five minutes by default, so a
short lull does not remove copies that the next wave needs. Busboard's window is 30 seconds so that you can watch it in
a lesson; in production, the default is a sensible start.

The utilization is measured **against the request**. That is why chapter 11 had to come first: without a CPU request,
there is nothing to divide by.
:::

:::step{type=task task=api_hpa title="Your turn: an autoscaler for the API" file="13-autoscaling/k8s/hpa.yaml" line="1-3"}
1. Fill `13-autoscaling/k8s/hpa.yaml` with a `HorizontalPodAutoscaler` named `api` in `busboard`, with Busboard's
   labels, `apiVersion: autoscaling/v2`:

```yaml
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 30
```

2. Apply it and look:

```bash run
cd /workspace/13-autoscaling && kubectl apply -f k8s/hpa.yaml && kubectl get hpa api -n busboard
```

```text
horizontalpodautoscaler.autoscaling/api created
NAME   REFERENCE        TARGETS       MINPODS   MAXPODS   REPLICAS   AGE
api    Deployment/api   cpu: 4%/60%   2         4         2          0s
```

`cpu: 4%/60%`: the two API pods use 4% of the CPU they request (about 2 millicores each, as `kubectl top` showed in
chapter 11), against a target of 60%. Nothing to do.

From now on the HPA owns `replicas`. If you apply `api.yaml` with `replicas: 2` while the HPA has scaled to four,
apply sets it back to two and the HPA scales up again a moment later: a tug of war. Teams with an HPA usually leave
`replicas` out of the Deployment's file after its first creation.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
Two pods use 286% of their CPU request, the target is 60%, and `maxReplicas` is 4. How many copies does the HPA ask
for?
:::
- [ ] 3: one more than now
- [ ] 10: ceil(2 x 286 / 60)
- [x] 4: the formula gives 10, capped at maxReplicas
:::explain
The formula is computed, then clamped between minReplicas and maxReplicas. The ceiling protects the budget, and on this
machine the memory.
:::
:::

:::step{type=try title="A crowd at the stops"}
`13-autoscaling/load.yaml` is a Job of two pods that ask the API for arrivals as fast as they can, for two minutes.
Start it and sample the HPA every 15 seconds for four minutes:

```bash run
cd /workspace/13-autoscaling && kubectl apply -f load.yaml && s=$(date +%s) && for i in $(seq 16); do sleep 15; printf "%4ss  " $(( $(date +%s) - s )); kubectl get hpa api -n busboard --no-headers | awk '{print $3, $4, "replicas", $7}'; done
```

```text
job.batch/load created
  15s  cpu: 4%/60% replicas 2
  30s  cpu: 286%/60% replicas 2
  45s  cpu: 758%/60% replicas 4
  60s  cpu: 450%/60% replicas 4
  75s  cpu: 450%/60% replicas 4
  90s  cpu: 450%/60% replicas 4
 105s  cpu: 454%/60% replicas 4
 120s  cpu: 450%/60% replicas 4
 135s  cpu: 455%/60% replicas 4
 150s  cpu: 283%/60% replicas 4
 165s  cpu: 4%/60% replicas 4
 180s  cpu: 4%/60% replicas 4
 195s  cpu: 4%/60% replicas 2
 210s  cpu: 4%/60% replicas 2
 225s  cpu: 4%/60% replicas 2
 240s  cpu: 4%/60% replicas 2
```

Read it as a story:

- **15 s**: metrics-server has not sampled the crowd yet (it measures over windows of about 15 seconds).
- **30 s**: 286%, and the HPA asks for more; **45 s**: four copies (the reading of 758% was taken while the new pods
  were still starting and the old two carried everything).
- **60 to 135 s**: pinned at the ceiling, still 450% each. Four copies are not enough for this crowd; the ceiling,
  not the load, decides. On a real cluster you would raise `maxReplicas`, if the nodes and the budget allow.
- **165 s**: the crowd is gone (the Job ran 120 seconds), use drops to 4%, and the HPA **waits**: four copies for
  another 30 seconds, the stabilization window.
- **195 s**: back to two.

The HPA's own account:

```bash run
kubectl describe hpa api -n busboard | sed -n "/^Events:/,\$p" | tail -2 | cut -c1-140
```

```text
  Normal  SuccessfulRescale  3m45s  horizontal-pod-autoscaler  New size: 4; reason: cpu resource utilization (percentage of request) above t
  Normal  SuccessfulRescale  75s    horizontal-pod-autoscaler  New size: 2; reason: All metrics below target
```

"Percentage of request", in the event itself. Scaling also respected everything else in this course: each new pod had
to pass its readiness probe before getting traffic (chapter 9), and the extra copies fitted inside the namespace's
quota (chapter 11), which is why the crowd's pods carry small resource limits of their own.
:::

:::step{type=concept title="An autoscaler that sees nothing"}
What happens without CPU requests? In the `default` namespace there is no LimitRange to fill them in. A Deployment
with no requests and an HPA for it:

```bash run
kubectl create deployment norequest -n default --image=busybox:1.37 -- sleep 3600; kubectl autoscale deployment norequest -n default --min=1 --max=3 --cpu=50%; sleep 45; kubectl get hpa norequest -n default
```

```text
deployment.apps/norequest created
horizontalpodautoscaler.autoscaling/norequest autoscaled
NAME        REFERENCE              TARGETS              MINPODS   MAXPODS   REPLICAS   AGE
norequest   Deployment/norequest   cpu: <unknown>/50%   1         3         1          45s
```

`<unknown>`, for ever. Its events, once metrics arrive, say exactly why:

```text
FailedGetResourceMetric: failed to get cpu utilization: missing request for cpu in container busybox of Pod norequest-56f77559f8-bm2km
```

An HPA showing `<unknown>` is the single most common autoscaling question; the answer is almost always this one (or
metrics-server missing). Clean up:

```bash run
kubectl delete hpa norequest -n default; kubectl delete deployment norequest -n default
```
:::

:::step{type=task task=scale_under_load title="Your turn: more copies under a crowd" file="13-autoscaling/load.yaml" line="1-26"}
Check makes its own crowd, like `load.yaml` (two pods, up to two minutes), samples the HPA every two seconds, and
passes as soon as it asks for more than two copies. Then it removes the crowd; the HPA scales back down by itself about
a minute later.

If you started `load.yaml` yourself a moment ago, let it finish first (or `kubectl delete job load -n busboard`), so
the check's crowd is the one that counts.

Press **Check**.
:::

:::step{type=concept title="Beyond CPU"}
CPU is the easiest signal and often the wrong one. A service that waits on a database uses little CPU while users
queue; a worker that reads a queue should scale with the queue, not with its CPU. Surveys of autoscaling in practice
keep finding that most HPAs use only CPU or memory, the defaults, rather than the signal that matches their work.

| Scale on | How |
|---|---|
| CPU or memory | `type: Resource`, as here |
| a metric of the pods (requests per second, queue length per worker) | `type: Pods` or `type: Object`, from a custom metrics adapter (often Prometheus Adapter) |
| something outside the cluster (a cloud queue, a Kafka topic) | `type: External`, or **KEDA**, a CNCF project built for event-driven scaling, including to zero |
| the size of each pod, not their number | the **Vertical Pod Autoscaler**, which recommends (or sets, with in-place resize from chapter 11) requests |
| the number of nodes | the **Cluster Autoscaler** or Karpenter on clouds: when pods are Pending for lack of room (chapter 10), add a node |

Kubernetes 1.37 also turned on, as a beta, an HPA that may scale a Deployment down to **zero** copies when its metric
allows, for workers that can sleep completely.
:::

:::step{type=history title="From CPU only to behaviors"}
The HPA arrived in Kubernetes **1.1** (2015) and could scale on one thing: CPU. Custom and external metrics followed as
the `autoscaling/v2` API matured, the `behavior` field (stabilization windows and rate policies such as "at most 4
pods a minute") arrived in 1.18 (2020), and `autoscaling/v2` became stable in **1.23** (December 2021).

Around it grew an ecosystem. **KEDA** (Kubernetes Event-driven Autoscaling) was started in 2019 by Microsoft and Red
Hat and graduated in the CNCF in 2023. The Vertical Pod Autoscaler has lived in the Kubernetes autoscaler project for
years, and in-place resize (2025) finally let it work without restarting pods. And node autoscaling, the other half of
the story, went from the Cluster Autoscaler's node groups to AWS's Karpenter (2021), which picks machine types per
batch of Pending pods.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An HPA's TARGETS column shows `cpu: <unknown>/60%`. What is the usual cause?
:::
- [ ] The pods are idle
- [x] The pods' containers have no CPU request (or metrics-server is missing), so utilization cannot be computed
- [ ] maxReplicas is too low
:::explain
Utilization is a percentage of the request. No request, no percentage. The HPA's events say "missing request for cpu".
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The crowd left, CPU is at 4%, and the API still runs four copies. Why?
:::
- [ ] The HPA is broken
- [x] Scale-down waits out the stabilization window (30 s here, 5 minutes by default) before removing copies
- [ ] The HPA never scales down below its maximum
:::explain
Scale-up is immediate; scale-down is deliberately slow, so a short lull does not remove copies the next wave needs.
:::
:::

:::step{type=recap}
You can now:

- explain how the HPA decides: utilization as a percentage of the request, the formula, the tolerance, the min and
  max;
- write an `autoscaling/v2` HPA with a CPU target and a scale-down stabilization window;
- read a scaling run: the lag of metrics, the ceiling, the window before scaling down;
- diagnose `<unknown>` (missing requests);
- avoid fighting the HPA with `replicas` in the Deployment's file;
- name the other autoscalers: custom and external metrics, KEDA, the Vertical Pod Autoscaler, node autoscalers.

Next, chapter 14: Jobs and CronJobs. A nightly backup of Busboard's database, and the only proof that a backup works:
restoring it.
:::

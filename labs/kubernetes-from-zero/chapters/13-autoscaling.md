:::step{type=story title="Diwali evening at Railway Station"}
On festival evenings, half of Varunpur wants a bus at the same hour. Every screen at every stop asks the API every
three seconds, passengers refresh the board on their phones, and the load on Busboard's API can be ten times a quiet
Tuesday. Two copies are plenty on a Tuesday. On Diwali they are not.

Someone could watch a dashboard and run `kubectl scale` at six in the evening and again at eleven. Or the cluster can
do it: measure how hard the API is working, add copies when it is working too hard, and remove them when the crowd
goes home. That is the **HorizontalPodAutoscaler** (HPA), and the measurement it uses is the request you set in
chapter 11.

:::tip
**This chapter starts** with Busboard as chapter 12 left it: two copies of API 1.2.0, each with a request of 50m CPU. Did you skip
chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of chapter 12 still open? Then
put the cluster to this start yourself: `bash /lab/setup/busboard.sh 13`. Your files in `/workspace` stay.
:::

:::mission
Give the API an autoscaler between two and four copies, make a crowd and watch it scale out and back, and see why an
autoscaler without CPU requests can measure nothing.
:::
:::

:::step{type=concept title="How the HPA decides"}
Mumbai's suburban railway runs extra trains at the peak and fewer at night: capacity follows the crowd. An autoscaler does
that for a Deployment, by measuring how hard each copy works.

:::photo{src="/lesson-images/kubernetes/rush-hour-crowd.webp" alt="A dense crowd of commuters pouring down a staircase onto a railway platform in Mumbai, photographed in black and white" credit="Rajarshi MITRA from Mumbai, India" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3AThe_flood_gates_have_opened%21_%2815152032129%29.jpg"}
Rush hour at a Mumbai suburban station: capacity has to follow the crowd.
:::

Every 15 seconds the HPA controller asks metrics-server for the CPU use of each of the API's pods, and compares it
with each pod's **CPU request**:

```text
utilization = actual CPU used / CPU requested         (averaged over the pods)
desired copies = ceil( current copies x utilization / target )
```

(`ceil` rounds up to the next whole number.) With a request of `50m` and a target of 60%, the HPA aims at each pod using
about 30 millicores. Three examples:

| Two copies use | utilization | the formula | the HPA asks for |
|---|---|---|---|
| 2m each | 4% | ceil(2 x 4 / 60) = 1 | 2, the minimum |
| 40m each | 80% | ceil(2 x 80 / 60) = 3 | 3 |
| 31m each | 62% | ceil(2 x 62 / 60) = 3 | 2: a difference under 10% (the **tolerance**) is ignored |

Without the tolerance it would add and remove a copy all day long because of a few millicores.

An autoscaler is an object of its own. This one belongs to the library's search service:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: search
  namespace: library
spec:
  scaleTargetRef:                 # whom to scale
    apiVersion: apps/v1
    kind: Deployment
    name: search
  minReplicas: 4
  maxReplicas: 20
  metrics:                        # a list: what to look at
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization       # in percent of the request
          averageUtilization: 75
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 600
```

| Field | Means |
|---|---|
| `scaleTargetRef` | what to scale: anything with a `replicas` field |
| `minReplicas`, `maxReplicas` | the floor (enough copies when one of them fails) and the ceiling (the cost) |
| `metrics` | what to measure, and the target |
| `behavior.scaleDown.stabilizationWindowSeconds` | before it removes copies, the HPA looks back this far and takes the highest number it wanted in that time |

Scaling **up** happens at once. Scaling **down** waits out that window, five minutes when you say nothing, so a short lull
does not remove copies that the next wave needs. Busboard's window will be 30 seconds, so that you can watch it in a lesson;
in production, the five minutes are a sensible start.

The utilization is measured **against the request**. That is why chapter 11 had to come first: without a CPU request,
there is nothing to divide by.
:::

:::step{type=task task=api_hpa title="Your turn: an autoscaler for the API" file="13-autoscaling/k8s/hpa.yaml" line="1-3"}
1. Write `13-autoscaling/k8s/hpa.yaml`: an autoscaler named `api` in the namespace `busboard`, with Busboard's two labels, for
   the Deployment `api`. It keeps between 2 and 4 copies (this machine has 2 GB), aims at 60% of the CPU that each copy
   requests, and looks back 30 seconds before it removes copies.
2. Apply it, and wait for its first reading:

```bash run
cd /workspace/13-autoscaling && kubectl apply -f k8s/hpa.yaml && kubectl get hpa api -n busboard && sleep 20 && kubectl get hpa api -n busboard
```

```text
horizontalpodautoscaler.autoscaling/api created
NAME   REFERENCE        TARGETS       MINPODS   MAXPODS   REPLICAS   AGE
api    Deployment/api   cpu: 6%/60%   2         4         2          1s
NAME   REFERENCE        TARGETS       MINPODS   MAXPODS   REPLICAS   AGE
api    Deployment/api   cpu: 6%/60%   2         4         2          21s
```

`TARGETS` shows what is measured and what is wanted: the API uses 6% of the CPU that it requests, and the target is 60%. Two
copies are the minimum, so nothing happens. (`<unknown>` in the first seconds is normal: the autoscaler looks every 15 seconds.)

**Who owns `replicas` now?** The autoscaler decides how many copies there are, and writes its number into the Deployment's
`replicas`. Your file says something about `replicas`, too. If you apply it with `replicas: 2` while the autoscaler has gone
to four, apply puts two back, and the autoscaler corrects it at its next look: for some seconds, the crowd has half of its
copies. So with an autoscaler, the line `replicas` should not stand in the file at all. Busboard's files keep it at 2, the
autoscaler's minimum, where it does no harm in a quiet hour; the Helm chart of chapter 22 does it properly, and writes the
line only when there is no autoscaler. (Taking the line out of a file that was applied with it has a catch: apply then
removes the field, and the API server fills in its default, one copy.)

The usual slips:

- **`unknown field "spec.targetCPUUtilizationPercentage"`**: that is the older API, `autoscaling/v1`. `autoscaling/v2` has the
  list `metrics`.
- **`cpu: <unknown>/60%` that does not go away**: are there two autoscalers for the API, one of them from a try under another name?
  `kubectl get hpa -n busboard` lists them. The cluster lets neither of the two work, so delete the wrong one. The other cause, a missing
  request, is the subject of the step "An autoscaler that sees nothing", further down.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
Two pods use 286% of their CPU request, the target is 60%, and `maxReplicas` is 4. How many copies does the HPA ask for?
:::
- [ ] 3: it adds one copy at a time, and then looks again
- [x] 4: the formula wants more, and the maximum cuts it
- [ ] 10: the formula decides, and the maximum is advice
:::explain
The formula says ceil(2 x 286 / 60) = 10. The result is then kept between `minReplicas` and `maxReplicas`. The ceiling
protects the budget, and on this machine the memory.
:::
:::

:::step{type=try title="A crowd at the stops"}
`13-autoscaling/load.yaml` is a Job of two pods that ask the API for arrivals as fast as they can, for two minutes.
Start it, and look at the HPA every 15 seconds for three and a half minutes. (You can read on meanwhile.)

```bash run
cd /workspace/13-autoscaling && kubectl apply -f load.yaml && s=$(date +%s) && for i in $(seq 14); do sleep 15; printf "%4ss  " $(( $(date +%s) - s )); kubectl get hpa api -n busboard --no-headers | awk '{print $3, $4, "replicas", $7}'; done
```

```text
job.batch/load created
  15s  cpu: 7%/60% replicas 2
  30s  cpu: 333%/60% replicas 2
  46s  cpu: 722%/60% replicas 4
  61s  cpu: 501%/60% replicas 4
  76s  cpu: 386%/60% replicas 4
  91s  cpu: 360%/60% replicas 4
 106s  cpu: 312%/60% replicas 4
 121s  cpu: 411%/60% replicas 4
 136s  cpu: 411%/60% replicas 4
 151s  cpu: 131%/60% replicas 4
 166s  cpu: 6%/60% replicas 4
 181s  cpu: 6%/60% replicas 4
 196s  cpu: 6%/60% replicas 2
 211s  cpu: 6%/60% replicas 2
```

Read it as a story:

- **After 30 seconds** the API uses more than three times what it requests. The formula says ceil(2 x 333 / 60) = 12
  copies; the maximum makes it 4, and at the next look they are there.
- **For two minutes** the four copies work far above the target. The autoscaler would like more, and may not have them. The
  numbers jump, because each look sees only the last few seconds.
- **After about 130 seconds** the crowd goes home. The measurements follow a little later: 411%, then 131%, then 6%.
- **At 196 seconds**, when it has wanted no more than two copies for 30 seconds, it goes back to two.

Your numbers will differ, and on the way back it may stop at three copies for a moment. The order of things stays the same.

The HPA's own account:

```bash run
kubectl describe hpa api -n busboard | grep SuccessfulRescale | cut -c1-160
```

```text
  Normal   SuccessfulRescale             3m6s   horizontal-pod-autoscaler  New size: 4; reason: cpu resource utilization (percentage of request) above target
  Normal   SuccessfulRescale             36s    horizontal-pod-autoscaler  New size: 2; reason: All metrics below target
```

"Percentage of request", in the event itself. The new copies had to respect everything else in this course: each had to pass
its readiness probe before it got a request (chapter 9), and all of them had to fit inside the namespace's quota (chapter
11). That is why the crowd's pods in `load.yaml` have small requests and limits of their own.
:::

:::step{type=concept title="An autoscaler that sees nothing"}
What happens without CPU requests? The namespace `default` has no LimitRange that would fill them in. Here is a Deployment
that requests nothing. A new pod is not measured at once, so ask for its numbers a few times:

```bash run
kubectl create deployment norequest -n default --image=busybox:1.37 -- sleep 3600; for i in $(seq 7); do sleep 10; kubectl top pod -n default -l app=norequest --no-headers 2>&1 | tail -1; done
```

```text
deployment.apps/norequest created
error: metrics not available yet
norequest-56f77559f8-fdb5x   3m    3Mi
norequest-56f77559f8-fdb5x   0m    3Mi
norequest-56f77559f8-fdb5x   0m    3Mi
norequest-56f77559f8-fdb5x   0m    3Mi
norequest-56f77559f8-fdb5x   0m    3Mi
norequest-56f77559f8-fdb5x   0m    3Mi
```

Now it is measured. Give it an autoscaler (`kubectl autoscale` makes one without a file):

```bash run
kubectl autoscale deployment norequest -n default --min=1 --max=3 --cpu=50%; echo "waiting for two looks of the autoscaler..."; sleep 25; kubectl get hpa norequest -n default
```

```text
horizontalpodautoscaler.autoscaling/norequest autoscaled
waiting for two looks of the autoscaler...
NAME        REFERENCE              TARGETS              MINPODS   MAXPODS   REPLICAS   AGE
norequest   Deployment/norequest   cpu: <unknown>/50%   1         3         1          25s
```

`<unknown>`, and it stays so. Its events say why:

```bash run
kubectl events -n default --for hpa/norequest --types=Warning
```

```text
LAST SEEN           TYPE      REASON                         OBJECT                              MESSAGE
11s (x2 over 26s)   Warning   FailedGetResourceMetric        HorizontalPodAutoscaler/norequest   failed to get cpu utilization: missing request for cpu in container busybox of Pod norequest-56f77559f8-fdb5x
11s (x2 over 26s)   Warning   FailedComputeMetricsReplicas   HorizontalPodAutoscaler/norequest   invalid metrics (1 invalid out of 1), first error is: failed to get cpu resource metric value: failed to get cpu utilization: missing request for cpu in container busybox of Pod norequest-56f77559f8-fdb5x
```

`missing request for cpu in container busybox`: the autoscaler knows what the container uses, and there is no request to compare it
with. No request, no percentage, no decision.

An HPA that shows `<unknown>` is probably the most common autoscaling question there is. The answer is nearly always this one
(or a cluster without metrics-server). Clean up:

```bash run
kubectl delete hpa norequest -n default; kubectl delete deployment norequest -n default
```

```text
horizontalpodautoscaler.autoscaling "norequest" deleted from default namespace
deployment.apps "norequest" deleted from default namespace
```
:::

:::step{type=task task=scale_under_load title="Your turn: more copies under a crowd" file="13-autoscaling/load.yaml" line="1-26"}
Now watch it live, while someone else brings the crowd. Check does: it sends two pods like those of `load.yaml`, for at most
two minutes, looks at your autoscaler every two seconds, and passes as soon as it asks for more than two copies.

1. Is your own crowd still there? `kubectl get job load -n busboard` tells you. Let it finish, or take it away with
   `kubectl delete job load -n busboard`.
2. Say it before you see it: what will `TARGETS` show at its highest, and how long will it take until there are four copies?
   Your own run above has the numbers.
3. Leave this running in the terminal, and stop it with Ctrl+C when you have seen enough:

```bash
kubectl get hpa api -n busboard -w
```

`-w` stands for "watch": kubectl prints a new line each time the object changes.

4. Press **Check** while it runs. When Check is done it removes its crowd, and about a minute later the autoscaler goes back to
   two copies by itself.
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

Since Kubernetes 1.37 an HPA may also go down to **zero** copies (`minReplicas: 0`, a beta feature), for workers that can sleep
completely. That needs a metric from outside the pods, such as the length of a queue: a pod that does not exist has no CPU
use to measure.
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
The TARGETS column of an HPA shows `cpu: <unknown>/60%`, and it stays so. What is the usual cause?
:::
- [ ] The pods are idle, so there is no use of CPU to report
- [ ] The maximum is reached, so the autoscaler stopped looking
- [x] The containers request no CPU, so there is no percentage
:::explain
Utilization is a percentage of the request: no request, no percentage. The HPA's events say "missing request for cpu". Idle
pods would show a low number, not `<unknown>`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The crowd left ten seconds ago, the CPU is at 4%, and the API still runs four copies. Why?
:::
- [x] The HPA waits before it removes copies, in case of a new wave
- [ ] The HPA keeps the highest number of copies it has ever needed
- [ ] The HPA asks a person before it takes a running copy away
:::explain
Scaling up is immediate. Scaling down waits out the stabilization window (30 seconds here, five minutes by default), so a
short lull does not remove copies that the next wave needs.
:::
:::

:::step{type=recap}
You can now:

- explain how the HPA decides: utilization as a percentage of the request, the formula, the tolerance, the min and
  max;
- write an `autoscaling/v2` HPA with a CPU target and a scale-down stabilization window;
- read a scaling run: the lag of metrics, the ceiling, the window before scaling down;
- diagnose `<unknown>` (missing requests);
- say why `replicas` in the Deployment's file gets in the autoscaler's way;
- name the other autoscalers: custom and external metrics, KEDA, the Vertical Pod Autoscaler, node autoscalers.

Next, chapter 14: Jobs and CronJobs. A nightly backup of Busboard's database, and the only proof that a backup works:
restoring it.
:::

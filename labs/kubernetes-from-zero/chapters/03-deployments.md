:::step{type=story title="A pod is not a service"}
In chapter 0 you deleted `api-solo`, and nothing brought it back. That is fine for an experiment and fatal for a bus
board. Pods die for many reasons that have nothing to do with your code: the node they run on is rebooted for a kernel
update, runs out of memory, or is removed by the cloud provider at three in the morning. A pod never moves to another
node; once it is gone, it is gone.

So nobody runs a production program as a bare pod. You describe **how many copies** you want and **what each copy
looks like**, and a controller makes new pods whenever there are too few. For programs like Busboard's API, which can
run as many identical copies, that object is a **Deployment**.

:::tip
**This chapter starts** with the pods `api-solo` and `feed-proto` and the finished job `seed-once` in the namespace `busboard`, as
chapter 2 left them. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a
task of chapter 2 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 3`. Your files in
`/workspace` stay.
:::

:::mission
Turn the API into a Deployment of three copies, follow the chain from Deployment to pod, delete pods and watch them
come back, take a pod out of service without killing it, and change the number of copies the right way.
:::
:::

:::step{type=concept title="Deployment, ReplicaSet, pod"}
A Deployment manages pods through a middle object, a **ReplicaSet**:

| Object | Its job |
|---|---|
| **Deployment** | holds the pod template and the number of copies; on a change of template it makes a new ReplicaSet and moves the copies over gradually (chapter 12) |
| **ReplicaSet** | keeps exactly N pods matching its selector alive: too few, it makes more; too many, it deletes some |
| **Pod** | one copy, made from the template |

A Deployment's `spec` says how many copies, which pods count as its own, and what each copy looks like. This one is for
the search program of a public library's website:

```yaml
spec:
  replicas: 4                       # how many copies
  revisionHistoryLimit: 3           # how many old versions to keep (10 if you say nothing)
  selector:
    matchLabels:                    # which pods count as mine
      app.kubernetes.io/part-of: library
      app.kubernetes.io/component: search
  template:                         # what each copy looks like: a pod, without apiVersion and kind
    metadata:
      labels:                       # every copy gets these labels...
        app.kubernetes.io/part-of: library
        app.kubernetes.io/component: search
    spec:
      containers: [...]
```

The **selector** is how the ReplicaSet counts. It **watches** the API server (a long-lived request that is told
about every change, the resourceVersion mechanism of chapter 1) for pods carrying these labels, and each time
something changes it compares the count with `replicas`. So the template's labels **must** include the selector's, or the
ReplicaSet would make pods it cannot see and make more for ever. The API server refuses that mistake outright.

Deployments live in the API group `apps`, as chapter 1's list of kinds says: `apiVersion: apps/v1`.
:::

:::step{type=try title="Apply the file as it is"}
`03-deployments/k8s/api.yaml` has its selector still to fill in. Apply it anyway:

```bash run
cd /workspace/03-deployments && kubectl apply -f k8s/api.yaml
```

```text
The Deployment "api" is invalid: spec.selector: Invalid value: {}: empty selector is invalid for deployment
```

The API server checks every object before storing it, so a Deployment that could never work is never stored.
Validation messages always name the field (`spec.selector`), the value it saw (`{}`) and the rule. Read them to the
end; they usually say exactly what to change.
:::

:::step{type=predict title="Guess first"}
:::question
The Deployment runs three copies of the API. You delete one of the pods with `kubectl delete pod`. What happens?
:::
- [ ] Two copies run from now on, until somebody applies the file again
- [ ] The deleted pod starts again a moment later, with the same name and address
- [x] A new pod with a new name starts at once: two are counted, three are wanted
:::explain
The ReplicaSet does not remember pods; it counts them. Two is not three, so it makes one more from the template. The new
pod is a new object with a new name and a new address.
:::
:::

:::step{type=task task=api_deployment title="Your turn: the API as a Deployment" file="03-deployments/k8s/api.yaml" line="11-15"}
1. In `03-deployments/k8s/api.yaml`, fill the two `api_deployment` TODOs under `spec`: three copies, a history of five
   old versions (chapter 12 rolls back to one of them), and the selector: the same two labels that the pod template below
   it gives every copy. The library's Deployment in the first step shows the names of the fields.
2. The bare `api-solo` pod from chapter 1 has the same labels. Delete it first, so only the Deployment's pods carry
   them. Then apply and wait:

```bash run
cd /workspace/03-deployments && kubectl delete pod api-solo -n busboard; kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard
```

```text
pod "api-solo" deleted from busboard namespace
deployment.apps/api created
Waiting for deployment "api" rollout to finish: 0 of 3 updated replicas are available...
Waiting for deployment "api" rollout to finish: 1 of 3 updated replicas are available...
Waiting for deployment "api" rollout to finish: 2 of 3 updated replicas are available...
deployment "api" successfully rolled out
```

3. Look at all three levels at once:

```bash run
kubectl get deploy,rs,pods -n busboard -l app.kubernetes.io/component=api
```

```text
NAME                  READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/api   3/3     3            3           2s

NAME                             DESIRED   CURRENT   READY   AGE
replicaset.apps/api-7887c9bf6d   3         3         3       2s

NAME                       READY   STATUS    RESTARTS   AGE
pod/api-7887c9bf6d-gb2dw   1/1     Running   0          2s
pod/api-7887c9bf6d-ncbtg   1/1     Running   0          2s
pod/api-7887c9bf6d-r9nz2   1/1     Running   0          2s
```

The names tell the story: the ReplicaSet is `api-` plus a hash of the pod template (`7887c9bf6d`), and each pod is
the ReplicaSet's name plus five random characters. Every pod records who owns it, and so does the ReplicaSet:

```bash run
p=$(kubectl get pods -n busboard -l app.kubernetes.io/component=api -o name | head -1); kubectl get $p -n busboard -o jsonpath="{.metadata.name} is owned by {.metadata.ownerReferences[0].kind} {.metadata.ownerReferences[0].name}{'\n'}"; rs=$(kubectl get rs -n busboard -l app.kubernetes.io/component=api -o name); kubectl get $rs -n busboard -o jsonpath="{.metadata.name} is owned by {.metadata.ownerReferences[0].kind} {.metadata.ownerReferences[0].name}{'\n'}"
```

```text
api-7887c9bf6d-gb2dw is owned by ReplicaSet api-7887c9bf6d
api-7887c9bf6d is owned by Deployment api
```

These **ownerReferences** also drive clean-up: delete the Deployment, and Kubernetes' garbage collector deletes its
ReplicaSets, which takes their pods with them.

The usual slips:

- **`` `selector` does not match template `labels` ``**: the selector names a label the template does not carry (a
  typo, or a different label). The two blocks must agree.
- **`field is immutable`** on `spec.selector`: a Deployment's selector cannot change after it is created. Delete the
  Deployment (`kubectl delete deploy api -n busboard`) and apply again.
- **Four pods instead of three**: `api-solo` was not deleted. It is not the Deployment's (no owner), but it carries
  the same labels, so the next chapter's Service would send it traffic.

Press **Check**.
:::

:::step{type=try title="Kill a pod, get a pod"}
Delete one of the three and look a moment later:

```bash run
p=$(kubectl get pods -n busboard -l app.kubernetes.io/component=api -o name | head -1); kubectl delete $p -n busboard --wait=false; sleep 1; kubectl get pods -n busboard -l app.kubernetes.io/component=api
```

```text
pod "api-7887c9bf6d-gb2dw" deleted from busboard namespace
NAME                   READY   STATUS              RESTARTS   AGE
api-7887c9bf6d-gb2dw   1/1     Terminating         0          10s
api-7887c9bf6d-k6gt5   0/1     ContainerCreating   0          1s
api-7887c9bf6d-ncbtg   1/1     Running             0          10s
api-7887c9bf6d-r9nz2   1/1     Running             0          10s
```

The replacement (`k6gt5`) was made **while the old pod was still stopping**. The ReplicaSet does not wait: a pod being
deleted no longer counts, so it acts at once. If a node died, its pods would be replaced the same way on
other nodes, after the control plane decides the node is gone. By default that takes almost six minutes: after 50 seconds
without a sign the node counts as unhealthy, and its pods get five more minutes, to avoid moving everything because of a
short network blip.
:::

:::step{type=concept title="Labels decide who belongs"}
The ReplicaSet added one label of its own to each pod:

```bash run
kubectl get pods -n busboard -l app.kubernetes.io/component=api --show-labels
```

```text
NAME                   READY   STATUS    RESTARTS   AGE   LABELS
api-7887c9bf6d-k6gt5   1/1     Running   0          6s    app.kubernetes.io/component=api,app.kubernetes.io/part-of=busboard,pod-template-hash=7887c9bf6d
api-7887c9bf6d-ncbtg   1/1     Running   0          15s   app.kubernetes.io/component=api,app.kubernetes.io/part-of=busboard,pod-template-hash=7887c9bf6d
api-7887c9bf6d-r9nz2   1/1     Running   0          15s   app.kubernetes.io/component=api,app.kubernetes.io/part-of=busboard,pod-template-hash=7887c9bf6d
```

`pod-template-hash` keeps the ReplicaSets of different versions apart during an update (chapter 12). Since membership
is only a matter of labels, you can **take a pod out** without killing it: change one of its labels.

```bash run
p=$(kubectl get pods -n busboard -l app.kubernetes.io/component=api --sort-by=.metadata.creationTimestamp -o name | tail -1); kubectl label $p -n busboard app.kubernetes.io/component=quarantine --overwrite; sleep 3; kubectl get pods -n busboard -L app.kubernetes.io/component | grep -E "^(NAME|api-)"; kubectl get $p -n busboard -o jsonpath="owner: [{.metadata.ownerReferences}]{'\n'}"
```

```text
pod/api-7887c9bf6d-k6gt5 labeled
NAME                   READY   STATUS      RESTARTS   AGE   COMPONENT
api-7887c9bf6d-k6gt5   1/1     Running     0          10s   quarantine
api-7887c9bf6d-ncbtg   1/1     Running     0          19s   api
api-7887c9bf6d-r9nz2   1/1     Running     0          19s   api
api-7887c9bf6d-wpv49   1/1     Running     0          3s    api
owner: []
```

`k6gt5` no longer matches the selector, so the ReplicaSet let it go (it has no owner now) and made `wpv49` to get back
to its count. The relabelled pod keeps running, with its memory and its state as they were when it misbehaved, so you
can look inside it at leisure while the real copies serve traffic. It is a classic way to debug a production problem
without destroying the evidence. Clean up when done:

```bash run
kubectl delete pod -n busboard -l app.kubernetes.io/component=quarantine
```
:::

:::step{type=concept title="No depends_on: why Busboard 1.1 starts alone"}
Compose had `depends_on`: start the database first, wait until it is healthy, then start the API. Kubernetes has
nothing like it between pods, on purpose. In a cluster, the database might be on another node that is being
rebooted, or be replaced while the API runs. "Start in the right order once" does not help when anything may restart
at any time.

So in Kubernetes **every program must cope with its dependencies being missing**, at start and later:

| When a dependency is missing... | Busboard 1.0 (Compose) | Busboard 1.1 (Kubernetes) |
|---|---|---|
| at start-up | exits (`Application startup failed`); Compose's `depends_on` prevented that | starts, logs a warning, answers `/health/ready` with 503 |
| while running | `/health/ready` says 503 | the same |
| when it comes back | works again | works again, and creates its table then (`/api/stops`) |

Exiting at start-up would not be wrong in Kubernetes (the kubelet restarts the container, with back-off, until the
database is there), but it fills the logs with crashes and makes start-up slower. Starting and reporting "not ready"
is cleaner, and chapter 9 teaches Kubernetes to act on that report: a pod that says "not ready" gets no traffic.
:::

:::step{type=try title="Scaling, the quick way and the lasting way"}
`kubectl scale` changes the number of copies at once:

```bash run
kubectl scale deployment/api -n busboard --replicas=5; kubectl get deploy api -n busboard
```

```text
deployment.apps/api scaled
NAME   READY   UP-TO-DATE   AVAILABLE   AGE
api    3/5     3            3           30s
```

Now apply the file again, as anyone on the team would after their next change:

```bash run
cd /workspace/03-deployments && kubectl apply -f k8s/api.yaml; sleep 2; kubectl get deploy api -n busboard
```

```text
deployment.apps/api configured
NAME   READY   UP-TO-DATE   AVAILABLE   AGE
api    3/3     3            3           32s
```

Back to three. The file says three, and apply makes the cluster match the file. `kubectl scale` (like `kubectl edit`
and `kubectl set`) changes the cluster without changing the file, and the difference between the two is called
**drift**. It is fine in an emergency at night; the next morning, put the number in the file, or the next apply undoes
the fix. The file in version control should always be the truth.

There is one more habit worth having: say **why**. An **annotation** is written like a label, but it is a note for
people and tools, not something to select by, and its value may be any text. `kubectl rollout history` shows the
annotation `kubernetes.io/change-cause` next to each version:

```yaml
metadata:
  annotations:
    kubernetes.io/change-cause: "four copies for the school holidays"
```

(kubectl once filled it in by itself, with a `--record` flag; that flag is deprecated, so you write the reason yourself.)
:::

:::step{type=task task=scale_declarative title="Your turn: two copies, and why" file="03-deployments/k8s/api.yaml" line="10-12"}
Three copies of an API without a database is more than Busboard needs today.

1. In `03-deployments/k8s/api.yaml`, change the number of copies to two.
2. Replace the `scale_declarative` TODO with the annotation that `kubectl rollout history` shows, holding a short reason
   in quotes: say in your own words why there are fewer copies now.
3. Apply and look at the history:

```bash run
cd /workspace/03-deployments && kubectl apply -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard; kubectl get deploy api -n busboard; kubectl rollout history deployment/api -n busboard
```

```text
deployment.apps/api configured
deployment "api" successfully rolled out
NAME   READY   UP-TO-DATE   AVAILABLE   AGE
api    2/2     2            2           38s
deployment.apps/api
REVISION  CHANGE-CAUSE
1         two copies are enough until the database arrives
```

Still revision 1: changing the number of copies is not a new version of the pod template, so no new ReplicaSet was
made. The next change to the template (chapter 5) makes revision 2.

Press **Check**. It deletes one of your pods, and waits until two ready pods are there again.
:::

:::step{type=history title="From ReplicationController to Deployment"}
Kubernetes 1.0 (July 2015) had only the first half of this chapter: the **ReplicationController**, which kept N pods
alive. Updating to a new version was done by kubectl itself, on your laptop: `kubectl rolling-update` made a second
ReplicationController and moved pods over one by one, and if your laptop went to sleep in the middle, the update
stopped half done.

Version 1.2 (March 2016) brought **ReplicaSet** (the same job, with richer selectors such as `in (api, web)`) and the
**Deployment**, which moved the whole update into the cluster: a controller that keeps going whatever happens to the
person who started it. Deployments were in beta for almost two years and became stable as `apps/v1` in **Kubernetes
1.9**, in December 2017. `kubectl rolling-update` was removed in 1.18 (2020), and ReplicationController is still in
the API, for old manifests, but nobody writes new ones.

The pattern of "a controller that owns a lower-level object" repeated across Kubernetes: a CronJob owns Jobs, a Job
owns pods, a Deployment owns ReplicaSets. Chapter 23 shows you how to write such a controller yourself.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Someone ran `kubectl scale deployment/api --replicas=6` during an incident. Next morning you apply the unchanged
`api.yaml`, which says 2. How many copies run after the apply?
:::
- [x] 2: apply makes the cluster match the file
- [ ] 6: the file did not change, so apply has nothing to do
- [ ] 6: a number set by `kubectl scale` stays until the next `kubectl scale`
:::explain
`kubectl scale` changed the cluster but not the file. Apply compares the file with the cluster, and sets the file's
value. That difference is drift; put the incident's number in the file, or it will be undone.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You change the label `app.kubernetes.io/component` of one of api's pods to `quarantine`. What happens?
:::
- [ ] The ReplicaSet deletes the pod, because a pod that does not match has no place in it
- [x] The pod runs on, without an owner, and the ReplicaSet makes a new one beside it
- [ ] The ReplicaSet puts the old label back, because it keeps its pods as the template says
:::explain
Membership is decided by labels, every time the ReplicaSet counts. The released pod keeps running for you to inspect;
delete it yourself when you are done.
:::
:::

:::step{type=recap}
You can now:

- explain why production programs never run as bare pods;
- write a Deployment: `replicas`, a `selector` that matches the template's labels, the pod `template`;
- follow the ownership chain Deployment, ReplicaSet, pod (`ownerReferences`), and know garbage collection follows it;
- watch the ReplicaSet replace deleted pods at once, and know why pods of a dead node take minutes to be replaced;
- take a pod out of service by relabelling it, to debug it without losing its state;
- explain why Kubernetes has no `depends_on`, and how Busboard 1.1 copes;
- change the number of copies in the file (not only with `kubectl scale`), with a `kubernetes.io/change-cause`.

Next, chapter 4: Services and DNS. Pods come and go with new addresses each time; a Service gives them one stable
name, and you will see how it works underneath.
:::

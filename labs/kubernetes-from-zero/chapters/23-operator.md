:::step{type=story title="Routes as first-class objects"}
Busboard's routes live in a JSON file inside the API's image. Adding route 21 means editing that file and shipping a
new image, and nobody in the depot's control room can do that. They can, however, use `kubectl` with the dispatcher's
kubeconfig (chapter 16), and they understand objects with names, a spec and a status, because everything in Kubernetes
looks like that.

So why not make a **route** an object, like a Deployment? Kubernetes allows exactly that. A **CustomResourceDefinition**
(CRD) adds a new kind to the API, with its own schema, served and stored like a built-in. And a small program, an
**operator**, can watch those objects and act on them, with the same reconcile loop that runs every Deployment
(chapter 1). That is how tools such as cert-manager, the Prometheus Operator and CloudNativePG work, and this chapter
builds a tiny one.

:::mission
Add the kind `BusRoute` with a schema that refuses bad routes, store Varunpur's six routes, and run an operator in
Python that keeps a ConfigMap for every route, puts back what you delete, and reports its work in each route's status.
:::
:::

:::step{type=concept title="A new kind of object"}
`23-operator/k8s/crd.yaml` defines `busroutes.busboard.io`:

| Part | Busboard's value | Means |
|---|---|---|
| `group`, `versions` | `busboard.io`, `v1` | the API address: `/apis/busboard.io/v1/namespaces/<ns>/busroutes` |
| `names` | kind `BusRoute`, plural `busroutes`, short `br` | what `kubectl get` accepts |
| `scope` | `Namespaced` | each route lives in a namespace |
| `schema.openAPIV3Schema` | types and rules for `spec` | the API server validates every BusRoute against it |
| `subresources.status` | `{}` | `status` is written separately (by the operator), as for built-in kinds |
| `additionalPrinterColumns` | number, name, every, phase | the columns `kubectl get busroutes` shows |

The schema is what makes a CRD trustworthy. Without it, any shape of YAML would be stored, and every program reading
routes would have to defend itself. With it, the API server refuses a bad route before it exists:

```text
The BusRoute "route-bad" is invalid: 
* spec.stops: Invalid value: 1: spec.stops in body should have at least 2 items
* spec.everyMinutes: Invalid value: 1: spec.everyMinutes in body should be greater than or equal to 3
* spec.name: Invalid value: "X": spec.name in body should be at least 3 chars long
* spec.number: Invalid value: "A7": spec.number in body should match '^[0-9]{1,3}$'
```

Four mistakes, four precise messages, from a server dry run of a deliberately bad route.
:::

:::step{type=task task=busroute_crd title="Your turn: the kind BusRoute" file="23-operator/k8s/crd.yaml" line="35-36"}
1. In `23-operator/k8s/crd.yaml`, replace the TODO under `spec.properties` with the four properties:

```yaml
                number:
                  type: string
                  pattern: '^[0-9]{1,3}$'
                name:
                  type: string
                  minLength: 3
                stops:
                  type: array
                  minItems: 2
                  items:
                    type: string
                everyMinutes:
                  type: integer
                  minimum: 3
                  maximum: 60
```

2. Apply it, wait until the API serves it, and store Varunpur's routes (`k8s/routes.yaml`):

```bash run
cd /workspace/23-operator && kubectl apply -f k8s/crd.yaml && kubectl wait --for=condition=Established crd/busroutes.busboard.io --timeout=60s && kubectl apply -f k8s/routes.yaml && kubectl get busroutes -n busboard
```

```text
customresourcedefinition.apiextensions.k8s.io/busroutes.busboard.io created
customresourcedefinition.apiextensions.k8s.io/busroutes.busboard.io condition met
busroute.busboard.io/route-1 created
...
busroute.busboard.io/route-15 created
NAME       NUMBER   NAME                           EVERY   PHASE
route-1    1        Railway Station to Old Fort    8       
route-12   12       Sabzi Mandi to IT Park         15      
route-15   15       Ring Road circular             6       
route-4    4        Bus Stand to University Gate   12      
route-7    7        Lake Road to Textile Market    10      
route-9    9        Civil Hospital to Airport      20      
```

Your printer columns, and an empty PHASE: nobody acts on routes yet. They are stored, validated, listed and
protected by RBAC like any other object, but by themselves they do nothing.

Press **Check**. It tries two bad routes with server dry runs.
:::

:::step{type=concept title="An operator: a reconcile loop you write"}
Before computers, a railway signal box had a person at a frame of levers, watching the trains on the line and setting signals and points to match: the job of keeping the world in step with the timetable. An operator is that signalman, as a program.

:::photo{src="/lesson-images/kubernetes/signal-box-lever-frame.webp" alt="A row of tall red, blue and white levers in a railway signal box, with a wooden floor and windows behind" credit="Roger Jones" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3ASignal_box_lever_frame_-_geograph.org.uk_-_2998668.jpg"}
The lever frame of a signal box: a person kept the line in step with the timetable.
:::

An **operator** is a controller for your own kind: a program that watches BusRoutes and makes the world match them.
`23-operator/operator/operator.py` uses **kopf** (Kubernetes Operator Pythonic Framework), which turns Python functions
into handlers:

```python
@kopf.on.resume("busboard.io", "v1", "busroutes")
@kopf.on.create("busboard.io", "v1", "busroutes")
@kopf.on.update("busboard.io", "v1", "busroutes")
def on_change(body, patch, logger, **_):
    reconcile(body, patch, logger)


@kopf.timer("busboard.io", "v1", "busroutes", interval=10, initial_delay=10)
def every_ten_seconds(body, patch, logger, **_):
    reconcile(body, patch, logger)
```

`reconcile` builds the ConfigMap the route should have (`busroute-<number>`, holding the route as JSON), compares it with
what exists, creates or replaces it, and writes `status.phase: Synced`. Two details make it a real operator:

- **It is level-based, not event-based.** Reacting to "created" and "updated" is not enough: what if someone deletes the
  ConfigMap? The timer re-checks every route every 10 seconds and repairs whatever drifted, which is exactly what a
  ReplicaSet does with pods.
- **It sets an owner.** `kopf.adopt(cm, owner=body)` puts an `ownerReference` on each ConfigMap, so deleting a route
  lets Kubernetes' garbage collector delete its ConfigMap (chapter 3), with no code for it.

The operator runs as a Deployment (`k8s/operator.yaml`) from an image you build. It is the one Busboard program that
talks to the API, so it gets its own ServiceAccount with a token (chapter 16 turned the default one off), a Role with
exactly the rights it uses, and a NetworkPolicy letting it reach the API server (chapter 18 denies everything else). Its
image runs as a plain user and passes chapter 17's `restricted` level.
:::

:::step{type=try title="An operator that is not allowed to look"}
When this page was written, the operator's first version had the namespaced Role only. It started, and its log filled
with refusals:

```text
APIForbiddenError('customresourcedefinitions.apiextensions.k8s.io is forbidden: User "system:serviceaccount:busboard:busroute-operator" cannot list resource "customresourcedefinitions" in API group "apiextensions.k8s.io"
APIForbiddenError('namespaces is forbidden: User "system:serviceaccount:busboard:busroute-operator" cannot list resource "namespaces" in API group "" at the cluster scope', ...
```

kopf reads two **cluster-wide** lists when it starts: which CRDs exist (to find BusRoute's API) and which namespaces
exist. A Role can only grant rights inside its namespace, so those need a small **ClusterRole** (read-only:
`get`, `list`, `watch`) and a ClusterRoleBinding. The routes stayed without a phase until it was added.

That is the usual way to find an operator's rights, and the safe one: start with too few, read the Forbidden messages
(they name the verb, the resource, the group and the scope), and add exactly those. The opposite habit, binding
`cluster-admin` "to make it work", gives a program that watches bus routes the power to read every Secret in the
cluster.
:::

:::step{type=task task=route_operator title="Your turn: run the operator" file="23-operator/k8s/operator.yaml" line="19-20"}
1. In `23-operator/k8s/operator.yaml`, replace the first TODO with the Role's rules:

```yaml
rules:
  - apiGroups: ["busboard.io"]
    resources: ["busroutes"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: ["busboard.io"]
    resources: ["busroutes/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "update"]
  - apiGroups: ["", "events.k8s.io"]
    resources: ["events"]
    verbs: ["create", "patch"]
```

2. Replace the second TODO with the ClusterRole `busroute-operator-discovery` (read-only on
   `customresourcedefinitions` in `apiextensions.k8s.io` and on `namespaces`) and a ClusterRoleBinding of the same name
   to the ServiceAccount `busroute-operator` in `busboard`, each after a `---` line.
3. Build the operator's image (kopf and the Kubernetes client come from PyPI through your machine's proxy) and run it:

```bash run
cd /workspace/23-operator && docker build -q -t busroute-operator:1.0.0 operator && kubectl apply -f k8s/operator.yaml && kubectl rollout status deployment/busroute-operator -n busboard --timeout=120s >/dev/null; sleep 15; kubectl get busroutes -n busboard; kubectl get configmap busroute-7 -n busboard -o jsonpath="{.data.route\.json}{'\n'}{.metadata.ownerReferences[0].kind}/{.metadata.ownerReferences[0].name}{'\n'}"
```

```text
...
NAME       NUMBER   NAME                           EVERY   PHASE
route-1    1        Railway Station to Old Fort    8       Synced
route-12   12       Sabzi Mandi to IT Park         15      Synced
route-15   15       Ring Road circular             6       Synced
route-4    4        Bus Stand to University Gate   12      Synced
route-7    7        Lake Road to Textile Market    10      Synced
route-9    9        Civil Hospital to Airport      20      Synced
{"route": "7", "name": "Lake Road to Textile Market", "every_min": 10, "offset_min": 5, "stops": ["Lake Road", "Fish Market", "Textile Market"]}
BusRoute/route-7
```

4. Now the loop. Delete a generated ConfigMap, add a route, delete it again:

```bash run
kubectl delete configmap busroute-7 -n busboard; s=$(date +%s); until kubectl get configmap busroute-7 -n busboard >/dev/null 2>&1; do sleep 1; done; echo "busroute-7 back after $(( $(date +%s) - s )) s"
kubectl apply -f - <<'ROUTE'
apiVersion: busboard.io/v1
kind: BusRoute
metadata: {name: route-21, namespace: busboard}
spec:
  number: "21"
  name: Old Fort to Lake Road
  everyMinutes: 15
  stops: ["Old Fort", "Clock Tower", "Lake Road"]
ROUTE
sleep 2; kubectl get busroute route-21 -n busboard; kubectl delete busroute route-21 -n busboard; sleep 3; kubectl get configmap busroute-21 -n busboard
```

```text
configmap "busroute-7" deleted from busboard namespace
busroute-7 back after 7 s
busroute.busboard.io/route-21 created
NAME       NUMBER   NAME                    EVERY   PHASE
route-21   21       Old Fort to Lake Road   15      Synced
busroute.busboard.io "route-21" deleted from busboard namespace
Error from server (NotFound): configmaps "busroute-21" not found
```

The deleted ConfigMap came back within the timer's 10 seconds; the new route was handled at once; deleting the route
took its ConfigMap with it, through the owner reference. The control room can now add a route with one `kubectl apply`.
(The operator uses about 90 MiB here: Python, kopf and the Kubernetes client.)

Press **Check**. It deletes `busroute-7` and adds a route of its own, then removes it.
:::

:::step{type=history title="From ThirdPartyResources to operators"}
Kubernetes 1.2 (2016) had **ThirdPartyResources**, an early, fragile way to add kinds. In November 2016 Brandon Philips
of CoreOS named the pattern that would use them: an **operator**, an application-specific controller that extends the
Kubernetes API and encodes what a human operator knows (how to back up, upgrade or fail over a database). **CustomResourceDefinitions** replaced ThirdPartyResources in 1.7 (2017) and became stable in **1.16**
(2019), with structural schemas and validation.

Most operators are written in Go, with Kubebuilder or the Operator SDK; **kopf** was started at Zalando in 2019 so
that teams could write them in Python. There are now hundreds: the Prometheus Operator, cert-manager (certificates
from Let's Encrypt), CloudNativePG and Zalando's postgres-operator (chapter 7's third option), Strimzi for Kafka.
Kubernetes' own Deployments, ReplicaSets and Jobs are, in the end, operators that ship with it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the operator re-check every route every 10 seconds, instead of only reacting to create and update events?
:::
- [ ] kopf requires a timer
- [x] Events tell it when a route changes, not when something else breaks what it made (a deleted ConfigMap); a periodic check repairs any drift, like a ReplicaSet counting pods
- [ ] To keep its connection to the API server alive
:::explain
Controllers are level-based: they compare desired and actual state, whatever caused the difference. That is why a
deleted ConfigMap comes back.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The operator's log says `cannot list resource "namespaces" in API group "" at the cluster scope`. What do you add?
:::
- [ ] A rule for namespaces in its Role
- [x] A ClusterRole with get, list and watch on namespaces, bound with a ClusterRoleBinding: cluster-scoped kinds cannot be granted by a Role
- [ ] cluster-admin, so it stops failing
:::explain
"At the cluster scope" is the clue. Grant exactly the verbs it asked for, read-only, and nothing wider.
:::
:::

:::step{type=recap}
You can now:

- add a kind to the Kubernetes API with a CRD: group, versions, names, scope, printer columns, a status subresource;
- write an OpenAPI schema that refuses malformed objects, and test it with server dry runs;
- explain what an operator is, and why a good one is level-based and sets owner references;
- run an operator in Python with kopf, with its own ServiceAccount, the exact Role and ClusterRole it needs, and a
  NetworkPolicy to the API server;
- find an operator's missing rights from its Forbidden messages, instead of granting everything.

Next, chapter 24, the last: release day. One checklist for everything this course built, and a drill that breaks
Busboard on purpose to prove it heals.
:::

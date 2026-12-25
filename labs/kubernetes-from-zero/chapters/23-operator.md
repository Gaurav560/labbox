:::step{type=story title="Routes as first-class objects"}
Busboard's routes live in a JSON file inside the API's image. Adding route 21 means editing that file and shipping a new image,
and nobody in the depot's control room can do that. What they do use every day is `kubectl`, with the dispatcher's kubeconfig
(chapter 16), and they know objects with a name, a `spec` and a `status`, because everything in Kubernetes looks like that.

So why not make a **route** an object, like a Deployment? Kubernetes allows exactly that. A **CustomResourceDefinition**
(CRD) adds a new kind to the API, with its own schema, served and stored like a built-in. And a small program, an
**operator**, can watch those objects and act on them, with the same reconcile loop that runs every Deployment
(chapter 1). That is how tools such as cert-manager, the Prometheus Operator and CloudNativePG work, and this chapter
builds a tiny one.

:::tip
**This chapter starts** with Busboard as a Helm release, as chapter 22 left it. Did you skip chapters, or is this a new machine?
Then the page adds what is missing, in one to four minutes. Is a task of chapter 22 still open? Then put the cluster to this start
yourself: `bash /lab/setup/busboard.sh 23`. Your files in `/workspace` stay.
:::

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

The schema is what makes a CRD trustworthy. Without it, any shape of YAML would be stored, and every program that reads routes would
have to defend itself. With it, the API server refuses a bad object before it exists. A schema describes the fields one by one. The
library could store its books as objects of a kind `Book`:

```yaml
            spec:
              type: object
              required: [isbn, title, authors, copies]
              properties:
                isbn:
                  type: string
                  pattern: '^[0-9]{13}$'
                title:
                  type: string
                  minLength: 1
                authors:
                  type: array
                  minItems: 1
                  items:
                    type: string
                copies:
                  type: integer
                  minimum: 0
                  maximum: 500
```

| Rule | Means |
|---|---|
| `type` | `string` (a text), `integer` (a whole number), `array` (a list), `object` (fields of its own), `boolean` |
| `pattern` | a **regular expression** that the text must match. This one reads: from the start (`^`), a digit (`[0-9]`), 13 times (`{13}`), to the end (`$`). Two numbers, as in `{2,4}`, mean "from 2 to 4 times" |
| `minLength`, `maxLength` | how long a text may be |
| `minItems`, `maxItems`, `items` | how many entries a list may have, and what each of them must be |
| `minimum`, `maximum` | the limits of a number |
| `required` | the fields that must be there |
:::

:::step{type=task task=busroute_crd title="Your turn: the kind BusRoute" file="23-operator/k8s/crd.yaml" line="28-40"}
1. In `23-operator/k8s/crd.yaml`, describe the four fields of a route, at the TODO:
   - `number`: a text of one to three digits. It is a text, not a number, because nobody calculates with it;
   - `name`: a text of at least 3 characters;
   - `stops`: a list of texts, at least 2, because a bus goes from somewhere to somewhere;
   - `everyMinutes`: a whole number from 3 to 60.
2. Apply it, wait until the API server serves the new kind, and store Varunpur's routes (`k8s/routes.yaml`):

```bash run
cd /workspace/23-operator && kubectl apply -f k8s/crd.yaml && kubectl wait --for=condition=Established crd/busroutes.busboard.io --timeout=25s && kubectl apply -f k8s/routes.yaml && kubectl get busroutes -n busboard
```

```text
customresourcedefinition.apiextensions.k8s.io/busroutes.busboard.io created
customresourcedefinition.apiextensions.k8s.io/busroutes.busboard.io condition met
busroute.busboard.io/route-1 created
busroute.busboard.io/route-4 created
busroute.busboard.io/route-7 created
busroute.busboard.io/route-9 created
busroute.busboard.io/route-12 created
busroute.busboard.io/route-15 created
NAME       NUMBER   NAME                           EVERY   PHASE
route-1    1        Railway Station to Old Fort    8
route-12   12       Sabzi Mandi to IT Park         15
route-15   15       Ring Road circular             6
route-4    4        Bus Stand to University Gate   12
route-7    7        Lake Road to Textile Market    10
route-9    9        Civil Hospital to Airport      20
```

Your own kind, with your own columns. `PHASE` is empty, because nobody acts on routes yet. They are stored, checked, listed and
protected by RBAC like every other object, and by themselves they do nothing.

3. Now offer a bad one. `practice/bad-route.yaml` has four mistakes:

```bash run
cd /workspace/23-operator && kubectl create --dry-run=server -f practice/bad-route.yaml
```

```text
The BusRoute "route-bad" is invalid:
* spec.everyMinutes: Invalid value: 1: spec.everyMinutes in body should be greater than or equal to 3
* spec.name: Invalid value: "X": spec.name in body should be at least 3 chars long
* spec.number: Invalid value: "A7": spec.number in body should match '^[0-9]{1,3}$'
* spec.stops: Invalid value: 1: spec.stops in body should have at least 2 items
```

Four mistakes, four exact messages, and nothing was stored. If one of the four is missing in your output, that field has no rule yet.

The usual slips:

- **`unknown field "spec.versions[0].schema.openAPIV3Schema.properties.spec.number"`**: your fields stand one level too high. They belong
  below `properties:`, as deep as `offsetMinutes`.
- **`properties[stops].items: Required value: must be specified`**: a list has to say what its `items` are.
- **`properties[name].type: Required value: must not be empty`**: every field needs a `type`, also one with a limit.
- **The pattern accepts `12345`**: without `^` and `$` it is enough that a piece of the text matches.

Press **Check**. It offers good and bad routes of its own, as dry runs.
:::

:::step{type=concept title="An operator: a reconcile loop you write" file="23-operator/operator/operator.py" line="46-55"}
Before computers, a railway signal box had a person at a frame of levers, watching the trains on the line and setting signals and
points to match: the job of keeping the world in step with the timetable. An operator is that signalman, as a program.

:::photo{src="/lesson-images/kubernetes/signal-box-lever-frame.webp" alt="A row of tall red, blue and white levers in a railway signal box, with a wooden floor and windows behind" credit="Roger Jones" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3ASignal_box_lever_frame_-_geograph.org.uk_-_2998668.jpg"}
The lever frame of a signal box: a person kept the line in step with the timetable.
:::

An **operator** is a controller for your own kind: a program that watches BusRoutes and makes the world match them.
`23-operator/operator/operator.py` uses **kopf**, a library that turns Python functions into such a controller:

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

The lines with `@` say when a function is called: for every route when the operator starts (`resume`), when a route is made or changed,
and every ten seconds. `body` is the route. The work is the same each time: `reconcile` builds the ConfigMap that the route should have
(`busroute-7`, with the route as JSON), compares it with the one that exists, makes or corrects it, and writes `Synced` into the route's
`status.phase`.

Why the timer? A changed route tells the operator that it changed. A deleted ConfigMap tells it nothing:

:::trace{title="Somebody deletes the ConfigMap busroute-7"}
| moment | in the cluster | what the operator does |
|---|---|---|
| 0 s | the ConfigMap is gone; the route `route-7` did not change | nothing: it hears only about routes |
| up to 10 s later | the timer of `route-7` is due | builds the ConfigMap that should exist, and looks for the real one |
| the same moment | there is none | makes it |
| 10 s later | both are the same | nothing |
:::

An operator like this is called **level-based**: it compares what should be with what is, and does not care how the difference came
about. A ReplicaSet counts its pods in the same way.

One line in the program saves another piece of work. `kopf.adopt(cm, owner=body)` writes the route into the ConfigMap as its owner. When
a route is deleted, Kubernetes deletes what it owned (chapter 3).

The operator runs in the cluster as a Deployment (`k8s/operator.yaml`), from an image that you build. It is the one program of Busboard
that talks to the API server. So it has a ServiceAccount of its own, with a token, and a NetworkPolicy that lets it reach the API server.
What it is still missing are its rights.
:::

:::step{type=concept title="Rights for one namespace, and for the whole cluster"}
A **Role** gives rights inside one namespace. Some objects are in no namespace at all: nodes, namespaces themselves, CRDs. And some lists
go across all namespaces. For those there are **ClusterRole** and **ClusterRoleBinding**, chapter 16's pair without a namespace. The
library's search service shows on its status page which machine it runs on, so it may read nodes:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: search-status-page
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: search-status-page
subjects:
  - kind: ServiceAccount
    name: search
    namespace: library
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: search-status-page
```

How do you find out which rights a program needs? Start with too few, and read what the API server refuses. A Forbidden message names the
verb, the resource, the group and the place. Add exactly that. The opposite habit, to bind `cluster-admin` "so that it works", would let a
program for bus routes read every Secret in the cluster.
:::

:::step{type=task task=route_operator title="Your turn: run the operator" file="23-operator/k8s/operator.yaml" line="12-38"}
1. In `23-operator/k8s/operator.yaml`, write the rules of the Role, at the first TODO. This is what the program does, and what it needs
   for that:

   | It... | Resource | Verbs |
   |---|---|---|
   | finds the routes, follows them, and leaves its own notes in them | `busroutes`, in the group of your CRD | get, list, watch, patch |
   | reports how far it is | `busroutes/status`, in the same group | get, patch, update |
   | reads, makes and corrects ConfigMaps | `configmaps` | get, list, watch, create, update |
   | writes events | `events`, in two groups: the core group and `events.k8s.io` | create, patch |

   (`busroutes/status` is a **subresource**: a part of an object with an address, and rights, of its own.) Leave the second TODO for now.
2. Build the image and start the operator. (Python's packages come from PyPI, through your machine's proxy.)

```bash run
cd /workspace/23-operator && docker build -q -t busroute-operator:1.0.0 operator && kubectl apply -f k8s/operator.yaml && kubectl rollout status deployment/busroute-operator -n busboard --timeout=120s | tail -1; sleep 15; kubectl get busroutes -n busboard
```

```text
sha256:e87a9b7543e7a31e24549f6469522de17629ffd4d4473d69c518d8d047fe5509
serviceaccount/busroute-operator created
role.rbac.authorization.k8s.io/busroute-operator created
rolebinding.rbac.authorization.k8s.io/busroute-operator created
networkpolicy.networking.k8s.io/operator created
deployment.apps/busroute-operator created
deployment "busroute-operator" successfully rolled out
NAME       NUMBER   NAME                           EVERY   PHASE
route-1    1        Railway Station to Old Fort    8
route-12   12       Sabzi Mandi to IT Park         15
route-15   15       Ring Road circular             6
route-4    4        Bus Stand to University Gate   12
route-7    7        Lake Road to Textile Market    10
route-9    9        Civil Hospital to Airport      20
```

3. It runs, and `PHASE` is still empty. Ask its log what it was refused:

```bash run
kubectl logs -n busboard deploy/busroute-operator --tail=400 | grep -oE 'cannot [a-z]+ resource "[^"]+" in API group "[^"]*" (at the cluster scope|in the namespace "busboard")' | sort | uniq -c
```

```text
     12 cannot list resource "customresourcedefinitions" in API group "apiextensions.k8s.io" at the cluster scope
     12 cannot list resource "namespaces" in API group "" at the cluster scope
```

   Two lists of the whole cluster: the kinds that exist, and the namespaces. kopf reads both when it starts.
4. At the second TODO, give it what the messages ask for, for reading only (get, list and watch): a ClusterRole
   `busroute-operator-discovery`, and a ClusterRoleBinding of the same name for the ServiceAccount `busroute-operator`. They are objects of
   their own, so each needs a line with `---` before it. Then apply again, and start the operator anew:

```bash run
cd /workspace/23-operator && kubectl apply -f k8s/operator.yaml | grep -v unchanged; kubectl rollout restart deployment/busroute-operator -n busboard && kubectl rollout status deployment/busroute-operator -n busboard --timeout=120s | tail -1; sleep 15; kubectl get busroutes -n busboard
```

```text
clusterrole.rbac.authorization.k8s.io/busroute-operator-discovery created
clusterrolebinding.rbac.authorization.k8s.io/busroute-operator-discovery created
deployment.apps/busroute-operator restarted
deployment "busroute-operator" successfully rolled out
NAME       NUMBER   NAME                           EVERY   PHASE
route-1    1        Railway Station to Old Fort    8       Synced
route-12   12       Sabzi Mandi to IT Park         15      Synced
route-15   15       Ring Road circular             6       Synced
route-4    4        Bus Stand to University Gate   12      Synced
route-7    7        Lake Road to Textile Market    10      Synced
route-9    9        Civil Hospital to Airport      20      Synced
```

5. Look at what it made for route 7, and at who owns it:

```bash run
kubectl get configmap busroute-7 -n busboard -o jsonpath="{.data.route\.json}{'\n'}{.metadata.ownerReferences[0].kind}/{.metadata.ownerReferences[0].name}{'\n'}"
```

```text
{"route": "7", "name": "Lake Road to Textile Market", "every_min": 10, "offset_min": 5, "stops": ["Lake Road", "Fish Market", "Textile Market"]}
BusRoute/route-7
```

The usual slips:

- **`PHASE` stays empty, and the log names `busroutes`**: is the group `busboard.io` in your rule, and not the core group?
- **`busroutes/status`** in a Forbidden message: the second row of the table. A right on `busroutes` does not include it.
- **`PHASE` says `Synced`, and Check still misses a right**: the word stands in the route since the last time that everything worked.
  The log, and Check, tell you about now.
- **`unknown field "roleRef"`** for the ClusterRole: the line with `---` in front of it is missing, so kubectl reads two objects as one.

Press **Check**. It deletes `busroute-7`, adds a route of its own, and removes it again.
:::

:::step{type=try title="Watch the loop at work"}
Delete a ConfigMap that the operator made, and count the seconds until it is back:

```bash run
kubectl delete configmap busroute-7 -n busboard; s=$(date +%s); until kubectl get configmap busroute-7 -n busboard >/dev/null 2>&1; do sleep 1; done; echo "busroute-7 is back after $(( $(date +%s) - s )) s"
```

```text
configmap "busroute-7" deleted from busboard namespace
busroute-7 is back after 4 s
```

(`>/dev/null 2>&1` only hides the "NotFound" of each try. If nothing comes for half a minute, the operator does not run: stop the loop
with **Ctrl+C** and look at its pod with `kubectl get pods -n busboard`.)

Now a new route, and what becomes of it when it is deleted again:

```bash run
cd /workspace/23-operator && kubectl apply -f practice/route-21.yaml && sleep 3 && kubectl get busroute route-21 -n busboard && kubectl get configmap busroute-21 -n busboard; kubectl delete -f practice/route-21.yaml; sleep 3; kubectl get configmap busroute-21 -n busboard
```

```text
busroute.busboard.io/route-21 created
NAME       NUMBER   NAME                    EVERY   PHASE
route-21   21       Old Fort to Lake Road   15      Synced
NAME          DATA   AGE
busroute-21   1      3s
busroute.busboard.io "route-21" deleted from busboard namespace
Error from server (NotFound): configmaps "busroute-21" not found
```

`route-21` had its ConfigMap at once, because a new route is reported to the operator. `busroute-7` had to wait for the next round of the
timer, because nobody reports a missing ConfigMap: 4 seconds here, and never much more than 10.

When the route was deleted, its ConfigMap went with it, although no line of `operator.py` deletes anything. That was the owner at work. One
more thing happens at that moment. kopf has put a mark on every route, a **finalizer**. It says: "do not remove this object before I have
been told". You can see it with `kubectl get busroute route-7 -n busboard -o jsonpath='{.metadata.finalizers}'`. An operator needs that
when a deletion means work outside of the cluster, such as taking down a database at a cloud provider. The other side of it: while the
operator does not run, `kubectl delete busroute` waits, and nothing goes away. When an object cannot be deleted, or a namespace stays
`Terminating`, look for a finalizer whose program is gone.

How much of the story's wish is fulfilled? The control room can now describe a route in a few lines, the API server refuses nonsense, and a
program acts on it at once. Two steps are left for a real release. The board itself still reads its routes from the file in the API's
image; its next version would read the ConfigMaps `busroute-...` instead. And the dispatcher may only look: a Role with `create` and `patch`
on `busroutes` would be needed (chapter 16).
:::

:::step{type=history title="From ThirdPartyResources to operators"}
Kubernetes 1.2 (2016) had **ThirdPartyResources**, an early, fragile way to add kinds. In November 2016 Brandon Philips of CoreOS
named the pattern that would use them: an **operator**, a controller for one application that extends the Kubernetes API and knows what a
human operator knows (how to back up, upgrade or repair a database). **CustomResourceDefinitions** replaced ThirdPartyResources in 1.7
(2017) and became stable in **1.16** (2019), with schemas and validation.

Most operators are written in Go, with Kubebuilder or the Operator SDK; **kopf** was started at Zalando in 2019 so
that teams could write them in Python. There are now hundreds: the Prometheus Operator, cert-manager (certificates
from Let's Encrypt), CloudNativePG and Zalando's postgres-operator (chapter 7's third option), Strimzi for Kafka.
Kubernetes' own Deployments, ReplicaSets and Jobs are, in the end, operators that ship with it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the operator look at every route each 10 seconds, and not only when a route changes?
:::
- [ ] So that the API server does not close the connection to it
- [ ] So that it notices a new route sooner than Kubernetes reports it
- [x] So that it also repairs what others break, like a ReplicaSet
:::explain
A change of a route is reported to it at once. A ConfigMap that somebody deletes is not. Only a regular comparison of "should be" and
"is" finds that.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The log says `cannot list resource "namespaces" in API group "" at the cluster scope`. What do you add?
:::
- [x] A ClusterRole that may read namespaces, and its binding
- [ ] A rule for namespaces in the Role that it already has
- [ ] The role `cluster-admin`, because the message says cluster
:::explain
"At the cluster scope" is the clue: a Role cannot give rights outside of its namespace. Give exactly the verbs that were refused, and
nothing wider.
:::
:::

:::step{type=recap}
You can now:

- add a kind to the Kubernetes API with a CRD: group, versions, names, scope, printer columns, a status subresource;
- write an OpenAPI schema that refuses malformed objects, and test it with server dry runs;
- explain what an operator is, and why a good one is level-based and sets owner references;
- run an operator in Python with kopf, with its own ServiceAccount, the exact Role and ClusterRole it needs, and a
  NetworkPolicy to the API server;
- tell rights in one namespace from rights in the whole cluster, and find the missing ones in the Forbidden messages, instead of
  granting everything.

Next, chapter 24, the last: release day. One checklist for everything this course built, and a drill that breaks
Busboard on purpose to prove it heals.
:::

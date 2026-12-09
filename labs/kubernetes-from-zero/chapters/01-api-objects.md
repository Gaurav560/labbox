:::step{type=story title="One door into the cluster"}
In chapter 0 you typed `kubectl apply`, and a pod appeared. Before moving the rest of Busboard, it pays to know what
really happened, because everything in Kubernetes happens the same way.

There is exactly **one door** into a cluster: the **API server**. kubectl talks to it. The scheduler talks to it. The
kubelet on every node talks to it. Controllers talk to it. None of them talk to each other directly. Each one reads
objects from the API server, does its job, and writes what it saw back. If you understand that door (what it stores,
how you ask it things, how you change things through it) you understand how every part of Kubernetes works, including
the ones you will meet only later.

:::mission
Watch kubectl make plain HTTP requests, list every kind of object this cluster knows, see spec and status side by side,
choose between `create` and `apply`, and give Busboard its own namespace with labels.
:::
:::

:::step{type=concept title="kubectl is an HTTP client"}
A manual telephone exchange worked the same way: no telephone was wired to another, every call went through the switchboard, and the operator connected it. The API server is the cluster's switchboard.

:::photo{src="/lesson-images/kubernetes/switchboard-operators.webp" alt="Two women in uniform at a large telephone switchboard, one kneeling to connect a cable, both holding telephone handsets, rows of jacks and cords above them" credit="U.S. Army Signal Corps (National Archives)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3APFC_Gladys_Bellon%2C_Basile%2C_Louisiana%2C_one_of_the_27_WAC_switchboard_operators_flown_from_Paris_for_the_Potsdam..._-_NARA_-_199010.jpg"}
Switchboard operators of the Women's Army Corps in France, 1944: every call went through the board.
:::

Ask for the pod again, with `-v=6`, which makes kubectl print the requests it sends:

```bash run
kubectl get pod api-solo -v=6 2>&1 | grep Response
```

```text
I1209 16:49:42.597383    9943 round_trippers.go:632] "Response" verb="GET" url="https://127.0.0.1:6443/api/v1/namespaces/default/pods/api-solo" status="200 OK" milliseconds=3
```

That is all `kubectl get pod` is: an HTTPS `GET` to the API server on port **6443**, for the address
`/api/v1/namespaces/default/pods/api-solo`, answered in 3 milliseconds. Every object has an address like that:

| Part of the address | Means |
|---|---|
| `/api/v1` | the core API group, version `v1` (pods, services, namespaces...) |
| `/namespaces/default` | the namespace the object lives in |
| `/pods/api-solo` | the kind (in plural, lower case) and the object's name |

`-v=8` shows the headers too. kubectl announces itself and asks for JSON:

```bash run
kubectl get pod api-solo -v=8 2>&1 | grep -E "Accept:|User-Agent"
```

```text
	Accept: application/json;as=Table;v=v1;g=meta.k8s.io,application/json;as=Table;v=v1beta1;g=meta.k8s.io,application/json
	User-Agent: kubectl/v1.37.3 (linux/amd64) kubernetes/f81a9c5
```

So any program that speaks HTTPS can drive Kubernetes, and many do: CI systems, dashboards, operators (chapter 23).
But not anyone. Try the same address with `curl` and no credentials:

```bash run
curl -sk https://127.0.0.1:6443/api/v1/namespaces/default/pods
```

```text
{
  "kind": "Status",
  "apiVersion": "v1",
  "metadata": {},
  "status": "Failure",
  "message": "Unauthorized",
  "reason": "Unauthorized",
  "code": 401
}
```

kubectl got in because it reads a **kubeconfig** file: the server's address, plus a client certificate that proves who
you are. Here it is `/etc/rancher/k3s/k3s.yaml` (the variable `KUBECONFIG` points to it). On a laptop it is usually
`~/.kube/config`. Who may do what is chapter 16. The raw way to ask, with kubectl's credentials:

```bash run
kubectl get --raw /api/v1/namespaces/default/pods/api-solo | jq "{kind, name: .metadata.name, phase: .status.phase, podIP: .status.podIP}"
```

```text
{
  "kind": "Pod",
  "name": "api-solo",
  "phase": "Running",
  "podIP": "10.252.0.7"
}
```
:::

:::step{type=try title="Every kind of object"}
`kubectl api-resources` lists every kind this API server knows:

```bash run
kubectl api-resources | wc -l
kubectl api-resources | grep -E "^(NAME|pods|namespaces|deployments|services|configmaps|secrets|nodes) "
```

```text
76
NAME                                SHORTNAMES   APIVERSION                        NAMESPACED   KIND
configmaps                          cm           v1                                true         ConfigMap
namespaces                          ns           v1                                false        Namespace
nodes                               no           v1                                false        Node
pods                                po           v1                                true         Pod
secrets                                          v1                                true         Secret
services                            svc          v1                                true         Service
deployments                         deploy       apps/v1                           true         Deployment
nodes                                            metrics.k8s.io/v1beta1            false        NodeMetrics
pods                                             metrics.k8s.io/v1beta1            true         PodMetrics
```

75 kinds (76 lines with the header). The columns:

| Column | Means |
|---|---|
| `SHORTNAMES` | what you may type instead: `kubectl get po`, `kubectl get svc`, `kubectl get deploy` |
| `APIVERSION` | the group and version: `v1` is the core group; `apps/v1` is the group `apps`, where Deployments live |
| `NAMESPACED` | `true`: each object belongs to a namespace; `false`: one per cluster (nodes, namespaces themselves) |
| `KIND` | the name you write after `kind:` in a manifest |

The two `metrics.k8s.io` lines come from metrics-server, an add-on: anyone can add new kinds to the API, and
chapter 23 adds one of your own.

You never need to remember a manifest's fields. `kubectl explain` prints the documentation of any field, straight from
the API server:

```bash run
kubectl explain pod.spec.containers.imagePullPolicy | head -12
```

```text
KIND:       Pod
VERSION:    v1

FIELD: imagePullPolicy <string>
ENUM:
    Always
    IfNotPresent
    Never

DESCRIPTION:
    Image pull policy. One of Always, Never, IfNotPresent. Defaults to Always if
    :latest tag is specified, or IfNotPresent otherwise. Cannot be updated. More
```

`kubectl explain pod.spec` lists every field a pod's spec may have; add `--recursive` for the whole tree.
:::

:::step{type=concept title="Spec and status"}
Every object you have met has two halves:

| Half | Written by | Says |
|---|---|---|
| **`spec`** | you (through kubectl) | what you **want** |
| **`status`** | the cluster (controllers, the kubelet) | what **is** |

Look at where they sit in the pod you applied:

```bash run
kubectl get pod api-solo -n busboard -o yaml | grep -n -E "^(apiVersion|kind|metadata|spec|status):"
```

```text
1:apiVersion: v1
2:kind: Pod
3:metadata:
16:spec:
70:status:
```

Your manifest's `spec` was 7 lines. The stored one is 54. The API server filled in a **default** for every field you
left out:

```bash run
kubectl get pod api-solo -n busboard -o jsonpath="restartPolicy={.spec.restartPolicy} dnsPolicy={.spec.dnsPolicy} grace={.spec.terminationGracePeriodSeconds} scheduler={.spec.schedulerName} serviceAccount={.spec.serviceAccountName} node={.spec.nodeName}{'\n'}"
```

```text
restartPolicy=Always dnsPolicy=ClusterFirst grace=30 scheduler=default-scheduler serviceAccount=default node=lab
```

`restartPolicy=Always` is why the killed container in chapter 0 came back. `grace=30` is the time a container gets
between "please stop" and being killed (chapter 19). `nodeName=lab` was written by the scheduler: picking a node *is*
writing that field.

The status is what the kubelet reports. Its **conditions** are a checklist:

```bash run
kubectl get pod api-solo -n busboard -o jsonpath="{range .status.conditions[*]}{.type}={.status} {end}{'\n'}"
```

```text
PodReadyToStartContainers=True Initialized=True Ready=True ContainersReady=True PodScheduled=True 
```

The spec says the image is `busboard-api:1.1.0`; the status says exactly which image that turned out to be:

```bash run
kubectl get pod api-solo -n busboard -o jsonpath="{.spec.containers[0].image}  {.status.containerStatuses[0].imageID}{'\n'}"
```

```text
busboard-api:1.1.0  docker://sha256:118e6cc4a4aa3097a1ba2219385550a043716000384abc0144961eb13cc944c5
```

A thermostat is the oldest controller in most homes. You set a temperature (the spec); it measures the room (the status); when they differ, it switches the heating on or off, and then it measures again, for ever.

:::photo{src="/lesson-images/kubernetes/thermostat-dial.webp" alt="A simple white wall thermostat with a round dial marked from 5 to 30 degrees Celsius" credit="M.Minderhoud" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AThermostaat1.jpg"}
A thermostat: a setting, a measurement, and a loop between them.
:::

That is the whole design of Kubernetes: **you write spec, controllers write status, and each controller loops for
ever**: read the spec, look at the world, act to make the world match, write status, repeat. Engineers call it a
**reconcile loop** (or a control loop, like a thermostat: the setting is the spec, the room's temperature is the
status, and the heater acts on the difference).

Every change bumps the object's **resourceVersion**, which is how watchers notice changes without asking again and
again:

```bash run
kubectl get pod api-solo -n busboard -o jsonpath="rv={.metadata.resourceVersion}{'\n'}"; kubectl label pod api-solo -n busboard demo=yes >/dev/null; kubectl get pod api-solo -n busboard -o jsonpath="rv={.metadata.resourceVersion}{'\n'}"; kubectl label pod api-solo -n busboard demo- >/dev/null
```

```text
rv=1032
rv=1046
```
:::

:::step{type=predict title="Guess first" file="01-api-objects/k8s/namespace.yaml" line="1-6"}
:::question
You run `kubectl create -f k8s/namespace.yaml`, then the same command again. What does the second one do?
:::
- [ ] Nothing: it sees the namespace exists and is happy
- [x] It fails with AlreadyExists: create means "make a new one"
- [ ] It makes a second namespace with the same name
:::explain
`create` is imperative: "make this object". The second time, there is one already, so the API server refuses.
`apply` is declarative: "make it look like this file", which works whether the object exists or not.
:::
:::

:::step{type=try title="create, apply, dry runs and diff"}
See both, on a namespace:

```bash run
cd /workspace/01-api-objects && kubectl create -f k8s/namespace.yaml; kubectl create -f k8s/namespace.yaml; kubectl apply -f k8s/namespace.yaml
```

```text
namespace/busboard created
Error from server (AlreadyExists): error when creating "k8s/namespace.yaml": namespaces "busboard" already exists
Warning: resource namespaces/busboard is missing the kubectl.kubernetes.io/last-applied-configuration annotation which is required by kubectl apply. kubectl apply should only be used on resources created declaratively by either kubectl create --save-config or kubectl apply. The missing annotation will be patched automatically.
namespace/busboard configured
```

The warning explains how `apply` works. It keeps a copy of the file you last applied (in an annotation on the
object), and on the next apply it compares three things: that copy, your new file, and the live object. Fields you
removed from the file are removed from the object; fields someone else set are left alone. `create` keeps no such
copy, so mixing them confuses it. **Use `apply` for anything kept in files.** Use `create` (and `run`, `expose`) for
one-off experiments.

Before changing a real cluster, ask what would happen. `--dry-run=server` sends the request through every check the
API server makes (validation, defaults, admission rules from chapter 17), then stores nothing:

```bash run
kubectl apply -f k8s/api-pod.yaml --dry-run=server; kubectl apply -f k8s/api-pod.yaml; kubectl apply -f k8s/api-pod.yaml
```

```text
pod/api-solo created (server dry run)
pod/api-solo created
pod/api-solo unchanged
```

`unchanged` is apply's way of saying "it already looks like that". And `kubectl diff` shows what an apply *would*
change, as a diff against the live object. Here, a copy of the file with one label changed:

```bash run
sed "s/component: api/component: api-v2/" k8s/api-pod.yaml > /tmp/changed.yaml; kubectl diff -f /tmp/changed.yaml | tail -6
```

```text
   labels:
-    app.kubernetes.io/component: api
+    app.kubernetes.io/component: api-v2
     app.kubernetes.io/part-of: busboard
   name: api-solo
   namespace: busboard
```

`kubectl diff` exits with 1 when there are differences and 0 when there are none, so a script (or a CI pipeline) can
ask "is the cluster what the files say?". Chapter 21 builds on that.
:::

:::step{type=concept title="Namespaces and labels"}
A **namespace** is a named group of objects inside one cluster. Names only have to be unique inside a namespace, so
right now the cluster holds two pods called `api-solo`:

```bash run
kubectl get pods -A --field-selector metadata.name=api-solo
```

```text
NAMESPACE   NAME       READY   STATUS    RESTARTS        AGE
busboard    api-solo   1/1     Running   0               7s
default     api-solo   1/1     Running   1 (2m44s ago)   3m19s
```

(`-A` means all namespaces.) A new cluster has four:

```bash run
kubectl get ns
```

```text
NAME              STATUS   AGE
default           Active   5m25s
kube-node-lease   Active   5m25s
kube-public       Active   5m25s
kube-system       Active   5m25s
```

`kube-system` holds the cluster's own parts (DNS, metrics-server, storage). `default` is where objects go when no
namespace is given, which is why chapter 0's pod landed there. Teams give each application (and often each
environment) its own namespace, because so much hangs on it: access rules (chapter 16), security levels (17), network
rules (18) and resource quotas all work per namespace. And deleting a namespace deletes everything in it.

A **label** is a `key: value` pair on any object. Labels mean nothing to Kubernetes by themselves; they exist so you
(and controllers) can **select** objects:

```bash run
kubectl get pods -A -l app.kubernetes.io/part-of=busboard --show-labels
```

```text
NAMESPACE   NAME       READY   STATUS    RESTARTS   AGE   LABELS
busboard    api-solo   1/1     Running   0          1s    app.kubernetes.io/component=api,app.kubernetes.io/part-of=busboard
```

A selector can also ask for a set of values: `-l "app.kubernetes.io/component in (api,web)"`. Kubernetes recommends a
small set of label names that every tool understands; Busboard uses two of them on everything from now on:

| Label | Busboard's value | Means |
|---|---|---|
| `app.kubernetes.io/part-of` | `busboard` | the application this object belongs to |
| `app.kubernetes.io/component` | `api`, `feed`, `web`, `db`, `cache` | its role inside the application |

Selecting by label is how a Service finds its pods (chapter 4), how a Deployment counts its copies (chapter 3) and how
a network rule says who may talk to whom (chapter 18). A label typo there is a classic outage, so get the habit now.
:::

:::step{type=task task=namespace_and_pod title="Your turn: Busboard's namespace" file="01-api-objects/k8s/api-pod.yaml" line="4-6"}
1. In `01-api-objects/k8s/namespace.yaml`, replace the TODO with a `labels:` block holding
   `app.kubernetes.io/part-of: busboard`.
2. In `01-api-objects/k8s/api-pod.yaml`, replace the TODO with the namespace `busboard` and a `labels:` block with
   both of Busboard's labels (part of busboard, component api).
3. Apply the namespace first, then the whole folder (`-f k8s/` applies every file in it), wait for the pod, and
   delete chapter 0's pod from the `default` namespace:

```bash run
cd /workspace/01-api-objects && kubectl apply -f k8s/namespace.yaml && kubectl apply -f k8s/ && kubectl wait --for=condition=Ready pod/api-solo -n busboard --timeout=60s && kubectl delete pod api-solo -n default
```

The usual slips:

- **`the namespace from the provided object "busboard" does not match the namespace "default"`**: you passed `-n
  default` (or your kubectl has another default namespace) while the file says `busboard`. Drop the `-n`.
- **`namespaces "busboard" not found`**: the pod was applied before its namespace existed. A folder is applied in
  file-name order, and `api-pod.yaml` comes before `namespace.yaml`, so applying only the folder fails for the pod the
  first time and works the second. That is why step 3 applies the namespace on its own first.
- **Labels written under `spec`**: they belong under `metadata`. The API server rejects an unknown field under
  `spec` with `strict decoding error: unknown field "spec.labels"`.

Press **Check**. It also checks the pod was applied rather than created (the API server records which tool last
changed each field: `kubectl get pod api-solo -n busboard -o yaml --show-managed-fields`).
:::

:::step{type=concept title="Asking the cluster anything"}
Any value in any object can be pulled out with **jsonpath**, a small query language: `{.spec.podCIDR}` means "the
field podCIDR inside spec". Four facts about this cluster, each from a different place:

```bash run
kubectl get node lab -o jsonpath="{.spec.podCIDR}{'\n'}"
kubectl get svc -n kube-system kube-dns -o jsonpath="{.spec.clusterIP}{'\n'}"
kubectl get --raw /api/v1/nodes/lab/proxy/configz | jq -c "{cgroupDriver: .kubeletconfig.cgroupDriver, maxPods: .kubeletconfig.maxPods, systemReserved: .kubeletconfig.systemReserved}"
```

```text
10.252.0.0/24
10.253.0.10
{"cgroupDriver":"cgroupfs","maxPods":110,"systemReserved":{"cpu":"14000m","memory":"13707Mi"}}
```

| Fact | Where | Means |
|---|---|---|
| `10.252.0.0/24` | the node's `spec.podCIDR` | the 256 addresses this node gives its pods (`api-solo` got `10.252.0.7`) |
| `10.253.0.10` | the Service `kube-dns` | the cluster's DNS server: every pod asks it to turn names into addresses (chapter 4) |
| `cgroupfs` | the kubelet's live configuration, `/configz` | how the kubelet creates the cgroups that hold each pod's limits (chapter 11) |
| `maxPods 110` | the same | the most pods one node will run, the usual default |

The last value is this machine's own: the kubelet reads the whole server's memory and CPUs, and LabBox reserves
everything above your machine's 2 CPUs and 2 GB, so the scheduler plans with what you really have.

`/api/v1/nodes/lab/proxy/configz` is the API server passing your request on to the kubelet on node `lab`: one more
door that goes through the one door.
:::

:::step{type=task task=cluster_facts title="Your turn: four facts from the live cluster" file="01-api-objects/answers.txt" line="2-5"}
Fill `01-api-objects/answers.txt` with four values, each read from this cluster with the commands above (or your
own):

1. `pod_cidr`: the pod address range of the node `lab`.
2. `dns_ip`: the address of the cluster's DNS Service.
3. `deployment_api`: the API group and version of the kind `Deployment`, as `kubectl api-resources` shows it.
4. `cgroup_driver`: the kubelet's cgroup driver.

Check compares each value with what the cluster says at that moment.

Press **Check**.
:::

:::step{type=history title="Why everything is an object"}
In 2016 five Google engineers who had built Borg, Omega and Kubernetes (Brendan Burns, Brian Grant, David Oppenheimer,
Eric Brewer and John Wilkes) published what they had learned in a paper, "Borg, Omega, and Kubernetes", in the ACM
journal *Queue*. Three of its lessons are what you used in this chapter.

**One API server, and nothing else talks to the store.** Borg had grown many ways for its parts to reach shared state.
Omega put all state in one store that every part read and wrote, which was flexible but let any part corrupt it.
Kubernetes kept the shared state and put a single API server in front of it, which checks every write. That store is
usually **etcd**, a small, reliable key-value database written by CoreOS in 2013; on this machine k3s uses **kine**,
an adapter that keeps the same data in SQLite.

**Labels, not job names.** Borg grouped tasks into "jobs" by name, and teams encoded meaning into long names
(`prod-api-europe-v2`) and then parsed them. Kubernetes gave every object free-form labels and made selectors the way
to group them, so one pod can belong to a Service, a Deployment and a monitoring rule at the same time.

**Small controllers, each with one loop.** Instead of one big brain, many small controllers each watch one kind of
object and reconcile it. That is why new kinds can be added (the metrics lines in `api-resources`, the operator in
chapter 23) without changing Kubernetes itself.

The files themselves are YAML, a data format first published in 2001 whose name stands for "YAML Ain't Markup
Language". Kubernetes reads JSON as well; YAML won because people can write comments in it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between an object's spec and its status?
:::
- [x] The spec is what you asked for; the status is what the cluster observed, written by controllers and the kubelet
- [ ] The spec is the YAML file; the status is the same data stored in the cluster
- [ ] The spec is for pods only; other objects have only a status
:::explain
You write spec (through kubectl); the cluster writes status. Controllers loop for ever to make the world match the
spec, and report what they see in the status.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why use `kubectl apply -f` rather than `kubectl create -f` for Busboard's files?
:::
- [ ] apply is faster
- [x] apply works whether the object exists or not, and changes it to match the file, so the same files can be applied again after every edit
- [ ] create cannot read YAML files
:::explain
create says "make a new one" and fails if it exists. apply says "make it look like this", compares with what it last
applied, and changes only what differs.
:::
:::

:::step{type=recap}
You can now:

- explain that every part of Kubernetes goes through one API server, and that kubectl is an HTTPS client (`-v=6`,
  `get --raw`) authenticated by a kubeconfig;
- list the kinds a cluster knows (`api-resources`) and read any field's documentation (`explain`);
- tell spec (what you want) from status (what is), and describe the reconcile loop;
- choose `apply` for files and `create` for experiments, and check changes first with `--dry-run=server` and `diff`;
- use namespaces, and label and select objects with Kubernetes' recommended labels;
- pull any value out of the cluster with jsonpath.

Next, chapter 2: inside a pod. Containers that run before your app (init containers), next to it (sidecars), and
what a pod does when one of them fails.
:::

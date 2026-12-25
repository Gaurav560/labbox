:::step{type=story title="One door into the cluster"}
In chapter 0 you typed `kubectl apply`, and a pod appeared. Before moving the rest of Busboard, it pays to know what
really happened, because everything in Kubernetes happens the same way.

There is exactly **one door** into a cluster: the **API server**. kubectl talks to it. The scheduler talks to it. The
kubelet on every node talks to it. Controllers talk to it. None of them talk to each other directly. Each one reads
objects from the API server, does its job, and writes what it saw back. If you understand that door (what it stores,
how you ask it things, how you change things through it) you understand how every part of Kubernetes works, including
the ones you will meet only later.

:::tip
**Where each chapter starts.** From here on, every chapter builds on the cluster as the chapters before left it. This one
starts with `api-solo`, chapter 0's pod. You may jump, too: when you open a chapter, the page first adds what the chapters that you
skipped would have made. On a new machine, or after **Reset lab**, that is all of Busboard, and takes one to five minutes.

What you made yourself stays as it is. So if you leave a task half done, a later chapter may miss something. And if you only had a look
at a later chapter and come back, the cluster is ahead of your lesson. In both cases, ask for a clean start:
`bash /lab/setup/busboard.sh 1` puts the cluster to the start of chapter 1, and the same with another number to the start of that
chapter. It deletes what Busboard has in the cluster and builds it again. Your files in `/workspace` stay as they are.
:::

:::mission
Watch kubectl make plain HTTP requests, list every kind of object this cluster knows, see spec and status side by side,
choose between `create` and `apply`, and give Busboard its own namespace with labels.
:::
:::

:::step{type=concept title="kubectl is an HTTP client"}
The API server is an ordinary web service, and `kubectl` is a client that sends it HTTPS requests. An old telephone
exchange had the same shape: no telephone was wired to another, every call went through the switchboard, and an operator
connected it.

:::photo{src="/lesson-images/kubernetes/switchboard-operators.webp" alt="A woman and a man in uniform kneeling beside a tall frame of telephone cables, both with a handset at the ear; she touches a contact, and a test set stands on the floor in front of them" credit="U.S. Army Signal Corps (National Archives)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3APFC_Gladys_Bellon%2C_Basile%2C_Louisiana%2C_one_of_the_27_WAC_switchboard_operators_flown_from_Paris_for_the_Potsdam..._-_NARA_-_199010.jpg"}
Testing the lines behind the Victory switchboard at the U.S. headquarters in Babelsberg, Germany, July 1945: every call went through it.
:::

Ask for the pod again, with `-v=6`, which makes kubectl print the requests it sends:

```bash run
kubectl get pod api-solo -v=6 2>&1 | grep Response
```

```text
I1223 21:13:39.419728   24708 round_trippers.go:632] "Response" verb="GET" url="https://127.0.0.1:6443/api/v1/namespaces/default/pods/api-solo" status="200 OK" milliseconds=3
```

That is all `kubectl get pod` is: an HTTPS `GET` to the API server on port **6443**, for the address
`/api/v1/namespaces/default/pods/api-solo`, answered in a few milliseconds. (The first part of the line is a log header:
the date, the time and the source file. You may see two more lines before it, for `/api` and `/apis`: the first time,
kubectl asks which kinds of objects there are, and it remembers the answer for a while.) Every object has an address
like that:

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
	User-Agent: kubectl/v1.37.4 (linux/amd64) kubernetes/f1f5c45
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
  "podIP": "10.252.0.21"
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
chapter 23 adds one of your own. Their version, `v1beta1`, has the word **beta** in it (some have `alpha`). Such a version may
still change, and one day it is taken away. A manifest names the version that this list shows, and chapter 14 meets a file
that is too old for the cluster.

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
kubectl get pod api-solo -o yaml | grep -n -E "^(apiVersion|kind|metadata|spec|status):"
```

```text
1:apiVersion: v1
2:kind: Pod
3:metadata:
13:spec:
67:status:
```

Your manifest's `spec` was 7 lines. The stored one is 54. The API server filled in a **default** for every field
you left out. `-o jsonpath=...` prints single fields instead of the whole object: `{.spec.restartPolicy}` is the field
`restartPolicy` inside `spec`.

```bash run
kubectl get pod api-solo -o jsonpath="restartPolicy={.spec.restartPolicy} dnsPolicy={.spec.dnsPolicy} grace={.spec.terminationGracePeriodSeconds} scheduler={.spec.schedulerName} serviceAccount={.spec.serviceAccountName} node={.spec.nodeName}{'\n'}"
```

```text
restartPolicy=Always dnsPolicy=ClusterFirst grace=30 scheduler=default-scheduler serviceAccount=default node=lab
```

`restartPolicy=Always` is why the killed container in chapter 0 came back. `grace=30` is the time a container gets
between "please stop" and being killed (chapter 19). `nodeName=lab` was written by the scheduler: picking a node *is*
writing that field.

The status is what the kubelet reports. Its **conditions** are a checklist:

```bash run
kubectl get pod api-solo -o jsonpath="{range .status.conditions[*]}{.type}={.status} {end}{'\n'}"
```

```text
PodReadyToStartContainers=True Initialized=True Ready=True ContainersReady=True PodScheduled=True 
```

The spec says the image is `busboard-api:1.1.0`; the status says exactly which image that turned out to be:

```bash run
kubectl get pod api-solo -o jsonpath="{.spec.containers[0].image}  {.status.containerStatuses[0].imageID}{'\n'}"
```

```text
busboard-api:1.1.0  docker://sha256:cccd578409f94d2f60ac187bed046b18796d3c3c90ee0335693ab30e21a0086b
```

(Your long number may be another one. It names one exact build of the image.)

A thermostat is the oldest controller in most homes. You set a temperature (the spec); it measures the room (the
status); when they differ, it switches the heating on or off, and then it measures again, for ever.

:::photo{src="/lesson-images/kubernetes/thermostat-dial.webp" alt="A simple white wall thermostat with a round dial marked from 5 to 30 degrees Celsius" credit="M.Minderhoud" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AThermostaat1.jpg"}
A thermostat: a setting, a measurement, and a loop between them.
:::

That is the whole design of Kubernetes: **you write spec, controllers write status, and each controller loops for
ever**: read the spec, look at the world, act to make the world match, write status, repeat. Engineers call it a
**reconcile loop**, or a control loop.

Every change gives the object a new **resourceVersion**, which is how a controller that watches notices changes
without asking again and again. Print it, change something small (add a label, then take it off again), and print it once
more:

```bash run
kubectl get pod api-solo -o jsonpath="resourceVersion={.metadata.resourceVersion}{'\n'}"
kubectl label pod api-solo demo=yes
kubectl label pod api-solo demo-
kubectl get pod api-solo -o jsonpath="resourceVersion={.metadata.resourceVersion}{'\n'}"
```

```text
resourceVersion=1211
pod/api-solo labeled
pod/api-solo unlabeled
resourceVersion=1225
```
:::

:::step{type=predict title="Guess first" file="01-api-objects/practice/namespace.yaml" line="1-7"}
:::question
You run `kubectl create -f practice/namespace.yaml`, then the same command again. What does the second one do?
:::
- [ ] Nothing: it sees that the namespace exists and prints `unchanged`
- [ ] It replaces the namespace with a new, empty one of the same name
- [x] It fails with `AlreadyExists`: create means "make a new one"
:::explain
`create` is imperative: "make this object". The second time, there is one already, so the API server refuses.
`apply` is declarative: "make it look like this file", which works whether the object exists or not.
:::
:::

:::step{type=try title="create, apply, dry runs and diff" file="01-api-objects/practice/clock.yaml" line="1-15"}
A **namespace** is a named group of objects inside a cluster; the next step says more about it. The folder `practice/`
holds two small, complete manifests: a namespace named `practice`, and a pod named `clock` that lives in it. Open both
files and look at their `metadata` before you go on.

See `create` and `apply` on the namespace:

```bash run
cd /workspace/01-api-objects && kubectl create -f practice/namespace.yaml; kubectl create -f practice/namespace.yaml; kubectl apply -f practice/namespace.yaml
```

```text
namespace/practice created
Error from server (AlreadyExists): error when creating "practice/namespace.yaml": namespaces "practice" already exists
Warning: resource namespaces/practice is missing the kubectl.kubernetes.io/last-applied-configuration annotation which is required by kubectl apply. kubectl apply should only be used on resources created declaratively by either kubectl create --save-config or kubectl apply. The missing annotation will be patched automatically.
namespace/practice configured
```

The warning explains how `apply` works. It keeps a copy of the file you last applied (in an **annotation**, a note on
the object), and on the next apply it compares three things: that copy, your new file, and the live object. Fields you
removed from the file are removed from the object; fields someone else set are left alone. `create` keeps no such
copy, so mixing them confuses it. **Use `apply` for anything kept in files.** Use `create` (and `run`, `expose`) for
one-off experiments.

Before changing a real cluster, ask what would happen. `--dry-run=server` sends the request through every check the
API server makes (validation, defaults, the admission rules of chapter 17), then stores nothing. Here: a dry run, then
the real thing, then the real thing once more:

```bash run
cd /workspace/01-api-objects && kubectl apply -f practice/clock.yaml --dry-run=server; kubectl apply -f practice/clock.yaml; kubectl apply -f practice/clock.yaml
```

```text
pod/clock created (server dry run)
pod/clock created
pod/clock unchanged
```

`unchanged` is apply's way of saying "it already looks like that". And `kubectl diff` shows what an apply *would*
change, as a diff against the live object. Here, a copy of the file with one label changed:

```bash run
cd /workspace/01-api-objects && sed "s/component: clock/component: watch/" practice/clock.yaml > /tmp/changed.yaml; kubectl diff -f /tmp/changed.yaml | tail -6
```

```text
   labels:
-    app.kubernetes.io/component: clock
+    app.kubernetes.io/component: watch
     app.kubernetes.io/part-of: practice
   name: clock
   namespace: practice
```

`kubectl diff` exits with 1 when there are differences and 0 when there are none, so a script (or a CI pipeline) can
ask "is the cluster what the files say?". Chapter 21 builds on that.
:::

:::step{type=concept title="Namespaces and labels" file="01-api-objects/practice/clock.yaml" line="4-9"}
A **namespace** is a named group of objects inside one cluster. A new cluster has four of them, and you just made a
fifth:

```bash run
kubectl get namespaces
```

```text
NAME              STATUS   AGE
default           Active   6m3s
kube-node-lease   Active   6m3s
kube-public       Active   6m3s
kube-system       Active   6m3s
practice          Active   6s
```

`kube-system` holds the cluster's own parts (DNS, metrics-server, storage). `default` is where objects go when no
namespace is given, which is why chapter 0's pod landed there. `kubectl get` looks into one namespace at a time:
`default`, or the one you name with `-n`. `-A` means all of them:

```bash run
kubectl get pods; kubectl get pods -n practice; kubectl get pods -A
```

```text
NAME       READY   STATUS    RESTARTS   AGE
api-solo   1/1     Running   0          43s
NAME    READY   STATUS    RESTARTS   AGE
clock   1/1     Running   0          6s
NAMESPACE     NAME                                     READY   STATUS    RESTARTS   AGE
default       api-solo                                 1/1     Running   0          43s
kube-system   coredns-b665f9f77-b4blr                  1/1     Running   0          5m53s
kube-system   local-path-provisioner-6bdf7ff66-db5nz   1/1     Running   0          5m53s
kube-system   metrics-server-7ff696777f-28262          1/1     Running   0          5m53s
practice      clock                                    1/1     Running   0          6s
```

:::tip
Tired of typing `-n`? On a cluster of your own, one command changes the namespace that kubectl uses when you name none:
`kubectl config set-context --current --namespace=busboard`. This course goes on writing `-n busboard`, so that every command
works as it stands, whichever chapter you open first.
:::

Names only have to be unique inside a namespace: a pod called `clock` could live in `default` as well. Teams give each
application (and often each environment) its own namespace, because so much hangs on it: access rules (chapter 16),
security levels (17), network rules (18) and resource quotas (11) all work per namespace.

A **label** is a `key: value` pair under an object's `metadata`. Labels mean nothing to Kubernetes by themselves; they
exist so that you (and controllers) can **select** objects. `-l` selects, `--show-labels` prints them:

```bash run
kubectl get pods -A -l app.kubernetes.io/part-of=practice --show-labels
```

```text
NAMESPACE   NAME    READY   STATUS    RESTARTS   AGE   LABELS
practice    clock   1/1     Running   0          7s    app.kubernetes.io/component=clock,app.kubernetes.io/part-of=practice
```

A selector can also ask for a set of values: `-l "app.kubernetes.io/component in (api,web)"`. Kubernetes recommends a
small set of label names that every tool understands; Busboard uses two of them on everything from now on:

| Label | Busboard's value | Means |
|---|---|---|
| `app.kubernetes.io/part-of` | `busboard` | the application this object belongs to |
| `app.kubernetes.io/component` | `api`, `feed`, `web`, `db`, `cache` | its role inside the application |

Selecting by label is how a Service finds its pods (chapter 4), how a Deployment counts its copies (chapter 3) and how
a network rule says who may talk to whom (chapter 18). A label typo there is a classic outage, so get the habit now.

One more thing about namespaces: deleting one deletes **everything in it**, without asking. That is how you clean up
after the practice:

```bash run
kubectl delete namespace practice; kubectl get pods -A -l app.kubernetes.io/part-of=practice
```

```text
namespace "practice" deleted
No resources found
```
:::

:::step{type=task task=namespace_and_pod title="Your turn: Busboard's namespace" file="01-api-objects/k8s/api-pod.yaml" line="4-6"}
Give Busboard a home of its own, and move its API into it. The two files are in `01-api-objects/k8s/`; the files in
`practice/` show the shape with other names.

1. `k8s/namespace.yaml`: give the namespace `busboard` the label that says it is part of Busboard.
2. `k8s/api-pod.yaml`: put the pod into the namespace `busboard`, and give it both of Busboard's labels (it is part of
   busboard, and its component is the api).
3. Apply the namespace first, then the whole folder (`-f k8s/` applies every file in it), and wait for the pod:

```bash run
cd /workspace/01-api-objects && kubectl apply -f k8s/namespace.yaml && kubectl apply -f k8s/ && kubectl wait --for=condition=Ready pod/api-solo -n busboard --timeout=60s; kubectl get pods -A --field-selector metadata.name=api-solo
```

```text
namespace/busboard created
pod/api-solo created
namespace/busboard unchanged
pod/api-solo condition met
NAMESPACE   NAME       READY   STATUS    RESTARTS   AGE
busboard    api-solo   1/1     Running   0          2s
default     api-solo   1/1     Running   0          62s
```

Two pods with the same name, each in its own namespace.

4. Delete the old one, chapter 0's pod in the namespace `default`. The new one stays.

The usual slips:

- **`the namespace from the provided object "busboard" does not match the namespace "default"`**: you passed `-n
  default` while the file says `busboard`. Drop the `-n`.
- **`namespaces "busboard" not found`**: the pod was applied before its namespace existed. A folder is applied in
  file-name order, and `api-pod.yaml` comes before `namespace.yaml`, so applying only the folder fails for the pod the
  first time and works the second. That is why step 3 applies the namespace on its own first.
- **`strict decoding error: unknown field "spec.labels"`**: the labels are written under `spec`. They belong under
  `metadata`, two spaces further in than the word `labels:`.
- **The new pod is in `default` too**: the line `namespace: busboard` is missing under `metadata`.

Press **Check**. It also looks whether the pod was applied rather than created: `apply` leaves its copy of your file on
the object (`kubectl get pod api-solo -n busboard -o yaml` shows it under `annotations`).
:::

:::step{type=concept title="Asking the cluster anything"}
Every value in every object can be asked for by its path. Three ways, from the simplest to the rawest, each with a fact
about this cluster:

```bash run
kubectl get node lab -o jsonpath="{.status.nodeInfo.kernelVersion}{'\n'}"
kubectl get service kubernetes -o jsonpath="{.spec.clusterIP}:{.spec.ports[0].port}{'\n'}"
kubectl api-resources | grep -E "^(NAME|cronjobs) "
kubectl get --raw /api/v1/nodes/lab/proxy/configz | jq -c "{maxPods: .kubeletconfig.maxPods, systemReserved: .kubeletconfig.systemReserved}"
```

```text
7.0.0-48-generic
10.253.0.1:443
NAME                                SHORTNAMES   APIVERSION                        NAMESPACED   KIND
cronjobs                            cj           batch/v1                          true         CronJob
{"maxPods":110,"systemReserved":{"cpu":"14000m","memory":"29299Mi"}}
```

| Fact | Where it is | Means |
|---|---|---|
| the kernel | the node's `status.nodeInfo` | what the node's kubelet reported about its machine |
| `10.253.0.1:443` | the Service `kubernetes`, in `default` | the API server's own address inside the cluster (chapter 4 explains Services) |
| `batch/v1` | the APIVERSION column | what you write after `apiVersion:` in a CronJob's manifest |
| `maxPods` 110 | the kubelet's live configuration, `/configz` | the most pods one node will run, the usual default |
| `systemReserved` | the same | what the scheduler must not count on |

The last value is this machine's own: the kubelet reads the whole server's memory and CPUs, and LabBox reserves
everything above your machine's 2 CPUs and 2 GB, so the scheduler plans with what you really have.

How do you find a path you do not know? Print the whole object and read it (`-o yaml`), or ask for the documentation
(`kubectl explain node.spec`). For `/configz`, `jq .kubeletconfig` prints everything the kubelet is set to.

`/api/v1/nodes/lab/proxy/configz` is the API server passing your request on to the kubelet on node `lab`: one more
door that goes through the one door.
:::

:::step{type=task task=cluster_facts title="Your turn: four facts from the live cluster" file="01-api-objects/answers.txt" line="2-5"}
Find four other facts about this cluster, and write them into `01-api-objects/answers.txt`. The commands of the step
before this one show every technique you need; only the paths are new.

| Line in the file | What it asks for | Where to look |
|---|---|---|
| `pod_cidr` | the range of addresses this node gives its pods | the **spec** of the node `lab` |
| `dns_ip` | the address of the cluster's DNS server, which every pod asks to turn names into addresses | the Service `kube-dns`, in the namespace `kube-system` |
| `autoscaler_api` | what you write after `apiVersion:` for a HorizontalPodAutoscaler, the object that adds copies by itself (chapter 13) | the list of all kinds |
| `cgroup_driver` | how the kubelet creates the **cgroups** that hold each pod's limits (chapter 11): `cgroupfs` or `systemd` | the kubelet's live configuration |

Each answer is one short value on its line. A pod range looks like `10.1.2.0/24`, an address like `10.1.2.3`.

(Newer kubelets ask the container runtime for the cgroup driver. The setting of its own that a kubelet falls back to is
planned to go in Kubernetes 1.39.)

Press **Check**. It compares each value with what the cluster says at that moment.
:::

:::step{type=history title="Why everything is an object"}
In 2016 five Google engineers who had built Borg, Omega and Kubernetes (Brendan Burns, Brian Grant, David Oppenheimer,
Eric Brewer and John Wilkes) published what they had learned in a paper, "Borg, Omega, and Kubernetes", in the ACM
journal *Queue*. Three of its lessons are what you used in this chapter.

**One API server, and nothing else talks to the store.** In Borg, every change went through one large program, the
Borgmaster, which knew all the rules. Omega took that program apart: its parts read and wrote one shared store directly,
and each of them had to bring the rules along, in a library. Kubernetes took the middle way. Its parts are small and
separate, as in Omega, and a single API server stands in front of the store and checks every write. That store is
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
- [x] You write the spec, what you want; the cluster writes the status, what it sees
- [ ] The spec is the YAML file on your disk; the status is the copy that the API server stores
- [ ] The spec holds what can still be changed; the status holds what is fixed for the object's whole life
:::explain
You write spec (through kubectl); the cluster writes status. Controllers loop for ever to make the world match the
spec, and report what they see in the status. Both halves are stored by the API server.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why use `kubectl apply -f` rather than `kubectl create -f` for Busboard's files?
:::
- [ ] `create` skips the API server's validation, so a mistake in the file goes unnoticed
- [x] `apply` works again after every edit: it changes the object to match the file
- [ ] `create` makes the object in the namespace `default`, whatever the file says
:::explain
create says "make a new one" and fails if it exists. apply says "make it look like this", compares with what it last
applied, and changes only what differs. Both go through the same validation, and both use the file's namespace.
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

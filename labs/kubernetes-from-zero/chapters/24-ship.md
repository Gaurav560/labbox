:::step{type=story title="Release morning"}
Twenty-four chapters ago, Busboard's API was one bare pod that was gone for good when you deleted it. Today Busboard runs on Kubernetes the
way a production team runs a service: five components that find each other by name, configuration and secrets outside of the images, a
database with a disk of its own and backups that a restore has proven, probes that tell ready from alive, sizes from measurement, updates
that lose no requests, an autoscaler, a front door, identities with few rights, locked-down pods and networks, budgets for planned work,
metrics and alerts, one chart with a history, and an operator for its routes.

This morning the transport office releases it as **Busboard 1.0**. A release is more than a version number. It is the moment when somebody
checks, item by item, that everything the team once decided is still true. Weeks of incidents and experiments leave changes behind in a
cluster: something switched off to look for a fault, something deleted during a maintenance, something paused "for an hour" and forgotten.
Such a difference between the files and the cluster is called **drift**. Busboard has had exactly that kind of week.

:::tip
**This chapter starts** with Busboard as chapter 23 left it, and with three changes that somebody made by hand during the week. Did
you skip chapters, or is this a new machine? Then the page adds what is missing, in one to four minutes. Is a task of chapter 23
still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 24`. Your files in `/workspace` stay.
:::

:::mission
Read the release checklist, find out what the week changed and put it back, release chart 1.0.0, and then break Busboard on purpose and
report who repaired it.
:::
:::

:::step{type=try title="The checklist" file="24-ship/release_check.py" line="1-9"}
`24-ship/release_check.py` tries out nine things on the running cluster, and prints a line for each. Check uses the same list:

```bash run
cd /workspace/24-ship && python3 release_check.py
```

```text
== release
  FAIL  chart 1.0.0 released: the release busboard does not run version 1.0.0 of the chart (expected: busboard-1.0.0, deployed; found: busboard-0.9.0, deployed)
  PASS  requests and limits: every running container has a memory request and limit
  PASS  probes: startup, readiness, and a liveness probe that asks only the process
  FAIL  pod security and guardrails: busboard would start a pod that runs as root (expected: refused; found: accepted (a dry run))
  PASS  pinned images: every running image has a version in its tag
  PASS  network policies: a default deny, and 8 policies that allow
  FAIL  budgets and autoscaling: a drain would take the only database away right now (expected: refused; found: allowed (a dry run))
  PASS  tokens and secrets: no API token but the operator's; the feed reads its token from a file
  FAIL  backup scheduled: no backup of the database will start tonight (expected: a schedule that runs; found: a schedule that is paused)
5 of 9 pass; add --drill for the drill
```

Each line is one decision from this course:

| Item | Chapter | What has to be true |
|---|---|---|
| chart 1.0.0 released | 22 | the release `busboard` runs version 1.0.0 of the chart |
| requests and limits | 11 | every running container has a memory request and a limit |
| probes | 9 | the API has all three probes, and liveness does not ask what readiness asks |
| pod security and guardrails | 17 | a pod that runs as root is refused, and an image tagged `latest` too |
| pinned images | 0, 17, 21 | every running image has a version in its tag |
| network policies | 18 | everything is denied by default, and some connections are allowed |
| budgets and autoscaling | 13, 19 | a drain cannot take the database or every copy of the API; an autoscaler looks after the API |
| tokens and secrets | 5, 16, 23 | no API token in any pod but the operator's; the feed reads its token from a file |
| backup scheduled | 14, 17 | tonight's backup will start by itself, and its pod is allowed to run |

Four of the nine fail. One of them is the release itself, which has not happened yet. The other three are drift. The list tells you what
goes wrong, and not what somebody did. To find that out is your work.
:::

:::step{type=try title="How to find drift, and a kind that hides" file="24-ship/practice/library-settings.yaml" line="1-9"}
The library has the same trouble on a small scale. Its settings come from a file, and somebody has changed them in the cluster, by hand:
the language, and a banner that the file does not know. `kubectl diff` compares the file with the cluster, and `kubectl apply` puts things
right:

```bash run
cd /workspace/24-ship && kubectl apply -f practice/library-settings.yaml && kubectl patch configmap library-settings -n default -p '{"data":{"LANGUAGE":"hi","BANNER":"closed today"}}' && kubectl diff -f practice/library-settings.yaml | grep "^[-+] "; kubectl apply -f practice/library-settings.yaml; kubectl get configmap library-settings -n default -o jsonpath="{.data}{'\n'}"
```

```text
configmap/library-settings created
configmap/library-settings patched
-  LANGUAGE: hi
+  LANGUAGE: en
configmap/library-settings configured
{"BANNER":"closed today","LANGUAGE":"en","RESULTS_PER_PAGE":"20"}
```

The language is back. The banner is still there, and `diff` did not even show it. `apply` cares only about the fields that stand in the
file. (It would also remove a field that an earlier version of the file had. This one never stood in any file.) A change like that one has
to be found by looking at the object itself, and taken back by hand:

```bash run
kubectl patch configmap library-settings -n default --type merge -p '{"data":{"BANNER":null}}' && kubectl get configmap library-settings -n default -o jsonpath="{.data}{'\n'}"; kubectl delete configmap library-settings -n default
```

```text
configmap/library-settings patched
{"LANGUAGE":"en","RESULTS_PER_PAGE":"20"}
configmap "library-settings" deleted from default namespace
```

So there are three questions for each failing item, in this order:

1. **Is the object there at all?** `kubectl get` lists its kind. If it is gone, its chapter's file brings it back.
2. **Does it differ from its file?** `kubectl diff -f` shows it, and `kubectl apply -f` repairs it.
3. **Has somebody set a field that no file names?** `kubectl get ... -o yaml` shows the whole object. `kubectl patch` or `kubectl label`
   changes the field back.
:::

:::step{type=task task=release_chart title="Your turn: put the week right, release 1.0.0" file="24-ship/charts/busboard/Chart.yaml" line="5-6"}
1. Find the three changes, and put each of them back. The table above says which chapter set the item up, and that chapter's files are still
   in `/workspace`. Where two chapters have a file of the same name, the later one counts. Run the checklist again after every repair. After
   the first one, two changes and the release are left:

```bash run
cd /workspace/24-ship && python3 release_check.py | grep -E "FAIL|of 9"
```

```text
  FAIL  chart 1.0.0 released: the release busboard does not run version 1.0.0 of the chart (expected: busboard-1.0.0, deployed; found: busboard-0.9.0, deployed)
  FAIL  budgets and autoscaling: a drain would take the only database away right now (expected: refused; found: allowed (a dry run))
  FAIL  backup scheduled: no backup of the database will start tonight (expected: a schedule that runs; found: a schedule that is paused)
6 of 9 pass; add --drill for the drill
```

2. Then release. `24-ship/charts/busboard` is chapter 22's chart. Its `Chart.yaml` still has the old version. Make it `1.0.0`: that is the
   chart's own version. `appVersion` stays as it is, because it names the API inside.
3. Upgrade the release `busboard` to this chart, with the same command as in chapter 22, and look at the history and the list:

```bash run
helm history busboard -n busboard --max 3; cd /workspace/24-ship && python3 release_check.py
```

```text
REVISION	UPDATED                 	STATUS    	CHART         	APP VERSION	DESCRIPTION
1       	Thu Dec 24 01:32:52 2026	superseded	busboard-0.9.0	1.3.0      	Install complete
2       	Thu Dec 24 01:34:32 2026	deployed  	busboard-1.0.0	1.3.0      	Upgrade complete
== release
  PASS  chart 1.0.0 released: release busboard, revision 2, chart busboard-1.0.0
  PASS  requests and limits: every running container has a memory request and limit
  PASS  probes: startup, readiness, and a liveness probe that asks only the process
  PASS  pod security and guardrails: a pod that runs as root is refused, and so is an image tagged latest
  PASS  pinned images: every running image has a version in its tag
  PASS  network policies: a default deny, and 8 policies that allow
  PASS  budgets and autoscaling: a drain cannot take the database, nor every copy of the API; the API has an autoscaler
  PASS  tokens and secrets: no API token but the operator's; the feed reads its token from a file
  PASS  backup scheduled: the next backup starts by itself (0 2 * * *, Asia/Kolkata)
9 of 9 pass; add --drill for the drill
```

(Your revision numbers depend on what you did before.)

The usual slips:

- **`kubectl apply` says `unchanged`, and the item still fails**: the third question. The file does not name the field that somebody has set.
- **The file of chapter 19 has a TODO** where a budget should be: that happens if you skipped the chapter. Its table says which value the
  database needs.
- **`chart 1.0.0 released` fails with `busboard-0.9.0`**: did `helm upgrade` get the chart in `24-ship`, and not the one in `22-helm`?

On a real team, the label and the budgets would also stand in a chart or an overlay, and a program would compare that repository with the
cluster every few minutes. Then this kind of week cannot happen unnoticed. That is what the GitOps tools of chapter 21 are for.

Press **Check**.
:::

:::step{type=task task=release_drill title="Your turn: the drill, and its report" file="24-ship/drill-report.txt" line="1-13"}
A release is believed when it has survived a failure. With `--drill`, the script does not only look. It deletes the database's pod, asks for
the eviction that a drain would ask for, and starts a backup:

```bash run
cd /workspace/24-ship && python3 release_check.py --drill | tail -8
```

```text
== drill
  PASS  front door: board.varunpur.local shows live arrivals (1.6 s old)
  PASS  monitoring: Prometheus reads 2 copies of the API
  PASS  database crash: db-0 deleted: the stops were back after 15 s, all 6 of them; the arrivals never stopped
  PASS  drain refused: a drain asked for db-0, and was refused
  PASS  backup runs: a backup ran, and wrote /backups/busboard-20261224-013832.dump
  PASS  front door after the drill: board.varunpur.local shows live arrivals (0.7 s old)
15 of 15 pass
```

Read it as the story of a bad morning. Somebody deleted the only pod of the database, and 15 seconds later the stops were back, all six of
them. In the meantime the board went on showing arrivals: they come from Redis, and only the stops come from Postgres. Then a drain wanted
the machine, and was refused as long as it would have cost the database. At the end, tonight's backup ran already now, and its file is
there. Nobody typed a repair. (Your seconds will differ.)

A drill ends with a report, so that the next person knows what to rely on. Complete `24-ship/drill-report.txt`: four questions, one answer
behind each colon. The script does not answer the first three; the cluster does. Which command shows you who owns a pod, which volumes it
has, and which budgets there are?

Press **Check**. It reads your report and runs the same drill once more.
:::

:::step{type=try title="On your own: the LED display at Old Fort"}
Busboard 1.0 is out, and the next wish is already on the table. At the stop Old Fort hangs an old LED display. It cannot show a web
page. All it can do is fetch a text file every ten seconds, `http://board.varunpur.local/led.txt`, and show it in amber letters. The
developers have written the program for that, and on this machine it runs already:

```bash run
mkdir -p /workspace/24-ship/led && cd /workspace/24-ship/led && cat > led.py <<'END'
"""led.py: plain text for the LED display at Old Fort, which cannot show a web page.
GET /led.txt: the number of each route, and the minutes until its next bus. GET /health: "ok", this program is alive."""
import json, os, signal, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_URL = os.environ["API_URL"]                          # where the arrivals are: http://.../api/arrivals
signal.signal(signal.SIGTERM, lambda *_: os._exit(0))    # asked to stop: stop

def led_txt():
    try:
        routes = json.load(urllib.request.urlopen(API_URL, timeout=3))["routes"]
        return 200, "".join(f"{r['route']:>2} {r['next_min']:>3} min\n" for r in routes)
    except Exception as why:
        print("no arrivals:", why, flush=True)
        return 503, "NO ARRIVALS\n"

class Led(BaseHTTPRequestHandler):
    def do_GET(self):
        pages = {"/led.txt": led_txt, "/health": lambda: (200, "ok\n")}
        status, text = pages.get(self.path, lambda: (404, "not here\n"))()
        self.send_response(status)
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *_):
        pass

ThreadingHTTPServer(("", 8080), Led).serve_forever()
END
API_URL=http://127.0.0.1:30080/api/arrivals timeout 3 python3 led.py & sleep 1; curl -s localhost:8080/led.txt; wait
```

```text
 1   0 min
 4   3 min
 7   3 min
 9  19 min
12  10 min
15   2 min
```

That is the number of each route, and the minutes until its next bus. In the cluster, nobody has ever heard of this program. **Give it a
home there, by all the rules of this course.** Its name is `led`: the name of its Service, which listens on port 80, and its label
`app.kubernetes.io/component`. The release 1.0.0 stays as it is today, so your files go into the folder `24-ship/led`, and not into the
chart.

This time there is no Check, no TODO and no recipe. You are done when all of this is true:

| What you look at | What it must say |
|---|---|
| `/led.txt`, through the front door of chapter 15 | a line for each of the six routes |
| somebody deletes a pod of `led` while the display goes on asking | `200`, every time |
| the doors of chapter 18 | `led` reaches the API, but neither Postgres nor Redis. A pod from outside does not reach `led` |
| the API is gone for a moment | the display reads `NO ARRIVALS`, and every pod of `led` is still ready, with 0 restarts |
| the release checklist | 9 of 9, as before |

You can see all of it in one go. This takes about two minutes:

```bash
cd /workspace/24-ship
ask() { curl -s -m 5 -H "Host: board.varunpur.local" "$@" 127.0.0.1/led.txt; }

echo "== the display"; ask
echo "== one pod of led is deleted, and the display goes on asking"
kubectl delete -n busboard --wait=false $(kubectl get pods -n busboard -l app.kubernetes.io/component=led -o name | head -1)
for i in $(seq 60); do ask -o /dev/null -w "%{http_code}\n"; sleep 0.2; done | sort | uniq -c
echo "== the doors"
for e in "led api 80" "led db 5432" "led cache 6379" "outside led 80"; do bash /workspace/18-network-policy/try-edge.sh $e; done
echo "== the API is gone for a moment"
kubectl scale deployment/api -n busboard --replicas=0; sleep 20; ask
kubectl get pods -n busboard -l app.kubernetes.io/component=led
kubectl scale deployment/api -n busboard --replicas=2; kubectl rollout status deployment/api -n busboard | tail -1
echo "== the release"; python3 release_check.py | tail -1
```

With our solution, it says:

```text
== the display
 1   7 min
 4   2 min
 7   2 min
 9  18 min
12   9 min
15   1 min
== one pod of led is deleted, and the display goes on asking
pod "led-65b44f4c5f-nb7g6" deleted from busboard namespace
     60 200
== the doors
led     -> api   80    open
led     -> db    5432  blocked
led     -> cache 6379  blocked
outside -> led   80    blocked
== the API is gone for a moment
deployment.apps/api scaled
NO ARRIVALS
NAME                   READY   STATUS    RESTARTS   AGE
led-65b44f4c5f-r2tp6   1/1     Running   0          78s
led-65b44f4c5f-z6h7n   1/1     Running   0          107s
deployment.apps/api scaled
deployment "api" successfully rolled out
== the release
9 of 9 pass; add --drill for the drill
```

A wrong result tells you where to look:

| You see | Look here |
|---|---|
| a Deployment with `0/2`, and no pod at all | `kubectl get events -n busboard` says who refused the pods, and why (chapter 17) |
| a page full of HTML | no route knows `/led.txt`, so the web front has answered (chapter 15) |
| `Bad Gateway` | the pods are fine, and nobody lets the Gateway in (chapter 18) |
| `NO ARRIVALS`, although the board shows some | the way from `led` to the API has two ends (chapter 18) |
| `no available server` | no pod of `led` is ready. What does your readiness probe ask? (chapter 9) |

Take as long as you like, tomorrow too. Chapters 0, 4, 9, 11, 15, 17 and 18 have what you need. (To begin again:
`kubectl delete -f /workspace/24-ship/led/`.) One way to do it is further down, in "Go deeper: a home for the LED display".
:::

:::step{type=concept title="What you built, and what one node does not teach"}
Ships are launched once, with ceremony, after every system on board has been checked; the hard work is all in the yard before. Busboard's
launch was the same: a checklist and a drill, after twenty-four chapters of work.

:::photo{src="/lesson-images/kubernetes/ship-launch.webp" alt="A grey naval ship sliding down a slipway at its launch ceremony, with streamers and coloured smoke, and officers in white uniforms watching" credit="Ministry of Defence, India" license="Government Open Data License (India)" source="https://commons.wikimedia.org/wiki/File%3ALaunch_ceremony_of_Anjadip%2C_3rd_of_eight_ships_of_ASW_Shallow_Water_Craft_Project.jpg"}
The launch of INS Anjadip, an Indian Navy anti-submarine craft: a ceremony after the work is done.
:::

In five parts, from one pod to a release:

| Part | Chapters | Busboard ended with |
|---|---|---|
| From Compose to the cluster | 0 to 4 | pods, the API and kubectl, sidecars, Deployments, Services and DNS |
| Busboard on Kubernetes | 5 to 9 | ConfigMaps and Secrets, storage, Postgres as a StatefulSet, the whole board, probes |
| Day-2 operations | 10 to 14 | debugging, requests and limits, rolling updates and rollback, autoscaling, backups |
| Exposed and protected | 15 to 19 | the Gateway API and a canary, RBAC, pod security and CEL policies, NetworkPolicy, budgets and scheduling |
| Observe, package and ship | 20 to 24 | metrics and alerts, Kustomize, Helm, a CRD and an operator, this release |

Some of Kubernetes cannot be learned on one node that somebody else has set up, and it is honest to name it:

- **Many nodes**: pods that move when a node dies, spreading over zones, nodes that are added under load, real cloud load balancers (ServiceLB
  was the local stand-in), and network plugins between machines, such as Cilium or Calico.
- **Building and upgrading clusters**: `kubeadm`, control planes with three or more machines, and backing up **etcd** (this cluster keeps its
  state in SQLite, chapter 1). The order of an upgrade you know from chapter 19.
- **From a git push to the cluster**: a pipeline that builds the images, tests them and pushes them to a registry, and Argo CD or Flux, which
  apply a repository to the cluster.
- **More around the application**: HTTPS certificates at the Gateway (cert-manager), and the dashboards and the log store of chapter 20 on
  a cluster that has room for them.

Those are the next things to practise. The first one you can have this evening.
:::

:::step{type=concept title="On your own computer: a cluster of your own"}
**This step is for your own computer.** This machine is a cluster, and has no room for a second one. Everything you need is free: Docker,
`kubectl`, and **kind** ("Kubernetes in Docker"), a small program that makes a cluster in which every node is a container.

| Your computer | Install kind and kubectl |
|---|---|
| macOS | `brew install kind kubectl` |
| Windows | `winget install Kubernetes.kind`, then `winget install Kubernetes.kubectl` |
| Linux | `curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.33.0/kind-linux-amd64 && chmod +x ./kind && sudo mv ./kind /usr/local/bin/kind`, and `kubectl` from the page "Install Tools" on kubernetes.io. (On an ARM computer the file is `kind-linux-arm64`.) |

Here is what this course could not give you: more than one node. Write this into a file `three-nodes.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Then make the cluster, look at it, and bring an image in. (A cluster does not see the images on your computer. Without the third command an
image that you built yourself ends in chapter 0's `ErrImageNeverPull` again. `my-app:1.0` stands for such an image.)

```bash
kind create cluster --name practice --config three-nodes.yaml
kubectl get nodes
kind load docker-image my-app:1.0 --name practice
```

From here on it is the kubectl that you know. Run four copies of something, look with `kubectl get pods -o wide` which node each one is on,
and drain a worker for real: `kubectl drain practice-worker --ignore-daemonsets`. The pods move while you watch. On one node, chapter 19
could only show it as a dry run.

Two other programs do the same work. **minikube** has add-ons that you switch on with one command, and can use a virtual machine instead of
Docker. **k3d** runs k3s, the small Kubernetes of this course, and starts fast:

| You want to | kind | minikube | k3d |
|---|---|---|---|
| make a cluster | `kind create cluster --name practice` | `minikube start` | `k3d cluster create practice` |
| stop it for today, and come back | no command for that: throw it away and make a new one | `minikube stop`, `minikube start` | `k3d cluster stop practice`, `k3d cluster start practice` |
| bring an image in | `kind load docker-image IMAGE --name practice` | `minikube image load IMAGE` | `k3d image import IMAGE -c practice` |
| throw it away | `kind delete cluster --name practice` | `minikube delete` | `k3d cluster delete practice` |

**At work the cluster is usually a managed one**: Google's GKE, Amazon's EKS or Microsoft's AKS. The provider runs the control plane, and you get
an address and a context for `kubectl` (chapter 1). Deployments, Services, probes and all the rest of your files work there as they are. Around
them, this is different:

| | On this machine | On a managed cluster |
|---|---|---|
| **control plane** | in the same machine; you could even read its database | runs at the provider, who repairs and upgrades it. You never see its machines |
| **nodes** | one, `lab` | **node pools**: groups of equal virtual machines. An autoscaler adds and removes them, and an upgrade replaces them |
| **storage class** | `local-path`, a folder on this node | a network disk, which follows a pod to another node. GKE and AKS bring a default class; on EKS you may have to make one |
| **Service of type `LoadBalancer`** | opens ports of the node | orders a real load balancer with a public address, and with a price |
| **Gateway** | Traefik | the provider's own controller, or one that you install |
| **images** | built on the node | come from a registry, usually a private one (chapter 16) |
| **the bill** | none | a price per hour for the control plane, plus the nodes, the disks and the load balancers, whether anybody uses them or not |

In December 2026, EKS and GKE both ask 10 US cents an hour for the control plane, about 73 dollars a month. GKE gives that back each month
for one cluster of the simple kinds (zonal or Autopilot), and AKS has a free tier without a guarantee, meant for trying things out. An old
Kubernetes version can cost extra: on EKS, 14 months after a version came out, the price rises to 60 cents an hour. So an upgrade in time
saves money, too. And a practice cluster in a cloud is deleted the same evening.
:::

:::step{type=concept title="Next steps: the two certifications"}
The Linux Foundation has two practical exams on this subject. Both are taken in a browser with a real terminal, on real clusters, with two
hours of tasks, on Kubernetes 1.37, at USD 445 each (one retake included, valid for two years):

| Exam | Tests | This course covered |
|---|---|---|
| **CKAD** (application developer) | building and running applications on Kubernetes | everything on its list but its first line, building container images (the LabBox course Docker from zero to ship teaches that): pods, init containers and sidecars, Deployments and rollouts, Jobs, DaemonSets, ConfigMaps and Secrets, probes, requests and quotas, security contexts, ServiceAccounts, Services, Gateway and Ingress, NetworkPolicy, Helm, Kustomize, CRDs, API versions that go away, debugging |
| **CKA** (administrator) | running clusters | workloads, storage, networking and RBAC, as above; not installing, upgrading or repairing clusters |

Take the CKAD first. Apart from building images, everything on its list has been in this course, and most of it under your own hands. What the exam adds is the clock:
two hours for a long row of small tasks, on clusters that you have never seen. So practise speed, on the cluster of the step before this one:

- **Let kubectl write the first draft.** `kubectl create deployment`, `kubectl create cronjob`, `kubectl create ingress`, `kubectl expose` and
  `kubectl run`, each with `--dry-run=client -o yaml > file.yaml`, are faster than typing. Correct the rest by hand.
- **Look fields up without a browser.** `kubectl explain cronjob.spec` takes seconds, and it is right for the version of this very cluster.
- **Do these four again until they take five minutes each**, because you did each of them only once here: an Ingress with two paths (chapter
  15), somebody else's chart with your own values (chapter 22), a DaemonSet (chapter 19), and a file with an old API version (chapter 14).
- **Check your own work.** After each task, ask the cluster: does the Service have endpoints, does the Pod answer? Nobody presses Check for
  you there.

For the CKA, add `kubeadm` on two or three machines, an etcd backup and restore, and a cluster upgrade.

For that part, the best-known guide is **Kubernetes the Hard Way**, free, by Kelsey Hightower, one of Kubernetes'
best-known teachers: it builds a cluster by hand, machine by machine, with no installer, so you meet every piece this
course's cluster set up for you.

:::photo{src="/lesson-images/kubernetes/kelsey-hightower.webp" alt="Kelsey Hightower, a man with a shaved head and a short beard, in a grey hooded jacket, sitting in an interview" credit="GitLab" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3AKelsey_Hightower_%28cropped%2C_brightened%29.png"}
Kelsey Hightower, author of Kubernetes the Hard Way.
:::

The habits matter more than the certificates: read the status before the logs; change files, not clusters; measure
before you size; drill before you trust. Kubernetes turned ten in 2024 with more than 88,000 contributors, and in a
CNCF survey published in January 2026, 82% of organisations using containers ran Kubernetes in production. Busboard is
ready for its city.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Somebody paused a CronJob with `kubectl patch`. You apply its file again, kubectl says `unchanged`, and it stays paused. Why?
:::
- [x] The file does not name that field, so apply leaves it alone
- [ ] A paused object ignores every change until its next run
- [ ] A patch by hand always wins over what stands in a file
:::explain
`apply` looks after the fields that the file has, or once had. Look at the object itself (`-o yaml`) to find a field that no file names, and
change it back by hand. Then write the field into the file.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which of these can a cluster with one node not show you?
:::
- [ ] How a crashed database pod gets its old disk back
- [x] How pods move to another machine when theirs dies
- [ ] How a budget refuses to let a drain take a pod
:::explain
The drill showed the other two on this machine. For a node that dies, and for upgrading a control plane without an outage, you need several
machines.
:::
:::

:::step{type=deep-dive title="Go deeper: a home for the LED display"}
Look here after your own try. Yours may look different and be just as good. We made an image, with five lines in `24-ship/led/Dockerfile`:

```dockerfile
FROM python:3.15-slim
WORKDIR /app
COPY led.py .
USER 10001
CMD ["python", "led.py"]
```

And one file, `24-ship/led/led.yaml`. (The braces are the short way to write the same YAML, as in chapter 18.)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata: {name: led, namespace: busboard, labels: {app.kubernetes.io/part-of: busboard, app.kubernetes.io/component: led}}
spec:
  replicas: 2
  selector: {matchLabels: {app.kubernetes.io/component: led}}
  template:
    metadata: {labels: {app.kubernetes.io/part-of: busboard, app.kubernetes.io/component: led}}
    spec:
      securityContext: {runAsNonRoot: true, runAsUser: 10001, seccompProfile: {type: RuntimeDefault}}
      containers:
        - name: led
          image: busboard-led:1.0.0
          imagePullPolicy: Never
          env: [{name: API_URL, value: "http://api/api/arrivals"}]
          readinessProbe: {httpGet: {path: /health, port: 8080}, periodSeconds: 2}
          livenessProbe: {httpGet: {path: /health, port: 8080}}
          lifecycle: {preStop: {sleep: {seconds: 5}}}
          resources: {requests: {cpu: 10m, memory: 24Mi}, limits: {memory: 48Mi}}
          securityContext: {allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: {drop: [ALL]}}
---
apiVersion: v1
kind: Service
metadata: {name: led, namespace: busboard}
spec: {selector: {app.kubernetes.io/component: led}, ports: [{port: 80, targetPort: 8080}]}
---
# A route of its own. The route of the board stays as it is, because the more exact path wins.
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {name: led, namespace: busboard}
spec:
  parentRefs: [{name: busboard}]
  hostnames: [board.varunpur.local]
  rules:
    - matches: [{path: {type: Exact, value: /led.txt}}]
      backendRefs: [{name: led, port: 80}]
---
# The doors of led: in from Traefik, out to the API, and no other.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: led, namespace: busboard}
spec:
  podSelector: {matchLabels: {app.kubernetes.io/component: led}}
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - namespaceSelector: {matchLabels: {kubernetes.io/metadata.name: kube-system}}
          podSelector: {matchLabels: {app.kubernetes.io/name: traefik}}
      ports: [{port: 8080}]
  egress:
    - to: [{podSelector: {matchLabels: {app.kubernetes.io/component: api}}}]
      ports: [{port: 8080}]
---
# The other side of that second door. Policies add up, so the API's own policy stays as it is.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: api-from-led, namespace: busboard}
spec:
  podSelector: {matchLabels: {app.kubernetes.io/component: api}}
  policyTypes: [Ingress]
  ingress:
    - from: [{podSelector: {matchLabels: {app.kubernetes.io/component: led}}}]
      ports: [{port: 8080}]
---
# A drain may take one pod of led at a time, and never both.
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {name: led, namespace: busboard}
spec: {minAvailable: 1, selector: {matchLabels: {app.kubernetes.io/component: led}}}
```

```bash
cd /workspace/24-ship/led && docker build -t busboard-led:1.0.0 . && kubectl apply -f led.yaml
```

- **Nothing that was there has changed.** The route, the policies and the budget are objects of their own. So one `kubectl delete -f` takes
  the display away again, and the board does not notice.
- **The probes ask `/health`, and not `/led.txt`.** We tried the other one, too. Without the API both pods were no longer ready, and the
  display got `no available server` from the Gateway, and not `NO ARRIVALS` from us. An honest answer is better than none (chapter 9).
- **Two copies.** With one, the display missed 17 of its 60 answers in the first try and 9 in the second, until the new pod was ready.
  With two it missed none, three times in a row.
- **The memory is measured,** as in chapter 11: `kubectl top` says 15 to 20 Mi for each pod.
- **Just as right:** no image at all, but the program in a ConfigMap, started by the API's image, which has Python on board. We tried it,
  and it works. But then a change of the program is no new version that you can take back. And the next step is the chart: `led` as a
  template in it, and version 1.1.0 (chapter 22). Then the checklist wants a new line as well.
:::

:::step{type=recap}
You can now:

- run Busboard, an application of five components, on Kubernetes with the practices that a production team expects;
- check a release against the running cluster, find drift (also the kind that no file shows), and repair it with the right tool;
- release an application as a chart with a version;
- break things on purpose, and say which object repaired them;
- make a cluster of your own with kind, minikube or k3d, load an image into it and throw it away, and say what a managed cluster changes;
- name what you still have to learn on more than one node, and plan the CKAD, then the CKA.

Thank you for building Busboard all the way, from one bare pod to version 1.0 on Kubernetes.
:::

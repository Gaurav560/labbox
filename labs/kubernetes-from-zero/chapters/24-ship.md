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
**This chapter starts** with Busboard as chapter 23 left it, and with three changes that somebody made by hand during the week. On a machine
without Busboard the page builds it first, in three minutes or so. To start this chapter again at any time:
`bash /lab/setup/busboard.sh 24`. Your files in `/workspace` stay.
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
| backup scheduled | 14 | tonight's backup will start by itself |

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
   in `/workspace`. Run the checklist again after every repair. After the first one, two changes and the release are left:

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

- **A cluster of your own.** On a laptop, `kind`, `minikube` and `k3d` start one inside Docker in a minute or two. At work it is often a
  managed one (Google's GKE, Amazon's EKS, Microsoft's AKS), where the provider runs the control plane. Your manifests work on all of them;
  the storage class, the LoadBalancer and the gateway behind them differ.
- **Building and upgrading clusters**: `kubeadm`, control planes with three or more machines, going from one Kubernetes version to the next
  without an outage, backing up **etcd** (this cluster keeps its state in SQLite, chapter 1).
- **Many nodes**: pods that move when a node dies, spreading over zones, nodes that are added under load, real cloud load balancers (ServiceLB
  was the local stand-in), and network plugins between machines, such as Cilium or Calico.
- **From a git push to the cluster**: a pipeline that builds the images, tests them and pushes them to a registry (for a private one, the pod
  names a Secret under `imagePullSecrets`), and Argo CD or Flux, which apply a repository to the cluster.
- **More around the application**: HTTPS certificates at the Gateway (cert-manager), dashboards (Grafana), and logs collected in one place
  (Loki, or your cloud's service).

Those are the next things to practise.
:::

:::step{type=concept title="Next steps: the two certifications"}
The Linux Foundation has two practical exams on this subject. Both are taken in a browser with a real terminal, on real clusters, with two
hours of tasks, on Kubernetes 1.37, at USD 445 each (one retake included, valid for two years):

| Exam | Tests | This course covered |
|---|---|---|
| **CKAD** (application developer) | building and running applications on Kubernetes | most of it: pods, init containers and sidecars, Deployments and rollouts, Jobs, ConfigMaps and Secrets, probes, requests and quotas, security contexts, ServiceAccounts, Services, Gateway and Ingress, NetworkPolicy, Helm, Kustomize, CRDs, debugging |
| **CKA** (administrator) | running clusters | workloads, storage, networking and RBAC, as above; not installing, upgrading or repairing clusters |

Take the CKAD first. Four things on its list need more practice than you had here:

- **API versions that go away.** Kinds move from `v1beta1` to `v1`, and old versions are removed: the manifests of an old CronJob say
  `batch/v1beta1`, which no cluster since 1.25 accepts. `kubectl explain cronjob` names the version to write, and the page "Deprecated API
  Migration Guide" on kubernetes.io says what changed.
- **DaemonSets**, the controller that runs one copy on every node (chapter 19 met the word in `drain`).
- **Ingress rules**: you compared one with a route in chapter 15. Write a few, by host and by path.
- **Other people's Helm charts**: find one, read its values, install it with your own.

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

:::step{type=recap}
You can now:

- run Busboard, an application of five components, on Kubernetes with the practices that a production team expects;
- check a release against the running cluster, find drift (also the kind that no file shows), and repair it with the right tool;
- release an application as a chart with a version;
- break things on purpose, and say which object repaired them;
- name what you still have to learn on more than one node, and plan the CKAD, then the CKA.

Thank you for building Busboard all the way, from one bare pod to version 1.0 on Kubernetes.
:::

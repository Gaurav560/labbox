:::step{type=story title="Release morning"}
Twenty-four chapters ago, Busboard's API was one bare pod that vanished when you deleted it. Today Busboard runs on
Kubernetes the way a production team runs a service: five components wired by name, configuration and secrets outside
the images, a database with its own disk and backups proven by a restore, probes that tell ready from alive, sizes from
measurement, updates that lose no requests, an autoscaler, a front door, least-privilege identities, locked-down pods,
locked-down networks, budgets for planned disruptions, metrics and alerts, one chart with a history, and an operator
for its routes.

This morning the transport office releases it as **Busboard 1.0**, and a release is more than a version number. It is
the moment someone checks, item by item, that everything the team decided is still true. Weeks of incidents and
experiments leave drift behind: a label removed to debug something, a budget deleted during a maintenance, a backup
paused "for an hour" and forgotten. This chapter's setup has left exactly that kind of week behind.

:::mission
Run the release checklist, fix the drift it finds, release chart 1.0.0, then run the drill: break Busboard on purpose
and watch it heal.
:::
:::

:::step{type=try title="The checklist"}
`24-ship/release_check.py` runs the same checks as this chapter's Check, and prints one line per item:

```bash run
cd /workspace/24-ship && python3 release_check.py
```

```text
== release
  FAIL  chart 1.0.0 released: the release busboard should be deployed from chart version 1.0.0 (expected busboard-1.0.0 deployed, found busboard-0.9.0 deployed)
  PASS  requests and limits: every running container has memory requests and limits
  PASS  probes: API: startup, readiness and a liveness probe that checks only the process
  FAIL  pod security and guardrails: the namespace busboard no longer enforces the restricted Pod Security level (expected pod-security.kubernetes.io/enforce=restricted, found None)
  PASS  pinned images: every image has a version tag
  PASS  network policies: default deny plus 8 allow policies
  FAIL  budgets and autoscaling: the PodDisruptionBudget db is missing or changed (chapter 19) (expected db maxUnavailable 0, found missing)
  PASS  tokens and secrets: no API tokens except the operator's; the feed's token is a file
  FAIL  backup scheduled: the nightly backup CronJob is suspended: no backup has run since (expected suspend: false, found suspend: true)
5 of 9 pass; add --drill for the drill
```

Each line is one decision from this course, checked against the live cluster:

| Item | Chapter | Checks |
|---|---|---|
| chart 1.0.0 released | 22 | the release `busboard` runs chart version 1.0.0 |
| requests and limits | 11 | every running container has memory requests and limits |
| probes | 9 | the API has startup, readiness and liveness, and liveness does not ask what readiness asks |
| pod security and guardrails | 17 | `restricted` enforced on the namespace, the CEL guardrails denying |
| pinned images | 0, 17, 21 | every image has a version tag |
| network policies | 18 | default deny, plus the allow rules |
| budgets and autoscaling | 13, 19 | budgets for the API and the database, the API's autoscaler |
| tokens and secrets | 5, 16, 23 | no API token in any pod but the operator's; the feed's token mounted as a file |
| backup scheduled | 14 | the nightly backup CronJob is not suspended |

Four failures: three are drift, and one is the release itself.
:::

:::step{type=task task=release_chart title="Your turn: fix the drift, release 1.0.0" file="24-ship/charts/busboard/Chart.yaml" line="5-6"}
1. Put back what the week changed, each with the tool of its chapter:

```bash run
kubectl label namespace busboard pod-security.kubernetes.io/enforce=restricted --overwrite && kubectl apply -f /workspace/19-disruptions/k8s/pdb.yaml && kubectl patch cronjob db-backup -n busboard -p '{"spec":{"suspend":false}}'
```

```text
namespace/busboard labeled
poddisruptionbudget.policy/api configured
poddisruptionbudget.policy/db created
cronjob.batch/db-backup patched
```

2. `24-ship/charts/busboard` is chapter 22's chart. In its `Chart.yaml`, replace the TODO line and set `version: 1.0.0`
   (the chart's own version; `appVersion` stays `1.3.0`, the API it ships). Release it:

```bash run
cd /workspace/24-ship && helm upgrade busboard charts/busboard -n busboard --wait --timeout 5m | grep -E "STATUS|REVISION" && python3 release_check.py
```

```text
STATUS: deployed
REVISION: 5
== release
  PASS  chart 1.0.0 released: release busboard, revision 5, chart busboard-1.0.0
  PASS  requests and limits: every running container has memory requests and limits
  PASS  probes: API: startup, readiness and a liveness probe that checks only the process
  PASS  pod security and guardrails: restricted Pod Security enforced, guardrails denying :latest and missing limits
  PASS  pinned images: every image has a version tag
  PASS  network policies: default deny plus 8 allow policies
  PASS  budgets and autoscaling: budgets for api and db, an autoscaler for api
  PASS  tokens and secrets: no API tokens except the operator's; the feed's token is a file
  PASS  backup scheduled: nightly backup scheduled (0 2 * * * Asia/Kolkata)
9 of 9 pass; add --drill for the drill
```

(Your revision number depends on your history.) If the drift is planted again (`sh /lab/setup/24-ship.sh`), the
same three commands fix it. On a real team, the namespace label and the budgets would be in a chart or an overlay too,
so that drift could not survive the next deploy; that is the lesson the GitOps tools of chapter 21 are built on.

Press **Check**.
:::

:::step{type=task task=release_drill title="Your turn: the drill" file="24-ship/release_check.py" line="1-9"}
A release is believed when it has survived a failure. `--drill` adds six steps that break things on purpose:

```bash run
cd /workspace/24-ship && python3 release_check.py --drill | tail -8
```

```text
== drill
  PASS  front door: board.varunpur.local live through the Gateway (0.7 s old)
  PASS  monitoring: Prometheus scraping 3 API pods
  PASS  database crash: db-0 deleted: stops back after 5 s, all 6 rows intact
  PASS  drain refused: a drain's eviction of db-0 is refused by its budget
  PASS  backup runs: a backup ran now: /backups/busboard-20261209-191152.dump
  PASS  front door after the drill: board.varunpur.local live through the Gateway (0.2 s old)
15 of 15 pass
```

In about ten seconds Busboard lost its database pod and got it back with every row (StatefulSet and claim, chapter 7),
refused to let a drain take the database (chapter 19), took a backup on demand (chapter 14), was seen by Prometheus all
along (chapter 20), and served fresh arrivals through its front door before and after (chapters 9, 12 and 15).
(Prometheus counted three API pods here: one was being replaced by the release's rollout a moment earlier.)

Press **Check**. It runs the same drill.
:::

:::step{type=concept title="What you built, and what one node does not teach"}
Ships are launched once, with ceremony, after every system on board has been checked; the hard work is all in the yard before. Busboard's launch was the same: a checklist and a drill, after twenty-four chapters of work.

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

Some of Kubernetes cannot be learned on one node, and it is honest to name it:

- **Building and upgrading clusters**: `kubeadm`, control planes with three or more machines, upgrading Kubernetes
  version by version without downtime, backing up **etcd** (this cluster keeps its state in SQLite, chapter 1).
- **Many nodes**: pods rescheduled when a node dies, spreading across zones, node autoscaling, real cloud load
  balancers (ServiceLB was the local stand-in).
- **Networks between machines**: CNI plugins such as Cilium or Calico, and service meshes.
- **GitOps**: Argo CD or Flux applying a repository to many clusters.

Those are the next things to practise, on a multi-node playground or a cloud account.
:::

:::step{type=concept title="Next steps: the two certifications"}
For the parts this course could not teach on one node, the best-known next step is **Kubernetes the Hard Way**, a free guide by Kelsey Hightower, one of Kubernetes' best-known teachers: it builds a cluster by hand, machine by machine, with no installer, so you see every part this cluster hid from you.

:::photo{src="/lesson-images/kubernetes/kelsey-hightower.webp" alt="Kelsey Hightower, a man with a shaved head and a short beard, in a grey hooded jacket, sitting in an interview" credit="GitLab" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3AKelsey_Hightower_%28cropped%2C_brightened%29.png"}
Kelsey Hightower, author of Kubernetes the Hard Way.
:::

The Linux Foundation's two practical exams fit this course well. Both are taken in a browser with a real terminal, on
real clusters, with two hours of tasks, on Kubernetes 1.37, at USD 445 each (one retake included, valid two years):

| Exam | Tests | This course covered |
|---|---|---|
| **CKAD** (application developer) | building and running applications on Kubernetes | every topic: pods, init and sidecars, Deployments and rollouts, Jobs, ConfigMaps and Secrets, probes, requests and quotas, security contexts, ServiceAccounts, Services, Gateway and Ingress, NetworkPolicy, Helm, Kustomize, CRDs, debugging |
| **CKA** (administrator) | running clusters | everything above for workloads, storage, networking and RBAC, but not installing, upgrading or repairing clusters (the list above) |

Take the CKAD first: this course is its syllabus. For the CKA, add `kubeadm` on two or three machines, an etcd backup
and restore, and a cluster upgrade.

The habits matter more than the certificates: read the status before the logs; change files, not clusters; measure
before you size; drill before you trust. Kubernetes turned ten in 2024 with more than 88,000 contributors, and in a
CNCF survey published in January 2026, 82% of organisations using containers ran Kubernetes in production. Busboard is
ready for its city.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The checklist found a suspended backup and a deleted disruption budget. Why does a release review check things that
were set up correctly weeks ago?
:::
- [ ] Kubernetes resets objects over time
- [x] Incidents and experiments leave drift: changes made by hand during the week that nobody undid. A checklist against the live cluster finds them
- [ ] Helm deletes objects it does not manage
:::explain
Everything the course set up is only as true as the last person's change. Keeping those objects in a chart or an
overlay applied from git, and checking the live state before a release, closes the gap.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which of these can a one-node cluster not teach you?
:::
- [ ] How a StatefulSet brings back its pod with the same disk
- [ ] How a disruption budget stops a drain
- [x] How pods are moved to other nodes when a node fails, and how to upgrade a control plane without downtime
:::explain
The drill showed the first two on this machine. Node failure, rescheduling across machines and control-plane upgrades
need several machines.
:::
:::

:::step{type=recap}
You can now:

- run Busboard, a five-component application, on Kubernetes with every practice a production team expects;
- check a release against the live cluster, find drift, and fix it with the right tool for each object;
- release an application as a versioned Helm chart;
- drill failures (a crashed database, an attempted drain, a backup on demand) and read the results;
- name what you still need to learn on more than one node, and plan the CKAD, then the CKA.

Thank you for building Busboard all the way, from one bare pod to version 1.0 on Kubernetes.
:::

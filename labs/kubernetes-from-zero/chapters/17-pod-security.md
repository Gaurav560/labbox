:::step{type=story title="What a pod may do once it runs"}
Chapter 16 decided who may talk to the API. This chapter decides what a container may do once it is running, which is
where most real attacks land: a bug in Busboard's API lets someone run code inside its container. What happens next
depends entirely on how that container was started. Running as root, with the kernel's full set of capabilities, on a
writable file system, the attacker has a comfortable base. Running as an ordinary user, with no capabilities, on a
read-only file system, they have very little to work with.

The Docker course locked Busboard down with `user`, `read_only`, `cap_drop` and `no-new-privileges` in Compose. In
Kubernetes the same settings live in each pod's **securityContext**, and the cluster itself can **refuse** pods that
skip them: one label on a namespace, and nobody can start a careless pod there again. Beyond that, the API server can
enforce rules of your own, written in a small expression language.

:::tip
**This chapter starts** with the whole board as chapter 16 left it: no pod carries an API token, and every container still runs with
Docker's ordinary rights. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in one to four
minutes. Is a task of chapter 16 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 17`. Your
files in `/workspace` stay.
:::

:::mission
Read what the restricted security level would refuse today, harden every Busboard workload until nothing is refused,
turn enforcement on for the namespace, and write Busboard's own admission rules: no `:latest`, no container without a
memory limit.
:::
:::

:::step{type=concept title="Three levels, one label"}
Laboratories handle dangerous material through a **glovebox**: the work happens inside a sealed box, through gloves, so
whatever goes wrong stays inside. A restricted pod is a glovebox for a program: it can do its job, and very little else.

:::photo{src="/lesson-images/kubernetes/glovebox.webp" alt="An astronaut on the International Space Station working with his hands inside the gloves of a sealed glovebox experiment unit" credit="NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ANASA_astronaut_Jonny_Kim_works_inside_the_Microgravity_Science_Glovebox_%28iss073e0886402%29.jpg"}
Working through a glovebox on the International Space Station: the work gets done, and nothing gets out.
:::

Kubernetes defines three **Pod Security Standards**:

| Level | Allows | For |
|---|---|---|
| `privileged` | anything | the cluster's own system components |
| `baseline` | most things, but no host namespaces, no privileged containers, no host paths | a minimum for everyone |
| `restricted` | only hardened pods (below) | applications such as Busboard |

`restricted` requires, for every container:

| Setting | Where | In a Compose file |
|---|---|---|
| `runAsNonRoot: true` (and a non-zero user) | pod or container | `user: "10001"` |
| `allowPrivilegeEscalation: false` | container | `no-new-privileges:true` |
| `capabilities: {drop: ["ALL"]}` | container | `cap_drop: [ALL]` |
| `seccompProfile: {type: RuntimeDefault}` | pod or container | Docker's default seccomp profile, on by default there |
| only safe volume types (no host paths) | pod | |

`readOnlyRootFilesystem: true` (Compose's `read_only: true`) is not required by `restricted`, but it is the same idea
and Busboard uses it where it can.

A namespace chooses a level per **mode** with labels: `pod-security.kubernetes.io/enforce` (refuse pods that break
it), `warn` (accept, but print a warning) and `audit` (accept, and record it in the audit log). The built-in **Pod
Security Admission** controller reads those labels on every pod creation.

Before switching enforcement on, ask what it would refuse, with a server dry run of the label:

```bash run
kubectl label --dry-run=server --overwrite ns busboard pod-security.kubernetes.io/enforce=restricted
```

```text
Warning: existing pods in namespace "busboard" violate the new PodSecurity enforce level "restricted:latest"
Warning: api-666b566ddb-89hpd (and 9 other pods): allowPrivilegeEscalation != false, unrestricted capabilities, runAsNonRoot != true, seccompProfile
namespace/busboard labeled (server dry run)
```

All ten pods in the namespace break the level, for the same four reasons. They are the first four rows of the table: a container could gain
more rights than it started with, it has every capability that Docker gives, nothing forbids it to run as root, and no seccomp profile (a
list of the kernel calls that it may make) is named.

`labeled (server dry run)` means that nothing was changed. Enforcement never touches running pods. It would refuse the **next** one, so the
first rollout would fail, and so would every pod that has to be made anew. That is why the label comes last.
:::

:::step{type=try title="Hardening, workload by workload"}
`17-pod-security/k8s/` holds every Busboard workload with its security settings: `web`, `cache`, `db`, `api-canary`,
the backup CronJob and the two Jobs are done; `api` and `feed` are yours (next step). Read `web.yaml`'s two new blocks:

```yaml
          securityContext:                  # in the container
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
      securityContext:                      # in the pod
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        fsGroup: 101
        seccompProfile:
          type: RuntimeDefault
```

Each workload needed a little thought, which is the real work of hardening:

| Workload | User | What it needed |
|---|---|---|
| `api`, `api-canary` | 10001 | the user from its Dockerfile; an `emptyDir` at `/tmp`, since the root file system is read-only |
| `feed` | 10001 | its image ran as **root** until now (its Dockerfile has no `USER`); any non-root user works, since it writes nothing |
| `web` | 101 | nginx-unprivileged's own user; `/tmp` writable for nginx's temporary files |
| `cache` | 999 | the Redis image's `redis` user, instead of starting as root and switching |
| `db`, backup, Jobs | 70 | the Postgres image's `postgres` user (Alpine numbers it 70) |

Two settings matter more than they look:

- **`fsGroup`** makes mounted volumes (and Secret files) belong to that group. Secret files are owned by root, so a
  process running as uid 10001 can read the feed's token only through its group: the Secret volumes now use
  `defaultMode: 0440` (owner and group may read).
- **`psql` refuses a password file its group can read.** When this course hardened the migrations Job, its first try as uid 70
  printed:

```text
WARNING: password file "/etc/db/pgpass" has group or world access; permissions should be u=rw (0600) or less
```

  and then failed to log in. The Jobs and the backup now run `install -m 600 /etc/db/pgpass /tmp/pgpass` first (a
  private copy, owned by their own user) and point `PGPASSFILE` at the copy. Hardening often turns up a small fight
  like this one, between a program's own safety checks and how Kubernetes delivers files.
:::

:::step{type=predict title="Guess first" file="17-pod-security/k8s/api.yaml" line="65-76"}
:::question
The namespace enforces `restricted`. Someone runs `kubectl run plain -n busboard --image=busybox:1.37`, with no
securityContext. What happens?
:::
- [x] The API server refuses the pod, and lists every rule it breaks
- [ ] The pod starts, and the API server prints a warning about it
- [ ] The pod starts, with the missing settings filled in for it
:::explain
`enforce` means refuse. Pod Security Admission does not change pods. It checks them, and says exactly what is missing. (`warn`
would print the warning and let the pod in.)
:::
:::

:::step{type=task task=restricted_namespace title="Your turn: a restricted namespace" file="17-pod-security/k8s/api.yaml" line="65-76"}
1. Two workloads are left: `17-pod-security/k8s/api.yaml` and `feed.yaml`. Each needs the same two blocks as `web.yaml`, one in
   the container and one in the pod, at its two TODOs. The user is another one: the table above says which. Its number is the
   user, the group and the `fsGroup`.
2. In `17-pod-security/k8s/namespace.yaml`, let the namespace **enforce** the level `restricted`, with one more label. The
   concept step names it.
3. Finished Jobs count, too: their pods are still there, and they would not pass. Delete all Jobs, then apply the folder (it
   runs `migrate` and `restore` again, as uid 70) and wait:

```bash run
cd /workspace/17-pod-security && kubectl delete jobs --all -n busboard && kubectl apply -f k8s/ && for d in $(kubectl get deployments,statefulsets -n busboard -o name); do kubectl rollout status "$d" -n busboard --timeout=120s; done; kubectl wait --for=condition=Complete job/migrate job/restore -n busboard --timeout=60s && kubectl logs job/restore -n busboard | tail -1
```

```text
job.batch "backup-now" deleted from busboard namespace
job.batch "migrate" deleted from busboard namespace
job.batch "restore" deleted from busboard namespace
deployment.apps/api-canary configured
service/api-canary unchanged
deployment.apps/api configured
deployment.apps/cache configured
service/cache unchanged
cronjob.batch/db-backup configured
service/db unchanged
statefulset.apps/db configured
deployment.apps/feed configured
job.batch/migrate created
Warning: existing pods in namespace "busboard" violate the new PodSecurity enforce level "restricted:latest"
Warning: api-666b566ddb-c4tmc (and 6 other pods): allowPrivilegeEscalation != false, unrestricted capabilities, runAsNonRoot != true, seccompProfile
namespace/busboard configured
job.batch/restore created
deployment.apps/web configured
service/web unchanged
service/web-preview unchanged
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
deployment "api-canary" successfully rolled out
deployment "cache" successfully rolled out
deployment "feed" successfully rolled out
deployment "web" successfully rolled out
Waiting for 1 pods to be ready...
Waiting for 1 pods to be ready...
partitioned roll out complete: 1 new pods have been updated...
job.batch/migrate condition met
job.batch/restore condition met
stops in busboard_restore: 6
```

   (The warning in the middle is no failure. The namespace got its label while the old pods still ran. A moment later, all of them were
   replaced.)

4. Ask once more what the level has against the pods that run now, and try a careless pod:

```bash run
kubectl label --dry-run=server --overwrite ns busboard pod-security.kubernetes.io/enforce=restricted pod-security.kubernetes.io/enforce-version=v1.37; kubectl run plain -n busboard --image=busybox:1.37 -- sleep 60
```

```text
namespace/busboard labeled (server dry run)
Error from server (Forbidden): pods "plain" is forbidden: violates PodSecurity "restricted:latest": allowPrivilegeEscalation != false (container "plain" must set securityContext.allowPrivilegeEscalation=false), unrestricted capabilities (container "plain" must set securityContext.capabilities.drop=["ALL"]), runAsNonRoot != true (pod or container "plain" must set securityContext.runAsNonRoot=true), seccompProfile (pod or container "plain" must set securityContext.seccompProfile.type to "RuntimeDefault" or "Localhost")
```

No warning this time: every pod that runs now would pass. The command names a version of the level, too, and that has a reason. The
dry run looks at the pods only when it would change something, and the label itself is there already. The command of the concept step
would answer `not labeled` now, and that says nothing about the pods, good or bad.

The plain pod is refused, with a list of what it lacks. The board kept running throughout.

The usual slips:

- **`container has runAsNonRoot and image will run as root`** in the events of `kubectl describe pod <name>`: `runAsNonRoot` without a
  `runAsUser`, on an image whose Dockerfile names no user (the feed's). Give the user's number. With a group and no user, the events say
  `runAsGroup is specified without a runAsUser`.
- **The feed stops with `Permission denied: '/etc/feed/feed_token'`**: the file belongs to root, and the feed may read it only through its
  group. Is `fsGroup` set, and the Secret's `defaultMode` 0440?
- **`unknown field "spec.template.spec.securityContext.capabilities"`**: `capabilities`, `allowPrivilegeEscalation` and
  `readOnlyRootFilesystem` belong to the container; the user, the groups and seccomp may stand in the pod.
- **`Read-only file system`** in a log: the program writes somewhere other than the `emptyDir`s. Mount one there.

Press **Check**.
:::

:::step{type=concept title="Rules of your own, in CEL"}
Pod Security covers one standard set of rules. Every team has others: "no `:latest` image", "every container has a
memory limit", "every Deployment has our labels". For years these needed an **admission webhook**: a separate program
the API server calls on every request (Kyverno and OPA Gatekeeper are the best known), with its own deployment, its own
outages and, as IngressNightmare showed in chapter 15, its own attack surface.

A **ValidatingAdmissionPolicy** (stable since Kubernetes 1.30) puts such rules inside the API server itself, written in
**CEL**, the Common Expression Language: a small, safe language that cannot loop or touch the network, which is why it
is allowed to run there.

A policy says **what** to look at and what must be true. A separate object, the **ValidatingAdmissionPolicyBinding**, says
**where** it counts and what to do when it is broken: `Deny`, `Warn` or `Audit`. As with RBAC, the split lets one policy be
used in several places, and lets you try it with `Warn` first.
:::

:::step{type=try title="Two policies to try" file="17-pod-security/practice/copies-policy.yaml" line="1-31"}
`17-pod-security/practice/copies-policy.yaml` is a complete example, for the namespace `default`: no Deployment there may ask
for more than three copies, and each must have a label `team`. Read it from top to bottom. The file next to it,
`two-deployments.yaml`, holds one Deployment that follows both rules (`few`) and one that breaks both (`crowd`).

Apply the policy, then offer the two Deployments. `--dry-run=server` sends a request through all of the API server's checks,
and stores nothing:

```bash run
cd /workspace/17-pod-security && kubectl apply -f practice/copies-policy.yaml && sleep 5; kubectl apply --dry-run=server -f practice/two-deployments.yaml; kubectl delete -f practice/copies-policy.yaml
```

```text
validatingadmissionpolicy.admissionregistration.k8s.io/small-and-owned created
validatingadmissionpolicybinding.admissionregistration.k8s.io/small-and-owned created
deployment.apps/few created (server dry run)
The deployments "crowd" is invalid: : ValidatingAdmissionPolicy 'small-and-owned' with binding 'small-and-owned' denied request: no more than three copies in this namespace
validatingadmissionpolicy.admissionregistration.k8s.io "small-and-owned" deleted
validatingadmissionpolicybinding.admissionregistration.k8s.io "small-and-owned" deleted
```

`few` would be stored. `crowd` breaks both rules, and the answer names only the first of them. Whoever repairs it meets the second one at
the next try. The words after `denied request:` are the policy's own `message`, and often they are all that the other person sees. So a good
message says what to do.

The conditions are written in CEL. These are the parts you need:

| CEL | Means |
|---|---|
| `object` | the object that somebody wants to store, with all of its fields: `object.spec.replicas` |
| `&&`, `!` | and, not |
| `has(object.spec.paused)` | is this field there at all? Asking for a missing field is an error, so ask this first |
| `'team' in object.metadata.labels` | does this map (or list) have the key `team`? |
| `c.name.contains('debug')`, `c.name.endsWith('-old')` | is this text part of the name, or its end? |
| `object.spec.template.spec.containers.all(c, ...)` | is the condition `...` true for every container? `c` stands for one of them |

A policy can also **change** objects: a **MutatingAdmissionPolicy** (stable since 1.36). The second practice file adds a label
to every new Deployment in `default`:

```bash run
cd /workspace/17-pod-security && kubectl apply -f practice/label-policy.yaml && sleep 4; kubectl create deployment map-test -n default --image=busybox:1.37 --dry-run=server -o jsonpath="{.metadata.labels}{'\n'}"; kubectl delete -f practice/label-policy.yaml
```

```text
mutatingadmissionpolicy.admissionregistration.k8s.io/add-managed-by created
mutatingadmissionpolicybinding.admissionregistration.k8s.io/add-managed-by created
{"app":"map-test","app.kubernetes.io/managed-by":"busboard-team"}
mutatingadmissionpolicy.admissionregistration.k8s.io "add-managed-by" deleted
mutatingadmissionpolicybinding.admissionregistration.k8s.io "add-managed-by" deleted
```

Nobody wrote `managed-by` in that command. The policy added it on the way in.
:::

:::step{type=task task=guardrails title="Your turn: Busboard's guardrails" file="17-pod-security/guardrails.yaml" line="2-5"}
Busboard wants two rules for its Deployments and StatefulSets, whether they are new or changed:

- every container's image has a tag, and the tag is not `latest`;
- every container has a memory limit.

1. Write both into `17-pod-security/guardrails.yaml`: a ValidatingAdmissionPolicy and its binding, both named
   `busboard-guardrails`. The practice file is your pattern. Three things are different:
   - the kinds and the operations it looks at;
   - the conditions. Each has to hold for **all** containers of the pod template. Give each a message that tells the reader
     what to do;
   - the place: every namespace with the label `app.kubernetes.io/part-of: busboard`. A broken rule is refused.
2. Apply it, then try both mistakes, and the real API, with server dry runs:

```bash run
cd /workspace/17-pod-security && kubectl apply -f guardrails.yaml && sleep 4; for image in busboard-api:latest busboard-api busboard-api:1.2.0; do echo "== $image"; kubectl create deployment test -n busboard --image=$image --dry-run=server 2>&1 | grep -v "^Warning"; done; echo "== the API as it runs"; kubectl get deploy api -n busboard -o yaml | kubectl apply --dry-run=server -f - 2>&1 | tail -1
```

```text
validatingadmissionpolicy.admissionregistration.k8s.io/busboard-guardrails created
validatingadmissionpolicybinding.admissionregistration.k8s.io/busboard-guardrails created
== busboard-api:latest
error: failed to create deployment: deployments.apps "test" is forbidden: ValidatingAdmissionPolicy 'busboard-guardrails' with binding 'busboard-guardrails' denied request: every image needs a fixed version tag (not latest, not missing)
== busboard-api
error: failed to create deployment: deployments.apps "test" is forbidden: ValidatingAdmissionPolicy 'busboard-guardrails' with binding 'busboard-guardrails' denied request: every image needs a fixed version tag (not latest, not missing)
== busboard-api:1.2.0
error: failed to create deployment: deployments.apps "test" is forbidden: ValidatingAdmissionPolicy 'busboard-guardrails' with binding 'busboard-guardrails' denied request: every container needs a memory limit
== the API as it runs
deployment.apps/api configured (server dry run)
```

An image tagged `latest` and an image without a tag break the first rule. `busboard-api:1.2.0` has a good tag, so now the second rule
answers: `kubectl create deployment` writes no limits. The API as it runs keeps both rules, and passes. (Your messages will have your own
words. And two gaps are left, which a policy for a whole company would close. Init containers stand in a list of their own. And in
`registry.example:5000/api` the colon belongs to a port: there is no tag, and a rule that only looks for a colon lets it pass. A careful
rule looks at what stands behind the last `/`.)

(`grep` hides a Pod Security **warning** here. For a Deployment, Pod Security only warns, because it judges pods, when they are
made. Your policy refuses the Deployment itself, before a single pod is tried.)

The LimitRange from chapter 11 gives pods a default memory limit, so why insist on one in the Deployment? Because the
default is a guess for an unknown program; the policy makes the person who knows the program write a real number.

The usual slips:

- **The mistakes are not refused**: is the binding there, does its `policyName` match, and does `busboard` have the label that it
  looks for? A new policy also needs a few seconds.
- **`undeclared reference to 'c'`**: `c` exists only inside of `.all(c, ...)`.
- **`no such key: limits`**: the container without limits has no such field, and asking for it is an error. `has(...)` first.
- **`no such key: spec`, and nobody can delete a Deployment**: the policy looks at all operations (`"*"`). A DELETE brings no new object, so
  there is nothing to read. Name only the two operations that you mean.

Press **Check**. It tries a few Deployments and StatefulSets of its own.
:::

:::step{type=history title="From PodSecurityPolicy to CEL"}
Kubernetes' first answer was **PodSecurityPolicy** (2016): powerful, and notoriously confusing, because which policy
applied to a pod depended on the RBAC rights of whoever created it. It was deprecated in 1.21 and **removed in 1.25**
(August 2022), the same release in which **Pod Security Admission**, with its three standard levels and one label per
namespace, became stable.

For custom rules, webhooks ruled for years: OPA Gatekeeper (2019) and Kyverno (2019), both now CNCF projects. They are
still the choice for complex rules and for reporting, but each webhook is a program in the critical path of every API
request. **ValidatingAdmissionPolicy** became stable in **1.30** (April 2024) and **MutatingAdmissionPolicy** in
**1.36** (April 2026), so the most common rules no longer need any extra program at all.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You add `pod-security.kubernetes.io/enforce=restricted` to a namespace whose running pods do not comply. What happens to them?
:::
- [ ] They are evicted at once, and their Deployments make better ones
- [x] Nothing yet, but each of them is refused when it is made anew
- [ ] They get the missing settings when their node restarts them
:::explain
Enforcement checks pods when they are made. The running ones go on, also when a container in them starts again, and the next rollout
fails. That is why you dry-run the label first, repair every workload, and set the label last.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why can a CEL rule run inside the API server, when other custom logic needs a separate webhook program?
:::
- [ ] Because CEL rules are translated into Kubernetes' own language, Go
- [ ] Because CEL rules are checked by the Kubernetes project beforehand
- [x] Because CEL cannot loop for ever, or call the network or files
:::explain
CEL was designed to be evaluated safely inside other programs: the cost of an expression has a bound. The API server even
estimates it before it accepts a policy.
:::
:::

:::step{type=recap}
You can now:

- name the three Pod Security Standards and what `restricted` requires;
- write a pod's and a container's `securityContext`: non-root user, groups, `fsGroup`, seccomp, no privilege
  escalation, no capabilities, a read-only root file system with `emptyDir`s where needed;
- dry-run a namespace label to see what it would refuse, fix every workload, and only then enforce;
- work around a program's own permission checks on mounted Secret files (`install -m 600`);
- write a ValidatingAdmissionPolicy in CEL with a binding that denies, and test it with server dry runs;
- explain what a MutatingAdmissionPolicy does, and why policies in the API server beat webhooks for common rules.

Next, chapter 18: the network. Every pod in Busboard can reach every other pod today. You will make it deny everything
by default and open only the connections the board needs.
:::

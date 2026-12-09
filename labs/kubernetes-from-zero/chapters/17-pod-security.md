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

:::mission
Read what the restricted security level would refuse today, harden every Busboard workload until nothing is refused,
turn enforcement on for the namespace, and write Busboard's own admission rules: no `:latest`, no container without a
memory limit.
:::
:::

:::step{type=concept title="Three levels, one label"}
Laboratories handle dangerous material through a **glovebox**: the work happens inside a sealed box, through gloves, so whatever goes wrong stays inside. A restricted pod is a glovebox for a program: it can do its job, and very little else.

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

| Setting | Where | Docker course equivalent |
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
Warning: api-85568df69f-hgx7q (and 9 other pods): allowPrivilegeEscalation != false, unrestricted capabilities, runAsNonRoot != true, seccompProfile
namespace/busboard labeled (server dry run)
```

Ten pods, all for the same four reasons. Enforcement never touches running pods; it would refuse the **next** pod,
so the first restart of anything would fail. That is why the label comes last.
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
- **`psql` refuses a password file its group can read.** The migrations Job's first try as uid 70 printed:

```text
WARNING: password file "/etc/db/pgpass" has group or world access; permissions should be u=rw (0600) or less
```

  and then failed to log in. The Jobs and the backup now start with `install -m 600 /etc/db/pgpass /tmp/pgpass` (a
  private copy, owned by their own user) and point `PGPASSFILE` at the copy. Hardening often turns up a small fight
  like this one, between a program's own safety checks and how Kubernetes delivers files.
:::

:::step{type=predict title="Guess first" file="17-pod-security/k8s/api.yaml" line="65-76"}
:::question
The namespace enforces restricted. Someone runs `kubectl run plain -n busboard --image=busybox:1.37`, with no
securityContext. What happens?
:::
- [ ] The pod starts, and a warning is logged
- [ ] The pod starts, with the restricted settings added automatically
- [x] The API server refuses the pod, listing every rule it breaks
:::explain
`enforce` means refuse. Pod Security Admission does not change pods; it checks them and says exactly what is missing.
:::
:::

:::step{type=task task=restricted_namespace title="Your turn: a restricted namespace" file="17-pod-security/k8s/api.yaml" line="65-76"}
1. In `17-pod-security/k8s/api.yaml` and `feed.yaml`, replace the two TODOs in each with a container
   `securityContext` (no privilege escalation, read-only root file system, drop `ALL`) and a pod `securityContext`
   (`runAsNonRoot: true`, `runAsUser`, `runAsGroup` and `fsGroup` 10001, seccomp `RuntimeDefault`), as in `web.yaml`.
2. In `17-pod-security/k8s/namespace.yaml`, replace the TODO with the label
   `pod-security.kubernetes.io/enforce: restricted`.
3. Finished Jobs count too: their pods would not pass. Delete `migrate` and `restore`, then apply everything (the
   folder re-runs them as uid 70) and wait:

```bash run
cd /workspace/17-pod-security && kubectl delete job migrate restore -n busboard && kubectl apply -f k8s/ && for d in $(kubectl get deploy -n busboard -o name); do kubectl rollout status "$d" -n busboard --timeout=180s >/dev/null; done; kubectl rollout status statefulset/db -n busboard >/dev/null; kubectl wait --for=condition=Complete job/migrate job/restore -n busboard --timeout=120s && kubectl logs job/restore -n busboard | tail -1
```

```text
...
job.batch/migrate condition met
job.batch/restore condition met
stops in busboard_restore: 6
```

4. Ask the dry run again (nothing to warn about now), and try a careless pod:

```bash run
kubectl label --dry-run=server --overwrite ns busboard pod-security.kubernetes.io/enforce=restricted; kubectl run plain -n busboard --image=busybox:1.37 -- sleep 60
```

```text
namespace/busboard not labeled (server dry run)
Error from server (Forbidden): pods "plain" is forbidden: violates PodSecurity "restricted:latest": allowPrivilegeEscalation != false (container "plain" must set securityContext.allowPrivilegeEscalation=false), unrestricted capabilities (container "plain" must set securityContext.capabilities.drop=["ALL"]), runAsNonRoot != true (pod or container "plain" must set securityContext.runAsNonRoot=true), seccompProfile (pod or container "plain" must set securityContext.seccompProfile.type to "RuntimeDefault" or "Localhost")
```

"not labeled": the label is already there, and no warning means no pod would be refused. The plain pod is refused,
with a to-do list. The board kept running throughout (`curl -s 127.0.0.1:30080/api/arrivals`), and the next
backup will be written by uid 70: `ls -l` in its log shows the dump owned by `postgres`, not `root`.

The usual slips:

- **`CreateContainerConfigError: container has runAsNonRoot and image will run as root`**: `runAsNonRoot` without a
  `runAsUser`, on an image with no `USER` (the feed's). Give the user's number.
- **The feed crashes with `no GPS provider token`**: it cannot read the token file. Is `fsGroup` set, and the Secret's
  `defaultMode` 0440?
- **`Read-only file system`** in a log: the program writes somewhere other than the `emptyDir`s; mount one there.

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

```yaml
  validations:
    - expression: "object.spec.template.spec.containers.all(c, c.image.contains(':') && !c.image.endsWith(':latest'))"
      message: "every image needs a fixed version tag (not latest, not missing)"
```

`object` is the object being created or updated; `.all(c, ...)` is true when the condition holds for every container.
A policy says **what** to check (`matchConstraints`: which resources and operations); a separate
**ValidatingAdmissionPolicyBinding** says **where** (`matchResources`: which namespaces) and **what to do**
(`validationActions`: `Deny`, `Warn` or `Audit`). Like RBAC, the split lets one policy be reused, and rolled out as
`Warn` first.

A policy can also **change** objects: a **MutatingAdmissionPolicy** (stable since 1.36). A demo, bound to the
`default` namespace, that adds a label to every new Deployment:

```yaml
  mutations:
    - patchType: ApplyConfiguration
      applyConfiguration:
        expression: >
          Object{metadata: Object.metadata{labels: {"app.kubernetes.io/managed-by": "busboard-team"}}}
```

```bash run
kubectl create deployment map-test -n default --image=busybox:1.37 --dry-run=server -o jsonpath="{.metadata.labels}{'\n'}"
```

```text
{"app":"map-test","app.kubernetes.io/managed-by":"busboard-team"}
```

(That output needs the demo policy and its binding applied, which this page did and then removed.)
:::

:::step{type=task task=guardrails title="Your turn: Busboard's guardrails" file="17-pod-security/guardrails.yaml" line="2-5"}
1. Fill `17-pod-security/guardrails.yaml` with:
   - a **ValidatingAdmissionPolicy** `busboard-guardrails` (`apiVersion: admissionregistration.k8s.io/v1`), with
     `failurePolicy: Fail`, matching `deployments` and `statefulsets` in group `apps`, version `v1`, operations
     `CREATE` and `UPDATE`, and two validations: the image rule above, and
     `object.spec.template.spec.containers.all(c, has(c.resources.limits) && 'memory' in c.resources.limits)` with the
     message "every container needs a memory limit";
   - a **ValidatingAdmissionPolicyBinding** `busboard-guardrails` with `policyName: busboard-guardrails`,
     `validationActions: [Deny]`, and `matchResources.namespaceSelector.matchLabels` set to
     `app.kubernetes.io/part-of: busboard`.
2. Apply it, then try both mistakes with server dry runs:

```bash run
cd /workspace/17-pod-security && kubectl apply -f guardrails.yaml && sleep 3 && kubectl create deployment latest-test -n busboard --image=busboard-api:latest --dry-run=server 2>&1 | tail -1; kubectl create deployment nolimit-test -n busboard --image=busboard-api:1.2.0 --dry-run=server 2>&1 | tail -1; kubectl get deploy api -n busboard -o yaml | kubectl apply --dry-run=server -f - | tail -1
```

```text
validatingadmissionpolicy.admissionregistration.k8s.io/busboard-guardrails created
validatingadmissionpolicybinding.admissionregistration.k8s.io/busboard-guardrails created
error: failed to create deployment: deployments.apps "latest-test" is forbidden: ValidatingAdmissionPolicy 'busboard-guardrails' with binding 'busboard-guardrails' denied request: every image needs a fixed version tag (not latest, not missing)
error: failed to create deployment: deployments.apps "nolimit-test" is forbidden: ValidatingAdmissionPolicy 'busboard-guardrails' with binding 'busboard-guardrails' denied request: every container needs a memory limit
deployment.apps/api configured (server dry run)
```

Both mistakes are refused with your own words; the real API passes. Each refused command also printed a Pod Security
**warning** first: for a Deployment, Pod Security only warns (it enforces on pods, when they are created), while your
policy rejects the Deployment itself, before a single pod is tried.

The LimitRange from chapter 11 gives pods a default memory limit, so why insist on one in the Deployment? Because the
default is a guess for an unknown program; the policy makes the person who knows the program write a real number.

Press **Check**.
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
You add `pod-security.kubernetes.io/enforce=restricted` to a namespace whose running pods do not comply. What happens
to them?
:::
- [ ] They are evicted at once
- [x] Nothing, until they are replaced: enforcement checks pods when they are created, so the next restart or rollout would fail
- [ ] They are made compliant automatically
:::explain
That is why you dry-run the label first, fix every workload, and set the label last.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why can a CEL rule run inside the API server, when other custom logic needs a separate webhook program?
:::
- [ ] CEL is faster than any other language
- [x] CEL cannot loop for ever, call the network or touch files, so its cost is bounded and safe to run on every request
- [ ] CEL rules are compiled into Kubernetes itself
:::explain
CEL was designed to be evaluated safely inside other programs. The API server even estimates each expression's cost
before accepting a policy.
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

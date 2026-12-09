:::step{type=story title="Everyone is an administrator"}
Look at who you are on this cluster:

```bash run
kubectl auth whoami
```

```text
ATTRIBUTE                                           VALUE
Username                                            system:admin
Groups                                              [system:masters system:authenticated]
Extra: authentication.kubernetes.io/credential-id   [X509SHA256=38dc52a378fb3c15c089cdcdba13870168e69977af6bfca935f9920a20c1b225]
```

`system:masters`: the group that may do anything, with no rule able to stop it. That is right for the person who owns
a lab cluster. It is wrong for everyone and everything else that will talk to Busboard's cluster: the CI job that
ships new versions, the control room that wants to see what runs, a monitoring tool, and Busboard's own pods. Each
needs an identity of its own, allowed exactly what its job needs. That principle has a name, **least privilege**, and
Kubernetes enforces it with **RBAC**: role-based access control.

:::mission
See the API token every pod carries, give the CI job an identity that can roll out Deployments and nothing else, give
the control room a read-only kubeconfig, and take the unused tokens away from Busboard's pods.
:::
:::

:::step{type=concept title="Who, then what"}
A building's keys are handed out by job: the cleaner's ring opens the corridors and the store room, not the safe. RBAC hands out rights to the API the same way, and the rule is the same as for keys: nobody gets one they do not need.

:::photo{src="/lesson-images/kubernetes/key-ring.webp" alt="A ring of several metal keys of different shapes, with a small red pocket knife hanging from it" credit="Basile Morin" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AKey_ring.jpg"}
A ring of keys: each one opens some doors, and no others.
:::

Every request to the API server passes three gates, in order:

| Gate | Asks | Here |
|---|---|---|
| **authentication** | who is this? | a client certificate (your kubeconfig), a ServiceAccount token, or an identity from a company login (OIDC) |
| **authorization** | may this identity do this verb on this resource? | RBAC rules |
| **admission** | is this particular object acceptable? | chapter 17 |

There are two kinds of identity. **Users** are people, and Kubernetes keeps no list of them: it trusts whoever the
certificate or the login provider says. **ServiceAccounts** are identities for programs, stored as objects in a
namespace (`system:serviceaccount:<namespace>:<name>`).

RBAC is four kinds of object, and **everything not allowed is denied**:

| Object | Says | Scope |
|---|---|---|
| **Role** | a list of rules: these **verbs** on these **resources** of these **API groups** | one namespace |
| **ClusterRole** | the same | the whole cluster (or reusable in any namespace) |
| **RoleBinding** | gives a Role (or a ClusterRole) to **subjects** (users, groups, ServiceAccounts) | one namespace |
| **ClusterRoleBinding** | gives a ClusterRole to subjects | everywhere |

Verbs are the API's actions: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`. Resources are the plural
names from `kubectl api-resources` (chapter 1), each in its group: `deployments` in `apps`, `pods` and `secrets` in the
core group (written `""`).

Kubernetes ships four ClusterRoles meant to be granted per namespace: **`view`** (read everything except Secrets),
**`edit`** (change most things), **`admin`** (everything in the namespace, including its RBAC), and
**`cluster-admin`** (everything, everywhere).
:::

:::step{type=try title="The token in every pod"}
Every pod you have run in `busboard` runs as the namespace's `default` ServiceAccount, and Kubernetes mounted a token
for it into every container:

```bash run
kubectl exec -n busboard deploy/api -- ls /var/run/secrets/kubernetes.io/serviceaccount
```

```text
ca.crt
namespace
token
```

The token is a signed JWT. Its middle part says who it is and how long it lasts:

```bash run
kubectl exec -n busboard deploy/api -- python -c "
import base64, json
t = open('/var/run/secrets/kubernetes.io/serviceaccount/token').read().split('.')[1]
d = json.loads(base64.urlsafe_b64decode(t + '=' * (-len(t) % 4)))
print(json.dumps({k: d[k] for k in ('sub', 'exp', 'iat')})); print('valid for', (d['exp'] - d['iat']) // 3600, 'hours')"
```

```text
{"sub": "system:serviceaccount:busboard:default", "exp": 1828375116, "iat": 1796839116}
valid for 8760 hours
```

A year, on this cluster (the kubelet renews it long before). With it, any code running in the API pod can call the
cluster's API, at `https://kubernetes.default.svc`, as `busboard:default`. That account has no rights, so the API
refuses:

```text
403 {"kind":"Status","apiVersion":"v1","metadata":{},"status":"Failure","message":"secrets is forbidden: User \"system:serviceaccount:busboard:default\" cannot list resource \"secrets\" in API group \"\" in the namespace \"b
```

Safe today. But it is a working credential in every container, and the day someone grants the default account a role
"to make a tool work", every pod in the namespace inherits it, including one an attacker got into through a bug in
Busboard. A credential nobody needs should not exist.
:::

:::step{type=predict title="Guess first" file="16-rbac/k8s/deployer.yaml" line="1-19"}
:::question
`16-rbac/k8s/deployer.yaml` makes the ServiceAccount `deployer` and a Role with no rules yet. What may the deployer do
after you apply it?
:::
- [ ] Everything in busboard: a Role with no rules has no limits
- [x] Nothing: RBAC only allows what a rule grants, and without a RoleBinding even a full Role reaches nobody
- [ ] Read everything, write nothing
:::explain
Everything not granted is denied. An empty Role grants nothing, and a Role that is never bound grants nothing to
anyone.
:::
:::

:::step{type=task task=deployer_role title="Your turn: a deployment robot" file="16-rbac/k8s/deployer.yaml" line="18-19"}
The CI job that ships Busboard needs to roll out new versions (patch the Deployments), and to look at the pods to see
whether the rollout worked. Nothing else: no Secrets, no deleting.

1. In `16-rbac/k8s/deployer.yaml`, replace the first TODO with the Role's rules:

```yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

2. Replace the second TODO with a RoleBinding named `deployer` (a new object after a `---` line), whose `subjects`
   list the ServiceAccount `deployer` in `busboard` and whose `roleRef` is the Role `deployer` (`apiGroup:
   rbac.authorization.k8s.io`).
3. Apply, and ask the API server what the deployer may do. `--as` **impersonates** another identity, which your
   administrator account is allowed to do:

```bash run
cd /workspace/16-rbac && kubectl apply -f k8s/deployer.yaml && D=system:serviceaccount:busboard:deployer && for v in "patch deployments" "get pods" "get secrets" "delete deployments"; do printf "%-20s %s\n" "$v" "$(kubectl auth can-i $v -n busboard --as=$D)"; done
```

```text
serviceaccount/deployer unchanged
role.rbac.authorization.k8s.io/deployer configured
rolebinding.rbac.authorization.k8s.io/deployer created
patch deployments    yes
get pods             yes
get secrets          no
delete deployments   no
```

The whole list, and the deployer at work:

```bash run
kubectl auth can-i --list -n busboard --as=$D | head -4; kubectl annotate deployment api -n busboard --as=$D --overwrite busboard.example/last-deploy-by=deployer; kubectl get secret feed-token -n busboard --as=$D
```

```text
Resources                                       Non-Resource URLs                      Resource Names   Verbs
deployments.apps                                []                                     []               [get list watch patch]
clustertrustbundles.certificates.k8s.io         []                                     []               [get list watch]
pods                                            []                                     []               [get list]
deployment.apps/api annotated
Error from server (Forbidden): secrets "feed-token" is forbidden: User "system:serviceaccount:busboard:deployer" cannot get resource "secrets" in API group "" in the namespace "busboard"
```

(The `clustertrustbundles` line, and a few URLs further down, are granted to every signed-in identity by built-in
roles.) A Forbidden error says exactly who, which verb, which resource, which group and which namespace: everything you
need to write the missing rule, or to see that it should stay missing.

Some rights are worth more than they look. `create pods` lets an identity start a pod that mounts any Secret of the
namespace, so it is as good as `get secrets`. `pods/exec` opens a shell in running containers. `escalate`, `bind` and
`impersonate` let an identity grant itself more. Grant them only on purpose.

Press **Check**.
:::

:::step{type=concept title="A kubeconfig for a robot or a team"}
Programs outside the cluster (a CI runner, a dashboard on a laptop) sign in as a ServiceAccount with a **token**.
Since Kubernetes 1.24 tokens are no longer stored in Secrets for ever; you ask for one that expires:

```bash
kubectl create token dispatcher -n busboard --duration=24h
```

A kubeconfig wraps three things: where the cluster is (its address and its certificate authority, so the client can
trust it), who you are (here, a token), and a **context** that pairs the two with a default namespace.
`16-rbac/make-kubeconfig.sh` builds one for the dispatcher from your own kubeconfig's cluster entry and a 24-hour
token, with `kubectl config set-cluster`, `set-credentials` and `set-context`.

The control room needs to **see** everything Busboard runs, and change nothing. That is the built-in ClusterRole
`view`, granted only in `busboard` by a RoleBinding: a ClusterRole is a reusable list of rules, and a RoleBinding
decides where it applies.
:::

:::step{type=task task=dispatcher_no_tokens title="Your turn: a dispatcher, and no tokens in pods" file="16-rbac/k8s/default-sa.yaml" line="1-7"}
1. In `16-rbac/k8s/dispatcher.yaml`, replace the TODO with a RoleBinding `dispatcher-view` in `busboard`: subject the
   ServiceAccount `dispatcher`, and a `roleRef` to the **ClusterRole** `view`.
2. In `16-rbac/k8s/default-sa.yaml`, replace the TODO with `automountServiceAccountToken: false`: no pod that runs as
   the namespace's default account gets a token any more.
3. Apply the folder, restart every Busboard workload (a pod keeps the volumes it started with), and look:

```bash run
cd /workspace/16-rbac && kubectl apply -f k8s/ && kubectl rollout restart deployment -n busboard && kubectl rollout restart statefulset/db -n busboard && for d in $(kubectl get deploy -n busboard -o name); do kubectl rollout status "$d" -n busboard --timeout=180s >/dev/null; done; kubectl rollout status statefulset/db -n busboard >/dev/null; kubectl exec -n busboard deploy/api -- ls /var/run/secrets/kubernetes.io/serviceaccount
```

```text
...
ls: cannot access '/var/run/secrets/kubernetes.io/serviceaccount': No such file or directory
command terminated with exit code 2
```

(Shortened at the start: one line per object applied or restarted.) No token, no folder.

4. Make the dispatcher's kubeconfig and use it:

```bash run
cd /workspace/16-rbac && bash make-kubeconfig.sh && kubectl --kubeconfig dispatcher.kubeconfig auth whoami | head -2 && kubectl --kubeconfig dispatcher.kubeconfig get pods | head -3; kubectl --kubeconfig dispatcher.kubeconfig get secrets; kubectl --kubeconfig dispatcher.kubeconfig scale deployment/feed --replicas=0; kubectl --kubeconfig dispatcher.kubeconfig get pods -n kube-system
```

```text
wrote /workspace/16-rbac/dispatcher.kubeconfig (a 24-hour token for system:serviceaccount:busboard:dispatcher)
ATTRIBUTE                                           VALUE
Username                                            system:serviceaccount:busboard:dispatcher
NAME                         READY   STATUS        RESTARTS   AGE
api-7b7b9c879c-sxsxp         1/1     Terminating   0          29m
api-85568df69f-hgx7q         1/1     Running       0          18s
Error from server (Forbidden): secrets is forbidden: User "system:serviceaccount:busboard:dispatcher" cannot list resource "secrets" in API group "" in the namespace "busboard"
Error from server (Forbidden): deployments.apps "feed" is forbidden: User "system:serviceaccount:busboard:dispatcher" cannot patch resource "deployments/scale" in API group "apps" in the namespace "busboard"
Error from server (Forbidden): pods is forbidden: User "system:serviceaccount:busboard:dispatcher" cannot list resource "pods" in API group "" in the namespace "kube-system"
```

Sees Busboard's pods; cannot read its Secrets, cannot scale, cannot look outside `busboard`. The token expires in a
day; run the script again for a new one (Check signs in with it, so an expired file fails).

`dispatcher.kubeconfig` is a credential: in a real team it goes to the control room's machine, never into git.

Press **Check**.
:::

:::step{type=history title="From anyone-may to deny-by-default"}
Early Kubernetes authorized requests with **ABAC**, a file of rules on the API server's disk that needed a restart to
change. **RBAC**, with its rules as API objects, became stable in **1.8** (2017), and managed clusters turned it on by
default soon after.

The danger of an unprotected API is not theoretical. In February 2018, security researchers at RedLock found that
Tesla's Kubernetes console was open to the internet without a password; intruders had used it to run cryptocurrency
miners on Tesla's cloud account, and one pod held cloud credentials in plain view. Similar reports followed for years:
dashboards, kubelets and API servers reachable from anywhere, with default accounts that could do everything.

ServiceAccount tokens changed too. They used to be long-lived Secrets, valid for ever and readable by anyone who could
read Secrets. **Bound tokens**, requested for one pod, with an audience and an expiry, became stable in **1.22**
(2021), and from 1.24 Kubernetes stopped creating the old token Secrets automatically.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `create pods` in a namespace almost as powerful as `get secrets` there?
:::
- [ ] Pods can list Secrets by themselves
- [x] Whoever can create a pod can mount any Secret of the namespace into it and print it
- [ ] Creating a pod gives cluster-admin
:::explain
A pod's spec may name any Secret in its namespace as a volume or an env source. Grant pod creation as carefully as
Secret access.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You set `automountServiceAccountToken: false` on the default ServiceAccount. Why does a running API pod still have its
token?
:::
- [ ] The setting needs a node restart
- [x] Volumes are decided when a pod is created; existing pods keep theirs until they are replaced
- [ ] The setting applies only to new ServiceAccounts
:::explain
Restart the workloads (`kubectl rollout restart`) and the new pods are made without the token.
:::
:::

:::step{type=recap}
You can now:

- tell authentication (who), authorization (may they) and admission (is this object acceptable) apart;
- write a Role with rules (API groups, resources, verbs) and bind it to a ServiceAccount;
- grant a built-in ClusterRole (`view`) in one namespace with a RoleBinding;
- test permissions with `kubectl auth can-i` and `--as`, and read a Forbidden error;
- make a kubeconfig with a short-lived token from `kubectl create token`;
- remove API tokens from pods that never use them;
- name the rights that are worth more than they look (`create pods`, `pods/exec`, `escalate`, `bind`, `impersonate`).

Next, chapter 17: what a pod may do once it runs. Non-root users, read-only file systems, no extra capabilities,
one label that enforces it for the namespace, and rules of your own written in CEL.
:::

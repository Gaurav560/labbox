:::step{type=story title="Everyone is an administrator"}
Look at who you are on this cluster:

```bash run
kubectl auth whoami
```

```text
ATTRIBUTE                                           VALUE
Username                                            system:admin
Groups                                              [system:masters system:authenticated]
Extra: authentication.kubernetes.io/credential-id   [X509SHA256=039a3c7188ed4bdde4f4037582dbf1144c8cca391e818f650436776161799e36]
```

`system:masters`: the group that may do anything, with no rule able to stop it. That is right for the person who owns
a lab cluster. It is wrong for everyone and everything else that will talk to Busboard's cluster: the CI job that
ships new versions, the control room that wants to see what runs, a monitoring tool, and Busboard's own pods. Each
needs an identity of its own, allowed exactly what its job needs. That principle has a name, **least privilege**, and
Kubernetes enforces it with **RBAC**: role-based access control.

:::tip
**This chapter starts** with the whole board behind its Gateway, with the canary of chapter 15. Did you skip chapters, or is this a
new machine? Then the page adds what is missing, in one to four minutes. Is a task of chapter 15 still open? Then put the cluster to
this start yourself: `bash /lab/setup/busboard.sh 16`. Your files in `/workspace` stay.
:::

:::mission
See the API token every pod carries, give the CI job an identity that can roll out Deployments and nothing else, give
the control room a read-only kubeconfig, and take the unused tokens away from Busboard's pods. At the end, a node gets a login, too: for a
registry with a password.
:::
:::

:::step{type=concept title="Who, then what"}
A building's keys are handed out by job: the cleaner's ring opens the corridors and the store room, not the safe. RBAC hands
out rights to the API the same way, and the rule is the same as for keys: nobody gets one they do not need.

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

Kubernetes ships four ClusterRoles for people: **`view`** (read nearly everything, but no Secrets), **`edit`** (change most
things), **`admin`** (everything in a namespace, including its RBAC), and **`cluster-admin`** (everything, everywhere). The
first three are meant to be given in one namespace, with a RoleBinding.
:::

:::step{type=concept title="A Role and its binding, line by line"}
The public library imports its new books with a program that runs outside the cluster. It has to start an import Job, see how
it ends, and read its log. This is its identity with its rights:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: book-importer
  namespace: library
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role                          # what may be done
metadata:
  name: import-books
  namespace: library
rules:
  - apiGroups: ["batch"]
    resources: ["jobs"]
    verbs: ["create", "get", "watch"]
  - apiGroups: [""]                 # the core group has an empty name
    resources: ["pods", "pods/log"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding                   # who may do it
metadata:
  name: importer-may-import
  namespace: library
subjects:
  - kind: ServiceAccount
    name: book-importer
    namespace: library
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: import-books
```

- A rule is read as one sentence: "these verbs, on these resources, of these groups". Rules add up, and there is no rule that
  takes something away.
- `rules` stands at the left edge, beside `metadata`: a Role has no `spec`. The same goes for `subjects` and `roleRef`.
- The log of a pod is a **subresource**, `pods/log`, with rights of its own.
- `roleRef` can also name a ClusterRole. The librarians may read and change most things in their namespace, and only there:

```yaml
subjects:
  - kind: Group
    name: librarians                # a group from the library's login service
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: edit
```

A ClusterRole is a list of rules that every namespace can use. The binding decides where it counts: a RoleBinding, in its own
namespace; a ClusterRoleBinding, everywhere.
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
{"sub": "system:serviceaccount:busboard:default", "exp": 1829604602, "iat": 1798068602}
valid for 8760 hours
```

A year, on this cluster (the kubelet puts a fresh one there long before that). With it, any code in the API pod can talk to the
cluster's API, at `https://kubernetes.default.svc`. Try what an intruder would try first, and ask for the Secrets:

```bash run
kubectl exec -n busboard deploy/api -- python -c "
import ssl, urllib.error, urllib.request
d = '/var/run/secrets/kubernetes.io/serviceaccount/'
ask = urllib.request.Request('https://kubernetes.default.svc/api/v1/namespaces/busboard/secrets', headers={'Authorization': 'Bearer ' + open(d + 'token').read()})
try: print(urllib.request.urlopen(ask, context=ssl.create_default_context(cafile=d + 'ca.crt')).read()[:300])
except urllib.error.HTTPError as e: print(e.code, e.read().decode()[:260])"
```

```text
403 {"kind":"Status","apiVersion":"v1","metadata":{},"status":"Failure","message":"secrets is forbidden: User \"system:serviceaccount:busboard:default\" cannot list resource \"secrets\" in API group \"\" in the namespace \"busboard\"","reason":"Forbidden","details
```

The API server knows the caller by name, `system:serviceaccount:busboard:default`, and refuses: that account has no rights.

Safe today. But it is a working credential in every container, and the day someone grants the default account a role
"to make a tool work", every pod in the namespace inherits it, including one an attacker got into through a bug in
Busboard. A credential nobody needs should not exist.
:::

:::step{type=predict title="Guess first" file="16-rbac/k8s/deployer.yaml" line="1-19"}
:::question
`16-rbac/k8s/deployer.yaml` makes the ServiceAccount `deployer` and a Role that has no rules yet. What may the deployer do
after you apply it?
:::
- [ ] Everything in `busboard`: a Role without rules sets no limits
- [ ] Read everything in `busboard`: only changes need a rule
- [x] Nothing: what no rule allows is refused, and nobody has the Role
:::explain
Everything that is not granted is denied. An empty Role grants nothing, and a Role without a binding grants nothing to
anyone.
:::
:::

:::step{type=task task=deployer_role title="Your turn: a deployment robot" file="16-rbac/k8s/deployer.yaml" line="18-19"}
The CI job that ships Busboard rolls out new versions: it changes the Deployments with `kubectl set image`, follows them with
`kubectl rollout status`, and looks at the pods to see whether all went well.

1. In `16-rbac/k8s/deployer.yaml`, give the Role `deployer` the rights for that work, and no others:
   - Deployments: get, list, watch and patch;
   - pods: get and list.

   So: no Secrets, no deleting, no new pods. `kubectl api-resources` tells you the group of each kind.
2. Below it, as an object of its own, bind the Role to the ServiceAccount `deployer`. Call the binding `deployer`, too.
3. Apply, and ask the API server what the deployer may do now. `--as` puts on another identity (to **impersonate**, in the
   API's words), which an administrator may do:

```bash run
D=system:serviceaccount:busboard:deployer; cd /workspace/16-rbac && kubectl apply -f k8s/deployer.yaml && for v in "patch deployments" "get pods" "get secrets" "delete deployments"; do printf "%-20s %s\n" "$v" "$(kubectl auth can-i $v -n busboard --as=$D)"; done
```

```text
serviceaccount/deployer created
role.rbac.authorization.k8s.io/deployer created
rolebinding.rbac.authorization.k8s.io/deployer created
patch deployments    yes
get pods             yes
get secrets          no
delete deployments   no
```

The whole list, and the deployer at work:

```bash run
D=system:serviceaccount:busboard:deployer; kubectl auth can-i --list -n busboard --as=$D | head -7; kubectl annotate deployment api -n busboard --as=$D --overwrite busboard.example/last-deploy-by=deployer; kubectl get secret feed-token -n busboard --as=$D
```

```text
Resources                                       Non-Resource URLs                      Resource Names   Verbs
selfsubjectreviews.authentication.k8s.io        []                                     []               [create]
selfsubjectaccessreviews.authorization.k8s.io   []                                     []               [create]
selfsubjectrulesreviews.authorization.k8s.io    []                                     []               [create]
deployments.apps                                []                                     []               [get list watch patch]
clustertrustbundles.certificates.k8s.io         []                                     []               [get list watch]
pods                                            []                                     []               [get list]
deployment.apps/api annotated
Error from server (Forbidden): secrets "feed-token" is forbidden: User "system:serviceaccount:busboard:deployer" cannot get resource "secrets" in API group "" in the namespace "busboard"
```

Your two rules are there, `deployments.apps` and `pods`. The other lines come from two built-in roles. Every signed-in identity may ask who
it is and what it may do (`selfsubject...`), and every ServiceAccount may read the cluster's public certificates (`clustertrustbundles`).

The column `Resource Names` is empty, so each rule counts for every object of its kind. A rule can be narrower: with
`resourceNames: ["api"]` beside `resources`, its verbs count for the object `api` alone. (That works for verbs that name one
object, like `get` and `patch`. A `list` names none.)

And one thing this robot cannot do is `kubectl rollout undo`: to find the version before, that command reads the ReplicaSets,
and no rule allows it. It needs no such right. To go back, a pipeline ships the old version once more, with `set image`.

A Forbidden error says exactly who, which verb, which resource, which group and which namespace: everything you
need to write the missing rule, or to see that it should stay missing.

The usual slips:

- **`unknown field "spec"`**: `rules`, `subjects` and `roleRef` stand at the left edge. These kinds have no `spec`.
- **`patch deployments  no`**, although the rule is there: Deployments are in the group `apps`, not in the core group. Or the
  binding is missing, or it names another account.
- **`roleRef: Invalid value ... field is immutable`**: a binding cannot be pointed at another role later. Delete it, then apply again.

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

The control room needs to **see** what Busboard runs, and to change nothing. No rules have to be written for that: one of the
built-in ClusterRoles is made for it, and a RoleBinding gives it in `busboard` only.
:::

:::step{type=task task=dispatcher_no_tokens title="Your turn: a dispatcher, and no tokens in pods" file="16-rbac/k8s/default-sa.yaml" line="1-8"}
1. `16-rbac/k8s/dispatcher.yaml` has the control room's ServiceAccount, `dispatcher`. Give it a RoleBinding named
   `dispatcher-view`, with the built-in ClusterRole that can read nearly everything and no Secrets.
2. `16-rbac/k8s/default-sa.yaml` is the namespace's default account, as which every Busboard pod runs. Its field
   `automountServiceAccountToken` says whether such pods get a token. Set it so that they do not.
3. Apply the folder and restart everything (a pod keeps the volumes it was made with):

```bash run
cd /workspace/16-rbac && kubectl apply -f k8s/ && kubectl rollout restart deployment,statefulset -n busboard && for d in $(kubectl get deployments,statefulsets -n busboard -o name); do kubectl rollout status "$d" -n busboard --timeout=120s; done
```

```text
Warning: resource serviceaccounts/default is missing the kubectl.kubernetes.io/last-applied-configuration annotation which is required by kubectl apply. kubectl apply should only be used on resources created declaratively by either kubectl create --save-config or kubectl apply. The missing annotation will be patched automatically.
serviceaccount/default configured
serviceaccount/deployer unchanged
role.rbac.authorization.k8s.io/deployer unchanged
rolebinding.rbac.authorization.k8s.io/deployer unchanged
serviceaccount/dispatcher created
rolebinding.rbac.authorization.k8s.io/dispatcher-view created
deployment.apps/api restarted
deployment.apps/api-canary restarted
deployment.apps/cache restarted
deployment.apps/feed restarted
deployment.apps/web restarted
statefulset.apps/db restarted
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 2 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
deployment "api-canary" successfully rolled out
deployment "cache" successfully rolled out
deployment "feed" successfully rolled out
deployment "web" successfully rolled out
partitioned roll out complete: 1 new pods have been updated...
```

(The warning is about the default account: the cluster made it, not `kubectl apply`, and from now on your file looks after it.) Then look
for the token in the API's container:

```bash run
kubectl exec -n busboard deploy/api -- ls /var/run/secrets/kubernetes.io/serviceaccount
```

```text
ls: cannot access '/var/run/secrets/kubernetes.io/serviceaccount': No such file or directory
command terminated with exit code 2
```

No token, no folder.

4. Make the dispatcher's kubeconfig and use it:

```bash run
cd /workspace/16-rbac && bash make-kubeconfig.sh && kubectl --kubeconfig dispatcher.kubeconfig auth whoami | head -2 && kubectl --kubeconfig dispatcher.kubeconfig get pods | head -3; kubectl --kubeconfig dispatcher.kubeconfig get secrets; kubectl --kubeconfig dispatcher.kubeconfig scale deployment/feed --replicas=0; kubectl --kubeconfig dispatcher.kubeconfig get pods -n kube-system
```

```text
wrote /workspace/16-rbac/dispatcher.kubeconfig (a 24-hour token for system:serviceaccount:busboard:dispatcher)
ATTRIBUTE                                           VALUE
Username                                            system:serviceaccount:busboard:dispatcher
NAME                         READY   STATUS        RESTARTS      AGE
api-666b566ddb-tk77f         1/1     Terminating   0             76s
api-b5b997c64-fxfq5          1/1     Running       0             10s
Error from server (Forbidden): secrets is forbidden: User "system:serviceaccount:busboard:dispatcher" cannot list resource "secrets" in API group "" in the namespace "busboard"
Error from server (Forbidden): deployments.apps "feed" is forbidden: User "system:serviceaccount:busboard:dispatcher" cannot patch resource "deployments/scale" in API group "apps" in the namespace "busboard"
Error from server (Forbidden): pods is forbidden: User "system:serviceaccount:busboard:dispatcher" cannot list resource "pods" in API group "" in the namespace "kube-system"
```

It sees Busboard's pods. It cannot read its Secrets, cannot scale, and cannot look outside of `busboard`. The token expires in a
day. Run the script again for a new one (Check signs in with it, so an expired file fails).

`dispatcher.kubeconfig` is a credential: in a real team it goes to the control room's machine, and never into git.

The usual slips:

- **`no resources found` or `Forbidden` for the pods**: the RoleBinding is missing, or its `roleRef` says `kind: Role`. `view` is
  a ClusterRole.
- **The API pod still has its token** (the `ls` lists `ca.crt`, `namespace` and `token`): right after a rollout, you may have asked an
  old pod on its way out. Ask again ten seconds later. If it is still there, that pod was made before the change: restart the Deployment.

Press **Check**.
:::

:::step{type=try title="A login for the node: an image behind a password" file="16-rbac/practice/private-pod.yaml" line="7-11"}
One more identity is missing. Busboard's images were built on this machine, so nobody ever had to fetch them. At work a pipeline
builds an image and **pushes** it to a **registry**, and each node pulls it from there. The registry of a company is private: it asks who
is there. This time it is the node that needs a login.

This machine has no such registry, so start one. `practice/registry.py` is about 90 lines of Python. It speaks the same language as the real
ones, and knows one user, `depot`, with the password `signal-box-3`:

```bash run
docker rm -f depot-registry 2>/dev/null; docker run -d --name depot-registry -p 127.0.0.1:5000:5000 -v /workspace/16-rbac/practice/registry.py:/registry.py:ro busboard-api:1.2.0 python -u /registry.py > /dev/null; sleep 3; curl -s -w "\nwithout a login: %{http_code}\n" localhost:5000/v2/
```

```text
{"errors": [{"code": "UNAUTHORIZED"}]}
without a login: 401
```

**Push an image**, as a pipeline would. The name of an image says where it lives: `localhost:5000` is the registry, `depot/clock` the
image in it, `1.0` the tag. (Without a registry in front, the name means Docker Hub.) So log in, give the image that name, and push it. At the end
the copy on this machine goes away again, and so does the login:

```bash run
docker pull -q busybox:1.37; echo signal-box-3 | docker login localhost:5000 -u depot --password-stdin 2>/dev/null
docker tag busybox:1.37 localhost:5000/depot/clock:1.0 && docker push localhost:5000/depot/clock:1.0 | tail -1
docker rmi localhost:5000/depot/clock:1.0 | head -1; docker logout localhost:5000
```

```text
docker.io/library/busybox:1.37
Login Succeeded
1.0: digest: sha256:cb1107086087265ccee047477f22b4dd508c2c63fffea27d7305e689ecfc39f8 size: 527
Untagged: localhost:5000/depot/clock:1.0
Removing login credentials for localhost:5000
```

The line with `digest` is the registry's receipt. (A real registry speaks HTTPS. The Docker of this machine is told to let `localhost:5000`
pass without it.)

**Now a pod that wants this image.** `practice/private-pod.yaml` names it, and nothing else:

```bash run
kubectl apply -f /workspace/16-rbac/practice/private-pod.yaml; sleep 8; kubectl get pod private-clock -n default; kubectl events -n default --for pod/private-clock | grep "Failed to pull" | tail -1
```

```text
pod/private-clock created
NAME            READY   STATUS         RESTARTS   AGE
private-clock   0/1     ErrImagePull   0          8s
7s          Warning   Failed      Pod/private-clock   Failed to pull image "localhost:5000/depot/clock:1.0": Error response from daemon: Head "http://localhost:5000/v2/depot/clock/manifests/1.0": no basic auth credentials
```

`ErrImagePull`, and a little later `ImagePullBackOff`: the node was not let in, and it tries again more and more rarely. The end of the event
says why: no login.

The login goes into a Secret of a type of its own. It has to be in the **same namespace as the pod**:

```bash run
kubectl create secret docker-registry depot-login -n default --docker-server=localhost:5000 --docker-username=depot --docker-password=signal-box-3
kubectl get secret depot-login -n default -o jsonpath="{.type}{'\n'}"; kubectl get secret depot-login -n default -o jsonpath="{.data.\.dockerconfigjson}" | base64 -d; echo
```

```text
secret/depot-login created
kubernetes.io/dockerconfigjson
{"auths":{"localhost:5000":{"username":"depot","password":"signal-box-3","auth":"ZGVwb3Q6c2lnbmFsLWJveC0z"}}}
```

It is the file that `docker login` writes on your computer (`~/.docker/config.json`), in a Secret. `auth` is the user and the password once
more, in base64. Chapter 5 said what a Secret protects, and what not.

**Now you.** The pod has to name the Secret. In `practice/private-pod.yaml`, add this list to the pod's `spec`, beside `containers`:

```yaml
  imagePullSecrets:
    - name: depot-login
```

A pod that exists does not take a new `spec`, so replace it:

```bash run
kubectl replace --force -f /workspace/16-rbac/practice/private-pod.yaml; sleep 8; kubectl get pod private-clock -n default
```

```text
pod "private-clock" deleted from default namespace
pod/private-clock replaced
NAME            READY   STATUS    RESTARTS   AGE
private-clock   1/1     Running   0          9s
```

It runs. (Does it still say `ErrImagePull`? Then compare the indent: `imagePullSecrets` stands under `spec`, exactly below or above
`containers`.)

You need not write this into every pod. A **ServiceAccount** has the same field, and gives it to all pods that run under it:

```bash
kubectl patch serviceaccount default -n library -p '{"imagePullSecrets": [{"name": "depot-login"}]}'
```

With a real registry only the names change. On your own computer, with GitHub's registry and an image that you built there, called `my-app:1.0` here:

```bash
docker login ghcr.io -u YOUR_NAME                                    # it asks for an access token
docker tag my-app:1.0 ghcr.io/YOUR_NAME/my-app:1.0
docker push ghcr.io/YOUR_NAME/my-app:1.0
```

Give the cluster a login of its own that may only read, and never your own password. In a cloud's cluster the nodes often bring the right to read
the cloud's own registry, and then no pull secret is needed.

Take everything away again:

```bash run
kubectl delete pod private-clock -n default --grace-period=1; kubectl delete secret depot-login -n default; docker rm -f depot-registry
```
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
- [x] A new pod can mount any Secret of the namespace, and print it
- [ ] A new pod can list the namespace's Secrets with its own token
- [ ] A new pod runs with the rights of the person who created it
:::explain
A pod's spec may name any Secret in its namespace, as a volume or as a variable. So grant the creation of pods as carefully as
the reading of Secrets. The pod's token is no help here: it belongs to a ServiceAccount, and only has that account's rights.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You set `automountServiceAccountToken: false` on the default ServiceAccount. Why does a running API pod still have its token?
:::
- [ ] The setting works only for accounts that are made after it
- [x] A pod gets its volumes when it is made, and keeps them
- [ ] The node has to be started again before it takes effect
:::explain
Restart the workloads (`kubectl rollout restart`), and the new pods are made without the token.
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
- push an image to a private registry, and give a pod the login for it with a pull secret (`imagePullSecrets`);
- name the rights that are worth more than they look (`create pods`, `pods/exec`, `escalate`, `bind`, `impersonate`).

Next, chapter 17: what a pod may do once it runs. Non-root users, read-only file systems, no extra capabilities,
one label that enforces it for the namespace, and rules of your own written in CEL.
:::

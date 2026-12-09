:::step{type=story title="A token in plain sight"}
Open `02-inside-a-pod/k8s/feed-proto.yaml` again and look at line 21: the GPS provider's token, in plain text, in a
file that goes into version control, that anyone who can read the repository can copy, and that `kubectl get pod -o
yaml` prints for anyone who can read pods. Chapter 2 did that on purpose, to keep one idea at a time. A real feed
worker would have its token stolen the first week.

Settings have the same problem in a milder form. The API's city name and refresh time are baked into its image
(`ENV` in the Dockerfile). Changing one means building a new image, even though nothing in the code changed.

Kubernetes separates the two from the image with two kinds of object: a **ConfigMap** for settings, a **Secret** for
things like tokens and passwords. This chapter moves Busboard's settings and the feed's token into them, and turns the
feed into a real Deployment that writes to the shared Redis.

:::mission
Give the API its settings from a ConfigMap, watch what does and does not change when a setting changes, make a Secret
from the token file and look at how (un)secret it really is, and run the feed as a Deployment that reads its token
from a file.
:::
:::

:::step{type=concept title="ConfigMaps: settings outside the image"}
A **ConfigMap** is a named set of keys and values in a namespace. `05-config-secrets/k8s/config.yaml` holds Busboard's
settings:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: busboard-config
  namespace: busboard
data:
  BOARD_CITY: Varunpur
  BOARD_REFRESH_S: "5"
  LOG_FORMAT: json
```

Values are always text: `"5"` needs its quotes, or YAML reads a number and the API server refuses it. A pod can use a
ConfigMap in three ways:

| Way | In the container | Gets |
|---|---|---|
| `envFrom: [{configMapRef: {name: ...}}]` | every key becomes an environment variable | `BOARD_CITY=Varunpur`, ... |
| `env: [{name: X, valueFrom: {configMapKeyRef: {name: ..., key: ...}}}]` | one key, under a name you choose | one variable |
| a `configMap` **volume** | every key becomes a **file** in a folder | `/config/BOARD_CITY` containing `Varunpur` |

Environment variables suit short settings that a program reads at start; files suit whole configuration files (an
nginx config, a `routes.json`) and anything that should change while the program runs. The difference matters more
than it looks, as you will see.

This separation is one of the "twelve factors" of building services that Heroku's engineers published in 2011: config
lives in the environment, not in the code, so the **same image** runs in test and in production with different
settings. A ConfigMap is how Kubernetes delivers that environment.
:::

:::step{type=task task=api_config title="Your turn: the API's settings from a ConfigMap" file="05-config-secrets/k8s/api.yaml" line="31"}
1. In `05-config-secrets/k8s/api.yaml` (chapter 3's Deployment, with a new change-cause), replace the TODO with an
   `envFrom` list holding one `configMapRef` with the name `busboard-config`. It sits in the container, at the same
   indent as `ports`.
2. Apply the ConfigMap and the Deployment, and watch the API roll over to new pods:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/config.yaml -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard
```

```text
configmap/busboard-config created
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 2 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
```

Changing the pod template made a **new version** of the Deployment: a second ReplicaSet, and the old one scaled to
zero (kept, for rollbacks; chapter 12):

```bash run
kubectl rollout history deployment/api -n busboard; kubectl get rs -n busboard -l app.kubernetes.io/component=api
```

```text
deployment.apps/api 
REVISION  CHANGE-CAUSE
1         two copies are enough until the database arrives
2         settings from the ConfigMap busboard-config

NAME             DESIRED   CURRENT   READY   AGE
api-6dbd9db7b8   2         2         2       2s
api-7887c9bf6d   0         0         0       7m17s
```

3. The new pods see the settings, and the API now logs JSON (`LOG_FORMAT`):

```bash run
kubectl exec -n busboard deploy/api -- printenv BOARD_CITY LOG_FORMAT; kubectl logs -n busboard deploy/api --tail=1
```

```text
Varunpur
json
{"time": "2026-12-09T17:09:24", "level": "info", "msg": "Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)"}
```

(`deploy/api` picks one of the Deployment's pods for you. If kubectl says "Found 3 pods, using ..." right after a
rollout, it may have picked an old pod on its way out; run it again a few seconds later.)

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
You change `BOARD_REFRESH_S` in the ConfigMap from 5 to 3, and apply. The API's pods are not restarted. What do they
see?
:::
- [ ] 3, within a second: Kubernetes pushes the change into the pods
- [x] Still 5 in their environment, for as long as they run; a file mounted from the ConfigMap would change, about a minute later
- [ ] Nothing: the pods crash, because their configuration changed under them
:::explain
A process's environment is fixed when it starts; no one can change it from outside. Mounted ConfigMap files are
refreshed by the kubelet on its own schedule. The next step measures both.
:::
:::

:::step{type=try title="What changes, and when"}
`05-config-secrets/config-watch.yaml` is a small pod that uses the ConfigMap both ways: as environment variables and
as files in `/config`:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f config-watch.yaml; kubectl wait --for=condition=Ready pod/config-watch -n busboard >/dev/null; kubectl exec -n busboard config-watch -- sh -c 'ls /config; echo env=$BOARD_REFRESH_S file=$(cat /config/BOARD_REFRESH_S)'
```

```text
BOARD_CITY
BOARD_REFRESH_S
LOG_FORMAT
env=5 file=5
```

Change the setting, and time how long the file takes to follow:

```bash run
kubectl patch configmap busboard-config -n busboard -p '{"data":{"BOARD_REFRESH_S":"3"}}'; s=$(date +%s); until [ "$(kubectl exec -n busboard config-watch -- cat /config/BOARD_REFRESH_S)" = 3 ]; do sleep 2; done; echo "file changed after $(( $(date +%s) - s )) s"; kubectl exec -n busboard config-watch -- sh -c 'echo env=$BOARD_REFRESH_S file=$(cat /config/BOARD_REFRESH_S)'
```

```text
configmap/busboard-config patched
file changed after 70 s
env=5 file=3
```

The file changed after 70 seconds (the kubelet refreshes mounted ConfigMaps on its own sync, usually within a minute
or two); the environment never will. So a program that reads its settings from the environment, like Busboard's API,
needs **new pods** to see a change. `kubectl rollout restart` makes them, with the same rolling replacement as any
update:

```bash run
kubectl exec -n busboard deploy/api -- printenv BOARD_REFRESH_S; kubectl rollout restart deployment/api -n busboard; kubectl rollout status deployment/api -n busboard >/dev/null; kubectl exec -n busboard deploy/api -- printenv BOARD_REFRESH_S
```

```text
5
deployment.apps/api restarted
3
```

How does a restart make a "change"? It writes the current time into an annotation of the pod template, so the
template differs and the Deployment rolls out new pods:

```bash run
kubectl get deploy api -n busboard -o jsonpath="{.spec.template.metadata.annotations}{'\n'}"
```

```text
{"kubectl.kubernetes.io/restartedAt":"2026-12-09T17:11:44Z"}
```

Put the setting back from the file, restart again, and remove the watcher:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/config.yaml && kubectl rollout restart deployment/api -n busboard && kubectl delete pod config-watch -n busboard
```

One trap to know about: a ConfigMap file mounted with `subPath` (a single file placed inside an existing folder,
instead of the whole folder) is **never** refreshed. And a program that read a file once at start-up will not notice a
new one either, unless it watches the file.
:::

:::step{type=concept title="Secrets: what they protect, and what they do not"}
A **Secret** looks like a ConfigMap with a different `kind`, and its values are stored **base64-encoded**. Make one
from the token file (never from a manifest you would commit):

```bash run
cd /workspace/05-config-secrets && kubectl create secret generic feed-token -n busboard --from-file=feed_token=../busboard/secrets/feed_token.txt && kubectl get secret feed-token -n busboard
```

```text
secret/feed-token created
NAME         TYPE     DATA   AGE
feed-token   Opaque   1      0s
```

`generic` makes the type `Opaque` (any data); `--from-file=KEY=PATH` stores the file's contents under `KEY`. Now look
at what is stored:

```bash run
kubectl get secret feed-token -n busboard -o yaml | grep -E "^(data|  feed_token|type):"; kubectl get secret feed-token -n busboard -o jsonpath="{.data.feed_token}" | base64 -d
```

```text
data:
  feed_token: dmNiLWxpdmUtZmVlZC0zZjlhNzFjMgo=
type: Opaque
vcb-live-feed-3f9a71c2
```

An encoding is just another way of writing the same thing. The Rosetta Stone carries one decree in three scripts, and once one of them could be read, the others could be worked out; nothing on it was secret. base64 is the same kind of thing, and no key is needed to read it.

:::photo{src="/lesson-images/kubernetes/rosetta-stone.webp" alt="The dark grey Rosetta Stone in a glass case at the British Museum, its face covered in rows of carved writing" credit="APK" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File%3ARosetta_Stone%2C_British_Museum.jpg"}
The Rosetta Stone, British Museum: the same text in three scripts.
:::

**base64 is not encryption.** It is an encoding (so that binary data, like a certificate, fits in YAML), and anyone
can reverse it with one command, as you just did. So what does a Secret really protect?

| Risk | Secret's answer |
|---|---|
| The token in a manifest in git | gone: the Secret is created from a file you keep out of git (or by a tool, below) |
| Anyone who can read **pods** sees it | gone: pods only name the Secret; `kubectl get pod -o yaml` shows `secretName: feed-token`, not the token |
| Anyone who can read **Secrets** in the namespace | can read it: access rules (RBAC, chapter 16) must keep `get secrets` to the few who need it |
| Someone who copies the cluster's database files | can read it, unless the cluster has **encryption at rest** switched on (an API server setting; managed clouds offer it, often by default) |
| The token on the node's disk | not there: the kubelet keeps Secret volumes in memory (`tmpfs`), never on disk |

In production, teams usually go one step further and keep the real values in a secret manager (HashiCorp Vault, AWS
Secrets Manager, Google Secret Manager), with a controller such as the External Secrets Operator copying them into
Kubernetes Secrets, or commit only encrypted versions with a tool like Sealed Secrets. The pod side, which you write
next, stays exactly the same.

The token decodes with a newline at its end, because the file had one; the feed strips it when it reads the file.
:::

:::step{type=concept title="A Secret as a file, never an environment variable"}
Secrets can be used like ConfigMaps: as environment variables or as files. For anything really secret, **use files**.
An environment variable is copied into every child process, printed by any crash report or debug page that dumps the
environment, and readable in `/proc/<pid>/environ` by anyone who can inspect the process. A file is read when needed,
can have strict permissions, and is updated in place when the Secret changes.

A Secret volume in the pod, and its mount in the container:

```yaml
spec:
  volumes:
    - name: token
      secret:
        secretName: feed-token
        defaultMode: 0400          # the owner may read; nobody else may do anything
  containers:
    - name: feed
      volumeMounts:
        - name: token
          mountPath: /etc/feed     # the key feed_token becomes /etc/feed/feed_token
          readOnly: true
```

`defaultMode: 0400` is octal, as in `chmod 400`. Without it, Secret files get `0644`: readable by every user in the
container. (YAML reads `0400` as octal; JSON cannot, so in JSON you would write `256`.)

The folder has a curious shape, worth seeing once. After the next task, `kubectl exec -n busboard deploy/feed -- ls -la
/etc/feed/` shows:

```text
drwxrwxrwt 3 root root  100 Dec  9 17:09 .
drwxr-xr-x 1 root root 4096 Dec  9 17:09 ..
drwxr-xr-x 2 root root   60 Dec  9 17:09 ..2026_12_09_17_09_49.2014979410
lrwxrwxrwx 1 root root   32 Dec  9 17:09 ..data -> ..2026_12_09_17_09_49.2014979410
lrwxrwxrwx 1 root root   17 Dec  9 17:09 feed_token -> ..data/feed_token
```

`feed_token` is a link to `..data/feed_token`, and `..data` is a link to a folder named after the time it was written.
When the Secret (or a ConfigMap) changes, the kubelet writes a new timestamped folder and then swaps `..data` in one
step, so a program never reads half an old file and half a new one. This is how the 70-second refresh of the previous
step happened.
:::

:::step{type=try title="The feed without its Secret"}
`05-config-secrets/k8s/feed.yaml` is the feed as a Deployment: one copy, writing to the `cache` Service
(`redis://cache:6379/0`), reading its token from `/etc/feed/feed_token`. Its Secret volume is still a TODO. Apply it
as it is:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/feed.yaml; sleep 12; p=$(kubectl get pods -n busboard -l app.kubernetes.io/component=feed --sort-by=.metadata.creationTimestamp -o name | tail -1); kubectl get $p -n busboard; kubectl logs $p -n busboard | tail -1
```

```text
deployment.apps/feed created
NAME                   READY   STATUS   RESTARTS      AGE
feed-875f6d8f4-v89qb   0/1     Error    1 (12s ago)   13s
feed: no GPS provider token at /etc/feed/feed_token: give the container the feed_token secret
```

The feed refuses to run without its token: the crash loop of chapter 2, as intended.

Notice how this step found the right pod: the newest pod with the feed's label. `kubectl logs deploy/feed` would not
be safe here. A Deployment's logs come from any pod its selector matches, and chapter 2's `feed-proto` carries the
same two labels, so when this page was written kubectl answered `Found 2 pods, using pod/feed-proto` and showed the
prototype's happy log instead of the crash. Two things with the same labels is a trap; the task removes the prototype.
:::

:::step{type=task task=feed_secret title="Your turn: the feed's token from the Secret" file="05-config-secrets/k8s/feed.yaml" line="22-32"}
1. If you have not yet, create the Secret `feed-token` from `../busboard/secrets/feed_token.txt` with the key
   `feed_token`, as in the step above.
2. In `05-config-secrets/k8s/feed.yaml`, replace the first TODO with a `volumes` list holding a `secret` volume for
   `feed-token` with `defaultMode: 0400`, and the second with a `volumeMounts` list mounting it read-only at
   `/etc/feed`.
3. Apply it, wait, and remove chapter 2's prototypes (the pod and the finished job):

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/feed.yaml && kubectl rollout status deployment/feed -n busboard --timeout=90s && kubectl delete pod feed-proto -n busboard && kubectl delete job seed-once -n busboard
```

4. Look inside, and at the board through the API:

```bash run
kubectl logs -n busboard deploy/feed | head -2; kubectl exec -n busboard deploy/feed -- ls -lL /etc/feed/feed_token; curl -s 127.0.0.1:30081/api/arrivals | head -c 120; echo
```

```text
feed worker started, publishing to redis://cache:6379/0
round 1: 40 buses, arrivals published
-r-------- 1 root root 23 Dec  9 17:09 /etc/feed/feed_token
{"city":"Varunpur","updated":"17:09:56","served_by":"api-6dbd9db7b8-b8p8v","source":"live","age_s":0.0,"routes":[{"route
```

`"source":"live"`: for the first time in this course, the board shows live arrivals. The feed writes them into the
`cache` Redis, and the API reads them from the same Redis, both by its Service name. And the token is nowhere in the
feed's environment:

```bash run
kubectl exec -n busboard deploy/feed -- sh -c 'env | grep -c 3f9a71c2'
```

```text
0
command terminated with exit code 1
```

(`grep -c` exits with 1 when it counts nothing, and kubectl reports that; here it is the good news.)

The usual slips:

- **`secret "feed-token" not found`** in the pod's events (status `ContainerCreating`): the Secret is missing or in
  another namespace. A pod can only use Secrets of its own namespace.
- **`defaultMode: 400`** (no leading zero): YAML reads decimal 400, which is octal 0620, a different permission. Write
  `0400`.
- **The token still in the feed's env**: a `env` entry with `valueFrom: secretKeyRef` would work, and is exactly what
  this task avoids.

Press **Check**.
:::

:::step{type=history title="Secrets, ConfigMaps and their caveats"}
Secrets were in Kubernetes 1.0 (2015). ConfigMaps came later, in **1.2** (March 2016): before them, people abused
Secrets for plain settings, or baked settings into images. From the start, the documentation warned that Secrets were
"only" base64 and protected by access control; **encryption at rest** for the cluster's data store arrived as an
option in **1.7** (2017), and the major clouds later turned it on by default with keys held in their own key services.

Two smaller additions are worth knowing. **Immutable** ConfigMaps and Secrets (`immutable: true`, stable in 1.21,
2021) can never be changed, only replaced; the kubelet stops watching them, which saves the API server a great deal
of work on large clusters, and a bad edit can no longer reach running pods. And the habit of putting a hash of the
config into the pod template, so that a config change rolls out new pods by itself, became standard in tools like
Helm and Kustomize (chapters 21 and 22): Kustomize names its generated ConfigMaps with a hash suffix for exactly that
reason.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`kubectl get secret feed-token -o yaml` shows `feed_token: dmNiLWxpdmUt...`. Is the token safe from someone who can
run that command?
:::
- [ ] Yes: it is encrypted
- [x] No: base64 is an encoding anyone can reverse; access to Secrets must be limited with RBAC
- [ ] Yes, as long as they do not know the encryption key
:::explain
`base64 -d` reverses it. What protects a Secret is who may read it (RBAC), encryption at rest for the data store,
and keeping it out of git.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You change a value in a ConfigMap that the API reads with `envFrom`. How do running API pods pick it up?
:::
- [ ] Automatically, within a minute
- [x] Only when new pods start, for example with `kubectl rollout restart deployment/api`
- [ ] Never: a ConfigMap cannot be changed once used
:::explain
A process's environment is fixed at start. Mounted files are refreshed (after about a minute here); environment
variables never are.
:::
:::

:::step{type=recap}
You can now:

- move settings out of images into a ConfigMap, and give them to a container with `envFrom`, `valueFrom` or a volume;
- predict what follows a ConfigMap change (mounted files, after about a minute) and what does not (environment
  variables, `subPath` files), and roll out new pods with `kubectl rollout restart`;
- create a Secret from a file, read it back, and explain what base64, RBAC and encryption at rest each protect;
- mount a Secret as a read-only file with `defaultMode: 0400`, and keep secrets out of environment variables;
- read the `..data` folder that makes Secret and ConfigMap updates atomic;
- spot two objects sharing one Deployment's labels, and why `kubectl logs deploy/...` may then show the wrong pod.

Next, chapter 6: storage. Redis forgets everything when its pod restarts; you give it a disk that outlives the pod,
and make a storage class for the database.
:::

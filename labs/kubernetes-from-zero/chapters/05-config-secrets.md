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

:::tip
**This chapter starts** with the API (two copies), Redis, their Services and chapter 2's prototypes in the namespace `busboard`, as
chapter 4 left them. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a
task of chapter 4 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 5`. Your files in
`/workspace` stay.
:::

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

Values are always text: `"5"` needs its quotes, or YAML reads a number and the API server refuses it. A ConfigMap does
nothing by itself; a pod has to ask for it. There are three ways to ask:

| Way | In the container | A pod with `busboard-config` would get |
|---|---|---|
| `envFrom` | every key becomes an environment variable | `BOARD_CITY=Varunpur`, `BOARD_REFRESH_S=5`, `LOG_FORMAT=json` |
| `env` with `valueFrom` | one key, under a name you choose | for example `CITY=Varunpur` |
| a `configMap` **volume** | every key becomes a **file** in a folder | `/config/BOARD_CITY` containing `Varunpur` |

Here are the first two in the pod of the public library's search service. Its settings are in two ConfigMaps,
`search-settings` and `branch`:

```yaml
spec:
  containers:
    - name: search
      image: library-search:4.0
      envFrom:                      # every key of search-settings becomes a variable
        - configMapRef:
            name: search-settings
      env:                          # one more variable, taken from one key of branch
        - name: CITY
          valueFrom:
            configMapKeyRef:
              name: branch
              key: city
```

Both are **lists**: `envFrom` may name several ConfigMaps, and `env` holds one entry per variable. The third way, the
volume, comes later in this chapter.

Environment variables suit short settings that a program reads at start; files suit whole configuration files (an
nginx config, a `routes.json`) and anything that should change while the program runs. The difference matters more
than it looks, as you will see.

This separation is one of the "twelve factors" of building services that Heroku's engineers published in 2011: config
lives in the environment, not in the code, so the **same image** runs in test and in production with different
settings. A ConfigMap is how Kubernetes delivers that environment.
:::

:::step{type=task task=api_config title="Your turn: the API's settings from a ConfigMap" file="05-config-secrets/k8s/api.yaml" line="31"}
1. `05-config-secrets/k8s/api.yaml` is chapter 3's Deployment with a new change-cause. Replace the TODO so that **every**
   key of `busboard-config` becomes an environment variable of the `api` container. You need the first of the two ways
   above; it belongs to the container, at the same indent as `ports`.
2. Apply the ConfigMap and the Deployment, and watch the API roll over to new pods:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/config.yaml -f k8s/api.yaml && kubectl rollout status deployment/api -n busboard
```

```text
configmap/busboard-config created
deployment.apps/api configured
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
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
api-6dbd9db7b8   2         2         2       5s
api-7887c9bf6d   0         0         0       18s
```

3. The new pods see the settings, and the API now logs JSON (`LOG_FORMAT`):

```bash run
kubectl exec -n busboard deploy/api -- printenv BOARD_CITY LOG_FORMAT; kubectl logs -n busboard deploy/api --tail=1
```

```text
Varunpur
json
Found 2 pods, using pod/api-6dbd9db7b8-s89zj
{"time": "2026-12-24T04:06:59", "level": "info", "msg": "Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)"}
```

(`deploy/api` picks one of the Deployment's pods for you, and says which. If it says "Found 3 pods" right after a rollout,
it may have picked an old pod on its way out; run it again a few seconds later.)

The usual slips:

- **`unknown field "spec.template.spec.envFrom"`**: the lines stand under the pod's `spec`, not in the container. Indent
  them like `ports`.
- **`configmap "busboard-config" not found`** in the pod's events (status `CreateContainerConfigError`): the ConfigMap is
  missing, or its name is spelled differently.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
You change `BOARD_REFRESH_S` in the ConfigMap from 5 to 3, and nothing restarts the API's pods. What does the API's
program find in its environment a few minutes later?
:::
- [ ] 3, because Kubernetes passes a changed ConfigMap on to the pods that use it
- [ ] No `BOARD_REFRESH_S` at all, because the ConfigMap it came from was replaced
- [x] Still 5, because a program's environment is fixed at the moment it starts
:::explain
Nobody can change the environment of a running process from outside. A **file** that comes from a ConfigMap is another
matter: the kubelet can write it again while the program runs. The next step measures both.
:::
:::

:::step{type=try title="What changes, and when"}
`05-config-secrets/config-watch.yaml` is a small pod that uses the ConfigMap both ways: as environment variables and
as files in `/config`. Open it and look at the last lines: `volumes` gives the pod a volume named `config`, filled from the
ConfigMap, and `volumeMounts` puts that volume at `/config` in the container. Start the pod and look inside:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f config-watch.yaml && kubectl wait --for=condition=Ready pod/config-watch -n busboard --timeout=60s
kubectl exec -n busboard config-watch -- sh -c 'ls /config; echo env=$BOARD_REFRESH_S file=$(cat /config/BOARD_REFRESH_S)'
```

```text
pod/config-watch created
pod/config-watch condition met
BOARD_CITY
BOARD_REFRESH_S
LOG_FORMAT
env=5 file=5
```

Change the setting, and look at the file every ten seconds until it follows:

```bash run
kubectl patch configmap busboard-config -n busboard -p '{"data":{"BOARD_REFRESH_S":"3"}}'
start=$(date +%s)
until [ "$(kubectl exec -n busboard config-watch -- cat /config/BOARD_REFRESH_S)" = 3 ]; do echo "after $(( $(date +%s) - start )) s: the file still says 5"; sleep 10; done
echo "after $(( $(date +%s) - start )) s: the file says 3"
kubectl exec -n busboard config-watch -- sh -c 'echo env=$BOARD_REFRESH_S file=$(cat /config/BOARD_REFRESH_S)'
```

```text
configmap/busboard-config patched
after 0 s: the file still says 5
after 11 s: the file still says 5
after 21 s: the file still says 5
after 31 s: the file still says 5
after 41 s: the file still says 5
after 51 s: the file still says 5
after 61 s: the file still says 5
after 71 s: the file says 3
env=5 file=3
```

The file followed after about a minute, because the kubelet looks at each pod's ConfigMaps about once a minute. On your
machine it can take up to two minutes, or no time at all, when the kubelet happens to look just then. The environment never
follows. So a program that reads its settings from the environment, like Busboard's API, needs **new pods** to see a change.
`kubectl rollout restart` makes them, with the same rolling replacement as any update:

```bash run
kubectl exec -n busboard deploy/api -- printenv BOARD_REFRESH_S
kubectl rollout restart deployment/api -n busboard && kubectl rollout status deployment/api -n busboard && sleep 3
kubectl exec -n busboard deploy/api -- printenv BOARD_REFRESH_S
```

```text
5
deployment.apps/api restarted
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 out of 2 new replicas have been updated...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
3
```

How does a restart make a "change"? It writes the current time into an annotation of the pod template, so the
template differs and the Deployment rolls out new pods:

```bash run
kubectl get deploy api -n busboard -o jsonpath="{.spec.template.metadata.annotations}{'\n'}"
```

```text
{"kubectl.kubernetes.io/restartedAt":"2026-12-23T21:40:17Z"}
```

Put the setting back from the file, restart again, and remove the watcher:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/config.yaml && kubectl rollout restart deployment/api -n busboard && kubectl delete pod config-watch -n busboard --grace-period=1
```

(`--grace-period=1`: the watcher's program is a plain `sleep`, which ignores the polite request to stop. Without this,
Kubernetes would wait its usual 30 seconds before ending it.)

One trap to know about: a ConfigMap file mounted with `subPath` (a single file placed inside an existing folder,
instead of the whole folder) is **never** refreshed. And a program that read a file once at start-up will not notice a
new one either, unless it watches the file.
:::

:::step{type=concept title="Secrets: what they protect, and what they do not"}
A **Secret** looks like a ConfigMap with a different `kind`, and its values are stored **base64-encoded**. Practise on
something small: the code of the bus depot's north gate. Put it into a file, and make a Secret from that file (never from
a manifest you would commit):

```bash run
echo north-gate-7719 > /tmp/gate.txt
kubectl create secret generic gate-code -n busboard --from-file=code=/tmp/gate.txt
kubectl get secret gate-code -n busboard
```

```text
secret/gate-code created
NAME        TYPE     DATA   AGE
gate-code   Opaque   1      0s
```

`generic` makes the type `Opaque` (any data). Two other types have a fixed shape: `kubectl create secret tls` for a certificate
with its key, and `kubectl create secret docker-registry` for the login to an image registry (chapter 16 uses one).
`--from-file=KEY=PATH` stores the contents of the file at `PATH` under the name `KEY`: here the key is `code`. Now look at what is
stored, and turn it back:

```bash run
kubectl get secret gate-code -n busboard -o yaml
kubectl get secret gate-code -n busboard -o jsonpath="{.data.code}" | base64 -d
```

```text
apiVersion: v1
data:
  code: bm9ydGgtZ2F0ZS03NzE5Cg==
kind: Secret
metadata:
  creationTimestamp: "2026-12-23T21:40:32Z"
  name: gate-code
  namespace: busboard
  resourceVersion: "4878"
  uid: 02780c19-1be2-4795-9b8e-d36be967fa36
type: Opaque
north-gate-7719
```

The last line is the gate's code, in plain text.

An encoding is just another way of writing the same thing. The Rosetta Stone carries one decree in three scripts, and
once one of them could be read, the others could be worked out; nothing on it was secret. base64 is the same kind of
thing, and no key is needed to read it.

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
| Someone who gets at the cluster's own database | can read it, unless **encryption at rest** is switched on (you will see it below) |
| The file that a pod reads the token from | kept in memory (`tmpfs`): the kubelet never writes a Secret volume to the node's disk |

**Look at the fourth row yourself.** The cluster keeps every object in a small database, a file on this machine's disk (chapter 1).
Only root may open it. But you may start containers with the Docker of this node, and a container can be given any folder of
the node:

```bash run
docker run -q --rm -v /var/lib/rancher/k3s/server/db:/store:ro busybox:1.37 sh -c "cat /store/state.db /store/state.db-wal | strings | grep -m1 -A11 'secrets/busboard/gate-codek8s'"
```

```text
/registry/secrets/busboard/gate-codek8s
Secret
	gate-code
busboard"
*$47ff214c-ddce-4691-aec6-cf982a3bccd42
kubectl-create
Update
FieldsV1:-
+{"f:data":{".":{},"f:code":{}},"f:type":{}}B
code
north-gate-7719
Opaque
```

There it stands, not even in base64, without a single question to the API server and its access rules. (That is also why the right to use
a node's Docker counts as full power over the node.) **Encryption at rest** closes this hole: the API server encrypts Secrets before it
writes them into its database. On k3s it is an option for the start of the server, `--secrets-encryption`. The administrator of a cluster can ask
whether it is on. On this machine the answer is no:

```text
# k3s secrets-encrypt status
Encryption Status: Disabled, no configuration file found
```

Managed clusters encrypt this store for you, or offer it as a setting. Ask before you put the first real password in.

The other question is where the **real values** live, when they must not be in git. Three tools are common, and each has its case:

| Tool | What is in git | Who turns it into a Secret | Take it when |
|---|---|---|---|
| **External Secrets Operator** | only the name of a value | a controller in the cluster. It fetches the value from a secret manager (AWS Secrets Manager, Google Secret Manager, HashiCorp Vault) and keeps the Secret up to date | your company has a secret manager, or several clusters need the same values |
| **Sealed Secrets** | the whole Secret, encrypted for one cluster | a controller in that cluster. Nobody else has the key | everything has to be in git, and you want no other service |
| **SOPS** | any YAML, JSON or `.env` file, with its values encrypted | whoever holds the key: usually your pipeline, just before it applies the file | you have more than Kubernetes files to protect |

The pod side, which you write next, stays exactly the same with all of them: at the end there is a Secret.

The gate's code came back with a line break at its end, because the file had one. A program that reads a Secret's file
has to remove it, as Busboard's feed does. Clean up the practice Secret and its file:

```bash run
kubectl delete secret gate-code -n busboard; rm /tmp/gate.txt
```
:::

:::step{type=concept title="A Secret as a file, never an environment variable"}
Secrets can be used like ConfigMaps: as environment variables or as files. For anything really secret, **use files**.
An environment variable is copied into every child process, printed by any crash report or debug page that dumps the
environment, and readable in `/proc/<pid>/environ` by anyone who can inspect the process. A file is read when needed,
can have strict permissions, and is updated in place when the Secret changes.

It takes two entries. The **pod** gets a volume that is filled from the Secret, and the **container** says where it wants
to see that volume. Here is the library's search service again, with the password of its index in a Secret named
`index-login` under the key `password`:

```yaml
spec:
  volumes:                          # the pod's volumes: a name of your choice, and what fills it
    - name: login
      secret:
        secretName: index-login
        defaultMode: 0440           # the files' permissions: owner and group may read, nobody may write
  containers:
    - name: search
      image: library-search:4.0
      volumeMounts:                 # what this container sees, and where
        - name: login               # the volume's name, from above
          mountPath: /run/index     # the key `password` becomes the file /run/index/password
          readOnly: true
```

The program finds its password in `/run/index/password`. `defaultMode: 0440` is octal, as in `chmod 440`; `0400` would let
only the owner read. Without a `defaultMode`, Secret files get `0644`: readable by every user in the container. (YAML
reads `0440` as octal because of the leading zero. JSON has no octal numbers, so there you would write `288`.)

Who is the **owner** of these files? Always root. So `0400` is right as long as the program itself runs as root, and that is
what Busboard's feed does today. A program with a user of its own cannot open such a file at all, which is the usual surprise
with this setting. Chapter 17 gives the feed a user of its own, and there the permission changes, too.
:::

:::step{type=try title="The feed without its Secret"}
`05-config-secrets/k8s/feed.yaml` is the feed as a Deployment: one copy, writing to the `cache` Service
(`redis://cache:6379/0`), reading its token from `/etc/feed/feed_token`. Nothing puts a file there yet: that is the
TODO of the next task. Apply it as it is, and look at the newest of the feed's pods:

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/feed.yaml; sleep 12; p=$(kubectl get pods -n busboard -l app.kubernetes.io/component=feed --sort-by=.metadata.creationTimestamp -o name | tail -1); kubectl get $p -n busboard; kubectl logs $p -n busboard | tail -1
```

```text
deployment.apps/feed created
NAME                   READY   STATUS             RESTARTS     AGE
feed-875f6d8f4-6scgw   0/1     CrashLoopBackOff   1 (9s ago)   12s
feed: no GPS provider token at /etc/feed/feed_token: give the container the feed_token secret
```

The feed refuses to run without its token: the crash loop of chapter 2, as intended. (`Running` or `Error` in place of
`CrashLoopBackOff`? Then you looked in the second between two starts. Ask again a few seconds later.)

The command found the right pod by asking for the **newest** pod with the feed's labels. Here is why it did not simply use
`deploy/feed`:

```bash run
kubectl logs deploy/feed -n busboard --tail=1
```

```text
Found 2 pods, using pod/feed-proto
Defaulted container "feed" out of: feed, render-config (init), cache (init)
round 61: 40 buses, arrivals published
```

A Deployment's logs come from any pod its selector matches, and chapter 2's `feed-proto` carries the same two labels. So
kubectl picked the prototype and showed its happy log instead of the crash. Two things with the same labels is a trap; the
next task removes the prototype.
:::

:::step{type=task task=feed_secret title="Your turn: the feed's token from the Secret" file="05-config-secrets/k8s/feed.yaml" line="22-32"}
1. Create the Secret **`feed-token`** in `busboard` from the file `/workspace/busboard/secrets/feed_token.txt`, with the
   token under the key **`feed_token`**. It is one command, like the one for the gate's code.
2. In `05-config-secrets/k8s/feed.yaml`, replace the first TODO with a volume that is filled from this Secret, its file
   readable by the owner only (`0400`), and the second with the mount: read-only, at `/etc/feed`. The feed then finds its
   token where `FEED_TOKEN_FILE` says, in `/etc/feed/feed_token`.
3. Apply it, wait, and remove chapter 2's prototypes (the pod and the finished job):

```bash run
cd /workspace/05-config-secrets && kubectl apply -f k8s/feed.yaml && kubectl rollout status deployment/feed -n busboard --timeout=90s && kubectl delete pod/feed-proto job/seed-once -n busboard --ignore-not-found
```

```text
deployment.apps/feed configured
Waiting for deployment "feed" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "feed" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "feed" rollout to finish: 1 old replicas are pending termination...
deployment "feed" successfully rolled out
pod "feed-proto" deleted from busboard namespace
job.batch "seed-once" deleted from busboard namespace
```

4. Look inside, and at the board through the API:

```bash run
kubectl logs -n busboard deploy/feed | head -2; kubectl exec -n busboard deploy/feed -- ls -lL /etc/feed/feed_token; curl -s 127.0.0.1:30081/api/arrivals | head -c 120; echo
```

```text
feed worker started, publishing to redis://cache:6379/0
round 1: 40 buses, arrivals published
-r-------- 1 root root 23 Dec 23 21:41 /etc/feed/feed_token
{"city":"Varunpur","updated":"21:41:08","served_by":"api-88bcc856b-8rb5p","source":"live","age_s":0.3,"routes":[{"route"
```

`"source":"live"`: for the first time in this course, the board shows live arrivals. The feed writes them into the
`cache` Redis, and the API reads them from the same Redis, both by its Service name. And the token is nowhere in the
feed's environment, only the path of its file:

```bash run
kubectl exec -n busboard deploy/feed -- sh -c 'env | grep FEED; env | grep 3f9a71c2 || echo "no variable holds the token"'
```

```text
FEED_TOKEN_FILE=/etc/feed/feed_token
no variable holds the token
```

The usual slips:

- **`secret "feed-token" not found`** in the pod's events (status `ContainerCreating`): the Secret is missing or in
  another namespace. A pod can only use Secrets of its own namespace.
- **The feed still says that there is no token**: the key has another name, so the file has too. `kubectl describe secret
  feed-token -n busboard` lists the keys. Delete the Secret and create it again.
- **`defaultMode: 400`** (no leading zero): YAML reads decimal 400, which is octal 0620, a different permission. Write
  `0400`.
- **The token still in the feed's environment**: an `env` entry with `valueFrom: secretKeyRef` would work, and is exactly what
  this task avoids.

Press **Check**.
:::

:::step{type=try title="How a new value arrives without half a file"}
The folder with the token has a curious shape, worth seeing once:

```bash run
kubectl exec -n busboard deploy/feed -- ls -la /etc/feed/
```

```text
total 4
drwxrwxrwt 3 root root  100 Dec 23 21:41 .
drwxr-xr-x 1 root root 4096 Dec 23 21:41 ..
drwxr-xr-x 2 root root   60 Dec 23 21:41 ..2026_12_23_21_41_01.3515675393
lrwxrwxrwx 1 root root   32 Dec 23 21:41 ..data -> ..2026_12_23_21_41_01.3515675393
lrwxrwxrwx 1 root root   17 Dec 23 21:41 feed_token -> ..data/feed_token
```

`feed_token` is a link to `..data/feed_token`, and `..data` is a link to a folder named after the time it was written.
When the Secret (or a ConfigMap) changes, the kubelet writes a new folder with a new time and then moves the link
`..data` to it in one step. A program therefore never reads half an old file and half a new one. This is how the setting
in `/config` changed earlier in this chapter.
:::

:::step{type=history title="Secrets, ConfigMaps and their caveats"}
Secrets were in Kubernetes 1.0 (2015). ConfigMaps came later, in **1.2** (March 2016): before them, people abused
Secrets for plain settings, or baked settings into images. From the start, the documentation warned that Secrets were
"only" base64 and protected by access control; **encryption at rest** for the cluster's data store arrived as an
option in **1.7** (2017), and the big clouds' managed clusters now encrypt that store by themselves.

Two smaller additions are worth knowing. **Immutable** ConfigMaps and Secrets (`immutable: true`, stable in 1.21,
2021) can never be changed, only replaced; the kubelet stops watching them, which saves the API server a great deal
of work on large clusters, and a bad edit can no longer reach running pods. And the habit of putting a hash of the
config into the pod template, so that a config change rolls out new pods by itself, became standard in tools like
Kustomize and Helm (chapters 21 and 22): Kustomize names its generated ConfigMaps with a hash suffix for exactly that
reason.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`kubectl get secret feed-token -n busboard -o yaml` shows `feed_token: dmNiLWxpdmUt...`. Who can turn that text back into
the token?
:::
- [x] Anyone who may read the Secret, because base64 needs no key
- [ ] Only the pods that mount it, because the kubelet decodes it for them
- [ ] Only someone who holds the key that the cluster encrypts Secrets with
:::explain
`base64 -d` reverses it, on any computer. What protects a Secret is who may read it (access rules, chapter 16),
encryption at rest for the cluster's own files, and keeping it out of git.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The API takes a ConfigMap with `envFrom`, and you have changed a value in it. What makes the API use the new value?
:::
- [ ] A minute or two of patience, until the kubelet has refreshed the pods
- [x] New pods, for example from `kubectl rollout restart deployment/api`
- [ ] Applying `api.yaml` once more, so that it reads the ConfigMap again
:::explain
A process gets its environment when it starts, so only new pods see the new value. The kubelet refreshes mounted files,
not environments. And applying an `api.yaml` that has not changed does nothing: kubectl answers `unchanged`.
:::
:::

:::step{type=recap}
You can now:

- move settings out of images into a ConfigMap, and give them to a container with `envFrom`, `valueFrom` or a volume;
- predict what follows a ConfigMap change (mounted files, after about a minute) and what does not (environment
  variables, `subPath` files), and roll out new pods with `kubectl rollout restart`;
- create a Secret from a file, read it back, and explain what base64, RBAC and encryption at rest each protect;
- say when to take the External Secrets Operator, Sealed Secrets or SOPS to keep the real values out of git;
- mount a Secret as a read-only file with `defaultMode: 0400`, and keep secrets out of environment variables;
- explain how the `..data` link lets a Secret or ConfigMap file change in one step;
- spot two objects sharing one Deployment's labels, and why `kubectl logs deploy/...` may then show the wrong pod.

Next, chapter 6: storage. Redis forgets everything when its pod restarts; you give it a disk that outlives the pod,
and make a storage class for the database.
:::

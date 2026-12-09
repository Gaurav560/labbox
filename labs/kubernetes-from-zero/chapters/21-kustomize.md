:::step{type=story title="Twenty folders and a second city"}
Busboard's manifests are now spread over twenty chapter folders: the API's current version in chapter 20, the feed's in
chapter 17, the database's in chapter 19. Nobody could deploy Busboard again from scratch without this course open
beside them. And the transport office wants a **staging** copy for testing new routes: the same application, with a
different namespace, one API copy and a different city name on its board.

Copying the files and editing them by hand is how most teams start, and it fails the same way every time: a fix made
in production's copy never reaches staging's, and after a few months nobody knows which differences are on purpose.
**Kustomize**, built into `kubectl`, keeps one **base** and describes each environment as a small set of differences,
an **overlay**, with no templates at all.

:::mission
Gather Busboard into one base, describe production and staging as overlays, pin every image's version in one place,
and change a setting that rolls the API out by itself.
:::
:::

:::step{type=concept title="A base and its overlays"}
A tailor does not cut a new shirt for every customer from scratch; he takes a good pattern and alters it: longer sleeves here, a narrower collar there. A base and its overlays are a pattern and its alterations.

:::photo{src="/lesson-images/kubernetes/tailor.webp" alt="A tailor in a white kurta working at an old black treadle sewing machine on a wooden table, cloth spread around him" credit="Jorge Royan" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AIndia_-_Varanasi_tailor_sewing_machine_-_1096.jpg"}
A tailor at his sewing machine in Varanasi: one pattern, altered for each customer.
:::

`21-kustomize/` holds:

```text
base/
  kustomization.yaml      what the base is made of
  api.yaml  api-service.yaml  feed.yaml  web.yaml  cache.yaml  db.yaml   (each workload, as it stands today)
  default.conf            nginx's config
overlays/
  prod/kustomization.yaml       production: the base, pinned and sized
  staging/kustomization.yaml    staging: the base, in another namespace, smaller
```

A `kustomization.yaml` lists **resources** (files, or other kustomizations) and **transformations** applied to all of
them:

| Field | Does |
|---|---|
| `resources` | the files (or another base, `../../base`) to start from |
| `namespace` | puts every object in this namespace |
| `labels` | adds labels to every object |
| `images` | changes image names or tags wherever they appear: `busboard-api` becomes `busboard-api:1.3.0` |
| `replicas` | sets the number of copies of named workloads |
| `configMapGenerator`, `secretGenerator` | make ConfigMaps or Secrets from literals or files, with a **hash** of their contents in the name |
| `patches` | any other change, as a strategic merge or JSON patch |

`kubectl kustomize <dir>` prints the result; `kubectl apply -k <dir>` applies it. The base's files are plain
manifests, valid on their own; nothing in them is a template. The base deliberately names images **without tags**
(`busboard-api`): which version runs is an environment's decision, written once in its overlay.

The two Secrets (the feed's token, the database's password) are not in these files. They are made by hand or by a
secret manager (chapter 5), so the folder can go into git as it is.
:::

:::step{type=concept title="Why the hash matters"}
Chapter 5 found a trap: change a ConfigMap, and nothing happens until someone remembers `kubectl rollout restart`. A
**generated** ConfigMap removes the trap. Its name ends with a hash of its contents:

```yaml
configMapGenerator:
  - name: busboard-config
    literals:
      - BOARD_CITY=Varunpur
      - BOARD_REFRESH_S=5
      - LOG_FORMAT=json
```

becomes a ConfigMap named, for example, `busboard-config-fd86b5h85c`, and Kustomize rewrites every reference to
`busboard-config` (the API's `envFrom`) to that name. Change one value, and the hash, the name, the reference and
therefore the API's pod template all change: the Deployment rolls out new pods by itself. The old ConfigMap stays
behind, unused, which also makes a rollback instant.
:::

:::step{type=predict title="Guess first" file="21-kustomize/base/kustomization.yaml" line="15-16"}
:::question
The base generates `busboard-config`, and the API's manifest says `configMapRef: {name: busboard-config}`. What name
does the API's container use after `kubectl kustomize`?
:::
- [ ] `busboard-config`, as written
- [x] `busboard-config-<hash>`: Kustomize renames generated ConfigMaps and rewrites the references to them
- [ ] Both: Kustomize makes two ConfigMaps
:::explain
Name references are tracked: envFrom, volumes and env sources pointing at a generated ConfigMap or Secret get the
hashed name.
:::
:::

:::step{type=task task=overlays_build title="Your turn: one base, two overlays" file="21-kustomize/overlays/prod/kustomization.yaml" line="6"}
1. In `21-kustomize/base/kustomization.yaml`, replace the TODO with a `configMapGenerator` making two ConfigMaps:
   `busboard-config` from the three literals above (with `BOARD_REFRESH_S=5`), and `web-config` from the file
   `default.conf` (`files: [default.conf]`).
2. In `21-kustomize/overlays/prod/kustomization.yaml`, replace the TODO with:

```yaml
images:
  - name: busboard-api
    newTag: 1.3.0
  - name: busboard-feed
    newTag: "2.2"
  - name: busboard-web
    newTag: 1.1.0
replicas:
  - name: api
    count: 2
```

   (`"2.2"` in quotes: unquoted, YAML reads the number 2.2.) `overlays/staging` is written for you: namespace
   `busboard-staging`, one API copy, and a `behavior: merge` generator that changes only the city name.
3. Render production and look at what changed:

```bash run
cd /workspace/21-kustomize && kubectl kustomize overlays/prod | grep -E "^kind:|^  name:|image:|busboard-config|web-config"
```

```text
kind: ConfigMap
  name: busboard-config-g97g2bb497
kind: ConfigMap
  name: web-config-g92269tdc7
kind: Service
  name: api
...
kind: Deployment
  name: api
            name: busboard-config-g97g2bb497
        image: busboard-api:1.3.0
...
kind: Deployment
  name: web
      - image: busboard-web:1.1.0
          name: web-config-g92269tdc7
kind: StatefulSet
  name: db
        image: postgres:19-alpine
```

(Shortened, and your hashes will differ: this page's rendering had the final refresh time.) The generated names, the
rewritten references, the pinned tags. Staging is only **built**, never applied: this machine has room for one Busboard.
Check renders it too (`kubectl kustomize overlays/staging`) and expects everything in `busboard-staging`.

Press **Check**.
:::

:::step{type=task task=apply_prod title="Your turn: a setting that rolls out by itself" file="21-kustomize/base/kustomization.yaml" line="15-16"}
1. Apply production over the running Busboard. Kustomize's objects have the same names as the ones you made by hand,
   so they are updated in place:

```bash run
cd /workspace/21-kustomize && kubectl apply -k overlays/prod | grep -v unchanged && kubectl rollout status deployment/api -n busboard --timeout=180s >/dev/null && kubectl get configmap -n busboard | grep -E "NAME|config"
```

```text
configmap/busboard-config-fd86b5h85c created
configmap/web-config-g92269tdc7 created
service/api configured
...
deployment.apps/api configured
statefulset.apps/db configured
NAME                         DATA   AGE
busboard-config              3      109m
busboard-config-fd86b5h85c   3      15s
web-config                   1      92m
web-config-g92269tdc7        1      15s
```

   (`configured` on the database is the new `managed-by` label only; `db-0` is not restarted.)
2. The transport office wants the board to refresh every 3 seconds. Change `BOARD_REFRESH_S=5` to `3` in the base's
   generator. See what would change, then apply:

```bash run
cd /workspace/21-kustomize && kubectl diff -k overlays/prod | grep -E "^[-+] " | grep -vE "generation|resourceVersion|uid|creationTimestamp" | head -4; kubectl apply -k overlays/prod | grep -v unchanged; kubectl rollout status deployment/api -n busboard --timeout=180s | tail -1; sleep 6; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/config; echo
```

```text
-            name: busboard-config-fd86b5h85c
+            name: busboard-config-g97g2bb497
+  BOARD_CITY: Varunpur
+  BOARD_REFRESH_S: "3"
configmap/busboard-config-g97g2bb497 created
deployment.apps/api configured
statefulset.apps/db configured
deployment "api" successfully rolled out
{"city":"Varunpur","refresh_s":3}
```

The diff says it all: a new ConfigMap, and the API's reference moving to it. Nobody restarted anything.

Why the `sleep 6`? When this page was written, the same request right after the rollout was answered by an old pod still
in its 5-second `preStop` pause (chapter 12), and said 5. A pod being stopped keeps serving for those seconds, on
purpose.

Press **Check**.
:::

:::step{type=history title="Template-free"}
Kustomize was started at Google in 2018 by Jeff Regan and Phil Wittrock, as an answer to a growing pile of templating
tools: instead of writing YAML with placeholders, keep real, valid YAML and describe changes to it. It was merged into
kubectl in **1.14** (March 2019) as `kubectl apply -k`, which is why every cluster has it with no installation. Its own
release line has moved faster than kubectl's copy: this machine's kubectl carries Kustomize 5.8.1.

The opposite philosophy, templates with values, is Helm's, and the next chapter's. Many teams use both: Helm to
install other people's software, Kustomize for their own manifests, and tools such as Argo CD and Flux (GitOps) apply a
folder of either from git whenever it changes, so that the cluster always equals the repository.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You change a value in a `configMapGenerator` and apply the overlay. Why do the API's pods restart, when chapter 5's
ConfigMap change did nothing?
:::
- [ ] Kustomize runs kubectl rollout restart after applying
- [x] The generated ConfigMap gets a new hashed name, the Deployment's reference changes to it, so its pod template changes and it rolls out
- [ ] Generated ConfigMaps are mounted with a watcher
:::explain
The content is in the name, and the name is in the pod template. A changed template is a new version of the
Deployment.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the base name its images without a tag, and the overlays pin them?
:::
- [ ] Kustomize does not allow tags in a base
- [x] Which version runs is an environment's decision: each overlay states its own versions in one place, and the base stays the same for all
- [ ] So the images are always the newest
:::explain
Staging can run 1.4.0 while production stays on 1.3.0, with one line changed in one overlay and nothing copied.
:::
:::

:::step{type=recap}
You can now:

- organise manifests as a base and overlays, and render them with `kubectl kustomize`;
- set namespaces, labels, image tags and replica counts per environment, without templates;
- generate ConfigMaps (and Secrets) with hashed names, so a changed setting rolls out by itself;
- preview a change with `kubectl diff -k` and apply it with `kubectl apply -k`;
- keep secrets out of the folder that goes into git.

Next, chapter 22: Helm. Busboard becomes a chart, a package with values, a schema, tests and a history you can roll
back in one command.
:::

:::step{type=story title="Twenty folders and a second city"}
Busboard's manifests are now spread over twenty chapter folders: the API's current version in chapter 20, the feed's in
chapter 17, the database's in chapter 19. Nobody could deploy Busboard again from scratch without this course open
beside them. And the transport office wants a **staging** copy for testing new routes: the same application, with a
different namespace, one API copy and a different city name on its board.

Copying the files and editing them by hand is how most teams start, and it fails the same way every time: a fix made
in production's copy never reaches staging's, and after a few months nobody knows which differences are on purpose.
**Kustomize**, built into `kubectl`, keeps one **base** and describes each environment as a small set of differences,
an **overlay**, with no templates at all.

:::tip
**This chapter starts** with the board as chapter 20 left it, Prometheus included. Did you skip chapters, or is this a new machine?
Then the page adds what is missing, in one to four minutes. Is a task of chapter 20 still open? Then put the cluster to this start
yourself: `bash /lab/setup/busboard.sh 21`. Your files in `/workspace` stay.
:::

:::mission
Gather Busboard into one base, describe production and staging as overlays, pin every image's version in one place,
and change a setting that rolls the API out by itself.
:::
:::

:::step{type=concept title="A base and its overlays"}
A tailor does not cut a new shirt for every customer from scratch; he takes a good pattern and alters it: longer sleeves here, a
narrower collar there. A base and its overlays are a pattern and its alterations.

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

Each of these folders has a `kustomization.yaml`. It says from which files to start and what to change in them. The library keeps
its search service the same way. Its base is the pattern:

```yaml
# base/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:                      # start from these files
  - search.yaml
  - search-service.yaml
configMapGenerator:             # and make two ConfigMaps
  - name: search-settings
    literals:                   # from settings written here
      - LANGUAGE=en
      - RESULTS_PER_PAGE=20
  - name: stop-words
    files:                      # from a file that lies beside this one
      - words.txt
```

An overlay starts from the base, and says what is different in its environment:

```yaml
# overlays/main-building/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base                  # everything from there
images:                         # and which version of each image runs here
  - name: library-search
    newTag: "4.1"
replicas:
  - name: search
    count: 3
```

| Field | Does |
|---|---|
| `resources` | the files, or another folder with a `kustomization.yaml`, to start from |
| `namespace` | puts every object into this namespace |
| `labels` | adds labels to every object |
| `images` | changes the name or the tag of an image wherever it appears: `library-search` becomes `library-search:4.1` |
| `replicas` | sets the number of copies of the workloads named here |
| `configMapGenerator`, `secretGenerator` | make ConfigMaps or Secrets from settings or files, with a **hash** of their contents in the name |
| `patches` | any other change, written as a piece of the object |

(`"4.1"` has quotes. Without them YAML reads the number 4.1, and a tag has to be a text. `4.1.0` needs none: that is no number.)

`kubectl kustomize <folder>` prints the result, and `kubectl apply -k <folder>` applies it. The files of a base are plain
manifests, valid on their own; nothing in them is a template. Busboard's base names its own images **without tags** on purpose
(`busboard-api`), and it says one copy for each workload. Which version runs, and how many copies of it, are decisions of each
environment, written once in its overlay.

The two Secrets (the feed's token, the database's password) are not in these files. They are made by hand or by a secret manager
(chapter 5), so the folder can go into git as it is.
:::

:::step{type=concept title="Why the hash matters"}
Chapter 5 found a trap: change a ConfigMap, and nothing happens until someone remembers `kubectl rollout restart`. A **generated**
ConfigMap removes the trap. Its real name ends with a hash, a short text computed from its contents: `search-settings` becomes, for
example, `search-settings-db8585f8bg`. Kustomize also rewrites every place that names it, like the `envFrom` of a container.

:::trace{title="The library changes RESULTS_PER_PAGE from 20 to 50"}
| moment | what happens | the name of the ConfigMap |
|---|---|---|
| 1 | the search pods run with 20 results per page | `search-settings-db8585f8bg` |
| 2 | somebody changes one line in the base, and runs `kubectl apply -k` | |
| 3 | other contents give another hash, so Kustomize makes a second ConfigMap | `search-settings-6dbd2fgd42` |
| 4 | the Deployment's pod template names the new one now | `search-settings-6dbd2fgd42` |
| 5 | a changed template is a new version: the Deployment rolls out new pods | `search-settings-6dbd2fgd42` |
| 6 | the first ConfigMap stays behind, unused | both exist |
:::

Moment 6 looks like litter, and it is useful: `kubectl rollout undo` goes back to the old template, and finds the old settings under
their old name.
:::

:::step{type=predict title="Guess first" file="21-kustomize/base/api.yaml" line="51-53"}
:::question
The base generates `busboard-config`, and the API's manifest says `configMapRef: {name: busboard-config}`. What stands in the API's
manifest after `kubectl kustomize`?
:::
- [ ] `busboard-config`, because your files are never changed
- [ ] Both names, so that old pods still find their settings
- [x] `busboard-config-<hash>`: references are rewritten, too
:::explain
Your file stays as it is. In the **result**, everything that points to a generated ConfigMap or Secret (`envFrom`, volumes, single
variables) gets the name with the hash.
:::
:::

:::step{type=task task=overlays_build title="Your turn: one base, two overlays" file="21-kustomize/overlays/prod/kustomization.yaml" line="1-6"}
1. In `21-kustomize/base/kustomization.yaml`, let Kustomize make Busboard's two ConfigMaps:
   - `busboard-config`, with three settings: `BOARD_CITY` is Varunpur, `BOARD_REFRESH_S` is 5, and `LOG_FORMAT` is json;
   - `web-config`, from the file `default.conf`.
2. In `21-kustomize/overlays/prod/kustomization.yaml`, say what production runs: `busboard-api` 1.3.0, `busboard-feed` 2.2 and
   `busboard-web` 1.1.0, with two copies of `api`.
3. Render production, and look at names and images:

```bash run
cd /workspace/21-kustomize && kubectl kustomize overlays/prod | grep -E "^kind:|^  name:|image:|busboard-config|web-config"
```

```text
kind: ConfigMap
  name: busboard-config-fd86b5h85c
kind: ConfigMap
  name: web-config-g92269tdc7
kind: Service
  name: api
kind: Service
  name: cache
kind: Service
  name: db
kind: Service
  name: web
kind: Service
  name: web-preview
kind: Deployment
  name: api
            name: busboard-config-fd86b5h85c
        image: busboard-api:1.3.0
kind: Deployment
  name: cache
        image: redis:8.12-alpine
kind: Deployment
  name: feed
        image: busboard-feed:2.2
kind: Deployment
  name: web
      - image: busboard-web:1.1.0
          name: web-config-g92269tdc7
kind: StatefulSet
  name: db
        image: postgres:19-alpine
```

The two generated names with their hashes, the places that use them, and a tag on every image. (Your hashes are the same as these if
your settings are the same: they depend on nothing else.)

4. `overlays/staging` is written for you: another namespace, one API copy, and a generator with `behavior: merge`, which takes the
   base's settings and changes only the city. Staging is only rendered here, never applied, because this machine has room for one
   Busboard:

```bash run
cd /workspace/21-kustomize && kubectl kustomize overlays/staging | grep -E "BOARD_CITY|LOG_FORMAT|namespace:" | sort | uniq -c
```

```text
      1   BOARD_CITY: Varunpur (staging)
      1   LOG_FORMAT: json
     12   namespace: busboard-staging
```

The usual slips:

- **`does not exist; cannot merge or replace`** for staging: it wants to merge into `busboard-config`, and the base does not
  generate one yet.
- **`cannot unmarshal number into Go struct field`** with `newTag`: a tag that looks like a number needs quotes.
- **`cannot unmarshal object into Go struct field`** with `literals`: that is a list of texts. Every setting has a dash in front and an
  equals sign inside, `- LANGUAGE=en`, and no colon.
- **An image without a tag** in the result: the `name` under `images` must be the image's name, `busboard-web`, and not the name of
  the Deployment.

Press **Check**.
:::

:::step{type=task task=apply_prod title="Your turn: a setting that rolls out by itself" file="21-kustomize/base/kustomization.yaml" line="15-16"}
1. Apply production over the running Busboard. Kustomize's objects have the same names as the ones that you made by hand, so they
   are updated in place:

```bash run
cd /workspace/21-kustomize && kubectl apply -k overlays/prod | grep -v unchanged; kubectl rollout status deployment/api -n busboard --timeout=180s | tail -1; kubectl get configmap -n busboard | grep -E "NAME|config"
```

```text
configmap/busboard-config-fd86b5h85c created
configmap/web-config-g92269tdc7 created
service/api configured
service/cache configured
service/db configured
service/web configured
service/web-preview configured
deployment.apps/api configured
deployment.apps/cache configured
deployment.apps/feed configured
deployment.apps/web configured
statefulset.apps/db configured
deployment "api" successfully rolled out
NAME                         DATA   AGE
busboard-config              3      2m17s
busboard-config-fd86b5h85c   3      29s
web-config                   1      2m16s
web-config-g92269tdc7        1      29s
```

Every object says `configured`, because the base puts one more label on each: `managed-by: kustomize`. It stands on the objects, and not in
their pod templates, so the feed, Redis and Postgres simply went on running. Only the API and the web front got new pods, because their
templates name the generated ConfigMaps now. `busboard-config` and `web-config`, which you made by hand in chapters 5 and 8, are still there.
Nobody uses them any more: `apply` adds and changes, and deletes nothing.

2. The transport office wants the board to ask for new arrivals every 3 seconds. Change that one setting in the base.
3. See what would change, then apply:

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

The diff says it all: a new ConfigMap, and the API's reference moves to it. Nobody restarted anything.

(`statefulset.apps/db configured` is a false alarm, and it comes with every apply. The API server has filled a few defaults into the list of claim
templates, so kubectl finds a difference to your file and sends the list again. Nothing changes, and `db-0` goes on running.)

Why the `sleep 6`? An old pod still serves during its 5-second pause (chapter 12). Without the wait, the last line could come from
one of them, with the old value.

**One word about `replicas`.** The overlay says two copies, and the autoscaler of chapter 13 may have gone to four at that moment. Then
an apply sets two, and the autoscaler corrects it a few seconds later. With an autoscaler in place, a team leaves the number out of
its overlays. Here it shows you the field, and two is the autoscaler's minimum.

The usual slips:

- **The board still says 5**: did you change the base, or only look at it? `kubectl kustomize overlays/prod | grep REFRESH` shows what
  would be applied.
- **`the object has been modified`** or a stuck rollout: `kubectl get pods -n busboard`, then `kubectl describe` the pod that is not
  ready.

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
You change a value in a `configMapGenerator` and apply the overlay. Why do the API's pods restart, when chapter 5's change of a
ConfigMap did nothing?
:::
- [x] The ConfigMap gets another name, and that changes the pod template
- [ ] Kustomize runs `kubectl rollout restart` when a setting has changed
- [ ] Pods watch a ConfigMap that was generated, and restart themselves
:::explain
The hash of the contents is in the name, and the name is in the pod template. A changed template is a new version of the
Deployment, so it rolls out.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the base name its own images without a tag, and each overlay with one?
:::
- [ ] Kustomize refuses a tag in a base, because a base has no version
- [x] Which version runs is a decision of each environment, not of the base
- [ ] Without a tag, the base always starts from the newest image
:::explain
Staging can run 1.4.0 while production stays on 1.3.0: one line in one overlay is different, and nothing was copied.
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

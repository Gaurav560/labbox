:::step{type=story title="A package, a version, a history"}
Kustomize keeps Busboard's manifests tidy. It does not answer three questions the transport office asks next: **which
version of Busboard is running** (not of each image: of the whole application), **what changed between the last two
deployments**, and **can we go back to yesterday's, all of it, in one command**? And another city's transport office
has asked whether they could run Busboard too, with their own city name and their own number of copies.

That is what **Helm** is for. It packages an application as a **chart** (templates plus default values), installs it
as a named **release** with a numbered history, and upgrades, rolls back and tests it as one unit. It is also how most
third-party software is installed on Kubernetes: this cluster's Traefik came from a chart (chapter 15).

:::mission
Turn Busboard into a chart with its own labels and a schema that refuses bad values, let Helm take over the running
application, then upgrade it, roll it back, and test it with Helm's own test pod.
:::
:::

:::step{type=concept title="Charts, values, releases"}
Helm takes its words from the sea: a helm steers a ship, and a **chart** is the map a navigator plans with. A Helm chart is a plan for an application, and values are the course you set on it.

:::photo{src="/lesson-images/kubernetes/nautical-chart.webp" alt="A detailed nautical chart of Puget Sound with coastlines, depth soundings, channels and compass roses" credit="National Oceanic and Atmospheric Administration" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3APuget_Sound_Nautical_Chart_NOAA_%28April_2017%29.jpg"}
A NOAA nautical chart of Puget Sound: the map a navigator works from.
:::

`22-helm/charts/busboard/` is a chart:

| File | Holds |
|---|---|
| `Chart.yaml` | the chart's name, its **version** (`0.9.0`: the packaging) and its **appVersion** (`1.3.0`: the API it ships) |
| `values.yaml` | the defaults anyone may override: the city, the refresh time, image tags, the API's replicas and resources |
| `values.schema.json` | a JSON Schema the values must satisfy, checked before anything is rendered |
| `templates/*.yaml` | Busboard's manifests with `{{ ... }}` placeholders, written in Go's template language |
| `templates/_helpers.tpl` | reusable snippets, such as the labels every object carries |
| `templates/tests/` | pods that `helm test` runs to prove a release works |

A template line like `image: busboard-api:{{ .Values.api.image.tag }}` reads a value; `{{ .Release.Name }}` and
`{{ .Chart.Version }}` read facts about the install; `{{- include "busboard.labels" . | nindent 4 }}` pastes a helper,
indented by four spaces. `helm template` renders without a cluster; `helm install` (or `upgrade --install`) renders and
applies, and records a **release**: its values, its rendered manifest and a revision number, stored as a Secret in the
release's namespace.

The templates here were made from chapter 21's base, so the chart runs exactly the Busboard you have. One idea is new:
Helm keeps fixed ConfigMap names, so a changed value would not restart the pods (chapter 5's trap again). The chart puts
a **checksum of its config** in the pod template:

```yaml
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/config.yaml") . | sha256sum }}
```

Change a value, the rendered config changes, its checksum changes, the pod template changes, and the API rolls out:
Kustomize's hash, the Helm way.
:::

:::step{type=task task=chart_quality title="Your turn: a chart that lints, labels and refuses" file="22-helm/charts/busboard/templates/_helpers.tpl" line="1-6"}
1. In `22-helm/charts/busboard/templates/_helpers.tpl`, replace the TODO inside the `define` with four labels:

```yaml
app.kubernetes.io/part-of: busboard
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/instance: {{ .Release.Name }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
```

2. In `values.schema.json`, replace the `$comment` for `replicas` with `"type": "integer", "minimum": 1, "maximum": 4`
   (four is the HPA's ceiling from chapter 13).
3. Lint, render, and try a bad value:

```bash run
cd /workspace/22-helm && helm lint charts/busboard && helm template busboard charts/busboard -n busboard | grep -E "^kind:" | sort | uniq -c && helm template busboard charts/busboard -n busboard --set api.replicas=two 2>&1 | tail -2
```

```text
==> Linting charts/busboard
[INFO] Chart.yaml: icon is recommended

1 chart(s) linted, 0 chart(s) failed
      2 kind: ConfigMap
      4 kind: Deployment
      1 kind: Pod
      5 kind: Service
      1 kind: StatefulSet
busboard:
- at '/api/replicas': got string, want integer
```

Four Deployments, the database's StatefulSet, five Services, two ConfigMaps, and the test pod. `replicas: two` never
reaches the cluster: the schema stops it, with the path of the bad value. Without a schema, Helm would render
`replicas: two`, and the API server would refuse it later with a less helpful message, or worse, a typo in a value name
would be silently ignored.

Press **Check**.
:::

:::step{type=try title="Taking over a running application"}
Busboard's objects already exist, made by `kubectl apply` (most recently with Kustomize). Ask Helm to install the chart
over them:

```bash run
cd /workspace/22-helm && helm install busboard charts/busboard -n busboard 2>&1 | tail -1 | cut -c1-260
```

```text
Error: INSTALLATION FAILED: unable to continue with install: ConfigMap "busboard-config" in namespace "busboard" exists and cannot be imported into the current release: invalid ownership metadata; label validation error: missing key "app.kubernetes.io/managed-by": must be set to "Helm"; ...
```

Helm refuses to touch objects it did not create: a safety net against two releases fighting over one object.
`--take-ownership` says "these are mine now". Helm 4 then applies with **server-side apply** (chapter 1's
`managedFields` again), and the API server reports every field another tool set:

```text
Error: INSTALLATION FAILED: conflict occurred while applying object busboard/busboard-config /v1, Kind=ConfigMap: Apply failed with 1 conflict: conflict with "kubectl-client-side-apply" using v1: .data.BOARD_REFRESH_S && ...
```

Fields set by `kubectl-client-side-apply` and `kubectl-create` (your chapters' commands) now belong to them.
`--force-conflicts` transfers those fields to Helm: the right choice exactly once, when ownership changes on purpose.
One more trap: the failed install leaves a release in status `failed`. Do **not** `helm uninstall` it to start over:
uninstalling deletes every object in its manifest, which here is all of Busboard. `helm upgrade --install` takes it
from where it is.
:::

:::step{type=task task=release_lifecycle title="Your turn: install, upgrade, roll back, test" file="22-helm/charts/busboard/values.yaml" line="1-5"}
1. Install (or take over a failed attempt) with both flags, and wait for everything to be ready:

```bash run
cd /workspace/22-helm && helm upgrade --install busboard charts/busboard -n busboard --take-ownership --force-conflicts --wait --timeout 5m | grep -E "STATUS|REVISION" && helm test busboard -n busboard | grep -E "Phase" && kubectl logs busboard-test-board -n busboard
```

```text
STATUS: deployed
REVISION: 2
Phase:          Succeeded
board ok
```

(Revision 2 on this page because its first attempt was the failed one above; yours may be 1.) The test pod asked the
API for arrivals, wearing the web front's label so that chapter 18's policies let it through, and found routes.

2. Upgrade with a changed value, then roll back to the revision before it:

```bash run
helm upgrade busboard charts/busboard -n busboard --set board.refreshSeconds=10 --wait --timeout 5m | grep REVISION; kubectl rollout status deployment/api -n busboard >/dev/null; sleep 6; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/config; echo
helm rollback busboard 2 -n busboard --wait --timeout 5m; kubectl rollout status deployment/api -n busboard >/dev/null; sleep 6; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/config; echo
helm history busboard -n busboard -o json | jq -r '.[] | "\(.revision) \(.status) \(.description[0:40])"'
```

```text
REVISION: 3
{"city":"Varunpur","refresh_s":10}
Rollback was a success! Happy Helming!
{"city":"Varunpur","refresh_s":3}
1 superseded Release "busboard" failed: conflict occu
2 superseded Upgrade complete
3 superseded Upgrade complete
4 deployed Rollback to 2
```

(Use your own revision numbers: roll back to the one before the upgrade.) The upgrade changed one value, the checksum
rolled the API, and the board refreshed every 10 seconds. The rollback restored **every object of the release** as it
was at that revision, in one command, and is itself a new revision, so the history never lies. Compare chapter 12's
`kubectl rollout undo`, which knew about one Deployment only.

Press **Check**. It also runs `helm test` itself.
:::

:::step{type=concept title="Charts you did not write"}
Most of what runs on clusters is installed from other people's charts: databases, ingress controllers, monitoring,
certificate managers. They are published in **chart repositories** (HTTP servers with an index) or, increasingly, in
**OCI registries**, the same registries that hold images (`helm install x oci://registry.example/charts/x`). Lab
machines cannot reach either, so this cluster's Traefik was installed from chart files that k3s carries:

```bash run
helm list -n kube-system | cut -c1-110
```

```text
NAME           	NAMESPACE  	REVISION	UPDATED                                	STATUS  	CHART                   
gateway-api-crd	kube-system	1       	2026-12-09 18:23:18.194166368 +0000 UTC	deployed	gateway-api-crd-1.7.1   
traefik        	kube-system	1       	2026-12-09 18:23:27.118260593 +0000 UTC	deployed	traefik-42.4.101+up42.4.
traefik-crd    	kube-system	1       	2026-12-09 18:23:19.439690605 +0000 UTC	deployed	traefik-crd-41.6.101+up4
```

The three releases (`gateway-api-crd`, `traefik-crd`, `traefik`) were made by chapter 15's setup with `helm
upgrade --install ... /opt/labbox/charts/<chart>.tgz --set image.tag=...`: a chart file, with values set on the
command line.

Before installing a stranger's chart, read what it will create (`helm template`), and pin its version
(`--version 42.4.1`): `helm upgrade` without a version takes the newest, with whatever changed in it.
:::

:::step{type=history title="From Tiller to Helm 4"}
Helm began in 2015 at Deis (later bought by Microsoft) as a package manager for Kubernetes, presented at the first
KubeCon. Helm 2 (2016) relied on **Tiller**, a server inside the cluster that installed charts with wide powers, and
became a well-known security worry. **Helm 3** (November 2019) removed Tiller entirely: Helm became a client that acts
with the user's own permissions, storing releases as Secrets. Helm graduated in the CNCF in 2020.

**Helm 4** (November 2025, the version on this machine) switched to server-side apply, as you met in its conflict
messages, waits for readiness using the same rules as kubectl (kstatus), and added WebAssembly plugins. Charts written
for Helm 3 (`apiVersion: v2`) still work.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A Helm install fails halfway and leaves a release in status `failed`. Why is `helm uninstall` a bad first step here?
:::
- [ ] Uninstall is slow
- [x] Uninstall deletes every object in the release's manifest, including objects that existed before and that the failed install was taking over
- [ ] A failed release cannot be uninstalled
:::explain
`helm upgrade --install` continues from a failed release. Uninstall is for removing an application, on purpose.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `helm rollback busboard 2` restore?
:::
- [ ] Only the API's Deployment, like kubectl rollout undo
- [x] Every object of the release, as rendered at revision 2, recorded as a new revision
- [ ] The values file on your disk
:::explain
A release stores its rendered manifest per revision. Rolling back reapplies all of it, and the history keeps both the
upgrade and the rollback.
:::
:::

:::step{type=recap}
You can now:

- explain a chart (Chart.yaml, values, schema, templates, helpers, tests) and a release with its history;
- write template helpers for labels, and a JSON Schema that rejects bad values before rendering;
- roll pods when config changes with a checksum annotation;
- take over objects made by kubectl (`--take-ownership`, `--force-conflicts`), and know why both are needed;
- upgrade with `--set`, roll back a whole application, and prove a release with `helm test`;
- install third-party charts carefully: read them first, pin their versions.

Next, chapter 23: extending Kubernetes itself. A new kind of object, `BusRoute`, and a small operator in Python that
keeps the board's routes in step with it.
:::

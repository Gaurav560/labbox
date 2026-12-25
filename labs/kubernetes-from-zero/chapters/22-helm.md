:::step{type=story title="A package, a version, a history"}
Kustomize keeps Busboard's manifests tidy. It does not answer three questions the transport office asks next: **which
version of Busboard is running** (not of each image: of the whole application), **what changed between the last two
deployments**, and **can we go back to yesterday's, all of it, in one command**? And another city's transport office
has asked whether they could run Busboard too, with their own city name and their own number of copies.

That is what **Helm** is for. It packages an application as a **chart** (templates plus default values), installs it
as a named **release** with a numbered history, and upgrades, rolls back and tests it as one unit. It is also how most
third-party software is installed on Kubernetes: this cluster's Traefik came from a chart (chapter 15).

:::tip
**This chapter starts** with the board as chapter 21 left it, applied with Kustomize. Did you skip chapters, or is this a new
machine? Then the page adds what is missing, in one to four minutes. Is a task of chapter 21 still open? Then put the cluster to
this start yourself: `bash /lab/setup/busboard.sh 22`. Your files in `/workspace` stay.
:::

:::mission
Turn Busboard into a chart with its own labels and a schema that refuses bad values, let Helm take over the running application,
then upgrade it, roll it back and test it. At the end, render the board of a second city from the same chart, and install a chart that
somebody else wrote.
:::
:::

:::step{type=concept title="Charts, values, releases"}
Helm takes its words from the sea: a helm steers a ship, and a **chart** is the map a navigator plans with. A Helm chart is a plan
for an application, and values are the course you set on it.

:::photo{src="/lesson-images/kubernetes/nautical-chart.webp" alt="A detailed nautical chart of Puget Sound with coastlines, depth soundings, channels and compass roses" credit="National Oceanic and Atmospheric Administration" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3APuget_Sound_Nautical_Chart_NOAA_%28April_2017%29.jpg"}
A NOAA nautical chart of Puget Sound: the map a navigator works from.
:::

`22-helm/charts/busboard/` is a chart:

| File | Holds |
|---|---|
| `Chart.yaml` | the chart's name, its **version** (`0.9.0`: the packaging) and its **appVersion** (`1.3.0`: the API that it ships) |
| `values.yaml` | the settings that anybody may override, with their defaults: the city, the refresh time, image tags, the API's copies |
| `values.schema.json` | the rules for these settings, checked before anything else happens |
| `templates/*.yaml` | Busboard's manifests, with gaps in them that Helm fills |
| `templates/_helpers.tpl` | pieces of text that several templates use, such as the labels of every object |
| `templates/tests/` | pods that `helm test` starts, to prove that an installed chart works |

Three commands belong together. `helm template` fills the gaps and prints the result, without any cluster. `helm install` does the
same and applies it. `helm upgrade` does it again, with new values or a new chart. What was installed under a name is a
**release**. Helm writes down each state of it, with its values and its finished manifests, as a numbered **revision**. It keeps
them in Secrets, in the namespace of the release.

The templates were made from chapter 21's base, so the chart runs exactly the Busboard that you have.
:::

:::step{type=try title="How a template is written" file="22-helm/practice/library/templates/settings.yaml" line="1-15"}
The gaps in a template are written in the template language of Go, and look strange at first. `22-helm/practice/library` is a very
small chart to try them with: it makes one ConfigMap with the library's settings. This is its template:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
  labels:
    {{- include "library.labels" . | nindent 4 }}
data:
  NAME: {{ .Values.name | quote }}
  LOAN_DAYS: {{ .Values.loanDays | quote }}
  {{- if .Values.fines.enabled }}
  FINE_PER_DAY: {{ .Values.fines.perDay | quote }}
  {{- end }}
  {{- range .Values.branches }}
  BRANCH_{{ . | upper }}: open
  {{- end }}
```

Fill it, for a release named `city`:

```bash run
cd /workspace/22-helm && helm template city practice/library
```

```text
---
# Source: library/templates/settings.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: city-settings
  labels:
    app: library
    release: city
data:
  NAME: "City Library"
  LOAN_DAYS: "21"
  FINE_PER_DAY: "2"
  BRANCH_MAIN: open
  BRANCH_EAST: open
  BRANCH_RIVER: open
```

Compare the two, line by line:

| In the template | What Helm does with it |
|---|---|
| `{{ ... }}` | works out what stands inside, and writes the result. Everything outside is copied as it is |
| `.Values.loanDays` | takes a setting from `values.yaml`, or from whoever installs the chart |
| `.Release.Name` | a fact about this install. Others are `.Release.Namespace` and `.Release.Service`, the tool that installs: always `Helm` |
| `.Chart.Name`, `.Chart.Version` | facts from `Chart.yaml` |
| `\| quote`, `\| upper` | passes the value on to a function: put quotes around it, make it upper case. A ConfigMap wants texts, so `21` needs its quotes |
| `{{- if ... }}` to `{{- end }}` | writes the lines between them only if the value is true |
| `{{- range ... }}` to `{{- end }}` | writes them once for every entry of a list. In there, the lone dot `.` is the entry |
| `{{- define "library.labels" -}}` | in `_helpers.tpl`: gives a piece of text a name, and writes nothing yet |
| `{{- include "library.labels" . \| nindent 4 }}` | writes that piece here, on a new line and 4 spaces to the right. The dot hands it everything: values, release and chart |
| the dash in `{{-` | removes the line break and the spaces before it. Without it, `if` and `range` would leave empty lines |

Now fill it with other settings:

```bash run
cd /workspace/22-helm && helm template city practice/library --set fines.enabled=false --set name="River Library" --set 'branches={river,hill}' | grep -A9 "^data"
```

```text
data:
  NAME: "River Library"
  LOAN_DAYS: "21"
  BRANCH_RIVER: open
  BRANCH_HILL: open
```

No fine, another name, other branches: the same template. Two more things in Busboard's own templates are worth a look:

- `api.yaml` writes the line `replicas` only `if not .Values.api.autoscaling`. With an autoscaler, the number of copies is not the
  chart's business (chapter 13), and an upgrade in a busy hour must not fight over it.
- Helm gives a ConfigMap a fixed name, so a changed setting alone would not restart any pod: chapter 5's trap again. The pod
  template of the API therefore carries a **checksum** of the finished config: `checksum/config: {{ include (print
  $.Template.BasePath "/config.yaml") . | sha256sum }}`. Here `include` takes a whole template by its path: `print` joins the folder of
  the templates (`$.Template.BasePath`) and the name of the file. `sha256sum` makes the checksum of the result. Another setting gives
  another checksum, so the pod template changes, and the API rolls out. It is Kustomize's hash, the Helm way.
:::

:::step{type=task task=chart_quality title="Your turn: a chart that lints, labels and refuses" file="22-helm/charts/busboard/templates/_helpers.tpl" line="1-6"}
1. Every object of the chart includes the piece `busboard.labels`, and in `22-helm/charts/busboard/templates/_helpers.tpl` it is still
   empty. Let it write four labels:

   | Label | Its value |
   |---|---|
   | `app.kubernetes.io/part-of` | always `busboard` |
   | `app.kubernetes.io/managed-by` | the tool that installs the chart |
   | `app.kubernetes.io/instance` | the name of the release |
   | `helm.sh/chart` | the chart's name and its version, with a dash between them: today `busboard-0.9.0` |

   Only the first one is a fixed text. The others must come from Helm, so that they are right for every release and every version.
2. In `values.schema.json`, `replicas` has no rule yet. Say that it is a whole number from 1 to 4 (four is the autoscaler's ceiling).
   `refreshSeconds`, further up in the same file, has a rule of this kind.
3. Check the chart, count what it makes, and try three values that are wrong, each in its own way:

```bash run
cd /workspace/22-helm && helm lint charts/busboard && helm template busboard charts/busboard -n busboard | grep -E "^kind:" | sort | uniq -c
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
```

```bash run
cd /workspace/22-helm && for v in api.replicas=two api.replicas=9 api.replcas=3; do echo "== $v"; helm template busboard charts/busboard -n busboard --set $v 2>&1 | grep "^- at" || echo "accepted"; done
```

```text
== api.replicas=two
- at '/api/replicas': got string, want integer
== api.replicas=9
- at '/api/replicas': maximum: got 9, want 4
== api.replcas=3
- at '/api': additional properties 'replcas' not allowed
```

Read each line from the left. `/api/replicas` is the place in the values: `api.replicas`, written as a path. Then comes what is wrong.
`two` is a text (a *string*), and `9` is above your maximum. If one of them says `accepted` on your machine, your rule is not there yet.

The third is a slip of the keyboard: `replcas`. It is not your rule that caught it. The schema also says `"additionalProperties": false`
for every group of settings: a name that it does not list is an error. The library's small chart has no schema, and there a misspelt name
is simply ignored. `helm template city practice/library --set loanDay=28` writes `LOAN_DAYS: "21"`, and no word about `loanDay`. An upgrade
would even say that it worked, and nothing would have changed.

The usual slips:

- **`mapping values are not allowed in this context`** from `helm lint`: the finished text is not valid YAML. Look at your helper. Its lines
  start at the left edge (the templates do the indenting), and there is a colon and a space before each value.
- **`nil pointer evaluating interface {}.Name`**: a name that Helm does not know. The line before it shows the place, such as
  `at <.Relase.Name>`.
- **No error, but a label comes out empty**: big and small letters count. `.Release.name` is not `.Release.Name`, and Helm writes nothing for
  it.
- **`invalid character '"' after object key:value pair`**: the schema is no valid JSON any more. JSON wants double quotes around every name
  and text, and a comma between two rules.

Press **Check**. It renders your chart under another name and with another version, and looks at the labels again.
:::

:::step{type=try title="A release and its history"}
Before Helm touches Busboard, see the life of a release with the small chart. Install it in `default`, with one setting of your own:

```bash run
cd /workspace/22-helm && helm install city practice/library -n default --set loanDays=28 | grep -E "NAME|STATUS|REVISION"; helm list -n default; kubectl get configmap city-settings -n default -o jsonpath='{.data.NAME}, {.data.LOAN_DAYS}{" days\n"}'
```

```text
NAME: city
NAMESPACE: default
STATUS: deployed
REVISION: 1
NAME	NAMESPACE	REVISION	UPDATED                                	STATUS  	CHART        	APP VERSION
city	default  	1       	2026-12-24 01:18:34.212137915 +0000 UTC	deployed	library-0.3.0	4.1.0
City Library, 28 days
```

Now upgrade it, and change **another** setting:

```bash run
cd /workspace/22-helm && helm upgrade city practice/library -n default --set name="River Library" | grep REVISION; echo "== your own values now:"; helm get values city -n default; kubectl get configmap city-settings -n default -o jsonpath='{.data.NAME}, {.data.LOAN_DAYS}{" days\n"}'
```

```text
REVISION: 2
== your own values now:
USER-SUPPLIED VALUES:
name: River Library
River Library, 21 days
```

The name is new, and the 28 days are gone: `21` is the chart's own default. `helm get values` shows why. It prints what somebody has set,
and only the name is left. **An upgrade with new settings starts from the chart's defaults again.** It does not remember what you set last
time. So give each upgrade all your settings, best in a file: the step *Another city* shows one. (An upgrade without any setting of its own
does keep the earlier ones. And `--reset-then-reuse-values` tells Helm to take them along, and to put your new ones on top.)

Go back to the revision before. `helm rollback` without a number means just that; with a number it goes to that revision:

```bash run
helm rollback city -n default; kubectl get configmap city-settings -n default -o jsonpath='{.data.NAME}, {.data.LOAN_DAYS}{" days\n"}'; helm history city -n default -o json | jq -r '.[] | "\(.revision) \(.status) \(.description)"'; helm uninstall city -n default
```

```text
Rollback was a success! Happy Helming!
City Library, 28 days
1 superseded Install complete
2 superseded Upgrade complete
3 deployed Rollback to 1
release "city" uninstalled
```

City Library and 28 days: the rollback brought back revision 1 with all its settings. The history does not hide it. A rollback is a new
revision, number 3 here, with the content of an old one, and nothing is erased. `helm uninstall` then removes the objects of the release,
together with its history.
:::

:::step{type=try title="Taking over a running application"}
Busboard's objects exist already, made by `kubectl apply` (most recently with Kustomize). Ask Helm to install the chart over them:

```bash run
cd /workspace/22-helm && helm install busboard charts/busboard -n busboard 2>&1 | tail -1 | cut -c1-420
```

```text
Error: INSTALLATION FAILED: unable to continue with install: ConfigMap "busboard-config" in namespace "busboard" exists and cannot be imported into the current release: invalid ownership metadata; label validation error: missing key "app.kubernetes.io/managed-by": must be set to "Helm"; annotation validation error: missing key "meta.helm.sh/release-name": must be set to "busboard"; annotation validation error: missin
```

Helm marks its objects with a label and two annotations, and these have none. So it refuses to touch them: a safety net against two
releases that fight over one object. `--take-ownership` says "these are mine now". Try that, and look at the beginning of the answer:

```bash run
cd /workspace/22-helm && helm install busboard charts/busboard -n busboard --take-ownership 2>&1 | head -1 | cut -c1-390; helm list -n busboard
```

```text
Error: INSTALLATION FAILED: conflict occurred while applying object busboard/busboard-config /v1, Kind=ConfigMap: Apply failed with 1 conflict: conflict with "kubectl-client-side-apply" using v1: .data.BOARD_REFRESH_S && conflict occurred while applying object busboard/web-config /v1, Kind=ConfigMap: Apply failed with 1 conflict: conflict with "kubectl-client-side-apply" using v1: .data.
NAME    	NAMESPACE	REVISION	UPDATED                                	STATUS	CHART         	APP VERSION
busboard	busboard 	1       	2026-12-24 01:17:59.853444978 +0000 UTC	failed	busboard-0.9.0	1.3.0
```

Refused again, and this time it is about single **fields**. Helm 4 uses **server-side apply**: it hands each object to the API server, and
the API server merges it into what is there. For every field it knows which tool has set it. `kubectl-client-side-apply` is the name
under which your `kubectl apply` of the past chapters is noted down. Take the first conflict: in the old ConfigMap from chapter 5,
`BOARD_REFRESH_S` is `5`, and the chart says `3`. The API server does not decide who is right. It reports a **conflict**, and Helm stops. The
same goes for all the other objects, most often because of the label `managed-by`, which says `kustomize` there and `Helm` in the chart.

So a takeover needs two answers from you:

| Flag | What it says |
|---|---|
| `--take-ownership` | these **objects** belong to the release from now on, whoever made them |
| `--force-conflicts` | where the values of a **field** differ, the chart is right |

Nothing is broken: no object was changed, and the board ran on all the time. But a release named `busboard` exists now. It has one revision,
with the status `failed`. A second `helm install` would only answer `cannot reuse a name that is still in use`. The command for the next step is
`helm upgrade --install`: it installs when there is no release, and goes on from the last revision when there is one. That is why most
deploy scripts use it.
:::

:::step{type=task task=release_lifecycle title="Your turn: install, upgrade, roll back, test" file="22-helm/charts/busboard/values.yaml" line="1-5"}
1. Take Busboard over with both flags, wait until everything is ready, and let the release test itself:

```bash run
cd /workspace/22-helm && helm upgrade --install busboard charts/busboard -n busboard --take-ownership --force-conflicts --wait --timeout 4m | grep -E "STATUS|REVISION" && helm test busboard -n busboard | grep -E "Phase" && kubectl logs busboard-test-board -n busboard
```

```text
STATUS: deployed
REVISION: 2
Phase:          Succeeded
board ok
```

(The number of your revision depends on how many attempts came before.) `helm test` started the pod from `templates/tests/`. It asked the
API for arrivals, and found some.

2. Now **upgrade** the release `busboard` yourself: the board should ask for new arrivals only every 10 seconds. Look into
   `values.yaml` for the name of that setting. Add `--wait --timeout 4m`, so that Helm waits for the new pods. Then ask the board:

```bash run
sleep 6; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/config; echo; helm history busboard -n busboard -o json | jq -r '.[] | "\(.revision) \(.status) \(.description[0:40])"'
```

```text
{"city":"Varunpur","refresh_s":10}
1 superseded Release "busboard" failed: conflict occu
2 superseded Upgrade complete
3 deployed Upgrade complete
```

3. The transport office does not like it. **Roll back** to the revision that ran before your upgrade, again with
   `--wait --timeout 4m`, and ask once more:

```bash run
sleep 6; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/config; echo; helm history busboard -n busboard -o json | jq -r '.[] | "\(.revision) \(.status) \(.description[0:40])"'
```

```text
{"city":"Varunpur","refresh_s":3}
1 superseded Release "busboard" failed: conflict occu
2 superseded Upgrade complete
3 superseded Upgrade complete
4 deployed Rollback to 2
```

The rollback brought back **every object of the release** as it was at that revision, with one command. It is a new revision itself, so
the history never lies. Compare chapter 12's `kubectl rollout undo`, which knew about one Deployment only.

The usual slips:

- **`another operation (install/upgrade/rollback) is in progress`**: an earlier command was cut off in the middle, for example by a closed
  terminal. `helm history` shows a revision that is `pending`: roll back to the last good one. Is there no good one yet? Then remove Helm's
  note of the unfinished revision. It is a Secret, and carries the status as a label:
  `kubectl delete secret -n busboard -l owner=helm,name=busboard,status=pending-upgrade` (or `pending-install`, if the history says so).
  Then do step 1 again.
- **`UPGRADE FAILED: conflict occurred while applying object`**: an earlier `kubectl apply` or `kubectl patch` of yours has set the same
  field. As long as both said the same value, nobody complained, and now Helm wants another one. Give the upgrade `--force-conflicts`, as at
  the takeover.
- **The rollback says "success", and the board still says 10**: you went to the revision that was running already. Which revision came
  **before** the upgrade? The history tells you.
- **`Phase: Failed` from `helm test`**: its pod got no answer from the API. `kubectl logs busboard-test-board -n busboard` says what it saw,
  and `kubectl get pods -n busboard` shows how the API is.

Press **Check**. It also runs `helm test` itself.
:::

:::step{type=try title="Another city" file="22-helm/practice/pune.yaml" line="1-9"}
Now the other city. `22-helm/practice/pune.yaml` is a **values file**: only what is different in Pune. With `-f` it takes the place of
many `--set`, and it can live in git. This machine has room for one Busboard, so Pune's is only rendered, and compared with yours:

```bash run
cd /workspace/22-helm && helm template busboard charts/busboard -n busboard > /tmp/varunpur.yaml && helm template pune charts/busboard -n pune -f practice/pune.yaml > /tmp/pune.yaml; diff /tmp/varunpur.yaml /tmp/pune.yaml | grep -E "^[<>]" | grep -v -E "instance:|checksum/" 
```

```text
<   BOARD_CITY: "Varunpur"
<   BOARD_REFRESH_S: "3"
>   BOARD_CITY: "Pune"
>   BOARD_REFRESH_S: "5"
<       nodePort: 30080
>       nodePort: 31080
>   replicas: 3
```

The lines with `<` are Varunpur's, those with `>` are Pune's. City, refresh time and port come from the file. `replicas: 3` is new: for Pune
the autoscaler is switched off, so the `if` in the template lets this line through. No template was copied or changed. (Two things are left
out of the list: the label with the name of the release, which is in every object, and the checksum of the changed config.)

Would it run there? A chart brings much, and expects some things to be there already. Ask the finished manifests what they need:

```bash run
grep -hoE "(secretName|claimName|storageClassName|priorityClassName|imagePullPolicy): [A-Za-z-]+" /tmp/pune.yaml | sort | uniq -c
```

```text
      1 claimName: cache-data
      3 imagePullPolicy: Never
      1 priorityClassName: busboard-critical
      1 secretName: db-credentials
      1 secretName: feed-token
      1 storageClassName: busboard-retain
```

Each line is something that the chart asks for by its name, and does not bring along:

| The chart asks for | In Pune, somebody has to make this first |
|---|---|
| `cache-data` | the claim for the cache's data, from chapter 6 |
| `busboard-retain` | the storage class for the database's disk, also from chapter 6 |
| `busboard-critical` | the priority class of chapter 19 |
| `db-credentials`, `feed-token` | two Secrets, with passwords of their own. They are left out on purpose: a password has no place in a chart |
| `imagePullPolicy: Never`, three times | the images of `api`, `feed` and `web`. They were built on this machine, and no registry has them. For Pune they would have to go to one, and the policy would become one more setting in `values.yaml` |

So the honest answer is "not yet". A chart that is meant for strangers names such things in its README, or makes them itself.
:::

:::step{type=try title="Charts you did not write"}
Most of what runs on clusters is installed from other people's charts: databases, ingress controllers, monitoring, certificate
managers. They are published in **chart repositories** (web servers with an index) or, more and more, in **OCI registries**, the same
registries that hold images. Docker Hub is one, and this machine can reach it (most other addresses are closed to a lab machine, so
`helm repo add` does not work here). Meet a stranger's chart before you trust it. This is Envoy Gateway, another controller for the
Gateway API of chapter 15:

```bash run
helm show chart oci://registry-1.docker.io/envoyproxy/gateway-helm --version v1.10.1 | grep -E "^(name|version|appVersion|description|home|kubeVersion|type)"
```

```text
Pulled: registry-1.docker.io/envoyproxy/gateway-helm:v1.10.1
Digest: sha256:5f9c690878489c3560d841a73a9d1228ed6616bbb4e40844aee9a853e0fdee9a
appVersion: v1.10.1
description: The Helm chart for Envoy Gateway
home: https://gateway.envoyproxy.io/
name: gateway-helm
type: application
version: v1.10.1
```

What would it put into your cluster? `helm template` tells you, and installs nothing:

```bash run
helm template eg oci://registry-1.docker.io/envoyproxy/gateway-helm --version v1.10.1 -n envoy-gateway-system | grep -E "^kind:" | sort | uniq -c
```

```text
Pulled: registry-1.docker.io/envoyproxy/gateway-helm:v1.10.1
Digest: sha256:5f9c690878489c3560d841a73a9d1228ed6616bbb4e40844aee9a853e0fdee9a
      2 kind: ClusterRole
      2 kind: ClusterRoleBinding
      1 kind: ConfigMap
      1 kind: Deployment
      1 kind: Job
      1 kind: MutatingWebhookConfiguration
      3 kind: Role
      3 kind: RoleBinding
      1 kind: Service
      2 kind: ServiceAccount
      1 kind: ValidatingAdmissionPolicy
      1 kind: ValidatingAdmissionPolicyBinding
```

One program runs there, the `Deployment`. Most of the rest is about **rights**, and that is the part to read before you install: leave out
the `grep`, and you see all 851 lines. The ClusterRole of this controller, for example, lets it read the Secrets of **every** namespace. It
has a reason: the certificates of its gateways are kept in Secrets. But you should know it before, not after. A
`MutatingWebhookConfiguration` is worth a look, too: with it, the API server asks a program before it stores certain objects, and the program
may change them. This one asks only about pods in the chart's own namespace. (New kinds of objects, chapter 23's subject, are not in the
list. With `--include-crds`, 21 of them join it.)

Pin the version, as here with `--version`. Without it, `helm install` and `helm upgrade` take the newest chart, with whatever changed in
it.
:::

:::step{type=try title="Install one, with two values of your own" file="22-helm/practice/staff-door.yaml" line="1-13"}
The staff of the transport office want a door of their own: one that is reachable only inside the cluster, and that writes down every
visit. Nobody has to write a program for that. Traefik's chart can make a second Traefik, and its file lies on this machine, because chapter
15's Traefik came from it. (A chart in a file is the safest way of pinning: it cannot change behind your back.)

**What can be set?** `helm show values` prints the chart's defaults, with comments. This chart has more than 1,800 lines of them, so do not read them
all. Leave out the comments, and look for the two things that you want:

```bash run
cp /opt/labbox/charts/traefik-4*.tgz /tmp/traefik.tgz; helm show values /tmp/traefik.tgz > /tmp/values.yaml; wc -l /tmp/values.yaml
sed 's/ *#.*//; /^ *$/d' /tmp/values.yaml | grep -A9 "^service:"; sed 's/ *#.*//; /^ *$/d' /tmp/values.yaml | grep -A1 "^accessLog:"
```

```text
1817 /tmp/values.yaml
service:
  enabled: true
  nameOverride: ""
  single: true
  annotations: {}
  annotationsTCP: {}
  annotationsUDP: {}
  labels: {}
  spec:
    type: LoadBalancer
accessLog:
  enabled: false
```

**Now you.** `practice/staff-door.yaml` has what this machine needs already: the image that lies here, small limits, and no second class for
Ingresses. Add your two values at the end: the Service gets the type `ClusterIP`, and the access log is switched on. Write each one below the same parents that it has
in the chart. That is the whole trick of a values file: it repeats the way to a setting, and says something else at its end.

What will your file change? Render the chart twice, without your file and with it, and compare:

```bash run
cd /workspace/22-helm/practice && helm template staff /tmp/traefik.tgz -n staff > /tmp/default.yaml; helm template staff /tmp/traefik.tgz -n staff -f staff-door.yaml > /tmp/mine.yaml; diff /tmp/default.yaml /tmp/mine.yaml | grep "^[<>]" | grep -v "kubernetes.io/version"
```

```text
<   type: LoadBalancer
>   type: ClusterIP
>         - --accesslog=true
>         - --accesslog.fields.defaultmode=keep
>         - --accesslog.fields.headers.defaultmode=drop
<         image: rancher/mirrored-library-traefik:v3.7.1
>         - name: GOMEMLIMIT
>           value: 115MiB
>         image: rancher/mirrored-library-traefik:3.7.19
<         resources: null
>         resources:
>           limits:
>             memory: 128Mi
>           requests:
>             cpu: 20m
>             memory: 48Mi
< ---
< # Source: traefik/templates/ingressclass.yaml
< apiVersion: networking.k8s.io/v1
< kind: IngressClass
< metadata:
<   annotations:
<     ingressclass.kubernetes.io/is-default-class: "true"
<   labels:
<     app.kubernetes.io/name: traefik
<     app.kubernetes.io/instance: staff-staff
<     helm.sh/chart: traefik-42.4.101_up42.4.1
<     app.kubernetes.io/managed-by: Helm
<   name: staff-traefik
< spec:
<   controller: traefik.io/ingress-controller
```

Lines with `<` are the chart's own, and those with `>` are yours. (The last `grep` hides a label with the version, which stands on every object.
`GOMEMLIMIT` is the chart's own idea: from your memory limit it works out how much the program may use.) Do you see `ClusterIP`, and three arguments
about the access log? Then install it, as a release of its own in a namespace of its own, and pay it a visit:

```bash run
cd /workspace/22-helm/practice && helm upgrade --install staff /tmp/traefik.tgz -n staff --create-namespace -f staff-door.yaml > /dev/null; kubectl rollout status deployment/staff-traefik -n staff --timeout=90s; kubectl get service staff-traefik -n staff
curl -s -o /dev/null -w "the staff's door says %{http_code}\n" http://$(kubectl get service staff-traefik -n staff -o jsonpath="{.spec.clusterIP}")/depot; sleep 2; kubectl logs -n staff deployment/staff-traefik --tail=1
```

```text
Waiting for deployment "staff-traefik" rollout to finish: 0 of 1 updated replicas are available...
deployment "staff-traefik" successfully rolled out
NAME            TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)          AGE
staff-traefik   ClusterIP   10.253.229.89   <none>        80/TCP,443/TCP   13s
the staff's door says 404
10.252.0.1 - - [24/Dec/2026:21:16:59 +0000] "GET /depot HTTP/1.1" 404 19 "-" "-" 1 "-" "-" 0ms
```

It answers `404`, because nobody has given it a route yet, and it has written down who came. If your Service says `LoadBalancer`, or the last line is
no visit, then a value is missing in your file, or it stands below the wrong parent. Correct it, and run the same block again:
`helm upgrade --install` makes the release the first time, and changes it every other time.

A cluster keeps a list of all that was installed this way. When you take one over from somebody else, begin here:

```bash run
helm list -A -o json | jq -r '.[] | "\(.namespace)  \(.name)  \(.status)  \(.chart)"'; helm get values staff -n staff
```

```text
busboard  busboard  deployed  busboard-0.9.0
kube-system  gateway-api-crd  deployed  gateway-api-crd-1.7.1
staff  staff  deployed  traefik-42.4.101+up42.4.1
kube-system  traefik  deployed  traefik-42.4.101+up42.4.1
kube-system  traefik-crd  deployed  traefik-crd-41.6.101+up42.4.1
USER-SUPPLIED VALUES:
accessLog:
  enabled: true
image:
  repository: rancher/mirrored-library-traefik
  tag: 3.7.19
ingressClass:
  enabled: false
resources:
  limits:
    memory: 128Mi
  requests:
    cpu: 20m
    memory: 48Mi
service:
  spec:
    type: ClusterIP
```

Three of them came with chapter 15. `helm get values` shows what somebody set when they installed a release, and `helm get manifest` prints
everything that it consists of.

**On your own computer**, where the whole internet is open, charts come from repositories. These are the same steps there:

```bash
helm search hub traefik                                    # searches Artifact Hub, the catalogue of public charts
helm repo add traefik https://traefik.github.io/charts     # the repository that Traefik's makers keep
helm repo update
helm search repo traefik/traefik --versions                # every version of this chart, the newest first
helm show values traefik/traefik --version 42.4.1
helm pull traefik/traefik --version 42.4.1 --untar         # the chart as files, to read or to keep
helm upgrade --install staff traefik/traefik --version 42.4.1 -n staff --create-namespace -f staff-door.yaml
```

Give the staff's door back:

```bash run
helm uninstall staff -n staff; kubectl delete namespace staff; rm /tmp/traefik.tgz /tmp/values.yaml /tmp/default.yaml /tmp/mine.yaml
```
:::

:::step{type=history title="From Tiller to Helm 4"}
Helm began in 2015 at Deis (later bought by Microsoft) as a package manager for Kubernetes, presented at the first
KubeCon. Helm 2 (2016) relied on **Tiller**, a server inside the cluster that installed charts with wide powers, and
became a well-known security worry. **Helm 3** (November 2019) removed Tiller entirely: Helm became a client that acts
with the user's own permissions, storing releases as Secrets. Helm graduated in the CNCF in 2020.

**Helm 4** (November 2025, the version on this machine) switched to server-side apply, as you met in its conflict messages. It also
knows better when an object is ready (a library named kstatus reads the status of each kind), and its plugins can be written in
WebAssembly. Charts written for Helm 3 (`apiVersion: v2`) still work.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The first install over the running Busboard failed, and `helm list` shows the release `busboard` with the status `failed`. Which command goes
on from there, with both flags?
:::
- [ ] `helm install`, once more: a release that has failed does not count
- [ ] `helm rollback`: it brings back the state before the failed install
- [x] `helm upgrade --install`: it accepts a release that is there already
:::explain
The name is taken as soon as revision 1 exists, so a second `helm install` answers `cannot reuse a name that is still in use`. A rollback needs
an earlier revision, and there is none. `helm upgrade --install` is right in both cases: with a release and without one.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Yesterday: `helm upgrade ... --set board.city=Pune`. Today: `helm upgrade ... --set board.refreshSeconds=5`. Which city is on the board?
:::
- [x] Varunpur: with new settings, Helm starts from the chart's own again
- [ ] Pune: a release remembers each setting until somebody changes it
- [ ] None: Helm refuses an upgrade that leaves out an earlier setting
:::explain
As soon as an upgrade brings settings of its own, the earlier ones are gone. Keep them together in a values file, and give it to every
upgrade with `-f`.
:::
:::

:::step{type=recap}
You can now:

- explain a chart (`Chart.yaml`, values, schema, templates, helpers, tests) and a release with its history;
- read a template: values, facts about the release, `if`, `range`, `define` and `include`, and the dash that eats empty lines;
- write a helper for labels, and a JSON Schema that refuses bad values and misspelt names before anything is rendered;
- roll pods when a setting changes, with a checksum in the pod template, and leave `replicas` to an autoscaler;
- take over objects made by kubectl (`--take-ownership`, `--force-conflicts`), and say why both are needed;
- upgrade with `--set` or a values file, know what an upgrade forgets, roll a whole application back, and prove it with `helm test`;
- render the same chart for another city, and find out what it expects to be there;
- install other people's charts carefully: read their rights and their values first, pin the version, set only what you need in a file of your
  own, and look into any release with `helm get`.

Next, chapter 23: extending Kubernetes itself. A new kind of object, `BusRoute`, and a small operator in Python that
keeps the board's routes in step with it.
:::

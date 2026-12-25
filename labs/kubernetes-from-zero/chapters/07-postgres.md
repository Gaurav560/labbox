:::step{type=story title="The one piece that cannot be cattle"}
Engineers have an old saying about servers: treat them like **cattle, not pets**. A pet has a name and is nursed
back to health when sick; cattle are numbered and replaced. Busboard's API pods are cattle: any copy is as good as
another, they get random names, and a dead one is simply replaced.

A database is the exception. Busboard's Postgres holds the stops, and later the notices and the history. Its copy
needs a **stable name** (other programs and replicas must find *that* database), **its own disk** that follows it
whatever happens, and a careful **order** when there are several copies (start the primary first, stop it last).
Kubernetes has an object made for exactly that: the **StatefulSet**.

:::tip
**This chapter starts** with the API, the feed and a Redis that remembers, and with the class `busboard-retain`, as chapter 6 left
them. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of chapter
6 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 7`. Your files in `/workspace` stay.
:::

:::mission
Run Postgres 19 as a StatefulSet with a headless Service and a disk of its own on the Retain class, load Busboard's
schema with a Job, and delete the database's pod to see what a StatefulSet promises.
:::
:::

:::step{type=concept title="What a StatefulSet promises"}
A StatefulSet manages pods like a Deployment, with three differences:

| | Deployment | StatefulSet |
|---|---|---|
| pod names | random: `api-7887c9bf6d-hn2ng` | numbered: `db-0`, `db-1`, `db-2`, the same name for ever |
| disks | shared by all copies, or none | **one claim per pod**, made from a template: `data-db-0` belongs to `db-0` |
| order | all at once | starts `db-0`, waits until it is ready, then `db-1`...; stops in reverse |
| DNS | one name for the Service | also one name **per pod**: `db-0.db.busboard.svc.cluster.local` |

When `db-0` dies, the new pod is again `db-0`, it gets the claim `data-db-0` again (the same data), and it answers at
the same DNS name. That is what "stateful" means here: identity and storage that survive replacement.

The per-pod DNS names come from a **headless Service**, a Service with `clusterIP: None`. A normal Service has one
virtual address that spreads connections over its pods (chapter 4). A headless one has no address of its own: its
name resolves straight to the pods' addresses, and each pod gets a name of its own. A database client wants exactly
that: to talk to *the* primary, not to "any copy".

The claim per pod comes from `volumeClaimTemplates`: a claim written inside the StatefulSet, copied for each pod and named
`<template>-<pod>`. Here is what a StatefulSet has and a Deployment has not, in the catalogue database of the public
library. Its headless Service is named `catalog-pods`:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: catalog
  namespace: library
spec:
  serviceName: catalog-pods           # the headless Service that gives each pod its DNS name
  replicas: 2
  # selector and template come here, exactly as in a Deployment
  volumeClaimTemplates:               # a list, at the same indent as template
    - metadata:
        name: files                   # catalog-0 gets the claim files-catalog-0, catalog-1 gets files-catalog-1
      spec:                           # from here on, an ordinary claim
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-disks
        resources:
          requests:
            storage: 20Gi
```

A container mounts the disk by the **template's** name (`name: files`), as if it were a volume of the pod.
:::

:::step{type=try title="Credentials, and a StatefulSet that will not start"}
Postgres needs a password at its first start. The image reads it from a file named by `POSTGRES_PASSWORD_FILE`, so
it can come from a Secret file, as the feed's token did. The migrations Job will need it too, as a `pgpass` file,
the format `psql` reads by itself. Make one Secret with both keys:

```bash run
kubectl create secret generic db-credentials -n busboard --from-literal=password=busboard --from-literal=pgpass='*:*:*:postgres:busboard'
```

```text
secret/db-credentials created
```

(`--from-literal=KEY=VALUE` takes the value from the command line, handy for a lab; it then sits in your shell's
history, so for real passwords use `--from-file`. The password is `busboard` because the API was built in the Docker
course with that database address as its default, password included, which you will want to change in a real
deployment.)

Now apply `07-postgres/k8s/db.yaml` as it is:

```bash run
cd /workspace/07-postgres && kubectl apply -f k8s/db.yaml
```

```text
service/db created
The StatefulSet "db" is invalid: spec.template.spec.containers[0].volumeMounts[1].name: Not found: "data"
```

The Service was made; the StatefulSet was refused, and this time that is intended. Its container mounts a volume named
`data` at `/var/lib/postgresql`, and nothing defines `data` yet. The claim template of the next task will.
:::

:::step{type=task task=db_statefulset title="Your turn: Postgres as a StatefulSet" file="07-postgres/k8s/db.yaml" line="29-62"}
1. In `07-postgres/k8s/db.yaml`, fill the two TODOs:

   - name the headless Service that gives this set's pods their DNS names. It stands at the top of the same file;
   - give every pod a claim of its own from a template: named `data`, with Busboard's two labels (component `db`), 512 MiB
     (`512Mi`) that one node may read and write, on chapter 6's class `busboard-retain`.

2. Apply and wait (the first start takes about 20 seconds: Postgres creates its database files):

```bash run
cd /workspace/07-postgres && kubectl apply -f k8s/db.yaml && kubectl rollout status statefulset/db -n busboard --timeout=180s && kubectl get statefulset,pods,pvc -n busboard -l app.kubernetes.io/component=db
```

```text
service/db unchanged
statefulset.apps/db created
Waiting for statefulset spec update to be observed...
Waiting for 1 pods to be ready...
Waiting for 1 pods to be ready...
partitioned roll out complete: 1 new pods have been updated...
NAME                  READY   AGE
statefulset.apps/db   1/1     13s

NAME       READY   STATUS    RESTARTS   AGE
pod/db-0   1/1     Running   0          13s

NAME                              STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS      VOLUMEATTRIBUTESCLASS   AGE
persistentvolumeclaim/data-db-0   Bound    pvc-14231a79-dbb6-4156-9e2c-4842a7221ce4   512Mi      RWO            busboard-retain   <unset>                 13s
```

`db-0`, and its claim `data-db-0`, on the class from chapter 6.

3. Is Postgres really up? `Running` and `1/1` say only that its program was started, because nothing tells Kubernetes how
   to ask Postgres itself (chapter 9 does). Ask it with its own tool, `pg_isready`, until it answers, then ask for its
   version:

```bash run
until kubectl exec db-0 -n busboard -- pg_isready -h 127.0.0.1; do sleep 2; done
kubectl exec db-0 -n busboard -- psql -U postgres -tAc "select version()" | cut -c1-40
```

```text
127.0.0.1:5432 - no response
command terminated with exit code 2
127.0.0.1:5432 - accepting connections
PostgreSQL 19.0 on x86_64-pc-linux-musl,
```

The first lines are Postgres still creating its files, in a pod that was already called ready. (If you read this page
slowly, it is done by now, and you see `accepting connections` at once.)

4. The names, from a pod in `busboard`:

```bash run
kubectl run dns-test -n busboard --image=busybox:1.37 --restart=Never --rm -i --quiet -- sh -c 'sleep 2; for n in db db-0.db api; do echo "$n -> $(nslookup $n.busboard.svc.cluster.local | grep ^Address: | tail -1)"; done'
```

```text
db -> Address: 10.252.0.179
db-0.db -> Address: 10.252.0.179
api -> Address: 10.253.221.107
```

`db` and `db-0.db` resolve to the pod itself; `api`, a normal Service, to its virtual address. And the API, which has
been asking for a database named `db` since chapter 0, finds it:

```bash run
curl -s 127.0.0.1:30081/health/ready; echo
```

```text
{"db":"ok","cache":"ok"}
```

The usual slips:

- **`db-0` stuck `Pending`, and its claim too**: `kubectl describe pvc data-db-0 -n busboard` says why; usually the
  class name is misspelt, or `busboard-retain` was not made in chapter 6.
- **`db-0` stuck in `ContainerCreating`**, and `FailedMount ... secret "db-credentials" not found` in the events of
  `kubectl describe pod db-0 -n busboard`: make the Secret of the step before. The pod then starts by itself, within two
  minutes.
- **A StatefulSet's claim templates cannot be changed** after creation, nor can its `serviceName` (`field is immutable`).
  Delete the StatefulSet with `kubectl delete statefulset db -n busboard` and apply again;
  the claim `data-db-0` stays, with its data. If that claim itself has a wrong size or class, delete it as well.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
You delete the pod `db-0`. What comes back?
:::
- [ ] A pod with a new random ending in its name, on the same disk
- [ ] A pod named `db-1`, the next number, on a disk of its own
- [x] A pod named `db-0` again, on the same disk as before
:::explain
The StatefulSet replaces db-0 with db-0, and the claim data-db-0 belongs to that name, so the new pod mounts the same
disk.
:::
:::

:::step{type=concept title="Jobs: run once, until it works"}
The database is empty. Busboard's schema lives in `busboard/migrations`: two SQL files, applied in name order, each
safe to run again (they only add what is missing). In Compose, a `migrate` service ran them once. In Kubernetes,
work that should **run to completion** is a **Job**: it starts a pod, and if the pod fails it starts another, until
one succeeds or it gives up.

| Field | Means |
|---|---|
| `backoffLimit` | how many more times to try after the first failure, before the Job is marked failed (default 6). The wait between the tries grows |
| `ttlSecondsAfterFinished` | delete the Job (and its pod and log) this long after it finishes; without it, finished Jobs pile up |
| `template.spec.restartPolicy` | `OnFailure` (retry in the same pod) or `Never` (a new pod for each try); never `Always` |
| `activeDeadlineSeconds` | give up after this long, however many tries are left |

The first two and the last stand in the **Job's** `spec`, beside `template`; `restartPolicy` stands inside the template, with
the pod. The library imports its new books this way, with two more tries after a failure, and the Job goes away an hour
after it is done:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-books
  namespace: library
spec:
  backoffLimit: 2
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: import
          image: library-import:1.3
```

The SQL files reach Busboard's Job as a **ConfigMap made from a folder**, one key per file, mounted as files in
`/migrations`: a `configMap` volume, like the one in chapter 5's `config-watch.yaml`. `k8s/migrate.yaml` runs `psql` from
the Postgres image on each of them, with the password from the `pgpass` key of `db-credentials`.
:::

:::step{type=task task=migrate_job title="Your turn: the schema by a Job" file="07-postgres/k8s/migrate.yaml" line="12-43"}
1. Make the ConfigMap from the folder (`--from-file` with a folder makes one key per file):

```bash run
cd /workspace/07-postgres && kubectl create configmap migrations -n busboard --from-file=../busboard/migrations && kubectl describe configmap migrations -n busboard | grep -E "^[0-9].*sql"
```

```text
configmap/migrations created
001_stops.sql:
002_route_7.sql:
```

2. In `07-postgres/k8s/migrate.yaml`, fill the two TODOs:

   - after a first failure the Job tries **four more times**, then it gives up. It is deleted **one day** (86400 seconds) after it has
     finished;
   - the pod has a volume named `migrations`, filled from the ConfigMap of the same name. The container already mounts it.

3. Apply, wait, and read what it did:

```bash run
cd /workspace/07-postgres && kubectl apply -f k8s/migrate.yaml && kubectl wait --for=condition=Complete job/migrate -n busboard --timeout=120s && kubectl get job migrate -n busboard && kubectl logs job/migrate -n busboard
```

```text
job.batch/migrate created
job.batch/migrate condition met
NAME      STATUS     COMPLETIONS   DURATION   AGE
migrate   Complete   1/1           9s         9s
applying /migrations/001_stops.sql
applying /migrations/002_route_7.sql
```

4. The rows, and the API serving them:

```bash run
kubectl exec db-0 -n busboard -- psql -U postgres -tAc "select route, name from stops order by id"; curl -s 127.0.0.1:30081/api/stops | head -c 120; echo
```

```text
1|Railway Station
1|Clock Tower
1|Old Fort
7|Lake Road
7|Fish Market
7|Textile Market
[{"route":"1","name":"Railway Station"},{"route":"1","name":"Clock Tower"},{"route":"1","name":"Old Fort"},{"route":"7",
```

The usual slips:

- **`The Job "migrate" is invalid: ... volumeMounts[1].name: Not found: "migrations"`**: the volume is not defined yet
  (that is the starter as it is).
- **`error: failed to create configmap: configmaps "migrations" already exists`**: you made it before. That is fine; go on.
- **`field is immutable`** when applying a changed Job: a Job's template cannot change. Delete the job and apply again;
  the migrations are safe to repeat.
- **The Job keeps failing** with `psql: error: connection to server at "db" ... failed`: Postgres was not ready yet.
  The Job retries by itself (that is what `backoffLimit` is for); wait, or look at `kubectl logs job/migrate`.

Press **Check**.
:::

:::step{type=try title="Delete the database's pod"}
Look at `db-0`'s unique id, delete the pod, wait for the next one, and look again. Then ask for the claim it uses, and for
the rows:

```bash run
kubectl get pod db-0 -n busboard -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl delete pod db-0 -n busboard && kubectl wait --for=condition=Ready pod/db-0 -n busboard --timeout=120s && sleep 5
kubectl get pod db-0 -n busboard -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl describe pod db-0 -n busboard | grep ClaimName
kubectl exec db-0 -n busboard -- psql -U postgres -tAc "select count(*) from stops"
```

```text
NAME   UID
db-0   5cb91bd3-d400-4406-b3ff-fab3dfb9fc9c
pod "db-0" deleted from busboard namespace
pod/db-0 condition met
NAME   UID
db-0   8b544490-e6d3-4b61-9982-972e4b9cbee8
    ClaimName:  data-db-0
6
```

A new pod (its uid differs), with the old name, the old claim and all six stops. A Deployment would have given a new
random name; with a claim per Deployment, that is still fine for one copy (chapter 6), but with three copies a
Deployment cannot give each its own disk, and a StatefulSet can.

What a StatefulSet does **not** do: it does not make Postgres a cluster. Three replicas would be three separate,
empty databases with stable names. Replication, choosing a primary, promoting a replica when the primary dies,
backups and upgrades are the database's own business, and teams use one of three answers:

| Choice | Who runs the database | Fits |
|---|---|---|
| a **managed database** (Amazon RDS, Cloud SQL, Azure Database) | the cloud | most teams: no database work on Kubernetes at all |
| an **operator** (CloudNativePG, Zalando's postgres-operator) | a controller in the cluster that knows Postgres (chapter 23 builds a tiny one) | teams that want databases in the cluster, with failover and backups |
| a plain **StatefulSet**, as here | you | one copy, small data, a lab or an internal tool |

Busboard stays with one copy and gets real backups, proven by a restore, in chapter 14.
:::

:::step{type=history title="From PetSet to StatefulSet"}
The object you used this chapter was first called **PetSet**, after "pets, not cattle", and arrived as an alpha
feature in Kubernetes 1.3 (July 2016). The name did not last: it was renamed **StatefulSet** in 1.5 (December 2016),
partly because "pet" puzzled people who had not heard the saying, and became stable as `apps/v1` in 1.9 (December 2017)
with Deployments.

For years, running databases on Kubernetes was considered unwise: storage was immature and failover was manual.
CSI drivers (2018), operators that encode a database expert's knowledge in a controller (the idea was named by CoreOS
in 2016), and features such as `ttlSecondsAfterFinished` for Jobs (stable in 1.23, 2021) and the automatic deletion of a
StatefulSet's claims on request (`persistentVolumeClaimRetentionPolicy`, stable in 1.32, 2024) changed that. Today
databases on Kubernetes are common, and still most teams are well served by a managed database.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Postgres use a headless Service (`clusterIP: None`) rather than a normal one?
:::
- [ ] A normal Service gives its pods no DNS name, so nobody would find the database
- [x] A client needs one certain copy, and here every pod gets a name of its own
- [ ] Postgres cannot answer connections that come through a virtual address
:::explain
A normal Service has a name too, but it spreads connections over all its pods. Whoever writes to a database must reach
**that** copy. A headless Service's name leads straight to the pods, and each one also has its own name (`db-0.db`).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You scale the StatefulSet `db` to 3. What do you get?
:::
- [x] Three separate Postgres servers, each with a disk of its own
- [ ] One Postgres cluster, with a primary and two copies of its data
- [ ] An error, because the claim `data-db-0` can only be used once
:::explain
A StatefulSet gives stable names, an ordered start and a disk per pod (`data-db-1` and `data-db-2` for the new ones). It
knows nothing about Postgres. Making three copies one database takes the database's own replication, usually set up by an
operator.
:::
:::

:::step{type=recap}
You can now:

- explain what a StatefulSet adds to a Deployment: stable names, a claim per pod, ordered start and stop, per-pod DNS;
- write a headless Service and `volumeClaimTemplates`;
- give Postgres its password from a Secret file (`POSTGRES_PASSWORD_FILE`) and `psql` its own (`PGPASSFILE`);
- run one-off work as a Job: `backoffLimit`, `ttlSecondsAfterFinished`, `restartPolicy: OnFailure`;
- make a ConfigMap from a folder of files and mount it;
- choose between a managed database, an operator and a plain StatefulSet.

Next, chapter 8: the whole board. The web front joins the API, the feed, Redis and Postgres, and you open Busboard in
the Preview tab, running on Kubernetes.
:::

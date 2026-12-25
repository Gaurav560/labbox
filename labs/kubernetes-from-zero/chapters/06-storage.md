:::step{type=story title="The notice that disappeared"}
On a rainy evening the depot's control room types a notice into Busboard's Redis: route 7 is diverted at Lake Road.
Every stop's board shows it. An hour later the Redis pod is replaced (a routine restart, a node reboot, anything), and
the notice is gone. The buses still appear, because the feed rewrites them every two seconds. The notice, which only
a person ever wrote, does not come back.

A container's files live in its own writable layer and die with it, as in the Docker course. A pod's `emptyDir` lives
exactly as long as the pod. For data that must outlive pods, Kubernetes has **persistent volumes**: storage that
exists on its own, which a pod borrows while it runs.

:::tip
**This chapter starts** with the API, the feed and Redis in the namespace `busboard`, as chapter 5 left them. Did you skip chapters,
or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of chapter 5 still open? Then put the
cluster to this start yourself: `bash /lab/setup/busboard.sh 6`. Your files in `/workspace` stay.
:::

:::mission
Lose a notice the hard way, see two pods write to one disk at once, give Redis a disk that survives its pod, watch a
deleted claim take its data with it, and make a storage class that keeps data instead.
:::
:::

:::step{type=try title="A Redis that forgets"}
Write the notice, delete the Redis pod, and ask again:

```bash run
kubectl exec -n busboard deploy/cache -- redis-cli set board:notice "Route 7 diverted at Lake Road"
kubectl delete pod -n busboard -l app.kubernetes.io/component=cache
kubectl rollout status deployment/cache -n busboard && sleep 10
echo "the notice: $(kubectl exec -n busboard deploy/cache -- redis-cli get board:notice)"
echo "keys in Redis: $(kubectl exec -n busboard deploy/cache -- redis-cli dbsize)"
```

```text
OK
pod "cache-585c5bc698-w78sh" deleted from busboard namespace
Waiting for deployment "cache" rollout to finish: 0 of 1 updated replicas are available...
deployment "cache" successfully rolled out
the notice:
keys in Redis: 41
```

The notice is empty: it is gone. Yet Redis holds 41 keys: within a few seconds the feed wrote its 40 buses and the board
again. Data that some program rebuilds by itself does not need a disk. Data a person entered does.
:::

:::step{type=concept title="Claims, volumes and classes"}
Kubernetes splits storage into three objects, so that the people who write applications never deal with disks:

| Object | Who writes it | Says |
|---|---|---|
| **PersistentVolumeClaim** (PVC) | you, in your namespace | "I need 256 MiB, readable and writable by one node, of this class" |
| **PersistentVolume** (PV) | a provisioner, usually (or an admin, by hand) | "here is a real piece of storage: this folder, this cloud disk", belongs to the whole cluster |
| **StorageClass** | the cluster's admin | "claims of this class get volumes made by this provisioner, with these rules" |

A pod never names a disk. It names a **claim**, and the claim is **bound** to one volume. When a claim is created, the
class's **provisioner** makes a matching volume on the spot: an AWS EBS disk on AWS, a Persistent Disk on Google Cloud,
a folder on the node here. That is called **dynamic provisioning**.

This cluster has one class, the default:

```bash run
kubectl get storageclass
```

```text
NAME                   PROVISIONER             RECLAIMPOLICY   VOLUMEBINDINGMODE      ALLOWVOLUMEEXPANSION   AGE
local-path (default)   rancher.io/local-path   Delete          WaitForFirstConsumer   false                  37m
```

| Column | `local-path`'s value | Means |
|---|---|---|
| `PROVISIONER` | `rancher.io/local-path` | volumes are folders on the node's own disk, made by k3s's local-path provisioner |
| `RECLAIMPOLICY` | `Delete` | when the claim is deleted, the volume and **its data** are deleted too |
| `VOLUMEBINDINGMODE` | `WaitForFirstConsumer` | the volume is made only when a pod that uses the claim is scheduled, so it is made on that pod's node |
| `ALLOWVOLUMEEXPANSION` | `false` | a claim cannot be grown later |

**Access modes** say who may mount a volume at once:

| Mode | Short | Means |
|---|---|---|
| `ReadWriteOnce` | `RWO` | read and write from **one node** (any number of pods on that node!) |
| `ReadWriteOncePod` | `RWOP` | read and write from **one pod** |
| `ReadOnlyMany` | `ROX` | read only, from many nodes |
| `ReadWriteMany` | `RWX` | read and write from many nodes (network file systems such as NFS or EFS) |

Note the first row carefully: `ReadWriteOnce` is about nodes, not pods. It will matter in a moment.

This is a claim, for the index of the public library's search service. It asks for 5 GiB from a class named `fast-disks`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: search-index
  namespace: library
spec:
  accessModes: ["ReadWriteOnce"]    # a list: one node may read and write
  storageClassName: fast-disks      # who makes the volume, and with which rules
  resources:
    requests:
      storage: 5Gi                  # how much
```

And this is how a pod uses it, with the pair you know from chapter 5: a volume in the pod, a mount in the container. Only
the kind of volume is new:

```yaml
    spec:
      containers:
        - name: search
          image: library-search:4.0
          args: ["search-server", "--index", "/var/index"]
          volumeMounts:
            - name: index
              mountPath: /var/index
      volumes:
        - name: index
          persistentVolumeClaim:
            claimName: search-index
```

`args` replaces the command that the image would start by itself (its `CMD`). It is a list with **one word per item**.
:::

:::step{type=predict title="Guess first"}
:::question
You apply a claim on `local-path`, and no pod uses it yet. What does `kubectl get pvc` show?
:::
- [ ] `Bound`, because the provisioner makes the volume as soon as it sees the claim
- [x] `Pending`, because the volume is made only when a first pod needs it
- [ ] An error, because a claim can only be created together with its pod
:::explain
`WaitForFirstConsumer` delays the volume until a pod needs it, so the volume is made on the node where that pod runs.
On a cloud, that keeps a disk in the same zone as its pod.
:::
:::

:::step{type=try title="Two pods, one disk"}
A Deployment normally updates **rolling**: it starts a new pod, waits until it is ready, and only then stops the old one.
For the API that is perfect. With a disk it means that, for a moment, two pods use the same disk. Try what that does with
something that nobody will miss: `06-storage/logbook.yaml` holds a small claim and a Deployment. Its program writes a line
into `/data/log` on the claim three times a second: the time, and the name of its pod.

Start it, restart it, and ask who wrote the lines. `uniq -c -f 1` counts how many lines in a row came from the same pod:

```bash run
cd /workspace/06-storage && kubectl apply -f logbook.yaml && kubectl rollout status deployment/logbook -n busboard --timeout=60s && sleep 3
kubectl rollout restart deployment/logbook -n busboard && kubectl rollout status deployment/logbook -n busboard --timeout=60s && sleep 5
kubectl exec -n busboard deploy/logbook -- uniq -c -f 1 /data/log
```

```text
persistentvolumeclaim/logbook created
deployment.apps/logbook created
Waiting for deployment "logbook" rollout to finish: 0 of 1 updated replicas are available...
deployment "logbook" successfully rolled out
deployment.apps/logbook restarted
Waiting for deployment "logbook" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "logbook" rollout to finish: 1 old replicas are pending termination...
deployment "logbook" successfully rolled out
     17 21:46:22 logbook-75b8dbc9b5-wwmd2
      1 21:46:27 logbook-785b75f6b8-pgzsc
      1 21:46:27 logbook-75b8dbc9b5-wwmd2
      1 21:46:27 logbook-785b75f6b8-pgzsc
      1 21:46:28 logbook-75b8dbc9b5-wwmd2
      1 21:46:28 logbook-785b75f6b8-pgzsc
      1 21:46:28 logbook-75b8dbc9b5-wwmd2
      1 21:46:28 logbook-785b75f6b8-pgzsc
      1 21:46:28 logbook-75b8dbc9b5-wwmd2
      1 21:46:28 logbook-785b75f6b8-pgzsc
      1 21:46:29 logbook-75b8dbc9b5-wwmd2
      1 21:46:29 logbook-785b75f6b8-pgzsc
      1 21:46:29 logbook-75b8dbc9b5-wwmd2
      1 21:46:29 logbook-785b75f6b8-pgzsc
      1 21:46:29 logbook-75b8dbc9b5-wwmd2
      1 21:46:29 logbook-785b75f6b8-pgzsc
      1 21:46:29 logbook-75b8dbc9b5-wwmd2
      1 21:46:30 logbook-785b75f6b8-pgzsc
      1 21:46:30 logbook-75b8dbc9b5-wwmd2
      1 21:46:30 logbook-785b75f6b8-pgzsc
      1 21:46:30 logbook-75b8dbc9b5-wwmd2
      1 21:46:30 logbook-785b75f6b8-pgzsc
      1 21:46:30 logbook-75b8dbc9b5-wwmd2
      7 21:46:30 logbook-785b75f6b8-pgzsc
```

First one pod wrote alone, at the end the other one. In between, for about three seconds, they took turns: **both had the
same file open and wrote into it**. Nothing stopped them. Both pods were on the same node, and `ReadWriteOnce` allows any
number of pods on one node.

For a logbook that is only untidy. For Redis it is dangerous. It keeps its data in one append-only file, and a second Redis
reads that file while the first still writes to it. With luck, it reads a complete file. Without luck, the old one's last
writes come after the new one has loaded, and are lost, or both write at once and the file is broken.

The Deployment's **strategy** removes the luck. `Recreate` stops **all** old pods first, and only then starts the new one.
Change the one word in `logbook.yaml`, empty the log, and restart again:

```bash run
cd /workspace/06-storage && sed -i 's/type: RollingUpdate/type: Recreate/' logbook.yaml && kubectl apply -f logbook.yaml
kubectl exec -n busboard deploy/logbook -- sh -c ': > /data/log'
kubectl rollout restart deployment/logbook -n busboard && kubectl rollout status deployment/logbook -n busboard --timeout=60s && sleep 3
kubectl exec -n busboard deploy/logbook -- uniq -c -f 1 /data/log
```

```text
persistentvolumeclaim/logbook unchanged
deployment.apps/logbook configured
deployment.apps/logbook restarted
Waiting for deployment "logbook" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "logbook" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "logbook" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "logbook" rollout to finish: 0 of 1 updated replicas are available...
deployment "logbook" successfully rolled out
     11 21:46:33 logbook-785b75f6b8-pgzsc
     11 21:46:39 logbook-5588995b69-x8q4r
```

Two lines: the old pod wrote its last line, and then the new one began. The price is the gap between them, a few seconds
without any pod on every update. For a single-copy database that price is right; chapter 7 shows the object made for
databases, which goes further. (`ReadWriteOncePod` would also refuse the second mount, where the storage driver supports
that mode.)

Remove the logbook, and its claim with it:

```bash run
cd /workspace/06-storage && kubectl delete -f logbook.yaml
```
:::

:::step{type=task task=persistent_cache title="Your turn: a Redis that remembers" file="06-storage/k8s/cache.yaml" line="12-30"}
1. In `06-storage/k8s/cache-data.yaml`, write the claim for Redis: name `cache-data`, namespace `busboard`, Busboard's two
   labels (component `cache`), 256 MiB (`256Mi`) that one node may read and write, from the class `local-path`. Apply it
   and look:

```bash run
cd /workspace/06-storage && kubectl apply -f k8s/cache-data.yaml && sleep 3 && kubectl get pvc -n busboard && kubectl describe pvc cache-data -n busboard | tail -4
```

```text
persistentvolumeclaim/cache-data created
NAME         STATUS    VOLUME   CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
cache-data   Pending                                      local-path     <unset>                 3s
Events:
  Type    Reason                Age              From                         Message
  ----    ------                ----             ----                         -------
  Normal  WaitForFirstConsumer  0s (x2 over 3s)  persistentvolume-controller  waiting for first consumer to be created before binding
```

2. In `06-storage/k8s/cache.yaml`, fill the four TODOs:

   - an update stops the old Redis before it starts the new one;
   - Redis writes every change to its append-only file: the server is `redis-server`, and its option is `--appendonly yes`,
     as in the Docker course;
   - the pod has a volume from the claim `cache-data`;
   - the container sees that volume at `/data`, where Redis keeps its files.

3. Apply, and watch the claim bind to a freshly made volume:

```bash run
cd /workspace/06-storage && kubectl apply -f k8s/cache.yaml && kubectl rollout status deployment/cache -n busboard --timeout=90s && kubectl get pvc -n busboard && kubectl get pv
```

```text
deployment.apps/cache configured
service/cache unchanged
Waiting for deployment "cache" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "cache" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "cache" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "cache" rollout to finish: 0 of 1 updated replicas are available...
deployment "cache" successfully rolled out
NAME         STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
cache-data   Bound    pvc-4479ef36-5885-4c78-a23b-f1afb05629b5   256Mi      RWO            local-path     <unset>                 10s
NAME                                       CAPACITY   ACCESS MODES   RECLAIM POLICY   STATUS   CLAIM                 STORAGECLASS   VOLUMEATTRIBUTESCLASS   REASON   AGE
pvc-4479ef36-5885-4c78-a23b-f1afb05629b5   256Mi      RWO            Delete           Bound    busboard/cache-data   local-path     <unset>                          3s
```

The volume is named after the claim's unique id. On this node it is a plain folder:

```bash run
kubectl get pv $(kubectl get pvc cache-data -n busboard -o jsonpath={.spec.volumeName}) -o yaml | grep path:
```

```text
    path: /var/lib/rancher/k3s/storage/pvc-4479ef36-5885-4c78-a23b-f1afb05629b5_busboard_cache-data
```

(Only root may look inside `/var/lib/rancher/k3s/storage`; your terminal gets `Permission denied`, as it should.)

4. Now the notice again, and the same delete as before:

```bash run
kubectl exec -n busboard deploy/cache -- redis-cli set board:notice "Route 7 diverted at Lake Road"
kubectl delete pod -n busboard -l app.kubernetes.io/component=cache
kubectl rollout status deployment/cache -n busboard && sleep 3
echo "the notice: $(kubectl exec -n busboard deploy/cache -- redis-cli get board:notice)"
```

```text
OK
pod "cache-664f9d989-5t6tn" deleted from busboard namespace
deployment "cache" successfully rolled out
the notice: Route 7 diverted at Lake Road
```

It survived. The new pod mounted the same claim, Redis read its append-only file, and the notice was there.

The usual slips:

- **`error: no objects passed to apply`**: `cache-data.yaml` still holds only its comments.
- **Pod stuck in `Pending`** with `persistentvolumeclaim "cache-data" not found`: the claim is missing or in another
  namespace.
- **All of `args` in one item** (`["redis-server --appendonly yes"]`): it becomes one long word, and no program has that
  name. Each word is its own list item.
- **`The request is invalid: patch: Invalid value: ...`, half a screen of it, and at the end `unrecognized type: string`**: the
  word `yes` has no quotes. YAML reads `yes`, `no`, `on` and `off` as true and false, and `args` takes only words. Write `"yes"`.
- **A field of the claim was wrong, and applying again is refused** (`spec is immutable after creation`, or `field can not
  be less than status.capacity`, or `only dynamically provisioned pvc can be resized`): a claim cannot be changed later.
  Delete it (`kubectl delete pvc cache-data -n busboard`) and apply the corrected file. If the deletion waits, a Redis pod
  still uses the claim: delete the Deployment `cache` too, then apply both files.

Check writes a key of its own, deletes your Redis pod and reads the key back from the new one.

Press **Check**.
:::

:::step{type=try title="Sizes, and what Delete means"}
The claim asked for 256 MiB. Write 300 MB into it:

```bash run
kubectl exec -n busboard deploy/cache -- sh -c "dd if=/dev/zero of=/data/big bs=1M count=300 2>&1 | tail -1; du -sh /data/big; rm /data/big"
```

```text
314572800 bytes (300.0MB) copied, 0.132651 seconds, 2.2GB/s
300.0M	/data/big
```

No error. `local-path` makes a plain folder, and a folder has no size of its own: the claim's size is a request it
cannot enforce. Cloud disks are real block devices of the size asked for, and a full one fails writes with "No space
left on device". So treat the size as a promise you keep, and watch the disk (chapter 20).

Now the reclaim policy. `06-storage/scratch-claim.yaml` is a throwaway claim and a pod that writes a file into it:

```bash run
cd /workspace/06-storage && kubectl apply -f scratch-claim.yaml && kubectl wait --for=condition=Ready pod/scratch-writer -n busboard --timeout=60s && kubectl get pv | grep -E "NAME|scratch"
```

```text
persistentvolumeclaim/scratch created
pod/scratch-writer created
pod/scratch-writer condition met
NAME                                       CAPACITY   ACCESS MODES   RECLAIM POLICY   STATUS   CLAIM                 STORAGECLASS   VOLUMEATTRIBUTESCLASS   REASON   AGE
pvc-cf85f117-d59c-4342-89c6-bee4ff3e4204   16Mi       RWO            Delete           Bound    busboard/scratch      local-path     <unset>                          4s
```

Note the volume's name, delete the pod, then the claim, and wait until the volume is gone, too:

```bash run
volume=$(kubectl get pvc scratch -n busboard -o jsonpath={.spec.volumeName})
kubectl delete pod scratch-writer -n busboard --grace-period=1 && kubectl delete pvc scratch -n busboard
kubectl wait --for=delete pv/$volume --timeout=60s && echo "the volume of scratch is gone"
```

```text
pod "scratch-writer" deleted from busboard namespace
persistentvolumeclaim "scratch" deleted from busboard namespace
persistentvolume/pvc-cf85f117-d59c-4342-89c6-bee4ff3e4204 condition met
the volume of scratch is gone
```

The claim was deleted, and a few seconds later the volume and its folder (with the file in it) were gone. With
`Delete`, **deleting a claim is deleting the data**. One `kubectl delete -f k8s/` too many, or a deleted namespace,
and a database is gone. For data you cannot rebuild, use a class whose policy is **`Retain`**: the volume stays
(status `Released`) after its claim is deleted, and an admin decides what happens to it.

A claim also cannot be deleted while a pod uses it: the deletion waits until the pod is gone. That is why the pod was
deleted first.

Where is the policy written? In the class. Here is the whole of `local-path` (without the notes that k3s keeps in it for
itself):

```bash run
kubectl get storageclass local-path -o yaml | grep -v -e objectset -e labels:
```

```text
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  annotations:
    defaultVolumeType: local
    storageclass.kubernetes.io/is-default-class: "true"
  creationTimestamp: "2026-12-23T21:08:13Z"
  name: local-path
  resourceVersion: "304"
  uid: 2c2f8cfe-bc9e-450f-a03b-ed78917845d1
provisioner: rancher.io/local-path
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
```

A class has no `spec` and no namespace: the provisioner and its rules stand at the top level, next to `metadata`. The
annotation `is-default-class` is what makes it the class of every claim that names none; the other annotation is a setting
of this provisioner.
:::

:::step{type=task task=retain_class title="Your turn: a class that keeps data" file="06-storage/storageclass.yaml" line="1-4"}
Busboard's database (chapter 7) gets a class of its own.

1. In `06-storage/storageclass.yaml`, write a StorageClass named `busboard-retain` with Busboard's `part-of` label. It
   uses the same provisioner as `local-path` and, like it, makes the volume only when a first pod needs it. In one thing it
   differs: when a claim is deleted, its volume and its data **stay**. The output above shows where each of these rules
   stands. Leave out what the cluster fills in by itself (`creationTimestamp`, `resourceVersion`, `uid`), and leave out the
   annotation too: `local-path` stays the default class.
2. Apply it:

```bash run
cd /workspace/06-storage && kubectl apply -f storageclass.yaml && kubectl get storageclass busboard-retain
```

```text
storageclass.storage.k8s.io/busboard-retain created
NAME              PROVISIONER             RECLAIMPOLICY   VOLUMEBINDINGMODE      ALLOWVOLUMEEXPANSION   AGE
busboard-retain   rancher.io/local-path   Retain          WaitForFirstConsumer   false                  0s
```

A StorageClass cannot be changed after it is made (most of its fields are immutable). If you got a field wrong, delete
it (`kubectl delete storageclass busboard-retain`) and apply again.

Press **Check**.
:::

:::step{type=history title="From hand-made volumes to CSI"}
Persistent volumes and claims were in Kubernetes 1.0 (2015), but an admin had to create every volume by hand,
ahead of time, and hope its size matched some future claim. **StorageClasses and dynamic provisioning** arrived as beta
in 1.4 and became stable in **1.6** (March 2017): claims now made their own volumes.

The drivers for each kind of storage (AWS, Google, Azure, NFS, Ceph...) were at first compiled into Kubernetes itself,
so every storage vendor had to get code into Kubernetes and wait for its release cycle. The **Container Storage
Interface** (CSI), stable in **1.13** (December 2018), turned drivers into separate programs that any vendor can ship
on its own schedule, and over the following years the drivers of the clouds and of Ceph were moved out (NFS is still built in).
k3s's `local-path`, written by Rancher, is a separate program as well, but simpler than a CSI driver: it only makes folders.
`ReadWriteOncePod`, which needs a CSI driver, became stable in 1.29 (December 2023).

The lesson every operations team learns once, usually the hard way, is the one in this chapter: the default reclaim
policy of most dynamic classes is `Delete`. Databases go on `Retain`, and have backups (chapter 14) as well.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Redis runs on a `ReadWriteOnce` claim, and its Deployment updates rolling. What can happen during an update on one node?
:::
- [x] Two Redis pods have the same volume mounted for a moment
- [ ] The new pod stays in Pending, because only one pod may mount the volume
- [ ] The update is refused, because the volume is still in use by the old pod
:::explain
ReadWriteOnce limits nodes, not pods. On one node, the new pod mounts the disk while the old one still writes to it, as the
two pods of the logbook did. With the strategy `Recreate`, the old pod is stopped first.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A claim on `local-path` is deleted after its pod is gone. What happens to the data?
:::
- [ ] It stays in the volume's folder on the node until an admin removes it
- [ ] It waits for the next claim that is created with the same name
- [x] It is deleted, together with the volume and its folder
:::explain
The class `local-path` has the reclaim policy Delete, so the volume's life ends with its claim. With Retain, the volume
stays (status `Released`) until an admin deals with it. No claim picks it up again by itself.
:::
:::

:::step{type=recap}
You can now:

- tell what survives a pod: nothing in the container's layer or an `emptyDir`, everything on a persistent volume;
- explain claims, volumes and storage classes, and dynamic provisioning;
- read access modes, and remember that `ReadWriteOnce` means one node;
- explain `WaitForFirstConsumer` (Pending until a pod is scheduled);
- give a Deployment a claim, and use `strategy: Recreate` for a single-copy database;
- know that `local-path` does not enforce sizes, and that a `Delete` class deletes data with its claim;
- make a `Retain` StorageClass for data you cannot rebuild.

Next, chapter 7: Postgres, as a StatefulSet. Stable names, a disk per copy, and the database's schema loaded by a
one-off Job.
:::

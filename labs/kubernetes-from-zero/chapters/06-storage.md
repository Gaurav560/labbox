:::step{type=story title="The notice that disappeared"}
On a rainy evening the depot's control room types a notice into Busboard's Redis: route 7 is diverted at Lake Road.
Every stop's board shows it. An hour later the Redis pod is replaced (a routine restart, a node reboot, anything), and
the notice is gone. The buses still appear, because the feed rewrites them every two seconds. The notice, which only
a person ever wrote, does not come back.

A container's files live in its own writable layer and die with it, as in the Docker course. A pod's `emptyDir` lives
exactly as long as the pod. For data that must outlive pods, Kubernetes has **persistent volumes**: storage that
exists on its own, which a pod borrows while it runs.

:::mission
Lose a notice the hard way, give Redis a disk that survives its pod, see why Redis must never be updated "rolling",
watch a deleted claim take its data with it, and make a storage class that keeps data instead.
:::
:::

:::step{type=try title="A Redis that forgets"}
Write the notice, delete the Redis pod, and ask again:

```bash run
kubectl exec -n busboard deploy/cache -- redis-cli set board:notice "Route 7 diverted at Lake Road"; kubectl delete pod -n busboard -l app.kubernetes.io/component=cache; kubectl rollout status deployment/cache -n busboard >/dev/null; sleep 1; kubectl exec -n busboard deploy/cache -- redis-cli get board:notice; kubectl exec -n busboard deploy/cache -- redis-cli dbsize
```

```text
OK
pod "cache-7b97f9795-msrv2" deleted from busboard namespace

41
```

An empty answer for the notice: it is gone. Yet Redis holds 41 keys: within two seconds the feed wrote its 40 buses and
the board again. Data that some program rebuilds by itself does not need a disk. Data a person entered does.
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
local-path (default)   rancher.io/local-path   Delete          WaitForFirstConsumer   false                  29m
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
:::

:::step{type=predict title="Guess first" file="06-storage/k8s/cache-data.yaml" line="1-2"}
:::question
You apply a claim on `local-path`, and no pod uses it yet. What does `kubectl get pvc` show?
:::
- [ ] Bound: the provisioner makes the volume at once
- [x] Pending, waiting for a pod: the class waits for the first consumer before making the volume
- [ ] An error: a claim must be created together with its pod
:::explain
`WaitForFirstConsumer` delays the volume until a pod needs it, so the volume is made on the node where that pod runs.
On a cloud, that keeps a disk in the same zone as its pod.
:::
:::

:::step{type=task task=persistent_cache title="Your turn: a Redis that remembers" file="06-storage/k8s/cache.yaml" line="12-30"}
1. Fill `06-storage/k8s/cache-data.yaml` with a PersistentVolumeClaim named `cache-data` in `busboard`, with Busboard's
   two labels (component `cache`), `accessModes: ["ReadWriteOnce"]`, `storageClassName: local-path` and
   `resources.requests.storage: 256Mi`. Apply it and look:

```bash run
cd /workspace/06-storage && kubectl apply -f k8s/cache-data.yaml; sleep 3; kubectl get pvc -n busboard; kubectl describe pvc cache-data -n busboard | sed -n "/^Events:/,\$p" | tail -1
```

```text
persistentvolumeclaim/cache-data created
NAME         STATUS    VOLUME   CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
cache-data   Pending                                      local-path     <unset>                 3s
  Normal  WaitForFirstConsumer  3s    persistentvolume-controller  waiting for first consumer to be created before binding
```

2. In `06-storage/k8s/cache.yaml`, fill the four TODOs: `strategy:` with `type: Recreate` (the next steps explain
   it), `args: ["redis-server", "--appendonly", "yes"]` (every write goes to Redis' append-only file, as in the Docker
   course), a `volumeMounts` entry mounting a volume named `data` at `/data`, and a `volumes` list where `data` is a
   `persistentVolumeClaim` with `claimName: cache-data`.
3. Apply, and watch the claim bind to a freshly made volume:

```bash run
cd /workspace/06-storage && kubectl apply -f k8s/cache.yaml && kubectl rollout status deployment/cache -n busboard >/dev/null; kubectl get pvc -n busboard; kubectl get pv
```

```text
deployment.apps/cache configured
service/cache unchanged
NAME         STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
cache-data   Bound    pvc-2233d286-61f2-45cc-8132-5cf4f6da33d2   256Mi      RWO            local-path     <unset>                 10s
NAME                                       CAPACITY   ACCESS MODES   RECLAIM POLICY   STATUS   CLAIM                 STORAGECLASS   VOLUMEATTRIBUTESCLASS   REASON   AGE
pvc-2233d286-61f2-45cc-8132-5cf4f6da33d2   256Mi      RWO            Delete           Bound    busboard/cache-data   local-path     <unset>                          1s
```

The volume is named after the claim's unique id. On this node it is a plain folder:

```bash run
kubectl get pv $(kubectl get pvc cache-data -n busboard -o jsonpath={.spec.volumeName}) -o jsonpath="{.spec.hostPath.path}{'\n'}"
```

```text
/var/lib/rancher/k3s/storage/pvc-2233d286-61f2-45cc-8132-5cf4f6da33d2_busboard_cache-data
```

(Only root may look inside `/var/lib/rancher/k3s/storage`; your terminal gets `Permission denied`, as it should.)

4. Now the notice again, and the same delete as before:

```bash run
kubectl exec -n busboard deploy/cache -- redis-cli set board:notice "Route 7 diverted at Lake Road"; kubectl delete pod -n busboard -l app.kubernetes.io/component=cache; kubectl rollout status deployment/cache -n busboard >/dev/null; kubectl exec -n busboard deploy/cache -- redis-cli get board:notice
```

```text
OK
pod "cache-85dcf997c4-8mm2j" deleted from busboard namespace
Route 7 diverted at Lake Road
```

It survived. The new pod mounted the same claim, Redis read its append-only file, and the notice was there.

The usual slips:

- **`error: no objects passed to apply`**: `cache-data.yaml` still holds only its comments.
- **Pod stuck in `Pending`** with `persistentvolumeclaim "cache-data" not found`: the claim is missing or in another
  namespace.
- **`args` written as one string** (`"redis-server --appendonly yes"`): it becomes one word, a program that does not
  exist. Each word is its own list item.

Check writes a key of its own, deletes your Redis pod and reads the key back from the new one.

Press **Check**.
:::

:::step{type=concept title="Why Redis is replaced, not rolled"}
A Deployment normally updates **rolling**: it starts a new pod, waits until it is ready, then stops an old one. Here
is what that does to Redis on a `ReadWriteOnce` claim, sampled every 0.3 seconds while this page was written (with
the strategy switched to rolling for the test):

```text
cache-6565b9bb5d-6p6dw   1/1   Running             0     11s
cache-6bb74ffc5d-tpfgb   0/1   ContainerCreating   0     0s
...
cache-6565b9bb5d-6p6dw   0/1   Completed   0     12s
cache-6bb74ffc5d-tpfgb   1/1   Running     0     1s
```

The new pod was mounting **the same disk** while the old Redis was still running and writing to it, and nothing
stopped it: both pods were on the same node, and `ReadWriteOnce` allows any number of pods on one node. For about a
second two Redis servers owned one append-only file. With luck, the new one read a complete file. Without luck, the
old one's last writes land after the new one has loaded, and are lost, or both write at once and the file is
corrupt.

`strategy: Recreate` removes the luck: the Deployment stops **all** old pods first and only then starts the new one.
The price is a few seconds with no Redis at all on every update. For a single-copy database, that price is right;
chapter 7 shows the object made for databases, which goes further. (`ReadWriteOncePod` would also refuse the second
mount, where the storage driver supports that mode.)
:::

:::step{type=try title="Sizes, and what Delete means"}
The claim asked for 256 MiB. Write 300 MB into it:

```bash run
kubectl exec -n busboard deploy/cache -- sh -c "dd if=/dev/zero of=/data/big bs=1M count=300 2>&1 | tail -1; du -sh /data/big; rm /data/big"
```

```text
314572800 bytes (300.0MB) copied, 0.164995 seconds, 1.8GB/s
300.0M	/data/big
```

No error. `local-path` makes a plain folder, and a folder has no size of its own: the claim's size is a request it
cannot enforce. Cloud disks are real block devices of the size asked for, and a full one fails writes with "No space
left on device". So treat the size as a promise you keep, and watch the disk (chapter 20).

Now the reclaim policy. `06-storage/scratch-claim.yaml` is a throwaway claim and a pod that writes a file into it:

```bash run
cd /workspace/06-storage && kubectl apply -f scratch-claim.yaml && kubectl wait --for=condition=Ready pod/scratch-writer -n busboard >/dev/null && kubectl get pv | grep -E "NAME|scratch" && kubectl delete pod scratch-writer -n busboard && kubectl delete pvc scratch -n busboard && sleep 3 && kubectl get pv | grep -c scratch
```

```text
persistentvolumeclaim/scratch created
pod/scratch-writer created
NAME                                       CAPACITY   ACCESS MODES   RECLAIM POLICY   STATUS   CLAIM                 STORAGECLASS   VOLUMEATTRIBUTESCLASS   REASON   AGE
pvc-f633e8d1-9054-4073-97ca-06cb0c2b5020   16Mi       RWO            Delete           Bound    busboard/scratch      local-path     <unset>                          2s
pod "scratch-writer" deleted from busboard namespace
persistentvolumeclaim "scratch" deleted from busboard namespace
0
```

The claim was deleted, and three seconds later the volume and its folder (with the file in it) were gone. With
`Delete`, **deleting a claim is deleting the data**. One `kubectl delete -f k8s/` too many, or a deleted namespace,
and a database is gone. For data you cannot rebuild, use a class whose policy is **`Retain`**: the volume stays
(status `Released`) after its claim is deleted, and an admin decides what happens to it.

A claim also cannot be deleted while a pod uses it: the deletion waits, protected by a finalizer, until the pod is
gone. That is why the pod was deleted first.
:::

:::step{type=task task=retain_class title="Your turn: a class that keeps data" file="06-storage/storageclass.yaml" line="1-4"}
Busboard's database (chapter 7) gets a class of its own.

1. Fill `06-storage/storageclass.yaml` with a StorageClass named `busboard-retain`: `apiVersion: storage.k8s.io/v1`,
   `kind: StorageClass`, Busboard's `part-of` label, `provisioner: rancher.io/local-path`, `reclaimPolicy: Retain`,
   `volumeBindingMode: WaitForFirstConsumer`. A StorageClass has no `spec` and no namespace: those three fields sit at
   the top level, next to `metadata`.
2. Apply it:

```bash run
cd /workspace/06-storage && kubectl apply -f storageclass.yaml && kubectl get storageclass busboard-retain
```

```text
storageclass.storage.k8s.io/busboard-retain created
NAME              PROVISIONER             RECLAIMPOLICY   VOLUMEBINDINGMODE      ALLOWVOLUMEEXPANSION   AGE
busboard-retain   rancher.io/local-path   Retain          WaitForFirstConsumer   false                  13s
```

A StorageClass cannot be changed after it is made (most of its fields are immutable). If you got a field wrong,
delete it and apply again.

Press **Check**.
:::

:::step{type=history title="From hand-made volumes to CSI"}
Persistent volumes and claims were in Kubernetes 1.0 (2015), but an admin had to create every volume by hand,
ahead of time, and hope its size matched some future claim. **StorageClasses and dynamic provisioning** arrived as beta
in 1.4 and became stable in **1.6** (March 2017): claims now made their own volumes.

The drivers for each kind of storage (AWS, Google, Azure, NFS, Ceph...) were at first compiled into Kubernetes itself,
so every storage vendor had to get code into Kubernetes and wait for its release cycle. The **Container Storage
Interface** (CSI), stable in **1.13** (December 2018), turned drivers into separate programs that any vendor can ship
on its own schedule, and over the following years every built-in driver was moved out. k3s's `local-path` provisioner,
written by Rancher, is one of the small ones. `ReadWriteOncePod` became stable in 1.29 (December 2023).

The lesson every operations team learns once, usually the hard way, is the one in this chapter: the default reclaim
policy of most dynamic classes is `Delete`. Databases go on `Retain`, and have backups (chapter 14) as well.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Redis runs on a `ReadWriteOnce` claim with a rolling update strategy. During an update on one node, what can happen?
:::
- [ ] Nothing: ReadWriteOnce allows only one pod to mount the volume
- [x] Two Redis pods mount the same volume for a moment, because ReadWriteOnce means one node, not one pod
- [ ] The update fails, because the volume is busy
:::explain
ReadWriteOnce limits nodes. On one node, the new pod mounts the disk while the old one still writes. `strategy:
Recreate` stops the old pod first.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A claim on `local-path` (reclaim policy Delete) is deleted after its pod is gone. What happens to the data?
:::
- [ ] It stays on the node until an admin removes it
- [x] The volume and its folder are deleted, with the data
- [ ] It moves to the next claim with the same name
:::explain
Delete means the volume's life ends with its claim. Retain keeps the volume (Released) for an admin to deal with.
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

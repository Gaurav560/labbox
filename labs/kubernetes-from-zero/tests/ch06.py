"""Chapter 6: Redis on a claim of its own (append-only, Recreate) that survives its pod, and the Retain class."""
import os
import time
import uuid

from common import Fail, from_file, get, kubectl, label_slip, need, pod_problem, pods_of, quantity, wait_rollout


def _redis_says_appendonly() -> bool:
    """Does the running Redis write its append-only file? The option may also come from a config file."""
    r = kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "config", "get", "appendonly")
    return r.stdout.split() == ["appendonly", "yes"]


def _named(path: str, kind: str, want: str, why: str) -> None:
    """The file is there and applied, and gives its object another name than the task: say so, in place of `apply it`."""
    try:
        names = [o["metadata"].get("name", "") for o in from_file(path) if o.get("kind") == kind]
    except Fail:
        return
    if names and want not in names:
        raise Fail(f"{os.path.relpath(path)} describes a {kind} named {names[0]}. The task names it {want}: {why}. Change the name, then apply the file.", expected=want, actual=names[0])


def persistent_cache(here: str) -> str:
    if get("pvc", "cache-data") is None:
        _named(os.path.join(here, "k8s/cache-data.yaml"), "PersistentVolumeClaim", "cache-data", "by this name the pod of Redis asks for it")
    pvc = need("pvc", "cache-data", how="Write k8s/cache-data.yaml and apply it.")
    again = (" A claim cannot be changed: delete it (`kubectl delete pvc cache-data -n busboard`), then apply the corrected file. If the deletion waits, a pod still uses the claim: delete the "
             "Deployment cache as well, then apply both files.")
    if pvc["spec"].get("storageClassName") != "local-path":
        raise Fail("cache-data should use the storage class local-path." + again, expected="local-path", actual=pvc["spec"].get("storageClassName"))
    size, modes = pvc["spec"].get("resources", {}).get("requests", {}).get("storage"), pvc["spec"].get("accessModes", [])
    if quantity(size) != quantity("256Mi"):
        raise Fail("cache-data should ask for 256 MiB, written 256Mi." + again, expected="256Mi", actual=size)
    if modes not in (["ReadWriteOnce"], ["ReadWriteOncePod"]):
        raise Fail("cache-data should be readable and writable from one node (the first row of the table of access modes)." + again, expected="one node, read and write", actual=modes)
    want = {"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/component": "cache"}
    if slip := label_slip(pvc["metadata"].get("labels"), want):
        raise Fail(f"The claim cache-data has the right size, class and access mode. One thing of the task is missing: it {slip}. (Labels are a part of a claim that may change: "
                   "correct k8s/cache-data.yaml, and apply it again.)", expected=want, actual=pvc["metadata"].get("labels") or "no labels")
    d = need("deployment", "cache")
    copies = d["spec"].get("replicas", 1)
    if copies != 1:
        raise Fail(f"The Deployment cache asks for {copies} copies. " + ("All of them would mount the one claim and write into the same file: two Redis must never share one disk." if copies else
                   "Bring Redis back: `kubectl scale deployment/cache -n busboard --replicas=1`."), expected="replicas: 1", actual=f"replicas: {copies}")
    if d["spec"].get("strategy", {}).get("type") != "Recreate":
        raise Fail("cache should use the Recreate strategy: with a rolling update, a second Redis mounts the same disk "
                   "while the first still writes to it.", expected="Recreate", actual=d["spec"].get("strategy", {}).get("type"))
    spec = d["spec"]["template"]["spec"]
    c = spec["containers"][0]
    words = " ".join(" ".join(c.get("command", []) + c.get("args", [])).split())
    if "--appendonly yes" not in words and ("appendonly" in words or not _redis_says_appendonly()):
        raise Fail("Redis should be started with --appendonly yes, so every change reaches the disk.",
                   expected="redis-server --appendonly yes", actual=words or "the image's default command")
    vol = next((v for v in spec.get("volumes", []) if v.get("persistentVolumeClaim", {}).get("claimName") == "cache-data"), None)
    mount = next((m for m in c.get("volumeMounts", []) if vol and m.get("name") == vol["name"]), None)
    if not vol:
        kinds = [f"a volume from the claim {v[k]['claimName']}" if k == "persistentVolumeClaim" else k for v in spec.get("volumes", []) for k in v if k != "name"]
        raise Fail("The pod of cache has no volume that comes from the claim cache-data.", expected="a volume from the claim cache-data", actual=", ".join(kinds) or "no volumes")
    if not mount or mount.get("mountPath", "").rstrip("/") != "/data":
        raise Fail("cache should mount the claim cache-data at /data.", expected="/data from cache-data", actual=c.get("volumeMounts"))
    for _ in range(40):  # the volume is made when the first pod starts
        phase = (get("pvc", "cache-data") or {}).get("status", {}).get("phase")
        if phase == "Bound":
            break
        time.sleep(1)
    else:
        raise Fail("cache-data is still not Bound: no pod uses it, or the pod cannot start. `kubectl get pods -n busboard` and "
                   "`kubectl describe pvc cache-data -n busboard` show which.", expected="Bound", actual=phase)
    wait_rollout("deployment", "cache")
    key, value = f"labbox:check:{uuid.uuid4().hex[:6]}", uuid.uuid4().hex
    for _ in range(10):
        r = kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "set", key, value)
        if r.returncode == 0 and r.stdout.strip() == "OK":
            break
        time.sleep(2)
    else:
        pods = pods_of("app.kubernetes.io/component=cache")
        raise Fail("Redis does not take a key: " + (pod_problem(pods[-1]) if pods else "there is no pod of cache") + ". "
                   "`kubectl logs -n busboard deploy/cache` shows what it says.", expected="OK", actual=(r.stdout or r.stderr).strip()[-200:])
    time.sleep(1.5)  # appendfsync everysec: give it a second to reach the disk
    kubectl("delete", "pod", "-n", "busboard", "-l", "app.kubernetes.io/component=cache", check=True)
    wait_rollout("deployment", "cache")
    for _ in range(20):
        r = kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "get", key)
        if r.returncode == 0 and r.stdout.strip():
            kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "del", key)
            if r.stdout.strip() != value:
                break
            return "Check wrote a key, deleted the Redis pod, and read the key back from the new pod: the data lives on the claim."
        time.sleep(1)
    folder = (kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "config", "get", "dir").stdout.split() or [""])[-1]
    elsewhere = folder.startswith("/") and folder != "/data" and not folder.startswith("/data/")
    raise Fail("Check wrote a key, deleted the Redis pod, and the new pod did not have it."
               + (f" Redis keeps its files in {folder}, and the claim is mounted at /data: take the option --dir out." if elsewhere else ""),
               expected="the key, from the new pod", actual="nothing" if not r.stdout.strip() else "another value")


def retain_class(here: str) -> str:
    sc = get("storageclass", "busboard-retain", ns=None)
    if sc is None:
        _named(os.path.join(here, "storageclass.yaml"), "StorageClass", "busboard-retain", "by this name chapter 7's database asks for it")
        raise Fail("There is no StorageClass busboard-retain yet. Fill storageclass.yaml and apply it.", expected="busboard-retain", actual="none")
    again = " A class cannot be changed: delete it (`kubectl delete storageclass busboard-retain`), then apply the corrected file."
    if sc.get("provisioner") != "rancher.io/local-path":
        raise Fail("busboard-retain should get its volumes from the same provisioner as local-path; no other one runs on this "
                   "cluster." + again, expected="the provisioner of local-path", actual=sc.get("provisioner"))
    if sc.get("reclaimPolicy") != "Retain":
        raise Fail("With this class, a deleted claim still takes its volume and its data along. Its reclaim policy should keep "
                   "them. (A class that says nothing gets Delete.)" + again, expected="volumes that stay", actual=sc.get("reclaimPolicy"))
    if sc.get("volumeBindingMode") != "WaitForFirstConsumer":
        raise Fail("busboard-retain makes its volumes at once. Like local-path, it should wait until a first pod needs the "
                   "volume, and make it on that pod's node." + again, expected="the volumeBindingMode of local-path",
                   actual=sc.get("volumeBindingMode"))
    if sc["metadata"].get("annotations", {}).get("storageclass.kubernetes.io/is-default-class") == "true":
        raise Fail("busboard-retain says that it is the default class, as local-path does. Then every claim that names no class "
                   "would get it, and nothing would be cleaned up any more. Take the annotation is-default-class out of the "
                   "file, delete the class and apply again.", expected="local-path as the only default", actual="two default classes")
    if slip := label_slip(sc["metadata"].get("labels"), {"app.kubernetes.io/part-of": "busboard"}):
        raise Fail(f"The class busboard-retain has the right rules. One thing of the task is missing: it {slip}. (Labels are a part of a class that may change: correct the file and apply it again.)",
                   expected="app.kubernetes.io/part-of: busboard", actual=sc["metadata"].get("labels") or "no labels")
    return "A class whose volumes outlive their claims: chapter 7 keeps Busboard's database on it."

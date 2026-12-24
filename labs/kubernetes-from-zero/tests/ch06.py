"""Chapter 6: Redis on a claim of its own (append-only, Recreate) that survives its pod, and the Retain class."""
import time
import uuid

from common import Fail, get, kubectl, need, pod_problem, pods_of, quantity, wait_rollout


def persistent_cache(here: str) -> str:
    pvc = need("pvc", "cache-data", how="Write k8s/cache-data.yaml and apply it.")
    if pvc["spec"].get("storageClassName") != "local-path":
        raise Fail("cache-data should use the storage class local-path. A claim cannot be changed: delete it, then apply the "
                   "corrected file.", expected="local-path", actual=pvc["spec"].get("storageClassName"))
    size, modes = pvc["spec"].get("resources", {}).get("requests", {}).get("storage"), pvc["spec"].get("accessModes", [])
    if quantity(size) != quantity("256Mi"):
        raise Fail("cache-data should ask for 256 MiB, written 256Mi. A claim cannot be changed: delete it, then apply the "
                   "corrected file.", expected="256Mi", actual=size)
    if modes not in (["ReadWriteOnce"], ["ReadWriteOncePod"]):
        raise Fail("cache-data should be readable and writable from one node (the first row of the table of access modes). A "
                   "claim cannot be changed: delete it, then apply the corrected file.", expected="one node, read and write", actual=modes)
    d = need("deployment", "cache")
    if d["spec"].get("strategy", {}).get("type") != "Recreate":
        raise Fail("cache should use the Recreate strategy: with a rolling update, a second Redis mounts the same disk "
                   "while the first still writes to it.", expected="Recreate", actual=d["spec"].get("strategy", {}).get("type"))
    spec = d["spec"]["template"]["spec"]
    c = spec["containers"][0]
    words = " ".join(c.get("command", []) + c.get("args", []))
    if "--appendonly yes" not in words:
        raise Fail("Redis should be started with --appendonly yes, so every change reaches the disk.",
                   expected="redis-server --appendonly yes", actual=words or "the image's default command")
    vol = next((v for v in spec.get("volumes", []) if v.get("persistentVolumeClaim", {}).get("claimName") == "cache-data"), None)
    mount = next((m for m in c.get("volumeMounts", []) if vol and m.get("name") == vol["name"]), None)
    if not vol or not mount or mount.get("mountPath") != "/data":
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
    raise Fail("Check wrote a key, deleted the Redis pod, and the new pod did not have it.", expected=value, actual=r.stdout.strip())


def retain_class(here: str) -> str:
    sc = get("storageclass", "busboard-retain", ns=None)
    if sc is None:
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
    return "A class whose volumes outlive their claims: chapter 7 keeps Busboard's database on it."

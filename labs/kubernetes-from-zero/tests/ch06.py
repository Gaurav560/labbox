"""Chapter 6: Redis on a claim of its own (append-only, Recreate) that survives its pod, and the Retain class."""
import time
import uuid

from common import Fail, get, is_ready, kubectl, need, pods_of, wait_rollout


def persistent_cache(here: str) -> str:
    pvc = need("pvc", "cache-data", how="Write k8s/cache-data.yaml and apply it.")
    if pvc["spec"].get("storageClassName") != "local-path":
        raise Fail("cache-data should use the storage class local-path.", expected="local-path", actual=pvc["spec"].get("storageClassName"))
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
    if (get("pvc", "cache-data") or {}).get("status", {}).get("phase") != "Bound":
        raise Fail("cache-data is not Bound yet: no pod uses it, or the pod cannot start.", expected="Bound")
    wait_rollout("deployment", "cache")
    key, value = f"labbox:check:{uuid.uuid4().hex[:6]}", uuid.uuid4().hex
    kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "set", key, value, check=True)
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
    want = {"provisioner": "rancher.io/local-path", "reclaimPolicy": "Retain", "volumeBindingMode": "WaitForFirstConsumer"}
    got = {k: sc.get(k) for k in want}
    if got != want:
        raise Fail("busboard-retain is not set up as asked.", expected=want, actual=got)
    return "A class whose volumes outlive their claims: chapter 7 keeps Busboard's database on it."

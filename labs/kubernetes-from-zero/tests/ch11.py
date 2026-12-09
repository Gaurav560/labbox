"""Chapter 11: requests and limits on every Busboard container, the namespace's defaults and quota, and the hog
resized in place after it was killed at its memory limit."""
from common import Fail, get, items, kubectl, need

NS11 = "ch11"


def _qty_mi(q: str) -> float:
    units = {"Ki": 1 / 1024, "Mi": 1, "Gi": 1024, "M": 1e6 / 2**20, "G": 1e9 / 2**20, "k": 1e3 / 2**20}
    for u, f in units.items():
        if q.endswith(u):
            return float(q[: -len(u)]) * f
    return float(q) / 2**20


def resources_everywhere(here: str) -> str:
    missing = []
    for pod in items("pods"):
        if pod["status"].get("phase") not in ("Running", "Pending") or pod["metadata"].get("deletionTimestamp"):
            continue
        if pod["metadata"].get("labels", {}).get("labbox.check") == "1":
            continue
        for c in pod["spec"]["containers"]:
            r = c.get("resources", {})
            if not r.get("requests", {}).get("cpu") or not r.get("requests", {}).get("memory") or not r.get("limits", {}).get("memory"):
                missing.append(f"{pod['metadata']['name']}/{c['name']}")
    if missing:
        raise Fail("Some running containers in busboard have no CPU and memory requests or no memory limit. Each needs all "
                   "three (a pod made before the change keeps its old settings: let the rollouts finish).",
                   expected="requests cpu+memory, limit memory", actual=missing)
    db = get("pod", "db-0")
    if not db or db["status"].get("qosClass") != "Guaranteed":
        raise Fail("db-0 should be Guaranteed: requests equal to limits for both CPU and memory.", expected="Guaranteed",
                   actual=(db or {}).get("status", {}).get("qosClass"))
    lr = need("limitrange", "busboard-defaults", how="Apply k8s/limits.yaml.")
    rq = need("resourcequota", "busboard-quota", how="Apply k8s/limits.yaml.")
    if not lr["spec"].get("limits"):
        raise Fail("busboard-defaults has no limits.")
    hard, used = rq.get("status", {}).get("hard", {}), rq.get("status", {}).get("used", {})
    for key in ("requests.cpu", "requests.memory", "limits.memory", "pods"):
        if key not in hard:
            raise Fail(f"busboard-quota should cap {key}.", expected=key, actual=sorted(hard))
    if _qty_mi(used.get("requests.memory", "0")) > _qty_mi(hard["requests.memory"]):
        raise Fail("busboard reserves more memory than its own quota allows.", expected=hard["requests.memory"], actual=used.get("requests.memory"))
    return f"Every container reserves what it needs and is capped; together they reserve {used.get('requests.memory')} of {hard['requests.memory']}."


def hog_resize(here: str) -> str:
    pod = get("pod", "hog", NS11)
    origin = get("configmap", "hog-origin", NS11)
    if pod is None or origin is None:
        raise Fail("There is no hog in the namespace ch11. Plant it again with `sh /lab/setup/11-resources.sh`.", expected="ch11/hog")
    if pod["metadata"]["uid"] != origin["data"].get("uid"):
        raise Fail("This is not the hog the setup planted: it was deleted and made again. The task is to resize the running "
                   "pod in place. Plant a fresh one with `sh /lab/setup/11-resources.sh` and resize it.", expected="the same pod")
    spec_limit = pod["spec"]["containers"][0].get("resources", {}).get("limits", {}).get("memory")
    st = pod["status"].get("containerStatuses", [{}])[0]
    applied = st.get("resources", {}).get("limits", {}).get("memory")
    if spec_limit != "256Mi":
        raise Fail("The hog's memory limit has not been resized to 256Mi.", expected="256Mi", actual=spec_limit)
    if applied != "256Mi":
        raise Fail("The resize was asked for but the kubelet has not applied it yet; wait a few seconds.", expected="256Mi applied", actual=applied)
    if st.get("lastState", {}).get("terminated", {}).get("reason") != "OOMKilled":
        raise Fail("The hog's last end should still show OOMKilled (it is the evidence of the old limit).",
                   actual=st.get("lastState"))
    if "running" in st.get("state", {}):
        r = kubectl("exec", "hog", "-n", NS11, "--", "cat", "/sys/fs/cgroup/memory.max")
        if r.stdout.strip() != "268435456":
            raise Fail("Inside the hog, memory.max does not show 256 MiB yet.", expected="268435456", actual=r.stdout.strip())
    return "Same pod, never recreated: its memory limit grew from 64 to 256 MiB while it ran."

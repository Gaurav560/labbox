"""Helpers for the Kubernetes course's checks: kubectl as JSON, throwaway probe pods, HTTP without the package proxy,
answer files, and kind failures that say what to look at."""
import difflib
import functools
import glob
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

NS = "busboard"


class Fail(Exception):
    def __init__(self, message: str, expected=None, actual=None):
        super().__init__(message)
        self.message, self.expected, self.actual = message, expected, actual


def kubectl(*args: str, timeout: int = 120, check: bool = False, stdin: str | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(["kubectl", *args], capture_output=True, text=True, timeout=timeout, input=stdin)
    if check and r.returncode != 0:
        raise Fail(f"`kubectl {' '.join(args)}` failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def get(kind: str, name: str, ns: str | None = NS) -> dict | None:
    """The object as JSON, or None when there is none."""
    r = kubectl("get", kind, name, *(["-n", ns] if ns else []), "-o", "json")
    return json.loads(r.stdout) if r.returncode == 0 else None


def items(kind: str, ns: str | None = NS, selector: str | None = None) -> list[dict]:
    args = ["get", kind, "-o", "json", *(["-n", ns] if ns else ["-A"]), *(["-l", selector] if selector else [])]
    r = kubectl(*args)
    return json.loads(r.stdout)["items"] if r.returncode == 0 else []


def endpoints(service: str, ns: str = NS) -> list[str]:
    """The ready pods behind a Service, as address:port."""
    out = []
    for s in items("endpointslices", ns, f"kubernetes.io/service-name={service}"):
        for e in s.get("endpoints") or []:
            if e.get("conditions", {}).get("ready"):
                out += [f"{a}:{p.get('port')}" for a in e.get("addresses", []) for p in s.get("ports") or []]
    return out


def label_slip(labels: dict | None, want: dict) -> str:
    """What is wrong with these labels, as the end of a sentence (`has ...`), or nothing: a missing name (and one that comes close), or another value."""
    labels = labels or {}
    for k, v in want.items():
        if k not in labels:
            near = [x for x in difflib.get_close_matches(k, labels, n=1, cutoff=0.8) if x not in want]
            return f"has no label {k}" + (f" (it has {near[0]}: is that a typing mistake?)" if near else "")
        if labels[k] != v:
            return f"has the label {k}={labels[k]}, and it should be {v}"
    return ""


def need(kind: str, name: str, ns: str | None = NS, how: str = "") -> dict:
    obj = get(kind, name, ns)
    if obj is None:
        where = f" in namespace {ns}" if ns else ""
        raise Fail(f"There is no {kind} named {name}{where} yet. {how}".strip(), expected=f"{kind}/{name}", actual="none")
    return obj


def pods_of(selector: str, ns: str = NS) -> list[dict]:
    return [p for p in items("pods", ns, selector) if not p["metadata"].get("deletionTimestamp")]


def is_ready(pod: dict) -> bool:
    return any(c["type"] == "Ready" and c["status"] == "True" for c in pod.get("status", {}).get("conditions", []))


def wait_rollout(kind: str, name: str, ns: str = NS, timeout: int = 120) -> None:
    r = kubectl("rollout", "status", f"{kind}/{name}", "-n", ns, f"--timeout={timeout}s", timeout=timeout + 15)
    if r.returncode != 0:
        labels = (get(kind, name, ns) or {}).get("spec", {}).get("selector", {}).get("matchLabels", {})
        pods = pods_of(",".join(f"{k}={v}" for k, v in labels.items()), ns) if labels else []
        stuck = sorted((p for p in pods if not is_ready(p)), key=lambda p: p["metadata"]["creationTimestamp"])
        why = f"its pod {stuck[-1]['metadata']['name']} is not ready ({pod_problem(stuck[-1])})" if stuck else (r.stderr or r.stdout).strip()[-250:]
        raise Fail(f"{kind} {name} did not finish rolling out within {timeout} s: {why}. "
                   f"Look at `kubectl get pods -n {ns}` and `kubectl describe` the pod that is not Ready.",
                   expected="every pod ready", actual=f"{len(pods) - len(stuck)} of {len(pods)} pods ready")


def last_words(pod: dict, container: str) -> str:
    """The last line that a container printed before it stopped, as ` Its last line: ...`, or nothing."""
    m = pod.get("metadata", {})
    for extra in (["--previous"], []):
        r = kubectl("logs", m.get("name", ""), "-n", m.get("namespace", NS), "-c", container, "--tail=1", *extra)
        if r.returncode == 0 and r.stdout.strip():
            return f". Its last line: {r.stdout.strip()[-200:]}"
    return ""


def pod_problem(pod: dict) -> str:
    """One line on why a pod is not ready: the waiting reason, the last exit, or its phase."""
    st = pod.get("status", {})
    for c in st.get("initContainerStatuses", []) + st.get("containerStatuses", []):
        w, t = c.get("state", {}).get("waiting"), c.get("lastState", {}).get("terminated")
        if w and w.get("reason") == "CrashLoopBackOff" and t:
            return (f"container {c['name']} starts and stops again and again, exit code {t.get('exitCode')} ({t.get('reason')})"
                    + last_words(pod, c["name"]))
        if w:
            return f"container {c['name']} is waiting: {w.get('reason')} {(w.get('message') or '')[:160]}".strip()
        ended = c.get("state", {}).get("terminated") or {}
        if ended.get("exitCode"):
            return f"container {c['name']} ended with exit code {ended['exitCode']} ({ended.get('reason')})" + last_words(pod, c["name"])
        if t and c.get("restartCount") and not c.get("ready"):
            return (f"container {c['name']} restarted {c['restartCount']} times, last exit code {t.get('exitCode')} ({t.get('reason')})"
                    + last_words(pod, c["name"]))
    for cond in st.get("conditions", []):
        if cond.get("status") == "False" and cond.get("message"):
            return f"{cond['type']}: {cond['message'][:160]}"
    return f"phase {st.get('phase')}"


def _create_probe(pod: dict, ns: str, wait: float = 45) -> None:
    """Create the pod. When the namespace's quota is full it waits: finished pods give their memory back after some seconds."""
    deadline = time.time() + wait
    while True:
        r = kubectl("create", "-f", "-", stdin=json.dumps(pod))
        said = (r.stderr or r.stdout).strip()
        if r.returncode == 0:
            return
        if "exceeded quota" not in said:
            raise Fail(f"Check could not start its small test pod in {ns}: {said[-300:]}")
        if time.time() >= deadline:
            raise Fail(f"The quota of the namespace {ns} is full, so Check cannot start its small test pod (32 MiB). `kubectl describe resourcequota -n {ns}` "
                       "shows what is used. Delete pods that you started for a try, or wait until the autoscaler has taken its extra copies away, and press "
                       "Check again.", expected="room for one small pod", actual=said[-200:])
        time.sleep(2)


def probe(cmd: list[str], ns: str = NS, labels: dict | None = None, timeout: int = 60, image: str = "busybox:1.37") -> tuple[int, str]:
    """Run cmd in a throwaway pod in ns (label labbox.check=1), wait for it to finish, and return its exit code and
    output. Not `kubectl run --rm -i`: that loses the output when the container exits before kubectl attaches."""
    name = f"labbox-check-{uuid.uuid4().hex[:6]}"
    pod = {"apiVersion": "v1", "kind": "Pod",
           "metadata": {"name": name, "namespace": ns, "labels": {"labbox.check": "1", **(labels or {})}},
           "spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
                    "securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}},
                    # Never ready: it wears a component's label, and must not get real requests from that component's Service.
                    "containers": [{"name": "probe", "image": image, "command": cmd,
                                    "readinessProbe": {"exec": {"command": ["false"]}, "periodSeconds": 600},
                                    "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
                                    "resources": {"requests": {"cpu": "10m", "memory": "16Mi"},
                                                  "limits": {"cpu": "200m", "memory": "32Mi" if image.startswith("busybox") else "64Mi"}}}]}}
    _create_probe(pod, ns)
    try:
        deadline = time.time() + timeout
        while time.time() < deadline:
            st = (get("pod", name, ns) or {}).get("status", {})
            term = next((c["state"]["terminated"] for c in st.get("containerStatuses", []) if "terminated" in c.get("state", {})), None)
            if term is not None:
                out = kubectl("logs", name, "-n", ns).stdout.strip()
                return term.get("exitCode", 1), out
            time.sleep(0.5)
        return 124, f"the check's probe pod did not finish within {timeout} s ({pod_problem(get('pod', name, ns) or {})})"
    finally:
        kubectl("delete", "pod", name, "-n", ns, "--ignore-not-found", "--wait=false")


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(url: str, timeout: float = 5, wait: float = 0, headers: dict | None = None) -> tuple[int, str]:
    """GET url straight (never through the package proxy). With wait, retries until it answers or wait seconds pass."""
    deadline = time.time() + wait
    while True:
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with _NO_PROXY.open(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", errors="replace")
        except OSError as e:
            if time.time() >= deadline:
                raise Fail(f"Nothing answered at {url} ({getattr(e, 'reason', e)}).", expected="an answer", actual="no answer")
            time.sleep(0.5)


def answers(path: str) -> dict:
    """A small answers file of `key: value` lines (comments with #). Values keep their text, quotes removed."""
    if not os.path.isfile(path):
        raise Fail(f"{os.path.basename(path)} is missing from the chapter's folder.")
    out = {}
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].rstrip()
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip("'\"")
    return out


def without_empty(x):
    """The same object without its empty fields: a line `annotations:` with nothing below it means the same as no such line."""
    if isinstance(x, dict):
        return {k: without_empty(v) for k, v in x.items() if v is not None}
    return [without_empty(v) for v in x] if isinstance(x, list) else x


def from_file(path: str) -> list[dict]:
    """The objects a manifest describes, read by kubectl itself (nothing is sent to the cluster to be stored)."""
    name = os.path.relpath(path)
    if not os.path.isfile(path):
        raise Fail(f"{name} is missing.", expected=name, actual="no such file")
    r = kubectl("create", "--dry-run=client", "-o", "json", "-f", path)
    if r.returncode != 0:
        raise Fail(f"kubectl cannot read {name}: {(r.stderr or r.stdout).strip()[-300:]}", expected="a valid manifest")
    out, text, dec = [], r.stdout.strip(), json.JSONDecoder()
    while text:
        obj, end = dec.raw_decode(text)
        out += without_empty(obj["items"] if obj.get("kind") == "List" else [obj])
        text = text[end:].strip()
    return out


UNITS = {"n": 1e-9, "u": 1e-6, "m": 1e-3, "": 1, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "Ki": 2**10, "Mi": 2**20, "Gi": 2**30, "Ti": 2**40}


def quantity(text) -> float | None:
    """A Kubernetes quantity as a number of cores or bytes (0.5 and 500m are equal, so are 256Mi and 268435456)."""
    m = re.fullmatch(r"([0-9.]+(?:[eE][+-]?[0-9]+)?)([A-Za-z]*)", str(text if text is not None else "").strip())
    return float(m.group(1)) * UNITS[m.group(2)] if m and m.group(2) in UNITS else None


def image_exists(ref: str) -> bool:
    return subprocess.run(["docker", "image", "inspect", ref], capture_output=True).returncode == 0


# ---------- what a chapter builds on ----------
# (the chapter that makes it, the object as `kubectl get -o name` prints it). Objects that a later chapter takes away on
# purpose are not here. setup/busboard.sh has the same list (lacking).
BASE = [(3, "deployment.apps/api"), (4, "service/api"), (4, "deployment.apps/cache"), (4, "service/cache"),
        (5, "deployment.apps/feed"), (5, "secret/feed-token"), (6, "persistentvolumeclaim/cache-data"),
        (7, "statefulset.apps/db"), (7, "secret/db-credentials"), (8, "configmap/web-config"), (8, "deployment.apps/web"), (8, "service/web"),
        (14, "cronjob.batch/db-backup"), (15, "gateway.gateway.networking.k8s.io/busboard"),
        (15, "httproute.gateway.networking.k8s.io/board")]
BUILDER = "/lab/setup/busboard.sh"


def cluster_problem() -> str:
    """A message when the cluster itself does not answer, or nothing."""
    r = kubectl("get", "--raw", "/readyz", timeout=60)
    if r.returncode == 0:
        return ""
    return ("The cluster's API server does not answer, so nothing can be checked. It starts together with this machine: "
            "wait half a minute, run `kubectl get nodes` until it says Ready, then press Check again. "
            f"(kubectl said: {(r.stderr or r.stdout).strip()[-200:]})")


def missing_base(number: int) -> str:
    """A message when chapter `number` builds on parts of Busboard that this cluster does not have, or nothing."""
    if number < 2:
        return ""
    rebuild = (f"`bash {BUILDER} {number}` builds Busboard as this chapter starts with it, in a few minutes"
               if os.path.isfile(BUILDER) else "Press Reset lab and open this chapter again: the page then builds it for you")
    there = set()
    kinds = "pods,deployments,statefulsets,services,secrets,configmaps,persistentvolumeclaims,cronjobs"
    for k in [kinds] + (["gateways,httproutes"] if number > 15 else []):
        there |= set(kubectl("get", k, "-n", NS, "-o", "name").stdout.split())
    if not any(n.startswith(("pod/", "deployment.apps/", "statefulset.apps/")) for n in there):
        return (f"There is no Busboard on this cluster: nothing runs in the namespace {NS}, and this chapter builds on it. "
                f"{rebuild}. Your files stay as they are.")
    gone = [(c, n) for c, n in BASE if c < number and n not in there]
    if not gone:
        return ""
    names = ", ".join(f"{n.split('.')[0].split('/')[0]}/{n.split('/')[1]} (chapter {c})" for c, n in gone[:4])
    more = f" and {len(gone) - 4} more" if len(gone) > 4 else ""
    return (f"This chapter builds on Busboard as the chapter before it left it, and the cluster has no {names}{more}. "
            "If you deleted it, or left that chapter's task open, apply that chapter's file. Or let the machine do it: "
            f"{rebuild}. That replaces what runs in the cluster; your files stay as they are.")


# ---------- a file that is saved and not applied ----------
# Files that a chapter loads with `kubectl create configmap --from-file`: (file, the ConfigMap's namespace, its name).
AS_CONFIGMAP = {"08-whole-board": [("default.conf", NS, "web-config")],
                "20-observability": [("prometheus/rules.yml", "monitoring", "prometheus-config"), ("prometheus/prometheus.yml", "monitoring", "prometheus-config")]}


def _differs(path: str) -> tuple[list[str], str]:
    """The objects of this manifest that the cluster has in another form (`kubectl diff`), and what kubectl says when it cannot read the file."""
    r = kubectl("diff", "-f", path, timeout=60)
    if r.returncode > 1:
        broken = [x for x in r.stderr.splitlines() if "error parsing" in x or "error converting YAML" in x]
        return [], broken[0].split("error: ", 1)[-1][:250] if broken else ""
    names = []
    for part in re.split(r"(?m)^diff -u -N ", r.stdout)[1:]:
        m = re.match(r"\S+/\S*?(?:^|[./])v\d+(?:(?:alpha|beta)\d+)?\.([A-Z]\w+)\.([^.\s]*)\.(\S+)", part)
        if not m or "\n@@ -0,0 " in part:      # an object that is not there at all is said by the check itself
            continue
        changed = {x[1:].strip().split(":")[0] for x in part.splitlines() if re.match(r"[-+](?![-+])", x)} - {"generation"}
        if changed == {"replicas"} and any(h["spec"]["scaleTargetRef"].get("name") == m.group(3) for h in items("hpa", m.group(2) or NS)):
            continue                          # the autoscaler decides about that number
        names.append(f"{m.group(1)} {m.group(3)}")
    return names, ""


@functools.lru_cache
def unapplied(here: str) -> str:
    """One more sentence for a task that failed, when the chapter's files and the cluster do not say the same: most often a file was saved and not applied."""
    files = sorted(glob.glob(os.path.join(here, "k8s", "*.yaml")) + glob.glob(os.path.join(here, "*.yaml")))
    try:
        with ThreadPoolExecutor(4) as pool:
            found = list(zip(files, pool.map(_differs, files)))
    except subprocess.TimeoutExpired:
        return ""
    for f, (_, broken) in found:
        if broken:
            return f" And kubectl cannot read your file {os.path.relpath(f, here)}, so it cannot have been applied as it is now: {broken}"
    other = [(n, os.path.relpath(f, here)) for f, (names, _) in found for n in names]
    for f, ns, name in AS_CONFIGMAP.get(os.path.basename(here), []):
        full, there = os.path.join(here, f), (get("configmap", name, ns) or {}).get("data", {}).get(os.path.basename(f))
        if os.path.isfile(full) and there is not None and open(full, encoding="utf-8").read().strip() != there.strip():
            other.append((f"ConfigMap {name}", f))
    if not other:
        return ""
    what = ", ".join(f"{n} is not what {f} says" for n, f in other[:3])
    it, ready = ("it", "Is the file saved and finished?") if len(other) == 1 else ("them", "Are the files saved and finished?")
    loaded = all(n.startswith("ConfigMap ") and not f.endswith(".yaml") for n, f in other)
    return (f" (Check looks at the cluster, and there {what}. {ready} Then " + (f"load {it} with the command of the task" if loaded else f"apply {it}")
            + ", and press Check again.)")

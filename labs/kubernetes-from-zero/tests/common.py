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


def chosen(selector: dict | None, labels: dict) -> bool:
    """Does this label selector (matchLabels, matchExpressions, or none at all) choose something with these labels?"""
    s = selector or {}
    tests = {"In": lambda k, v: labels.get(k) in v, "NotIn": lambda k, v: labels.get(k) not in v, "Exists": lambda k, v: k in labels, "DoesNotExist": lambda k, v: k not in labels}
    return (all(labels.get(k) == v for k, v in (s.get("matchLabels") or {}).items())
            and all(tests[e["operator"]](e["key"], e.get("values") or []) for e in s.get("matchExpressions") or []))


def need(kind: str, name: str, ns: str | None = NS, how: str = "") -> dict:
    obj = get(kind, name, ns)
    if obj is None:
        where = f" in namespace {ns}" if ns else ""
        astray = ns not in (None, "default") and get(kind, name, "default") is not None
        lost = (f" There is one in the namespace default, where this command or file put it. It belongs in {ns}: name the namespace with `-n {ns}`, or in the "
                f"file with the line `namespace: {ns}` under metadata. Then delete the one in default.") if astray else ""
        raise Fail(f"There is no {kind} named {name}{where} yet. {how}".strip() + lost, expected=f"{kind}/{name}", actual="one in the namespace default" if astray else "none")
    return obj


def pods_of(selector: str, ns: str = NS) -> list[dict]:
    return [p for p in items("pods", ns, selector) if not p["metadata"].get("deletionTimestamp")]


def is_ready(pod: dict) -> bool:
    return any(c["type"] == "Ready" and c["status"] == "True" for c in pod.get("status", {}).get("conditions", []))


def needs_a_person(pod: dict) -> str:
    """Why this pod will not get ready by waiting: an image or a setting that is not there, or a program that stops again and again. Or nothing."""
    st = pod.get("status", {})
    for c in st.get("initContainerStatuses", []) + st.get("containerStatuses", []):
        waiting = c.get("state", {}).get("waiting", {})
        why = waiting.get("reason", "")
        if why in ("ErrImageNeverPull", "InvalidImageName", "CreateContainerConfigError") or (why == "CrashLoopBackOff" and c.get("restartCount", 0) > 2):
            return f"{c['name']} {why}"
        if (c.get("state", {}).get("terminated") or {}).get("exitCode") and c.get("restartCount", 0) > 2:      # the same program, in the moment before its back-off
            return f"{c['name']} CrashLoopBackOff"
        if why in ("ErrImagePull", "ImagePullBackOff") and re.search(r"not found|does not exist|manifest unknown", waiting.get("message", "")):      # no registry has this image
            return f"{c['name']} has no image"
        if why in ("ContainerCreating", "PodInitializing") and pod.get("spec", {}).get("nodeName") and missing_mount(pod):
            return f"{c['name']} has nothing to mount"
    return ""


def settled(name: str, ns: str = NS, timeout: int = 90) -> dict | None:
    """The pod as soon as it is ready, or needs a person, or the time is up: a busy machine is no fault of the learner."""
    deadline, before = time.time() + timeout, ""
    while True:
        pod = get("pod", name, ns)
        if pod is None or is_ready(pod):
            return pod
        stuck = needs_a_person(pod)
        if (stuck and stuck == before) or time.time() >= deadline:
            return pod
        before = stuck
        time.sleep(4)


def _newest_pods(kind: str, obj: dict) -> list[dict]:
    """The pods of a Deployment or StatefulSet that were made from its template as it is now, without those of an older version."""
    ns, owner, hash_ = obj["metadata"]["namespace"], obj["metadata"]["uid"], None
    if kind == "deployment":
        sets = [r for r in items("replicasets", ns) if any(o["uid"] == owner for o in r["metadata"].get("ownerReferences", []))]
        owner = max(sets, key=lambda r: int(r["metadata"].get("annotations", {}).get("deployment.kubernetes.io/revision", 0)))["metadata"]["uid"] if sets else ""
    else:
        hash_ = obj.get("status", {}).get("updateRevision")
    return [p for p in items("pods", ns) if any(o["uid"] == owner for o in p["metadata"].get("ownerReferences", []))
            and hash_ in (None, p["metadata"].get("labels", {}).get("controller-revision-hash")) and not p["metadata"].get("deletionTimestamp")]


def _create_refused(kind: str, obj: dict) -> str:
    """Why the cluster refuses the new pods of this Deployment or StatefulSet, in its own words, or nothing."""
    m = obj["metadata"]
    if kind == "statefulset" and not _newest_pods(kind, obj):          # a StatefulSet has no condition for it, only an event
        r = kubectl("get", "events", "-n", m["namespace"], "--sort-by=.lastTimestamp", "-o", "json", "--field-selector",
                    f"involvedObject.kind=StatefulSet,involvedObject.name={m['name']},reason=FailedCreate")
        return next((e.get("message", "") for e in reversed(json.loads(r.stdout)["items"])), "") if r.returncode == 0 else ""
    return next((c.get("message", "") for c in obj.get("status", {}).get("conditions", []) if c["type"] == "ReplicaFailure" and c["status"] == "True"), "")


def _in_the_way(ns: str, refused: str) -> str:
    """A pod that waits for ever and fills the quota for all the others, as a sentence with the way out, or nothing."""
    m = re.search(r"limited: (requests|limits)\.(cpu|memory)=", refused)
    if "exceeded quota" not in refused or not m:
        return ""

    def asks(pod: dict) -> float:
        return sum(quantity((c.get("resources", {}).get(m.group(1)) or {}).get(m.group(2))) or 0 for c in pod["spec"]["containers"])
    waiting = [p for p in items("pods", ns) if p.get("status", {}).get("phase") == "Pending" and not p["spec"].get("nodeName") and not p["metadata"].get("deletionTimestamp") and asks(p)]
    if not waiting:
        return ""
    pod = max(waiting, key=asks)
    name, much = pod["metadata"]["name"], f"{asks(pod):g} CPU cores" if m.group(2) == "cpu" else f"{asks(pod) / 2**20:g} MiB of memory"
    return (f" One pod is in the way of all others: {name} asks for {much}, probably from an earlier version of a file. It waits for ever, and the quota counts it, too. Delete it "
            f"(`kubectl delete pod {name} -n {ns}`), then start the others again: `kubectl rollout restart deployment -n {ns}`.")


def _blocked(ns: str) -> str:
    """The way out when a pod that waits for ever fills the quota, whichever part of the application the cluster refuses because of it. Or nothing."""
    parts = [("deployment", o) for o in items("deployments", ns)] + [("statefulset", o) for o in items("statefulsets", ns)]
    return next(filter(None, (_in_the_way(ns, _create_refused(kind, o)) for kind, o in parts)), "")


def wait_rollout(kind: str, name: str, ns: str = NS, timeout: int = 120) -> None:
    """Wait until every pod is a new one and ready. It gives up early only when a new pod waits for a person and not for time."""
    start, overdue, before = time.time(), 0.0, []
    while True:
        r = kubectl("rollout", "status", f"{kind}/{name}", "-n", ns, f"--timeout={max(1, min(10, int(start + timeout - time.time())))}s", timeout=60)
        if r.returncode == 0:
            return
        obj, now = get(kind, name, ns), time.time()
        if obj is None or "only available for" in r.stderr or now - start >= timeout:
            break
        if "progress deadline" in r.stderr:      # the cluster has given up counting, and still goes on: a busy machine gets a little more time
            overdue = overdue or now
            if now - overdue > 30:
                break
            time.sleep(3)
        said = _create_refused(kind, obj)
        before = [*before[-2:], next(filter(None, map(needs_a_person, _newest_pods(kind, obj))), "") or _blocked(ns) or ("not allowed" if "violates PodSecurity" in said else "")]
        if len(before) == 3 and before[0] and len(set(before)) == 1:
            break
    labels = (obj or {}).get("spec", {}).get("selector", {}).get("matchLabels", {})
    pods = (_newest_pods(kind, obj) if obj else []) or (pods_of(",".join(f"{k}={v}" for k, v in labels.items()), ns) if labels else [])
    stuck = sorted((p for p in pods if not is_ready(p)), key=lambda p: p["metadata"]["creationTimestamp"])
    refused = _create_refused(kind, obj) if obj else ""
    why = (f"the cluster refuses its new pods ({refused[:300]})" if refused else
           f"its pod {stuck[-1]['metadata']['name']} is not ready ({pod_problem(stuck[-1])})" if stuck else (r.stderr or r.stdout).strip()[-250:])
    raise Fail(f"{kind} {name} did not finish rolling out within {round(time.time() - start)} s: {why}."
               + (_blocked(ns) or f" Look at `kubectl get pods -n {ns}` and `kubectl describe` the pod that is not Ready."),
               expected="every pod ready", actual=f"{len(pods) - len(stuck)} of {len(pods)} pods ready")


def last_words(pod: dict, container: str) -> str:
    """The last line that a container printed before it stopped, as ` Its last line: ...`, or nothing."""
    m = pod.get("metadata", {})
    for extra in (["--previous"], []):
        r = kubectl("logs", m.get("name", ""), "-n", m.get("namespace", NS), "-c", container, "--tail=1", *extra)
        if r.returncode == 0 and r.stdout.strip() and not r.stdout.startswith("unable to retrieve container logs"):  # that line is kubectl's own: the old container is gone
            return f". Its last line: {r.stdout.strip()[-200:]}"
    return ""


def missing_mount(pod: dict) -> str:
    """The Secret or ConfigMap that a volume of this pod is made from and that is not there, or nothing."""
    m = re.search(r'(secret|configmap) "([^"]+)" not found', _last_event(pod, "FailedMount"))
    return f"{m.group(1)} {m.group(2)}" if m and get(m.group(1), m.group(2), pod["metadata"].get("namespace", NS)) is None else ""


def probe_says(pod: dict) -> str:
    """What the kubelet wrote down when a probe of this pod failed last, or nothing."""
    return _last_event(pod, "Unhealthy")


def _last_event(pod: dict, reason: str) -> str:
    """The text of the last event of this kind about the pod, or nothing."""
    m = pod.get("metadata", {})
    r = kubectl("get", "events", "-n", m.get("namespace", NS), "--field-selector", f"involvedObject.kind=Pod,involvedObject.name={m.get('name', '')},reason={reason}",
                "--sort-by=.lastTimestamp", "-o", "json")
    said = [e.get("message", "").strip() for e in json.loads(r.stdout)["items"]] if r.returncode == 0 else []
    return " ".join(said[-1].split())[:200] if said and said[-1] else ""


def pod_problem(pod: dict) -> str:
    """One line on why a pod is not ready: the waiting reason, the last exit, or its phase."""
    st = pod.get("status", {})
    for c in st.get("initContainerStatuses", []) + st.get("containerStatuses", []):
        w, t = c.get("state", {}).get("waiting"), c.get("lastState", {}).get("terminated")
        if w and w.get("reason") == "CrashLoopBackOff" and t:
            return (f"container {c['name']} starts and stops again and again, exit code {t.get('exitCode')} ({t.get('reason')})"
                    + last_words(pod, c["name"]))
        if w and w.get("reason") == "ErrImageNeverPull":
            return (f"container {c['name']} is waiting: ErrImageNeverPull. This machine's Docker has no image {c.get('image')}: either it was never built, or the name in the "
                    "manifest is another one. `docker images` lists what there is")
        if w and w.get("reason") in ("ContainerCreating", "PodInitializing") and (gone := missing_mount(pod)):
            return f"container {c['name']} cannot start: a volume of its pod is made from the {gone}, and the namespace {pod['metadata'].get('namespace', NS)} has none of that name"
        if w:
            return f"container {c['name']} is waiting: {w.get('reason')} {(w.get('message') or '')[:160]}".strip()
        ended = c.get("state", {}).get("terminated") or {}
        if ended.get("exitCode"):
            return f"container {c['name']} ended with exit code {ended['exitCode']} ({ended.get('reason')})" + last_words(pod, c["name"])
        if t and c.get("restartCount") and not c.get("ready"):
            return (f"container {c['name']} restarted {c['restartCount']} times, last exit code {t.get('exitCode')} ({t.get('reason')})"
                    + last_words(pod, c["name"]))
    asleep = next((c["name"] for c in st.get("containerStatuses", []) if "running" in c.get("state", {}) and not c.get("ready")), "")
    if asleep and (said := probe_says(pod)):
        return f"container {asleep} runs, but its probe does not pass: {said}"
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
        raise Fail(f"There is no file {os.path.basename(path)} in the folder {os.path.basename(os.path.dirname(path))} any more. Make one with this name, and write "
                   "one line for each answer: its name, a colon and the value, as the task shows them.", expected=os.path.basename(path), actual="no such file")
    out = {}
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].rstrip()
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip("'\"`")
    return out


def without_empty(x):
    """The same object without its empty fields: a line `annotations:` with nothing below it means the same as no such line."""
    if isinstance(x, dict):
        return {k: without_empty(v) for k, v in x.items() if v is not None}
    return [without_empty(v) for v in x] if isinstance(x, list) else x


# What kubectl says about a file that is no YAML, and what it usually means.
YAML_SAYS = {"mapping values are not allowed": "a line there is indented by a space too many, or a text has a colon in it and no quotes around it",
             "cannot start any token": "there is a tab in that line (YAML wants spaces), or a text begins with a character such as @ and has no quotes",
             "found a tab character": "YAML wants spaces, and never a tab, at the beginning of a line",
             "could not find expected ':'": "the line above it has no colon with a space behind it",
             "did not find expected": "that line, or the one next to it, is not indented like its neighbours",
             "unexpected end of stream": "a quote is opened somewhere and never closed"}


def yaml_tip(said: str, path: str) -> str:
    """One more sentence for a file that kubectl cannot read, or nothing."""
    tip = next((t for words, t in YAML_SAYS.items() if words in said), "")
    several = tip and os.path.isfile(path) and "\n---" in open(path, encoding="utf-8").read()
    return f" (That usually means: {tip}.{' The count of lines begins anew after each line ---.' if several else ''})" if tip else ""


def from_file(path: str) -> list[dict]:
    """The objects a manifest describes, read by kubectl itself (nothing is sent to the cluster to be stored)."""
    name = os.path.relpath(path)
    if not os.path.isfile(path):
        raise Fail(f"{name} is missing.", expected=name, actual="no such file")
    r = kubectl("create", "--dry-run=client", "-o", "json", "-f", path)
    if r.returncode != 0:
        said = (r.stderr or r.stdout).strip()
        raise Fail(f"kubectl cannot read {name}: {said[-300:]}{yaml_tip(said, path)}", expected="a valid manifest", actual="a file that is not read")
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


def image_name(ref: str | None) -> str:
    """An image's name in its short form: docker.io/library/busboard-api:1.1.0 is busboard-api:1.1.0."""
    return re.sub(r"^(?:(?:index\.)?docker\.io/)?(?:library/)?", "", ref or "")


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
# Files beside those of a task that only show something (some are wrong on purpose, one must not be applied again): never advise to apply them.
SHOWN_ONLY = {"clock.yaml", "pull-always.yaml", "config-watch.yaml", "logbook.yaml", "scratch-claim.yaml", "greedy.yaml", "hog.yaml", "spin.yaml", "load.yaml"}
# Files that belong to one task of their chapter (their TODO names it): the other task of the chapter does not speak about them.
ONE_TASK = {"02-inside-a-pod": {"k8s/feed-proto.yaml": "feed_pod", "k8s/seed-once.yaml": "sidecar_job"},
            "04-services-dns": {"k8s/api-service.yaml": "api_service", "k8s/api-preview.yaml": "cache_and_preview", "k8s/cache.yaml": "cache_and_preview"},
            "05-config-secrets": {"k8s/api.yaml": "api_config", "k8s/feed.yaml": "feed_secret"},
            "06-storage": {"k8s/cache-data.yaml": "persistent_cache", "k8s/cache.yaml": "persistent_cache", "storageclass.yaml": "retain_class"},
            "07-postgres": {"k8s/db.yaml": "db_statefulset", "k8s/migrate.yaml": "migrate_job"}, "08-whole-board": {"default.conf": "web_config"},
            "09-probes": {"k8s/api.yaml": "api_probes", "k8s/db.yaml": "outage_drill", "k8s/web.yaml": "outage_drill"},
            "12-rolling-updates": {"k8s/api.yaml": "zero_downtime_update"}, "14-backups": {"k8s/db-backup.yaml": "cron_backup", "k8s/restore.yaml": "restore_drill"},
            "15-gateway": {"k8s/gateway.yaml": "gateway_route"},
            "16-rbac": {"k8s/deployer.yaml": "deployer_role", "k8s/dispatcher.yaml": "dispatcher_no_tokens", "k8s/default-sa.yaml": "dispatcher_no_tokens"},
            "17-pod-security": {"guardrails.yaml": "guardrails", **{f"k8s/{f}.yaml": "restricted_namespace" for f in ("api", "api-canary", "cache", "db", "db-backup", "feed", "migrate", "namespace", "restore", "web")}},
            "18-network-policy": {"k8s/00-default-deny.yaml": "policies_in_place", "k8s/01-dns.yaml": "policies_in_place", "k8s/cache.yaml": "connection_matrix", "k8s/db.yaml": "connection_matrix"},
            "19-disruptions": {"k8s/pdb.yaml": "disruption_budgets", "k8s/db.yaml": "scheduling", "k8s/priority.yaml": "scheduling"},
            "20-observability": {"k8s/api.yaml": "prometheus_scraping", "k8s/api-policy.yaml": "prometheus_scraping", "prometheus/rules.yml": "alert_rules"},
            "23-operator": {"k8s/crd.yaml": "busroute_crd", "k8s/operator.yaml": "route_operator"}}
# What the API server says when an object that is there cannot be turned into what the file says.
FIXED = re.compile(r"field is immutable|may not change once set|may not change fields other than|may not add or remove containers|is immutable after creation|for fields other than")
NAMESPACE_FIRST = "Make the namespace first, then apply the file again."


def _twice(path: str) -> tuple[str, int, int, int] | None:
    """The first entry that stands twice in one place of a manifest, with its two lines and its indent. YAML keeps the last one only, and kubectl says nothing."""
    levels: dict[int, dict[str, int]] = {}
    block = None                                                  # the indent of a key whose text (| or >) goes on below it
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        text = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        if not text or text.startswith("#") or (block is not None and indent > block):
            continue
        block = None
        if text == "---":
            levels = {}
            continue
        levels = {i: keys for i, keys in levels.items() if i <= indent}
        while text.startswith("- "):                              # an item of a list begins a mapping of its own
            rest = text[1:].lstrip()
            indent += len(text) - len(rest)
            text, levels[indent] = rest, {}
        m = re.match(r"""["']?([\w./-]+)["']?:(?:\s+(.*))?$""", text)
        if not m:
            continue
        keys = levels.setdefault(indent, {})
        if m.group(1) in keys:
            return m.group(1), keys[m.group(1)], n, indent
        keys[m.group(1)] = n
        if re.match(r"[|>][-+0-9]*\s*(#.*)?$", m.group(2) or ""):
            block = indent
    return None


def _refused(said: str, file: str, path: str = "") -> str:
    """Why this file cannot have been applied as it is now, as a sentence, from what `kubectl diff` said on stderr. Or nothing."""
    broken = [x for x in said.splitlines() if ("error parsing" in x or "error converting YAML" in x or "unable to decode" in x) and "cannot unmarshal" not in x]
    if broken:
        return f"kubectl cannot read your file {file}, so it cannot have been applied as it is now: {broken[0].split('error: ', 1)[-1][:250]}{yaml_tip(broken[0], path)}"
    if missing := re.search(r'namespaces "([^"]+)" not found', said):
        if missing.group(1) not in (NS, "monitoring"):          # left from an example, or misspelt
            return (f"your file {file} asks for the namespace {missing.group(1)}, and this cluster has none of that name, so it cannot have been applied. Everything of Busboard lives in "
                    f"{NS}: correct the line `namespace:` under metadata.")
        return f"your file {file} asks for the namespace {missing.group(1)}, and there is none yet. {NAMESPACE_FIRST}"
    why = sorted(set(re.findall(r'(?:unknown|duplicate) field "[^"]+"', said)))      # diff only warns about these, and apply refuses them
    if why and why[-1].startswith("unknown"):
        why[-1] += " (there is no field of this name in this place: compare the spelling and the indent)"
    m = re.search(r'^The (\w+) "([^"]+)" is invalid:(.*)', said.split("\n@@")[0], re.S | re.M)
    if m and not why:
        points = [p for p in re.findall(r"^\* (.*)", m.group(3), re.M) if not p.startswith("<nil>")] or [m.group(3)]      # <nil>: only says that more rules wait behind these
        why = [p + (" (in quotes it counts as the name of a port: write the number without them)" if re.search(r'"\d+": must contain at least one letter', p) else
                    " (a port's name has small letters only)" if "must contain at least one letter" in p else "") for p in points if not FIXED.search(p)]
        if not why:
            parts = ", ".join(dict.fromkeys(p.strip().split(":")[0] for p in points))[:120]
            return (f"the {m.group(1)} {m.group(2)} that is in the cluster cannot be turned into what your file {file} says: that part ({parts}) is fixed when it is made, and "
                    "`kubectl apply` is refused. " + ("Deleting a claim deletes its data, too, so compare the two first: `kubectl get pvc -o yaml`."
                                                      if m.group(1) == "PersistentVolumeClaim" else "If the file is right there, delete the old one, then apply the file again."))
    if not why and ("quantities must match" in said or "unable to parse quantity's suffix" in said):      # 16MB, and 16mi
        why = ["one of its amounts has no unit that Kubernetes knows. 256Mi is 256 MiB, 1Gi is one GiB, 500m is half a CPU core: written without a space, and with these capitals"]
    if not why and (line := next((x for x in said.splitlines() if re.search(r"cannot unmarshal|no matches for kind|is forbidden:", x)), "")):
        why = [re.sub(r'^.*?(?:\): |error: )(?:error when creating "[^"]*": )?', "", line)]
        if m := re.search(r'no matches for kind "[^"]+" in version "[^"]+"', line):
            why = [m.group(0) + " (kind and apiVersion have to fit together, letter by letter and with their capitals: `kubectl api-resources` lists them)"]
        if kinds := re.search(r"cannot unmarshal (\w+) into Go struct field \w+\.(\S+) of type (\S+)", why[0]):
            got, field, wanted = kinds.groups()
            field = re.sub(r"\.[A-Z]\w*(?=\.)", "", field)          # a name from the inside of Kubernetes, which no manifest has: volumes.VolumeSource.configMap
            tip = ("a text is wanted here: put the value in quotes" if wanted == "string" and got in ("number", "bool") else
                   "each line below it should be a name and one text, and one of them has lines of its own below it: that is one level too many" if wanted == "string" and got == "object" else "true or false is wanted here, without quotes" if wanted == "bool" else
                   "a number alone is wanted here, without quotes, a unit or a sign such as %" if wanted.startswith("int") and got == "string" else
                   "a list is wanted here: each of its entries begins with a dash" if wanted.startswith("[]") else "there is no list here: take the dash away" if got == "array" else
                   "one word or number stands here, and a block of lines below it is wanted (`kubectl explain` shows their names)" if got in ("string", "number", "bool") and "." in wanted else "")
            why = [f"the field {field}: {tip}"] if tip else why
    return f"the cluster refuses your file {file}, so it cannot have been applied as it is now: {' '.join('; '.join(why).split())[:300]}" if why else ""


def _differs(path: str, file: str) -> tuple[list[str], str]:
    """The objects of this manifest that the cluster has in another form (`kubectl diff`), and why the file cannot have been applied, if that is so."""
    r = kubectl("diff", "-f", path, timeout=60)
    said = r.stderr
    if "The request is invalid: patch" in said:          # a value of the wrong type in an object that exists: only a create says which one
        said = kubectl("create", "--dry-run=server", "-f", path, timeout=60).stderr
    refused = _refused(said, file, path)
    if refused or r.returncode > 1:
        return [], refused
    names = []
    for part in re.split(r"(?m)^diff -u -N ", r.stdout)[1:]:
        m = re.match(r"\S+/\S*?(?:^|[./])v\d+(?:(?:alpha|beta)\d+)?\.([A-Z]\w+)\.([^.\s]*)\.(\S+)", part)
        if not m or "\n@@ -0,0 " in part:      # an object that is not there at all is said by the check itself
            continue
        changed = {x[1:].strip().split(":")[0] for x in part.splitlines() if re.match(r"[-+](?![-+])", x)} - {"generation"}
        if not changed:                       # only the generation would move: the file says the same, with an empty list or a default written out
            continue
        if changed == {"replicas"} and any(h["spec"]["scaleTargetRef"].get("name") == m.group(3) for h in items("hpa", m.group(2) or NS)):
            continue                          # the autoscaler decides about that number
        names.append(f"{m.group(1)} {m.group(3)}")
    return names, ""


@functools.lru_cache
def _compared(here: str) -> list[tuple[str, tuple[list[str], str]]]:
    """Every manifest of the chapter's tasks, with what _differs says about it."""
    files = sorted(f for f in glob.glob(os.path.join(here, "k8s", "*.y*ml")) + glob.glob(os.path.join(here, "*.y*ml")) if os.path.basename(f) not in SHOWN_ONLY)
    try:
        with ThreadPoolExecutor(4) as pool:
            return list(zip(files, pool.map(lambda f: _differs(f, os.path.relpath(f, here)), files)))
    except subprocess.TimeoutExpired:
        return []


def unapplied(here: str, task: str = "", only_refused: bool = False) -> str:
    """One more sentence for a task that failed, when the chapter's files and the cluster do not say the same: a file was saved and not applied, or the cluster
    refuses it. With only_refused just the second, for a message that advises to apply the file already."""
    owner = ONE_TASK.get(os.path.basename(here), {})
    found = [(f, what) for f, what in _compared(here) if owner.get(os.path.relpath(f, here), task) == task]
    for f, _ in found:
        double = _twice(f)
        if double and double[0] in ("apiVersion", "kind", "metadata", "spec") and double[3] == 0:
            return (f" (Look at {os.path.relpath(f, here)}: from line {double[2]} on, a second object begins, and the line `---` that has to stand between two objects is missing. So kubectl "
                    "reads the two as one, and most of the first one is lost. Add the line, and apply the file.)")
        if double:
            return (f" (Look at {os.path.relpath(f, here)}: `{double[0]}` stands there twice in the same place, in the lines {double[1]} and {double[2]}. Only the last one counts, "
                    "and kubectl says nothing about it. Take away the one that you do not mean, and apply the file.)")
    for _, (_, refused) in found:
        if refused and not (only_refused and refused.endswith(NAMESPACE_FIRST)):
            return f" And {refused}"
    if only_refused:
        return ""
    other = [(n, os.path.relpath(f, here)) for f, (names, _) in found for n in names]
    for f, ns, name in AS_CONFIGMAP.get(os.path.basename(here), []):
        if owner.get(f, task) != task:
            continue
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

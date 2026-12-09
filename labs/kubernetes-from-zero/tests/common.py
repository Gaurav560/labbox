"""Helpers for the Kubernetes course's checks: kubectl as JSON, throwaway probe pods, HTTP without the package proxy,
answer files, and kind failures that say what to look at."""
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid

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
        raise Fail(f"{kind} {name} did not finish rolling out within {timeout} s: {(r.stderr or r.stdout).strip()[-250:]} "
                   f"Look at `kubectl get pods -n {ns}` and `kubectl describe` the pod that is not Ready.")


def pod_problem(pod: dict) -> str:
    """One line on why a pod is not ready: the waiting reason, the last exit, or its phase."""
    st = pod.get("status", {})
    for c in st.get("initContainerStatuses", []) + st.get("containerStatuses", []):
        w = c.get("state", {}).get("waiting")
        if w:
            return f"container {c['name']} is waiting: {w.get('reason')} {(w.get('message') or '')[:160]}".strip()
        t = c.get("lastState", {}).get("terminated")
        if t and c.get("restartCount"):
            return f"container {c['name']} restarted {c['restartCount']} times, last exit code {t.get('exitCode')} ({t.get('reason')})"
    for cond in st.get("conditions", []):
        if cond.get("status") == "False" and cond.get("message"):
            return f"{cond['type']}: {cond['message'][:160]}"
    return f"phase {st.get('phase')}"


def probe(cmd: list[str], ns: str = NS, labels: dict | None = None, timeout: int = 60, image: str = "busybox:1.37") -> tuple[int, str]:
    """Run cmd in a throwaway pod in ns (label labbox.check=1), wait for it to finish, and return its exit code and
    output. Not `kubectl run --rm -i`: that loses the output when the container exits before kubectl attaches."""
    name = f"labbox-check-{uuid.uuid4().hex[:6]}"
    pod = {"apiVersion": "v1", "kind": "Pod",
           "metadata": {"name": name, "namespace": ns, "labels": {"labbox.check": "1", **(labels or {})}},
           "spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
                    "securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}},
                    "containers": [{"name": "probe", "image": image, "command": cmd,
                                    "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
                                    "resources": {"requests": {"cpu": "10m", "memory": "16Mi"},
                                                  "limits": {"cpu": "200m", "memory": "64Mi"}}}]}}
    kubectl("apply", "-f", "-", stdin=json.dumps(pod), check=True)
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


def image_exists(ref: str) -> bool:
    return subprocess.run(["docker", "image", "inspect", ref], capture_output=True).returncode == 0

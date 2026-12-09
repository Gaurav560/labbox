"""Chapter 9: the API's startup, readiness and liveness probes, and a database outage that must not restart it."""
import time

from common import Fail, kubectl, need, pods_of, wait_rollout

SEL = "app.kubernetes.io/component=api"


def _probe_path(p: dict | None) -> str | None:
    return (p or {}).get("httpGet", {}).get("path")


def api_probes(here: str) -> str:
    c = need("deployment", "api")["spec"]["template"]["spec"]["containers"][0]
    start, ready, live = c.get("startupProbe"), c.get("readinessProbe"), c.get("livenessProbe")
    if not start:
        raise Fail("The api container has no startupProbe.", expected="startupProbe on /health")
    if _probe_path(ready) != "/health/ready":
        raise Fail("The readiness probe should ask /health/ready: can this copy serve requests right now?",
                   expected="/health/ready", actual=_probe_path(ready) or "no readinessProbe")
    if not live:
        raise Fail("The api container has no livenessProbe.", expected="livenessProbe on /health")
    if _probe_path(live) in ("/health/ready", None):
        raise Fail("The liveness probe must not depend on the database: when Postgres is down, every API pod would be "
                   "restarted in a loop, though restarting cannot fix Postgres.", expected="/health",
                   actual=_probe_path(live) or "not an HTTP probe")
    budget = live.get("periodSeconds", 10) * live.get("failureThreshold", 3)
    if budget < 20:
        raise Fail(f"The liveness probe gives up after {budget} s of failures; a slow moment (a long garbage collection, "
                   "a busy node) would restart a healthy API. Allow at least 20 s.", expected=">= 20 s", actual=f"{budget} s")
    wait_rollout("deployment", "api")
    return "Started, ready and alive are three questions now, and liveness asks only about the process."


def _restarts() -> dict:
    return {p["metadata"]["name"]: sum(s.get("restartCount", 0) for s in p["status"].get("containerStatuses", []))
            for p in pods_of(SEL)}


def _ready_api() -> int:
    d = need("deployment", "api")
    return d.get("status", {}).get("readyReplicas", 0)


def outage_drill(here: str) -> str:
    c = need("deployment", "api")["spec"]["template"]["spec"]["containers"][0]
    if not c.get("readinessProbe") or not c.get("livenessProbe"):
        raise Fail("The drill tests the API's probes, and it has none yet (with no probes at all, nothing is restarted, "
                   "but nothing is taken out of service either). Finish the first task, then press Check again.",
                   expected="readiness and liveness probes")
    wait_rollout("deployment", "api")
    before = _restarts()
    want = need("deployment", "api")["spec"].get("replicas", 1)
    kubectl("scale", "statefulset/db", "-n", "busboard", "--replicas=0", check=True)
    try:
        went_unready = False
        for _ in range(40):
            time.sleep(1)
            if _ready_api() == 0:
                went_unready = True
                break
        time.sleep(15)
        during = _restarts()
    finally:
        kubectl("scale", "statefulset/db", "-n", "busboard", "--replicas=1", check=True)
    wait_rollout("statefulset", "db", timeout=120)
    for _ in range(90):
        if _ready_api() >= want:
            break
        time.sleep(1)
    else:
        raise Fail("Check stopped Postgres for a while and started it again; the API did not become ready again within "
                   "90 s.", expected=f"{want} ready", actual=_ready_api())
    after = _restarts()
    restarted = {n: after[n] - before[n] for n in before if n in after and after[n] > before[n]}
    if restarted or set(after) != set(before):
        raise Fail("While Postgres was down, Kubernetes restarted (or replaced) API pods. Restarting cannot fix a missing "
                   "database: the liveness probe must not depend on it.", expected="no restarts", actual=restarted or "pods replaced")
    note = "went NotReady (out of the Service), " if went_unready else ""
    return f"Postgres was down for a while: the API {note}never restarted, and came back by itself when Postgres did."

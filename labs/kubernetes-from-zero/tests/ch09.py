"""Chapter 9: the API's startup, readiness and liveness probes, and a database outage that must not restart it."""
import time

from common import Fail, kubectl, need, pods_of, wait_rollout

SEL = "app.kubernetes.io/component=api"


def _probe_path(p: dict | None) -> str | None:
    return (p or {}).get("httpGet", {}).get("path")


def api_probes(here: str) -> str:
    c = need("deployment", "api")["spec"]["template"]["spec"]["containers"][0]
    start, ready, live = c.get("startupProbe"), c.get("readinessProbe"), c.get("livenessProbe")
    spelled = [k for k in c if k.lower().endswith("probe") and k not in ("startupProbe", "readinessProbe", "livenessProbe")]
    if not start:
        raise Fail("The api container has no startupProbe.", expected="three probes", actual=[k for k in ("readinessProbe", "livenessProbe") if c.get(k)] + spelled or "none")
    if not ready:
        raise Fail("The api container has no readinessProbe.", expected="three probes", actual="startupProbe" + (", livenessProbe" if live else ""))
    if not live:
        raise Fail("The api container has no livenessProbe.", expected="three probes", actual="startupProbe, readinessProbe")
    for name, p in (("startup", start), ("readiness", ready), ("liveness", live)):
        if _probe_path(p) is None:
            raise Fail(f"The {name} probe should ask over HTTP: an httpGet with a path and a port. (A port that accepts connections "
                       "says little about the program behind it.)", expected="httpGet", actual=[k for k in p if k in ("tcpSocket", "exec", "grpc")])
        if str(p["httpGet"].get("port")) not in ("8080", "http"):
            raise Fail(f"The {name} probe should ask port 8080, where the API listens.", expected=8080, actual=p["httpGet"].get("port"))
    if _probe_path(live) != "/health":
        raise Fail("The liveness probe must not depend on the database: when Postgres is down, every API pod would be "
                   "restarted in a loop, though restarting cannot fix Postgres. One of the API's paths asks only about the "
                   "process itself.", expected="a path that never asks the database", actual=_probe_path(live))
    if _probe_path(ready) != "/health/ready":
        raise Fail("The readiness probe should ask whether this copy can serve right now, with Postgres and Redis. The path it "
                   "asks says only that the process is there.", expected="the path that tests the dependencies", actual=_probe_path(ready))
    if _probe_path(start) != "/health":
        raise Fail("The startup probe should ask only whether uvicorn has started. With the path it has, a pod that starts while "
                   "Postgres is down would never count as started, and be restarted.", expected="a path that never asks the database",
                   actual=_probe_path(start))
    budget = {n: p.get("periodSeconds", 10) * p.get("failureThreshold", 3) for n, p in (("startup", start), ("readiness", ready), ("liveness", live))}
    if not 50 <= budget["startup"] <= 90:
        raise Fail(f"The startup probe gives up after {budget['startup']} s (periodSeconds times failureThreshold). The API may take "
                   "up to one minute to start.", expected="60 s", actual=f"{budget['startup']} s")
    if budget["readiness"] > 20:
        raise Fail(f"The readiness probe keeps a pod in the Service for {budget['readiness']} s after it stopped being able to serve. It "
                   "should be out after 2 failures, 5 seconds apart.", expected="10 s", actual=f"{budget['readiness']} s")
    if ready.get("timeoutSeconds", 1) <= 3:
        raise Fail("The path of the readiness probe waits up to 3 seconds for Postgres before it answers. With a shorter "
                   "timeoutSeconds, a slow answer counts as a failure.", expected="4 s", actual=f"{ready.get('timeoutSeconds', 1)} s")
    if not 20 <= budget["liveness"] <= 60:
        raise Fail(f"The liveness probe restarts the API after {budget['liveness']} s of failures. Too early, and a slow moment (a busy "
                   "node) restarts a healthy API; too late, and a stuck one stays. About 30 s is asked for.", expected="about 30 s",
                   actual=f"{budget['liveness']} s")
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

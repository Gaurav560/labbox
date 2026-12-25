"""Chapter 9: the API's startup, readiness and liveness probes, one probe each for Postgres and nginx, and a database outage that must
not restart the API."""
import time

from common import Fail, get, is_ready, kubectl, need, pod_problem, pods_of, wait_rollout

SEL = "app.kubernetes.io/component=api"


def _db_is_wanted() -> dict:
    """The StatefulSet db, which has to ask for its one copy: the tries of this chapter scale it to zero."""
    s = need("statefulset", "db")
    if s["spec"].get("replicas", 1) == 0:
        raise Fail("Postgres is stopped: the StatefulSet db asks for no copy, probably still from the try in this chapter. Without it, the API is never ready. Start it again: "
                   "`kubectl scale statefulset/db -n busboard --replicas=1`.", expected="1 copy of db", actual="replicas: 0")
    return s


def _wait_db() -> None:
    """Postgres ready, with the probe that the StatefulSet has now. A StatefulSet does not replace a pod that never becomes ready."""
    s, pod = _db_is_wanted(), get("pod", "db-0") or {}
    has = pod.get("metadata", {}).get("labels", {}).get("controller-revision-hash")
    if pod and not is_ready(pod) and has and has != s.get("status", {}).get("updateRevision", has):
        time.sleep(15)                                    # perhaps it is only starting
        pod = get("pod", "db-0") or {}
        if pod and not is_ready(pod) and pod.get("metadata", {}).get("labels", {}).get("controller-revision-hash") == has:
            raise Fail("Your change is in the StatefulSet db, and the pod db-0 still runs with what was there before: a StatefulSet waits until its pod is "
                       "ready before it replaces it, and this one is not getting ready. Delete the pod, and its new one has the new probe: "
                       "`kubectl delete pod db-0 -n busboard`.", expected="db-0 made from the newest template", actual=f"an older db-0, {pod_problem(pod)}")
    wait_rollout("statefulset", "db")


def _probe_path(p: dict | None) -> str | None:
    """The path that a probe asks, or None when it does not ask over HTTP. `health` and `/health/` reach the same place as `/health`."""
    ask = (p or {}).get("httpGet")
    return None if ask is None else "/" + (ask.get("path") or "").strip("/")


def _probe_port(c: dict, p: dict) -> str:
    """The number of the port that an httpGet probe asks: written as a number, or as the name of one of the container's ports."""
    port = p["httpGet"].get("port")
    return str({x.get("name"): x.get("containerPort") for x in c.get("ports", []) if x.get("name")}.get(port, port))


# what the table of the task says: (probe, field, Kubernetes' own value, the asked one, in words)
ASKED = [("startup", "periodSeconds", 10, 2, "ask every 2 seconds"), ("readiness", "periodSeconds", 10, 5, "ask every 5 seconds"),
         ("readiness", "failureThreshold", 3, 2, "take the pod out of the Service after 2 failures in a row"),
         ("liveness", "periodSeconds", 10, 10, "ask every 10 seconds"), ("liveness", "timeoutSeconds", 1, 2, "leave 2 seconds for the answer")]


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
        if _probe_port(c, p) != "8080":
            named = isinstance(p["httpGet"].get("port"), str)
            raise Fail(f"The {name} probe should ask port 8080, where the API listens." + (" A name in this place has to be the name of one of the container's ports." if named else ""),
                       expected=8080, actual=p["httpGet"].get("port"))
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
    probes = {"startup": start, "readiness": ready, "liveness": live}
    budget = {n: p.get("periodSeconds", 10) * p.get("failureThreshold", 3) for n, p in probes.items()}
    for name, field, usual, want, words in ASKED:
        got = probes[name].get(field, usual)
        if got != want:
            raise Fail(f"The {name} probe should {words}.", expected=f"{field}: {want}", actual=f"{field}: {got}" + ("" if field in probes[name] else " (what counts when the line is not there)"))
    if not 55 <= budget["startup"] <= 65:
        raise Fail(f"The startup probe gives up after {budget['startup']} s (periodSeconds times failureThreshold). The API may take "
                   "up to one minute to start.", expected="60 s", actual=f"{budget['startup']} s")
    if ready.get("timeoutSeconds", 1) != 4:
        raise Fail("The path of the readiness probe waits up to 3 seconds for Postgres before it answers. " + (
                   "With a shorter timeoutSeconds, a slow answer counts as a failure." if ready.get("timeoutSeconds", 1) <= 3 else "One second more is enough: the task asks for 4."),
                   expected="4 s", actual=f"{ready.get('timeoutSeconds', 1)} s")
    if not 25 <= budget["liveness"] <= 35:
        raise Fail(f"The liveness probe restarts the API after {budget['liveness']} s of failures. Too early, and a slow moment (a busy "
                   "node) restarts a healthy API; too late, and a stuck one stays. About 30 s is asked for.", expected="about 30 s",
                   actual=f"{budget['liveness']} s")
    s, pod = _db_is_wanted(), get("pod", "db-0") or {}
    newest = pod.get("metadata", {}).get("labels", {}).get("controller-revision-hash") == s.get("status", {}).get("updateRevision")
    if not (is_ready(pod) and newest):                    # the API waits for Postgres: name the cause, not the consequence
        if s["spec"]["template"]["spec"]["containers"][0].get("readinessProbe"):
            try:
                _postgres_probe()
            except Fail as f:
                raise Fail(f"The API's three probes are right. But the API is not ready, because Postgres is not, and that comes from the probe in db.yaml, the next task: {f.message}",
                           f.expected, f.actual) from None
        _wait_db()
    wait_rollout("deployment", "api")
    return "Started, ready and alive are three questions now, and liveness asks only about the process."


def _restarts() -> dict:
    return {p["metadata"]["name"]: sum(s.get("restartCount", 0) for s in p["status"].get("containerStatuses", []))
            for p in pods_of(SEL)}


def _ready_api() -> int:
    d = need("deployment", "api")
    return d.get("status", {}).get("readyReplicas", 0)


def _postgres_probe() -> None:
    c = need("statefulset", "db")["spec"]["template"]["spec"]["containers"][0]
    p, others = c.get("readinessProbe"), [k for k in ("startupProbe", "livenessProbe") if c.get(k)]
    if not p:
        raise Fail("Postgres still counts as ready the moment its process runs: its container in the StatefulSet db has no readiness probe.",
                   expected="a readinessProbe that runs pg_isready", actual=others or "no probe")
    words = [str(w) for w in (p.get("exec") or {}).get("command") or []]
    said = " ".join(words)
    if "pg_isready" not in said:
        raise Fail("The readiness probe of db should ask Postgres with its own tool, pg_isready, which runs as a command in the container. "
                   "(An open port alone does not say that Postgres takes connections.)", expected="exec with pg_isready",
                   actual=said or [k for k in p if k in ("tcpSocket", "httpGet", "grpc")])
    if len(words) == 2 and " " in words[1].strip():
        raise Fail(f"The second word of the command of db's readiness probe has a space in it: \"{words[1]}\". No shell takes it apart, so pg_isready looks for a computer whose "
                   "name begins with a space. Give every word its own place in the list.", expected="a list of three words", actual=words)
    if len(words) == 1 and " " in words[0]:
        raise Fail("The command of db's readiness probe is one long word, and no shell takes it apart: Kubernetes looks for a program whose name is "
                   "the whole line. Give every word its own place in the list.", expected="a list of three words", actual=words)
    if not any(a in said.replace("=", " ").split() or f"-h{a}" in said for a in ("127.0.0.1", "localhost")):
        raise Fail("The readiness probe of db does not ask at the container's own address. Without -h, pg_isready asks through a file in the container "
                   "and says yes too early, on the first start. With the name db it waits for itself: that name leads only to pods that are ready.",
                   expected="pg_isready with -h 127.0.0.1", actual=said)
    if c.get("livenessProbe"):
        raise Fail("db has a liveness probe as well. When Postgres is busy and answers late, that probe would restart it, and cut off everybody "
                   "who waits. The readiness probe is enough.", expected="a readiness probe only", actual=others)
    for field, want, what in (("periodSeconds", 5, "ask every 5 seconds"), ("timeoutSeconds", 3, "leave 3 seconds for the answer")):
        got = p.get(field, {"periodSeconds": 10, "timeoutSeconds": 1}[field])
        if got != want:
            raise Fail(f"The readiness probe of db should {what}.", expected=f"{want} s", actual=f"{got} s")


def _web_probe() -> None:
    c = need("deployment", "web")["spec"]["template"]["spec"]["containers"][0]
    p = c.get("readinessProbe")
    if not p:
        raise Fail("nginx still counts as ready the moment its process runs: its container in the Deployment web has no readiness probe.",
                   expected="a readinessProbe that asks /healthz", actual=[k for k in ("startupProbe", "livenessProbe") if c.get(k)] or "no probe")
    ask = p.get("httpGet") or {}
    if _probe_path(p) != "/healthz" or _probe_port(c, p) != "8080":
        raise Fail("The readiness probe of web should ask the path that chapter 8 made for this, on nginx's port.", expected="httpGet /healthz on port 8080",
                   actual=f"httpGet {ask.get('path')} on port {ask.get('port')}" if ask else [k for k in p if k in ("tcpSocket", "exec", "grpc")])
    if p.get("periodSeconds", 10) != 5:
        raise Fail("The readiness probe of web should ask every 5 seconds.", expected="5 s", actual=f"{p.get('periodSeconds', 10)} s")


def outage_drill(here: str) -> str:
    c = need("deployment", "api")["spec"]["template"]["spec"]["containers"][0]
    missing = [k for k in ("startupProbe", "readinessProbe", "livenessProbe") if not c.get(k)]
    if missing:
        raise Fail("The drill tests the API's probes, and the API does not have the three probes of the first task yet. Finish that task, "
                   "then press Check again.", expected="three probes", actual=f"no {', no '.join(missing)}")
    _postgres_probe()
    _web_probe()
    _wait_db()
    wait_rollout("deployment", "web")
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
    patience = time.time() + 120
    while _ready_api() < want:
        if time.time() > patience:
            raise Fail("Check stopped Postgres for a while and started it again; the API did not become ready again within "
                       "two minutes.", expected=f"{want} ready", actual=_ready_api())
        time.sleep(1)
    after = _restarts()
    restarted = {n: after[n] - before[n] for n in before if n in after and after[n] > before[n]}
    if restarted or set(after) != set(before):
        raise Fail("While Postgres was down, Kubernetes restarted (or replaced) API pods. Restarting cannot fix a missing "
                   "database: the liveness probe must not depend on it.", expected="no restarts", actual=restarted or "pods replaced")
    note = "went NotReady (out of the Service), " if went_unready else ""
    return (f"Postgres was down for a while: the API {note}never restarted, and came back by itself when Postgres did. Postgres and nginx are "
            "asked now, too, before anybody is sent to them.")

"""Chapter 2: an init container and a native sidecar in the feed prototype, and a Job that finishes with a sidecar."""
import time

from common import Fail, get, is_ready, kubectl, pod_problem, pods_of


def _sidecar(spec: dict, name: str) -> dict | None:
    return next((c for c in spec.get("initContainers", []) if c.get("name") == name), None)


def feed_pod(here: str) -> str:
    pod = get("pod", "feed-proto")
    if pod is None:
        raise Fail("There is no pod feed-proto in busboard yet. Apply k8s/feed-proto.yaml.", expected="busboard/feed-proto", actual="none")
    spec = pod["spec"]
    names = [c["name"] for c in spec.get("initContainers", [])]
    cache = _sidecar(spec, "cache")
    if cache is None:
        beside = any(c["name"] == "cache" for c in spec["containers"])
        raise Fail(("cache stands under containers, next to the feed: nothing makes it start first." if beside else "feed-proto has no container named cache yet.")
                   + " A native sidecar is listed under initContainers, after render-config.", expected="initContainers: render-config, cache", actual=names)
    if cache.get("restartPolicy") != "Always":
        raise Fail("cache is an init container, but an ordinary one: it would have to finish before the feed starts, "
                   "and Redis never finishes. A sidecar is an init container with restartPolicy: Always.",
                   expected="restartPolicy: Always", actual=cache.get("restartPolicy"))
    if not cache.get("image", "").startswith("redis:8."):  # 8.6 in files from before the image moved to 8.12
        raise Fail("The cache sidecar should run Redis 8, from the image the task names.", expected="redis:8.12-alpine",
                   actual=cache.get("image"))
    if "render-config" in names and names.index("cache") < names.index("render-config"):
        raise Fail("cache comes before render-config. Init containers start in order; keep render-config first.",
                   expected=["render-config", "cache"], actual=names)
    if not is_ready(pod):
        raise Fail(f"feed-proto is not ready: {pod_problem(pod)}.", expected="2/2 Ready")
    for _ in range(15):
        r = kubectl("exec", "feed-proto", "-n", "busboard", "-c", "cache", "--", "redis-cli", "exists", "board:arrivals")
        if r.stdout.strip() == "1":
            return ("The token was written before the feed started, and the feed reached its Redis on 127.0.0.1: one "
                    "pod, one network, a sidecar that started first.")
        time.sleep(1)
    raise Fail("The feed has not published arrivals to the sidecar's Redis. `kubectl logs feed-proto -n busboard -c feed` "
               "shows what it says.", expected="board:arrivals in Redis", actual=r.stdout.strip() or r.stderr.strip())


def sidecar_job(here: str) -> str:
    job = get("job", "seed-once")
    if job is None:
        raise Fail("There is no Job seed-once in busboard yet. Apply k8s/seed-once.yaml.", expected="job/seed-once", actual="none")
    tmpl = job["spec"]["template"]["spec"]
    cache = _sidecar(tmpl, "cache")
    if cache is None or cache.get("restartPolicy") != "Always":
        raise Fail("seed-once's Redis is still an ordinary container, so the job's pod never finishes (1/2 NotReady). "
                   "Move it under initContainers with restartPolicy: Always. A job's template cannot be changed: delete "
                   "the job, then apply it again.", expected="cache as a native sidecar", actual="cache in containers")
    for _ in range(60):
        job = get("job", "seed-once") or job
        st = job.get("status", {})
        if st.get("succeeded", 0) >= 1:
            return "The job finished: Kubernetes stopped the sidecar once the main container was done."
        if any(c["type"] == "Failed" and c["status"] == "True" for c in st.get("conditions", [])):
            break
        time.sleep(1)
    pods = pods_of("batch.kubernetes.io/job-name=seed-once")
    raise Fail("seed-once has not completed: " + (pod_problem(pods[-1]) if pods else "it has no pod") + ". Look at `kubectl "
               "get pods -n busboard -l batch.kubernetes.io/job-name=seed-once` and `kubectl describe` its pod.",
               expected="Complete, 1/1", actual=f"{st.get('succeeded', 0)} of 1 done, {st.get('failed', 0)} failed")

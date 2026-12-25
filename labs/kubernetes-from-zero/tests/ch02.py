"""Chapter 2: an init container and a native sidecar in the feed prototype, and a Job that finishes with a sidecar."""
import time

from common import Fail, get, image_name, is_ready, kubectl, need, needs_a_person, pod_problem, pods_of, settled


def _sidecar(spec: dict, name: str) -> dict | None:
    return next((c for c in spec.get("initContainers", []) if c.get("name") == name), None)


def _other_name(spec: dict) -> str:
    """The name of a Redis container that is not called cache, or nothing."""
    here = spec.get("initContainers", []) + spec.get("containers", [])
    return "" if any(c["name"] == "cache" for c in here) else next((c["name"] for c in here if c["name"] != "seed" and image_name(c.get("image")).startswith("redis")), "")


def feed_pod(here: str) -> str:
    pod = need("pod", "feed-proto", how="Apply k8s/feed-proto.yaml.")
    spec = pod["spec"]
    again = " The containers of a pod cannot be changed: delete the pod, then apply the corrected file."
    names = [c["name"] for c in spec.get("initContainers", [])]
    cache = _sidecar(spec, "cache")
    if cache is None:
        beside = any(c["name"] == "cache" for c in spec["containers"])
        if other := _other_name(spec):
            raise Fail(f"The Redis in feed-proto is a container named {other}. The task names it cache: the lesson's commands ask for it by this name (`-c cache`)." + again,
                       expected="a sidecar named cache", actual=other)
        raise Fail(("cache stands under containers, next to the feed: nothing makes it start first." if beside else "feed-proto has no container named cache yet.")
                   + " A native sidecar is listed under initContainers, after render-config." + again, expected="initContainers: render-config, cache", actual=", ".join(names))
    if cache.get("restartPolicy") != "Always":
        raise Fail("cache is an init container, but an ordinary one: it would have to finish before the feed starts, "
                   "and Redis never finishes. A sidecar is an init container with restartPolicy: Always." + again,
                   expected="restartPolicy: Always at cache", actual=cache.get("restartPolicy") or "none")
    if not image_name(cache.get("image")).startswith("redis:8."):  # 8.6 in files from before the image moved to 8.12
        raise Fail("The sidecar cache should run the image that the task names, redis:8.12-alpine." + again, expected="redis:8.12-alpine",
                   actual=cache.get("image"))
    if "render-config" in names and names.index("cache") < names.index("render-config"):
        raise Fail("cache comes before render-config. Init containers start in order; the task asks for cache as the second one." + again,
                   expected="render-config, cache", actual=", ".join(names))
    pod = settled("feed-proto") or pod          # Check may be pressed right after apply
    if not is_ready(pod):
        raise Fail(f"feed-proto is not ready: {pod_problem(pod)}.", expected="2/2 Ready", actual="not ready")
    for i in range(30):
        r = kubectl("exec", "feed-proto", "-n", "busboard", "-c", "cache", "--", "redis-cli", "exists", "board:arrivals")
        if r.stdout.strip() == "1":
            return ("The token was written before the feed started, and the feed reached its Redis on 127.0.0.1: one "
                    "pod, one network, a sidecar that started first.")
        said = kubectl("logs", "feed-proto", "-n", "busboard", "-c", "feed", "--tail=1").stdout.strip()
        if i >= 8 and ("not reachable" in said or "no GPS provider token" in said):          # it tries again and again, with the same result
            break
        time.sleep(1)
    if "no GPS provider token" in said:
        raise Fail("The feed starts and stops again and again: it finds no token in its file. The init container render-config writes that file, from its variable GPS_TOKEN." + again,
                   expected="a token in the file", actual=f"the feed says: {said[-160:]}")
    raise Fail("Both containers run, and the feed has not published any arrivals to the Redis of the sidecar. It looks for Redis at the address in its variable REDIS_URL, and Redis listens on "
               "127.0.0.1:6379 when nobody tells it otherwise.", expected="board:arrivals in the sidecar's Redis", actual=f"the feed says: {said[-160:] or 'nothing'}")


def sidecar_job(here: str) -> str:
    job = need("job", "seed-once", how="Apply k8s/seed-once.yaml.")
    tmpl = job["spec"]["template"]["spec"]
    cache = _sidecar(tmpl, "cache")
    again = " A job's template cannot be changed: delete the job, then apply it again."
    if cache is not None and cache.get("restartPolicy") != "Always":
        raise Fail("cache stands under initContainers now, but as an ordinary init container: it would have to finish before seed starts, and Redis never "
                   "finishes (the pod waits at Init:0/1). As in the first task, one line makes it a sidecar: a restart policy of its own." + again,
                   expected="restartPolicy: Always on cache", actual=cache.get("restartPolicy") or "none")
    if cache is None and (other := _other_name(tmpl)):
        raise Fail(f"The Redis of seed-once is a container named {other} now. It should keep its name, cache, and stand under initContainers." + again,
                   expected="cache as a native sidecar", actual=other)
    if cache is None and _sidecar(tmpl, "seed"):
        raise Fail("The two changed places: seed stands under initContainers, and cache is still an ordinary container. Kubernetes starts cache only when seed has finished, and "
                   "seed waits for cache: nothing moves (the pod stays at Init:0/1). It is cache that belongs under initContainers, with restartPolicy: Always." + again,
                   expected="cache under initContainers, seed under containers", actual="seed under initContainers, cache under containers")
    if cache is None and not any(c["name"] == "cache" for c in tmpl["containers"]):
        raise Fail("seed-once has no container named cache any more. Its Redis should stay, as a sidecar under initContainers." + again,
                   expected="cache as a native sidecar", actual="no cache")
    if cache is None and job.get("status", {}).get("succeeded", 0) >= 1:
        raise Fail("The job finished, but its Redis is still an ordinary container that the job has to stop by a trick. A sidecar needs none: move cache "
                   "under initContainers with restartPolicy: Always." + again, expected="cache as a native sidecar", actual="cache in containers")
    if cache is None:
        raise Fail("seed-once's Redis is still an ordinary container, so the job's pod never finishes (1/2 NotReady). "
                   "Move it under initContainers with restartPolicy: Always." + again, expected="cache as a native sidecar", actual="cache in containers")
    stuck = ""
    for i in range(90):
        job = get("job", "seed-once") or job
        st = job.get("status", {})
        if st.get("succeeded", 0) >= 1:
            return "The job finished: Kubernetes stopped the sidecar once the main container was done."
        if any(c["type"] == "Failed" and c["status"] == "True" for c in st.get("conditions", [])):
            break
        if i % 5 == 4:          # a pod that waits for a person does not get better by waiting
            before, stuck = stuck, next(filter(None, map(needs_a_person, pods_of("batch.kubernetes.io/job-name=seed-once"))), "")
            if stuck and stuck == before:
                break
        time.sleep(1)
    pods = pods_of("batch.kubernetes.io/job-name=seed-once")
    raise Fail("seed-once has not completed: " + (pod_problem(pods[-1]) if pods else "it has no pod") + ". Look at `kubectl "
               "get pods -n busboard -l batch.kubernetes.io/job-name=seed-once` and `kubectl describe` its pod.",
               expected="Complete, 1/1", actual=f"{st.get('succeeded', 0)} of 1 done, {st.get('failed', 0)} failed")

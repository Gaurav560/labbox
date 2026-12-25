"""Chapter 11: requests and limits on every Busboard container, the namespace's defaults and quota, and the hog
resized in place after it was killed at its memory limit."""
import time

from common import Fail, from_file, get, kubectl, need, quantity, wait_rollout

NS11 = "ch11"
REPLANT = "`sh /lab/setup/11-resources.sh`"
# measured on this cluster, with two pods: a smaller memory limit never arrives (the kubelet knows no memory usage of a Docker container)
SMALLER = ("This cluster can make the limit of a running container larger, and not smaller: its kubelet then says `cannot decrease memory limits`. Plant a fresh hog with "
           f"{REPLANT}, wait until it has restarted once, and give it 256Mi at the first try.")

# manifest -> (kind, name, container, the numbers of the lesson's table)
TABLE = {
    "api.yaml": ("deployment", "api", "api", {"requests.cpu": "50m", "requests.memory": "96Mi", "limits.memory": "192Mi"}),
    "cache.yaml": ("deployment", "cache", "redis", {"requests.cpu": "25m", "requests.memory": "32Mi", "limits.memory": "64Mi"}),
    "feed.yaml": ("deployment", "feed", "feed", {"requests.cpu": "25m", "requests.memory": "48Mi", "limits.memory": "96Mi"}),
    "web.yaml": ("deployment", "web", "nginx", {"requests.cpu": "10m", "requests.memory": "16Mi", "limits.memory": "32Mi"}),
    "db.yaml": ("statefulset", "db", "postgres", {"requests.cpu": "250m", "requests.memory": "256Mi", "limits.cpu": "250m",
                                                   "limits.memory": "256Mi"}),
}
WORDS = {"requests.cpu": "CPU request", "requests.memory": "memory request", "limits.cpu": "CPU limit", "limits.memory": "memory limit"}


def _numbers(resources: dict | None) -> dict:
    """{"requests.cpu": "50m", ...} of a resources block."""
    return {f"{part}.{r}": v for part in ("requests", "limits") for r, v in ((resources or {}).get(part) or {}).items()}


def _pod_spec(obj: dict | None) -> dict:
    return ((obj or {}).get("spec", {}).get("template") or {}).get("spec", {})


def _container(spec: dict, name: str) -> dict | None:
    return next((c for c in spec.get("containers", []) if c["name"] == name), None)


def _in_file(here: str, file: str, kind: str, name: str) -> dict:
    """The pod template of that object as the learner's file describes it, or {} when the file cannot be read."""
    try:
        return next((_pod_spec(o) for o in from_file(f"{here}/k8s/{file}") if o["kind"].lower() == kind and o["metadata"]["name"] == name), {})
    except Fail:
        return {}


def _same(a, b) -> bool:
    x, y = quantity(a), quantity(b)
    return x is not None and y is not None and abs(x - y) < 1e-9 * max(1.0, abs(y))


def _unit_slip(have, want) -> str:
    """The right number with the wrong letters behind it, explained. Or nothing."""
    have, want = str(have), str(want)
    if want.endswith("i") and have == want[:-1]:
        return f" {have} is not {want}: M counts in millions of bytes, Mi in steps of 1,048,576."
    if want.endswith("m") and have == want[:-1]:
        return f" Without the m behind it, the number counts whole cores, and {have} cores are more than this node has."
    return ""


def _busboard_containers(here: str) -> None:
    empty = []
    for file, (kind, name, cname, want) in TABLE.items():
        spec = _pod_spec(need(kind, name, how=f"Apply k8s/{file}."))
        have = _numbers((_container(spec, cname) or {}).get("resources"))
        if have:
            continue
        if spec.get("resources"):
            raise Fail(f"In the cluster, {kind} {name} states its resources for the pod as a whole, not for its container {cname}. In "
                       f"k8s/{file}, `resources` stands one level too high: it belongs inside the container, at the same depth as "
                       "`image`.", expected=f"resources inside the container {cname}", actual="resources next to containers")
        filed = _numbers((_container(_in_file(here, file, kind, name), cname) or {}).get("resources"))
        empty.append(f"{cname} in k8s/{file}" + (" (the file has them: apply it)" if filed else ""))
    if empty:
        raise Fail("These containers state no resources of their own: " + ", ".join(empty) + ". The LimitRange's defaults would keep "
                   "their pods running, with numbers that nobody measured for them.",
                   expected="requests and a memory limit in each of the five manifests", actual=f"{len(empty)} without")
    for file, (kind, name, cname, want) in TABLE.items():
        have = _numbers(_container(_pod_spec(get(kind, name)), cname).get("resources"))
        for key, value in want.items():
            if key not in have:
                extra = " Without it, db-0 is not Guaranteed." if key == "limits.cpu" else ""
                raise Fail(f"The container {cname} of {kind} {name} has no {WORDS[key]} (k8s/{file}).{extra}",
                           expected=f"the {WORDS[key]} of the lesson's table", actual=have)
            if not _same(have[key], value):
                raise Fail(f"The {WORDS[key]} of the container {cname} ({kind} {name}, k8s/{file}) is {have[key]}. The lesson's table has "
                           f"another number for it.{_unit_slip(have[key], value)} If the file is right already, apply it.", expected=f"{WORDS[key]} {value}", actual=have[key])
        if "limits.cpu" in have and "limits.cpu" not in want:
            raise Fail(f"The container {cname} of {kind} {name} has a CPU limit of {have['limits.cpu']} (k8s/{file}). The task gives one to db alone: the others may use the CPU that "
                       "nobody needs at the moment, and a limit would only make them wait. Take it out, and apply the file.", expected="no CPU limit", actual=have["limits.cpu"])


def _rules() -> dict:
    lr = need("limitrange", "busboard-defaults", how="Write it in k8s/limits.yaml, then apply that file.")
    rule = next((r for r in lr["spec"].get("limits", []) if r.get("type") == "Container"), None)
    if rule is None:
        raise Fail("The LimitRange busboard-defaults has no rule for containers. Its list `limits` needs an entry with the type "
                   "Container.", expected="type Container", actual=[r.get("type") for r in lr["spec"].get("limits", [])])
    for field, r, value, words in (("defaultRequest", "cpu", "50m", "CPU request"), ("defaultRequest", "memory", "64Mi", "memory request"),
                                   ("default", "memory", "128Mi", "memory limit")):
        have = (rule.get(field) or {}).get(r)
        if not _same(have, value):
            raise Fail(f"A container in busboard that states nothing should get a {words} of {value}. The LimitRange busboard-defaults gives it "
                       f"{have or 'none'}. (`defaultRequest` holds the requests, `default` the limits.)", expected=f"{words} {value}", actual=have or "none")
    if (rule.get("default") or {}).get("cpu"):
        raise Fail(f"The LimitRange busboard-defaults gives a container that states nothing a CPU limit of {rule['default']['cpu']}, too. The task asks for none: the library's rule has "
                   "one, and Busboard's does not. Now api, cache, feed and web would all get it.", expected="no cpu under default", actual=f"cpu: {rule['default']['cpu']}")
    rq = need("resourcequota", "busboard-quota", how="Write it in k8s/limits.yaml, below the LimitRange, then apply that file.")
    hard = dict(rq["spec"].get("hard", {}))
    for key, other in (("requests.cpu", "cpu"), ("requests.memory", "memory"), ("pods", "count/pods")):      # two names of the same cap
        if key not in hard and other in hard:
            hard[key] = hard[other]
    for key, value, words in (("requests.cpu", "1", "CPU requests"), ("requests.memory", "1Gi", "memory requests"),
                              ("limits.memory", "1500Mi", "memory limits"), ("pods", "20", "number of pods")):
        if key not in hard:
            raise Fail(f"The ResourceQuota busboard-quota does not cap the {words} of the namespace.", expected=f"at most {value}", actual=sorted(hard))
        if not _same(hard[key], value):
            raise Fail(f"The ResourceQuota busboard-quota caps the {words} of the namespace at {hard[key]}, and the task asks for {value}.",
                       expected=f"at most {value}", actual=hard[key])
    if "limits.cpu" in hard:
        raise Fail("The ResourceQuota busboard-quota caps the CPU limits of the namespace, too. With that cap, a pod must have a CPU limit, and of Busboard's pods only db-0 has one: "
                   "every other new pod is refused. The task does not ask for this cap, so take it out.", expected="four caps", actual=f"limits.cpu: {hard['limits.cpu']}")
    return rq


def resources_everywhere(here: str) -> str:
    _busboard_containers(here)
    _rules()
    patience = time.time() + 200              # for all five together: they roll out side by side
    for kind, name, *_ in TABLE.values():
        wait_rollout(kind, name, timeout=max(20, int(patience - time.time())))
    db = get("pod", "db-0")
    qos = (db or {}).get("status", {}).get("qosClass")
    if qos != "Guaranteed":
        raise Fail("db-0 should be Guaranteed: every request equal to its limit, for CPU and memory.", expected="Guaranteed", actual=qos)
    st = need("resourcequota", "busboard-quota").get("status", {})
    used, hard = (next((x[k] for k in ("requests.memory", "memory") if k in x), "?") for x in (st.get("used", {}), st.get("hard", {})))
    return f"Every container reserves what it needs and is capped; together they reserve {used} of {hard}."


def hog_resize(here: str) -> str:
    pod = get("pod", "hog", NS11)
    origin = get("configmap", "hog-origin", NS11)
    if pod is None or origin is None:
        raise Fail(f"There is no hog in the namespace ch11. Plant it again with {REPLANT}.", expected="ch11/hog", actual="none")
    if pod["metadata"]["uid"] != origin["data"].get("uid"):
        raise Fail("This is not the hog the setup planted: it was deleted and made again. The task is to resize the running "
                   f"pod in place. Plant a fresh one with {REPLANT} and resize it.", expected="the same pod", actual="a newer one")
    asked = _numbers(pod["spec"]["containers"][0].get("resources"))
    if _same(asked.get("limits.memory"), "64Mi"):
        raise Fail("The hog's memory limit is still 64Mi: it has not been resized. (`kubectl apply` cannot do that. A pod that is there takes new numbers only through its "
                   "second entrance, the subresource resize.)", expected="256Mi", actual=asked.get("limits.memory"))
    for key in ("limits.memory", "requests.memory"):
        if not _same(asked.get(key), "256Mi"):
            raise Fail(f"The hog's {WORDS[key]} is {asked.get(key)}. The task asks for a request and a limit of 256Mi. "
                       + (SMALLER if (quantity(asked.get("limits.memory")) or 0) > 2**28 else "You can resize it once more."),
                       expected=f"{WORDS[key]} 256Mi", actual=asked.get(key))
    for _ in range(50):          # the kubelet applies a resize a moment later
        st = pod["status"].get("containerStatuses", [{}])[0]
        applied = _numbers(st.get("resources")).get("limits.memory")
        if _same(applied, "256Mi") and "running" in st.get("state", {}):
            break
        if any("cannot decrease" in (c.get("message") or "") for c in pod["status"].get("conditions", [])):
            raise Fail(f"Your last resize asks for 256Mi, and the hog still runs with {applied}, from the resize before it. {SMALLER}", expected="running with 256Mi", actual=f"a limit of {applied}")
        time.sleep(2)
        pod = get("pod", "hog", NS11) or pod
    else:
        state = ", ".join(st.get("state", {})) or "unknown"
        raise Fail("The resize was asked for, but the hog does not run with it, not even two minutes later. "
                   "`kubectl events -n ch11 --for pod/hog` shows what the kubelet did with it.",
                   expected="running with 256Mi", actual=f"{state}, with a limit of {applied}")
    if st.get("lastState", {}).get("terminated", {}).get("reason") != "OOMKilled":
        raise Fail("The hog's last end should still show OOMKilled (it is the evidence of the old limit). Plant a fresh one with "
                   f"{REPLANT}, wait until `kubectl get pod hog -n ch11` shows a restart, and resize it then.",
                   expected="OOMKilled", actual=st.get("lastState") or "it has not died yet")
    r = kubectl("exec", "hog", "-n", NS11, "--", "cat", "/sys/fs/cgroup/memory.max")
    if r.stdout.strip() != "268435456":
        raise Fail("Inside the hog, memory.max does not show 256 MiB yet.", expected="268435456", actual=(r.stdout or r.stderr).strip()[-200:])
    return "Same pod, never recreated: its memory limit grew from 64 to 256 MiB in place."

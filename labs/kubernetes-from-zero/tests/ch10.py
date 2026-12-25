"""Chapter 10: Busboard's broken staging copy (namespace ch10-staging), its four faults found and fixed."""
import calendar
import os
import time

from common import (_differs, _last_event, _newest_pods, Fail, answers, chosen, get, image_exists, image_name, is_ready, items, kubectl, needs_a_person,
                    pod_problem, probe, quantity)

NS = "ch10-staging"
CAUSES = {"image-tag", "missing-secret", "wrong-secret-key", "wrong-port-name", "too-much-memory", "selector-typo", "bad-command"}
SECRET_AGAIN = " Delete the Secret and create it again, with --from-file, as in chapter 5. Then restart the feed."


def _spec(name: str) -> dict:
    """What the pods of this Deployment are made from."""
    return get("deployment", name, NS)["spec"]["template"]["spec"]


def _newest(name: str) -> dict:
    """The newest pod of this Deployment, made from its template as it is now. Or an empty one."""
    d = get("deployment", name, NS)
    return max(_newest_pods("deployment", d), key=lambda p: p["metadata"]["creationTimestamp"], default={}) if d else {}


def _ready(name: str) -> bool:
    """Has the Deployment all its copies, each made from its template as it is now, and each ready?"""
    d = get("deployment", name, NS) or {}
    want, st = max(1, d.get("spec", {}).get("replicas", 1)), d.get("status", {})
    return bool(d) and (st.get("observedGeneration", 0) >= d["metadata"].get("generation", 0) and st.get("updatedReplicas", 0) >= want
                        and st.get("replicas", 0) <= st.get("updatedReplicas", 0) and st.get("readyReplicas", 0) >= want)


def _no_node(pod: dict) -> bool:
    """Does this pod wait for a node with room for it? That is what kubectl calls Pending. (A pod that cannot pull its image is in this phase, too, but has its node.)"""
    return pod.get("status", {}).get("phase") == "Pending" and not pod["spec"].get("nodeName") and not pod["metadata"].get("deletionTimestamp")


def _states(pod: dict) -> list[dict]:
    return pod.get("status", {}).get("containerStatuses", [])


def _crashed(pod: dict) -> bool:
    """Has its program ended with an error, now or the last time? No program of this copy gets well by itself."""
    return any((s.get(k, {}).get("terminated") or {}).get("exitCode") for s in _states(pod) for k in ("state", "lastState"))


def _steady(pod: dict) -> bool:
    """Its program runs, and not only for the second between two crashes: nothing asks the programs of this copy how they are, so that second counts as ready."""
    def age(s: dict) -> float:
        return time.time() - calendar.timegm(time.strptime(s["state"]["running"]["startedAt"], "%Y-%m-%dT%H:%M:%SZ"))
    return bool(_states(pod)) and all("running" in s.get("state", {}) and (age(s) > 4 or not _crashed(pod)) for s in _states(pod))


def _wait(name: str, seconds: int = 40) -> bool:
    """Wait until the Deployment is ready: Check may be pressed right after apply. A pod that waits for a person, and not for time, ends the waiting early."""
    until, seen = time.time() + seconds, []
    while True:
        pod = _newest(name)
        if _ready(name) and _steady(pod):
            return True
        no_key = bool(pod) and "non-existent secret key" in _last_event(pod, "FailedMount")
        seen = [*seen, needs_a_person(pod) or _no_node(pod) or _crashed(pod) or no_key][-4:]
        if time.time() >= until or (len(seen) == 4 and all(seen)):
            return False
        time.sleep(2)


def _planted() -> None:
    if get("namespace", NS, ns=None) is None:
        raise Fail("There is no namespace ch10-staging. The chapter's setup plants it; run it again with "
                   "`sh /lab/setup/10-debugging.sh` (as the lesson shows).", expected=NS, actual="no such namespace")


def _still_there(name: str) -> None:
    """A part that was deleted or scaled to zero is not repaired."""
    d = get("deployment", name, NS)
    if d is None or d["spec"].get("replicas", 1) == 0:
        raise Fail(f"The Deployment {name} in ch10-staging {'is gone' if d is None else 'asks for 0 copies'}. That hides the fault, and does not repair it. "
                   + ("Apply staging.yaml, and it is back." if d is None else f"Bring its copy back: `kubectl scale deployment/{name} -n ch10-staging --replicas=1`."),
                   expected=f"{name}, repaired and running", actual="no such Deployment" if d is None else "replicas: 0")


def _triage(name: str) -> Fail:
    return Fail(f"The Deployment {name} in ch10-staging is not ready yet. Triage it: get, describe, events, logs.", expected=f"{name} ready", actual="no ready pod")


def _api_stopped() -> Fail:
    """Why the API does not start. For the fault as it arrived only the routine, for a repair that went half the way its next step."""
    c = _spec("api")["containers"][0]
    image, policy = image_name(c.get("image")), c.get("imagePullPolicy")
    if image.partition(":")[2] in ("", "latest"):
        if policy == "Always":
            return _triage("api")
        return Fail("The pull policy of the API is another one now, and the API still asks for the tag latest. A policy only says where the node looks for an image, and there is none with this tag, "
                    "here or anywhere else. Name a tag that exists: `docker images busboard-api`.", expected="a tag that exists on this machine", actual=f"{image} ({policy})")
    if not image_exists(image):
        return Fail(f"The API asks for {image} now, and this machine has no image of that name either. `docker images busboard-api` lists the tags that there are.",
                    expected="a tag that exists on this machine", actual=image)
    if policy == "Always":
        return Fail(f"The API asks for {image} now, this machine has that image, and the node still asks Docker Hub for it: the pull policy of the Deployment is Always. (For the tag latest the "
                    "cluster writes that in by itself, and it stays there until a file says something else.) Give staging.yaml an imagePullPolicy, next to image, that takes the image from this machine, and apply it.",
                    expected="a policy that finds the image on this machine", actual="imagePullPolicy: Always")
    return Fail(f"The Deployment api in ch10-staging has an image that exists, and its pod is not ready yet: {pod_problem(_newest('api'))}.", expected="api ready", actual="no ready pod")


def _token_file(c: dict) -> str:
    """Where the feed looks for its token."""
    return next((e.get("value") for e in c.get("env") or [] if e.get("name") == "FEED_TOKEN_FILE"), None) or "/run/secrets/feed_token"


def _feed_stopped() -> Fail:
    """Why the feed does not run. For the fault as it arrived only the routine, for a repair that went half the way its next step."""
    spec = _spec("feed")
    c = spec["containers"][0]
    wanted, files = _token_file(c), []
    for m in c.get("volumeMounts") or []:
        src = next((v.get("secret") for v in spec.get("volumes") or [] if v["name"] == m["name"]), None)
        if not src:
            continue
        name, sec = src.get("secretName", ""), get("secret", src.get("secretName", ""), NS)
        if sec is None:
            lost = " There is one in the namespace default: it was made without `-n ch10-staging`." if get("secret", name, "default") else ""
            return Fail(f"The feed's volume is made from the Secret {name}, and the namespace ch10-staging has none of that name.{lost}", expected=f"the Secret {name} in ch10-staging", actual="no such Secret")
        keys = sorted(sec.get("data") or {})
        if bad := [i["key"] for i in src.get("items") or [] if i.get("key") not in keys]:
            return Fail(f"The feed's pod cannot start: its volume asks the Secret {name} for the key {bad[0]}, and the Secret has only {', '.join(keys) or 'no key'}. In `items`, `key` is a name in the "
                        "Secret, and `path` is the name of the file that it becomes.", expected=f"a key of the Secret {name}", actual=f"key: {bad[0]}")
        given = [i.get("path", "") for i in src["items"]] if src.get("items") else keys
        files += [m["mountPath"]] if m.get("subPath") in given else [] if m.get("subPath") else [f"{m['mountPath'].rstrip('/')}/{f}" for f in given]
    if wanted in files:
        return Fail(f"The Secret and the volume fit now: the token will be at {wanted}. The feed's pod is older than your change, and it waits longer each time before it tries again. "
                    "Restart it: `kubectl rollout restart deployment/feed -n ch10-staging`.", expected="feed ready", actual=pod_problem(_newest("feed")))
    astray = (get("secret", "feed-token", "default") or {}).get("data") or {}
    if "feed_token" in astray:
        return Fail("The Secret feed-token in ch10-staging is still the old one. There is another one with this name in the namespace default: it was made without `-n ch10-staging`, and a pod can only use "
                    "the Secrets of its own namespace.", expected="the repaired Secret in ch10-staging", actual="one in the namespace default")
    if files and (files, wanted) != (["/etc/feed/token"], "/etc/feed/feed_token"):
        return Fail(f"The feed looks for its token in {wanted}, and its container gets {' and '.join(files)}. A key of the Secret becomes a file of exactly that name in the folder of mountPath.",
                    expected=wanted, actual=", ".join(files))
    return _triage("feed")


def _feed_pod() -> str:
    """The pod in which the feed itself runs, or nothing. It says so in its first line, right after it has found its token."""
    for _ in range(10):
        for p in items("pods", NS, "app=feed"):
            if is_ready(p) and "feed worker started" in kubectl("logs", p["metadata"]["name"], "-n", NS).stdout:
                return p["metadata"]["name"]
        time.sleep(1)
    return ""


def _right_token(here: str, pod: str) -> None:
    """The feed reads the token that stands in the file, and not another text."""
    path = os.path.join(here, "..", "busboard", "secrets", "feed_token.txt")
    r = kubectl("exec", "-n", NS, pod, "--", "sh", "-c", 'cat "${FEED_TOKEN_FILE:-/run/secrets/feed_token}"')
    if r.returncode != 0 or not os.path.isfile(path) or r.stdout.strip() == open(path, encoding="utf-8").read().strip():
        return
    a_path = "feed_token" in r.stdout
    raise Fail("The feed runs, and its token is not the one from busboard/secrets/feed_token.txt." + (" It is the path of that file: --from-literal takes a text as it stands, and --from-file reads the "
               "file." if a_path else "") + SECRET_AGAIN, expected="what stands in the file", actual="the path of the file" if a_path else f"another text, {len(r.stdout.strip())} characters long")


def _file_behind(here: str, *names: str) -> str:
    """A remark when the cluster is repaired and staging.yaml says something else: the next apply would change it back. Or nothing."""
    path = os.path.join(here, "staging.yaml")
    others = [n for n in _differs(path, "staging.yaml")[0] if n in names] if os.path.isfile(path) else []
    if not others:
        return ""
    return (f" One thing to tidy up: staging.yaml does not say what runs now ({', '.join(others)}), so the next `kubectl apply` of the file would change it back. Write the repair into the file, too.")


def fix_two(here: str) -> str:
    _planted()
    _still_there("api")
    if not _wait("api"):
        raise _api_stopped()
    image = image_name(_spec("api")["containers"][0].get("image"))
    if not image.rsplit("/", 1)[-1].startswith("busboard-api"):
        raise Fail("The pod of the Deployment api runs, and what runs in it is not Busboard's API.", expected="busboard-api, with a tag that exists", actual=image)
    _still_there("feed")
    if not _wait("feed"):
        raise _feed_stopped()
    pod = _feed_pod()
    if not pod:
        said = kubectl("logs", "deployment/feed", "-n", NS, "--tail=3").stdout
        if not _ready("feed") or "no GPS provider token" in said:      # nothing asks the feed: between two crashes it counts as ready
            raise _feed_stopped()
        raise Fail("The feed's pod runs, and the feed does not: its log has no line \"feed worker started\". Does the container start another command than its image's own? Take that out, and "
                   "look for the reason why the program stopped.", expected="feed worker started", actual=" ".join(said.split())[-150:] or "nothing in the log")
    _right_token(here, pod)
    a = answers(os.path.join(here, "answers.txt"))
    for key, want in (("api_fault", "image-tag"), ("feed_fault", "wrong-secret-key")):
        got = a.get(key, "").lower().replace("_", "-").replace(" ", "-")
        if got not in CAUSES:
            raise Fail(f"Both parts run. In answers.txt, {key} should be one of the words that the file lists, and nothing else.", expected=sorted(CAUSES), actual=a.get(key) or "empty")
        if got != want:
            raise Fail(f"Both parts run. In answers.txt, {key} names another cause than the one that broke it. Look again at what the events "
                       "and the logs said.", expected="the cause that the evidence shows", actual=got)
    more = (" One thing to tidy up: the API still asks for the tag latest, which now exists on this machine only because somebody made it by hand. Name the version, 1.1.0: it says what runs, and "
            "every node that has the image has this tag.") if image.partition(":")[2] in ("", "latest") else ""
    return "Two faults found from their evidence: a :latest tag that pulls from Docker Hub, and a Secret with the wrong key." + more + _file_behind(here, "Deployment api", "Deployment feed")


def _service_right() -> None:
    svc = get("service", "api", NS)
    if svc is None:
        raise Fail("There is no Service api in ch10-staging any more, so the name api leads nowhere. Apply staging.yaml, and it is back.", expected="service/api", actual="none")
    _still_there("api")
    tmpl = get("deployment", "api", NS)["spec"]["template"]
    labels, sel = tmpl["metadata"].get("labels") or {}, svc["spec"].get("selector") or {}
    if not sel or not chosen({"matchLabels": sel}, labels):
        raise Fail("The Service api finds no pod of the API any more: its selector and the labels of the pods are not the same. They were right in the file as it arrived.",
                   expected=labels, actual=sel or "no selector")
    listed = [p.get("containerPort") for p in tmpl["spec"]["containers"][0].get("ports") or []]
    ports = []
    for _ in range(10):      # the list of addresses follows a change after a moment
        slices = items("endpointslices", NS, "kubernetes.io/service-name=api")
        live = [s for s in slices if any(e.get("conditions", {}).get("ready") for e in s.get("endpoints") or [])] or slices      # an old pod on its way out may still be listed with its old port
        ports = [p.get("port") for s in live for p in s.get("ports") or []]
        if 8080 in ports:
            break
        time.sleep(1)
    if not ports:
        raise Fail("The Service api in ch10-staging still has no port in its EndpointSlice: its targetPort names a port "
                   "the container does not have.", expected="endpoint port 8080", actual="<unset>")
    if 8080 not in ports:
        raise Fail(f"The Service api in ch10-staging sends its connections to port {ports[0]} of the pod, and nothing listens there. " + (
                   "Compare its targetPort with the port in the container's list (the last line of the output of fault 4)." if 8080 in listed else
                   "The container's list of ports says so now, but that list only describes, and changes nothing: the API's program listens on 8080. Put 8080 back there, and correct the Service."),
                   expected="endpoint port 8080", actual=ports[0])
    fronts = [p.get("port") for p in svc["spec"].get("ports", [])]
    if 80 not in fronts:
        raise Fail("The Service api leads to the right port of the container, and it does not listen on port 80 any more, which is where its callers ask (http://api). `port` is the Service's own "
                   "side, `targetPort` the container's.", expected="port 80", actual=fronts or "no port")


def fix_other_two(here: str) -> str:
    _planted()
    _still_there("report")
    fine = _wait("report")
    pending = [p["metadata"]["name"] for p in items("pods", NS) if _no_node(p)]
    if pending:
        raise Fail("A pod in ch10-staging is still Pending: the scheduler finds no node with room for it. "
                   "`kubectl describe` it and read the last lines.", expected="no Pending pods", actual=pending)
    if not fine:
        raise Fail(f"The Deployment report is not ready yet: {pod_problem(_newest('report'))}. `kubectl get pods -n ch10-staging` shows its state.",
                   expected="report ready", actual="no ready pod")
    res = _spec("report")["containers"][0].get("resources") or {}
    asks = (res.get("requests") or {}).get("memory") or (res.get("limits") or {}).get("memory")      # a limit alone counts as the request, too
    if asks is not None and (quantity(asks) or 0) < 2**20:
        raise Fail(f"The report's request for memory says {asks}. Counted in bytes, as it stands there, that is less than one MiB: the unit is missing or misspelt (16Mi are 16 MiB).", expected="16Mi", actual=asks)
    ready = _wait("api")
    _service_right()
    if not ready:
        raise Fail("The Service api is right, but no pod of api is ready behind it. That is the first task: the image.", expected="api ready", actual="no ready pod")
    # The staging API has no readiness probe, so it counts as ready some seconds before its program listens.
    code, out = probe(["sh", "-c", "for i in 1 2 3 4 5 6 7 8 9 10; do wget -qO- -T 4 http://api/health && exit 0; sleep 2; done; exit 1"], ns=NS)
    if code != 0 or '"ok"' not in out:
        raise Fail("A pod in ch10-staging still cannot reach http://api/health.", expected='{"status":"ok"}', actual=out[-150:])
    more = ("" if asks and quantity(asks) <= 64 * 2**20 else
            " (The report reserves nothing now. It runs; chapter 11 shows what a pod without a reservation risks.)" if not asks else
            f" (The report reserves {asks}. It fits, and 16Mi are plenty: what one pod reserves, no other pod can have.)")
    return ("All four faults fixed. The order (pods, then Services, then the request) is the order to search in." + more
            + _file_behind(here, "Deployment report", "Service api"))

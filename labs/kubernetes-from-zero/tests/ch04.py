"""Chapter 4: the api Service and its endpoints, Redis reached by name once its Service selects it, and a NodePort."""
import os
import time

from common import Fail, endpoints, from_file, get, http_get, is_ready, items, label_slip, need, pods_of, probe

LABELS = {"app.kubernetes.io/part-of": "busboard"}


def _ready_endpoints(service: str, want: int = 1) -> list[str]:
    """The addresses of the ready pods behind a Service. Waits a little for the number that is wanted: the list follows a change with a delay."""
    out = []
    for _ in range(15):
        out = [a for es in items("endpointslices", selector=f"kubernetes.io/service-name={service}") for e in es.get("endpoints") or []
               if e.get("conditions", {}).get("ready") for a in e.get("addresses", [])]
        if len(out) >= want:
            break
        time.sleep(1)
    return out


def _services_in(path: str) -> dict[str, dict]:
    """The Services in a file, each under its name, or none when kubectl cannot read it."""
    try:
        return {o["metadata"].get("name", ""): o for o in from_file(path) if o.get("kind") == "Service"}
    except Fail:
        return {}


def _pod_port(port, component: str) -> str:
    """The number of the pods' port that a targetPort means: a number, or the name of one of their ports. A name that they do not have stays as it is."""
    d = get("deployment", component) or {}
    names = {x.get("name"): x.get("containerPort") for c in d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", []) for x in c.get("ports", []) if x.get("name")}
    return str(names.get(port, port))


def _still_misspelt(here: str) -> str:
    """A remark when Redis is found, and the file still has the fault: the next apply would bring it back. Or nothing."""
    try:
        svc = next((o for o in from_file(os.path.join(here, "k8s/cache.yaml")) if o.get("kind") == "Service"), None)
    except Fail:
        return ""
    if svc is None or (svc["spec"].get("selector") or {}).get("app.kubernetes.io/component") == "cache":
        return ""
    return " One thing to tidy up: k8s/cache.yaml still has the old selector, so the next `kubectl apply -f k8s/` would bring the fault back."


def _retry(cmd: list[str], want: str, image: str = "busybox:1.37", tries: int = 3) -> str:
    out = ""
    for _ in range(tries):
        code, out = probe(cmd, image=image)
        if code == 0 and want in out:
            return out
        time.sleep(2)  # kube-proxy may take a moment to follow a change
    return out


def _other_name(here: str, file: str, want: str) -> None:
    """The file was applied, and describes a Service with another name than the task's: say so, in place of `apply it`."""
    written = list(_services_in(os.path.join(here, file)))
    if not written or want in written or get("service", want) is not None:
        return
    if written[0] in ("api", "cache") and want != "api":
        raise Fail(f"{file} describes a Service named {written[0]}, so applying it changes that one. The second Service for the API needs a name of its own.",
                   expected=f"service/{want}", actual=f"service/{written[0]}")
    stray = f", and delete the one with the other name: `kubectl delete service {written[0]} -n busboard`" if get("service", written[0]) is not None else ""
    raise Fail(f"{file} describes a Service named {written[0]}. The name is what the others call it by, and the task asks for {want}. Change it, then apply the file{stray}.",
               expected=f"service/{want}", actual=f"service/{written[0]}")


def api_service(here: str) -> str:
    _other_name(here, "k8s/api-service.yaml", "api")
    svc = need("service", "api", how="Apply k8s/api-service.yaml from 04-services-dns.")
    sel = svc["spec"].get("selector") or {}
    want = {**LABELS, "app.kubernetes.io/component": "api"}
    if sel != want:
        slip = label_slip(sel, want)
        raise Fail("The Service api must select the API's pods by Busboard's two labels. "
                   + (f"Its selector {slip}." if slip else "Its selector names more than these two."), expected=want, actual=sel or "no selector")
    if svc["spec"].get("clusterIP") == "None":
        raise Fail("The Service api is headless (clusterIP: None): its name leads straight to the pods, and nobody turns port 80 into 8080. Take that line out. A Service's address cannot be "
                   "changed, so delete the Service (`kubectl delete service api -n busboard`), then apply the file.", expected="a cluster IP", actual="clusterIP: None")
    ports = svc["spec"].get("ports", [])
    entry = next((p for p in ports if p.get("port") == 80 and p.get("protocol", "TCP") == "TCP" and _pod_port(p.get("targetPort"), "api") == "8080"), None)
    if entry is None:
        named = next((p["targetPort"] for p in ports if isinstance(p.get("targetPort"), str) and _pod_port(p["targetPort"], "api") == p["targetPort"]), "")
        raise Fail("The Service api should take port 80 and send it to the pods' port 8080."
                   + (f" Its targetPort is the name {named}, and the API's container has no port of this name: write the number." if named else ""), expected="80 -> 8080, TCP",
                   actual=", ".join(f"{p.get('port')} -> {p.get('targetPort')}, {p.get('protocol', 'TCP')}" for p in ports) or "no port")
    eps = _ready_endpoints("api", 2)
    if len(eps) < 2:
        raise Fail("The Service api leads to fewer than two ready pods. Its selector is right, so look at the pods: `kubectl get pods -n busboard "
                   "-l app.kubernetes.io/component=api` should show two that are Ready (chapter 3).", expected="2 addresses", actual=", ".join(eps) or "none")
    out = _retry(["wget", "-qO-", "-T", "3", "http://api.busboard.svc.cluster.local/health"], '"ok"')
    if '"ok"' not in out:
        raise Fail("A pod in busboard could not reach http://api.busboard.svc.cluster.local/health.",
                   expected='{"status":"ok"}', actual=out[-200:])
    if entry.get("name") != "http":
        raise Fail("The Service api works: the API answers at its name. One thing of the task is still missing: its port entry should be named http. (A name says what a port is for, and a Service "
                   "with two ports needs one for each.)", expected="name: http", actual=entry.get("name") or "no name")
    return f"api.busboard.svc.cluster.local answers, spread over {len(eps)} pods by the Service."


def cache_and_preview(here: str) -> str:
    svc = need("service", "cache", how="Apply k8s/cache.yaml from 04-services-dns.")
    sel = svc["spec"].get("selector") or {}
    if "app.kubernetes.io/component" not in sel:
        raise Fail("The selector of the Service cache has no component label, so it does not tell Redis' pod from the others of Busboard.", expected="the component label that the cache's pod carries",
                   actual=sel or "no selector")
    wrong = sel["app.kubernetes.io/component"]
    redis = ((get("deployment", "cache") or {}).get("spec", {}).get("template", {}).get("metadata", {}).get("labels") or {}).get("app.kubernetes.io/component")
    if wrong != "cache" and redis == wrong:
        raise Fail(f"The Service cache and the pod of Redis say {wrong} now, both of them. They find each other, and nothing else in Busboard knows a part of this name: the Deployment in "
                   "k8s/cache.yaml was right, and the Service's selector is to follow it.", expected="component: cache in both", actual=f"component: {wrong} in both")
    if wrong != "cache":
        raise Fail("The Service cache selects pods that do not exist: look closely at its selector, letter by letter.",
                   expected="the component label that the cache's pod carries", actual=wrong)
    if not _ready_endpoints("cache"):
        if any(is_ready(p) for p in pods_of("app.kubernetes.io/part-of=busboard,app.kubernetes.io/component=cache")):
            raise Fail("The cache's pod runs, and the Service cache does not find it. Compare each label in the Service's selector with the labels of the pod "
                       "(`kubectl get pods -n busboard --show-labels`).", expected="1 address", actual="none")
        raise Fail("The Service cache leads to no ready pod. Does the Deployment cache run? `kubectl get pods -n busboard` shows it.",
                   expected="1 address", actual="none")
    ways = [(p.get("port"), _pod_port(p.get("targetPort"), "cache")) for p in svc["spec"].get("ports", [])]
    if (6379, "6379") not in ways:
        raise Fail("The Service cache finds Redis' pod, and its port entry has changed: Redis listens on 6379, and everybody asks there.", expected="6379 -> 6379",
                   actual=", ".join(f"{a} -> {b}" for a, b in ways) or "no port")
    out = _retry(["redis-cli", "-h", "cache", "ping"], "PONG", image="redis:8.12-alpine")
    if "PONG" not in out:
        raise Fail("redis-cli -h cache ping did not get PONG from a pod in busboard.", expected="PONG", actual=out[-200:])
    _other_name(here, "k8s/api-preview.yaml", "api-preview")
    if get("service", "api-preview") is None:
        asked = [p.get("nodePort") for p in _services_in(os.path.join(here, "k8s/api-preview.yaml")).get("api-preview", {}).get("spec", {}).get("ports") or []]
        if any(asked) and 30081 not in asked:          # a dry run does not look at this number, so nobody else would say it
            raise Fail(f"k8s/api-preview.yaml asks for node port {asked[0]}, and the task for 30081. (The cluster gives out node ports from 30000 to 32767 only, and each one once.)",
                       expected="nodePort 30081", actual=asked[0])
    prev = need("service", "api-preview", how="Fill k8s/api-preview.yaml and apply it.")
    if prev["spec"].get("type") != "NodePort":
        raise Fail("api-preview should be a NodePort Service.", expected="NodePort", actual=prev["spec"].get("type"))
    if not any(p.get("nodePort") == 30081 for p in prev["spec"].get("ports", [])):
        raise Fail("api-preview should open node port 30081.", expected=30081,
                   actual=[p.get("nodePort") for p in prev["spec"].get("ports", [])])
    if not _ready_endpoints("api-preview"):
        raise Fail("api-preview opens port 30081, and no ready pod stands behind it. Its selector should name the two labels of the API's pods.",
                   expected="the addresses of the API's pods", actual="none")
    for _ in range(10):         # a pod that is just stopping may stay in the list for a moment
        api = {p["status"].get("podIP") for p in pods_of("app.kubernetes.io/part-of=busboard,app.kubernetes.io/component=api")}
        behind = endpoints("api-preview")
        others = [e for e in behind if e.rsplit(":", 1)[0] not in api]
        if not others:
            break
        time.sleep(1)
    if others:
        raise Fail("api-preview leads to pods that are not the API's, so some requests get no answer. Its selector needs the component label of the API's pods, too.",
                   expected="only the API's pods", actual=", ".join(behind))
    if behind and not any(e.endswith(":8080") for e in behind):
        raise Fail(f"api-preview sends its connections to port {behind[0].rsplit(':', 1)[1]} of the pods, and nothing listens there. The API listens on 8080: look at targetPort.",
                   expected="port 8080 of the pods", actual=", ".join(behind))
    code, body = http_get("http://127.0.0.1:30081/health", wait=10)
    if code != 200:
        raise Fail("http://127.0.0.1:30081/health did not answer 200 on this machine.", expected=200, actual=code)
    return "Redis answers by name, and the API answers on this machine's port 30081." + _still_misspelt(here)

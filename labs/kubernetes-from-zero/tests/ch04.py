"""Chapter 4: the api Service and its endpoints, Redis reached by name once its Service selects it, and a NodePort."""
import time

from common import Fail, http_get, items, need, probe

LABELS = {"app.kubernetes.io/part-of": "busboard"}


def _ready_endpoints(service: str) -> list[str]:
    out = []
    for es in items("endpointslices", selector=f"kubernetes.io/service-name={service}"):
        for e in es.get("endpoints") or []:
            if e.get("conditions", {}).get("ready"):
                out += e.get("addresses", [])
    return out


def _retry(cmd: list[str], want: str, image: str = "busybox:1.37", tries: int = 3) -> str:
    out = ""
    for _ in range(tries):
        code, out = probe(cmd, image=image)
        if code == 0 and want in out:
            return out
        time.sleep(2)  # kube-proxy may take a moment to follow a change
    return out


def api_service(here: str) -> str:
    svc = need("service", "api", how="Apply k8s/api-service.yaml from 04-services-dns.")
    sel = svc["spec"].get("selector") or {}
    want = {**LABELS, "app.kubernetes.io/component": "api"}
    if sel != want:
        raise Fail("The Service api must select the API's pods by Busboard's two labels.", expected=want, actual=sel)
    ports = svc["spec"].get("ports", [])
    if not any(p.get("port") == 80 and str(p.get("targetPort")) in ("8080", "http") for p in ports):
        raise Fail("The Service api should take port 80 and send it to the pods' port 8080.", expected="80 -> 8080",
                   actual=[f"{p.get('port')} -> {p.get('targetPort')}" for p in ports])
    eps = _ready_endpoints("api")
    if len(eps) < 2:
        raise Fail("The Service api has fewer than two ready endpoints: its selector does not find both API pods.",
                   expected="2 addresses", actual=eps)
    out = _retry(["wget", "-qO-", "-T", "3", "http://api.busboard.svc.cluster.local/health"], '"ok"')
    if '"ok"' not in out:
        raise Fail("A pod in busboard could not reach http://api.busboard.svc.cluster.local/health.",
                   expected='{"status":"ok"}', actual=out[-200:])
    return f"api.busboard.svc.cluster.local answers, spread over {len(eps)} pods by the Service."


def cache_and_preview(here: str) -> str:
    svc = need("service", "cache", how="Apply k8s/cache.yaml from 04-services-dns.")
    sel = svc["spec"].get("selector") or {}
    if sel.get("app.kubernetes.io/component") != "cache":
        raise Fail("The Service cache selects pods that do not exist: look closely at its selector, letter by letter.",
                   expected="app.kubernetes.io/component=cache", actual=sel)
    if not _ready_endpoints("cache"):
        raise Fail("The Service cache has no ready endpoints yet. Is the cache Deployment running?", expected="1 address", actual=[])
    out = _retry(["redis-cli", "-h", "cache", "ping"], "PONG", image="redis:8.6-alpine")
    if "PONG" not in out:
        raise Fail("redis-cli -h cache ping did not get PONG from a pod in busboard.", expected="PONG", actual=out[-200:])
    prev = need("service", "api-preview", how="Fill k8s/api-preview.yaml and apply it.")
    if prev["spec"].get("type") != "NodePort":
        raise Fail("api-preview should be a NodePort Service.", expected="NodePort", actual=prev["spec"].get("type"))
    if not any(p.get("nodePort") == 30081 for p in prev["spec"].get("ports", [])):
        raise Fail("api-preview should open node port 30081.", expected=30081,
                   actual=[p.get("nodePort") for p in prev["spec"].get("ports", [])])
    code, body = http_get("http://127.0.0.1:30081/health", wait=10)
    if code != 200:
        raise Fail("http://127.0.0.1:30081/health did not answer 200 on this machine.", expected=200, actual=code)
    return "Redis answers by name, and the API answers on this machine's port 30081."

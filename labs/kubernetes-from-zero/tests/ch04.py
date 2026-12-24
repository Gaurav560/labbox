"""Chapter 4: the api Service and its endpoints, Redis reached by name once its Service selects it, and a NodePort."""
import time

from common import Fail, http_get, is_ready, items, label_slip, need, pods_of, probe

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
        slip = label_slip(sel, want)
        raise Fail("The Service api must select the API's pods by Busboard's two labels. "
                   + (f"Its selector {slip}." if slip else "Its selector names more than these two."), expected=want, actual=sel or "no selector")
    ports = svc["spec"].get("ports", [])
    if not any(p.get("port") == 80 and str(p.get("targetPort")) in ("8080", "http") for p in ports):
        raise Fail("The Service api should take port 80 and send it to the pods' port 8080.", expected="80 -> 8080",
                   actual=[f"{p.get('port')} -> {p.get('targetPort')}" for p in ports])
    eps = _ready_endpoints("api", 2)
    if len(eps) < 2:
        raise Fail("The Service api leads to fewer than two ready pods. Its selector is right, so look at the pods: `kubectl get pods -n busboard "
                   "-l app.kubernetes.io/component=api` should show two that are Ready (chapter 3).", expected="2 addresses", actual=", ".join(eps) or "none")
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
                   expected="the component label that the cache's pod carries", actual=sel.get("app.kubernetes.io/component", "no component label"))
    if not _ready_endpoints("cache"):
        if any(is_ready(p) for p in pods_of("app.kubernetes.io/part-of=busboard,app.kubernetes.io/component=cache")):
            raise Fail("The cache's pod runs, and the Service cache does not find it. Compare each label in the Service's selector with the labels of the pod "
                       "(`kubectl get pods -n busboard --show-labels`).", expected="1 address", actual="none")
        raise Fail("The Service cache leads to no ready pod. Does the Deployment cache run? `kubectl get pods -n busboard` shows it.",
                   expected="1 address", actual="none")
    out = _retry(["redis-cli", "-h", "cache", "ping"], "PONG", image="redis:8.12-alpine")
    if "PONG" not in out:
        raise Fail("redis-cli -h cache ping did not get PONG from a pod in busboard.", expected="PONG", actual=out[-200:])
    prev = need("service", "api-preview", how="Fill k8s/api-preview.yaml and apply it.")
    if prev["spec"].get("type") != "NodePort":
        raise Fail("api-preview should be a NodePort Service.", expected="NodePort", actual=prev["spec"].get("type"))
    if not any(p.get("nodePort") == 30081 for p in prev["spec"].get("ports", [])):
        raise Fail("api-preview should open node port 30081.", expected=30081,
                   actual=[p.get("nodePort") for p in prev["spec"].get("ports", [])])
    if not _ready_endpoints("api-preview"):
        raise Fail("api-preview opens port 30081, and no ready pod stands behind it. Its selector should name the two labels of the API's pods.",
                   expected="the addresses of the API's pods", actual="none")
    code, body = http_get("http://127.0.0.1:30081/health", wait=10)
    if code != 200:
        raise Fail("http://127.0.0.1:30081/health did not answer 200 on this machine.", expected=200, actual=code)
    return "Redis answers by name, and the API answers on this machine's port 30081."

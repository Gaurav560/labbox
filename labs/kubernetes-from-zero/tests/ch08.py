"""Chapter 8: the whole board (web, api, feed, cache, db) behind a NodePort, and nginx's config from a ConfigMap."""
import json
import time

from common import Fail, endpoints, get, http_get, need, wait_rollout

BOARD = "http://127.0.0.1:30080"


def whole_board(here: str) -> str:
    for kind, name in [("deployment", "api"), ("deployment", "cache"), ("deployment", "feed"), ("deployment", "web"),
                       ("statefulset", "db")]:
        obj = need(kind, name, how="Earlier chapters made it; chapter 8 adds web.")
        if obj["spec"].get("replicas", 1) == 0:
            raise Fail(f"{kind} {name} is scaled to 0 copies. Bring it back: `kubectl scale {kind}/{name} -n busboard --replicas=1`.",
                       expected="at least one copy", actual=0)
        wait_rollout(kind, name, timeout=60)
    svc = need("service", "web", how="Add it to k8s/web.yaml.")
    if not any(p.get("port") == 8080 for p in svc["spec"].get("ports", [])):
        raise Fail("The Service web should take port 8080.", expected=8080, actual=[p.get("port") for p in svc["spec"].get("ports", [])])
    for _ in range(10):
        behind = endpoints("web")
        if behind:
            break
        time.sleep(1)
    if not behind or not all(e.endswith(":8080") for e in behind):
        raise Fail("The Service web does not lead to nginx: compare its selector with the labels of the web pod, and its "
                   "targetPort with the port nginx listens on.", expected="the web pod, port 8080", actual=behind or "no pod")
    prev = need("service", "web-preview", how="Add it to k8s/web.yaml.")
    if prev["spec"].get("type") != "NodePort" or not any(p.get("nodePort") == 30080 for p in prev["spec"].get("ports", [])):
        raise Fail("web-preview should be a NodePort Service on port 30080 (the Preview tab looks there).",
                   expected="NodePort 30080", actual=[(prev["spec"].get("type"), p.get("nodePort")) for p in prev["spec"].get("ports", [])])
    code, page = http_get(f"{BOARD}/", wait=10)
    if code != 200 or "Busboard" not in page:
        raise Fail("The board page does not come back from port 30080.", expected="200 and the board page", actual=f"{code} {page[:80]}")
    code, body = http_get(f"{BOARD}/api/arrivals")
    try:
        data = json.loads(body)
    except ValueError:
        raise Fail("/api/arrivals through nginx did not answer JSON: is nginx passing /api on to the api Service?",
                   actual=f"{code} {body[:120]}")
    if len(data.get("routes", [])) != 6 or data.get("source") != "live":
        raise Fail("The board should show six routes from the live feed.", expected="6 routes, source live",
                   actual=f"{len(data.get('routes', []))} routes, source {data.get('source')}")
    return "Busboard runs whole on Kubernetes: web, api, feed, cache and db, found by their Service names."


def web_config(here: str) -> str:
    cm = need("configmap", "web-config", how="Create it from default.conf with kubectl create configmap.")
    conf = cm.get("data", {}).get("default.conf", "")
    if "/healthz" not in conf:
        raise Fail("web-config's default.conf has no /healthz location yet. Change the file default.conf, then update the "
                   "ConfigMap from it.", expected="a location for /healthz", actual="none")
    spec = need("deployment", "web")["spec"]["template"]["spec"]
    vol = next((v for v in spec.get("volumes", []) if v.get("configMap", {}).get("name") == "web-config"), None)
    mounts = spec["containers"][0].get("volumeMounts", [])
    if not vol or not any(m.get("name") == vol["name"] and m.get("mountPath", "").rstrip("/") == "/etc/nginx/conf.d" for m in mounts):
        raise Fail("web should mount the ConfigMap web-config at /etc/nginx/conf.d.", expected="/etc/nginx/conf.d from web-config",
                   actual=mounts or "no mounts")
    code, body = http_get(f"{BOARD}/healthz", wait=10)
    if code != 200 or body.strip() != "ok":
        hint = " (that is the board page: nginx's fallback answers any unknown path with it)" if "<" in body else ""
        raise Fail(f"/healthz should answer 200 with just ok{hint}. Did web restart after the ConfigMap changed? `kubectl "
                   "rollout restart deployment/web -n busboard` does that.",
                   expected="200 ok", actual=f"{code} {body.strip()[:60]}")
    code, body = http_get(f"{BOARD}/api/stops")
    if code != 200 or body.count('"route"') != 6:
        raise Fail("/api/stops through nginx should list the six stops.", expected="6 stops", actual=f"{code} {body[:100]}")
    return "nginx's config lives in a ConfigMap now: a change is a new ConfigMap and a restart, not a new image."

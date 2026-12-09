"""Chapter 8: the whole board (web, api, feed, cache, db) behind a NodePort, and nginx's config from a ConfigMap."""
import json

from common import Fail, get, http_get, need

BOARD = "http://127.0.0.1:30080"


def whole_board(here: str) -> str:
    for kind, name in [("deployment", "api"), ("deployment", "cache"), ("deployment", "feed"), ("deployment", "web"),
                       ("statefulset", "db")]:
        obj = need(kind, name, how="Earlier chapters made it; chapter 8 adds web.")
        want, ready = obj["spec"].get("replicas", 1), obj.get("status", {}).get("readyReplicas", 0)
        if ready < want:
            raise Fail(f"{kind} {name} has {ready} of {want} pods ready. `kubectl get pods -n busboard` shows which.",
                       expected=f"{want} ready", actual=ready)
    need("service", "web", how="Add it to k8s/web.yaml.")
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
        raise Fail("web-config's default.conf has no /healthz location yet.", expected="location = /healthz", actual="none")
    spec = need("deployment", "web")["spec"]["template"]["spec"]
    vol = next((v for v in spec.get("volumes", []) if v.get("configMap", {}).get("name") == "web-config"), None)
    mounts = spec["containers"][0].get("volumeMounts", [])
    if not vol or not any(m.get("name") == vol["name"] and m.get("mountPath") == "/etc/nginx/conf.d" for m in mounts):
        raise Fail("web should mount the ConfigMap web-config at /etc/nginx/conf.d.", expected="/etc/nginx/conf.d from web-config",
                   actual=mounts or "no mounts")
    code, body = http_get(f"{BOARD}/healthz", wait=10)
    if code != 200 or body.strip() != "ok":
        hint = " (that is the board page: nginx's fallback answers any unknown path with it)" if "<" in body else ""
        raise Fail(f"/healthz should answer 200 with just ok{hint}. Did web restart after the ConfigMap changed?",
                   expected="200 ok", actual=f"{code} {body.strip()[:60]}")
    code, body = http_get(f"{BOARD}/api/stops")
    if code != 200 or body.count('"route"') != 6:
        raise Fail("/api/stops through nginx should list the six stops.", expected="6 stops", actual=f"{code} {body[:100]}")
    return "nginx's config lives in a ConfigMap now: a change is a new ConfigMap and a restart, not a new image."

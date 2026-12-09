"""Chapter 15: Busboard's Gateway and HTTPRoute (served by Traefik on the node's port 80), and a 90/10 canary."""
import json

from common import Fail, get, http_get, need

HOST = {"Host": "board.varunpur.local"}
URL = "http://127.0.0.1"


def _conds(obj: dict) -> dict:
    return {c["type"]: c for c in obj.get("status", {}).get("conditions", [])}


def gateway_route(here: str) -> str:
    if get("gatewayclass", "traefik", ns=None) is None:
        raise Fail("There is no GatewayClass traefik: the chapter's setup installs it. Run `sh /lab/setup/15-gateway.sh`.")
    gw = need("gateway", "busboard", how="Fill k8s/gateway.yaml and apply it.")
    g = _conds(gw)
    if g.get("Programmed", {}).get("status") != "True":
        msg = g.get("Accepted", {}).get("message") or g.get("Programmed", {}).get("message")
        raise Fail(f"The Gateway busboard is not Programmed: {msg}. Its listener must use Traefik's web entry point, port 8000.",
                   expected="Programmed=True", actual={k: v.get("status") for k, v in g.items()})
    rt = need("httproute", "board", how="Fill k8s/route.yaml and apply it.")
    parents = rt.get("status", {}).get("parents") or [{}]
    rc = {c["type"]: c for c in parents[0].get("conditions", [])}
    for cond in ("Accepted", "ResolvedRefs"):
        if rc.get(cond, {}).get("status") != "True":
            raise Fail(f"The route board is not {cond}: {rc.get(cond, {}).get('message', 'no status yet')}",
                       expected=f"{cond}=True", actual=rc.get(cond, {}).get("reason"))
    code, page = http_get(f"{URL}/", headers=HOST, wait=10)
    if code != 200 or "Busboard" not in page:
        raise Fail("http://board.varunpur.local/ through the Gateway did not return the board page.", expected=200, actual=f"{code} {page[:60]}")
    code, body = http_get(f"{URL}/api/arrivals", headers=HOST)
    try:
        json.loads(body)
    except ValueError:
        raise Fail("/api/arrivals through the Gateway did not answer JSON: does /api go to the Service api?", actual=f"{code} {body[:80]}")
    code, _ = http_get(f"{URL}/", headers={"Host": "elsewhere.varunpur.local"})
    if code != 404:
        raise Fail("A request for another host name should get 404: the route should match only board.varunpur.local.",
                   expected=404, actual=code)
    return "Busboard has a front door: one Gateway on port 80, one route by host name, / to web and /api to api."


def canary_split(here: str) -> str:
    rt = need("httproute", "board")
    api_rule = next((r for r in rt["spec"].get("rules", []) if any(m.get("path", {}).get("value") == "/api" for m in r.get("matches", []))), None)
    weights = {b.get("name"): b.get("weight", 1) for b in (api_rule or {}).get("backendRefs", [])}
    if weights != {"api": 90, "api-canary": 10}:
        raise Fail("The /api rule should send weight 90 to api and 10 to api-canary.", expected={"api": 90, "api-canary": 10}, actual=weights)
    d = need("deployment", "api-canary", how="Apply k8s/api-canary.yaml.")
    if d.get("status", {}).get("readyReplicas", 0) < 1:
        raise Fail("api-canary has no ready pod yet.", expected="1 ready")
    canary = 0
    for _ in range(200):
        _, body = http_get(f"{URL}/api/arrivals", headers=HOST)
        canary += '"served_by":"api-canary' in body
    share = canary / 2
    if not 3 <= share <= 20:
        raise Fail(f"Of 200 requests, {canary} reached the canary ({share:.0f}%); with weights 90/10 it should be near 10%.",
                   expected="3% to 20%", actual=f"{share:.0f}%")
    return f"Of 200 requests through the Gateway, {canary} reached the canary: {share:.0f}%, from two numbers in the route."

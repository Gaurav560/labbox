"""Chapter 15: Busboard's Gateway and HTTPRoute (served by Traefik on the node's port 80), and a 90/10 canary."""
import json
import time

from common import Fail, get, http_get, need, pod_problem, pods_of

HOST = {"Host": "board.varunpur.local"}
URL = "http://127.0.0.1"


def _conds(obj: dict) -> dict:
    return {c["type"]: c for c in obj.get("status", {}).get("conditions", [])}


def _settled(read, seconds: int = 15) -> dict:
    """The conditions that read() finds, once they are about the object as it is now (Traefik needs a moment after an apply)."""
    for _ in range(seconds):
        obj, conds = read()
        gen = obj["metadata"].get("generation")
        if conds and all(c.get("observedGeneration", gen) == gen for c in conds.values()):
            return conds
        time.sleep(1)
    return conds


def _route_conds() -> tuple[dict, dict]:
    rt = need("httproute", "board", how="Fill k8s/route.yaml and apply it.")
    parents = rt.get("status", {}).get("parents") or [{}]
    return rt, {c["type"]: c for c in parents[0].get("conditions", [])}


def _backends(rule: dict | None) -> dict:
    return {b.get("name"): b.get("weight", 1) for b in (rule or {}).get("backendRefs", [])}


def _rule_for(rt: dict, path: str) -> dict | None:
    """The rule that takes this path prefix. A rule without matches takes everything, like /."""
    for r in rt["spec"].get("rules", []):
        paths = [m.get("path", {}).get("value", "/").rstrip("/") or "/" for m in r.get("matches") or [{}]]
        if path in paths:
            return r
    return None


def gateway_route(here: str) -> str:
    if get("gatewayclass", "traefik", ns=None) is None:
        raise Fail("There is no GatewayClass traefik: the chapter's setup installs it. Run `sh /lab/setup/15-gateway.sh`.",
                   expected="gatewayclass/traefik", actual="none")

    def gateway():
        gw = need("gateway", "busboard", how="Fill k8s/gateway.yaml and apply it.")
        return gw, _conds(gw)

    g = _settled(gateway)
    if g.get("Programmed", {}).get("status") != "True":
        said = g.get("Accepted", {}).get("message") or g.get("Programmed", {}).get("message") or "no status yet"
        spec = need("gateway", "busboard")["spec"]
        if spec.get("gatewayClassName") != "traefik":
            raise Fail(f"No controller takes the Gateway busboard: nobody serves the class {spec.get('gatewayClassName')}. `kubectl get gatewayclass` lists the classes of this "
                       "cluster.", expected="a class that exists", actual=spec.get("gatewayClassName"))
        ports = [ln.get("port") for ln in spec.get("listeners", [])]
        raise Fail(f"Traefik cannot serve the Gateway busboard. It says: {said}. Compare the port of its listener with the two practice Gateways "
                   "of this chapter.", expected="Programmed=True", actual=f"listener port {ports}, " + ", ".join(f"{k}={v.get('status')}" for k, v in g.items()))
    rc = _settled(_route_conds)
    for cond, means in (("Accepted", "the Gateway has not taken the route"), ("ResolvedRefs", "a backend of the route cannot be found")):
        if rc.get(cond, {}).get("status") != "True":
            raise Fail(f"The route board is not {cond}, so {means}. It says: {rc.get(cond, {}).get('message') or 'no status yet'}",
                       expected=f"{cond}=True", actual=rc.get(cond, {}).get("reason", "no status"))
    rt, _ = _route_conds()
    if "board.varunpur.local" not in rt["spec"].get("hostnames", []):
        raise Fail("The route board does not name the host board.varunpur.local any more, so it would take requests for other names, too.",
                   expected=["board.varunpur.local"], actual=rt["spec"].get("hostnames", "no hostnames"))
    api, rest = _rule_for(rt, "/api"), _rule_for(rt, "/")
    if api is None or "api" not in _backends(api):
        raise Fail("The route board has no rule that sends the paths below /api to the Service api. Through the web front they would arrive, too, "
                   "but by a longer way.", expected="/api to api", actual=_backends(api) if api else [m.get("path", {}).get("value") for r in rt["spec"].get("rules", []) for m in r.get("matches", [])])
    if rest is None or "web" not in _backends(rest):
        raise Fail("The route board has no rule that sends everything else to the Service web.", expected="/ to web",
                   actual=_backends(rest) if rest else "no rule for /")
    code, page = http_get(f"{URL}/", headers=HOST, wait=10)
    if code != 200 or "Busboard" not in page:
        raise Fail("http://board.varunpur.local/ through the Gateway did not return the board page.", expected=200, actual=f"{code} {page[:60]}")
    code, body = http_get(f"{URL}/api/arrivals", headers=HOST)
    try:
        json.loads(body)
    except ValueError:
        raise Fail("/api/arrivals through the Gateway did not answer with JSON. Which Service gets the paths below /api?", expected="JSON",
                   actual=f"{code} {body[:80]}")
    code, _ = http_get(f"{URL}/", headers={"Host": "elsewhere.varunpur.local"})
    if code != 404:
        raise Fail("A request for another host name should get 404: the route should match only board.varunpur.local.",
                   expected=404, actual=code)
    return "Busboard has a front door: one Gateway on port 80, one route by host name, / to web and /api to api."


def canary_split(here: str) -> str:
    rt, _ = _route_conds()
    rule = _rule_for(rt, "/api")
    weights = _backends(rule)
    if "api-canary" not in weights:
        raise Fail("The rule for /api sends nothing to the Service api-canary yet. A rule may have several backends.",
                   expected="two backends", actual=sorted(weights) or "no rule for /api")
    if set(weights) != {"api", "api-canary"}:
        raise Fail("The rule for /api should have exactly two backends, the Services api and api-canary.", expected=["api", "api-canary"], actual=sorted(weights))
    total = sum(weights.values())
    if total == 0 or weights["api"] / total != 0.9:
        share = f"{100 * weights['api-canary'] / total:.0f} of 100" if total else "none"
        raise Fail(f"With these weights the canary gets {share} requests. The task asks for ten of a hundred.", expected="10 of 100",
                   actual=f"api {weights['api']}, api-canary {weights['api-canary']}")
    d = need("deployment", "api-canary", how="Apply k8s/api-canary.yaml.")
    if d.get("status", {}).get("readyReplicas", 0) < 1:
        pods = pods_of("app.kubernetes.io/component=api-canary")
        raise Fail("The canary has no ready pod, so its share of the requests fails.", expected="1 ready pod", actual=pod_problem(pods[-1]) if pods else "no pod")
    canary = 0
    for _ in range(200):
        _, body = http_get(f"{URL}/api/arrivals", headers=HOST)
        canary += '"served_by":"api-canary' in body
    share = canary / 2
    if not 3 <= share <= 20:
        raise Fail(f"Of 200 requests, {canary} reached the canary ({share:.0f}%); with weights 90/10 it should be near 10%.",
                   expected="3% to 20%", actual=f"{share:.0f}%")
    return f"Of 200 requests through the Gateway, {canary} reached the canary: {share:.0f}%, from two numbers in the route."

"""Chapter 15: Busboard's Gateway and HTTPRoute (served by Traefik on the node's port 80), and a 90/10 canary."""
import difflib
import json
import time
import urllib.error
import urllib.request

from common import Fail, get, need, pod_problem, pods_of

URL = "http://127.0.0.1"


class _Stay(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer like any other: Check does not follow it (no DNS server knows the names behind it)."""

    def redirect_request(self, *_):
        return None


_DOOR = urllib.request.build_opener(urllib.request.ProxyHandler({}), _Stay)
# Traefik names some reasons why it does not take a route without a word of explanation.
REASONS = {"NoMatchingParent": "its parentRefs ask for a listener that the Gateway busboard does not have (sectionName and port have to fit the listener's name and port)",
           "NoMatchingListenerHostname": "the listener of the Gateway is there for another host name (its `hostname`), so no request for this route gets in",
           "NotAllowedByListeners": "the listener of the Gateway lets no routes from this namespace in (its `allowedRoutes`)"}


def _ask(path: str, host: str = "board.varunpur.local", server: str = "", code: int = 0) -> tuple[int, str, str]:
    """One request through the front door: the code, the text, and the server that signs the answer (`nginx/...` is the web front, `uvicorn` the API itself). With server or
    code it asks for some seconds until it gets what is wanted: Traefik works with a changed route only a moment after it has taken it."""
    deadline, got = time.time() + (8 if server or code else 0), None
    while True:
        try:
            with _DOOR.open(urllib.request.Request(URL + path, headers={"Host": host}), timeout=10) as r:
                got = r.status, r.read().decode("utf-8", errors="replace"), r.headers.get("server", "")
        except urllib.error.HTTPError as e:
            got = e.code, e.read().decode("utf-8", errors="replace"), e.headers.get("server", "")
        except OSError as e:
            got = 0, f"Nothing answered at {URL}{path} ({getattr(e, 'reason', e)}).", ""
        if (got[2].startswith(server) and code in (0, got[0]) and got[0]) or time.time() >= deadline:
            break
        time.sleep(0.5)
    if not got[0]:
        raise Fail(got[1], expected="an answer", actual="no answer")
    return got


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
    """The rule that takes this path and everything below it. A rule without matches takes everything, like /. (A rule that looks at a header, too, is for some requests only.)"""
    for r in rt["spec"].get("rules", []):
        paths = [m.get("path", {}).get("value", "/").rstrip("/") or "/" for m in r.get("matches") or [{}]
                 if m.get("path", {}).get("type", "PathPrefix") != "Exact" and not set(m) & {"headers", "queryParams", "method"}]
        if path in paths:
            return r
    return None


def _matches(rt: dict) -> list[str]:
    """What the rules of a route look at, for a message."""
    return [f"{m.get('path', {}).get('type', 'PathPrefix')} {m.get('path', {}).get('value', '/')} -> {', '.join(_backends(r)) or 'no Service'}"
            for r in rt["spec"].get("rules", []) for m in r.get("matches") or [{}]]


def _exact(rt: dict, path: str) -> bool:
    """Is there a rule for this path alone, and nothing below it?"""
    return any(m.get("path", {}).get("type") == "Exact" and (m["path"].get("value", "/").rstrip("/") or "/") == path for r in rt["spec"].get("rules", []) for m in r.get("matches") or [])


def _web_alone(rt: dict) -> None:
    """The rule for / sends everything to web, and nothing to somebody else."""
    others = [n for n, w in _backends(_rule_for(rt, "/")).items() if n != "web" and w]
    if others:
        raise Fail(f"The rule for / sends some of the requests to {others[0]}. Everything outside of /api belongs to web alone, as before. (The canary gets its share in the rule for /api.)",
                   expected="/ to web alone", actual=_matches(rt))


def gateway_route(here: str) -> str:
    if get("gatewayclass", "traefik", ns=None) is None:
        raise Fail("There is no GatewayClass traefik: the chapter's setup installs it. Run `sh /lab/setup/15-gateway.sh`.",
                   expected="gatewayclass/traefik", actual="none")

    def gateway():
        gw = need("gateway", "busboard", how="Fill k8s/gateway.yaml and apply it.")
        return gw, _conds(gw)

    g = _settled(gateway)
    if g.get("Programmed", {}).get("status") != "True":
        gw = need("gateway", "busboard")
        spec, doors = gw["spec"], [c for ln in gw.get("status", {}).get("listeners") or [] for c in ln.get("conditions") or [] if c.get("status") == "False" and c.get("message")]
        said = (doors[0]["message"] if doors else "") or g.get("Accepted", {}).get("message") or g.get("Programmed", {}).get("message") or "no status yet"
        if spec.get("gatewayClassName") != "traefik":
            raise Fail(f"No controller takes the Gateway busboard: nobody serves the class {spec.get('gatewayClassName')}. `kubectl get gatewayclass` lists the classes of this "
                       "cluster.", expected="a class that exists", actual=spec.get("gatewayClassName"))
        doors = ", ".join(f"{ln.get('protocol')} on port {ln.get('port')}" for ln in spec.get("listeners", []))
        other = next((ln.get("protocol") for ln in spec.get("listeners", []) if ln.get("protocol") != "HTTP"), "")
        raise Fail(f"Traefik cannot serve the Gateway busboard. It says: {said.rstrip('.')}. " + (f"The task asks for plain HTTP, and this listener wants {other}." if other else
                   "Compare the port of its listener with the two practice Gateways of this chapter."), expected="Programmed=True", actual=f"a listener for {doors or 'nothing'}")
    parents = [f"{p.get('namespace', 'busboard')}/{p.get('name')}" for p in _route_conds()[0]["spec"].get("parentRefs") or []]
    if "busboard/busboard" not in parents:
        raise Fail("The route board does not belong to the Gateway busboard, so nobody serves it. Its parentRefs name the Gateway.", expected="parentRefs: name: busboard", actual=parents or "no parentRefs")
    rc = _settled(_route_conds)
    for cond, means in (("Accepted", "the Gateway has not taken the route"), ("ResolvedRefs", "a backend of the route cannot be found")):
        if rc.get(cond, {}).get("status") != "True":
            raise Fail(f"The route board is not {cond}, so {means}. It says: {rc.get(cond, {}).get('message') or REASONS.get(rc.get(cond, {}).get('reason'), 'no status yet')}",
                       expected=f"{cond}=True", actual=rc.get(cond, {}).get("reason", "no status"))
    rt, _ = _route_conds()
    names = rt["spec"].get("hostnames", [])
    if "board.varunpur.local" not in names:
        raise Fail("The route board does not name the host board.varunpur.local any more" + (", so it takes the requests for every name there is." if not names else
                   f", but {', '.join(names)}, so it takes other names, too." if any("*" in n for n in names) else f", but {', '.join(names)}, and that is what a passenger would have to type."),
                   expected=["board.varunpur.local"], actual=names or "no hostnames")
    api, rest = _rule_for(rt, "/api"), _rule_for(rt, "/")
    for path in ("/api/stops", "/api/arrivals"):            # who answers decides, and not how the rule is written
        code, body, server = _ask(path, server="uvicorn")
        if server.startswith("uvicorn"):
            continue
        if api is None and _exact(rt, "/api"):
            raise Fail("Your rule takes the path /api alone (type Exact), and the board asks for /api/arrivals. Which type means a path and everything below it?",
                       expected="type: PathPrefix", actual="type: Exact, value: /api")
        if api is None or "api" not in _backends(api):
            raise Fail("The route board has no rule that sends the paths below /api to the Service api. " + ("Through the web front they arrive, too, but by a longer way."
                       if server.startswith("nginx") else ""), expected="/api to api", actual=_matches(rt) or "no rules")
        raise Fail(f"Your rule for /api is there, and {path} through the Gateway was not answered by the API. "
                   + ("Are the API's pods ready (`kubectl get pods -n busboard`)?" if code >= 500 else "Does another rule of the route take this path first?"),
                   expected="an answer from the API", actual=f"{code} {server or 'from Traefik'} {body[:80]}")
    try:
        fine = code == 200 and "routes" in json.loads(body)
    except ValueError:
        fine = False
    if not fine:
        raise Fail("The API answers behind the Gateway, but not with the arrivals. It wants to see the path as the passenger wrote it, /api/arrivals. Does a filter of your rule change it on the way?",
                   expected="200 and the arrivals", actual=f"{code} {body[:80]}")
    for path in ("/", "/labbox-check"):
        code, page, server = _ask(path, server="nginx")
        if server.startswith("nginx") and code == 200 and "Busboard" in page:
            continue
        if rest is None or "web" not in _backends(rest):
            raise Fail("The route board has no rule that sends everything else to the Service web." + (" A rule of the type Exact takes the path / alone, and nothing below it." if _exact(rt, "/") else ""),
                       expected="PathPrefix / to web", actual=_matches(rt))
        raise Fail(f"http://board.varunpur.local{path} through the Gateway did not return the board's page.", expected="200, from nginx", actual=f"{code} {server or 'from Traefik'} {page[:60]}")
    _web_alone(rt)
    code, _, _ = _ask("/", host="elsewhere.varunpur.local", code=404)
    if code != 404:
        raise Fail("A request for another host name should get 404: the route should match only board.varunpur.local.",
                   expected=404, actual=code)
    return "Busboard has a front door: one Gateway on port 80, one route by host name, / to web and /api to api."


def canary_split(here: str) -> str:
    rc = _settled(_route_conds)
    rt, _ = _route_conds()
    rule = _rule_for(rt, "/api") or next((r for r in rt["spec"].get("rules", []) if "api-canary" in _backends(r)), None)
    weights = _backends(rule)
    if "api-canary" not in weights:
        near = difflib.get_close_matches("api-canary", [n for n in weights if n != "api"], n=1, cutoff=0.7)
        raise Fail("The rule for /api sends nothing to the Service api-canary yet. " + (f"It names {near[0]}: is that a typing mistake?" if near else "A rule may have several backends."),
                   expected="two backends", actual=sorted(weights) or "no rule for /api")
    if set(weights) != {"api", "api-canary"}:
        raise Fail("The rule for /api should have exactly two backends, the Services api and api-canary.", expected=["api", "api-canary"], actual=sorted(weights))
    total = sum(weights.values())
    if total == 0 or weights["api"] / total != 0.9:
        share = f"{100 * weights['api-canary'] / total:.0f} of 100" if total else "none"
        raise Fail(f"With these weights the canary gets {share} requests. The task asks for ten of a hundred.", expected="10 of 100",
                   actual=f"api {weights['api']}, api-canary {weights['api-canary']}")
    _web_alone(rt)
    d = need("deployment", "api-canary", how="Apply k8s/api-canary.yaml.")
    if d.get("status", {}).get("readyReplicas", 0) < 1:
        pods = pods_of("app.kubernetes.io/component=api-canary")
        raise Fail("The canary has no ready pod, so its share of the requests fails.", expected="1 ready pod", actual=pod_problem(pods[-1]) if pods else "no pod")
    if rc.get("ResolvedRefs", {}).get("status") == "False":
        raise Fail(f"The weights are right, and one of the two backends cannot be found, so its share of the requests fails. The route says: {rc['ResolvedRefs'].get('message')}",
                   expected="ResolvedRefs=True", actual=rc["ResolvedRefs"].get("reason"))

    def one() -> str:
        code, body, _ = _ask("/api/arrivals")
        return "canary" if '"served_by":"api-canary' in body else "api" if code == 200 else f"error {code}"
    until = time.time() + 20
    while one() != "canary" and time.time() < until:         # Traefik takes a changed route over a moment after the apply
        time.sleep(0.1)
    got = [one() for _ in range(200)]
    canary, errors = got.count("canary"), [g for g in got if g.startswith("error")]
    if errors:
        raise Fail(f"Of 200 requests, {len(errors)} got no arrivals but an {errors[0]}. Are all pods behind the two Services ready (`kubectl get pods -n busboard`)?", expected="200 answers",
                   actual=f"{canary} from the canary, {got.count('api')} from the API, {len(errors)} errors")
    share = canary / 2
    if not 3 <= share <= 20:
        raise Fail(f"Of 200 requests, {canary} reached the canary ({share:.0f}%); with weights 90/10 it should be near 10%.",
                   expected="3% to 20%", actual=f"{share:.0f}%")
    return f"Of 200 requests through the Gateway, {canary} reached the canary: {share:.0f}%, from two numbers in the route."

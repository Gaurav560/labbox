"""Chapter 18: default deny in busboard, DNS allowed, the board working, and the connection matrix enforced."""
import functools
import json
import time
from concurrent.futures import ThreadPoolExecutor

from common import Fail, chosen, get, http_get, items, kubectl, label_slip, probe

HOST = {"Host": "board.varunpur.local"}
COMPONENT = "app.kubernetes.io/component"
WAY = {"Ingress": "way in", "Egress": "way out"}
NAMED = {("UDP", "dns"), ("TCP", "dns-tcp")}         # port 53 by the names that CoreDNS's pods give it


def _everyone(policy: dict) -> bool:
    return policy["spec"].get("podSelector") in ({}, None)


def _types(policy: dict) -> list[str]:
    return policy["spec"].get("policyTypes") or ["Ingress"]


def _closes(policy: dict, direction: str) -> bool:
    """Is this policy about every pod in this direction, without allowing anything?"""
    return _everyone(policy) and direction in _types(policy) and not policy["spec"].get(direction.lower())


@functools.lru_cache
def _spaces() -> dict[str, dict]:
    """Every namespace with its labels."""
    return {n["metadata"]["name"]: n["metadata"].get("labels", {}) for n in items("namespaces", ns=None)}


@functools.lru_cache
def _system_pods() -> dict[str, dict]:
    """The pods of kube-system with their labels."""
    return {p["metadata"]["name"]: p["metadata"].get("labels", {}) for p in items("pods", "kube-system")}


def _port(entry: dict) -> str:
    """One entry of `ports`, as a learner would say it: UDP 53."""
    port, end = entry.get("port"), entry.get("endPort")
    return f"{entry.get('protocol', 'TCP')} {'every port' if port is None else port}" + (f" to {end}" if end not in (None, port) else "")


def _opens_53(entry: dict) -> str:
    """The protocol whose port 53 this entry of `ports` opens, or nothing."""
    proto, port, end = entry.get("protocol", "TCP"), entry.get("port"), entry.get("endPort")
    return proto if port is None or (proto, port) in NAMED or (isinstance(port, int) and port <= 53 <= (end or port)) else ""


def _only_53(entry: dict) -> bool:
    return _port(entry) in ("UDP 53", "TCP 53") or (entry.get("protocol", "TCP"), entry.get("port")) in NAMED


def _to_slip(to: list[dict]) -> str:
    """Why these items do not mean CoreDNS's pods and nobody else, as a sentence, or nothing."""
    if any(t.get("namespaceSelector") and "podSelector" not in t for t in to) and any(t.get("podSelector") and "namespaceSelector" not in t for t in to):
        return "Its namespace and its pods stand in two items (two dashes), so one of the two is enough. Put them into one item."
    spaces, pods = _spaces(), _system_pods()
    for t in to:
        ns, pod = t.get("namespaceSelector"), t.get("podSelector")
        if "ipBlock" in t:
            return ("It names an address. Policies look at the addresses of the pods, not at the one of the Service, and a pod gets a new one whenever it is made anew. "
                    "Name CoreDNS's pods by their namespace and their label.")
        if ns is None:
            return "Its namespace is missing: a podSelector alone looks only in busboard, and CoreDNS runs in kube-system."
        if ns == {}:
            return "An empty namespaceSelector means every namespace, and in another namespace a pod can wear any label. Name kube-system."
        there = [n for n, labels in spaces.items() if chosen(ns, labels)]
        if "kube-system" not in there:
            return ("Its namespaceSelector asks for a label that " + (f"only {', '.join(there)} has" if there else "no namespace has")
                    + ". `kubectl get namespace kube-system --show-labels` prints the one that kube-system carries.")
        if len(there) > 1:
            return f"Its namespaceSelector chooses more than kube-system: {', '.join(there)}."
        if not pod:
            return "It names the namespace and no pods, so port 53 is open to every pod of kube-system. The pods of CoreDNS carry k8s-app: kube-dns."
        got = [n for n, labels in pods.items() if chosen(pod, labels)]
        if not any(pods[n].get("k8s-app") == "kube-dns" for n in got):
            return "Its podSelector asks for a label that CoreDNS's pods do not have. They carry k8s-app: kube-dns."
        if more := [n for n in got if pods[n].get("k8s-app") != "kube-dns"]:
            return f"Its podSelector chooses more than CoreDNS's pods: {', '.join(more)}, too."
    return ""


def _is_dns(rule: dict) -> bool:
    """Is this rule about DNS? It has port 53, or no port at all and CoreDNS's pods as the only ones it leads to."""
    ports = rule.get("ports") or []
    return any(map(_opens_53, ports)) or (not ports and bool(rule.get("to")) and not _to_slip(rule["to"]))


def _dns_rule(pols: list[dict]) -> None:
    """Every pod may ask CoreDNS, and only CoreDNS, on port 53."""
    rules = [(p["metadata"]["name"], r) for p in pols if _everyone(p) for r in p["spec"].get("egress") or []]
    dns = [(n, r) for n, r in rules if _is_dns(r)]
    if not dns:
        for p in pols:
            if not _everyone(p) and any(_is_dns(r) for r in p["spec"].get("egress") or []):
                raise Fail(f"The policy {p['metadata']['name']} opens port 53 for some pods only. Every pod of busboard needs names.", expected="podSelector: {}", actual=p["spec"].get("podSelector"))
        for n, r in rules:
            if r.get("to") and not _to_slip(r["to"]):
                raise Fail(f"The policy {n} lets every pod go to CoreDNS, but not on the port where CoreDNS listens.", expected="port 53, UDP and TCP",
                           actual=[_port(x) for x in r["ports"]])
        raise Fail("Everything is closed, also the way to CoreDNS: no policy allows egress on port 53, so no pod in busboard can look up a name "
                   "(k8s/01-dns.yaml).", expected="egress on port 53 to CoreDNS", actual="no rule with port 53")
    open_ = {_opens_53(x) for _, r in dns for x in r.get("ports") or [{"protocol": "UDP", "port": 53}, {"port": 53}]}
    if missing := [proto for proto in ("UDP", "TCP") if proto not in open_]:
        raise Fail(f"The policy {dns[0][0]} opens port 53 without {' and '.join(missing)}. DNS asks by UDP, and gets long answers by TCP. (A port without a "
                   "protocol means TCP.)", expected="port 53 for UDP and for TCP", actual=[_port(x) for _, r in dns for x in r["ports"]])
    for name, r in dns:
        if not r.get("to"):
            raise Fail(f"The policy {name} opens port 53 to every address there is, inside of the cluster and outside. The rule should say `to` whom: CoreDNS's pods.",
                       expected="to: the pods k8s-app=kube-dns in kube-system", actual="no `to` in the rule")
        if slip := _to_slip(r["to"]):
            raise Fail(f"The policy {name} does not send DNS to CoreDNS's pods and only there. {slip}", expected="one item: namespace kube-system AND pods k8s-app=kube-dns",
                       actual=json.dumps(r["to"])[:200])
        ports = [_port(x) for x in r.get("ports") or [] if not _only_53(x)]
        if ports or not r.get("ports"):
            raise Fail(f"Names work with the policy {name}, and its rule opens more of CoreDNS than the task asks for: "
                       + (f"{', '.join(ports)}, too." if ports else "it has no `ports`, and that means every port."), expected="port 53 alone, UDP and TCP", actual=ports or "every port")


def _no_more(pols: list[dict], everything: bool = False) -> None:
    """Policies add up: another rule in a policy for every pod opens again what default-deny closes. With everything, only a rule that is empty."""
    for p in filter(_everyone, pols):
        name = p["metadata"]["name"]
        for direction, way in WAY.items():
            for r in p["spec"].get(direction.lower()) or []:
                empty = not any(r.get(k) for k in ("from", "to", "ports"))
                if (everything and not empty) or (direction == "Egress" and _is_dns(r)):
                    continue
                what = "it lists an empty rule, and that allows everything" if empty else "it lists one more rule"
                raise Fail(f"default-deny closes everything, and the policy {name} opens the {way} again for every pod of busboard: {what}. Policies add up. "
                           + ("Take that rule out: the task asks for one rule, the one for DNS." if name == "allow-dns" else
                              f"Is it left from a try? `kubectl delete networkpolicy {name} -n busboard`"), expected="no rule for every pod but the one for DNS", actual=json.dumps(r)[:200])


def policies_in_place(here: str) -> str:
    pols, files = items("networkpolicies"), {"default-deny": "k8s/00-default-deny.yaml", "allow-dns": "k8s/01-dns.yaml"}
    by_name = {p["metadata"]["name"]: p for p in pols}
    lost = [(p["metadata"]["name"], p["metadata"]["namespace"]) for p in items("networkpolicies", ns=None) if p["metadata"]["name"] in files and p["metadata"]["namespace"] != "busboard"]
    for name, ns in lost:
        if name not in by_name or ns == "kube-system":
            raise Fail(f"The policy {name} is in the namespace {ns}" + (", where it counts for the pods of the cluster itself: Traefik and CoreDNS." if ns == "kube-system" else ", so it counts for the pods there.")
                       + (f" It belongs in busboard: {files[name]} needs the line `namespace: busboard` under metadata. Apply the file, and take the lost one away: " if name not in by_name else
                          " The one in busboard is right. This one is left from an earlier try: ") + f"`kubectl delete networkpolicy {name} -n {ns}`.", expected=f"{name} in busboard", actual=f"{name} in {ns}")
    open_ = [d for d in WAY if not any(_closes(p, d) for p in pols)]
    if open_:
        ways = " and the ".join(WAY[d] for d in open_)
        if "default-deny" not in by_name:
            raise Fail(f"There is no policy yet that closes the {ways} for every pod of busboard ({files['default-deny']}).", expected="networkpolicy/default-deny", actual=sorted(by_name) or "no policies")
        deny = by_name["default-deny"]
        if not _everyone(deny):
            raise Fail("The policy default-deny is about some of the pods only. An empty podSelector ({}) means every pod, also one that nobody has thought of.",
                       expected="podSelector: {}", actual=deny["spec"]["podSelector"])
        if any(d not in _types(deny) for d in open_):
            raise Fail(f"The policy default-deny does not speak about the {ways}: its policyTypes name {' and '.join(_types(deny))} only. (Without the line, Kubernetes takes Ingress alone.) "
                       "The task asks for both directions in this policy.", expected="policyTypes: Ingress and Egress", actual=_types(deny))
        raise Fail(f"The policy default-deny is there, and it does not close the {ways}: it lists a rule, and an empty rule allows everything. Leave ingress and egress out.",
                   expected="no rules", actual={k: json.dumps(deny["spec"][k])[:100] for k in ("ingress", "egress") if deny["spec"].get(k)})
    _no_more(pols, everything=True)
    _dns_rule(pols)
    _no_more(pols)
    for name, file in files.items():
        if name not in by_name:
            raise Fail(f"Your policies do what they should, and none of them is called {name}. Correct the name in {file}, apply the file, and delete the policy with the old name.",
                       expected=f"networkpolicy/{name}", actual=sorted(by_name))
        if slip := label_slip(by_name[name]["metadata"].get("labels"), {"app.kubernetes.io/part-of": "busboard"}):
            raise Fail(f"Both policies do what they should. One thing is left, point 3 of the task: {name} {slip} ({file}, under metadata).", expected="app.kubernetes.io/part-of=busboard",
                       actual=by_name[name]["metadata"].get("labels") or "no labels")
    code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, wait=25, timeout=10)
    deadline, data = time.time() + 40, None
    while True:
        try:
            data = json.loads(body) if code == 200 else None
        except ValueError:
            data = None
        if data and data.get("source") == "live" and data.get("age_s", 99) < 10:
            tidy = "".join(f" (One thing to tidy up: there is a policy {n} in the namespace {ns}, too, from an earlier try. `kubectl delete networkpolicy {n} -n {ns}`)" for n, ns in lost[:1])
            if "Ingress" in _types(by_name["allow-dns"]):
                tidy += (" (One thing to know: allow-dns speaks about the way in as well. Without the line policyTypes, or with both words in it, a policy with an egress rule counts for "
                         "both directions. Here it changes nothing, because default-deny closes the way in already.)")
            return "Everything in busboard is denied by default, and the board still runs: every connection it needs is allowed by name." + tidy
        if time.time() > deadline:
            break
        time.sleep(2)
        code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, timeout=10)
    absent = [n for n in ("api", "cache", "db", "feed", "web") if n not in by_name]
    if absent:
        raise Fail(f"Your two policies are right, and the policies that open the board's own connections are not in the cluster yet: {', '.join(absent)}. Apply the whole folder: "
                   "`kubectl apply -f k8s/`.", expected="200 and fresh arrivals", actual=f"{code} {body[:80]}" if data is None else f"{data.get('source')}, {data.get('age_s')} s old")
    if data is None:
        raise Fail("Your two policies are right, and the board does not answer through the Gateway: may Traefik reach the API, and the API its Redis? "
                   "Apply the whole folder k8s/ of this chapter; the other files open those connections.", expected="200 and JSON", actual=f"{code} {body[:80]}")
    raise Fail("The board answers, but its arrivals are not fresh: may the feed reach Redis? (feed.yaml and cache.yaml)", expected="live, under 10 s old",
               actual=f"{data.get('source')}, {data.get('age_s')} s old")


NEEDED = [("web", "api", 80), ("api", "db", 5432), ("api", "cache", 6379), ("feed", "cache", 6379),
          ("api-canary", "db", 5432), ("api-canary", "cache", 6379), ("migrate", "db", 5432), ("backup", "db", 5432)]
UNNEEDED = [("outside", "db", 5432), ("outside", "cache", 6379), ("web", "db", 5432), ("web", "cache", 6379), ("feed", "db", 5432), ("none", "api", 80), ("none", "db", 5432),
            ("none", "cache", 6379), ("migrate", "cache", 6379), ("backup", "cache", 6379)]
IN = {"db": "db.yaml", "cache": "cache.yaml", "api": "api.yaml"}
OUT = {"web": "web.yaml", "api": "api.yaml", "api-canary": "api.yaml", "feed": "feed.yaml", "migrate": "jobs.yaml", "backup": "jobs.yaml"}
POD_PORT = {"api": 8080, "db": 5432, "cache": 6379}
WHO = {"none": "a pod without a component", "outside": "a pod of another namespace that calls itself api"}
# While Check knocks, its own test pods may send anywhere, so that the way in at the other end decides.
_WIDE = {"apiVersion": "v1", "kind": "List", "items": [
    {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "labbox-check", "namespace": ns},
     "spec": {"podSelector": {"matchLabels": {"labbox.check": "wide"}}, "policyTypes": ["Egress"], "egress": [{}]}} for ns in ("busboard", "default")]}


def _labels(frm: str) -> dict:
    """The labels of a component's pods. `none` has no component, and `outside` is a pod in another namespace that calls itself api."""
    return {"app.kubernetes.io/part-of": "busboard"} | ({} if frm == "none" else {COMPONENT: "api" if frm == "outside" else frm})


def _knock(frm: str, needed: bool, seconds: int = 15) -> dict[tuple[str, str, int], str]:
    """`open` or `blocked` for all connections of one component, tried side by side from a throwaway pod that wears its label."""
    edges, outside = [e for e in (NEEDED if needed else UNNEEDED) if e[0] == frm], frm == "outside"
    dot = ".busboard" if outside else ""
    # The policies count for a new pod only after a moment. A pod that should get in keeps on trying. A pod that should not first waits until its own way out is open:
    # web lets everybody in. (Without `timeout`, one question to a DNS that does not answer yet takes 10 seconds and more.)
    ready = "" if needed else f"end=$(($(now) + 12)); until try web{dot} 8080 || [ $(now) -ge $end ]; do sleep 1; done; "
    script = (f"now() {{ date +%s; }}; try() {{ timeout 4 nc -z -w 2 $1 $2; }}; sleep 2; {ready}end=$(($(now) + {seconds if needed else 5})); "
              "knock() { while [ $(now) -lt $end ]; do if try $1 $2; then echo $1 $2 open; return; fi; sleep 1; done; echo $1 $2 blocked; }; "
              + " ".join(f"knock {h}{dot} {p} &" for _, h, p in edges) + " wait")
    _, out = probe(["sh", "-c", script], ns="default" if outside else "busboard", labels=_labels(frm) | ({} if needed else {"labbox.check": "wide"}))
    said = {tuple(x.split()[:2]): x.split()[2] for x in out.splitlines() if len(x.split()) == 3 and x.split()[2] in ("open", "blocked")}
    return {e: said.get((f"{e[1]}{dot}", str(e[2])), out.strip()[-160:] or "no answer") for e in edges}


def _allowed_by(pols: list[dict], direction: str, me: str, other: str, port: int, spaces: dict) -> list[str] | None:
    """The policies that allow a connection at one of its ends, read from what they say. None: no policy is about this pod in this direction, so everything is allowed there."""
    way = "from" if direction == "Ingress" else "to"

    def means(item: dict) -> bool:
        ns = item.get("namespaceSelector")
        return "ipBlock" not in item and (other != "outside" if ns is None else chosen(ns, spaces["default" if other == "outside" else "busboard"])) and chosen(item.get("podSelector"), _labels(other))

    def fits(rule: dict) -> bool:
        return (not rule.get(way) or any(map(means, rule[way]))) and (not rule.get("ports") or any(isinstance(p.get("port", port), str) or p.get("port", port) == port for p in rule["ports"]))
    about = [p for p in pols if direction in _types(p) and chosen(p["spec"].get("podSelector"), _labels(me))]
    return [p["metadata"]["name"] for p in about if any(map(fits, p["spec"].get(direction.lower()) or []))] if about else None


def _and(words: list[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def connection_matrix(here: str) -> str:
    edges = NEEDED + UNNEEDED
    pols, spaces = items("networkpolicies"), _spaces()
    pols = [p for p in pols if p["metadata"]["name"] != "labbox-check"]
    ends = {e: (_allowed_by(pols, "Egress", e[0], e[1], POD_PORT[e[1]], spaces) if e in NEEDED else None, _allowed_by(pols, "Ingress", e[1], e[0], POD_PORT[e[1]], spaces)) for e in edges}
    kubectl("apply", "-f", "-", stdin=json.dumps(_WIDE), check=True)
    try:
        got: dict[tuple[str, str, int], str] = {}
        with ThreadPoolExecutor(4) as pool:
            for part in pool.map(lambda x: _knock(*x), sorted({(e[0], e in NEEDED) for e in edges}, key=lambda x: not x[1])):
                got |= part
        shut = [e for e in NEEDED if got[e] != "open"]
        if not any([] in ends[e] for e in shut):                # the policies allow all of them: a busy machine gets a second try, and more time
            for frm in {e[0] for e in shut}:
                got |= {e: x for e, x in _knock(frm, True, 40).items() if got[e] != "open"}
    finally:
        for ns in ("busboard", "default"):
            kubectl("delete", "networkpolicy", "labbox-check", "-n", ns, "--ignore-not-found", "--wait=false")
    shut = [e for e in NEEDED if got[e] == "blocked"]
    wide = [e for e in UNNEEDED if got[e] == "open"]
    odd = [e for e in edges if got[e] not in ("open", "blocked")]
    if odd and not shut and not wide:
        raise Fail("One of Check's test pods could not try its connection. Press Check again in a minute.", expected="open or blocked",
                   actual="; ".join(f"{f} to {h}: {got[(f, h, p)][:120]}" for f, h, p in odd[:3]))
    if shut or wide:
        says: dict[str, list[str]] = {}
        closed = [e for e in shut if [] in ends[e]]             # what a policy closes. The rest follows from it: an API without its cache is not ready, and answers nobody
        for f, h, p in closed or shut:
            out, into = ends[(f, h, p)]
            why = (f"its own way out is closed: is {OUT[f]} applied?" if out == [] else
                   f"the policies allow it, and nobody answers: does {h} run? `kubectl get pods -n busboard`" if into != [] else
                   IN[h] if any(x["metadata"]["name"] == h for x in pols) else f"there is no policy {h} in the cluster: is {IN[h]} applied?")
            says.setdefault(f"{{0}} cannot reach {h}, and the board needs that ({why})", []).append(f)
        for f, h, p in wide:
            into = ends[(f, h, p)][1]
            why = (f"no policy protects {h}: is {IN[h]} applied?" if into is None else f"the policy {into[0]} allows it, and policies add up" if into and h not in into else IN[h])
            says.setdefault(f"{h} also lets in {{0}}, which {{1}} no business there ({why})", []).append(WHO.get(f, f))
        lines = [k.format(_and(v), "has" if len(v) == 1 else "have") for k, v in says.items()]
        for h in ("db", "cache"):
            spec = (get("networkpolicy", h) or {}).get("spec", {})
            top = spec.get("podSelector")
            if '"NotIn"' in json.dumps(spec.get("ingress")):
                lines.append(f"{IN[h]} lists who may NOT come in, and everybody else may. The task asks for a list of those who may (operator In)")
            if top is not None and not chosen(top, _labels(h)):
                lines.insert(0, f"The policy {h} is about other pods than those of {h}: the podSelector at its top says whom it protects, and should stay as it was. Who may come in stands in its "
                                f"rule, after `from` ({IN[h]})")
        raise Fail(f"Check tried {len(edges)} connections, and {len(shut + wide)} of them went the wrong way. " + ". ".join(lines) + ".",
                   expected="open for what the board needs, blocked for the rest", actual=[f"{f} -> {h} {p}: {got[(f, h, p)]}" for f, h, p in shut + wide])
    for h in ("db", "cache"):       # a list of those who may not come in: right today, and open for whatever joins Busboard tomorrow
        if _allowed_by(pols, "Ingress", h, "newcomer", POD_PORT[h], spaces) != []:
            raise Fail(f"The {len(edges)} connections go the right way today. But {IN[h]} says who may NOT come in, so the next new component of Busboard may. The task asks for it the other way round: "
                       "a list of those who may (operator In).", expected="only the components that the task names", actual="every component that is not on the list")
    bare = [IN[n] for n in ("cache", "db") for r in (get("networkpolicy", n) or {}).get("spec", {}).get("ingress") or [] if not r.get("ports")]
    more = f" (One thing to tidy up: the rule in {' and '.join(dict.fromkeys(bare))} names no port any more, so those pods may knock at every port. The starter had `ports` beside the place of `from`.)" if bare else ""
    return f"{len(edges)} connections tried: the {len(NEEDED)} that the board needs are open, the {len(UNNEEDED)} that it does not are blocked." + more

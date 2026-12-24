"""Chapter 18: default deny in busboard, DNS allowed, the board working, and the connection matrix enforced."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

from common import Fail, http_get, items, kubectl, probe

HOST = {"Host": "board.varunpur.local"}
COMPONENT = "app.kubernetes.io/component"


def _closes(policy: dict, direction: str) -> bool:
    """Is this policy about every pod in this direction, without allowing anything?"""
    s = policy["spec"]
    types = s.get("policyTypes") or ["Ingress"]
    return s.get("podSelector") in ({}, None) and direction in types and not s.get(direction.lower())


def _picks(selector: dict | None, key: str, value: str) -> bool:
    """Does this label selector ask for key=value?"""
    s = selector or {}
    return s.get("matchLabels", {}).get(key) == value or any(
        e.get("key") == key and e.get("operator") == "In" and e.get("values") == [value] for e in s.get("matchExpressions", []))


def _dns_rule(pols: list[dict]) -> None:
    """A rule of a policy for every pod that opens port 53 to CoreDNS, and only to CoreDNS."""
    rules = [(p["metadata"]["name"], p["spec"], r) for p in pols for r in p["spec"].get("egress") or []
             if any(port.get("port") in (53, "dns", "dns-tcp") for port in r.get("ports") or [])]
    if not rules:
        raise Fail("Everything is closed, also the way to CoreDNS: no policy allows egress on port 53, so no pod in busboard can look up a name "
                   "(k8s/01-dns.yaml).", expected="egress on port 53 to CoreDNS", actual="no rule with port 53")
    name, spec, rule = rules[0]
    if spec.get("podSelector") not in ({}, None):
        raise Fail(f"The policy {name} opens port 53 for some pods only. Every pod of busboard needs names.", expected="podSelector: {}", actual=spec.get("podSelector"))
    open_ = {(port.get("protocol", "TCP"), 53) for port in rule.get("ports", []) if port.get("port") in (53, "dns", "dns-tcp")}
    missing = [proto for proto in ("UDP", "TCP") if (proto, 53) not in open_ and not any(
        (port.get("protocol", "TCP"), port.get("port")) == (proto, 53) for _, _, r in rules for port in r.get("ports") or [])]
    if missing:
        raise Fail(f"The policy {name} opens port 53 without {' and '.join(missing)}. DNS asks by UDP, and gets long answers by TCP. (A port without a "
                   "protocol means TCP.)", expected="port 53 for UDP and for TCP", actual=sorted(f"{a} {b}" for a, b in open_))
    to = rule.get("to")
    if not to:
        raise Fail(f"The policy {name} opens port 53 to every address there is, inside of the cluster and outside. The rule should say `to` whom: CoreDNS's pods.",
                   expected="to: the pods k8s-app=kube-dns in kube-system", actual="no `to` in the rule")
    both = [t for t in to if _picks(t.get("namespaceSelector"), "kubernetes.io/metadata.name", "kube-system") and _picks(t.get("podSelector"), "k8s-app", "kube-dns")]
    if not both:
        hint = ("Its namespace and its pods stand in two items (two dashes), so one of the two is enough. Put them into one item." if len(to) > 1 else
                "Its namespace is missing: a podSelector alone looks only in busboard." if to[0].get("podSelector") and not to[0].get("namespaceSelector") else
                "It names the namespace without the pods, or another label than the task." if to[0].get("namespaceSelector") else "")
        raise Fail(f"The policy {name} does not send DNS to CoreDNS's pods only. {hint}".strip(),
                   expected="one item: namespace kube-system AND pods k8s-app=kube-dns", actual=json.dumps(to)[:200])
    if len(to) > 1:
        raise Fail(f"The policy {name} opens port 53 to more than CoreDNS: its `to` has {len(to)} items, and each of them is enough by itself.",
                   expected="one item", actual=json.dumps(to)[:200])


def policies_in_place(here: str) -> str:
    pols = items("networkpolicies")
    open_ = [d for d in ("Ingress", "Egress") if not any(_closes(p, d) for p in pols)]
    if open_:
        everyone = [p for p in pols if p["metadata"]["name"] == "default-deny"]
        why = ""
        if everyone:
            s = everyone[0]["spec"]
            why = (" default-deny is there, but it selects only some of the pods." if s.get("podSelector") not in ({}, None) else
                   " default-deny is there, but it does not name this direction in policyTypes." if any(d not in (s.get("policyTypes") or ["Ingress"]) for d in open_) else
                   " default-deny is there, but it lists a rule, and an empty rule allows everything. Leave ingress and egress out.")
        raise Fail(f"Nothing closes the {' and the '.join({'Ingress': 'way in', 'Egress': 'way out'}[d] for d in open_)} for every pod of busboard yet.{why}",
                   expected="a policy for all pods, Ingress and Egress, that allows nothing", actual=[p["metadata"]["name"] for p in pols] or "no policies")
    _dns_rule(pols)
    code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, wait=25, timeout=10)
    deadline, data = time.time() + 40, None
    while True:
        try:
            data = json.loads(body) if code == 200 else None
        except ValueError:
            data = None
        if data and data.get("source") == "live" and data.get("age_s", 99) < 10:
            return "Everything in busboard is denied by default, and the board still runs: every connection it needs is allowed by name."
        if time.time() > deadline:
            break
        time.sleep(2)
        code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, timeout=10)
    if data is None:
        raise Fail("Your two policies are right, and the board does not answer through the Gateway: may Traefik reach the API, and the API its Redis? "
                   "Apply the whole folder k8s/ of this chapter; the other files open those connections.", expected="200 and JSON", actual=f"{code} {body[:80]}")
    raise Fail("The board answers, but its arrivals are not fresh: may the feed reach Redis? (feed.yaml and cache.yaml)", expected="live, under 10 s old",
               actual=f"{data.get('source')}, {data.get('age_s')} s old")


def _edge(edge: tuple[str, str, int]) -> str:
    """`open` or `blocked`, for one connection from a throwaway pod that wears a component's label. The pods of UNNEEDED may send anywhere
    (the policy _WIDE), so that the way in at the other end decides. `outside` is a pod in the namespace default that calls itself api."""
    frm, host, port = edge
    outside, needed = frm == "outside", edge in NEEDED
    labels = {"app.kubernetes.io/part-of": "busboard", **({} if needed else {"labbox.check": "wide"})}
    if frm != "none":
        labels[COMPONENT] = "api" if outside else frm
    address = f"{host}.busboard" if outside else host
    # The policies count for a new pod only after a second or so: wait first, and keep on trying before the answer is "blocked".
    script = (f"sleep 2; end=$(($(date +%s) + {15 if needed else 5})); while [ $(date +%s) -lt $end ]; do if nc -z -w 2 {address} {port}; "
              "then echo open; exit; fi; sleep 1; done; echo blocked")
    _, out = probe(["sh", "-c", script], ns="default" if outside else "busboard", labels=labels)
    return out.strip().splitlines()[-1] if out.strip() else "no answer"


NEEDED = [("web", "api", 80), ("api", "db", 5432), ("api", "cache", 6379), ("feed", "cache", 6379),
          ("api-canary", "db", 5432), ("api-canary", "cache", 6379), ("migrate", "db", 5432), ("backup", "db", 5432)]
UNNEEDED = [("outside", "db", 5432), ("outside", "cache", 6379), ("web", "db", 5432), ("feed", "db", 5432), ("none", "api", 80), ("none", "cache", 6379)]
FILE = {"db": "db.yaml", "cache": "cache.yaml", "api": "api.yaml"}
WHO = {"none": "a pod without a component", "outside": "a pod of another namespace"}
_WIDE = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "labbox-check", "namespace": "busboard"},
         "spec": {"podSelector": {"matchLabels": {"labbox.check": "wide"}}, "policyTypes": ["Egress"], "egress": [{}]}}


def connection_matrix(here: str) -> str:
    edges = NEEDED + UNNEEDED
    kubectl("apply", "-f", "-", stdin=json.dumps(_WIDE), check=True)
    try:
        with ThreadPoolExecutor(4) as pool:
            got = dict(zip(edges, pool.map(_edge, edges)))
    finally:
        kubectl("delete", "networkpolicy", "labbox-check", "-n", "busboard", "--ignore-not-found", "--wait=false")
    odd = [e for e in edges if got[e] not in ("open", "blocked")]
    if odd:
        raise Fail("One of Check's test pods could not try its connection. Press Check again in a minute.", expected="open or blocked",
                   actual="; ".join(f"{f} to {h}: {got[(f, h, p)][:120]}" for f, h, p in odd[:3]))
    shut = [e for e in NEEDED if got[e] == "blocked"]
    wide = [e for e in UNNEEDED if got[e] == "open"]
    if shut or wide:
        says = [f"{f} cannot reach {h}, and the board needs that ({FILE[h]})" for f, h, _ in shut]
        says += [f"{WHO.get(f, f)} may come in at {h}, and has no business there ({FILE[h]})" for f, h, _ in wide]
        raise Fail(f"Check tried {len(edges)} connections, and {len(says)} of them went the wrong way: " + "; ".join(says[:4]) + ("; ..." if len(says) > 4 else "") + ".",
                   expected="open for what the board needs, blocked for the rest", actual=[f"{f} -> {h} {p}: {got[(f, h, p)]}" for f, h, p in shut + wide])
    return f"{len(edges)} connections tried: the {len(NEEDED)} that the board needs are open, the {len(UNNEEDED)} that it does not are blocked."

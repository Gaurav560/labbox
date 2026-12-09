"""Chapter 18: default deny in busboard, DNS allowed, the board working, and the connection matrix enforced."""
import json
import time

from common import Fail, http_get, items, probe

HOST = {"Host": "board.varunpur.local"}


def policies_in_place(here: str) -> str:
    pols = items("networkpolicies")
    deny = [p for p in pols if p["spec"].get("podSelector") in ({}, None) and set(p["spec"].get("policyTypes", [])) == {"Ingress", "Egress"}
            and not p["spec"].get("ingress") and not p["spec"].get("egress")]
    if not deny:
        raise Fail("There is no default-deny policy: one that selects every pod (podSelector {}), lists Ingress and Egress, and "
                   "allows nothing.", expected="default-deny", actual=[p["metadata"]["name"] for p in pols])
    dns = [p for p in pols if any(53 in [port.get("port") for port in rule.get("ports", [])] for rule in p["spec"].get("egress", []) or [])]
    if not dns:
        raise Fail("No policy allows DNS (port 53 to kube-system): every name lookup in busboard fails.", expected="egress to port 53")
    code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, wait=20)
    try:
        data = json.loads(body)
    except ValueError:
        raise Fail("The board does not answer through the Gateway under your policies: is Traefik allowed to reach the API, and "
                   "the API its database and Redis?", expected="200 and JSON", actual=f"{code} {body[:80]}")
    for _ in range(10):
        if data.get("source") == "live" and data.get("age_s", 99) < 10:
            return "Everything in busboard is denied by default, and the board still runs: every connection it needs is allowed by name."
        time.sleep(2)
        data = json.loads(http_get("http://127.0.0.1/api/arrivals", headers=HOST)[1])
    raise Fail("The board answers but its arrivals are not fresh: can the feed reach Redis?", expected="live, under 10 s old",
               actual=f"{data.get('source')}, {data.get('age_s')} s")


def _edge(frm: str, host: str, port: int) -> bool:
    labels = {"app.kubernetes.io/part-of": "busboard"}
    if frm != "none":
        labels["app.kubernetes.io/component"] = frm
    _, out = probe(["sh", "-c", f"if nc -z -w 2 {host} {port}; then echo open; else echo blocked; fi"], labels=labels)
    return out.strip().endswith("open")


def connection_matrix(here: str) -> str:
    allowed = [("web", "api", 80), ("api", "db", 5432), ("api", "cache", 6379), ("feed", "cache", 6379)]
    denied = [("web", "db", 5432), ("none", "api", 80), ("feed", "db", 5432), ("none", "cache", 6379)]
    wrong = [f"{f} -> {h}:{p} should be open" for f, h, p in allowed if not _edge(f, h, p)]
    wrong += [f"{f} -> {h}:{p} should be blocked" for f, h, p in denied if _edge(f, h, p)]
    if wrong:
        raise Fail("Check tried eight connections from throwaway pods wearing each component's label; these were wrong.",
                   expected="the matrix in the lesson", actual=wrong)
    return "Eight connections tried: the four the board needs are open, the four it does not are blocked."

"""Chapter 10: Busboard's broken staging copy (namespace ch10-staging), its four faults found and fixed."""
import os
import time

from common import Fail, answers, get, items, probe

NS = "ch10-staging"
CAUSES = {"image-tag", "missing-secret", "wrong-secret-key", "wrong-port-name", "too-much-memory", "selector-typo", "bad-command"}


def _ready(name: str) -> bool:
    d = get("deployment", name, NS)
    return bool(d) and d.get("status", {}).get("readyReplicas", 0) >= d["spec"].get("replicas", 1)


def fix_two(here: str) -> str:
    if get("namespace", NS, ns=None) is None:
        raise Fail("There is no namespace ch10-staging. The chapter's setup plants it; run it again with "
                   "`sh /lab/setup/10-debugging.sh` (as the lesson shows).")
    for name in ("api", "feed"):
        for _ in range(20):  # a rollout that was started a moment ago
            if _ready(name):
                break
            time.sleep(1)
        else:
            raise Fail(f"The Deployment {name} in ch10-staging is not ready yet. Triage it: get, describe, events, logs.",
                       expected=f"{name} ready", actual="no ready pod")
    a = answers(os.path.join(here, "answers.txt"))
    for key, want in (("api_fault", "image-tag"), ("feed_fault", "wrong-secret-key")):
        got = a.get(key, "")
        if got not in CAUSES:
            raise Fail(f"answers.txt: {key} should be one of the words listed in the file.", expected=sorted(CAUSES), actual=got or "empty")
        if got != want:
            raise Fail(f"answers.txt: {key} names another cause than the one that broke it. Look again at what the events "
                       "and the logs said.", expected="the cause that the evidence shows", actual=got)
    return "Two faults found from their evidence: a :latest tag that pulls from Docker Hub, and a Secret with the wrong key."


def fix_other_two(here: str) -> str:
    for _ in range(20):
        pending = [p["metadata"]["name"] for p in items("pods", NS) if p["status"].get("phase") == "Pending"
                   and not p["metadata"].get("deletionTimestamp")]
        if not pending and _ready("report"):
            break
        time.sleep(1)
    if pending:
        raise Fail("A pod in ch10-staging is still Pending: the scheduler finds no node with room for it. "
                   "`kubectl describe` it and read the last lines.", expected="no Pending pods", actual=pending)
    if not _ready("report"):
        raise Fail("The Deployment report is not ready yet. `kubectl get pods -n ch10-staging` shows its state.",
                   expected="report ready", actual="no ready pod")
    ports = [p for es in items("endpointslices", NS, "kubernetes.io/service-name=api") for p in (es.get("ports") or [])]
    if not any(p.get("port") == 8080 for p in ports):
        raise Fail("The Service api in ch10-staging still has no port in its EndpointSlice: its targetPort names a port "
                   "the container does not have.", expected="endpoint port 8080", actual=ports or "<unset>")
    code, out = probe(["wget", "-qO-", "-T", "4", "http://api/health"], ns=NS)
    if code != 0 or '"ok"' not in out:
        raise Fail("A pod in ch10-staging still cannot reach http://api/health.", expected='{"status":"ok"}', actual=out[-150:])
    return "All four faults fixed. The order (pods, then Services, then the request) is the order to search in."

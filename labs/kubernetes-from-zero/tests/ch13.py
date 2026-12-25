"""Chapter 13: the API's HorizontalPodAutoscaler, reading metrics, and scaling out under a load the check makes."""
import json
import time
import uuid

from common import NS, Fail, get, items, kubectl, label_slip, need, pod_problem


def _scales_api(h: dict) -> bool:
    ref = h["spec"].get("scaleTargetRef", {})
    return ref.get("kind") == "Deployment" and ref.get("name") == "api"


def _hpa() -> dict:
    """The learner's autoscaler. A second one for the same Deployment stops both, so that is said first."""
    others = [h["metadata"]["name"] for h in items("hpa") if h["metadata"]["name"] != "api" and _scales_api(h)]
    h = get("hpa", "api")
    if h is None and others:
        raise Fail(f"There is an autoscaler for the Deployment api, but it is called {others[0]}. The task asks for the name api. Delete this one "
                   f"(`kubectl delete hpa {others[0]} -n {NS}`), correct the name in k8s/hpa.yaml, and apply the file.", expected="hpa/api", actual=f"hpa/{others[0]}")
    h = h or need("hpa", "api", how="Write k8s/hpa.yaml and apply it.")
    if others and _scales_api(h):
        raise Fail(f"Two autoscalers want to scale the Deployment api: api and {others[0]}. Then the cluster lets neither of them work, and TARGETS shows <unknown>. The other one is "
                   f"probably left from an earlier try. Take it away: `kubectl delete hpa {others[0]} -n {NS}`.", expected="one autoscaler for the Deployment api", actual=["api", *others])
    return h


def _cpu(h: dict) -> tuple[dict, dict] | None:
    """The target and the reading of the metric for the CPU, or None when there is no such metric. (A pod of the API has one container: its own number is the pod's.)"""
    def of(metrics: list, part: str) -> list[dict]:
        found = [m["resource"].get(part) or {} for m in metrics if m.get("type") == "Resource" and m["resource"].get("name") == "cpu"]
        return found + [m["containerResource"].get(part) or {} for m in metrics if m.get("type") == "ContainerResource" and m["containerResource"].get("name") == "cpu"
                        and m["containerResource"].get("container") == "api"]
    target = of(h["spec"].get("metrics", []), "target")
    return (target[0], (of(h.get("status", {}).get("currentMetrics") or [], "current") or [{}])[0]) if target else None


def _names(h: dict) -> list[str]:
    """What the autoscaler looks at, in the words of its file."""
    return [m.get("type", "?") + "".join(f" {m[k]['name']}" for k in ("resource", "containerResource") if m.get(k, {}).get("name")) for m in h["spec"].get("metrics", [])]


def _stuck(h: dict) -> str:
    """Why the autoscaler cannot work, in the cluster's own words. (It looks again every 15 seconds: what it still says after two looks does not go away by waiting.)"""
    for c in h.get("status", {}).get("conditions") or []:
        said = c.get("message", "").strip()[:300]
        if c.get("status") == "False" and (c.get("reason") in ("FailedGetScale", "ScalingDisabled", "AmbiguousSelector") or "missing request" in said):
            return said + (". Under scaleTargetRef, apiVersion is that of the Deployment, as in the library's example" if "no matches for kind" in said else
                           f". Give the API its two copies again: `kubectl scale deployment/api -n {NS} --replicas=2`" if c.get("reason") == "ScalingDisabled" else "")
    return ""


def api_hpa(here: str) -> str:
    h = _hpa()
    spec = h["spec"]
    ref = spec.get("scaleTargetRef", {})
    if not _scales_api(h):
        raise Fail("The autoscaler api should scale the Deployment api; its scaleTargetRef names something else.", expected="Deployment/api",
                   actual=f"{ref.get('kind')}/{ref.get('name')}")
    low, high = spec.get("minReplicas", 1), spec.get("maxReplicas")
    if low != 2:
        how = f"go down to {low} {'copy' if low == 1 else 'copies'}" if low < 2 else f"never go below {low} copies"
        raise Fail(f"In a quiet hour the autoscaler would {how}. The task asks for 2 as the smallest number.", expected="smallest number 2", actual=low)
    if high != 4:
        raise Fail(f"Under a crowd the autoscaler may go up to {high} {'copy' if high == 1 else 'copies'}. The task asks for 4 as the largest number, which is what this machine "
                   "has room for.", expected="largest number 4", actual=high)
    cpu = _cpu(h)
    if not cpu:
        raise Fail("The autoscaler does not look at the CPU: its list `metrics` has no entry for it.", expected="a Resource metric for cpu", actual=_names(h) or "no metrics")
    if cpu[0].get("averageUtilization") != 60:
        fixed = cpu[0].get("averageValue")
        raise Fail("The autoscaler should aim at 60% of the CPU that each copy requests (an average Utilization)."
                   + (f" Yours aims at {fixed} for each copy, a fixed amount that has nothing to do with the request." if fixed else
                      " (80% is also what Kubernetes fills in when the file has no `metrics`.)" if cpu[0].get("averageUtilization") == 80 else ""),
                   expected="60%", actual=f"averageValue: {fixed}" if fixed else f"{cpu[0].get('averageUtilization')}%")
    down, up = (spec.get("behavior", {}).get(k) or {} for k in ("scaleDown", "scaleUp"))
    window = down.get("stabilizationWindowSeconds")
    if window != 30:
        said = ("nothing about it, so five minutes count" if window is None else f"{window} seconds") + (
            ". The 30 seconds stand under scaleUp: that window is for adding copies" if window is None and up.get("stabilizationWindowSeconds") == 30 else "")
        raise Fail("Before it removes copies, the autoscaler should look back 30 seconds. The one in the cluster says " + said + ".",
                   expected="30 seconds", actual=window if window is not None else "none")
    for part, does in ((down, "take a copy away"), (up, "add a copy")):
        if part.get("selectPolicy") == "Disabled":
            raise Fail(f"The autoscaler would never {does}: selectPolicy says Disabled under {'scaleDown' if part is down else 'scaleUp'}. Take that line away.",
                       expected="between 2 and 4 copies, by the load", actual="selectPolicy: Disabled")
    labels = h["metadata"].get("labels", {})
    slip = label_slip(labels, {"app.kubernetes.io/part-of": "busboard"}) or ("" if labels.get("app.kubernetes.io/component") else "has no label app.kubernetes.io/component")
    if labels.get("app.kubernetes.io/component") in ("web", "cache", "db", "feed", "migrate"):
        slip = f"has the label app.kubernetes.io/component={labels['app.kubernetes.io/component']}, and it belongs to the api"
    if slip:
        raise Fail(f"The autoscaler {slip}. Everything of Busboard carries the two labels, so that one command finds it all (`-l app.kubernetes.io/part-of=busboard`).",
                   expected="part-of and component", actual=labels or "no labels")
    start = time.time()
    while True:
        h = get("hpa", "api") or h
        now, why = _cpu(h)[1].get("averageUtilization"), _stuck(h)
        if now is not None or time.time() - start > (35 if why else 85):
            break
        time.sleep(2)
    if now is None:
        raise Fail("The autoscaler has no reading of the CPU (TARGETS shows <unknown>). " + (f"The cluster says: {why}." if why else
                   "`kubectl describe hpa api -n busboard` says why. If the API's pods have only just started, wait half a minute."), expected="a CPU reading", actual="<unknown>")
    for m, cur in zip(spec["metrics"], h.get("status", {}).get("currentMetrics") or []):          # another metric beside the CPU: fine, as long as it does not decide on a quiet day
        res, use = m.get("resource") or {}, (cur.get("resource") or {}).get("current", {}).get("averageUtilization")
        aim = res.get("target", {}).get("averageUtilization")
        if res.get("name") not in (None, "cpu") and use and aim and use > 1.1 * aim:
            raise Fail(f"The autoscaler looks at the {res['name']}, too, and the API uses {use}% of what it requests there, more than your {aim}%. That does not get less when the crowd goes home, so "
                       "all copies stay for ever. The task asks for the CPU alone.", expected="one metric: cpu", actual=_names(h))
    more = " (It looks at something else, too. The task asks for the CPU alone.)" if len(spec["metrics"]) > 1 else ""
    return f"The autoscaler reads the API's CPU: {now}% of what it requests.{more}"


def scale_under_load(here: str) -> str:
    h = _hpa()
    spec = h["spec"]
    if not _scales_api(h):
        ref = spec.get("scaleTargetRef", {})
        raise Fail("The crowd asks the API, and your autoscaler scales something else, so it would not notice.", expected="Deployment/api", actual=f"{ref.get('kind')}/{ref.get('name')}")
    low, high = spec.get("minReplicas", 1), spec.get("maxReplicas", 0)
    if high <= 2 or low > 2:
        raise Fail("Check wants to see your autoscaler go from two copies to more under a crowd. " + (f"This one may never have more than {high}: maxReplicas says so." if high <= 2 else
                   f"This one never has fewer than {low}, crowd or not: minReplicas says so."), expected="from 2 to 4 copies", actual=f"from {low} to {high}")
    if (spec.get("behavior", {}).get("scaleUp") or {}).get("selectPolicy") == "Disabled":
        raise Fail("Your autoscaler may never add a copy: selectPolicy says Disabled under scaleUp. Take that line away.", expected="copies are added under a crowd", actual="selectPolicy: Disabled")
    name = f"labbox-check-load-{uuid.uuid4().hex[:5]}"
    # From chapter 18 on only web and the Gateway may reach the API: then the crowd calls itself web, and is never ready, so that no passenger is sent to it.
    who = {"labbox.check": "1", **({"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/component": "web"} if items("networkpolicies") else {})}
    loop = "end=$(( $(date +%s) + 120 )); while [ $(date +%s) -lt $end ]; do wget -q -O /dev/null http://api/api/arrivals; done"
    job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": "busboard", "labels": {"labbox.check": "1"}},
           "spec": {"parallelism": 2, "completions": 2, "backoffLimit": 0, "activeDeadlineSeconds": 150, "template": {
               "metadata": {"labels": who},
               "spec": {"restartPolicy": "Never", "terminationGracePeriodSeconds": 1, "automountServiceAccountToken": False, "securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}}, "containers": [{"securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}}, "name": "crowd", "image": "busybox:1.37", "command": ["sh", "-c", loop],
                        "readinessProbe": {"exec": {"command": ["false"]}, "periodSeconds": 600},
                        "resources": {"requests": {"cpu": "50m", "memory": "16Mi"}, "limits": {"memory": "16Mi"}}}]}}}}
    kubectl("apply", "-f", "-", stdin=json.dumps(job), check=True)
    aim = (_cpu(h) or ({}, {}))[0].get("averageUtilization")
    seen, most, why, crowd, start = 2, None, "", [], time.time()
    try:
        while time.time() - start < (35 if why else 135):
            time.sleep(2)
            h = get("hpa", "api") or h
            wants, use, why = h.get("status", {}).get("desiredReplicas", 0), (_cpu(h) or ({}, {}))[1].get("averageUtilization"), _stuck(h)
            most = max(most or 0, use) if use is not None else most
            if wants > 2 and (not aim or (use or 0) > aim):          # because of the crowd, and not because somebody scaled by hand
                seen = wants
                break
        if seen <= 2:
            crowd = items("pods", NS, f"batch.kubernetes.io/job-name={name}")
    finally:
        kubectl("delete", "job", name, "-n", "busboard", "--ignore-not-found", "--wait=false")
    if seen <= 2:
        if why:
            raise Fail(f"The autoscaler cannot work. The cluster says: {why}.", expected="more than 2 copies", actual="no decision")
        lost = [p for p in crowd if p.get("status", {}).get("phase") == "Pending"]
        if not crowd or len(lost) == len(crowd):
            raise Fail("Check's crowd could not start, so there was nothing to scale for: " + (pod_problem(lost[0]) if lost else "the cluster refuses its pods. Is the namespace's quota full "
                       "(`kubectl describe resourcequota -n busboard`)? Is your own crowd still there (`kubectl delete job load -n busboard`)?"), expected="a crowd of two pods", actual="none")
        raise Fail("Check made a crowd for two minutes, and the autoscaler never asked for more than 2 copies. " + ("It has no reading of the CPU (TARGETS shows <unknown>): `kubectl describe hpa api -n busboard` "
                   "says why." if most is None else f"The highest reading was {most}% of the CPU that a copy requests, and its target is {aim or 'something else'}{'%' if aim else ''}."),
                   expected="more than 2", actual=seen)
    return f"Under the check's crowd the autoscaler asked for {seen} copies; it scales back to 2 by itself about a minute after."

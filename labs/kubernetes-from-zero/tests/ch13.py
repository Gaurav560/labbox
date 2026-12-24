"""Chapter 13: the API's HorizontalPodAutoscaler, reading metrics, and scaling out under a load the check makes."""
import json
import time
import uuid

from common import Fail, get, kubectl, label_slip, need


def _hpa() -> dict:
    return need("hpa", "api", how="Write k8s/hpa.yaml and apply it.")


def api_hpa(here: str) -> str:
    h = _hpa()
    spec = h["spec"]
    ref = spec.get("scaleTargetRef", {})
    if ref.get("kind") != "Deployment" or ref.get("name") != "api":
        raise Fail("The autoscaler api should scale the Deployment api; its scaleTargetRef names something else.", expected="Deployment/api",
                   actual=f"{ref.get('kind')}/{ref.get('name')}")
    low, high = spec.get("minReplicas", 1), spec.get("maxReplicas")
    if low != 2:
        how = f"go down to {low} {'copy' if low == 1 else 'copies'}" if low < 2 else f"never go below {low} copies"
        raise Fail(f"In a quiet hour the autoscaler would {how}. The task asks for 2 as the smallest number.", expected="smallest number 2", actual=low)
    if high != 4:
        raise Fail(f"Under a crowd the autoscaler may go up to {high} {'copy' if high == 1 else 'copies'}. The task asks for 4 as the largest number, which is what this machine "
                   "has room for.", expected="largest number 4", actual=high)
    cpu = [m["resource"]["target"] for m in spec.get("metrics", []) if m.get("type") == "Resource" and m["resource"].get("name") == "cpu"]
    if not cpu:
        raise Fail("The autoscaler does not look at the CPU: its list `metrics` has no entry for it.", expected="a Resource metric for cpu",
                   actual=[m.get("type") for m in spec.get("metrics", [])] or "no metrics")
    if cpu[0].get("averageUtilization") != 60:
        raise Fail("The autoscaler should aim at 60% of the CPU that each copy requests (an average Utilization).", expected="60%",
                   actual={k: v for k, v in cpu[0].items()})
    window = spec.get("behavior", {}).get("scaleDown", {}).get("stabilizationWindowSeconds")
    if window != 30:
        said = "nothing about it, so five minutes count" if window is None else f"{window} seconds"
        raise Fail("Before it removes copies, the autoscaler should look back 30 seconds. The one in the cluster says " + said + ".",
                   expected="30 seconds", actual=window if window is not None else "none")
    labels = h["metadata"].get("labels", {})
    slip = label_slip(labels, {"app.kubernetes.io/part-of": "busboard"}) or ("" if labels.get("app.kubernetes.io/component") else "has no label app.kubernetes.io/component")
    if slip:
        raise Fail(f"The autoscaler {slip}. Everything of Busboard carries the two labels, so that one command finds it all (`-l app.kubernetes.io/part-of=busboard`).",
                   expected="part-of and component", actual=labels or "no labels")
    for _ in range(45):
        cur = (get("hpa", "api") or {}).get("status", {}).get("currentMetrics") or []
        if cur and cur[0].get("resource", {}).get("current", {}).get("averageUtilization") is not None:
            return f"The autoscaler reads the API's CPU: {cur[0]['resource']['current']['averageUtilization']}% of what it requests."
        time.sleep(2)
    raise Fail("The autoscaler has no CPU reading yet (TARGETS shows <unknown>). `kubectl describe hpa api -n busboard` "
               "says why; a container without a CPU request is the usual cause.", expected="a CPU reading")


def scale_under_load(here: str) -> str:
    _hpa()
    name = f"labbox-check-load-{uuid.uuid4().hex[:5]}"
    loop = "end=$(( $(date +%s) + 120 )); while [ $(date +%s) -lt $end ]; do wget -q -O /dev/null http://api/api/arrivals; done"
    job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": "busboard", "labels": {"labbox.check": "1"}},
           "spec": {"parallelism": 2, "completions": 2, "backoffLimit": 0, "activeDeadlineSeconds": 150, "template": {
               "metadata": {"labels": {"labbox.check": "1"}},
               "spec": {"restartPolicy": "Never", "automountServiceAccountToken": False, "securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}}, "containers": [{"securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}}, "name": "crowd", "image": "busybox:1.37", "command": ["sh", "-c", loop],
                        "resources": {"requests": {"cpu": "50m", "memory": "16Mi"}, "limits": {"memory": "16Mi"}}}]}}}}
    kubectl("apply", "-f", "-", stdin=json.dumps(job), check=True)
    seen = 2
    try:
        for _ in range(70):
            time.sleep(2)
            seen = max(seen, (get("hpa", "api") or {}).get("status", {}).get("desiredReplicas", 0))
            if seen > 2:
                break
    finally:
        kubectl("delete", "job", name, "-n", "busboard", "--ignore-not-found", "--wait=false")
    if seen <= 2:
        raise Fail("Check made a crowd for over two minutes and the autoscaler never asked for more than 2 copies. Is its "
                   "target the Deployment api, and does it read CPU (kubectl get hpa api -n busboard)?", expected="more than 2", actual=seen)
    return f"Under the check's crowd the autoscaler asked for {seen} copies; it scales back to 2 by itself about a minute after."

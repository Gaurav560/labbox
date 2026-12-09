"""Chapter 13: the API's HorizontalPodAutoscaler, reading metrics, and scaling out under a load the check makes."""
import json
import time
import uuid

from common import Fail, get, kubectl, need


def _hpa() -> dict:
    return need("hpa", "api", how="Write k8s/hpa.yaml and apply it.")


def api_hpa(here: str) -> str:
    h = _hpa()
    spec = h["spec"]
    ref = spec.get("scaleTargetRef", {})
    if ref.get("kind") != "Deployment" or ref.get("name") != "api":
        raise Fail("The autoscaler api should scale the Deployment api.", expected="Deployment/api", actual=f"{ref.get('kind')}/{ref.get('name')}")
    if (spec.get("minReplicas"), spec.get("maxReplicas")) != (2, 4):
        raise Fail("api should scale between 2 and 4 copies.", expected="2 to 4", actual=f"{spec.get('minReplicas')} to {spec.get('maxReplicas')}")
    cpu = [m for m in spec.get("metrics", []) if m.get("type") == "Resource" and m["resource"].get("name") == "cpu"]
    if not cpu or cpu[0]["resource"]["target"].get("averageUtilization") != 60:
        raise Fail("The autoscaler should aim at 60% average CPU utilization.", expected=60,
                   actual=cpu[0]["resource"]["target"] if cpu else "no CPU metric")
    window = spec.get("behavior", {}).get("scaleDown", {}).get("stabilizationWindowSeconds")
    if window != 30:
        raise Fail("Scale-down should wait a 30-second stabilization window.", expected=30, actual=window)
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

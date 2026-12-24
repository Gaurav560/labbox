"""Chapter 1: Busboard's namespace, the API pod in it with labels (applied, not created), and facts read from the API."""
import json
import os

from common import Fail, answers, get, kubectl, pod_problem

PART = "app.kubernetes.io/part-of"
COMP = "app.kubernetes.io/component"


def namespace_and_pod(here: str) -> str:
    ns = get("namespace", "busboard", ns=None)
    if ns is None:
        raise Fail("There is no namespace busboard yet. Apply k8s/namespace.yaml.", expected="namespace/busboard", actual="none")
    if ns["metadata"].get("labels", {}).get(PART) != "busboard":
        raise Fail(f"The namespace busboard lacks the label {PART}=busboard. Add it under metadata.labels and apply again.",
                   expected=f"{PART}=busboard", actual=ns["metadata"].get("labels", {}))
    pod = get("pod", "api-solo", ns="busboard")
    if pod is None:
        raise Fail("There is no pod api-solo in the namespace busboard yet. Set metadata.namespace in k8s/api-pod.yaml "
                   "and apply it.", expected="busboard/api-solo", actual="none")
    labels = pod["metadata"].get("labels", {})
    want = {PART: "busboard", COMP: "api"}
    missing = {k: v for k, v in want.items() if labels.get(k) != v}
    if missing:
        raise Fail("api-solo in busboard lacks Busboard's labels.", expected=want, actual=labels)
    full = json.loads(kubectl("get", "pod", "api-solo", "-n", "busboard", "-o", "json", "--show-managed-fields",
                              check=True).stdout)  # plain -o json leaves managedFields out
    managers = {(m.get("manager"), m.get("operation")) for m in full["metadata"].get("managedFields", [])}
    if not any(m == "kubectl-client-side-apply" or op == "Apply" for m, op in managers):
        raise Fail("api-solo was made with `kubectl create`, not `kubectl apply`. Delete it and apply the file, so later "
                   "changes to the file can be applied too.", expected="kubectl apply", actual=sorted(m for m, _ in managers))
    if pod["status"].get("phase") != "Running":
        raise Fail(f"api-solo in busboard is not running: {pod_problem(pod)}.", expected="Running", actual=pod["status"].get("phase"))
    if get("pod", "api-solo", ns="default") is not None:
        raise Fail("The old api-solo still runs in the default namespace. Delete it (`kubectl delete pod api-solo -n "
                   "default`): the busboard one replaces it.",
                   expected="no api-solo in default", actual="default/api-solo")
    return "Busboard has its own namespace, and its API pod carries labels that every later chapter selects by."


def cluster_facts(here: str) -> str:
    a = answers(os.path.join(here, "answers.txt"))
    node = json.loads(kubectl("get", "node", "lab", "-o", "json", check=True).stdout)
    dns = json.loads(kubectl("get", "svc", "kube-dns", "-n", "kube-system", "-o", "json", check=True).stdout)
    conf = json.loads(kubectl("get", "--raw", "/api/v1/nodes/lab/proxy/configz", check=True).stdout)
    real = {
        "pod_cidr": (node["spec"].get("podCIDR", ""), "the spec of the node (`kubectl get node lab -o yaml`)"),
        "dns_ip": (dns["spec"].get("clusterIP", ""), "the cluster IP of the Service kube-dns (`kubectl get service -n kube-system`)"),
        "deployment_api": ("apps/v1", "the APIVERSION column of `kubectl api-resources`, in the line of deployments"),
        "cgroup_driver": (conf["kubeletconfig"].get("cgroupDriver", ""),
                          "the kubelet's settings (`kubectl get --raw /api/v1/nodes/lab/proxy/configz | jq .kubeletconfig`)"),
    }
    for key, (want, where) in real.items():
        got = a.get(key, "")
        if not got:
            raise Fail(f"answers.txt has no value after {key}: yet. Look at {where}.", expected="the value on this cluster",
                       actual="empty")
        if got != want:
            raise Fail(f"{key} is not what this cluster says. Look again at {where}. Write only the value, with nothing "
                       "around it.", expected="the value on this cluster", actual=got)
    return "Four facts read straight from the API: kubectl, jsonpath and /configz are how you ask a cluster anything."

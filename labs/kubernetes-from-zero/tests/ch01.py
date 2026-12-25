"""Chapter 1: Busboard's namespace, the API pod in it with labels (applied, not created), and facts read from the API."""
import json
import os

from common import Fail, answers, from_file, get, is_ready, kubectl, label_slip, pod_problem, settled, unapplied

PART = "app.kubernetes.io/part-of"
COMP = "app.kubernetes.io/component"


def _asks_for_busboard(here: str) -> bool:
    """Does the learner's api-pod.yaml put the pod into busboard already?"""
    try:
        return any(o["kind"] == "Pod" and o["metadata"].get("namespace") == "busboard" for o in from_file(os.path.join(here, "k8s", "api-pod.yaml")))
    except Fail:
        return False


def namespace_and_pod(here: str) -> str:
    ns = get("namespace", "busboard", ns=None)
    if ns is None:
        raise Fail("There is no namespace busboard yet. Apply k8s/namespace.yaml.", expected="namespace/busboard", actual="none")
    slip = label_slip(ns["metadata"].get("labels"), {PART: "busboard"})
    if slip:
        raise Fail(f"The namespace busboard {slip}. Its labels stand in k8s/namespace.yaml, under metadata. Apply the file again after the change.",
                   expected=f"{PART}=busboard", actual=ns["metadata"].get("labels", {}))
    pod = get("pod", "api-solo", ns="busboard")
    if pod is None:
        what = ("" if unapplied(here, "namespace_and_pod", only_refused=True) else           # the cluster refuses the file: that sentence comes by itself
                "Your file k8s/api-pod.yaml asks for that namespace already, so apply the folder once more: `kubectl apply -f k8s/`. (A folder is applied in the order of "
                "its file names, so the pod may have come before its namespace the first time.)" if _asks_for_busboard(here) else
                "Set metadata.namespace in k8s/api-pod.yaml and apply it.")
        raise Fail(f"There is no pod api-solo in the namespace busboard yet. {what}".strip(), expected="busboard/api-solo", actual="none")
    labels, want = pod["metadata"].get("labels", {}), {PART: "busboard", COMP: "api"}
    slip = label_slip(labels, want)
    if slip:
        noted = " What it has are annotations of this name, and nothing can select by those: the lines belong under labels." if any(k in pod["metadata"].get("annotations", {}) for k in want) else ""
        raise Fail(f"The pod api-solo in busboard {slip}.{noted} Its labels stand in k8s/api-pod.yaml, under metadata. Apply the file again after the change.",
                   expected=want, actual=labels or "no labels")
    full = json.loads(kubectl("get", "pod", "api-solo", "-n", "busboard", "-o", "json", "--show-managed-fields",
                              check=True).stdout)  # plain -o json leaves managedFields out
    managers = {(m.get("manager"), m.get("operation")) for m in full["metadata"].get("managedFields", [])}
    copy = "kubectl.kubernetes.io/last-applied-configuration" in full["metadata"].get("annotations", {})      # what a client-side apply keeps
    if not copy and not any(op == "Apply" for _, op in managers):
        raise Fail("The pod api-solo in busboard was made with another command than `kubectl apply`, so the cluster has no copy of your file to compare a later change with. "
                   "Apply the file now, once is enough: `kubectl apply -f k8s/`.", expected="kubectl apply", actual=sorted(m for m, _ in managers))
    pod = settled("api-solo", "busboard") or pod
    if not is_ready(pod):
        raise Fail(f"api-solo in busboard is not running: {pod_problem(pod)}.", expected="Running", actual=pod["status"].get("phase"))
    old = get("pod", "api-solo", ns="default")
    if old is not None and not old["metadata"].get("deletionTimestamp"):      # one with a deletionTimestamp is on its way out
        raise Fail("The old api-solo still runs in the default namespace. Delete it (`kubectl delete pod api-solo -n "
                   "default`): the busboard one replaces it.",
                   expected="no api-solo in default", actual="default/api-solo")
    return "Busboard has its own namespace, and its API pod carries labels that every later chapter selects by."


def _version_of(plural: str) -> str:
    """What `kubectl api-resources` prints under APIVERSION for this kind."""
    for line in kubectl("api-resources", "--no-headers", check=True).stdout.splitlines():
        cells = line.split()
        if cells and cells[0] == plural:
            return cells[-3]
    return ""


def cluster_facts(here: str) -> str:
    a = answers(os.path.join(here, "answers.txt"))
    node = json.loads(kubectl("get", "node", "lab", "-o", "json", check=True).stdout)
    dns = json.loads(kubectl("get", "svc", "kube-dns", "-n", "kube-system", "-o", "json", check=True).stdout)
    conf = json.loads(kubectl("get", "--raw", "/api/v1/nodes/lab/proxy/configz", check=True).stdout)
    real = {
        "pod_cidr": (node["spec"].get("podCIDR", ""), "the spec of the node (`kubectl get node lab -o yaml`)"),
        "dns_ip": (dns["spec"].get("clusterIP", ""), "the cluster IP of the Service kube-dns (`kubectl get service -n kube-system`)"),
        "autoscaler_api": (_version_of("horizontalpodautoscalers"), "the APIVERSION column of `kubectl api-resources`, in the line of horizontalpodautoscalers"),
        "cgroup_driver": (conf["kubeletconfig"].get("cgroupDriver", ""),
                          "the kubelet's settings (`kubectl get --raw /api/v1/nodes/lab/proxy/configz | jq .kubeletconfig`)"),
    }
    for key, (want, where) in real.items():
        got = a.get(key, "")
        if not got:
            raise Fail(f"answers.txt has no value after {key}: yet. It stands on the same line, behind the colon. Look at {where}." if key in a else
                       f"answers.txt has no line {key}: with a value. Add one. Its value comes from {where}.", expected="the value on this cluster",
                       actual="empty")
        if got != want:
            raise Fail(f"{key} is not what this cluster says. Look again at {where}. Write only the value, with nothing "
                       "around it.", expected="the value on this cluster", actual=got)
    return "Four facts read straight from the API: kubectl, jsonpath and /configz are how you ask a cluster anything."

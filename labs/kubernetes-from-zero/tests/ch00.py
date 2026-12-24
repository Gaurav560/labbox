"""Chapter 0: Busboard's API as a bare pod, and the pod's two Docker containers."""
import calendar
import os
import subprocess
import time

from common import Fail, answers, get, kubectl, pod_problem

HOW = ("Build the images with `bash /workspace/busboard/build.sh`, then `cd /workspace/00-first-pod && kubectl apply -f "
       "api-pod.yaml`.")


def _pod() -> dict:
    pod = get("pod", "api-solo", ns="default")
    if pod is None:
        raise Fail(f"There is no pod named api-solo in the default namespace yet. {HOW}", expected="pod/api-solo", actual="none")
    return pod


def api_pod(here: str) -> str:
    pod = _pod()
    c = pod["spec"]["containers"][0]
    if c.get("image") != "busboard-api:1.1.0":
        raise Fail("api-solo's container runs the wrong image. It must be the one build.sh made: name and tag.",
                   expected="busboard-api:1.1.0", actual=c.get("image"))
    policy = c.get("imagePullPolicy")
    if policy != "Never":
        why = ("With IfNotPresent this pod starts too, because the image is on this machine now. But the task asks for the "
               "policy that never downloads: if the image were missing, the pod should say so at once, not go looking for "
               "it on Docker Hub." if policy == "IfNotPresent" else
               "With Always, Kubernetes asks Docker Hub for busboard-api at every start, and it is not there: the image is "
               "on this machine only. The task asks for the policy that never downloads.")
        raise Fail(f"{why} Most of a pod cannot be changed: delete it, then apply the file again.",
                   expected="imagePullPolicy: Never", actual=f"imagePullPolicy: {policy}")
    if pod["status"].get("phase") != "Running":
        raise Fail(f"api-solo is not running: {pod_problem(pod)}. `kubectl describe pod api-solo` shows why.",
                   expected="Running", actual=pod["status"].get("phase"))
    probe = 'import urllib.request as u; print(u.urlopen("http://127.0.0.1:8080/health", timeout=3).status)'
    for _ in range(20):
        r = kubectl("exec", "api-solo", "-n", "default", "-c", c["name"], "--", "python", "-c", probe, timeout=30)
        if r.stdout.strip() == "200":
            return "Busboard's API runs as a pod, from an image Kubernetes found on this machine's own Docker."
        time.sleep(1)
    raise Fail("api-solo runs, but nothing answers on port 8080 inside it. `kubectl logs api-solo` shows what the app did.",
               expected="/health answers 200", actual=(r.stderr or r.stdout).strip()[-160:])


def _machine_restarted_since(pod: dict) -> bool:
    """Was this machine stopped and started after the pod was made? That replaces every pod's pause container too."""
    up = subprocess.run(["ps", "-o", "etimes=", "-p", "1"], capture_output=True, text=True).stdout.strip()
    made = calendar.timegm(time.strptime(pod["metadata"]["creationTimestamp"], "%Y-%m-%dT%H:%M:%SZ"))
    return up.isdigit() and made < time.time() - int(up)


def kill_and_pause(here: str) -> str:
    pod = _pod()
    restarts = max((s.get("restartCount", 0) for s in pod["status"].get("containerStatuses", [])), default=0)
    if restarts < 1:
        raise Fail("api-solo has never restarted. Kill its app container with `docker kill` (the k8s_api_api-solo... one, "
                   "not the pause container) and watch Kubernetes start it again. A pod that you deleted and applied again "
                   "is a new pod and counts from 0.", expected="1 restart or more", actual=restarts)
    r = subprocess.run(["docker", "ps", "--filter", "name=k8s_POD_api-solo_default", "--format", "{{.Names}} {{.Image}}"],
                       capture_output=True, text=True)
    name, real = (r.stdout.split() + ["", ""])[:2]
    replaced = not name.endswith("_0") and name != ""
    if replaced and not _machine_restarted_since(pod):
        raise Fail("The pause container was killed too: its name now ends in _1 or higher. Without it the pod lost its "
                   "network, so Kubernetes replaced everything in it. Delete api-solo, apply api-pod.yaml again, and kill "
                   "only the container whose name starts with k8s_api_.", expected="k8s_POD_..._0", actual=name)
    given = answers(os.path.join(here, "answers.txt")).get("pause_image", "")
    if not given:
        raise Fail("answers.txt has no value after pause_image: yet. `docker ps` shows it in the IMAGE column of the "
                   "k8s_POD_api-solo... container.", expected="an image with its tag", actual="empty")
    if given.removeprefix("docker.io/") != real.removeprefix("docker.io/"):
        raise Fail("That is not the image of api-solo's pause container. `docker ps --filter name=_api-solo_` lists both "
                   "of the pod's containers; the IMAGE column of the k8s_POD_... one is the answer, with its tag.",
                   actual=given)
    again = f"The kubelet started the API's container again ({restarts} restart{'s' if restarts > 1 else ''})"
    if replaced:
        return f"{again}. (Your machine was restarted since, so the pause container, {real}, is a new one as well.)"
    return f"{again}, and the pause container ({real}) held the pod's network while it did."

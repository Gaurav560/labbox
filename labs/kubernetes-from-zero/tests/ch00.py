"""Chapter 0: Busboard's API as a bare pod, and the pod's two Docker containers."""
import json
import os
import subprocess
import time

from common import Fail, answers, get, kubectl, pod_problem

HOW = "Apply api-pod.yaml with `kubectl apply -f api-pod.yaml` (after `bash ../busboard/build.sh`)."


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
    if c.get("imagePullPolicy") != "Never":
        raise Fail("With any other pull policy, Kubernetes asks Docker Hub for busboard-api, which is not there. "
                   "The image is on this machine only.", expected="imagePullPolicy: Never", actual=c.get("imagePullPolicy"))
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


def kill_and_pause(here: str) -> str:
    pod = _pod()
    restarts = max((s.get("restartCount", 0) for s in pod["status"].get("containerStatuses", [])), default=0)
    if restarts < 1:
        raise Fail("api-solo has never restarted. Kill its app container with `docker kill` (the k8s_api_api-solo... one, "
                   "not the pause container) and watch Kubernetes start it again.", expected="restarts >= 1", actual=restarts)
    r = subprocess.run(["docker", "ps", "--filter", "name=k8s_POD_api-solo_default", "--format", "{{.Image}}"],
                       capture_output=True, text=True)
    real = r.stdout.split()[0] if r.stdout.split() else ""
    given = answers(os.path.join(here, "answers.txt")).get("pause_image", "")
    if not given:
        raise Fail("answers.txt has no value after pause_image: yet.", expected=real or "the pause container's image")
    if given.removeprefix("docker.io/") != real.removeprefix("docker.io/"):
        raise Fail("That is not the image of api-solo's pause container. `docker ps --filter name=api-solo` lists both "
                   "of the pod's containers; the IMAGE column of the k8s_POD_... one is the answer.", expected=real, actual=given)
    return (f"Restarted {restarts} time(s) by the kubelet, and the pause container ({real}) held the pod's network the "
            "whole time.")

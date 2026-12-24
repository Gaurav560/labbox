"""Chapter 5: the API's settings from a ConfigMap, the feed's token from a Secret (as a 0400 file, never an env var)."""
import base64
import hashlib
import os
import time

from common import Fail, get, is_ready, kubectl, need, pod_problem, pods_of


def api_config(here: str) -> str:
    cm = need("configmap", "busboard-config", how="Apply k8s/config.yaml from 05-config-secrets.")
    if cm.get("data", {}).get("LOG_FORMAT") != "json":
        raise Fail("busboard-config should hold LOG_FORMAT: json.", expected="json", actual=cm.get("data", {}).get("LOG_FORMAT"))
    d = need("deployment", "api")
    c = d["spec"]["template"]["spec"]["containers"][0]
    refs = [e.get("configMapRef", {}).get("name") for e in c.get("envFrom", [])]
    if "busboard-config" not in refs:
        raise Fail("The api container does not take its environment from busboard-config. Add an envFrom entry with a "
                   "configMapRef to it.", expected="envFrom: configMapRef busboard-config", actual=c.get("envFrom", "none"))
    everyone = pods_of("app.kubernetes.io/component=api")
    pods = [p for p in everyone if is_ready(p)]
    if not pods:
        raise Fail("api has no ready pods" + (f" ({pod_problem(everyone[-1])})" if everyone else "") + ". `kubectl rollout "
                   "status deployment/api -n busboard` waits for the new ones.", expected="a ready api pod", actual="none")
    r = kubectl("exec", "-n", "busboard", pods[0]["metadata"]["name"], "--", "printenv", "LOG_FORMAT")
    if r.stdout.strip() != "json":
        raise Fail("A running api pod does not see LOG_FORMAT=json yet: it was started before the change.",
                   expected="json", actual=r.stdout.strip() or r.stderr.strip())
    return "The API reads its settings from busboard-config: one place to change them, for every copy."


def _token_volume(spec: dict) -> dict | None:
    """The pod's volume that holds the Secret feed-token: a secret volume, or a projected one with this Secret among its sources."""
    for v in spec.get("volumes", []):
        sources = v.get("projected", {}).get("sources", [])
        if "feed-token" in [v.get("secret", {}).get("secretName")] + [s.get("secret", {}).get("name") for s in sources]:
            return v
    return None


def _modes(volume: dict) -> list:
    """Every permission that is written down for the volume's files: for all of them, or for one of them."""
    parts = [volume.get("secret", {}), volume.get("projected", {})] + [s.get("secret", {}) for s in volume.get("projected", {}).get("sources", [])]
    return [p["defaultMode"] for p in parts if "defaultMode" in p] + [i["mode"] for p in parts for i in p.get("items", []) if "mode" in i]


def feed_secret(here: str) -> str:
    sec = need("secret", "feed-token", how="Create it from ../busboard/secrets/feed_token.txt with kubectl create secret generic.")
    if sec.get("type") != "Opaque" or "feed_token" not in sec.get("data", {}):
        raise Fail("feed-token should be a generic (Opaque) Secret with one key, feed_token.",
                   expected="Opaque, key feed_token", actual=f"{sec.get('type')}, keys {list(sec.get('data', {}))}")
    token = base64.b64decode(sec["data"]["feed_token"])
    real = open(os.path.join(here, "..", "busboard", "secrets", "feed_token.txt"), "rb").read()
    if token.strip() != real.strip():
        raise Fail("feed-token does not hold the token from busboard/secrets/feed_token.txt.")
    d = need("deployment", "feed", how="Apply k8s/feed.yaml from 05-config-secrets.")
    spec = d["spec"]["template"]["spec"]
    vol = _token_volume(spec)
    if vol is None:
        raise Fail("feed has no volume made from the Secret feed-token.", expected="volumes: secret feed-token", actual=spec.get("volumes"))
    if 400 in _modes(vol):
        raise Fail("The permission 400 has lost its leading zero, so it was read as an ordinary number, and that number means "
                   "the permission 0620. Write it with the zero, so that it is read as octal.", expected="0400", actual="400, which is 0620")
    c = spec["containers"][0]
    mount = next((m for m in c.get("volumeMounts", []) if m.get("name") == vol["name"]), None)
    if not mount or mount.get("mountPath", "").rstrip("/") != "/etc/feed" or not mount.get("readOnly"):
        raise Fail("The token volume should be mounted read-only at /etc/feed.", expected="/etc/feed, readOnly", actual=mount)
    if get("pod", "feed-proto") is not None:
        raise Fail("The chapter 2 prototype feed-proto still runs. Delete it: it has the feed's labels, so "
                   "`kubectl logs deploy/feed` may even pick it instead of the real feed.", expected="no feed-proto")
    everyone = pods_of("app.kubernetes.io/component=feed")
    pods = [p for p in everyone if is_ready(p)]
    if not pods:
        raise Fail("feed has no ready pod" + (f" ({pod_problem(everyone[-1])})" if everyone else "") + ". `kubectl logs -n "
                   "busboard deploy/feed` and `kubectl describe pod` show why.", expected="a ready feed pod", actual="none")
    name = pods[0]["metadata"]["name"]
    r = kubectl("exec", "-n", "busboard", name, "--", "sha256sum", "/etc/feed/feed_token")
    if r.stdout.split()[:1] != [hashlib.sha256(token).hexdigest()]:
        raise Fail("The feed pod's /etc/feed/feed_token is not the Secret's token.", actual=(r.stdout or r.stderr).strip()[:120])
    seen = kubectl("exec", "-n", "busboard", name, "--", "stat", "-L", "-c", "%a %A", "/etc/feed/feed_token").stdout.split()
    if seen[:1] != ["400"]:
        raise Fail("In the feed's container, more than its owner may do something with the token file. The volume says which permission its "
                   "files get.", expected="0400 (-r--------)", actual=f"0{seen[0]} ({seen[1]})" if len(seen) == 2 else "no answer")
    env = kubectl("exec", "-n", "busboard", name, "--", "env").stdout
    if token.strip().decode() in env:
        raise Fail("The token is in the feed's environment, where any crash report or `env` would print it. Keep it in "
                   "the file only.")
    for _ in range(10):
        r = kubectl("exec", "-n", "busboard", "deploy/cache", "--", "redis-cli", "exists", "board:arrivals")
        if r.stdout.strip() == "1":
            return "The feed reads its token from a Secret file and publishes to the cache Service: the board is live."
        time.sleep(1)
    raise Fail("The feed runs, but board:arrivals is not in the cache. Is REDIS_URL redis://cache:6379/0?",
               expected="board:arrivals in Redis", actual=r.stdout.strip())

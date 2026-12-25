"""Chapter 5: the API's settings from a ConfigMap, the feed's token from a Secret (as a 0400 file, never an env var)."""
import base64
import hashlib
import os
import time

from common import Fail, get, is_ready, kubectl, need, pod_problem, pods_of, wait_rollout


def api_config(here: str) -> str:
    cm = need("configmap", "busboard-config", how="Apply k8s/config.yaml from 05-config-secrets.")
    if cm.get("data", {}).get("LOG_FORMAT") != "json":
        raise Fail("busboard-config should hold LOG_FORMAT: json, as k8s/config.yaml of this chapter does.", expected="json", actual=cm.get("data", {}).get("LOG_FORMAT"))
    d = need("deployment", "api")
    c = d["spec"]["template"]["spec"]["containers"][0]
    refs = [e for e in c.get("envFrom", []) if e.get("configMapRef", {}).get("name") == "busboard-config"]
    single = [e["name"] for e in c.get("env", []) if (e.get("valueFrom") or {}).get("configMapKeyRef", {}).get("name") == "busboard-config"]
    if not refs and single:
        raise Fail(f"The api container names the keys of busboard-config one by one ({', '.join(single)}). That works today, and a key that somebody adds to the ConfigMap "
                   "tomorrow would not reach the API. The task asks for the way that takes every key at once: envFrom.", expected="envFrom: configMapRef busboard-config", actual="env: " + ", ".join(single))
    if not refs:
        others = [e["configMapRef"].get("name") for e in c.get("envFrom", []) if e.get("configMapRef")]
        why = (f" It names {others[0]}, and the ConfigMap is called busboard-config." if others else
               " It names a Secret, and busboard-config is a ConfigMap: that is a configMapRef." if any(e.get("secretRef") for e in c.get("envFrom", [])) else "")
        raise Fail(f"The api container does not take its environment from busboard-config.{why} " + ("Correct the entry" if why else "Add an envFrom entry with a configMapRef to it") + ".",
                   expected="envFrom: configMapRef busboard-config", actual=c.get("envFrom", "none"))
    if refs[0].get("prefix"):
        raise Fail(f"The envFrom entry puts {refs[0]['prefix']} in front of every name, so the API finds {refs[0]['prefix']}LOG_FORMAT and looks for LOG_FORMAT. Leave the "
                   "prefix out.", expected="the names as they stand in the ConfigMap", actual=f"prefix: {refs[0]['prefix']}")
    wait_rollout("deployment", "api")
    everyone = pods_of("app.kubernetes.io/component=api")
    pods = [p for p in everyone if is_ready(p)]
    if not pods:
        raise Fail("api has no ready pods" + (f" ({pod_problem(everyone[-1])})" if everyone else "") + ". `kubectl rollout "
                   "status deployment/api -n busboard` waits for the new ones.", expected="a ready api pod", actual="none")
    r = kubectl("exec", "-n", "busboard", pods[0]["metadata"]["name"], "--", "printenv", "LOG_FORMAT")
    if r.stdout.strip() != "json":
        raise Fail("A running api pod does not see LOG_FORMAT=json: it was started before the ConfigMap changed, and a program keeps the environment that it started with. "
                   "`kubectl rollout restart deployment/api -n busboard` makes new pods.", expected="json", actual=r.stdout.strip() or r.stderr.strip())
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
        raise Fail("feed-token should be a generic (Opaque) Secret with one key, feed_token. In --from-file=KEY=PATH the word before the second = becomes the key; without it, "
                   "the key is the name of the file. Delete the Secret and create it again.",
                   expected="Opaque, key feed_token", actual=f"{sec.get('type')}, key {', '.join(sec.get('data', {})) or 'none'}")
    token = base64.b64decode(sec["data"]["feed_token"])
    real = open(os.path.join(here, "..", "busboard", "secrets", "feed_token.txt"), "rb").read()
    if token.strip() != real.strip():
        path = b"feed_token.txt" in token
        raise Fail("The Secret feed-token does not hold the token from busboard/secrets/feed_token.txt." + (
            " It holds the path of that file: --from-literal takes a text as it stands, and --from-file reads the file." if path else "")
            + " Delete the Secret and create it again.", expected="what stands in the file", actual="the path of the file" if path else f"another text, {len(token.strip())} characters long")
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
        path = (mount or {}).get("mountPath", "").rstrip("/")
        why = ("" if not mount else " mountPath names the folder in which the keys appear as files: with yours, the token would be /etc/feed/feed_token/feed_token." if path == "/etc/feed/feed_token"
               else " The feed looks for its token in another folder than the one where you put it." if path != "/etc/feed" else " The place is right, and the container may still write there.")
        raise Fail(f"The token volume should be mounted read-only at /etc/feed.{why}", expected="mountPath: /etc/feed, readOnly: true", actual=mount or "the container mounts it nowhere")
    proto = get("pod", "feed-proto")
    if proto is not None and not proto["metadata"].get("deletionTimestamp"):
        raise Fail("The chapter 2 prototype feed-proto still runs. Delete it: it has the feed's labels, so "
                   "`kubectl logs deploy/feed` may even pick it instead of the real feed.", expected="no feed-proto", actual="feed-proto")
    if d["spec"].get("replicas") == 0:
        raise Fail("The Deployment feed asks for no copy at all, so no feed runs. Bring its one copy back: apply k8s/feed.yaml.", expected="1 copy", actual="replicas: 0")
    wait_rollout("deployment", "feed")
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
        only_owner = len(seen) == 2 and int(seen[0], 8) & 0o077 == 0
        raise Fail(("In the feed's container only the owner may use the token file, but it is allowed to change it, too. It only has to read it." if only_owner else
                    "In the feed's container, more than its owner may do something with the token file.") + " The volume says which permission its files get.",
                   expected="0400 (-r--------)", actual=f"0{seen[0]} ({seen[1]})" if len(seen) == 2 else "no answer")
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

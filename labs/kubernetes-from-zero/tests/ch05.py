"""Chapter 5: the API's settings from a ConfigMap, the feed's token from a Secret (as a 0400 file, never an env var)."""
import base64
import hashlib
import os
import time

from common import Fail, get, is_ready, kubectl, need, pods_of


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
    pods = [p for p in pods_of("app.kubernetes.io/component=api") if is_ready(p)]
    if not pods:
        raise Fail("api has no ready pods. `kubectl rollout status deployment/api -n busboard` waits for the new ones.")
    r = kubectl("exec", "-n", "busboard", pods[0]["metadata"]["name"], "--", "printenv", "LOG_FORMAT")
    if r.stdout.strip() != "json":
        raise Fail("A running api pod does not see LOG_FORMAT=json yet: it was started before the change.",
                   expected="json", actual=r.stdout.strip() or r.stderr.strip())
    return "The API reads its settings from busboard-config: one place to change them, for every copy."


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
    vol = next((v for v in spec.get("volumes", []) if v.get("secret", {}).get("secretName") == "feed-token"), None)
    if vol is None:
        raise Fail("feed has no volume made from the Secret feed-token.", expected="volumes: secret feed-token", actual=spec.get("volumes"))
    if vol["secret"].get("defaultMode") != 0o400:
        raise Fail("The token file should be readable by its owner only: defaultMode 0400.", expected="0400 (256)",
                   actual=oct(vol["secret"]["defaultMode"]) if vol["secret"].get("defaultMode") is not None else "the default, 0644")
    c = spec["containers"][0]
    mount = next((m for m in c.get("volumeMounts", []) if m.get("name") == vol["name"]), None)
    if not mount or mount.get("mountPath") != "/etc/feed" or not mount.get("readOnly"):
        raise Fail("The token volume should be mounted read-only at /etc/feed.", expected="/etc/feed, readOnly", actual=mount)
    if get("pod", "feed-proto") is not None:
        raise Fail("The chapter 2 prototype feed-proto still runs. Delete it: it has the feed's labels, so "
                   "`kubectl logs deploy/feed` may even pick it instead of the real feed.", expected="no feed-proto")
    pods = [p for p in pods_of("app.kubernetes.io/component=feed") if is_ready(p)]
    if not pods:
        raise Fail("feed has no ready pod. `kubectl logs -n busboard deploy/feed` shows why.")
    name = pods[0]["metadata"]["name"]
    r = kubectl("exec", "-n", "busboard", name, "--", "sha256sum", "/etc/feed/feed_token")
    if r.stdout.split()[:1] != [hashlib.sha256(token).hexdigest()]:
        raise Fail("The feed pod's /etc/feed/feed_token is not the Secret's token.", actual=(r.stdout or r.stderr).strip()[:120])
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

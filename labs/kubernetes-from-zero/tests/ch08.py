"""Chapter 8: the whole board (web, api, feed, cache, db) behind a NodePort, and nginx's config from a ConfigMap."""
import json
import re
import time

from common import _NO_PROXY, Fail, endpoints, http_get, is_ready, label_slip, need, pod_problem, pods_of, wait_rollout

BOARD = "http://127.0.0.1:30080"
CONF_D = "/etc/nginx/conf.d"
WEB = "app.kubernetes.io/part-of=busboard,app.kubernetes.io/component=web"


def _leads_to_nginx(service: str) -> None:
    """Every ready pod behind this Service must be one of web's, asked on the port where nginx listens. The API has a page of its own, so the page alone does not tell."""
    behind, strangers = [], []
    for _ in range(10):
        ours = {p["status"].get("podIP") for p in pods_of(WEB)}
        behind = endpoints(service)
        strangers = [e for e in behind if e.rsplit(":", 1)[0] not in ours]
        if behind and not strangers:
            break
        time.sleep(1)
    if strangers:
        names = {p["status"].get("podIP"): p["metadata"]["name"] for p in pods_of("app.kubernetes.io/part-of=busboard")}
        raise Fail(f"The Service {service} leads past nginx, to pods that are not web's. Compare its selector with the labels of the web pod: the component decides.",
                   expected="the web pod, port 8080", actual=", ".join(names.get(e.rsplit(":", 1)[0], e) for e in strangers))
    if not behind or not all(e.endswith(":8080") for e in behind):
        raise Fail(f"The Service {service} does not lead to nginx: compare its selector with the labels of the web pod, and its "
                   "targetPort with the port nginx listens on.", expected="the web pod, port 8080", actual=behind or "no pod")


def _complete(services: list[dict]) -> None:
    """The two labels and the port's name, which the task asks for in both Services. They work without, so this comes last, and everything that is missing is said at once."""
    want, gaps, got = {"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/component": "web"}, [], []
    for svc in services:
        name, labels, names = svc["metadata"]["name"], svc["metadata"].get("labels"), [p.get("name") for p in svc["spec"].get("ports", [])]
        slip = label_slip(labels, want)
        if slip:
            gaps.append(f"{name} {slip}")
            got.append(f"{name} with {', '.join(f'{k}={v}' for k, v in (labels or {}).items()) or 'no labels'}")
        if "http" not in names:
            gaps.append(f"the port entry of {name} should be named http")
            got.append(f"the port of {name} {'called ' + names[0] if names and names[0] else 'without a name'}")
    if gaps:
        raise Fail("Both Services lead to nginx. Of what the task asks for, this is still missing: " + "; ".join(gaps) + "."
                   + (" (The labels in the selector pick the pods. These are the Service's own, under its metadata.)" if any("label" in g for g in gaps) else ""),
                   expected=", ".join(f"{k}: {v}" for k, v in want.items()) + ", and a port named http, in both", actual="; ".join(got))


def _content_type(path: str) -> str:
    try:
        with _NO_PROXY.open(BOARD + path, timeout=5) as r:
            return r.headers.get("Content-Type", "")
    except OSError:
        return "text/plain"          # it has answered a moment ago: nothing to remark


def _nginx_crash() -> str:
    """What nginx in the newest pod of web ended with, or nothing while it runs or has not started."""
    pods = sorted(pods_of(WEB), key=lambda p: p["metadata"]["creationTimestamp"])
    said = pod_problem(pods[-1]) if pods and not is_ready(pods[-1]) else ""
    return said if "exit code" in said else ""


def whole_board(here: str) -> str:
    for kind, name in [("deployment", "api"), ("deployment", "cache"), ("deployment", "feed"), ("deployment", "web"),
                       ("statefulset", "db")]:
        obj = need(kind, name, how="Apply k8s/web.yaml from 08-whole-board." if name == "web" else "An earlier chapter made it, and the board needs it.")
        if obj["spec"].get("replicas", 1) == 0:
            raise Fail(f"{kind} {name} is scaled to 0 copies. Bring it back: `kubectl scale {kind}/{name} -n busboard --replicas=1`.",
                       expected="at least one copy", actual=0)
        wait_rollout(kind, name, timeout=60)
    svc = need("service", "web", how="Add it to k8s/web.yaml.")
    if not any(p.get("port") == 8080 for p in svc["spec"].get("ports", [])):
        raise Fail("The Service web should take port 8080.", expected=8080, actual=[p.get("port") for p in svc["spec"].get("ports", [])])
    more = ""
    if svc["spec"].get("type", "ClusterIP") != "ClusterIP":
        more = (f" One thing to tidy up: the Service web has the type {svc['spec']['type']}, so the node has a second open port to the same pods ({', '.join(str(p.get('nodePort')) for p in svc['spec'].get('ports', []))}). "
                "Callers inside the cluster need none, and web-preview is there for the others: leave the type out.")
    _leads_to_nginx("web")
    prev = need("service", "web-preview", how="Add it to k8s/web.yaml.")
    if prev["spec"].get("type") != "NodePort" or not any(p.get("nodePort") == 30080 for p in prev["spec"].get("ports", [])):
        raise Fail("web-preview should be a NodePort Service on port 30080 (the Preview tab looks there).",
                   expected="NodePort 30080", actual=f"{prev['spec'].get('type')} {', '.join(str(p.get('nodePort') or 'without a node port') for p in prev['spec'].get('ports', []))}")
    _leads_to_nginx("web-preview")
    code, page = http_get(f"{BOARD}/", wait=10)
    if code != 200 or "Busboard" not in page:
        raise Fail("The board page does not come back from port 30080.", expected="200 and the board page", actual=f"{code} {page[:80]}")
    for _ in range(15):          # a feed that has just come back needs a moment
        code, body = http_get(f"{BOARD}/api/arrivals")
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if data and len(data.get("routes", [])) == 6 and data.get("source") == "live":
            break
        time.sleep(1)
    if data is None:
        raise Fail("/api/arrivals through nginx did not answer JSON: is nginx passing /api on to the api Service?", expected="the arrivals as JSON",
                   actual=f"{code} {body[:120]}")
    if len(data.get("routes", [])) != 6 or data.get("source") != "live":
        raise Fail("The board should show six routes from the live feed.", expected="6 routes, source live",
                   actual=f"{len(data.get('routes', []))} routes, source {data.get('source')}")
    _complete([svc, prev])
    return "Busboard runs whole on Kubernetes: web, api, feed, cache and db, found by their Service names." + more


def web_config(here: str) -> str:
    cm = need("configmap", "web-config", how="Create it from default.conf with kubectl create configmap.")
    if not any("/healthz" in re.sub(r"(?m)#.*$", "", text) for text in (cm.get("data") or {}).values()):          # the TODO, a comment, names the path as well
        raise Fail("web-config's default.conf has no /healthz location yet. Change the file default.conf, then update the "
                   "ConfigMap from it.", expected="a location for /healthz", actual="none")
    spec = need("deployment", "web", how="Apply k8s/web.yaml.")["spec"]["template"]["spec"]
    vols = [v["name"] for v in spec.get("volumes", []) if v.get("configMap", {}).get("name") == "web-config"
            or any((s.get("configMap") or {}).get("name") == "web-config" for s in (v.get("projected") or {}).get("sources", []))]
    mounts = [m for m in spec["containers"][0].get("volumeMounts", []) if m.get("name") in vols]
    one_file = [m for m in mounts if m.get("subPath") and m["mountPath"].startswith(CONF_D + "/")]      # the one file, in the same folder
    if not one_file and not any(m.get("mountPath", "").rstrip("/") == CONF_D for m in mounts):
        raise Fail(f"web should mount the ConfigMap web-config at {CONF_D}.", expected=f"{CONF_D} from web-config",
                   actual=", ".join(m["mountPath"] for m in mounts) or ("the volume is there, and no container mounts it" if vols else "no volume from web-config"))
    crash, code, body = "", 0, ""
    try:                         # Check may be pressed right after apply
        wait_rollout("deployment", "web", timeout=60)
        need("service", "web-preview", how="It belongs to the first task, and Check asks for /healthz through it.")
        _leads_to_nginx("web-preview")
    except Fail:
        crash = _nginx_crash()
        if not crash:
            raise
    for i in range(12):
        try:
            code, body = http_get(f"{BOARD}/healthz")
        except Fail:
            code, body = 0, ""
        crash = crash or _nginx_crash()
        if crash or (code and (i > 3 or "Busboard" not in body)):          # the board page may still come from the old pod for a moment; nothing else gets better by waiting
            break
        time.sleep(1)
    if crash:
        raise Fail(f"nginx does not start with this config: {crash}. Repair default.conf, load it into the ConfigMap again, then restart web.",
                   expected="200 ok", actual="no nginx that runs")
    answer = body.strip()
    if code != 200 or answer.lower() != "ok":
        said = " ".join(re.sub(r"<[^>]*>", " ", body).split())[:60]
        if said.lower() == "ok":          # <p>ok</p>
            said = answer[:60]
        if not code and not any(k.endswith(".conf") for k in cm["data"]):
            raise Fail(f"nginx runs and answers nothing: the ConfigMap web-config holds the config under the key {', '.join(cm['data'])}, and nginx reads only files that end in .conf. Make it "
                       "again from the file, then the key is the file's name, and restart web.", expected="the key default.conf", actual=", ".join(cm["data"]))
        if not code:
            raise Fail("nginx runs with this config and does not answer on its port 8080. Compare default.conf with the file as you got it: is `listen 8080;` still there, inside the server block?",
                       expected="200 ok", actual="no answer")
        if code != 200 or "Busboard" not in body:
            raise Fail("nginx has a location for /healthz now, but it does not answer with 200 and just ok. Correct default.conf, load it into the ConfigMap again, then restart web.",
                       expected="200 ok", actual=f"{code} {said or 'and no text'}")
        raise Fail("/healthz should answer 200 with just ok (that is the board page: nginx's fallback answers any unknown path with it). Did web restart after the ConfigMap changed? `kubectl "
                   "rollout restart deployment/web -n busboard` does that.",
                   expected="200 ok", actual=f"{code} and the board page")
    code, body = http_get(f"{BOARD}/healthz-longer")
    if code == 200 and body.strip() == answer:
        raise Fail("The location answers ok on longer paths as well, for example on /healthz-longer. The task asks for exactly /healthz: the robots.txt "
                   "example of the step before shows how a location says so.", expected="the board page on /healthz-longer", actual="ok")
    lost = code == 404
    code, body = http_get(f"{BOARD}/api/stops")
    if code != 200 or body.count('"route"') < 6:
        raise Fail("/api/stops through nginx should list the six stops." + (" The rule for /api/ in default.conf passes such requests on to the API: is it still as it was?" if code == 404 or "<" in body else ""),
                   expected="6 stops", actual=f"{code} {' '.join(re.sub(r'<[^>]*>', ' ', body).split())[:80]}")
    kind, more = _content_type("/healthz"), ""
    if not kind.startswith("text/plain"):
        more = (f" One thing to tidy up: nginx calls this answer {kind or 'nothing'}, and it is plain text. `default_type` in the location says so, as in the robots.txt example.")
    if answer != "ok":
        more += f" The task writes ok in small letters, and yours says {answer}: a health check that compares the text would notice."
    if lost:
        more += (" An unknown path gets a 404 now, because the last rule of default.conf, `location /` with its try_files, is gone. The image's config answers such paths with the board page, on purpose.")
    if one_file:
        more += (" You mounted the one file with subPath. That works, and it has a price: such a file never follows a change of the ConfigMap, not even after a minute; only a new pod gets it.")
    return "nginx's config lives in a ConfigMap now: a change is a new ConfigMap and a restart, not a new image." + more

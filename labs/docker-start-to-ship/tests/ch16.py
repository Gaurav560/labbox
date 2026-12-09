"""Chapter 16: structured logs with a request id; log rotation on every service."""
import json
import time
import urllib.request
import uuid

from common import Fail, docker, need_container

NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def json_logs(here: str) -> str:
    c = need_container("busboard-api-1", "Start the project: docker compose up -d --build --wait")
    env = dict(e.split("=", 1) for e in c["Config"]["Env"])
    if env.get("LOG_FORMAT") != "json":
        raise Fail("api does not have LOG_FORMAT=json in its environment. Add it under api's environment and "
                   "docker compose up -d.", expected="LOG_FORMAT=json", actual=env.get("LOG_FORMAT", "not set"))
    rid = f"labbox-{uuid.uuid4().hex[:8]}"
    req = urllib.request.Request("http://127.0.0.1:8080/api/arrivals", headers={"X-Request-ID": rid})
    try:
        NO_PROXY.open(req, timeout=10).read()
    except OSError as e:
        raise Fail(f"The board on port 8080 did not answer ({e}).")
    time.sleep(1)
    logs = docker("logs", "--since", "120s", "busboard-api-1")
    lines = [l for l in (logs.stdout + logs.stderr).splitlines() if l.strip()]
    bad = []
    mine = None
    reloader = ("Will watch for changes", "Uvicorn running on", "Started reloader process", "Stopping reloader process")
    for line in lines:
        try:
            data = json.loads(line)
        except ValueError:
            if not any(r in line for r in reloader):  # --reload's supervisor (development only) speaks before the app loads
                bad.append(line)
            continue
        if data.get("request_id") == rid:
            mine = data
    if bad:
        raise Fail("Some of the API's log lines are not JSON.", expected="every line a JSON object", actual=bad[0][:160])
    if mine is None:
        raise Fail("The checks sent a request with its own X-Request-ID through the web front, and no API log line "
                   "carries it.", expected=f'"request_id": "{rid}"', actual=f"{len(lines)} lines, none with that id")
    for key in ("level", "msg", "status", "path"):
        if key not in mine:
            raise Fail(f"The request's log line has no {key}.", actual=json.dumps(mine)[:200])
    return ("Every API log line is now a JSON object, and the request the checks sent through the web front appears "
            "with its own id, its status and how long it took: searchable, countable, and traceable across services.")


def log_rotation(here: str) -> str:
    found = []
    for svc in ("db", "cache", "api", "feed", "web"):
        c = need_container(f"busboard-{svc}-1", "Start the project: docker compose up -d --build --wait")
        lc = c["HostConfig"]["LogConfig"]
        size = (lc.get("Config") or {}).get("max-size")
        if lc.get("Type") != "local" or not size:
            raise Fail(f"{svc} does not use the local log driver with a max-size. Give every service the x-logging "
                       "block (<<: *logging) and docker compose up -d.", expected="local, max-size 10m",
                       actual=f"{lc.get('Type')}, max-size {size or 'none'}")
        found.append(svc)
    return ("All five services log through the local driver with rotation (3 files of 10 MB at most): a chatty or "
            "broken service can no longer fill the disk with logs.")

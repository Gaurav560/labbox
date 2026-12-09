"""Chapter 13: migrations as a one-off job; Redis that survives a crash."""
import json
import subprocess
import time
import uuid
from pathlib import Path

from common import Fail, docker


def _config(here: str) -> dict:
    r = subprocess.run(["docker", "compose", "-f", str(Path(here) / "compose.yaml"), "config", "--format", "json"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Fail(f"compose.yaml is not valid: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout)


def _psql(sql: str) -> str:
    return docker("exec", "busboard-db-1", "psql", "-U", "postgres", "-tAc", sql).stdout.strip()


def migrate_route(here: str) -> str:
    cfg = _config(here)
    if "migrate" not in cfg["services"]:
        raise Fail("compose.yaml has no migrate service yet.", expected="a service migrate", actual=", ".join(cfg["services"]))
    cond = ((cfg["services"]["api"].get("depends_on") or {}).get("migrate") or {}).get("condition")
    if cond != "service_completed_successfully":
        raise Fail("api does not wait for migrate to finish: under api's depends_on, give migrate the condition "
                   "service_completed_successfully.", expected="service_completed_successfully", actual=cond or "no condition")
    state = docker("inspect", "-f", "{{.State.Status}} {{.State.ExitCode}}", "busboard-migrate-1").stdout.strip()
    if state != "exited 0":
        logs = docker("logs", "--tail", "5", "busboard-migrate-1")
        raise Fail("migrate has not finished successfully. Its last lines: "
                   f"{(logs.stdout + logs.stderr).strip()[-300:] or '(none)'}", expected="exited 0", actual=state or "no container")
    seven = _psql("SELECT count(*) FROM stops WHERE route = '7'")
    if seven != "3":
        raise Fail("Route 7's stops are not in the database. Does migrate run every file in migrations/?",
                   expected="3 stops on route 7", actual=seven or "no stops table")
    return ("Route 7 arrived through a migration: a one-off job that runs before the API, every time, and changes only "
            "what is missing. Init scripts run once, on an empty volume; migrations run on every deploy.")


def redis_persist(here: str) -> str:
    cfg = _config(here)
    cache = cfg["services"].get("cache", {})
    vols = [v for v in cache.get("volumes", []) if v.get("type") == "volume" and v.get("source") == "cache-data"]
    if not vols or vols[0].get("target") != "/data":
        raise Fail("cache does not keep /data in the named volume cache-data.", expected="cache-data:/data",
                   actual=", ".join(f"{v.get('source')}:{v.get('target')}" for v in cache.get("volumes", [])) or "no volume")
    aof = docker("exec", "busboard-cache-1", "redis-cli", "config", "get", "appendonly").stdout.split()
    if aof[-1:] != ["yes"]:
        raise Fail("The running cache has the append-only file off. Start redis-server with --appendonly yes "
                   "(command: in compose.yaml) and docker compose up -d.", expected="appendonly yes", actual=" ".join(aof) or "no answer")
    marker = f"check-{uuid.uuid4().hex[:8]}"
    docker("exec", "busboard-cache-1", "redis-cli", "set", "labbox:marker", marker)
    time.sleep(2)
    docker("kill", "--signal", "KILL", "busboard-cache-1")
    docker("start", "busboard-cache-1")
    got = ""
    for _ in range(20):
        got = docker("exec", "busboard-cache-1", "redis-cli", "get", "labbox:marker").stdout.strip()
        if got:
            break
        time.sleep(0.5)
    docker("exec", "busboard-cache-1", "redis-cli", "del", "labbox:marker")
    if got != marker:
        raise Fail("The checks wrote a key, waited 2 s, killed Redis with signal 9 and started it again: the key was lost.",
                   expected=marker, actual=got or "(nothing)")
    return ("A key written two seconds before a crash (kill -9, no chance to save) was still there: the append-only file "
            "on the cache-data volume had it. Redis is now a store you can restart without losing live positions.")

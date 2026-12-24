"""Chapter 13: migrations as a one-off job; Redis that survives a crash."""
import time
import uuid

from common import Fail, compose_config, docker, inspect, last_words, need_container, need_project


def _psql(sql: str) -> str:
    return docker("exec", "busboard-db-1", "psql", "-U", "postgres", "-tAc", sql).stdout.strip()


def _job_state(name: str) -> str:
    """'exited 0', 'running 0', 'created 0', or '' when there is no such container."""
    c = inspect(name)
    return f"{c['State']['Status']} {c['State']['ExitCode']}" if c else ""


def migrate_route(here: str) -> str:
    cfg = compose_config(here)
    if "migrate" not in cfg["services"]:
        raise Fail("compose.yaml has no migrate service yet.", expected="a service migrate", actual=", ".join(cfg["services"]))
    job = cfg["services"]["migrate"]
    waits = ((job.get("depends_on") or {}).get("db") or {}).get("condition")
    if waits != "service_healthy" and "pg_isready" not in str(job.get("command")):
        raise Fail("migrate does not wait until db is healthy. It may work now, while db is up; on a fresh start the job would run before "
                   "Postgres answers, and fail.", expected="migrate waits for db: service_healthy", actual=waits or "it does not wait")
    cond = ((cfg["services"].get("api", {}).get("depends_on") or {}).get("migrate") or {}).get("condition")
    if cond != "service_completed_successfully":
        raise Fail("api does not wait for migrate to finish: under api's depends_on, give migrate the condition "
                   "service_completed_successfully.", expected="service_completed_successfully", actual=cond or "no condition")
    need_project(here, "docker compose up -d --wait")
    state = _job_state("busboard-migrate-1")
    for _ in range(90):  # a slow machine: the database may still be starting, or the job still working
        if state not in ("created 0", "running 0"):
            break
        db = inspect("busboard-db-1")
        if db is None or db["State"]["Status"] == "exited":
            break
        time.sleep(1)
        state = _job_state("busboard-migrate-1")
    if state in ("", "created 0"):
        db = inspect("busboard-db-1")
        if db is not None and not db["State"]["Running"]:
            raise Fail(f"migrate never started, because its database is down: db stopped with exit code {db['State']['ExitCode']}. Its "
                       f"last log lines: {last_words('busboard-db-1')}", expected="db running and healthy", actual="exited")
        raise Fail("migrate has not run yet: it waits for a condition that is not met, or the project was not started after you "
                   "changed compose.yaml. Run docker compose up -d --wait and read what it says.", expected="migrate: exited 0",
                   actual="created, never started" if state else "no container")
    if state != "exited 0":
        raise Fail(f"migrate has not finished successfully. Its last lines: {last_words('busboard-migrate-1')}", expected="exited 0",
                   actual=state)
    need_container("busboard-db-1", "docker compose up -d --wait")
    seven = _psql("SELECT count(*) FROM stops WHERE route = '7'")
    if seven != "3":
        raise Fail("Route 7's stops are not in the database. Does migrate apply every file in migrations/ to db? Its log: "
                   f"{last_words('busboard-migrate-1')}", expected="3 stops on route 7", actual=seven or "no stops table")
    need_container("busboard-api-1", "docker compose up -d --wait")
    return ("Route 7 arrived through a migration: a one-off job that runs before the API, every time, and changes only "
            "what is missing. Init scripts run once, on an empty volume; migrations run on every deploy.")


def _redis(*args: str) -> str:
    return docker("exec", "busboard-cache-1", "redis-cli", *args).stdout.strip()


def _need_answer(when: str) -> None:
    """Redis may still be starting, or reading its files: then it answers nothing, or 'LOADING ...'."""
    deadline = time.time() + 60
    while (said := _redis("ping")) != "PONG":
        if time.time() > deadline:
            need_container("busboard-cache-1", "docker compose up -d --wait")
            raise Fail(f"Redis {when} and gives no answer yet after a minute. Press Check once more in a moment.", expected="PONG",
                       actual=said or "nothing")
        time.sleep(0.5)


def redis_persist(here: str) -> str:
    cfg = compose_config(here)
    cache = cfg["services"].get("cache", {})
    vols = [v for v in cache.get("volumes", []) if v.get("type") == "volume" and v.get("source") == "cache-data"]
    if not vols or vols[0].get("target") != "/data":
        raise Fail("cache does not keep /data in the named volume cache-data.", expected="cache-data:/data",
                   actual=", ".join(f"{v.get('source')}:{v.get('target')}" for v in cache.get("volumes", [])) or "no volume")
    c = need_container("busboard-cache-1", "docker compose up -d --wait")
    _need_answer("runs")
    aof = _redis("config", "get", "appendonly").split()
    if aof[-1:] != ["yes"]:
        raise Fail("The running cache has the append-only file off. Start redis-server with --appendonly yes "
                   "(command: in compose.yaml) and docker compose up -d.", expected="appendonly yes", actual=" ".join(aof) or "no answer")
    if "busboard_cache-data" not in [m.get("Name") for m in c.get("Mounts", [])]:
        raise Fail("compose.yaml gives cache the volume, but the running cache does not have it yet: docker compose up -d --wait",
                   expected="busboard_cache-data at /data", actual="another volume")
    marker = f"check-{uuid.uuid4().hex[:8]}"
    _redis("set", "labbox:marker", marker)
    time.sleep(2)
    docker("kill", "--signal", "KILL", "busboard-cache-1")
    docker("start", "busboard-cache-1")
    _need_answer("was killed and started again by the checks")
    got = _redis("get", "labbox:marker")
    _redis("del", "labbox:marker")
    if got != marker:
        raise Fail("The checks wrote a key, waited 2 s, killed Redis with signal 9 and started it again: the key was lost.",
                   expected=marker, actual=got or "(nothing)")
    return ("A key written two seconds before a crash (kill -9, no chance to save) was still there: the append-only file "
            "on the cache-data volume had it. Redis is now a store you can restart without losing live positions.")

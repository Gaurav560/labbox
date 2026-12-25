"""Chapter 13: migrations as a one-off job; Redis that survives a crash."""
import json
import re
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from common import Fail, _own_name, compose_config, docker, inspect, last_words, need_container, need_project, one_dollar, tail

TRY = "labbox-migrate-try"


def _psql(sql: str) -> str:
    return docker("exec", "busboard-db-1", "psql", "-U", "postgres", "-tAc", sql).stdout.strip()


def _job_state(name: str) -> str:
    """'exited 0', 'running 0', 'created 0', or '' when there is no such container."""
    c = inspect(name)
    return f"{c['State']['Status']} {c['State']['ExitCode']}" if c else ""


def _run_job(here: str, files: dict[str, str]) -> tuple[int | None, str]:
    """The learner's migrate service once more, as a container of its own, with these files at /migrations instead of the
    folder's: its exit code (None when it does not end) and what it said."""
    with tempfile.TemporaryDirectory(prefix="labbox-") as tmp:
        folder = Path(tmp) / "migrations"
        folder.mkdir()
        for name, text in files.items():
            (folder / name).write_text(text)
        for p in (Path(tmp), folder, *folder.iterdir()):  # whoever the job runs as must be able to read them
            p.chmod(0o755 if p.is_dir() else 0o644)
        other = {"type": "bind", "source": str(folder), "target": "/migrations", "read_only": True}
        (Path(tmp) / "try.yaml").write_text(json.dumps({"services": {"migrate": {"volumes": [other]}}}))
        docker("rm", "-f", TRY)
        try:
            r = subprocess.run(["docker", "compose", "-f", "compose.yaml", "-f", f"{tmp}/try.yaml", "run", "--rm", "--no-deps", "-T",
                                "--name", TRY, "migrate"], cwd=here, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace", timeout=60)
            code, out = r.returncode, r.stdout
        except subprocess.TimeoutExpired as e:
            code, out = None, (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else e.stdout or ""
        finally:
            docker("rm", "-f", TRY)
    return code, "\n".join(x for x in out.splitlines() if not x.startswith(" Container "))


def _applies_and_stops(here: str) -> None:
    """The two promises of the job, tried with files of the checks' own, which write only into a schema of their own: a new
    file in the folder is applied, and an SQL error ends the job, before the next file."""
    own = {p.name: p.read_text(errors="replace") for p in sorted((Path(here) / "migrations").glob("*.sql"))}
    there = lambda table: _psql(f"SELECT to_regclass('labbox_check.{table}') IS NOT NULL") == "t"
    try:
        _psql("DROP SCHEMA IF EXISTS labbox_check CASCADE")
        _psql("CREATE SCHEMA labbox_check")
        code, out = _run_job(here, {**own, "009_new.sql": "CREATE TABLE labbox_check.arrived (n int);\n"})
        if code != 0:
            raise Fail("Check ran your migrate job once more, with one new file in the folder, and it "
                       + ("did not end within a minute" if code is None else f"ended with exit code {code}")
                       + f". The job runs on every deploy, so it has to work every time. It said: {tail(out)}",
                       expected="exit code 0", actual="still running" if code is None else f"exit code {code}")
        if not there("arrived"):
            raise Fail("A new file in migrations/ was not applied: Check put one more .sql file into the folder and ran your job again. "
                       "The job has to take every .sql file it finds in /migrations, not the names of today's two.",
                       expected="every .sql file is applied", actual="the new file was left out")
        code, out = _run_job(here, {"001_good.sql": "CREATE TABLE labbox_check.one (n int);\n",
                                    "002_broken.sql": "INSERT INTO labbox_check.no_such_table VALUES (1);\nCREATE TABLE labbox_check.two (n int);\n",
                                    "003_next.sql": "CREATE TABLE labbox_check.three (n int);\n"})
        went_on = "psql went on in the same file: it stops only with ON_ERROR_STOP=1" if there("two") else \
            "the loop went on with the next file: || exit 1 behind psql ends it there" if there("three") else ""
        if code == 0:
            raise Fail("Check ran your job with a migration that has an SQL error. The job ended with exit code 0 all the same, so the "
                       "API would start against a half-changed database." + (f" After the error {went_on}." if went_on else ""),
                       expected="the job stops at the first error, with an exit code that is not 0", actual="exit code 0")
        if went_on:
            raise Fail(f"Check ran your job with a migration that has an SQL error. After the error {went_on}.",
                       expected="the job stops at the first error", actual="what came after the error was applied too")
    finally:
        _psql("DROP SCHEMA IF EXISTS labbox_check CASCADE")


def migrate_route(here: str) -> str:
    cfg = compose_config(here)
    if "migrate" not in cfg["services"]:
        raise Fail("compose.yaml has no migrate service yet.", expected="a service migrate", actual=", ".join(cfg["services"]))
    job = cfg["services"]["migrate"]
    mount = next((v for v in job.get("volumes") or [] if str(v.get("source")).rstrip("/") == f"{here.rstrip('/')}/migrations"), None)
    if mount is None or mount.get("target", "").rstrip("/") != "/migrations":
        raise Fail("migrate does not have the folder migrations at /migrations.", expected="./migrations:/migrations:ro",
                   actual=f"./migrations at {mount.get('target')}" if mount else "the folder is not mounted")
    if not mount.get("read_only"):
        raise Fail("migrate may write into your migrations folder: a job that only reads files gets them read-only (:ro).",
                   expected="./migrations:/migrations:ro", actual="./migrations:/migrations")
    waits = ((job.get("depends_on") or {}).get("db") or {}).get("condition")
    image = str(job.get("image") or "no image").removeprefix("docker.io/").removeprefix("library/").split("@")[0]
    if image != "postgres:19-alpine":
        raise Fail("migrate does not run the image of the task. psql comes from it, and it should be the version of the database.",
                   expected="postgres:19-alpine", actual=image)
    if job.get("restart") not in (None, "no") and not str(job.get("restart")).startswith("on-failure"):
        raise Fail(f"migrate has restart: {job['restart']}, so Docker starts the job again each time it is done, and api waits for ever for it to end. A "
                   "job runs once: take that line out.", expected="no restart policy for a job", actual=f"restart: {job['restart']}")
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
    if not state:
        _own_name("busboard-migrate-1")
    if state in ("", "created 0"):
        db = inspect("busboard-db-1")
        if db is not None and not db["State"]["Running"]:
            raise Fail(f"migrate never started, because its database is down: db stopped with exit code {db['State']['ExitCode']}. Its "
                       f"last log lines: {last_words('busboard-db-1')}", expected="db running and healthy", actual="exited")
        raise Fail("migrate has not run yet: it waits for a condition that is not met, or the project was not started after you "
                   "changed compose.yaml. Run docker compose up -d --wait and read what it says.", expected="migrate: exited 0",
                   actual="created, never started" if state else "no container")
    if state != "exited 0":
        raise Fail(f"migrate has not finished successfully. Its last lines: {last_words('busboard-migrate-1')}.{one_dollar(here)}", expected="exited 0",
                   actual=state)
    need_container("busboard-db-1", "docker compose up -d --wait")
    seven = _psql("SELECT count(*) FROM stops WHERE route = '7'")
    if seven != "3":
        raise Fail("Route 7's stops are not in the database. Does migrate apply every file in migrations/ to db? Its log: "
                   f"{last_words('busboard-migrate-1')}", expected="3 stops on route 7", actual=seven or "no stops table")
    _applies_and_stops(here)
    need_container("busboard-api-1", "docker compose up -d --wait")
    return ("Route 7 arrived through a migration: a one-off job that runs before the API, every time, and changes only "
            "what is missing. Check tried it with a new file, which arrived, and with a broken one, which stopped it.")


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
        written = re.search(r"--appendonly\W+yes\b", " ".join(map(str, cache.get("command") or [])))
        raise Fail("The running cache has the append-only file off. " + ("compose.yaml switches it on, so this Redis was started before the change. Apply the "
                   "file: docker compose up -d --wait" if written else "Start redis-server with --appendonly yes (command: in compose.yaml), and then docker "
                   "compose up -d --wait."), expected="appendonly yes", actual=" ".join(aof) or "no answer")
    real = (cfg.get("volumes") or {}).get("cache-data", {}).get("name") or "busboard_cache-data"  # name: in the file changes it
    if real not in [m.get("Name") for m in c.get("Mounts", [])]:
        raise Fail("compose.yaml gives cache the volume, but the running cache does not have it yet: docker compose up -d --wait",
                   expected=f"{real} at /data", actual="another volume")
    marker = f"check-{uuid.uuid4().hex[:8]}"
    _redis("set", "labbox:marker", marker)
    time.sleep(2)
    docker("kill", "--signal", "KILL", "busboard-cache-1")
    docker("wait", "busboard-cache-1")  # comes back when Docker itself has noted the end
    docker("start", "busboard-cache-1")
    _need_answer("was killed and started again by the checks")
    got = _redis("get", "labbox:marker")
    _redis("del", "labbox:marker")
    if got != marker and _redis("config", "get", "appendonly").split()[-1:] == ["no"]:
        raise Fail("The append-only file was on, but only in the Redis that ran: somebody switched it on by hand (config set). After the crash Redis started "
                   "without it, and the key was lost. The switch belongs in compose.yaml, in the command of cache.", expected="appendonly yes after every start",
                   actual="appendonly no after the crash")
    if got != marker:
        raise Fail("The checks wrote a key, waited 2 s, killed Redis with signal 9 and started it again: the key was lost.",
                   expected=marker, actual=got or "(nothing)")
    return ("A key written two seconds before a crash (kill -9, no chance to save) was still there: the append-only file "
            "on the cache-data volume had it. Redis is now a store you can restart without losing live positions.")

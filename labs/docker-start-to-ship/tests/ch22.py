"""Chapter 22: two API replicas behind the web front; a backup proven by restoring it."""
import json
import subprocess
import time
from pathlib import Path

from common import Fail, docker, get_json

SCRATCH = "labbox-check-22-restore"


def two_replicas(here: str) -> str:
    names = [n for n in docker("ps", "--filter", "label=com.docker.compose.project=busboard",
                               "--filter", "label=com.docker.compose.service=api", "--format", "{{.Names}}").stdout.split() if n]
    if len(names) < 2:
        raise Fail("The api service does not run two copies. Give it deploy: replicas: 2 and docker compose up -d.",
                   expected="2 api containers", actual=f"{len(names)}: {' '.join(names) or 'none'}")
    seen = {}
    for _ in range(60):
        try:
            by = get_json("http://127.0.0.1:8080/api/arrivals", wait=3).get("served_by")
        except Fail:
            by = None
        if by:
            seen[by] = seen.get(by, 0) + 1
    if len(seen) < 2:
        raise Fail("Two api containers run, but every request through the web front went to the same one. The web front "
                   "resolves api when it starts: restart it after scaling (docker compose up -d --force-recreate web).",
                   expected="answers from 2 containers", actual=json.dumps(seen))
    return ("Two copies of the API answer behind one name: " + ", ".join(f"{k} {v}" for k, v in seen.items()) +
            " out of 60 requests. One can be replaced while the other serves.")


def backup_restore(here: str) -> str:
    dumps = sorted((Path(here) / "backups").glob("*.dump"), key=lambda p: p.stat().st_mtime)
    if not dumps:
        raise Fail("backups/ has no .dump file yet: docker compose --profile ops run --rm backup")
    dump = dumps[-1]
    if dump.stat().st_size == 0:
        raise Fail(f"{dump.name} is empty: look at the backup job's output.")
    live = docker("exec", "busboard-db-1", "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip()
    docker("rm", "-f", SCRATCH)
    docker("run", "-d", "--name", SCRATCH, "--label", "labbox.check=1", "-e", "POSTGRES_PASSWORD=scratch",
           "postgres:19-alpine", check=True)
    try:
        for _ in range(60):
            if docker("exec", SCRATCH, "pg_isready", "-U", "postgres", "-q").returncode == 0:
                break
            time.sleep(1)
        time.sleep(2)
        docker("cp", str(dump), f"{SCRATCH}:/tmp/restore.dump", check=True)
        r = docker("exec", SCRATCH, "pg_restore", "-U", "postgres", "-d", "postgres", "/tmp/restore.dump")
        if r.returncode != 0:
            raise Fail(f"{dump.name} could not be restored: {r.stderr.strip()[-300:]}. Was it made with pg_dump -Fc?")
        restored = docker("exec", SCRATCH, "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip()
    finally:
        docker("rm", "-f", SCRATCH)
    if not restored or restored != live:
        raise Fail("The newest backup restores, but not with the stops the live database has.", expected=live, actual=restored or "no stops table")
    script = subprocess.run(["bash", "restore.sh"], cwd=here, capture_output=True, text=True, timeout=180)
    if script.returncode != 0 or "restored" not in script.stdout:
        raise Fail("The backup is good, but your restore.sh did not finish with a restored count: run it and read its "
                   f"errors. {(script.stderr or script.stdout).strip()[-200:]}")
    return (f"{dump.name} restored into a fresh Postgres with all {restored} stops, the same as the live database: a "
            "backup you have restored is a backup; one you have not is a hope.")

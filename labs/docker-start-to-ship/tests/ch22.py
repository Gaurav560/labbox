"""Chapter 22: two API replicas behind the web front; a backup proven by restoring it."""
import json
import re
import subprocess
import time
from pathlib import Path

from common import Fail, commands_of, compose_config, docker, get_json, need_container, need_project, tail

UP = "docker compose up -d --build --wait"
SCRATCH = "labbox-check-22-restore"
COUNT = ("psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops")


def two_replicas(here: str) -> str:
    api = compose_config(here)["services"]["api"]
    copies = (api.get("deploy") or {}).get("replicas") or api.get("scale") or 1
    if copies != 2:
        raise Fail("compose.yaml does not ask for two copies of the API.", expected="2 copies of api", actual=copies)
    need_project(here, UP)
    names = sorted(docker("ps", "-a", "--filter", "label=com.docker.compose.project=busboard", "--filter",
                          "label=com.docker.compose.service=api", "--format", "{{.Names}}").stdout.split())
    for name in names:
        need_container(name, f"Start the project: {UP}")
    if len(names) != 2:
        raise Fail(f"The file asks for two copies of the API, but that is not what runs. Apply the file: cd {here} && {UP}",
                   expected="2 containers of api", actual=", ".join(names))
    seen: dict = {}
    for _ in range(120):
        try:
            by = get_json("http://127.0.0.1:8080/api/arrivals", wait=5).get("served_by")
        except Fail:
            by = None
        if by:
            seen[by] = seen.get(by, 0) + 1
        if len(seen) > 1 and sum(seen.values()) >= 60:
            break
    if not seen:
        raise Fail("Two copies of the API run, but through the web front on port 8080 no answer comes back. Is web running? docker compose "
                   "ps", expected="answers from 2 containers", actual="no answer")
    if len(seen) < 2:
        raise Fail("Two api containers run, but every request through the web front went to the same one. The web front "
                   "looks api up when it starts: start it again after scaling (docker compose up -d --force-recreate web).",
                   expected="answers from 2 containers", actual=json.dumps(seen))
    return ("Two copies of the API answer behind one name: " + ", ".join(f"{k} {v}" for k, v in seen.items()) +
            f" out of {sum(seen.values())} requests. One can be replaced while the other serves.")


def _job(here: str) -> None:
    """The service backup, as the task describes it."""
    r = subprocess.run(["docker", "compose", "--profile", "ops", "config", "--format", "json"], cwd=here, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        compose_config(here)
        raise Fail(f"Compose cannot use compose.yaml: {tail(r.stderr)}", expected="a valid Compose file", actual="an error")
    job = json.loads(r.stdout)["services"].get("backup")
    if job is None:
        raise Fail("compose.yaml has no service backup in the profile ops yet.", expected="a job named backup", actual="none")
    if "backup" in (compose_config(here).get("services") or {}):
        raise Fail("The job backup would run at every start of Busboard. It belongs in the profile ops, so that it runs only on request.",
                   expected="backup only with --profile ops", actual="backup in every start")
    if str(job.get("user", "")).split(":")[0] != "1000":
        raise Fail("The job does not run as user 1000, so its files would not belong to you.", expected="user 1000", actual=job.get("user") or "root")
    if (job.get("image") or "").removeprefix("docker.io/library/") != "postgres:19-alpine":
        raise Fail("The job does not run postgres:19-alpine, which has pg_dump for this database.", expected="postgres:19-alpine", actual=job.get("image"))
    if ((job.get("depends_on") or {}).get("db") or {}).get("condition") != "service_healthy":
        raise Fail("The job does not wait until db is healthy.", expected="backup waits for db: healthy",
                   actual=str((job.get("depends_on") or {}).get("db", {}).get("condition", "it does not wait for db")))


def backup_restore(here: str) -> str:
    _job(here)
    need_project(here, UP)
    need_container("busboard-db-1", f"Start the project: {UP}")
    folder = Path(here) / "backups"
    before = {p: p.stat().st_mtime for p in folder.glob("*.dump")}
    r = subprocess.run(["docker", "compose", "--profile", "ops", "run", "--rm", "backup"], cwd=here, capture_output=True, text=True, errors="replace",
                       timeout=100)
    written = sorted((p for p in folder.glob("*.dump") if p.stat().st_mtime != before.get(p)), key=lambda p: p.stat().st_mtime)
    if r.returncode != 0 or not written:
        raise Fail(f"Check ran your job (docker compose --profile ops run --rm backup), and it wrote no .dump file into backups/. It said: "
                   f"{tail((r.stderr or '') + (r.stdout or ''))}", expected="a new file in backups/", actual=f"exit code {r.returncode}, no new file")
    dump = written[-1]
    ours = dump not in before  # a name that counts only minutes may be the learner's own dump of this minute: leave that one
    if len(re.findall(r"\d", dump.name)) < 10:
        if ours:
            dump.unlink()
        raise Fail(f"Your job calls the file {dump.name}. The next run would write over it, and yesterday's backup is gone. The name needs the "
                   "date and the time, as in the gates' job.", expected="busboard-DATE-TIME.dump", actual=dump.name)
    try:
        live = docker("exec", "busboard-db-1", *COUNT).stdout.strip()
        docker("rm", "-f", SCRATCH)
        docker("run", "-d", "--name", SCRATCH, "--label", "labbox.check=1", "-e", "POSTGRES_PASSWORD=scratch", "postgres:19-alpine", check=True)
        for _ in range(90):
            if docker("exec", SCRATCH, "pg_isready", "-h", "127.0.0.1", "-q").returncode == 0:
                break
            time.sleep(1)
        docker("cp", str(dump), f"{SCRATCH}:/tmp/restore.dump", check=True)
        r = docker("exec", SCRATCH, "pg_restore", "-U", "postgres", "-d", "postgres", "/tmp/restore.dump")
        if r.returncode != 0:
            raise Fail(f"Your job wrote {dump.name}, but pg_restore cannot use it: {tail(r.stderr)}. Is it made with pg_dump -Fc?",
                       expected="a dump that restores", actual="an error")
        restored = docker("exec", SCRATCH, *COUNT).stdout.strip()
        if not restored or restored != live:
            raise Fail("Your job's backup restores, but not with the stops that the live database has.", expected=f"{live} stops",
                       actual=f"{restored} stops" if restored else "no table stops")
    finally:
        docker("rm", "-f", SCRATCH)
        if ours:
            dump.unlink(missing_ok=True)
    if not commands_of(f"{here}/restore.sh").strip():
        raise Fail("The backup is good. Now write restore.sh, the script that proves it.", expected="live and restored stops", actual="only comments")
    if not before:
        raise Fail("The job works. Now run it yourself, so that backups/ has a dump for restore.sh: docker compose --profile ops run --rm backup",
                   expected="a dump in backups/", actual="an empty folder")
    try:
        script = subprocess.run(["bash", "restore.sh"], cwd=here, capture_output=True, text=True, errors="replace", timeout=150)
    except subprocess.TimeoutExpired:
        raise Fail("The backup is good, but your restore.sh did not end within 150 seconds.", expected="two lines and the end", actual="still running")
    said = dict(re.findall(r"^\W*(live|restored)\W+(\d+)", script.stdout, re.M | re.I))
    if script.returncode != 0 or said.get("restored") != live or said.get("live") != live:
        raise Fail(f"The backup is good, but your restore.sh does not prove it. It said: {tail(script.stdout + script.stderr)}",
                   expected=f"live: {live} stops and restored: {live} stops", actual=f"exit code {script.returncode}, {said or 'no such lines'}")
    if docker("ps", "-aq", "--filter", "name=^restore-test$").stdout.strip():
        raise Fail("restore.sh proves the backup, but it leaves the container restore-test behind. Its last line should remove it.",
                   expected="no restore-test", actual="restore-test still there")
    return (f"A new dump of your job restored into a fresh Postgres with all {live} stops, the same as the live database, and your restore.sh "
            "shows it too: a backup you have restored is a backup; one you have not is a hope.")

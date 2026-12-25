"""Chapter 4: data that survives (a named volume) and a read-only container with a tmpfs."""
import re
import time

from common import Fail, ask, container_of, docker, inspect, last_words, need_container, need_port, reason, run_again, same_image, sees_folder

VOLUME_HINT = "Write the docker run command in run.sh (with --name busdb) and run `bash run.sh`."
RO_HINT = "Write the docker run command in run-ro.sh (with --name board-ro) and run `bash run-ro.sh`."


def _wait_postgres(seconds: int = 60) -> None:
    """Over TCP: on its first start the image runs a private Postgres that only answers on a socket."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if docker("exec", "busdb", "pg_isready", "-h", "127.0.0.1", "-q").returncode == 0:
            return
        need_container("busdb", VOLUME_HINT)  # it may have stopped meanwhile: then its log says why
        time.sleep(1)
    raise Fail(f"busdb runs, but Postgres did not take connections within {seconds} seconds. Its last log lines: "
               f"{last_words('busdb')}", expected="accepting connections", actual="no answer")


def _let_it_finish(c: dict | None) -> None:
    """Never remove a database that is still setting itself up: what it leaves in the volume is broken for ever."""
    deadline = time.time() + 60
    while c and c["State"]["Running"] and time.time() < deadline and docker("exec", "busdb", "pg_isready", "-h", "127.0.0.1", "-q").returncode != 0:
        time.sleep(0.5)
        c = inspect("busdb")


def _ask_db(sql: str) -> str:
    r = docker("exec", "busdb", "psql", "-U", "postgres", "-tAc", sql)
    return r.stdout.strip() if r.returncode == 0 else ""


def _stops() -> int:
    """How many rows the stops table has; -1 when there is no such table."""
    rows = _ask_db("SELECT count(*) FROM stops")
    return int(rows) if rows.isdigit() else -1


def _old_guide(c: dict) -> None:
    """Mounted at the folder of Postgres 17 and older: the image refuses to start (a moment after docker run came back)."""
    if any(m["Destination"].rstrip("/") == "/var/lib/postgresql/data" for m in c["Mounts"]):
        raise Fail("Postgres refuses to start: the volume is mounted at the folder of older versions, /var/lib/postgresql/data. "
                   "Postgres 19 keeps its data somewhere else; ask the image: docker image inspect -f '{{json .Config.Volumes}}' "
                   "postgres:19-alpine.", expected="the folder the image declares", actual="/var/lib/postgresql/data")


def _volume(c: dict) -> None:
    """The named volume busdb-data, at the folder where this image keeps its data."""
    _old_guide(c)
    mounts = [m for m in c["Mounts"] if m["Destination"].startswith("/var/lib/postgresql") or m.get("Name") == "busdb-data"]
    vol = next((m for m in mounts if m["Type"] == "volume" and m.get("Name") == "busdb-data"), None)
    if vol is None:
        named = [m for m in c["Mounts"] if m["Type"] == "volume" and not re.fullmatch(r"[0-9a-f]{64}", m.get("Name") or "")]
        folder = next((m for m in mounts if m["Type"] == "bind"), None)
        if named:
            raise Fail(f"busdb has a named volume, but it is called {named[0]['Name']}, not busdb-data.", expected="busdb-data", actual=named[0]["Name"])
        if folder:
            raise Fail("busdb keeps its data in a folder of this machine (a bind mount), not in a named volume. A name without "
                       "a slash in front of the colon makes it a volume.", expected="the named volume busdb-data",
                       actual=f"{folder['Source']} -> {folder['Destination']}")
        raise Fail("busdb has no named volume busdb-data. Its data went into an anonymous volume, which the next busdb will not "
                   "use: you met those orphans at the start of the chapter.", expected="the named volume busdb-data", actual="an anonymous volume")
    if vol["Destination"].rstrip("/") == "/var/lib/postgresql":
        return
    more = ("That is only this version's part of it, and for the rest every new busdb leaves an anonymous volume behind"
            if vol["Destination"].startswith("/var/lib/postgresql/19") else "The next busdb would not find the stops there")
    raise Fail(f"busdb-data is mounted, but not at the folder this image declares for its data. {more}. Ask the image: docker image inspect -f "
               "'{{json .Config.Volumes}}' postgres:19-alpine.", expected="the folder the image declares", actual=vol["Destination"])


def _password() -> None:
    """busboard opens the database, asked the way another container asks (from inside its own container Postgres lets everybody in)."""
    r = docker("exec", "-e", "PGPASSWORD=busboard", "busdb", "sh", "-c", 'psql -h "$(hostname -i | cut -d" " -f1)" -U postgres -tAc "SELECT 1"')
    if r.returncode == 0:
        return
    env = [x.split("=", 1)[1] for x in inspect("busdb")["Config"]["Env"] if x.startswith("POSTGRES_PASSWORD=")]
    if env and env[0] != "busboard":
        raise Fail("busdb does not have the password this course uses.", expected="POSTGRES_PASSWORD=busboard", actual="another password")
    if "password authentication failed" in r.stderr:
        raise Fail("run.sh gives the password busboard, but the database in the volume busdb-data still has the one of its first start: Postgres "
                   "reads POSTGRES_PASSWORD only when its folder is empty. Change it with docker exec busdb psql -U postgres -c "
                   "\"ALTER USER postgres PASSWORD 'busboard'\"", expected="the password busboard", actual="the password of an earlier try")
    if "no pg_hba.conf entry" in r.stderr:
        raise Fail("The database in the volume busdb-data is only half made: an earlier busdb was removed while it was still setting up its files. "
                   "Begin with an empty volume: docker rm -f busdb && docker volume rm busdb-data && bash run.sh. Then wait until Postgres accepts "
                   "connections, and load stops.sql again.", expected="a finished database", actual="one that lets nobody in from outside")
    raise Fail(f"Postgres does not let anybody in with the password busboard: {reason(r)}", expected="the password busboard", actual="refused")


EMPTY = ("Check ran your run.sh, and the new busdb began with an empty database, not with the one from before. Does run.sh remove the volume "
         "busdb-data? It should mount it, and leave it alone otherwise.")


def postgres_volume(here: str) -> str:
    old = inspect("busdb")
    _let_it_finish(old)
    had = _stops() if old and old["State"]["Running"] and any(m.get("Name") == "busdb-data" for m in old["Mounts"]) else -1
    try:
        c = container_of(here, "run.sh", "busdb", VOLUME_HINT, timeout=120, twice=False)
    except Fail:
        c = inspect("busdb")
        if c and not c["State"]["Running"]:
            _old_guide(c)
        raise
    if not same_image(c, "postgres:19-alpine"):
        raise Fail("busdb does not run the image of the task. Other versions keep their data in another folder.",
                   expected="postgres:19-alpine", actual=c["Config"]["Image"])
    _volume(c)
    _wait_postgres()
    _password()
    stops, same = _stops(), "SELECT system_identifier FROM pg_control_system()"  # a number that every new database gets once
    if stops < 3 <= had:
        raise Fail(EMPTY, expected=f"the {had} stops that were there", actual="a new, empty database")
    if stops < 3:
        raise Fail("busdb runs with its volume, but the 3 stops are not in it yet. Load them: "
                   "docker exec -i busdb psql -U postgres < stops.sql", expected="a table stops with 3 rows",
                   actual="no table stops" if stops < 0 else f"{stops} rows")
    # The real test: a new container from the learner's own script. The same database must be in it.
    database = _ask_db(same)
    run_again(here, "run.sh", "busdb", timeout=120)
    _wait_postgres()
    if _ask_db(same) != database or _stops() != stops:
        raise Fail(EMPTY, expected="the same database", actual="a new one")
    return (f"Check replaced busdb with your run.sh, and the {stops} stops were still there: the data lives in the volume "
            "busdb-data, not in any container.")


def _tmp_mount(name: str) -> str:
    """The line of /proc/mounts for /tmp inside the container ('' when nothing is mounted there)."""
    lines = docker("exec", name, "cat", "/proc/mounts").stdout.splitlines()
    return next((line for line in reversed(lines) if line.split()[1:2] == ["/tmp"]), "")


def read_only_proto(here: str) -> str:
    c = container_of(here, "run-ro.sh", "board-ro", RO_HINT)
    if not same_image(c, "python:3.15-slim"):
        raise Fail(f"board-ro runs from the image {c['Config']['Image']}. The task asks for python:3.15-slim.",
                   expected="python:3.15-slim", actual=c["Config"]["Image"])
    if not c["HostConfig"].get("ReadonlyRootfs"):
        late = any(str(a).startswith("--read-only") for a in c["Config"].get("Cmd") or [])
        raise Fail("board-ro can still write anywhere in its own file system. " + (
            "--read-only came after the image name, so Docker handed it to Python as a part of the program's command. Move it before "
            "python:3.15-slim." if late else "Start it with --read-only."), expected="a read-only file system", actual="writable")
    tmp = _tmp_mount("board-ro")
    if not tmp:
        raise Fail("board-ro is read-only, and nothing is mounted at /tmp, so it cannot write its cache.",
                   expected="a tmpfs at /tmp", actual="nothing at /tmp")
    if tmp.split()[2] != "tmpfs":
        raise Fail("board-ro can write to /tmp, but not in memory: a volume or a folder of this machine is mounted there, and "
                   "its files stay behind.", expected="a tmpfs at /tmp", actual=f"{tmp.split()[2]} at /tmp")
    size = re.search(r"\bsize=(\d+)k", tmp)
    if not size or not 15600 <= int(size.group(1)) <= 16400:
        what = "no limit" if not size else f"{int(size[1]) / 1024:.0f} MB" if int(size[1]) >= 1024 else f"{size[1]} KB"
        raise Fail("board-ro has its tmpfs at /tmp, but not with 16 MB. " + (
            "Without a size it may fill half of the machine's memory." if not size else
            "A number without a unit means bytes: write size=16m." if int(size[1]) < 1024 else "The size is a part of the option: size=16m."),
            expected="16 MB", actual=what)
    app = next((m for m in c["Mounts"] if m["Destination"].rstrip("/") == "/app"), None)
    if app is None:
        raise Fail("board-ro does not see your folder at /app.", expected="this chapter's folder at /app", actual="no mount at /app")
    if app.get("RW"):
        raise Fail("The container's own file system is read-only, but your folder at /app is not: a program inside could still "
                   "change board.py, on your disk too. The mount needs its own read-only mark.",
                   expected="/app read-only", actual="/app writable")
    if not sees_folder(c, here):
        raise Fail(f"board-ro sees another folder at /app, not this chapter's. Run run-ro.sh from {here}, so that $PWD is the right one.",
                   expected=f"{here} -> /app", actual=f"{app.get('Source') or app.get('Name')} -> /app")
    more = sorted({k for k in c["HostConfig"].get("Tmpfs") or {}} | {m["Destination"] for m in c["Mounts"] if m.get("RW")} - {"/app"})
    more = [x for x in more if x.rstrip("/") != "/tmp"]
    if more:
        raise Fail(f"board-ro can write in more places than /tmp: {', '.join(more)}. The task allows one place only; every other one is a place "
                   "where an intruder could leave something.", expected="/tmp and nothing else", actual=f"/tmp and {', '.join(more)}")
    need_port(c, 8084)
    data = ask(c, 8084, "/api/arrivals")
    if docker("exec", "board-ro", "test", "-f", "/tmp/busboard-cache.json").returncode != 0:
        raise Fail("The board answered, but its cache file is not in /tmp.", expected="/tmp/busboard-cache.json", actual="no such file")
    return (f"board-ro answers ({len(data.get('routes', []))} routes) with a read-only file system: nothing can change "
            "its program or libraries, and the only place it can write is 16 MB of memory, gone when it stops.")

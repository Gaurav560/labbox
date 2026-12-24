"""Chapter 4: data that survives (a named volume) and a read-only container with a tmpfs."""
import re
import time

from common import Fail, docker, get_json, inspect, last_words, need_container, run_again

VOLUME_HINT = "Write the docker run command in run.sh (with --name busdb) and run `bash run.sh`."
RO_HINT = "Write the docker run command in run-ro.sh (with --name board-ro) and run `bash run-ro.sh`."


def _wait_postgres(seconds: int = 60) -> None:
    """Over TCP: on its first start the image runs a private Postgres that only answers on a socket."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if docker("exec", "busdb", "pg_isready", "-h", "127.0.0.1", "-q").returncode == 0:
            return
        time.sleep(1)
    raise Fail(f"busdb runs, but Postgres did not take connections within {seconds} seconds. Its last log lines: "
               f"{last_words('busdb')}", expected="accepting connections", actual="no answer")


def _stops() -> int:
    """How many rows the stops table has; -1 when there is no such table."""
    r = docker("exec", "busdb", "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops")
    return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else -1


def postgres_volume(here: str) -> str:
    c = inspect("busdb")
    if c and not c["State"]["Running"] and any(m["Destination"].rstrip("/") == "/var/lib/postgresql/data" for m in c["Mounts"]):
        raise Fail("Postgres refused to start: the volume is mounted at the folder of older versions, /var/lib/postgresql/data. "
                   "Postgres 19 keeps its data somewhere else; ask the image: docker image inspect -f '{{json .Config.Volumes}}' "
                   "postgres:19-alpine.", expected="the folder the image declares", actual="/var/lib/postgresql/data")
    c = need_container("busdb", VOLUME_HINT)
    image = c["Config"]["Image"]
    if "postgres:19" not in image:
        raise Fail("busdb does not run this chapter's Postgres. Older versions keep their data in another folder.",
                   expected="postgres:19-alpine", actual=image)
    mounts = [m for m in c["Mounts"] if m["Destination"].startswith("/var/lib/postgresql") or m.get("Name") == "busdb-data"]
    vol = next((m for m in mounts if m["Type"] == "volume" and m.get("Name") == "busdb-data"), None)
    if vol is None:
        m = mounts[0] if mounts else None
        if m and m["Type"] == "volume" and not re.fullmatch(r"[0-9a-f]{64}", m.get("Name") or ""):
            raise Fail(f"busdb keeps its data in a named volume, but it is called {m['Name']}, not busdb-data.",
                       expected="busdb-data", actual=m["Name"])
        if m and m["Type"] == "bind":
            raise Fail("busdb keeps its data in a folder of this machine (a bind mount), not in a named volume. A name without "
                       "a slash in front of the colon makes it a volume.", expected="the named volume busdb-data",
                       actual=f"{m['Source']} -> {m['Destination']}")
        raise Fail("busdb has no named volume busdb-data. Its data went into an anonymous volume, which the next busdb will not "
                   "use: you met those orphans at the start of the chapter.", expected="the named volume busdb-data",
                   actual="an anonymous volume" if m else "no volume")
    if vol["Destination"].rstrip("/") != "/var/lib/postgresql":
        raise Fail("busdb-data is mounted, but not where Postgres 19 keeps its data. Ask the image: docker image inspect -f "
                   "'{{json .Config.Volumes}}' postgres:19-alpine.",
                   expected="the folder the image declares", actual=vol["Destination"])
    if "POSTGRES_PASSWORD=busboard" not in c["Config"]["Env"]:
        raise Fail("busdb does not have the password this course uses.", expected="POSTGRES_PASSWORD=busboard",
                   actual="another password")
    _wait_postgres()
    before = _stops()
    if before < 3:
        raise Fail("busdb runs with its volume, but the 3 stops are not in it yet. Load them: "
                   "docker exec -i busdb psql -U postgres < stops.sql", expected="a table stops with 3 rows",
                   actual="no table stops" if before < 0 else f"{before} rows")
    # The real test: a new container from the learner's own script. The data must still be there.
    run_again(here, "run.sh", "busdb")
    _wait_postgres()
    after = _stops()
    if after != before:
        raise Fail("Check ran your run.sh again, and the new busdb does not have the stops of the old one. Does run.sh mount "
                   "the volume busdb-data, and leave it alone otherwise?", expected=f"{before} stops",
                   actual="no table stops" if after < 0 else f"{after} stops")
    return (f"Check replaced busdb with your run.sh, and the {after} stops were still there: the data lives in the volume "
            "busdb-data, not in any container.")


def _tmp_mount(name: str) -> str:
    """The line of /proc/mounts for /tmp inside the container ('' when nothing is mounted there)."""
    lines = docker("exec", name, "cat", "/proc/mounts").stdout.splitlines()
    return next((line for line in reversed(lines) if line.split()[1:2] == ["/tmp"]), "")


def read_only_proto(here: str) -> str:
    c = need_container("board-ro", RO_HINT)
    if not c["HostConfig"].get("ReadonlyRootfs"):
        raise Fail("board-ro can still write anywhere in its own file system. Recreate it with --read-only.",
                   expected="a read-only file system", actual="writable")
    tmp = _tmp_mount("board-ro")
    if not tmp:
        raise Fail("board-ro is read-only, and nothing is mounted at /tmp, so it cannot write its cache.",
                   expected="a tmpfs at /tmp", actual="nothing at /tmp")
    if tmp.split()[2] != "tmpfs":
        raise Fail("board-ro can write to /tmp, but not in memory: a volume or a folder of this machine is mounted there, and "
                   "its files stay behind.", expected="a tmpfs at /tmp", actual=f"{tmp.split()[2]} at /tmp")
    size = re.search(r"\bsize=(\d+)k", tmp)
    if not size or not 15000 <= int(size.group(1)) <= 17000:
        raise Fail("board-ro has its tmpfs at /tmp, but not with 16 MB. Without a size it may fill half of the machine's memory.",
                   expected="16 MB", actual=f"{int(size.group(1)) / 1024:.0f} MB" if size else "no limit")
    app = next((m for m in c["Mounts"] if m["Destination"].rstrip("/") == "/app"), None)
    if app is None:
        raise Fail("board-ro does not see your folder at /app.", expected="this chapter's folder at /app", actual="no mount at /app")
    if app.get("RW"):
        raise Fail("The container's own file system is read-only, but your folder at /app is not: a program inside could still "
                   "change board.py, on your disk too. The mount needs its own read-only mark.",
                   expected="/app read-only", actual="/app writable")
    ports = docker("port", "board-ro", "8080/tcp").stdout.strip()
    if ":8084" not in ports:
        raise Fail("Port 8084 of this machine does not lead to board-ro's port 8080.", expected="0.0.0.0:8084",
                   actual=ports or "no published port")
    get_json("http://127.0.0.1:8084/api/arrivals", wait=15)
    run_again(here, "run-ro.sh", "board-ro")
    data = get_json("http://127.0.0.1:8084/api/arrivals", wait=15)
    if docker("exec", "board-ro", "test", "-f", "/tmp/busboard-cache.json").returncode != 0:
        raise Fail("The board answered, but its cache file is not in /tmp.", expected="/tmp/busboard-cache.json", actual="no such file")
    return (f"board-ro answers ({len(data.get('routes', []))} routes) with a read-only file system: nothing can change "
            "its program or libraries, and the only place it can write is 16 MB of memory, gone when it stops.")

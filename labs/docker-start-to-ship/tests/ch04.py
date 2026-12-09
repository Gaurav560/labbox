"""Chapter 4: data that survives (a named volume) and a read-only container with a tmpfs."""
import subprocess
import time

from common import Fail, docker, get_json, need_container

VOLUME_HINT = "Write the docker run command in run.sh (with --name busdb) and run `bash run.sh`."


def _wait_postgres(seconds: int = 60) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if docker("exec", "busdb", "pg_isready", "-U", "postgres", "-q").returncode == 0:
            time.sleep(1)
            return
        time.sleep(1)
    raise Fail("busdb did not become ready in a minute. Look at docker logs busdb.")


def postgres_volume(here: str) -> str:
    c = need_container("busdb", VOLUME_HINT)
    mounts = c["Mounts"]
    vol = next((m for m in mounts if m["Type"] == "volume" and m.get("Name") == "busdb-data"), None)
    if vol is None:
        raise Fail("busdb has no named volume busdb-data, so its data lives in the container's own layer and dies with "
                   "it. Recreate it with -v busdb-data:/var/lib/postgresql.",
                   expected="busdb-data -> /var/lib/postgresql", actual=", ".join(f"{m.get('Name') or m['Source']} -> {m['Destination']}" for m in mounts) or "no mounts")
    if vol["Destination"] != "/var/lib/postgresql":
        raise Fail("busdb-data is mounted, but not where Postgres 19 keeps its data. From Postgres 18 the image wants one "
                   "mount at /var/lib/postgresql (older guides say /var/lib/postgresql/data).",
                   expected="/var/lib/postgresql", actual=vol["Destination"])
    _wait_postgres()
    count = docker("exec", "busdb", "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip()
    if count != "3":
        raise Fail("busdb runs with its volume, but the stops table is not there with its 3 stops yet. Load it: "
                   "docker exec -i busdb psql -U postgres < stops.sql", expected="3 stops", actual=count or "no stops table")
    # The real test: throw the container away and make it again from run.sh. The data must still be there.
    r = subprocess.run(["bash", "run.sh"], cwd=here, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise Fail(f"Running your run.sh again failed: {(r.stderr or r.stdout).strip()[-300:]}")
    _wait_postgres()
    again = docker("exec", "busdb", "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip()
    if again != "3":
        raise Fail("After the check removed busdb and ran your run.sh again, the stops were gone. Does run.sh mount the "
                   "same named volume?", expected="3 stops", actual=again or "no stops table")
    return ("The check removed busdb and made it again with your run.sh, and the 3 stops were still there: the data "
            "lives in the volume busdb-data, not in any container.")


def read_only_proto(here: str) -> str:
    c = need_container("board-ro", "Write the docker run command in run-ro.sh (with --name board-ro) and run `bash run-ro.sh`.")
    hc = c["HostConfig"]
    if not hc.get("ReadonlyRootfs"):
        raise Fail("board-ro can still write anywhere in its own file system. Recreate it with --read-only.",
                   expected="ReadonlyRootfs true", actual="false")
    if "/tmp" not in (hc.get("Tmpfs") or {}):
        raise Fail("board-ro is read-only but has no tmpfs at /tmp, so it cannot write its cache. Add --tmpfs /tmp.",
                   expected="a tmpfs at /tmp", actual=", ".join(hc.get("Tmpfs") or {}) or "none")
    ports = docker("port", "board-ro", "8080/tcp").stdout.strip()
    if ":8084" not in ports:
        raise Fail("board-ro does not publish its port 8080 on 8084.", expected="0.0.0.0:8084", actual=ports or "none")
    data = get_json("http://127.0.0.1:8084/api/arrivals", wait=10)
    if docker("exec", "board-ro", "test", "-f", "/tmp/busboard-cache.json").returncode != 0:
        raise Fail("The board answered, but its cache file is not in /tmp.")
    return (f"board-ro answers ({len(data.get('routes', []))} routes) with a read-only file system: nothing can change "
            "its program or libraries, and the only place it can write is a small tmpfs in memory, gone when it stops.")

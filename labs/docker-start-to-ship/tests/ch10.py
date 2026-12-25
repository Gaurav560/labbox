"""Chapter 10: a user-defined network where names work; one door in: only the API is published, and only it is on front too."""
import re
import time

from common import Fail, commands_of, docker, get_json, inspect, need_container, run_again, script_error

HINT = "Build the API (docker build -t busboard-api:0.6 api), write run.sh and run `bash run.sh`."
NAMES = ("db", "cache", "api")
IMAGES = {"db": "postgres:19-alpine", "cache": "redis:8.12-alpine", "api": "busboard-api:0.6"}


def _let_it_finish() -> None:
    """Never remove a database that is still setting itself up: what it leaves in the volume is broken for ever."""
    deadline = time.time() + 60
    while (c := inspect("db")) and c["State"]["Running"] and time.time() < deadline:
        if docker("exec", "db", "pg_isready", "-h", "127.0.0.1", "-q").returncode == 0:
            return
        time.sleep(0.5)


RAN: set[bool] = set()  # how run.sh has worked already in this Check: True as on another machine, False over what was there


def _run(here: str, fresh: bool = False) -> None:
    """run.sh, by Check itself: what counts is what the script makes, not what an older version of it left or somebody typed. With
    fresh, as on another machine: the containers and the two networks are gone first, only the volume stays."""
    if "docker" not in commands_of(f"{here}/run.sh").replace("docker rm -f db cache api", ""):
        there = " The containers that run now were started by hand." if inspect("api") else ""
        raise Fail(f"run.sh only removes the old containers. Write the commands that make the network and start the three containers in it.{there}",
                   expected="run.sh starts db, cache and api", actual="no other command in run.sh")
    _let_it_finish()
    if fresh:
        docker("rm", "-f", *NAMES)
        docker("network", "rm", "busnet", "front")
    before = {name: (inspect(name) or {}).get("Id") for name in NAMES}
    api = None
    try:
        run_again(here, "run.sh", "api", timeout=120)
    except Fail as f:
        api = f  # when the api did not come up because of another container, that one is the cause to name
    after = {name: (inspect(name) or {}).get("Id") for name in NAMES}
    missing = [name for name in NAMES if after[name] is None]
    if docker("network", "inspect", "busnet").returncode != 0:
        raise Fail("After your run.sh there is no network busnet, so no container can be on it. " + (
                   "(Check had removed it first, as if this were another machine. If you made it by hand once, that is why it worked so far.) " if fresh else "")
                   + "Create it in run.sh, before the first docker run.", expected="run.sh makes the network busnet",
                   actual=", ".join(x for x in docker("network", "ls", "--format", "{{.Name}}").stdout.split() if x not in ("bridge", "host", "none")) or "no network")
    if missing and api is None:
        raise Fail(f"Check ran your run.sh, and there is no container named {' and none named '.join(missing)} after it. The API looks for the other two "
                   "by exactly these names.", expected="db, cache and api", actual=docker("ps", "-a", "--format", "{{.Names}}").stdout.strip().replace("\n", ", "))
    if api and "already exists" in api.message:
        net = re.search(r"network with name (\S+) already exists", api.message)
        raise Fail(f"Check ran your run.sh once more, and it stopped: the network {net[1] if net else 'busnet'} is there already. The script has to work "
                   "every time: remove the network first (docker network rm -f), or create it only when it is missing.",
                   expected="a script that works again", actual="network already exists")
    if api:
        raise api
    old = [name for name in NAMES if before[name] and after[name] == before[name]]
    if old:
        raise Fail(f"Check ran your run.sh, and it did not start a new {' and '.join(old)}. All three containers belong in the script: remove the "
                   "old one, then start it.", expected="run.sh starts db, cache and api", actual=f"the {' and '.join(old)} from before")
    RAN.add(fresh)


def _nets(name: str) -> list[str]:
    return list((need_container(name, HINT)["NetworkSettings"].get("Networks") or {}).keys())


def _deps() -> dict:
    """What /api/deps says, after waiting up to a minute for Postgres to come up."""
    deps: dict = {}
    until = time.time() + 60
    while time.time() < until:
        try:
            deps = get_json("http://127.0.0.1:8080/api/deps", wait=3)
        except Fail:
            deps = {}
        if deps.get("db") == "ok" and deps.get("cache") == "ok" or "password authentication failed" in str(deps.get("db")):
            break
        time.sleep(1)
    return deps


def _api_is_published() -> None:
    ports = [p for p in docker("port", "api", "8080/tcp").stdout.split() if p.endswith(":8080")]
    if not ports:
        raise Fail("api does not publish its port 8080, so nobody can reach the board.", expected="port 8080 of this machine",
                   actual=docker("port", "api").stdout.strip().replace("\n", ", ") or "none")
    if all(p.startswith(("127.", "[::1]")) for p in ports):
        raise Fail("api publishes its port on 127.0.0.1, this machine's own loopback: the board answers here, but nobody outside can reach "
                   "it. Publish it without an address in front.", expected="-p 8080:8080", actual=", ".join(ports))


def _keeps_its_data(db: dict) -> None:
    """The named volume busnet-db, at the folder where Postgres 19 keeps its data."""
    vols = [m for m in db["Mounts"] if m["Type"] == "volume"]
    mine = next((m for m in vols if m.get("Name") == "busnet-db"), None)
    if mine is None:
        other = next((m["Name"] for m in vols if not re.fullmatch(r"[0-9a-f]{64}", m.get("Name") or "")), None)
        raise Fail("db does not keep its data in the named volume busnet-db" + (f", but in one called {other}." if other else
                   ", so every new db starts empty: whatever you load is gone after the next run of the script."), expected="busnet-db at /var/lib/postgresql",
                   actual=f"{other}" if other else ", ".join(f"{m['Source']} -> {m['Destination']}" for m in db["Mounts"] if m["Type"] == "bind") or "an anonymous volume")
    if mine["Destination"].rstrip("/") != "/var/lib/postgresql":
        raise Fail("busnet-db is mounted, but not where Postgres 19 keeps its data (chapter 4).", expected="busnet-db at /var/lib/postgresql",
                   actual=f"busnet-db at {mine['Destination']}")


def _all_there() -> None:
    for name in NAMES:
        nets = _nets(name)
        if "busnet" not in nets:
            raise Fail(f"{name} runs, but not on busnet, so the others cannot find it by name.", expected="busnet",
                       actual=", ".join(nets) or "no network")
    for name, image in IMAGES.items():
        has = need_container(name, HINT)["Config"]["Image"]
        if has.removeprefix("docker.io/library/") != image:
            raise Fail(f"{name} does not run {image}.", expected=image, actual=has)
    _keeps_its_data(inspect("db"))
    _api_is_published()
    deps = _deps()
    if "password authentication failed" in str(deps.get("db")):
        right = "POSTGRES_PASSWORD=busboard" in inspect("db")["Config"]["Env"]
        raise Fail("The API finds db by its name, but the database refuses its password, busboard." + (
                   " run.sh gives the right one, but the volume busnet-db still has the password of its first start: Postgres reads POSTGRES_PASSWORD only "
                   "when its folder is empty. Begin with an empty volume: docker rm -f db && docker volume rm busnet-db && bash run.sh, then load stops.sql again."
                   if right else ""), expected="the password busboard", actual="another password")
    if deps.get("db") != "ok" or deps.get("cache") != "ok":
        raise Fail("The API cannot reach its database or its cache by name.", expected={"db": "ok", "cache": "ok"},
                   actual=deps or "no answer on port 8080")


def _stops() -> list:
    try:
        return get_json("http://127.0.0.1:8080/api/stops")
    except Fail:
        return []


GONE = ("Check ran your run.sh again, and after that the stops were gone: db starts with an empty database every time. "
        "Its data belongs in the named volume busnet-db, at the folder where Postgres 19 keeps it.")


def wire_by_name(here: str) -> str:
    first = inspect("api") is None  # nothing is there yet: begin as on another machine, then run it over what it made. Else the other way round
    rows = docker("exec", "db", "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip()
    had = int(rows) if rows.isdigit() else 0
    _run(here, fresh=first)
    _all_there()
    stops = len(_stops())
    if stops < 3 <= had:
        raise Fail(GONE, expected="the 3 stops are still there", actual=stops)
    if stops < 3:
        raise Fail("The API reaches db, but the stops are not loaded yet: docker exec -i db psql -U postgres < stops.sql",
                   expected="3 stops", actual=stops)
    _run(here, fresh=not first)
    _all_there()
    if len(_stops()) < 3:
        raise Fail(GONE, expected="the 3 stops are still there", actual=len(_stops()))
    return ("api reaches db and cache by their names through Docker's DNS on busnet, and serves the stops from Postgres: "
            "no addresses anywhere in the configuration. The script works again and again, and the stops survive it.")


def publish_only_api(here: str) -> str:
    for fresh in (True, False):  # the first task may have done both
        if fresh not in RAN:
            _run(here, fresh=fresh)
    for name in ("db", "cache"):
        need_container(name, HINT)
        ports = docker("port", name).stdout.strip()
        if ports:
            raise Fail(f"{name} still publishes a port, so whoever can reach that port can try to talk to it "
                       "directly. Remove its -p: the API reaches it over busnet without one.",
                       expected="no published ports", actual=ports.replace("\n", ", "))
    _api_is_published()
    if docker("network", "inspect", "front").returncode != 0:
        raise Fail("After your run.sh there is no network front. (Check removes both networks first, as if this were another machine.) It is for "
                   "whoever may talk to the API. Make it in run.sh, the way you made busnet, and put api on it too.",
                   expected="a network front, made by run.sh", actual="none")
    for name in ("db", "cache"):
        nets = _nets(name)
        if nets != ["busnet"]:
            raise Fail(f"{name} is on {' and '.join(sorted(nets)) or 'no network'}. It belongs on busnet and on no other network: whoever "
                       "shares a network with it can try to talk to it.", expected="busnet", actual=", ".join(sorted(nets)) or "none")
    nets = _nets("api")
    if not {"busnet", "front"} <= set(nets):
        raise Fail("After your run.sh, api is not on both networks. The visitors on front must find it, and it must find db and cache on "
                   "busnet. The lesson's counter shows how a container gets a second network." + script_error(*NAMES), expected="busnet and front",
                   actual=" and ".join(sorted(nets)))
    _deps()
    probe = docker("run", "--rm", "--network", "front", "busybox:1.38", "nc", "-zv", "-w", "3", "api", "8080")
    if probe.returncode != 0:
        raise Fail("A container on front cannot open port 8080 of api.", expected="api:8080 open", actual=(probe.stderr or probe.stdout).strip()[-200:])
    return ("One door in. From outside only the API can be reached, and so it is from front, where the web front will stand: a "
            "neighbour there finds api, and not even the name of the database.")

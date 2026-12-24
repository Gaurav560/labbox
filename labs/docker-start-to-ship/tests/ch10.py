"""Chapter 10: a user-defined network; containers find each other by name; only the API is published."""
import time

from common import Fail, docker, get_json, inspect, need_awake, need_container, run_again

HINT = "Build the API (docker build -t busboard-api:0.6 api), write run.sh and run `bash run.sh`."
NAMES = ("db", "cache", "api")
IMAGES = {"db": "postgres:19-alpine", "cache": "redis:8.12-alpine", "api": "busboard-api:0.6"}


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
        if deps.get("db") == "ok" and deps.get("cache") == "ok":
            break
        time.sleep(1)
    return deps


def _api_is_published() -> None:
    ports = docker("port", "api", "8080/tcp").stdout.strip()
    if ":8080" not in ports:
        raise Fail("api does not publish its port 8080, so nobody can reach the board.", expected="port 8080 of this machine",
                   actual=ports or "none")


def _all_there() -> None:
    need_awake(*NAMES)
    for name in NAMES:
        nets = _nets(name)
        if "busnet" not in nets:
            raise Fail(f"{name} runs, but not on busnet, so the others cannot find it by name.", expected="busnet",
                       actual=", ".join(nets) or "no network")
    for name, image in IMAGES.items():
        has = need_container(name, HINT)["Config"]["Image"]
        if has.removeprefix("docker.io/library/") != image:
            raise Fail(f"{name} does not run {image}.", expected=image, actual=has)
    _api_is_published()
    deps = _deps()
    if deps.get("db") != "ok" or deps.get("cache") != "ok":
        raise Fail("The API cannot reach its database or its cache by name.", expected={"db": "ok", "cache": "ok"},
                   actual=deps or "no answer on port 8080")


def _stops() -> list:
    try:
        return get_json("http://127.0.0.1:8080/api/stops")
    except Fail:
        return []


def wire_by_name(here: str) -> str:
    if docker("network", "inspect", "busnet").returncode != 0:
        raise Fail("There is no network busnet yet. " + HINT, expected="a network busnet", actual="none")
    _all_there()
    if len(_stops()) < 3:
        raise Fail("The API reaches db, but the stops are not loaded yet: docker exec -i db psql -U postgres < stops.sql",
                   expected="3 stops", actual=len(_stops()))
    before = {name: inspect(name)["Id"] for name in NAMES}
    run_again(here, "run.sh", "api", timeout=120)
    old = [name for name in NAMES if (inspect(name) or {}).get("Id") == before[name]]
    if old:
        raise Fail(f"Check ran your run.sh again, and it did not start a new {' and '.join(old)}. All three containers belong in "
                   "the script.", expected="run.sh starts db, cache and api", actual=f"the {' and '.join(old)} from before")
    _all_there()
    if len(_stops()) < 3:
        raise Fail("Check ran your run.sh again, and after that the stops were gone: db starts with an empty database every time. "
                   "Its data belongs in the named volume busnet-db, at the folder where Postgres 19 keeps it.",
                   expected="the 3 stops are still there", actual=len(_stops()))
    return ("api reaches db and cache by their names through Docker's DNS on busnet, and serves the stops from Postgres: "
            "no addresses anywhere in the configuration. The script works again and again, and the stops survive it.")


def publish_only_api(here: str) -> str:
    need_awake(*NAMES)
    for name in ("db", "cache"):
        need_container(name, HINT)
        ports = docker("port", name).stdout.strip()
        if ports:
            raise Fail(f"{name} still publishes a port, so anyone who can reach this machine can try to talk to it "
                       "directly. Remove its -p: the API reaches it over busnet without one.",
                       expected="no published ports", actual=ports.replace("\n", ", "))
    _api_is_published()
    return ("Only the API is published. The database and the cache can be reached only from busnet: one door in, "
            "and it is the one you meant to open.")

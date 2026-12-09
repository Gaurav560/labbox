"""Chapter 10: a user-defined network; containers find each other by name; only the API is published."""
from common import Fail, docker, get_json, need_container

HINT = "Build the API (docker build -t busboard-api:0.6 api), write run.sh and run `bash run.sh`."


def wire_by_name(here: str) -> str:
    if docker("network", "inspect", "busnet").returncode != 0:
        raise Fail("There is no network busnet yet: docker network create busnet.", expected="a network busnet", actual="none")
    for name in ("db", "cache", "api"):
        c = need_container(name, HINT)
        nets = list((c["NetworkSettings"].get("Networks") or {}).keys())
        if "busnet" not in nets:
            raise Fail(f"{name} runs, but not on busnet, so the others cannot find it by name. Run it with --network busnet.",
                       expected="busnet", actual=", ".join(nets) or "no network")
    image = need_container("api", HINT)["Config"]["Image"]
    if image != "busboard-api:0.6":
        raise Fail("api does not run busboard-api:0.6.", expected="busboard-api:0.6", actual=image)
    deps = {}
    for _ in range(30):
        try:
            deps = get_json("http://127.0.0.1:8080/api/deps", wait=5)
        except Fail:
            deps = {}
        if deps.get("db") == "ok" and deps.get("cache") == "ok":
            break
        import time
        time.sleep(1)
    if deps.get("db") != "ok" or deps.get("cache") != "ok":
        raise Fail("The API cannot reach its database or its cache by name.", expected={"db": "ok", "cache": "ok"}, actual=deps or "no answer on 8080")
    stops = get_json("http://127.0.0.1:8080/api/stops")
    if len(stops) < 3:
        raise Fail("The API reaches db, but the stops are not loaded: docker exec -i db psql -U postgres < stops.sql",
                   expected="3 stops", actual=len(stops))
    return ("api reaches db and cache by their names through Docker's DNS on busnet, and serves the stops from Postgres: "
            "no addresses anywhere in the configuration.")


def publish_only_api(here: str) -> str:
    for name in ("db", "cache"):
        need_container(name, HINT)
        ports = docker("port", name).stdout.strip()
        if ports:
            raise Fail(f"{name} still publishes a port, so anyone who can reach this machine can try to talk to it "
                       "directly. Remove its -p: the API reaches it over busnet without one.",
                       expected="no published ports", actual=ports.replace("\n", ", "))
    api_ports = docker("port", "api", "8080/tcp").stdout.strip()
    if ":8080" not in api_ports:
        raise Fail("api does not publish its port 8080, so nobody can reach the board.", expected="-p 8080:8080",
                   actual=api_ports or "none")
    return ("Only the API is published. The database and the cache can be reached only from busnet: one door in, "
            "and it is the one you meant to open.")

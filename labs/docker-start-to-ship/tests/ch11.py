"""Chapter 11: the whole Busboard in one Compose file."""
import json
import re
import subprocess
import time

from common import Fail, compose_config, docker, get_json, inspect, need_applied, need_container, need_project, tail

UP = "docker compose up -d --build"
IMAGES = {"db": "postgres:19-alpine", "cache": "redis:8.12-alpine", "api": "busboard-api:0.7", "feed": "busboard-feed:2.0",
          "web": "nginxinc/nginx-unprivileged:1.30-alpine"}
AFTER = {"api": ("db", "cache"), "feed": ("cache",), "web": ("api",)}
FILES = {"/etc/nginx/conf.d/default.conf": "web/nginx.conf", "/usr/share/nginx/html": "web/html"}


def _described(here: str) -> None:
    """compose.yaml says what the task asks for: five services, their images, the init, the order, web's files and port."""
    services = compose_config(here).get("services") or {}
    missing = [s for s in IMAGES if s not in services]
    if missing:
        raise Fail(f"compose.yaml does not describe {', '.join(missing)} yet.", expected=", ".join(IMAGES), actual=", ".join(services))
    for name, image in IMAGES.items():
        has = services[name].get("image") or "no image name"
        if has.removeprefix("docker.io/").removeprefix("library/") != image:
            raise Fail(f"The image of {name} is not {image}.", expected=image, actual=has)
    for name in ("api", "feed"):
        context = (services[name].get("build") or {}).get("context")
        if context != f"{here}/{name}":
            raise Fail(f"{name} is not built from the folder {name}/ next to compose.yaml.", expected=f"built from ./{name}",
                       actual=context or "no build")
    if not services["feed"].get("init"):
        raise Fail("feed runs without Docker's init, so the helpers it starts stay behind as zombies (chapter 7).",
                   expected="Docker's init in front of feed", actual="no init")
    for name, needed in AFTER.items():
        has = services[name].get("depends_on") or {}
        for other in needed:
            if other not in has:
                raise Fail(f"{name} does not say that it starts after {other}.", expected=f"{name} depends on {', '.join(needed)}",
                           actual=", ".join(has) or "it depends on nothing")
    mounts = {v.get("target", "").rstrip("/"): v for v in services["web"].get("volumes") or []}
    for target, source in FILES.items():
        v = mounts.get(target)
        if v is None or v.get("source") != f"{here}/{source}":
            raise Fail(f"web does not get {source} from your folder at {target}.", expected=f"{source} at {target}",
                       actual=f"{v.get('source')} there" if v else "nothing mounted there")
        if not v.get("read_only"):
            raise Fail(f"web can write to {source}: the task asks for a read-only mount.", expected="read-only", actual="writable")
    if not any(str(p.get("published")) == "8080" and p.get("target") == 8080 for p in services["web"].get("ports") or []):
        raise Fail("web does not publish its port 8080 as port 8080 of this machine.", expected="8080:8080",
                   actual=", ".join(f"{p.get('published')}:{p.get('target')}" for p in services["web"].get("ports") or []) or "no port")


def _name(service: str) -> str:
    """The name of the service's container: Compose's own, or the one that container_name gives it."""
    r = docker("ps", "-a", "--filter", "label=com.docker.compose.project=busboard", "--filter", f"label=com.docker.compose.service={service}",
               "--filter", "label=com.docker.compose.oneoff=False", "--format", "{{.Names}}")
    return next(iter(r.stdout.split()), f"busboard-{service}-1")


def compose_up(here: str) -> str:
    _described(here)
    need_project(here, UP)
    r = docker("compose", "-p", "busboard", "ps", "--all", "--format", "json")
    ps = {row["Service"]: row for row in map(json.loads, r.stdout.splitlines())}
    down = [s for s in IMAGES if ps.get(s, {}).get("State") != "running"]
    if down:
        need_container(_name(down[0]), f"Start the project: {UP}")
        logs = docker("compose", "-p", "busboard", "logs", "--no-log-prefix", "--tail", "4", down[0])
        who = f"{', '.join(down[:-1])} and {down[-1]} are" if down[1:] else f"{down[0]} is"
        raise Fail(f"{who} not running. The last lines of {down[0]}'s log: {tail(logs.stdout + logs.stderr)}",
                   expected="all five running", actual=f"{down[0]} is {ps.get(down[0], {}).get('State', 'not there')}")
    need_applied(here, ("api", "feed", "web"), UP)
    data = {}
    for _ in range(20):
        try:
            data = get_json("http://127.0.0.1:8080/api/arrivals", wait=5)
        except Fail:
            data = {}
        if data.get("source") == "live" and data.get("age_s", 99) <= 10:
            break
        time.sleep(1)
    if data.get("source") != "live":
        raise Fail("Through web on port 8080, the board does not show live arrivals. Is web passing /api to api, and is "
                   "feed writing to the cache?", expected="source live", actual=data.get("source") or "no answer")
    if data.get("age_s", 99) > 10:
        raise Fail("The arrivals are live but old: is feed still running?", expected="under 10 s", actual=f"{data.get('age_s')} s")
    return ("Five services from one file: web serves the board and passes /api to api, the feed worker publishes live "
            f"arrivals to the cache every 2 seconds ({data['age_s']} s old just now), and Postgres waits for chapter 13.")


def compose_tidy(here: str) -> str:
    cfg = compose_config(here)
    db = (cfg.get("services") or {}).get("db") or {}
    r = subprocess.run(["docker", "compose", "config", "-q"], cwd=here, capture_output=True, text=True, timeout=60)
    if "obsolete" in r.stderr:
        said = re.search(r"the attribute .* is obsolete", r.stderr)
        raise Fail("Compose still warns that one line of the file is obsolete. Its warning names the line: delete it.",
                   expected="no warnings", actual=said.group(0) if said else "a warning")
    if db.get("ports"):
        raise Fail("db still publishes a port. The API reaches it on the project's own network; nothing outside needs it.",
                   expected="no ports on db", actual=", ".join(str(p.get("published") or f"{p.get('target')} on any free port") for p in db["ports"]))
    vols = [v for v in db.get("volumes") or [] if v.get("type") == "volume" and v.get("source") == "db-data"]
    if not vols or vols[0].get("target", "").rstrip("/") != "/var/lib/postgresql":
        raise Fail("db does not keep its data in the named volume db-data, at the folder where Postgres 19 keeps it.",
                   expected="db-data at /var/lib/postgresql",
                   actual=", ".join(f"{v.get('source') or 'a volume without a name'} at {v.get('target')}" for v in db.get("volumes") or []) or "no volume")
    need_project(here, UP)
    c = inspect(_name("db"))
    volume = ((cfg.get("volumes") or {}).get("db-data") or {}).get("name") or "busboard_db-data"  # name: in the file changes it
    if c is None or c["HostConfig"].get("PortBindings") or volume not in [m.get("Name") for m in c.get("Mounts") or []]:
        raise Fail("compose.yaml is tidy, but the database that runs now was made from the file as it was before. Apply the change: "
                   f"cd {here} && docker compose up -d", expected="db with the volume and without a port", actual="the old container" if c else "no db")
    return ("compose.yaml is tidy: no obsolete version line, no database port, and the data in a named volume that "
            "survives docker compose down (but not down -v).")

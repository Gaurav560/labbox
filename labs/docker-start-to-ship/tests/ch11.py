"""Chapter 11: the whole Busboard in one Compose file."""
import json
import subprocess
import time
from pathlib import Path

from common import Fail, docker, get_json

SERVICES = {"db", "cache", "api", "feed", "web"}


def _ps() -> dict:
    r = docker("compose", "-p", "busboard", "ps", "--all", "--format", "json")
    rows = []
    text = r.stdout.strip()
    if text.startswith("["):
        rows = json.loads(text)
    elif text:
        rows = [json.loads(l) for l in text.splitlines() if l.strip()]
    return {row["Service"]: row for row in rows}


def compose_up(here: str) -> str:
    ps = _ps()
    if not ps:
        raise Fail("No Compose project named busboard is running. In 11-compose: docker compose up -d --build "
                   "(compose.yaml says name: busboard).", expected="5 services", actual="none")
    missing = sorted(SERVICES - set(ps))
    if missing:
        raise Fail(f"compose.yaml does not have {', '.join(missing)} yet, or it was not started.",
                   expected=", ".join(sorted(SERVICES)), actual=", ".join(sorted(ps)))
    down = sorted(s for s in SERVICES if ps[s].get("State") != "running")
    if down:
        logs = docker("compose", "-p", "busboard", "logs", "--tail", "4", down[0])
        raise Fail(f"{', '.join(down)} is not running. The last lines of {down[0]}'s log: "
                   f"{(logs.stdout + logs.stderr).strip()[-300:] or '(none)'}", expected="all running", actual=", ".join(down))
    data = {}
    for _ in range(15):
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
    r = subprocess.run(["docker", "compose", "-f", str(Path(here) / "compose.yaml"), "config", "--format", "json"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Fail(f"compose.yaml is not valid: {r.stderr.strip()[-300:]}")
    if "obsolete" in r.stderr:
        raise Fail("Compose still warns that the version attribute is obsolete: delete the version line.",
                   expected="no warnings", actual=r.stderr.strip().splitlines()[0][:160])
    cfg = json.loads(r.stdout)
    db = cfg["services"].get("db", {})
    if db.get("ports"):
        raise Fail("db still publishes a port. The API reaches it on the project's own network; nothing outside needs it.",
                   expected="no ports on db", actual=", ".join(str(p.get("published")) for p in db["ports"]))
    vols = [v for v in db.get("volumes", []) if v.get("type") == "volume" and v.get("source") == "db-data"]
    if not vols or vols[0].get("target") != "/var/lib/postgresql":
        raise Fail("db does not keep its data in the named volume db-data at /var/lib/postgresql (and the volume must be "
                   "declared under the top-level volumes: key).", expected="db-data:/var/lib/postgresql",
                   actual=", ".join(f"{v.get('source')}:{v.get('target')}" for v in db.get("volumes", [])) or "no volume")
    return ("compose.yaml is tidy: no obsolete version line, no database port, and the data in a named volume that "
            "survives docker compose down (but not down -v).")

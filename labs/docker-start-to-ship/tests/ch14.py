"""Chapter 14: the development loop. Compose Watch, an override file, an included tools file behind a profile."""
import json
import os
import subprocess
import time
from pathlib import Path

from common import Fail, docker


def _compose(here: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], cwd=here, capture_output=True, text=True, timeout=120)


def watch_rules(here: str) -> str:
    if not (Path(here) / "compose.override.yaml").exists():
        raise Fail("There is no compose.override.yaml in 14-dev-loop.")
    r = _compose(here, "config", "--format", "json")
    if r.returncode != 0:
        raise Fail(f"The Compose files are not valid: {r.stderr.strip()[-300:]}")
    watch = (json.loads(r.stdout)["services"]["api"].get("develop") or {}).get("watch") or []
    sync = [w for w in watch if w.get("action") == "sync" and w.get("path", "").rstrip("/").endswith("/api/app")
            and w.get("target", "").rstrip("/") == "/app/app"]
    rebuild = [w for w in watch if w.get("action") == "rebuild" and w.get("path", "").endswith("/api/requirements.txt")]
    if not sync or not rebuild:
        raise Fail("api's develop.watch needs two rules: sync ./api/app to /app/app, and rebuild on ./api/requirements.txt.",
                   expected="sync + rebuild", actual=", ".join(f"{w.get('action')} {w.get('path')}" for w in watch) or "no rules")
    if docker("inspect", "-f", "{{.State.Running}}", "busboard-api-1").stdout.strip() != "true":
        raise Fail("busboard-api-1 is not running, so the checks cannot try the watch: docker compose up -d --build --wait")
    probe = Path(here) / "api" / "app" / "_labbox_probe.py"
    watcher = subprocess.Popen(["docker", "compose", "watch", "--no-up"], cwd=here, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        time.sleep(4)
        probe.write_text("# written by the checks to see whether Compose Watch syncs it\n")
        arrived = False
        for _ in range(30):
            if docker("exec", "busboard-api-1", "test", "-f", "/app/app/_labbox_probe.py").returncode == 0:
                arrived = True
                break
            time.sleep(0.5)
    finally:
        os.killpg(watcher.pid, 15)
        probe.unlink(missing_ok=True)
        docker("exec", "busboard-api-1", "rm", "-f", "/app/app/_labbox_probe.py")
    if not arrived:
        raise Fail("The checks ran docker compose watch and wrote a file into api/app, but it never reached the running "
                   "container. Is the sync rule's target /app/app?", expected="the file in /app/app within 15 s", actual="not synced")
    return ("Compose Watch copied a new file into the running API within seconds: with uvicorn's --reload from the "
            "override file, an edit is live with no rebuild, and a change to requirements.txt rebuilds the image.")


def profiles_include(here: str) -> str:
    text = (Path(here) / "compose.yaml").read_text()
    if "include:" not in text or "tools.yaml" not in text:
        raise Fail("compose.yaml does not include tools.yaml yet.", expected="include:\\n  - tools.yaml")
    tools = Path(here) / "tools.yaml"
    if not tools.exists() or "adminer" not in tools.read_text():
        raise Fail("tools.yaml is missing, or has no adminer service.")
    plain = _compose(here, "config", "--services").stdout.split()
    tooled = _compose(here, "--profile", "tools", "config", "--services").stdout.split()
    if "adminer" in plain:
        raise Fail("adminer starts with everything else: give it profiles: [tools] so it starts only when asked.",
                   expected="no adminer without --profile tools", actual=" ".join(plain))
    if "adminer" not in tooled:
        raise Fail("With --profile tools, adminer is still not there.", expected="adminer listed", actual=" ".join(tooled))
    return ("The tools live in their own file, included by compose.yaml, and adminer starts only with --profile tools: "
            "Busboard itself stays exactly the five services that run in production.")

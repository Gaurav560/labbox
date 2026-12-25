"""Chapter 14: the development loop. Compose Watch, an override file, an included tools file behind a profile."""
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from common import Fail, commands_of, compose_config, docker, need_container, need_project


def _compose(here: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], cwd=here, capture_output=True, text=True, timeout=120)


def _packages_only(here: str, w: dict) -> bool:
    """A rule that sees api/requirements.txt and not the code: the file itself, or the folder api with include: or ignore: ."""
    path, folder = w.get("path", "").rstrip("/"), f"{here}/api"
    named, left_out = ([str(x).removeprefix("./") for x in w.get(key) or []] for key in ("include", "ignore"))
    return path == f"{folder}/requirements.txt" or path == folder and ("requirements.txt" in named or any(re.fullmatch(r"app(?:/\**)?", x) for x in left_out))


def watch_rules(here: str) -> str:
    if not (Path(here) / "compose.override.yaml").exists():
        raise Fail("There is no compose.override.yaml in 14-dev-loop.", expected="compose.override.yaml", actual="no such file")
    watch = (compose_config(here)["services"]["api"].get("develop") or {}).get("watch") or []
    code = f"{here}/api/app"
    sync = [w for w in watch if w.get("action") == "sync" and f"{code}/".startswith(w.get("path", "").rstrip("/") + "/")
            and os.path.normpath(w.get("target", "") + "/" + os.path.relpath(code, w.get("path", "/"))) == "/app/app"]
    rebuild = [w for w in watch if w.get("action") == "rebuild" and _packages_only(here, w)]
    slow = [w for w in watch if w.get("action") == "sync+restart" and w.get("path", "").rstrip("/") == code and w.get("target", "").rstrip("/") == "/app/app"]
    if slow and rebuild and not sync:
        raise Fail("The files arrive in the right place, but with sync+restart the whole container starts again after every edit. That is for "
                   "settings which a program reads only at its start. uvicorn loads changed code by itself: copying is enough.",
                   expected="the action that only copies", actual="sync+restart")
    swapped = [w for w in watch if w.get("action") == "rebuild" and w.get("path", "").rstrip("/") == code] and [
        w for w in watch if w.get("action", "").startswith("sync") and w.get("path", "").endswith("/requirements.txt")]
    if swapped:
        raise Fail("The two actions are the wrong way round: a change in the code would build the image, and a new requirements.txt would only be copied, "
                   "so its packages were never installed.", expected="code: copied; requirements.txt: rebuild", actual="code: rebuild; requirements.txt: sync")
    wide = [w for w in watch if w.get("action") == "rebuild" and w not in rebuild and f"{code}/".startswith(w.get("path", "?").rstrip("/") + "/")]
    if wide:
        raise Fail(f"The rule that rebuilds watches the whole folder {wide[0]['path']}, and the code lies in it: every edit of the code would build the image "
                   "again. Only api/requirements.txt needs that.", expected=f"rebuild {here}/api/requirements.txt", actual=f"rebuild {wide[0]['path']}")
    if not sync or not rebuild:
        lacks = " and ".join(x for x, there in (("a sync of api/app to the folder where the image keeps the code", sync),
                                                 ("a rebuild when api/requirements.txt changes", rebuild)) if not there)
        raise Fail(f"api's watch rules lack {lacks}.", expected="one rule that syncs, one that rebuilds",
                   actual="; ".join(f"{w.get('action')} {w.get('path')} {w.get('target', '')}".strip() for w in watch) or "no rules")
    need_project(here)
    need_container("busboard-api-1", "docker compose up -d --build --wait")
    probe = Path(here) / "api" / "app" / "_labbox_probe.py"
    log = tempfile.NamedTemporaryFile("w+", suffix=".log")
    watcher = subprocess.Popen(["docker", "compose", "watch", "--no-up"], cwd=here, stdout=log, stderr=log, start_new_session=True)
    try:
        for _ in range(180):  # the watch must be on before the file is written: what was there before is not synced
            if "Watch enabled" in Path(log.name).read_text() or watcher.poll() is not None:
                break
            time.sleep(0.5)
        said = Path(log.name).read_text()
        time.sleep(1)
        probe.write_text("# written by the checks to see whether Compose Watch syncs it\n")
        arrived = False
        for _ in range(120):
            if docker("exec", "busboard-api-1", "test", "-f", "/app/app/_labbox_probe.py").returncode == 0:
                arrived = True
                break
            time.sleep(0.5)
    finally:
        if watcher.poll() is None:
            os.killpg(watcher.pid, 15)
        probe.unlink(missing_ok=True)
        docker("exec", "busboard-api-1", "rm", "-f", "/app/app/_labbox_probe.py")
    if not arrived:
        raise Fail("The checks ran docker compose watch and wrote a file into api/app, but it never reached the running "
                   f"container. The watch said: {said.strip()[-300:] or '(nothing)'}", expected="the file in /app/app",
                   actual="not there after a minute")
    return ("Compose Watch copied a new file into the running API within seconds: with uvicorn's --reload from the "
            "override file, an edit is live with no rebuild, and a change to requirements.txt rebuilds the image.")


def profiles_include(here: str) -> str:
    text = (Path(here) / "compose.yaml").read_text()
    if "include:" not in text or "tools.yaml" not in text:
        named = re.search(r"include:\s*(?:-\s*)?(?:path:\s*)?([\w./-]+)", commands_of(f"{here}/compose.yaml"))
        raise Fail("compose.yaml does not include tools.yaml yet.", expected="tools.yaml in an include: list", actual=f"include: {named[1]}" if named else "not there")
    tools = Path(here) / "tools.yaml"
    alone = _compose(here, "-f", "tools.yaml", "--profile", "*", "config", "--services")  # it may fail: a depends_on: db is fine once both files are together
    if not tools.exists() or "adminer" not in tools.read_text() or alone.returncode == 0 and "adminer" not in alone.stdout.split():
        raise Fail("tools.yaml is missing, or has no adminer service.", expected="tools.yaml with a service adminer",
                   actual="no adminer in it" if tools.exists() else "no such file")
    compose_config(here)  # says what is wrong when the files do not fit together
    plain = _compose(here, "config", "--services").stdout.split()
    tooled = _compose(here, "--profile", "tools", "config", "--services").stdout.split()
    if "adminer" in plain:
        raise Fail("adminer starts with everything else: give it profiles: [tools] so it starts only when asked.",
                   expected="no adminer without --profile tools", actual=" ".join(plain))
    if "adminer" not in tooled:
        others = _compose(here, "config", "--profiles").stdout.split()
        raise Fail("With --profile tools, adminer is still not there." + (f" The profile that your files name is called {' and '.join(others)}." if others else ""),
                   expected="adminer listed", actual=" ".join(tooled))
    merged = json.loads(_compose(here, "--profile", "tools", "config", "--format", "json").stdout)["services"]["adminer"]
    ports = {(str(p.get("published")), p.get("target")) for p in merged.get("ports") or []}
    server = (merged.get("environment") or {}).get("ADMINER_DEFAULT_SERVER")
    image = (merged.get("image") or "").removeprefix("docker.io/").removeprefix("library/")
    if image != "adminer:6.3.2" or server != "db" or ("8090", 8080) not in ports:
        raise Fail("adminer is there, but not as asked: the image adminer:6.3.2, the default server db, and its port 8080 published "
                   "as 8090.", expected="adminer:6.3.2, db, 8090 to 8080",
                   actual=f"{merged.get('image')}, {server or 'no default server'}, " + (", ".join(f"{a} to {b}" for a, b in ports) or "no port"))
    return ("The tools live in their own file, included by compose.yaml, and adminer starts only with --profile tools: "
            "Busboard itself stays exactly as it runs in production.")

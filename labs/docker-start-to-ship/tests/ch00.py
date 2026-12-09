"""Chapter 0: the prototype board in a container."""
import json
from pathlib import Path

from common import Fail, docker, get_json, need_container

RUN_HINT = "Write the docker run command in run.sh (with --name board-proto) and run `bash run.sh`."


def _routes(c: dict) -> list:
    ports = docker("port", "board-proto", "8080/tcp").stdout.strip()
    if not ports:
        raise Fail("board-proto is running, but port 8080 is not published, so nothing outside the container can reach "
                   "the board. Recreate it with -p 8080:8080.", expected="0.0.0.0:8080", actual="no published port")
    data = get_json("http://127.0.0.1:8080/api/arrivals", wait=10)
    return data.get("routes", [])


def run_board_proto(here: str) -> str:
    c = need_container("board-proto", RUN_HINT)
    routes = _routes(c)
    if len(routes) < 6:
        raise Fail("The board answered, but with fewer routes than routes.json has.", expected="6 routes", actual=len(routes))
    return (f"board-proto runs and answers on port 8080 with {len(routes)} routes. Open the Preview tab: that board is "
            "a Python program in a container, and nothing was installed on this machine to run it.")


def restart_and_edit(here: str) -> str:
    c = need_container("board-proto", RUN_HINT)
    policy = c["HostConfig"]["RestartPolicy"]["Name"] or "no"
    if policy != "unless-stopped":
        raise Fail("board-proto has no restart policy yet, so it stays down after a crash or a machine restart. Remove "
                   "it and run it again with --restart unless-stopped.", expected="unless-stopped", actual=policy)
    if not any(m["Type"] == "bind" and m["Destination"] == "/app" and m["Source"].rstrip("/") == here for m in c["Mounts"]):
        raise Fail(f"board-proto does not have this chapter's folder mounted at /app, so your edits to routes.json "
                   f"cannot reach it. Use -v \"$PWD\":/app from {here}.", expected=f"{here} -> /app")
    try:
        wanted = json.loads((Path(here) / "routes.json").read_text())["routes"]
    except (OSError, ValueError, KeyError) as e:
        raise Fail(f"routes.json could not be read as JSON ({e}). Check the commas and quotes of the route you added.")
    if len(wanted) < 7:
        raise Fail("routes.json still has the six routes it started with. Add a seventh route (copy a line, change the "
                   "route number, name and times).", expected="7 routes", actual=len(wanted))
    served = [r["route"] for r in _routes(c)]
    if served != [r["route"] for r in wanted]:
        raise Fail("The board does not show the routes in your routes.json.", expected=[r["route"] for r in wanted], actual=served)
    return ("The container came back with a restart policy, and your new route appeared without rebuilding anything: the "
            "folder is mounted, so the program in the container reads your file.")

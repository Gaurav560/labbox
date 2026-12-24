"""Chapter 0: the prototype board in a container."""
import json
from pathlib import Path

from common import Fail, get_json, last_words, need_container, run_again

RUN_HINT = "Write the docker run command in run.sh (with --name board-proto) and run `bash run.sh`."


def _port_8080(c: dict) -> None:
    """The board must answer on port 8080 of the machine."""
    if c["HostConfig"].get("NetworkMode") == "host":
        return
    ports = c["NetworkSettings"].get("Ports") or {}
    inside = [p["HostPort"] for p in ports.get("8080/tcp") or []]
    if "8080" in inside:
        return
    if inside:
        raise Fail(f"The board is published on port {inside[0]} of this machine, not on 8080. In -p, this machine's port is "
                   "on the left and the container's on the right: -p 8080:8080.",
                   expected="0.0.0.0:8080 -> 8080", actual=f"0.0.0.0:{inside[0]} -> 8080")
    other = [(p["HostPort"], k.split("/")[0]) for k, v in ports.items() for p in v or []]
    if other:
        raise Fail(f"board-proto publishes its port {other[0][1]}, but the board inside listens on 8080, so nothing "
                   "answers. The container's port is on the right of the colon: -p 8080:8080.",
                   expected="0.0.0.0:8080 -> 8080", actual=f"0.0.0.0:{other[0][0]} -> {other[0][1]}")
    raise Fail("board-proto is running, but port 8080 is not published, so nothing outside the container can reach "
               "the board. Recreate it with -p 8080:8080.", expected="0.0.0.0:8080", actual="no published port")


def _wanted(here: str) -> list:
    try:
        return json.loads((Path(here) / "routes.json").read_text())["routes"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Fail(f"routes.json could not be read as JSON ({e}). Check the commas and quotes of the route you added; "
                   "python3 -m json.tool routes.json shows the line.")


def _routes(c: dict, here: str) -> list:
    _port_8080(c)
    try:
        return get_json("http://127.0.0.1:8080/api/arrivals", wait=10).get("routes", [])
    except Fail as f:
        _wanted(here)  # a broken routes.json is the usual reason: say that instead
        raise Fail(f"{f.message} The board's last log lines: {last_words('board-proto')}", f.expected, f.actual)


def run_board_proto(here: str) -> str:
    c = need_container("board-proto", RUN_HINT)
    _routes(c, here)
    routes = _routes(run_again(here, "run.sh", "board-proto"), here)
    if len(routes) < 6:
        raise Fail("The board answered, but with fewer routes than routes.json has.", expected="6 routes", actual=len(routes))
    return (f"Check ran your run.sh once more, and a new board-proto answers on port 8080 with {len(routes)} routes. Open the "
            "Preview tab: that board is a Python program in a container, and nothing was installed on this machine to run it.")


def restart_and_edit(here: str) -> str:
    c = need_container("board-proto", RUN_HINT)
    policy = c["HostConfig"]["RestartPolicy"]["Name"] or "no"
    if policy != "unless-stopped":
        if any(str(a).startswith("--restart") for a in c["Config"].get("Cmd") or []):
            raise Fail("--restart came after the image name, so Docker handed it to Python as part of the program's command, "
                       "and board-proto has no restart policy. Move it before python:3.15-slim.",
                       expected="unless-stopped", actual=policy)
        if policy == "no":
            raise Fail("The board-proto that run.sh starts has no restart policy, so it stays down after a crash or a "
                       "machine restart. Add --restart unless-stopped to the docker run line in run.sh (docker update "
                       "changes only the container that runs now, not the script), then run bash run.sh.",
                       expected="unless-stopped", actual=policy)
        why = ("it also starts a board again that you had stopped yourself, as soon as the machine restarts" if policy == "always"
               else "it starts the board again only when its program ends with an error")
        raise Fail(f"board-proto has the restart policy {policy}: {why}. The task asks for unless-stopped.",
                   expected="unless-stopped", actual=policy)
    if not any(m["Type"] == "bind" and m["Source"].rstrip("/") == here for m in c["Mounts"]):
        raise Fail(f"board-proto does not have this chapter's folder mounted, so your edits to routes.json cannot reach "
                   f"it. Run run.sh from {here}, with -v \"$PWD\":/app.", expected=f"{here} -> /app",
                   actual=", ".join(f"{m['Source']} -> {m['Destination']}" for m in c["Mounts"]) or "no mount")
    wanted = _wanted(here)
    if len(wanted) < 7:
        raise Fail("routes.json still has the six routes it started with. Add a seventh route (copy a line, change the "
                   "route number, name and times).", expected="7 routes", actual=len(wanted))
    numbers = [str(r["route"]) for r in wanted]
    twice = sorted({n for n in numbers if numbers.count(n) > 1})
    if twice:
        raise Fail(f"Route {twice[0]} is in routes.json twice. Give the route you added its own number, name and times.",
                   expected="7 different routes", actual=", ".join(numbers))
    served = [r["route"] for r in _routes(c, here)]
    if served != [r["route"] for r in wanted]:
        raise Fail("The board does not show the routes in your routes.json.", expected=[r["route"] for r in wanted], actual=served)
    return ("The container came back with a restart policy, and your new route appeared without rebuilding anything: the "
            "folder is mounted, so the program in the container reads your file.")

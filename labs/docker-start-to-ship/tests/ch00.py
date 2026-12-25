"""Chapter 0: the prototype board in a container."""
import json
from pathlib import Path

from common import Fail, ask, container_of, inspect, need_container, need_port, same_image, sees_folder

RUN_HINT = "Write the docker run command in run.sh (with --name board-proto) and run `bash run.sh`."
IMAGE = "python:3.15-slim"


def _made_as_asked(c: dict, here: str) -> None:
    """The image the task names, and this chapter's folder inside, so an edit reaches the program."""
    if not same_image(c, IMAGE):
        raise Fail(f"board-proto runs from the image {c['Config']['Image']}. The task asks for {IMAGE}: that name stands in the docker run line, "
                   "right before the command.", expected=IMAGE, actual=c["Config"]["Image"])
    if sees_folder(c, here):
        return
    got = ", ".join(f"{m['Source']} -> {m['Destination']}" for m in c["Mounts"]) or "no mount"
    if any(m["Source"].startswith(here + "/") for m in c["Mounts"]):
        raise Fail("board-proto sees single files of this chapter, not the folder. Mount the folder itself: -v \"$PWD\":/app.",
                   expected=f"{here} -> /app", actual=got)
    raise Fail(f"board-proto does not have this chapter's folder mounted, so it cannot read your own routes.json, and your edits never "
               f"reach it. Mount the folder in run.sh with -v \"$PWD\":/app, and run run.sh from {here}.", expected=f"{here} -> /app", actual=got)


def _wanted(here: str) -> list:
    """The routes of the learner's routes.json, each complete enough for board.py; a kind failure that names the line's fault."""
    try:
        routes = json.loads((Path(here) / "routes.json").read_text())["routes"]
        if not isinstance(routes, list):
            raise TypeError("routes is not a list")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Fail(f"routes.json could not be read as JSON ({e}). Check the commas and quotes of the route you added; "
                   "python3 -m json.tool routes.json shows the line.")
    for i, r in enumerate(routes, 1):
        which = f"Route {r['route']}" if isinstance(r, dict) and r.get("route") else f"Entry {i} of the list"
        if not isinstance(r, dict):
            raise Fail(f"{which} in routes.json is not a route. Each one stands between {{ and }}, with route, name, every_min and offset_min.",
                       expected='{"route": ..., "name": ..., "every_min": ..., "offset_min": ...}', actual=json.dumps(r)[:80])
        lacks = [k for k in ("route", "name", "every_min", "offset_min") if r.get(k) in (None, "")]
        if lacks:
            raise Fail(f"{which} in routes.json has no {' and no '.join(lacks)}, and board.py reads that key. Compare it with the lines "
                       "above it, letter by letter.", expected="route, name, every_min, offset_min", actual=", ".join(r))
        for k in ("every_min", "offset_min"):
            if isinstance(r[k], bool) or not isinstance(r[k], (int, float)) or (k == "every_min" and r[k] <= 0):
                raise Fail(f"{which} in routes.json: {k} must be a number{' above 0' if k == 'every_min' else ''}, without quotes, as in the "
                           "other lines. With anything else the board cannot work out the next bus.", expected="a number", actual=json.dumps(r[k]))
    return routes


def _routes(c: dict, here: str) -> list:
    need_port(c, 8080)
    _wanted(here)  # a broken routes.json is the usual reason why the board does not answer: say that first
    return ask(c, 8080, "/api/arrivals", wait=10).get("routes", [])


def run_board_proto(here: str) -> str:
    c = container_of(here, "run.sh", "board-proto", RUN_HINT)
    _made_as_asked(c, here)
    routes = _routes(c, here)
    if len(routes) < 6:
        raise Fail("The board answered, but with fewer than its six routes.", expected="6 routes", actual=len(routes))
    bound = [p["HostIp"] for v in (c["NetworkSettings"].get("Ports") or {}).values() for p in v or []]
    if bound and all(ip.startswith("127.") or ip == "::1" for ip in bound):
        return (f"Check ran your run.sh once more, and a new board-proto answers on port 8080 with {len(routes)} routes. You published it on "
                "127.0.0.1, so only this machine itself reaches it, and the Preview tab stays empty: write -p 8080:8080, without an address, to see it there.")
    return (f"Check ran your run.sh once more, and a new board-proto answers on port 8080 with {len(routes)} routes. Open the "
            "Preview tab: that board is a Python program in a container, and nothing was installed on this machine to run it.")


def restart_and_edit(here: str) -> str:
    if inspect("board-proto") is None:
        container_of(here, "run.sh", "board-proto", RUN_HINT)  # says why the script makes none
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
    _made_as_asked(c, here)
    wanted = _wanted(here)
    if len(wanted) < 7:
        raise Fail(f"The list routes in routes.json has {len(wanted)} routes. Add a seventh one inside its square brackets, below the last line: "
                   "copy that line, change the number, the name and the times, and put a comma after the line before it.",
                   expected="7 routes", actual=len(wanted))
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

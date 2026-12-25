"""Chapter 15: limits on every service; a worker that comes back by itself."""
import time

from common import Fail, docker, get_json, need_applied, need_container, need_project

UP = "docker compose up -d --build --wait"
LIMITS_MB = {"db": 256, "cache": 64, "api": 256, "feed": 64, "web": 32}
KILL_FEED = ("import os, signal\n"
             "for p in os.listdir('/proc'):\n"
             "    if p.isdigit() and int(p) != os.getpid():\n"
             "        try:\n"
             "            if b'feed.py' in open(f'/proc/{p}/cmdline', 'rb').read():\n"
             "                os.kill(int(p), signal.SIGKILL)\n"
             "        except OSError:\n"
             "            pass\n")
WRONG_POLICY = {
    "no": "feed has no restart policy, so when it dies it stays dead.",
    "on-failure": "With on-failure, feed stays down when its program ends with exit code 0. It must come back whatever the reason.",
    "always": "With always, a feed that somebody stopped by hand comes back when the machine restarts. A stop by hand must stay a stop.",
}


def limits_everywhere(here: str) -> str:
    need_project(here, UP)
    for svc, mb in LIMITS_MB.items():
        hc = need_container(f"busboard-{svc}-1", f"Start the project: {UP}")["HostConfig"]
        missing = [what for what, value in (("memory", hc.get("Memory")), ("CPUs", hc.get("NanoCpus")),
                                             ("processes", hc.get("PidsLimit"))) if not value or value < 0]
        if missing:
            need_applied(here, [svc], UP)  # the file may be right already
            raise Fail(f"{svc} runs without a limit on {' and '.join(missing)}. Give it one in compose.yaml, then apply it: docker "
                       "compose up -d", expected="memory, CPUs and processes limited", actual=f"{svc}: no limit on {', '.join(missing)}")
        for what, has, want in ((f"MB of memory for {svc}", hc["Memory"] / 1048576, mb), (f"CPUs for {svc}", hc["NanoCpus"] / 1e9, 0.5),
                                (f"processes for {svc}", hc["PidsLimit"], 200)):
            if has != want:
                need_applied(here, [svc], UP)
                raise Fail(f"{svc} has a limit, but not the one the task asks for.", expected=f"{want:g} {what}", actual=f"{has:g} {what}")
    return ("Every service has a ceiling (" + ", ".join(f"{s} {mb} MB" for s, mb in LIMITS_MB.items()) + "): a leak or a runaway "
            "loop in one container can no longer take the machine from the others.")


def feed_restarts(here: str) -> str:
    need_project(here, UP)
    for svc in ("cache", "api", "web", "feed"):  # after a break only feed comes back by itself; the board needs them all
        c = need_container(f"busboard-{svc}-1", f"Start the project: {UP}")
    policy = c["HostConfig"]["RestartPolicy"]["Name"] or "no"
    if policy != "unless-stopped":
        need_applied(here, ["feed"], UP)
        raise Fail(WRONG_POLICY.get(policy, f"feed has the restart policy {policy}.") + " (After a change: docker compose up -d)",
                   expected="the policy that fits all three wishes", actual=policy)
    before = c["RestartCount"]
    docker("exec", "busboard-feed-1", "python", "-c", KILL_FEED)
    after, state = before, ""
    for _ in range(150):  # after several crashes in a row Docker waits longer before the next try, up to a minute
        time.sleep(0.5)
        out = docker("inspect", "-f", "{{.RestartCount}} {{.State.Status}}", "busboard-feed-1").stdout.split()
        if len(out) == 2:
            after, state = int(out[0]), out[1]
        if after > before and state == "running":
            break
    if after <= before:
        raise Fail("Check killed the feed worker's process, and Docker did not restart the container within 75 seconds.",
                   expected="one more restart", actual=f"{before} restarts before, {after} after, the container is {state}")
    age = 99.0
    for _ in range(30):
        try:
            age = get_json("http://127.0.0.1:8080/api/arrivals", wait=3).get("age_s", 99)
        except Fail:
            pass
        if age < 10:
            break
        time.sleep(1)
    if age >= 10:
        raise Fail("feed was restarted, but the board's arrivals did not become fresh again.", expected="under 10 s", actual=f"{age} s")
    return (f"Check killed the worker; Docker restarted it (restart count {before} to {after}) and the board was "
            f"live again ({age} s old) without anyone touching it.")

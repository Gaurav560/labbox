"""Chapter 7: PID 1 and signals. A clean, fast stop for the API; no zombies in the feed worker."""
import time
from datetime import datetime, timezone
from pathlib import Path

from common import Fail, docker, need_container

TAG = "labbox-check-07"


def clean_stop(here: str) -> str:
    api = str(Path(here) / "api")
    chk = docker("build", "--check", api, timeout=120)
    if "JSONArgsRecommended" in chk.stdout + chk.stderr:
        raise Fail("docker build --check still warns JSONArgsRecommended: the CMD in api/Dockerfile is in shell form, "
                   "so /bin/sh is process 1 and never passes docker stop's signal on. Write it as a JSON list.",
                   expected='CMD ["uvicorn", "app.main:app", ...]', actual="shell form")
    r = docker("build", "-q", "-t", TAG, api, timeout=300)
    if r.returncode != 0:
        raise Fail(f"api/Dockerfile did not build: {(r.stderr or r.stdout).strip()[-300:]}")
    name = "labbox-check-07-api"
    docker("rm", "-f", name)
    docker("run", "-d", "--name", name, "--label", "labbox.check=1", TAG, check=True)
    try:
        for _ in range(40):
            if "Application startup complete" in docker("logs", name).stderr + docker("logs", name).stdout:
                break
            time.sleep(0.5)
        else:
            raise Fail("A container from api/Dockerfile never reported that uvicorn had started. Look at its logs.")
        start = time.monotonic()
        docker("stop", name, timeout=30)
        took = time.monotonic() - start
        code = docker("inspect", "-f", "{{.State.ExitCode}}", name).stdout.strip()
    finally:
        docker("rm", "-f", name)
        docker("rmi", "-f", TAG)
    if took > 3 or code == "137":
        raise Fail("docker stop still waited and then killed it.", expected="under 3 s, exit code 0 or 143",
                   actual=f"{took:.1f} s, exit code {code}")
    return (f"docker stop took {took:.1f} s and uvicorn exited with code {code}: it is process 1 now, it heard the TERM "
            "signal, and it shut down cleanly instead of being killed after ten seconds.")


def no_zombies(here: str) -> str:
    c = need_container("feed", "Build the worker (docker build -t busboard-feed:0.1 feed), write the run command in "
                               "run-feed.sh with --name feed, and run `bash run-feed.sh`.")
    if c["Config"]["Image"] != "busboard-feed:0.1":
        raise Fail("feed does not run the busboard-feed:0.1 image.", expected="busboard-feed:0.1", actual=c["Config"]["Image"])
    if not c["HostConfig"].get("Init"):
        raise Fail("feed has no init process: python feed.py is process 1, and the orphaned fetches it inherits are never "
                   "reaped. Recreate it with --init.", expected="Init true", actual="false")
    started = datetime.fromisoformat(c["State"]["StartedAt"][:26].rstrip("Z") + "+00:00")
    age = (datetime.now(timezone.utc) - started).total_seconds()
    if age < 12:
        time.sleep(12 - age)  # let a few batches run
    ps = docker("run", "--rm", "--pid", "container:feed", "busybox:1.37", "ps", "-o", "stat,args", timeout=120)
    if ps.returncode != 0:
        raise Fail(f"The checks could not look at feed's processes: {ps.stderr.strip()[-200:]}")
    zombies = [l for l in ps.stdout.splitlines()[1:] if l.strip().startswith("Z")]
    if zombies:
        raise Fail(f"feed has {len(zombies)} zombie processes.", expected="0 zombies", actual=f"{len(zombies)}")
    return ("feed runs under docker-init: it is process 1, it passes docker stop's signal to the worker, and it reaps "
            "every orphaned fetch. No zombies, however long it runs.")

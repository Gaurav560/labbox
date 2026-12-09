"""Chapter 17: a locked-down API; the docker group is root."""
import time
from pathlib import Path

from common import Fail, docker, need_container


def hardened_stack(here: str) -> str:
    c = need_container("busboard-api-1", "Start the project: docker compose up -d --build --wait")
    user = c["Config"].get("User") or ""
    if user in ("", "0", "root") or user.startswith("0:"):
        raise Fail("api still runs as root. Add a user with uid 10001 to the runtime stage and USER 10001, then "
                   "docker compose up -d --build.", expected="uid 10001", actual=user or "root (no USER)")
    hc = c["HostConfig"]
    problems = []
    if not hc.get("ReadonlyRootfs"):
        problems.append("its file system is writable (read_only: true)")
    if "/tmp" not in (hc.get("Tmpfs") or {}):
        problems.append("it has no tmpfs at /tmp")
    if "ALL" not in [x.upper() for x in (hc.get("CapDrop") or [])]:
        problems.append("it keeps Docker's default capabilities (cap_drop: [ALL])")
    if not any(o.startswith("no-new-privileges") for o in (hc.get("SecurityOpt") or [])):
        problems.append("it may gain privileges (security_opt: [no-new-privileges:true])")
    if problems:
        raise Fail("api is not locked down yet: " + "; ".join(problems) + ".", expected="all four settings", actual=f"{len(problems)} missing")
    status = ""
    for _ in range(60):
        status = docker("inspect", "-f", "{{.State.Health.Status}}", "busboard-api-1").stdout.strip()
        if status == "healthy":
            break
        time.sleep(1)
    if status != "healthy":
        raise Fail("api is locked down but not healthy: look at docker compose logs api.", expected="healthy", actual=status)
    return ("api runs as uid 10001 with no capabilities, cannot gain any, and cannot write anywhere but /tmp, and it is "
            "still healthy. A bug in Busboard, or an attacker in it, now finds almost nothing to work with.")


def docker_group_root(here: str) -> str:
    key = Path("/root/depot-key.txt")
    if not key.exists():
        raise Fail("There is no /root/depot-key.txt on this machine: the chapter's setup plants it when the chapter is "
                   "opened. Open the chapter again, or reset the machine.")
    lines = [l.strip() for l in (Path(here) / "key.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    answer = lines[0] if lines else ""
    if answer != key.read_text().strip():
        raise Fail("key.txt does not hold the key yet. You cannot read the file as learner, and there is no sudo, but "
                   "the docker group can start a container with any folder of this machine mounted.",
                   expected="the contents of /root/depot-key.txt", actual=answer or "(empty)")
    return ("You read a root-only file without being root: anyone who can talk to the Docker engine can mount any folder "
            "into a container as root. Membership of the docker group is root on the machine.")

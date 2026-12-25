"""Chapter 17: a locked-down API; the docker group is root."""
import re
import time
from pathlib import Path

from common import Fail, answer_lines, docker, instructions, last_words, nearly, need_build, need_container, need_project

UP = "docker compose up -d --build --wait"
LESSON_KEY = "VCB-DEPOT-5d7ddeb8d8d1"  # the one the lesson shows, from its own machine


def hardened_stack(here: str) -> str:
    need_project(here, UP)
    need_build(here, "api")
    c = need_container("busboard-api-1", f"Start the project: {UP}")
    user = (c["Config"].get("User") or "").split(":")[0]
    built = docker("image", "inspect", "-f", "{{.Config.User}}", "busboard-api:1.0-rc1").stdout.strip()  # what Check has just built
    if user in ("", "0", "root") and built.split(":")[0] == "10001":
        raise Fail(f"Your image runs as 10001 now, but the api that runs was started from the older one, as root. Then: {UP}", expected="user 10001",
                   actual="root, in a container from before")
    if user in ("", "0", "root"):
        raise Fail("api still runs as root. The runtime stage needs the user busboard (uid 10001), and a line that switches to it. Then "
                   f"build again: {UP}", expected="user 10001", actual=user or "root (the image sets no user)")
    if user != "10001":
        raise Fail("api does not run as root any more, but not as the number 10001 either. Write the number, not a name: tools that ask "
                   "\"is this root?\" can only trust a number.", expected="user 10001", actual=f"user {user}")
    who = docker("exec", "busboard-api-1", "id").stdout.strip()
    if who and "uid=10001(busboard)" not in who:
        named = re.search(r"uid=10001\((\w+)\)", who)
        alpine = any(word == "RUN" and re.search(r"(^|[;&\s])adduser\s", rest) for word, rest in instructions(f"{here}/api/Dockerfile"))
        raise Fail("api runs as the number 10001, but " + (f"the user with this number is called {named[1]}, not busboard. Change the name." if named else
                   "the image has no user with this number, and so the program still belongs to the group root. " + (
                       "The adduser line made nobody: with an option that this image's adduser does not know, it only prints its help, and the build goes "
                       "on. (adduser -D is for Alpine.) Use useradd, as the booth does for its clerk." if alpine else
                       "The runtime stage should make the user busboard, as the booth makes its clerk.")) + f" Then build again: {UP}",
                   expected="uid=10001(busboard) gid=10001(busboard)", actual=who.split(" groups=")[0])
    image = docker("image", "inspect", "-f", "{{.Config.User}}", c["Config"]["Image"]).stdout.strip()
    if image.split(":")[0] != "10001":
        raise Fail("This api runs as 10001, but only because compose.yaml says so. The image itself sets " + (f"the user {image}" if image else "no user") +
                   ": whoever starts it without this file runs it as root. The line that switches belongs in api/Dockerfile, just before CMD. "
                   f"Then build again: {UP}", expected="USER 10001 in the image", actual=f"USER {image}" if image else "no USER in the image")
    shell = docker("exec", "busboard-api-1", "python", "-c", "import pwd; print(pwd.getpwuid(10001).pw_shell or '/bin/sh')").stdout.strip()
    if shell and not shell.endswith(("/nologin", "/false")):
        raise Fail(f"The user busboard is there, but somebody could still log in as it, with {shell}. The task asks for a user without a login shell: the "
                   f"booth's clerk shows the option. Then build again: {UP}", expected="/usr/sbin/nologin", actual=shell)
    if docker("exec", "busboard-api-1", "sh", "-c", "test -d /home/busboard").returncode == 0:
        raise Fail("The user busboard got a home folder, /home/busboard. A program needs none, and the task asks for a user without: it is one more place "
                   f"for files that nobody expects. Then build again: {UP}", expected="no /home/busboard", actual="/home/busboard is in the image")
    hc = c["HostConfig"]
    in_memory = set(hc.get("Tmpfs") or {}) | {m.get("Target") for m in hc.get("Mounts") or [] if m.get("Type") == "tmpfs"}
    problems = []
    if not hc.get("ReadonlyRootfs"):
        problems.append("its file system is writable")
    if "/tmp" not in {(x or "").rstrip("/") for x in in_memory}:
        problems.append("it has no folder in memory at /tmp")
    if "ALL" not in [x.upper().removeprefix("CAP_") for x in (hc.get("CapDrop") or [])]:
        problems.append("it keeps Docker's default capabilities")
    if hc.get("CapAdd"):
        problems.append(f"it gets back {', '.join(hc['CapAdd'])}")
    if hc.get("Privileged"):
        problems.append("it is privileged, which switches every wall off")
    if not {"no-new-privileges", "no-new-privileges:true", "no-new-privileges=true"} & set(hc.get("SecurityOpt") or []):
        problems.append("it may gain new privileges")
    if problems:
        raise Fail("api is not locked down yet: " + "; ".join(problems) + ". The booth in the lesson shows the key for each. After a change: "
                   + UP, expected="all four settings", actual=f"{len(problems)} missing")
    status = ""
    for _ in range(60):
        status = docker("inspect", "-f", "{{.State.Health.Status}}", "busboard-api-1").stdout.strip()
        if status == "healthy":
            break
        time.sleep(1)
    if status != "healthy":
        raise Fail(f"api is locked down but not healthy. Its last log lines: {last_words('busboard-api-1')}", expected="healthy", actual=status)
    return ("api runs as uid 10001 with no capabilities, cannot gain any, and cannot write anywhere but /tmp, and it is "
            "still healthy. A bug in Busboard, or an attacker in it, now finds almost nothing to work with.")


def docker_group_root(here: str) -> str:
    key = Path("/root/depot-key.txt")
    if not key.exists():
        raise Fail("There is no /root/depot-key.txt on this machine: the chapter's setup plants it when the chapter is "
                   "opened. Open the chapter again, or reset the machine.")
    answer = " ".join(answer_lines(f"{here}/key.txt", "the key"))
    if LESSON_KEY in answer and LESSON_KEY != key.read_text().strip():
        raise Fail("That is the key the lesson shows, from the machine it was written on. Every machine has its own: read yours.",
                   expected="the contents of this machine's /root/depot-key.txt", actual=LESSON_KEY)
    if key.read_text().strip() not in answer and key.read_text().strip() in Path(here, "key.txt").read_text(errors="replace"):
        raise Fail("The right key stands in key.txt, but behind a #, so the line is a comment. Write it on a line of its own.",
                   expected="a line without #", actual="a comment")
    if key.read_text().strip() not in answer:  # also in quotes, or behind a label
        nearly(answer, key.read_text().strip())
        raise Fail("key.txt does not hold the key yet. You cannot read the file as learner, and there is no sudo, but "
                   "the docker group can start a container with any folder of this machine mounted.",
                   expected="the contents of /root/depot-key.txt", actual=answer or "(empty)")
    return ("You read a root-only file without being root: anyone who can talk to the Docker engine can mount any folder "
            "into a container as root. Membership of the docker group is root on the machine.")

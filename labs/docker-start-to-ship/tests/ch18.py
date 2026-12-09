"""Chapter 18: a token recovered from a lower layer; a build and a container that use a secret without leaking it."""
import subprocess
import time
from pathlib import Path

from common import Fail, docker, get_json, need_container


def recover_token(here: str) -> str:
    planted = Path("/root/.leaky-token")
    if not planted.exists():
        raise Fail("busboard-feed:leaky was not built on this machine: the chapter's setup builds it when the chapter is "
                   "opened. Open the chapter again, or reset the machine.")
    lines = [l.strip() for l in (Path(here) / "token.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    answer = lines[0] if lines else ""
    if answer != planted.read_text().strip():
        raise Fail("token.txt does not hold the token from busboard-feed:leaky yet. The top layer has no token file, but "
                   "a lower one does: docker save the image, and look for feed_token.txt in each layer.",
                   expected="the token from the image's layers", actual=answer or "(empty)")
    return ("You recovered a token that a later layer \"deleted\": the delete was only a whiteout file hiding it. Anyone "
            "who can pull an image can read every layer.")


def no_leak(here: str) -> str:
    token_file = Path(here) / "secrets" / "feed_token.txt"
    if not token_file.exists():
        raise Fail("secrets/feed_token.txt is missing from 18-secrets.")
    token = token_file.read_text().strip()
    if (Path(here) / "feed" / "feed_token.txt").exists():
        raise Fail("feed/feed_token.txt is still in the feed's build context: delete it. The build gets the token as a "
                   "secret, not as a file in its folder.")
    if docker("image", "inspect", "busboard-feed:2.2").returncode != 0:
        raise Fail("There is no image busboard-feed:2.2 yet: docker compose up -d --build --wait")
    saved = subprocess.run(["docker", "save", "busboard-feed:2.2"], capture_output=True, timeout=300).stdout
    if token.encode() in saved:
        raise Fail("The token is still inside busboard-feed:2.2: docker save finds it in a layer. Build with a secret "
                   "mount (RUN --mount=type=secret,id=feed_token) and remove the COPY.", expected="0 copies", actual="found in the image")
    history = docker("history", "--no-trunc", "--format", "{{.CreatedBy}}", "busboard-feed:2.2").stdout
    if token in history:
        raise Fail("The token appears in the image's history (a build argument or an ENV?).")
    c = need_container("busboard-feed-1", "Start the project: docker compose up -d --build --wait")
    if any(token in e for e in c["Config"]["Env"]):
        raise Fail("The token is in feed's environment, where docker inspect shows it to anyone. Use secrets: instead.")
    if docker("exec", "busboard-feed-1", "test", "-s", "/run/secrets/feed_token").returncode != 0:
        raise Fail("feed has no /run/secrets/feed_token: give the service secrets: [feed_token], and declare the secret "
                   "at the top level with file: ./secrets/feed_token.txt.", expected="/run/secrets/feed_token", actual="missing")
    age = 99.0
    for _ in range(20):
        try:
            age = get_json("http://127.0.0.1:8080/api/arrivals", wait=3).get("age_s", 99)
        except Fail:
            pass
        if age < 10:
            break
        time.sleep(1)
    if age >= 10:
        raise Fail("feed has its secret, but the board is not live: docker compose logs feed.", expected="under 10 s", actual=f"{age} s")
    return ("The token was used to build the image and is used to run it, yet it is in no layer, no history line and no "
            "environment variable: only in a file mounted at /run/secrets/feed_token in the running container.")

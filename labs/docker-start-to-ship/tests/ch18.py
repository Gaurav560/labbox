"""Chapter 18: a token recovered from a lower layer; a build and a container that use a secret without leaking it."""
import subprocess
import time
from pathlib import Path

from common import Fail, answer_lines, commands_of, compose_config, docker, get_json, last_words, need_container, need_project

UP = "docker compose up -d --build --wait"
LESSON_TOKEN = "vcb-feed-b120546777c251e3"  # the one the lesson shows, from its own machine


def recover_token(here: str) -> str:
    planted = Path("/root/.leaky-token")
    if not planted.exists():
        raise Fail("busboard-feed:leaky was not built on this machine: the chapter's setup builds it when the chapter is "
                   "opened. Open the chapter again, or reset the machine.")
    answer = " ".join(answer_lines(f"{here}/token.txt", "the token"))
    if LESSON_TOKEN in answer and LESSON_TOKEN != planted.read_text().strip():
        raise Fail("That is the token the lesson shows, from the machine it was written on. Every machine has its own: read yours from the "
                   "layer your loop found.", expected="the token from this machine's busboard-feed:leaky", actual=LESSON_TOKEN)
    if planted.read_text().strip() not in answer:  # also in quotes, or behind a label
        raise Fail("token.txt does not hold the token from busboard-feed:leaky yet. The top layer has no token file, but "
                   "a lower one does: docker save the image, and look for feed_token.txt in each layer.",
                   expected="the token from the image's layers", actual=answer or "(empty)")
    return ("You recovered a token that a later layer \"deleted\": the delete was only a whiteout file hiding it. Anyone "
            "who can pull an image can read every layer.")


def no_leak(here: str) -> str:
    token_file = Path(here) / "secrets" / "feed_token.txt"
    if not token_file.exists():
        raise Fail("secrets/feed_token.txt is missing from 18-secrets. Make it again: echo vcb-live-feed-3f9a71c2 > secrets/feed_token.txt")
    token = token_file.read_text().strip()
    if (Path(here) / "feed" / "feed_token.txt").exists():
        raise Fail("feed/feed_token.txt is still in the feed's build context: delete it. The build gets the token as a "
                   "secret, not as a file in its folder.", expected="no token in the build folder", actual="feed/feed_token.txt")
    build = (compose_config(here).get("services") or {}).get("feed", {}).get("build") or {}
    if "type=secret" in commands_of(f"{here}/feed/Dockerfile") and not build.get("secrets"):
        raise Fail("The Dockerfile asks for a secret, but compose.yaml gives the feed's build none, so the step finds no token and the build "
                   "stops. The secret stands in two places of feed: once under build: (in its long form, with context:) and once for the "
                   "service itself.", expected="feed_token for the build", actual="no secrets under build:")
    if docker("image", "inspect", "busboard-feed:2.2").returncode != 0:
        raise Fail(f"There is no image busboard-feed:2.2 yet: {UP}", expected="busboard-feed:2.2", actual="no such image")
    saved = subprocess.run(["docker", "save", "busboard-feed:2.2"], capture_output=True, timeout=300).stdout
    if token.encode() in saved:
        raise Fail("The token is still inside busboard-feed:2.2: docker save finds it in a layer. No line of the Dockerfile may copy it; "
                   f"the step that needs it gets it as a secret mount. Then build again: {UP}", expected="0 copies", actual="found in the image")
    history = docker("history", "--no-trunc", "--format", "{{.CreatedBy}}", "busboard-feed:2.2").stdout
    if token in history:
        raise Fail("The token appears in the image's history (a build argument or an ENV?).", expected="0 copies", actual="found in the history")
    if docker("run", "--rm", "--entrypoint", "test", "busboard-feed:2.2", "-s", "/feed/route-map.json").returncode != 0:
        raise Fail("The image has no copy of the token, but no route map either: the step that runs fetch_map.py is gone. It must still "
                   "run while the image is built, with the token from a secret.", expected="/feed/route-map.json in the image", actual="no such file")
    need_project(here, UP)
    for svc in ("cache", "api", "web", "feed"):  # after a break only feed comes back by itself; the board needs them all
        c = need_container(f"busboard-{svc}-1", f"Start the project: {UP}")
    if any(token in e for e in c["Config"]["Env"]):
        raise Fail("The token is in feed's environment, where docker inspect shows it to anyone. Give it to the container as a secret file.",
                   expected="no token in the environment", actual="found there")
    if docker("exec", "busboard-feed-1", "test", "-s", "/run/secrets/feed_token").returncode != 0:
        raise Fail("The running feed has no /run/secrets/feed_token. The secret under build: is only for the build; the service itself needs "
                   f"it too. Then: {UP}", expected="/run/secrets/feed_token", actual="missing")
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
        raise Fail(f"feed has its secret, but the board is not live. feed's last log lines: {last_words('busboard-feed-1')}",
                   expected="arrivals under 10 s old", actual=f"{age} s")
    return ("The token was used to build the image and is used to run it, yet it is in no layer, no history line and no "
            "environment variable: only in a file mounted at /run/secrets/feed_token in the running container.")

"""Chapter 18: a token recovered from a lower layer; a build and a container that use a secret without leaking it."""
import re
import subprocess
import time
from pathlib import Path

from common import Fail, answer_lines, commands_of, compose_config, docker, get_json, instructions, last_words, nearly, need_applied, need_build, need_container, need_project, same_files

UP = "docker compose up -d --build --wait"
LESSON_TOKEN = "vcb-feed-b120546777c251e3"  # the one the lesson shows, from its own machine
LIVE_TOKEN = "vcb-live-feed-3f9a71c2"  # the one of today's feed worker, in secrets/feed_token.txt


def recover_token(here: str) -> str:
    planted = Path("/root/.leaky-token")
    if not planted.exists():
        raise Fail("busboard-feed:leaky was not built on this machine: the chapter's setup builds it when the chapter is "
                   "opened. Open the chapter again, or reset the machine.")
    token = planted.read_text().strip()
    answer = " ".join(answer_lines(f"{here}/token.txt", "the token"))
    if token in answer:  # also in quotes, or behind a label
        return ("You recovered a token that a later layer \"deleted\": the delete was only a whiteout file hiding it. Anyone "
                "who can pull an image can read every layer.")
    if token in Path(here, "token.txt").read_text(errors="replace"):
        raise Fail("The right token stands in token.txt, but behind a #, so the line is a comment. Write it on a line of its own.",
                   expected="a line without #", actual="a comment")
    if LESSON_TOKEN in answer:
        raise Fail("That is the token the lesson shows, from the machine it was written on. Every machine has its own: read yours from the "
                   "layer your loop found.", expected="the token from this machine's busboard-feed:leaky", actual=LESSON_TOKEN)
    if LIVE_TOKEN in answer:
        raise Fail("That is the token of today's feed worker, from this folder. The one to recover is older: it lies in a layer of the image "
                   "busboard-feed:leaky.", expected="the token from the image's layers", actual=LIVE_TOKEN)
    nearly(answer, token)
    if re.search(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", answer):
        raise Fail("That is the name of a layer. The token is the text of the file feed/feed_token.txt inside it: print the file with tar -xOf.",
                   expected="the token itself", actual=answer)
    raise Fail("token.txt does not hold the token from busboard-feed:leaky yet. The top layer has no token file, but "
               "a lower one does: docker save the image, and look for feed_token.txt in each layer.",
               expected="the token from the image's layers", actual=answer or "(empty)")


def _copies(step: str) -> bool:
    """One of the step's commands writes the mounted secret into another file (cp, mv, install, cat ... >, ... | tee)."""
    secret = r"(?:feed_token|/run/secrets)"
    commands = [x for x in re.split(r"&&|\|\||;", re.sub(r"--mount=\S+", "", step)) if "fetch_map.py" not in x]
    return any(re.search(rf"\b(?:cp|mv|install)\b.*{secret}|{secret}.*(?:>|\btee\b)|<\s*\S*{secret}.*>", x) for x in commands)


def _dockerfile(here: str) -> None:
    """The step that fetches the map reads the secret where it is mounted, and makes no copy of it, not even for a moment."""
    lines = instructions(f"{here}/feed/Dockerfile")
    copied = next((f"{word} {rest}" for word, rest in lines if word in ("COPY", "ADD") and "feed_token" in rest), None)
    if copied:
        raise Fail("feed/Dockerfile still copies the token into the image. Take that line out: the step that needs the token gets it as a secret "
                   "mount.", expected="no COPY of the token", actual=copied)
    step = next((rest for word, rest in lines if word == "RUN" and "fetch_map.py" in rest), "")
    if "type=secret" in step and _copies(step):
        raise Fail("The step that runs fetch_map.py makes a copy of the token first. It needs none: give fetch_map.py the path of the mounted secret "
                   "itself.", expected="fetch_map.py reads /run/secrets/feed_token", actual=re.sub(r"--mount=\S+", "", step).strip()[:160])


def no_leak(here: str) -> str:
    token_file = Path(here) / "secrets" / "feed_token.txt"
    if not token_file.exists():
        raise Fail("secrets/feed_token.txt is missing from 18-secrets. Make it again: echo vcb-live-feed-3f9a71c2 > secrets/feed_token.txt")
    token = token_file.read_text().strip()
    if (Path(here) / "feed" / "feed_token.txt").exists():
        raise Fail("feed/feed_token.txt is still in the feed's build context: delete it. The build gets the token as a "
                   "secret, not as a file in its folder.", expected="no token in the build folder", actual="feed/feed_token.txt")
    cfg = compose_config(here)
    feed = (cfg.get("services") or {}).get("feed", {})
    build = feed.get("build") or {}
    if "type=secret" in commands_of(f"{here}/feed/Dockerfile") and not build.get("secrets"):
        raise Fail("The Dockerfile asks for a secret, but compose.yaml gives the feed's build none, so the step finds no token and the build "
                   "stops. The secret stands in two places of feed: once under build: (in its long form, with context:) and once for the "
                   "service itself.", expected="feed_token for the build", actual="no secrets under build:")
    _dockerfile(here)
    asked = re.findall(r"--mount=\S*type=secret\S*", commands_of(f"{here}/feed/Dockerfile"))
    ids = {m[1] for x in asked for m in [re.search(r"\bid=([\w.-]+)", x)] if m}
    given = {str(x.get("target") or x.get("source")) for x in build.get("secrets") or []}
    if ids and given and not ids & given:
        raise Fail(f"The Dockerfile asks for the secret {' and '.join(sorted(ids))}, and compose.yaml gives the build {' and '.join(sorted(given))}. The two names "
                   "have to be the same: feed_token.", expected="id=feed_token in the Dockerfile", actual=f"id={sorted(ids)[0]}")
    need_build(here, "feed")
    if docker("image", "inspect", "busboard-feed:2.2").returncode != 0:
        raise Fail("feed builds, but the image has another name than before.", expected="image: busboard-feed:2.2", actual=str(feed.get("image") or "no image name"))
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
    if "feed_token" not in [x.get("source") for x in feed.get("secrets") or []]:
        raise Fail("feed itself has no secret feed_token in compose.yaml: the one under build: is only for the build. In the locker, the key secrets: "
                   f"stands a second time, directly under the service. Then: {UP}", expected="secrets: [feed_token] under feed",
                   actual=", ".join(str(x.get("source")) for x in feed.get("secrets") or []) or "no secrets for the running container")
    source = str(((cfg.get("secrets") or {}).get("feed_token") or {}).get("file") or "")
    if source and source != str(token_file):
        raise Fail("compose.yaml takes the secret feed_token from another file than the one the task names. One copy, outside the build folder, is "
                   "enough.", expected="./secrets/feed_token.txt", actual=source.replace(here.rstrip("/"), "."))
    need_project(here, UP)
    need_applied(here, ("feed",), UP)
    for svc in ("cache", "api", "web", "feed"):  # after a break only feed comes back by itself; the board needs them all
        c = need_container(f"busboard-{svc}-1", f"Start the project: {UP}")
    if any(token in e for e in c["Config"]["Env"]):
        raise Fail("The token is in feed's environment, where docker inspect shows it to anyone. Give it to the container as a secret file.",
                   expected="no token in the environment", actual="found there")
    if not same_files(c, "busboard-feed:2.2"):
        raise Fail(f"The image busboard-feed:2.2 is clean now, but the feed that runs was made from the older one. Then: {UP}",
                   expected="a feed from the new image", actual="a feed from the image before")
    if docker("exec", "busboard-feed-1", "sh", "-c", 'test -s "${FEED_TOKEN_FILE:-/run/secrets/feed_token}"').returncode != 0:
        raise Fail(f"compose.yaml gives feed the secret, but the feed that runs now has no /run/secrets/feed_token: it was started before that. Then: {UP}",
                   expected="/run/secrets/feed_token", actual="missing")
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

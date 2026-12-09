"""Helpers for the Docker course's checks: the learner's own docker CLI, HTTP without the package proxy, kind failures."""
import json
import subprocess
import time
import urllib.error
import urllib.request


class Fail(Exception):
    def __init__(self, message: str, expected=None, actual=None):
        super().__init__(message)
        self.message, self.expected, self.actual = message, expected, actual


def docker(*args: str, timeout: int = 120, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise Fail(f"`docker {' '.join(args)}` failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def inspect(name: str) -> dict | None:
    """docker inspect of a container (or None when there is no container of that name)."""
    r = docker("inspect", "--type", "container", name)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)[0]


def need_container(name: str, how: str) -> dict:
    """The container's inspect data; a kind failure when it is missing or not running."""
    c = inspect(name)
    if c is None:
        raise Fail(f"There is no container named {name} yet. {how}", expected=f"a container named {name}", actual="none")
    st = c["State"]
    if not st.get("Running"):
        tail = docker("logs", "--tail", "5", name).stdout.strip() + docker("logs", "--tail", "5", name).stderr.strip()
        raise Fail(f"{name} exists but is not running: it stopped with exit code {st.get('ExitCode')}. Its last log "
                   f"lines: {tail[-300:] or '(none)'}. Look at `docker logs {name}`, fix the cause and start it again.",
                   expected="running", actual=st.get("Status"))
    return c


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(url: str, timeout: float = 5, wait: float = 0) -> tuple[int, str]:
    """GET url straight (never through the package proxy). With wait, retries until it answers or wait seconds pass."""
    deadline = time.time() + wait
    while True:
        try:
            with _NO_PROXY.open(url, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", errors="replace")
        except OSError as e:
            if time.time() >= deadline:
                raise Fail(f"Nothing answered at {url} ({getattr(e, 'reason', e)}).", expected="an answer", actual="no answer")
            time.sleep(0.5)


def get_json(url: str, wait: float = 0):
    code, body = http_get(url, wait=wait)
    if code != 200:
        raise Fail(f"{url} answered {code}, not 200.", expected=200, actual=code)
    try:
        return json.loads(body)
    except ValueError:
        raise Fail(f"{url} did not answer JSON: {body[:120]!r}")

"""A machine that needs longer to end than Docker waits for it (a Sysbox machine on a busy computer, seen on 24 December in 2 of 30
resets) is asked again a little later: "Reset lab" does not fail, and one slow machine does not keep the idle ones running. The same
for a start right after a stop (1 of 9), while Sysbox still copies files."""
from contextlib import nullcontext
from datetime import timedelta
from types import SimpleNamespace

import pytest
import requests
from docker.errors import APIError, NotFound

from app import checker, containers, limits
from app.config import get_settings
from app.labs import load_lab
from app.models import utcnow

SLOW = APIError("500 Server Error", explanation="cannot remove container: could not kill container: tried to kill container, but did not receive an exit event")
BUSY = APIError("409 Client Error", explanation="removal of container 4f1c is already in progress")


class Machine:
    name, status = "lab-u1-docker", "running"

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), 0

    def remove(self, force):
        self.asked += 1
        answer = self.answers.pop(0)
        if answer:
            raise answer

    def stop(self, timeout):
        self.remove(True)


@pytest.fixture()
def waits(monkeypatch) -> list:
    waits = []
    monkeypatch.setattr(containers.time, "sleep", waits.append)
    return waits


def test_a_slow_machine_is_asked_again(waits, monkeypatch):
    m = Machine(SLOW, BUSY, None)
    containers.remove_machine(m)
    assert m.asked == 3 and waits == [2, 4]
    gone = Machine(SLOW, NotFound("No such container"))  # it ended by itself meanwhile
    containers.remove_machine(gone)
    assert gone.asked == 2
    m = Machine(SLOW, None)
    monkeypatch.setattr(containers, "_get", lambda name: m)
    containers.stop_workspace(m.name)
    assert m.asked == 2


def test_other_errors_and_a_machine_that_never_ends_are_told(waits):
    m = Machine(APIError("500 Server Error", explanation="no space left on device"))
    with pytest.raises(APIError, match="no space left"):
        containers.remove_machine(m)
    assert m.asked == 1 and waits == []
    m = Machine(SLOW, SLOW, SLOW, SLOW)
    with pytest.raises(APIError, match="exit event"):
        containers.remove_machine(m)
    assert m.asked == 4 and waits == [2, 4, 8]


def test_a_sysbox_machine_gets_a_second_try_to_start(waits):
    copying = APIError("500 Server Error", explanation="OCI runtime create failed: chown overlayfs upper layer: no such file or directory")

    def machine(*answers) -> Machine:
        m = Machine(*answers)
        m.start = lambda: m.remove(True)
        return m

    m = machine(copying, None)
    containers._start(m, SimpleNamespace(runtime="sysbox"))
    assert m.asked == 2 and waits == [3]
    m = machine(copying, copying, copying)
    with pytest.raises(APIError):
        containers._start(m, SimpleNamespace(runtime="sysbox"))
    assert m.asked == 3
    m = machine(copying)  # any other machine: the first error counts, nobody waits for nothing
    with pytest.raises(APIError):
        containers._start(m, SimpleNamespace(runtime=""))
    assert m.asked == 1


def test_one_slow_machine_does_not_keep_the_idle_ones_running(monkeypatch):
    long_ago = utcnow() - timedelta(hours=1)
    idle = [SimpleNamespace(container_name=n, last_active_at=long_ago, lab_id="git-without-fear") for n in ("slow", "good")]
    session = SimpleNamespace(exec=lambda query: SimpleNamespace(all=lambda: idle), refresh=lambda ws: None)
    monkeypatch.setattr(containers, "running_workspace_containers", lambda: {"slow": Machine(SLOW), "good": Machine(None)})
    monkeypatch.setattr(containers.shared, "lock", lambda *a, **k: nullcontext())
    monkeypatch.setattr(containers, "get_lab", lambda lab_id: None)
    monkeypatch.setattr(containers.services, "stop_services", lambda lab, ws: None)
    assert containers.stop_idle(session, older_than=utcnow() - timedelta(minutes=10)) == ["good"]


def test_a_result_is_kept_when_its_check_machine_does_not_go(monkeypatch, tmp_path):
    """24 December: a right answer was lost because Docker needed more than a minute to remove the machine that had judged it."""

    class CheckMachine:
        name = "check-u1-python-basics-1"

        def wait(self, timeout):
            pass

        def logs(self, **kw):
            return b"@@RESULT all is well"

        def remove(self, force):
            raise requests.exceptions.ReadTimeout("read timeout=60")

    monkeypatch.setattr(containers, "client", lambda: SimpleNamespace(containers=SimpleNamespace(run=lambda **kw: CheckMachine())))
    lab = load_lab(get_settings().LABS_DIR / "python-basics")
    assert checker._run_container(lab, 1, tmp_path, chapter_id=lab.chapters[0].id) == ("@@RESULT all is well", False)


def test_one_leftover_that_does_not_go_does_not_keep_the_others(monkeypatch):
    class Leftover(Machine):
        def __init__(self, name, *answers):
            super().__init__(*answers)
            self.name, self.attrs = name, {"Created": "2026-12-01T00:00:00.123Z"}

    left = [Leftover("check-1", BUSY), Leftover("check-2", NotFound("No such container")), Leftover("check-3", None)]
    monkeypatch.setattr(containers, "client", lambda: SimpleNamespace(containers=SimpleNamespace(list=lambda **kw: left)))
    assert containers.remove_old_check_containers(300) == ["check-3"]


def test_a_machine_that_does_not_end_keeps_no_other_over_its_limit(waits, monkeypatch):
    """The round of the limits (session length, stuck CPU, disk) ended at the first such machine, every round (25 December)."""
    machines, stopped = {}, []
    for name, answers in (("lab-u1-docker", [SLOW] * 8), ("lab-u2-python", [None])):
        m = Machine(*answers)
        m.name, m.attrs = name, {"State": {"StartedAt": "2026-01-01T00:00:00.000000Z"}, "HostConfig": {}}
        machines[name] = m

    class Rows:
        def exec(self, query):
            name = query.whereclause.right.value
            return SimpleNamespace(first=lambda: SimpleNamespace(container_name=name, lab_id="x", user_id=1))

    monkeypatch.setattr(containers, "running_workspace_containers", lambda: machines)
    monkeypatch.setattr(containers, "_get", machines.get)
    monkeypatch.setattr(containers.services, "stop_services", lambda lab, ws: None)
    monkeypatch.setattr(limits, "get_lab", lambda lab_id: None)
    monkeypatch.setattr(limits, "set_reason", lambda name, reason: stopped.append(name))
    monkeypatch.setattr(limits.shared, "lock", lambda name, wait=0: nullcontext())
    assert [name for name, _ in limits.enforce(Rows())] == ["lab-u2-python"] == stopped

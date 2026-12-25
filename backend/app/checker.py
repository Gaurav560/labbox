"""Runs hidden tests in a throwaway container and tracks task progress."""
import asyncio
import contextvars
import functools
import json
import logging
import os
import shutil
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal, TypeVar

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError, field_validator
from sqlmodel import Session, col, select

from . import containers, engagement, progress, services, shared, workspace_files
from .certificates import CheckCertificate
from .config import get_settings
from .db import give_back
from .labs import CHECKER_IMAGE, LabConfig
from .models import CheckRun, User, Workspace

log = logging.getLogger(__name__)

RESULT_PREFIX = "@@RESULT "
METRIC_PREFIX = "@@METRIC "
MAX_METRICS = 20
OUTPUT_TAIL_CHARS = 4000
MESSAGE_LIMIT, VALUE_LIMIT = 2000, 1000  # characters of a task's message, and of its expected and actual value
MAX_COPY_BYTES = 50 * 1024 * 1024  # a few programs built with `go build` fit too
CHECK_PIDS_LIMIT = 1024  # upper bound; a check gets min(this, the lab's own pids_limit)
NO_RESULT = "Check could not finish this task: the program stopped before it was done. The reason is in Output."
FINE_SO_FAR = "This one was fine. Check ran out of time at another task, so nothing counts yet: repair that one, then press Check again."
NEVER_ENDED = "The answer was fine, but the program never ended, so nothing counts yet. Something in it still runs: a loop, a timer, a thread or an open connection."


class TaskResult(BaseModel):
    task: str
    title: str = ""
    passed: bool
    message: str
    expected: str | None = None
    actual: str | None = None


class Metric(BaseModel):
    """Optional v2 line, e.g. latency for performance labs: @@METRIC {"name": "p95_ms", "value": 180}."""

    name: str
    value: float
    target: float | None = None
    better: Literal["lower", "higher"] | None = None


class CheckResponse(BaseModel):
    passed_count: int
    total_count: int
    results: list[TaskResult]
    output: str
    duration_ms: int
    metrics: list[Metric] = []
    timed_out: bool = False
    xp_awarded: list[engagement.XpAward] = []
    # Set when this check finished the lab (80% of its tasks): the certificate issued, or a prompt to claim it.
    certificate: CheckCertificate | None = None


def _as_text(value: object) -> str | None:
    """What a check sent as message, expected or actual, as one line for the learner: a list with commas, a table of
    names and values as "name: value". (Only text and numbers were accepted until 24 December: a check that sent a
    list lost its whole result, and the learner read "Check could not finish this task".)"""
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict):
        return ", ".join(f"{k}: {_as_text(v) if not isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False)}"
                         for k, v in value.items()) or "nothing"
    if isinstance(value, list):
        return ", ".join(json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(_as_text(v))
                         for v in value) or "nothing"
    return str(value)


class _RawResult(BaseModel):
    task: str
    passed: bool
    message: str = ""
    expected: str | None = None
    actual: str | None = None

    @field_validator("expected", "actual", mode="before")
    @classmethod
    def _any_value(cls, value: object) -> str | None:
        return _as_text(value)

    @field_validator("message", mode="before")
    @classmethod
    def _any_message(cls, value: object) -> str:
        return _as_text(value) or ""


# ---------- one check per user at a time ----------

# A check never takes longer than this (the lab's own timeout is at most 300 s); if a worker dies
# mid-check, the learner's slot frees itself after it.
CHECK_SLOT_SECONDS = 15 * 60


@asynccontextmanager
async def check_slot(user_id: int) -> AsyncIterator[None]:
    """One check per learner at a time, across every worker (shared.claim)."""
    key = f"check:{user_id}"
    token = await asyncio.to_thread(shared.claim, key, CHECK_SLOT_SECONDS)
    if token is None:
        raise HTTPException(429, "A check is already running")
    try:
        yield
    finally:
        await asyncio.to_thread(shared.release, key, token)


# ---------- a few checks at a time, the others in line ----------

T = TypeVar("T")


@lru_cache
def _pool() -> ThreadPoolExecutor:
    return ThreadPoolExecutor(get_settings().CHECKS_AT_ONCE or max(2, os.cpu_count() or 2), thread_name_prefix="check")


async def in_line(work: Callable[..., T], *args: object) -> T:
    """Run a check in this worker's own few threads. When a whole class presses Check together, the later ones wait here
    for their turn: started all at once, they would share the processors until every one of them ran out of time, and the
    learner would read "Timed out" about code that is right."""
    context = contextvars.copy_context()  # the log lines keep the request's id
    return await asyncio.get_running_loop().run_in_executor(_pool(), functools.partial(context.run, work, *args))


# ---------- preparing the throwaway copy ----------


# What a build tool makes again from the source: never copied for a check. The jar of one Spring Boot chapter can be
# over 100 MB, and after the lesson's own `mvn package` every Check was refused (24 December).
BUILD_FOLDERS = {"target": {"pom.xml", "Cargo.toml"}, "build": {"build.gradle", "build.gradle.kts"}}


def _walk_for_check(src: Path) -> Iterator[tuple[Path, list[str], list[str]]]:
    """os.walk over what a check gets: without ignored files and build folders, never through symlinks."""
    for dirpath, dirnames, filenames in os.walk(src, followlinks=False):
        names = set(dirnames) | set(filenames)
        built = {folder for folder, marks in BUILD_FOLDERS.items() if marks & names}
        dirnames[:] = [d for d in dirnames if d not in built and not workspace_files.is_ignored(d)]
        yield Path(dirpath), dirnames, [f for f in filenames if not workspace_files.is_ignored(f)]


def _too_big(src: Path) -> str:
    """Says which files to look at, so the learner can do something about it."""
    files = [(p.stat().st_size, p.relative_to(src)) for here, _, names in _walk_for_check(src) for n in names
             if (p := here / n).is_file() and not p.is_symlink()]
    largest = sorted(files, key=lambda f: f[0], reverse=True)[:3]
    listed = ", ".join(f"{path} ({size / 1024 / 1024:.0f} MB)" for size, path in largest)
    return (f"Your files are larger than {MAX_COPY_BYTES // 1024 // 1024} MB together, so Check cannot copy them. The largest: {listed}. "
            f"Delete what you do not need, for example with `rm {largest[0][1]}`, and press Check again.")


def copy_workspace(src: Path, dst: Path) -> None:
    """Copy the user's files, skipping ignored and build folders and never following symlinks. Caps total size."""
    total = 0
    src = src.resolve()
    for here, dirnames, filenames in _walk_for_check(src):
        out_dir = dst / here.relative_to(src)
        out_dir.mkdir(parents=True, exist_ok=True)
        for d in dirnames:
            if (here / d).is_symlink():
                os.symlink(os.readlink(here / d), out_dir / d)
        for name in filenames:
            p = here / name
            if p.is_symlink():
                # Copy the link itself. Inside the check container it can only point at that container's files.
                os.symlink(os.readlink(p), out_dir / name)
                continue
            if not p.is_file():
                continue
            total += p.stat().st_size
            if total > MAX_COPY_BYTES:
                raise HTTPException(413, _too_big(src))
            shutil.copyfile(p, out_dir / name, follow_symlinks=False)


# ---------- parsing ----------


def _marked(logs: str, prefix: str) -> Iterator[str]:
    """What follows the prefix, for every line that has it. Not only at the start of a line: code under test may have
    left its last line open (print(x, end=" "), process.stdout.write), and the result then stands right behind that text."""
    for line in logs.split("\n"):
        _, mark, rest = line.partition(prefix)
        if mark:
            yield rest


def parse_results(logs: str, lab: LabConfig, chapter_id: str) -> list[TaskResult]:
    reported: dict[str, _RawResult] = {}
    for text in _marked(logs, RESULT_PREFIX):
        try:
            r = _RawResult.model_validate_json(text)
        except ValidationError as e:
            log.warning("%s/%s: a result line that cannot be read: %s", lab.id, chapter_id, str(e).splitlines()[0])
            continue
        prev = reported.get(r.task)
        # Any failure wins, so user code printing a fake "passed" line cannot hide a real failure.
        if prev is None or (prev.passed and not r.passed):
            reported[r.task] = r
    results = []
    for task in lab.chapter(chapter_id).tasks:
        r = reported.get(task.id)
        if r is None:
            results.append(TaskResult(task=task.id, title=task.title, passed=False, message=NO_RESULT))
        else:
            results.append(
                TaskResult(
                    task=task.id,
                    title=task.title,
                    passed=r.passed,
                    message=r.message[:MESSAGE_LIMIT],
                    expected=None if r.expected is None else str(r.expected)[:VALUE_LIMIT],
                    actual=None if r.actual is None else str(r.actual)[:VALUE_LIMIT],
                )
            )
    return results


def parse_metrics(logs: str) -> list[Metric]:
    """@@METRIC lines; a name reported twice keeps its last value."""
    found: dict[str, Metric] = {}
    for text in _marked(logs, METRIC_PREFIX):
        try:
            m = Metric.model_validate_json(text)
        except ValidationError:
            continue
        m.name = m.name[:64]
        if m.name in found or len(found) < MAX_METRICS:
            found[m.name] = m
    return list(found.values())


# ---------- running ----------


def _run_container(lab: LabConfig, user_id: int, tmp: Path, live_ws: Workspace | None = None, chapter_id: str = "") -> tuple[str, bool]:
    """Returns (logs, timed_out).

    fresh: the lab image, the copied files in /check/workspace, no network at all.
    live: the checker image on the learner's lab network, tests only (the learner's files only
    read-only and only if the lab asks). No learner code ever runs in it, so it cannot be faked.
    """
    short = uuid.uuid4().hex[:8]
    volumes = {str(tmp / "tests"): {"bind": "/check/tests", "mode": "ro"}}
    if live_ws is None:
        volumes[str(tmp / "workspace")] = {"bind": "/check/workspace", "mode": "rw"}
        where = dict(image=lab.image, working_dir="/check/workspace", network_mode="none")
    else:
        if lab.check.mount_workspace:
            volumes[live_ws.volume_path] = {"bind": "/check/workspace", "mode": "ro"}
        where = dict(
            image=lab.check.image or CHECKER_IMAGE,
            working_dir="/check",
            network=services.network_name(live_ws),
            networking_config=services.networking_config(live_ws, "checker"),
        )
    c = containers.client().containers.run(
        name=f"check-{containers.instance_tag()}u{user_id}-{lab.id}-{short}",
        command=lab.check.command,
        detach=True,
        labels=containers.labels("check", user_id, lab.id),
        volumes=volumes,
        pids_limit=min(lab.resources.pids_limit, CHECK_PIDS_LIMIT),
        # LABBOX_CHAPTER and LABBOX_TASKS let a check script test only the chapter being checked (a big
        # course stays fast); scripts that ignore them run everything, as before.
        environment={
            "HOME": "/tmp", "PYTHONDONTWRITEBYTECODE": "1", "LABBOX_CHAPTER": chapter_id,
            "LABBOX_TASKS": ",".join(t.id for t in lab.chapter(chapter_id).tasks) if chapter_id else "",
        },
        **where,
        **containers.security_options(lab),
    )
    timed_out = False
    try:
        try:
            c.wait(timeout=lab.check.timeout_seconds)
        except Exception:  # requests ReadTimeout / ConnectionError
            timed_out = True
            try:
                c.kill()
            except Exception:
                pass
        logs = c.logs(stdout=True, stderr=True).decode("utf-8", errors="replace")
    finally:
        try:
            services.remove_for_good(c)
        except Exception as e:  # a very busy Docker: the learner's result is there, and the reaper removes the rest in five minutes
            log.warning("Could not remove the check machine %s: %s", c.name, e)
    return logs, timed_out


def _run_in_machine(lab: LabConfig, tmp: Path, ws: Workspace, chapter_id: str) -> tuple[str, bool]:
    """machine mode: run the check command as root inside the learner's own running machine (its own Docker), with the
    tests at /check/tests (root only) and the learner's folder as the working directory. One check at a time per
    machine; the tests are removed afterwards."""
    import io
    import tarfile

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        tar.add(tmp / "tests", arcname="tests")
    c = containers.client().containers.get(ws.container_name)
    limit = lab.check.timeout_seconds
    env = {"HOME": "/root", "PYTHONDONTWRITEBYTECODE": "1", "LABBOX_CHAPTER": chapter_id,
           "LABBOX_TASKS": ",".join(t.id for t in lab.chapter(chapter_id).tasks)}
    if not containers.wait_machine_ready(ws.container_name):
        return "Your machine's Docker did not start in time. Restart the machine and press Check again.", False
    with shared.lock(f"check-{ws.container_name}", wait=limit + 30):
        # Streamed into tar inside the machine (not put_archive: under Sysbox its files can land where the machine does
        # not see them, owned by an unmapped host uid); tar running as root there makes them root's, mode 700 dir.
        code, out = containers.exec_with_input(
            ws.container_name, ["sh", "-c", "rm -rf /check && mkdir -m 700 /check && tar -x --no-same-owner -C /check"],
            buf.getvalue())
        if code != 0:
            return f"Could not copy the checks into your machine: {out[-300:]}", False
        r = c.exec_run(["timeout", "-k", "5", str(limit), *lab.check.command], user="root",
                       workdir=lab.workspace.mount_path, environment=env)
        c.exec_run(["rm", "-rf", "/check"], user="root")
    return r.output.decode("utf-8", errors="replace"), r.exit_code in (124, 137)


def _out_of_time(results: list[TaskResult], late: str) -> list[TaskResult]:
    """The results of a run that was stopped. A pass from before the stop does not count (a program could print one
    itself and then never end), but the learner reads which task was fine, which one failed and why, and which one never
    ended."""
    fine = NEVER_ENDED if all(r.passed for r in results) else FINE_SO_FAR
    out = []
    for r in results:
        if r.passed:
            r = r.model_copy(update={"passed": False, "message": fine, "expected": None, "actual": None})
        elif r.message == NO_RESULT:
            r = r.model_copy(update={"message": late})
        out.append(r)
    return out


def _grade(lab: LabConfig, chapter_id: str, user_id: int, folder: Path | None = None, live_ws: Workspace | None = None,
           machine_ws: Workspace | None = None) -> CheckResponse:
    lab.chapter(chapter_id)  # 404 if unknown
    tmp = get_settings().CHECKS_DIR / uuid.uuid4().hex
    started = time.monotonic()
    try:
        if folder is not None:
            copy_workspace(folder, tmp / "workspace")
        shutil.copytree(lab.tests_dir, tmp / "tests", symlinks=True)
        workspace_files.chown_tree(tmp)
        if machine_ws is not None:
            logs, timed_out = _run_in_machine(lab, tmp, machine_ws, chapter_id)
        else:
            logs, timed_out = _run_container(lab, user_id, tmp, live_ws, chapter_id)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    duration_ms = int((time.monotonic() - started) * 1000)

    results = parse_results(logs, lab, chapter_id)
    if timed_out:
        late = f"Timed out after {lab.check.timeout_seconds} seconds, before this task was finished. " + (
            "Press Check again. If it happens twice, see in the terminal whether your program still answers." if live_ws or machine_ws else
            "The usual reason is a loop that never ends. If your code has none, press Check again: the server may be busy.")
        results = _out_of_time(results, late)
    return CheckResponse(
        passed_count=sum(r.passed for r in results),
        total_count=len(results),
        results=results,
        output=logs[-OUTPUT_TAIL_CHARS:],
        duration_ms=duration_ms,
        metrics=[] if timed_out else parse_metrics(logs),
        timed_out=timed_out,
    )


def check_folder(lab: LabConfig, chapter_id: str, folder: Path, user_id: int) -> CheckResponse:
    """fresh mode: run the chapter's hidden tests against a copy of `folder` in a throwaway container.

    Used for every Check (folder = the user's workspace) and by `labbox test-lab`
    (folder = starter/ or solution/), so both always grade the same way.
    """
    return _grade(lab, chapter_id, user_id, folder=folder)


def check_live(lab: LabConfig, chapter_id: str, ws: Workspace) -> CheckResponse:
    """live mode: a checker container inspects the learner's running group (services must be up)."""
    return _grade(lab, chapter_id, ws.user_id, live_ws=ws)


def check_machine(lab: LabConfig, chapter_id: str, ws: Workspace) -> CheckResponse:
    """machine mode: the chapter's checks run inside the learner's own running machine (runtime: sysbox)."""
    return _grade(lab, chapter_id, ws.user_id, machine_ws=ws)


def check_running(lab: LabConfig, chapter_id: str, ws: Workspace) -> CheckResponse:
    """A check on the running system: live (a checker container beside it) or machine (inside it)."""
    return check_machine(lab, chapter_id, ws) if lab.check.mode == "machine" else check_live(lab, chapter_id, ws)


def make_ready(session: Session, user: User, lab: LabConfig, chapter_id: str) -> Workspace | None:
    """What a live or a machine check looks at runs, and the chapter is prepared. A stopped machine and a chapter of the
    Kubernetes course need minutes for that, so the route calls it before the check stands in line: in there it would hold one
    of a worker's few places, and every other learner's Check would wait for it (measured on 25 December: 13 s, not 2.8)."""
    if lab.check.mode not in ("live", "machine"):
        return None
    assert user.id is not None
    containers.get_workspace(session, user, lab, chapter_id)  # this chapter's starter folder is in (plan A)
    ws = containers.ensure_workspace(session, user, lab, chapter_id, rebuild=False)  # it must be running to be checked
    if lab.chapter(chapter_id).setup and not progress.chapter_progress(session, user.id, lab.id, chapter_id).setup_done:
        # A release gave the lab a new database while this page was open: the chapter's data goes in before it is judged.
        from . import lab_setup

        lab_setup.run_setup(session, user, lab, chapter_id)
    give_back(session)
    return ws


def run_check(session: Session, user: User, lab: LabConfig, chapter_id: str, only: set[str] | None = None) -> CheckResponse:
    """only: the tasks this learner may do (a free learner in chapter 1, app/billing.py); the others are left out."""
    assert user.id is not None
    lab.chapter(chapter_id)  # 404 if unknown
    if (ready := make_ready(session, user, lab, chapter_id)) is not None:  # done already for a check that stood in line: quick
        ws = ready
        res = check_running(lab, chapter_id, ws)
    else:
        ws = containers.get_workspace(session, user, lab, chapter_id)
        containers.touch(session, ws)
        res = check_folder(lab, chapter_id, Path(ws.volume_path), user.id)
    if only is not None:
        res.results = [r for r in res.results if r.task in only]
        res.passed_count, res.total_count = sum(r.passed for r in res.results), len(res.results)

    session.add(
        CheckRun(
            user_id=user.id,
            lab_id=lab.id,
            chapter_id=chapter_id,
            passed_count=res.passed_count,
            total_count=res.total_count,
            results_json=json.dumps([r.model_dump(exclude={"title"}, exclude_none=True) for r in res.results]),
            output_tail=res.output,
            duration_ms=res.duration_ms,
        )
    )
    session.commit()
    passed = {r.task: r.passed for r in res.results}
    progress.record_check(session, user.id, lab.id, chapter_id, passed)
    res.xp_awarded = engagement.award_for_check(session, user.id, lab, chapter_id, passed)
    log.info(
        "Check user=%s lab=%s chapter=%s (%s): %d/%d passed in %d ms%s",
        user.id, lab.id, chapter_id, lab.check.mode, res.passed_count, res.total_count, res.duration_ms,
        " (timed out)" if res.timed_out else "",
    )
    return res


# ---------- history and progress ----------


class CheckRunOut(BaseModel):
    id: int
    chapter_id: str
    passed_count: int
    total_count: int
    results: list[TaskResult]
    duration_ms: int
    created_at: str


def recent_checks(session: Session, user_id: int, lab: LabConfig, limit: int) -> list[CheckRunOut]:
    runs = session.exec(
        select(CheckRun)
        .where(CheckRun.user_id == user_id, CheckRun.lab_id == lab.id)
        .order_by(col(CheckRun.id).desc())
        .limit(limit)
    ).all()
    return [
        CheckRunOut(
            id=r.id or 0,
            chapter_id=r.chapter_id,
            passed_count=r.passed_count,
            total_count=r.total_count,
            results=[TaskResult(**x) for x in json.loads(r.results_json)],
            duration_ms=r.duration_ms,
            created_at=r.created_at.isoformat() + "Z",
        )
        for r in runs
    ]


def task_states(session: Session, user_id: int, lab: LabConfig) -> dict[str, bool]:
    """Latest pass state per task id, from each chapter's most recent check run."""
    states: dict[str, bool] = {}
    for chapter in lab.chapters:
        run = session.exec(
            select(CheckRun)
            .where(CheckRun.user_id == user_id, CheckRun.lab_id == lab.id, CheckRun.chapter_id == chapter.id)
            .order_by(col(CheckRun.id).desc())
        ).first()
        if run is None:
            continue
        for r in json.loads(run.results_json):
            states[r["task"]] = bool(r["passed"])
    return states

"""Chapter setup (v2 spec 4.4): a script baked into the image runs once per learner per chapter,
as root, the first time the chapter is opened on a running machine. Seed data, injected failures.
Two cases run it again: chapters that share one system (setup_scope: lab), and setups whose programs end when the
machine stops (setup_every_start)."""
import json
import logging
from pathlib import Path

from docker.errors import APIError, NotFound
from docker.models.containers import Container
from fastapi import HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from . import containers, progress, services, shared
from .db import give_back
from .labs import Chapter, LabConfig
from .models import User, Workspace, utcnow

log = logging.getLogger(__name__)

OUTPUT_TAIL_CHARS = 2000


class SetupResult(BaseModel):
    ran: bool  # this call ran the script
    setup_done: bool
    started_at: str | None  # ISO, UTC; incident countdowns start here


def _stopped_meanwhile(ws: Workspace, name: str, box: Container | None) -> bool:
    """The learner pressed Stop or Reset while the setup ran: that ended it, not a fault of the chapter. Asked under the
    machine's lock, so a reset that is still under way is over before the answer."""
    try:
        with shared.lock(ws.container_name):
            now = containers.client().containers.get(name)
    except (NotFound, shared.Busy):
        return True
    return now.status != "running" or (box is not None and now.id != box.id)


STOPPED = "The machine was stopped or reset while this chapter prepared itself. Try again when it runs."


def exec_setup(lab: LabConfig, ws: Workspace, chapter: Chapter) -> None:
    """Run the chapter's setup command (as root, or as the learner) in its target container. Raises HTTPException on failure."""
    assert chapter.setup
    name = ws.container_name
    if chapter.setup_target != "workspace":
        svc = next(s for s in lab.services if s.name == chapter.setup_target)
        name = services.service_container_name(ws, svc)
    if chapter.setup_target == "workspace" and containers.sysbox(lab) and not containers.wait_machine_ready(name):
        raise HTTPException(503, "Your machine's Docker is still starting. Try again in a moment.")
    box = None
    try:
        user = containers.exec_user(lab) if chapter.setup_user == "learner" else "0"
        # A root setup in a Sysbox machine must not use the learner's HOME: docker run as root there would leave
        # root-owned files in ~/.docker (buildx state), and the learner's own builds would then be refused.
        env = {"HOME": "/root"} if user == "0" and containers.sysbox(lab) else None
        box = containers.client().containers.get(name)
        result = box.exec_run(chapter.setup, user=user, environment=env)
    except APIError as e:
        if _stopped_meanwhile(ws, name, box):
            raise HTTPException(409, STOPPED)
        raise HTTPException(500, f"Could not run the chapter setup: {e.explanation or e}")
    if _stopped_meanwhile(ws, name, box):  # also when it went well: the fresh machine must prepare itself again
        raise HTTPException(409, STOPPED)
    if result.exit_code != 0:
        output = result.output.decode("utf-8", errors="replace")[-OUTPUT_TAIL_CHARS:]
        log.warning("Setup failed in %s for chapter %s:\n%s", name, chapter.id, output)
        raise HTTPException(500, f"The chapter setup failed (exit {result.exit_code}). Try Reset lab.\n{output}")


def _in_place_path(ws: Workspace) -> Path:
    """setup_scope lab: which chapter's setup the shared system holds now (a mark next to the workspace folder)."""
    return Path(f"{ws.volume_path}.setup-chapter")


def chapter_in_place(ws: Workspace) -> str | None:
    try:
        return _in_place_path(ws).read_text().strip() or None
    except OSError:
        return None


def machine_start(lab: LabConfig, ws: Workspace, chapter: Chapter) -> str:
    """When the container a chapter's setup runs in was last started."""
    name = ws.container_name
    if chapter.setup_target != "workspace":
        name = services.service_container_name(ws, next(s for s in lab.services if s.name == chapter.setup_target))
    return containers.client().containers.get(name).attrs["State"]["StartedAt"]


def _starts_path(ws: Workspace) -> Path:
    """setup_every_start: the machine's start time when each chapter's setup last ran (next to the workspace folder)."""
    return Path(f"{ws.volume_path}.setup-starts")


def _noted_starts(ws: Workspace) -> dict[str, str]:
    try:
        return json.loads(_starts_path(ws).read_text())
    except (OSError, ValueError):
        return {}


def run_setup(session: Session, user: User, lab: LabConfig, chapter_id: str) -> SetupResult:
    assert user.id is not None
    chapter = lab.chapter(chapter_id)
    ws = containers.ensure_workspace(session, user, lab, chapter_id)  # machine and this chapter's services up and ready
    cp = progress.chapter_progress(session, user.id, lab.id, chapter_id)
    ran = False
    give_back(session)
    with shared.lock(f"{ws.container_name}:setup"):
        session.refresh(cp)
        # A shared system (setup_scope lab) holds one chapter at a time: coming back to a chapter sets it up again.
        back = lab.setup_scope == "lab" and cp.setup_done and chapter_in_place(ws) != chapter_id
        # What a setup keeps running ended with the machine if that was stopped since (a break, the next day).
        start = machine_start(lab, ws, chapter) if chapter.setup and chapter.setup_every_start else ""
        ended = bool(start) and cp.setup_done and _noted_starts(ws).get(chapter_id) != start
        if chapter.setup and (not cp.setup_done or back or ended):
            give_back(session)  # a setup may take a minute
            exec_setup(lab, ws, chapter)
            if lab.setup_scope == "lab":
                try:
                    _in_place_path(ws).write_text(chapter_id)
                except OSError:
                    log.warning("Could not note the chapter in place for %s", ws.container_name)
            if start:
                try:
                    _starts_path(ws).write_text(json.dumps(_noted_starts(ws) | {chapter_id: start}))
                except OSError:
                    log.warning("Could not note the machine's start for %s", ws.container_name)
            cp.setup_done = True
            ran = True
            log.info("Setup done user=%s lab=%s chapter=%s", user.id, lab.id, chapter_id)
        if cp.started_at is None:
            cp.started_at = utcnow()
        session.add(cp)
        session.commit()
    return SetupResult(ran=ran, setup_done=cp.setup_done or not chapter.setup, started_at=cp.started_at.isoformat() + "Z")

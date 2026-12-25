"""ALL docker logic lives here. Every function is blocking: call it via asyncio.to_thread."""
import copy
import difflib
import errno
import filecmp
import hashlib
import io
import itertools
import json
import logging
import os
import re
import shutil
import shlex
import socket
import subprocess
import tarfile
import tempfile
import time
import uuid
from collections.abc import Callable
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

import docker
from docker.errors import APIError, NotFound
from docker.models.containers import Container
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from . import ide, services, shared, workspace_files
from .config import get_settings
from .db import give_back
from .labs import LabConfig, get_lab
from .models import ChapterProgress, TaskProgress, User, Workspace, utcnow

log = logging.getLogger(__name__)

LEARNER_USER = f"{workspace_files.LEARNER_UID}:{workspace_files.LEARNER_GID}"
TOUCH_MIN_SECONDS = 30

Status = Literal["running", "stopped", "missing"]

# One lock per container name so a page load and a terminal connect cannot both create it, even when
# they reach different workers (shared.lock lives in Redis when REDIS_URL is set).


@lru_cache
def client() -> docker.DockerClient:
    return docker.from_env()


def docker_ok() -> bool:
    try:
        return bool(client().ping())
    except Exception:
        return False


def instance_tag() -> str:
    """"prod-" when this LabBox has an INSTANCE name, else "" (container and network names of before)."""
    name = get_settings().INSTANCE
    return f"{name}-" if name else ""


def container_name(user_id: int, lab_id: str) -> str:
    return f"lab-{instance_tag()}u{user_id}-{lab_id}"


def instance_labels() -> dict[str, str]:
    name = get_settings().INSTANCE
    return {"labbox.instance": name} if name else {}


def labels(kind: Literal["workspace", "check", "service", "network"], user_id: int, lab_id: str) -> dict[str, str]:
    return {"labbox": "true", "labbox.kind": kind, "labbox.user": str(user_id), "labbox.lab": lab_id, **instance_labels()}


def label_filter(*extra: str) -> list[str]:
    """Docker label filters for this instance's objects (a named instance filters on its own label)."""
    name = get_settings().INSTANCE
    return ["labbox=true", *extra, *([f"labbox.instance={name}"] if name else [])]


def mine(objs: list) -> list:
    """Only this instance's containers or networks: an unnamed instance skips every named one's (Docker cannot
    filter on a missing label)."""
    name = get_settings().INSTANCE
    return [o for o in objs if ((o.attrs.get("Config") or {}).get("Labels") or o.attrs.get("Labels") or {}).get("labbox.instance", "") == name]


def megabytes(size: str) -> int:
    """'512m' -> 512, '2g' -> 2048 (Docker sizes as lab.yaml writes them)."""
    v = size.strip().lower()
    return int(float(v[:-1]) * 1024) if v.endswith("g") else int(float(v.rstrip("m")))


def sysbox(lab: LabConfig) -> bool:
    return lab.runtime == "sysbox"


def exec_user(lab: LabConfig) -> str:
    """Who terminals, VS Code, setups and test-lab run as. "1000:1000" names the group, and then Docker drops the
    user's other groups; a Sysbox machine's learner needs theirs (docker), so there it is the plain uid."""
    return str(workspace_files.LEARNER_UID) if sysbox(lab) else LEARNER_USER


def security_options(lab: LabConfig) -> dict:
    """Limits shared by workspace and check containers.

    A Sysbox machine (Docker and Kubernetes labs) starts as root so its start command can run dockerd: Sysbox maps
    that root to an unprivileged host user (user namespaces), so it keeps its capabilities inside the machine only.
    Terminals, VS Code and every exec still run as the learner (who is in the machine's docker group)."""
    if sysbox(lab):
        return dict(
            user="root",
            nano_cpus=int(lab.resources.cpus * 1e9),
            mem_limit=lab.resources.memory,
            memswap_limit=lab.resources.memory,
            security_opt=["no-new-privileges:true"],
            runtime=get_settings().SYSBOX_RUNTIME,
        )
    return dict(
        user=LEARNER_USER,
        nano_cpus=int(lab.resources.cpus * 1e9),
        mem_limit=lab.resources.memory,
        memswap_limit=lab.resources.memory,  # no swap
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],
        runtime=get_settings().CONTAINER_RUNTIME or None,
    )


# ---------- workspace rows and host folders ----------


def get_workspace(session: Session, user: User, lab: LabConfig, chapter_id: str | None = None) -> Workspace:
    """Get or create the Workspace row, its host folder, and seed starter files once. With chapter_id (the chapter
    the learner just opened), that chapter's starter folder and every earlier one are added if missing (plan A)."""
    assert user.id is not None
    upto = max(reached(session, user.id, lab), lab.chapter_index(chapter_id) if chapter_id else -1, 0)
    ws = session.exec(select(Workspace).where(Workspace.user_id == user.id, Workspace.lab_id == lab.id)).first()
    if ws is None:
        folder = get_settings().VOLUMES_DIR / f"u{user.id}" / lab.id
        ws = Workspace(
            user_id=user.id, lab_id=lab.id, container_name=container_name(user.id, lab.id), volume_path=str(folder)
        )
        session.add(ws)
        try:
            session.commit()
        except IntegrityError:
            # Another request created it at the same moment.
            session.rollback()
            return get_workspace(session, user, lab)
        session.refresh(ws)
    folder = Path(ws.volume_path)
    if not folder.is_dir():
        folder.mkdir(parents=True, exist_ok=True)
        workspace_files.chown(folder.parent)
        workspace_files.chown(folder)
    if not ws.seeded:
        # Two first requests (often on different workers) both see "not seeded": one copies, the other
        # waits and then finds it done.
        with shared.lock(f"{ws.container_name}:seed"):
            session.refresh(ws)
            if not ws.seeded:
                seed(lab, folder, upto)
                ws.seeded = True
                session.add(ws)
                session.commit()
    else:
        follow_renames(lab, ws)
        top_up(lab, ws, upto)
        refresh_untouched(lab, ws)
    return ws


def reached(session: Session, user_id: int, lab: LabConfig) -> int:
    """The furthest chapter (0-based index) this learner has opened or passed a task in; 0 for a new learner."""
    ids = set(session.exec(select(ChapterProgress.chapter_id).where(ChapterProgress.user_id == user_id, ChapterProgress.lab_id == lab.id)).all())
    ids |= set(session.exec(select(TaskProgress.chapter_id).where(TaskProgress.user_id == user_id, TaskProgress.lab_id == lab.id)).all())
    return max((lab.chapter_index(c) for c in ids), default=0)


def seed(lab: LabConfig, folder: Path, upto: int | None = None) -> None:
    """Copy starter/ (never tests/) into the workspace folder: everything, or for a lab that reveals its chapter
    folders one at a time, the shared files and the folders of chapters 0..upto."""
    files = visible_files(lab, upto)
    if lab.starter_dir.is_dir():
        if len(files) == len(starter_files(lab)):
            shutil.copytree(lab.starter_dir, folder, dirs_exist_ok=True, symlinks=True)
        else:
            for rel in files:
                dst = folder / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(lab.starter_dir / rel, dst, follow_symlinks=False)
    workspace_files.chown_tree(folder)
    _write_record(folder, files)
    _mark_tidied(folder)  # made under plan A: nothing to put away later
    _mark_edition(folder, edition(lab))
    _kept_path(folder).unlink(missing_ok=True)
    log.info("Seeded %s with %d starter files of %s", folder, len(files), lab.id)


def visible_files(lab: LabConfig, upto: int | None) -> tuple[str, ...]:
    """The starter files a learner who has reached chapter `upto` (0-based) should have. None means all."""
    files = starter_files(lab)
    if upto is None:
        return files
    folders = lab.chapter_folders()
    if not folders:
        return files
    return tuple(f for f in files if folders.get(Path(f).parts[0], -1) <= upto)


# ---------- new starter files for labs that grow ----------
# A lab that gains chapters gains starter files (chapter 2's numbers_text.py...). Learners who opened the
# lab before only got the old ones. top_up copies the starter files they never received: never over
# their own files, and never again once received (a file they deleted stays deleted). The record of
# what each learner received lives next to their folder, outside /workspace.


@lru_cache(maxsize=256)
def _starter_files_cached(starter_dir: str) -> tuple[str, ...]:
    root = Path(starter_dir)
    if not root.is_dir():
        return ()
    return tuple(sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() or p.is_symlink()))


def starter_files(lab: LabConfig) -> tuple[str, ...]:
    """The lab's starter files, as paths relative to starter/ (labs load at startup, so this is cached)."""
    return _starter_files_cached(str(lab.starter_dir))


def _record_path(folder: Path) -> Path:
    return Path(f"{folder}.starter.json")


def _write_record(folder: Path, files) -> None:
    _record_path(folder).write_text(json.dumps(sorted(files)), encoding="utf-8")


def _read_record(folder: Path) -> set[str] | None:
    try:
        return set(json.loads(_record_path(folder).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None  # a workspace from before the record existed


def follow_renames(lab: LabConfig, ws: Workspace) -> list[str]:
    """A release may give a chapter's folder another name (folder_was in lab.yaml: a chapter that joined the course later moved
    all numbers behind it). The learner's own folder gets the new name too, with everything in it, before a starter copy could
    take that place. Returns the old names that moved."""
    names = {old: c.folder or c.id for c in lab.chapters for old in c.folder_was}
    folder = Path(ws.volume_path)
    if not names or not (any((folder / old).is_dir() for old in names) or any(f.split("/")[0] in names for f in _read_record(folder) or ())):
        return []
    moved: list[str] = []
    with shared.lock(f"{ws.container_name}:seed"):
        for old, new in names.items():
            a, b = folder / old, folder / new
            if a.is_symlink() or not a.is_dir() or b.exists() or b.is_symlink():
                continue  # both names are there: each stays as the learner made it
            try:
                a.rename(b)
                moved.append(old)
            except OSError as e:
                log.warning("Could not rename %s in %s: %s", old, folder, e)
        known = _read_record(folder)
        if known is not None:  # also what they deleted: it stays deleted under the new name
            _write_record(folder, {"/".join([names.get(f.split("/")[0], f.split("/")[0]), *f.split("/")[1:]]) for f in known})
    if moved:
        log.info("Renamed %d chapter folders of %s in %s: %s", len(moved), lab.id, folder, ", ".join(moved))
    return moved


def top_up(lab: LabConfig, ws: Workspace, upto: int | None = None) -> list[str]:
    """Copy starter files this learner never received (for a lab that reveals chapter folders, only those of
    chapters 0..upto). Returns the files copied."""
    folder = Path(ws.volume_path)
    files = visible_files(lab, upto)
    known = _read_record(folder)
    # A workspace from before plan A holds every chapter's folder: tidy it once (see put_away).
    old = known is not None and upto is not None and not known.issubset(files) and not _tidied(folder)
    if known is not None and known.issuperset(files) and not old:
        return []  # the usual case: one small file read
    added: list[str] = []
    later: set[str] = set()  # no room on the disk just now: the next visit tries again
    with shared.lock(f"{ws.container_name}:seed"):
        known = _read_record(folder) or set()
        if upto is not None and not _tidied(folder):
            known -= put_away(lab, folder, upto, known)
        root = folder.resolve()
        for rel in files:
            if rel in known:
                continue
            dst = folder / rel
            try:
                if dst.exists() or dst.is_symlink():
                    continue  # the learner's own file with that name wins
                parent = dst.parent
                # Never follow a link the learner made out of their folder.
                if parent.exists() and not parent.resolve().is_relative_to(root):
                    log.warning("Not topping up %s in %s: its folder leads outside the workspace", rel, folder)
                    continue
                parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(lab.starter_dir / rel, dst, follow_symlinks=False)
                workspace_files.chown(dst)
                for d in dst.relative_to(folder).parents:
                    if str(d) != ".":
                        workspace_files.chown(folder / d)
            except OSError as e:  # a folder they closed with chmod, or a file where the folder should be: it stays as they made it
                log.warning("Not topping up %s in %s: %s", rel, folder, e)
                if e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EIO):
                    later.add(rel)
                continue
            added.append(rel)
        _write_record(folder, (known | set(files)) - later)
    if added:
        log.info("Topped up %s with new starter files of %s: %s", folder, lab.id, ", ".join(added))
    return added


def put_away(lab: LabConfig, folder: Path, upto: int, known: set[str]) -> set[str]:
    """Once per workspace from before plan A (owner, 27 November: "why are you still showing me all the folders in
    chapter 1?"): remove each folder of a chapter after `upto` that is still exactly the starter copy (nothing added,
    nothing changed). It comes back, the same, when the learner reaches that chapter. A folder with any of the
    learner's own work stays. Runs once (new workspaces are marked when seeded), so a folder brought in by opening a
    chapter is never taken away again. Returns the files removed from the record."""
    removed: set[str] = set()
    for name, i in sorted(lab.chapter_folders().items()):
        mine = {f for f in known if Path(f).parts[0] == name}
        if i <= upto or not mine:
            continue
        d = folder / name
        if d.is_symlink() or not d.is_dir():
            removed |= mine  # the learner removed or replaced it; let it come back when reached
        elif _same_as_starter(lab, d, name):
            shutil.rmtree(d, ignore_errors=True)  # what they closed with chmod stays
            removed |= mine
            log.info("Put away %s/%s until the learner reaches it", folder, name)
    _mark_tidied(folder)
    return removed


def _same_as_starter(lab: LabConfig, d: Path, name: str) -> bool:
    """True when folder d holds exactly the starter's files for `name`, byte for byte, and nothing else."""
    want = {f for f in starter_files(lab) if Path(f).parts[0] == name}
    have: set[str] = set()
    try:
        for p in d.rglob("*"):
            if p.is_symlink():
                return False
            if p.is_file():
                have.add(str(Path(name) / p.relative_to(d)))
            elif not p.is_dir():
                return False
        return have == want and all(filecmp.cmp(lab.starter_dir / f, d.parent / f, shallow=False) for f in want)
    except OSError:  # a file or folder they closed with chmod is their work too
        return False


def _tidied_path(folder: Path) -> Path:
    return Path(f"{folder}.tidied")


def _tidied(folder: Path) -> bool:
    return _tidied_path(folder).exists()


def _mark_tidied(folder: Path) -> None:
    try:
        _tidied_path(folder).touch()
    except OSError:
        pass


# ---------- a new release of a course the learner already started ----------
# A release can change starter files (a pom.xml on a newer Spring Boot) together with the lab's image. A learner who
# got the old files would then build against libraries the new image does not have. So each file that is still exactly
# as some earlier release gave it is replaced by today's; a file the learner changed in any way stays theirs.
# What earlier releases gave is listed in labs/.starter-history.json (scripts/labbox starter-history, run by every
# release from the repository's history).
# Build files are the exception (a task lets the learner add a library to pom.xml): with the old versions in it such a
# project cannot be built in the new image, which has no internet. The learner keeps every line of their own, and the
# lines that the release changed are merged into it. Where both changed the same place, the file stays as it is.

HISTORY_FILE = ".starter-history.json"
HISTORY_TEXTS = "_texts"  # in that file: the old build files themselves, by their id
BUILD_FILES = {"pom.xml", "package.json", "Cargo.toml", "go.mod", "requirements.txt"}


def file_id(data: bytes) -> str:
    """Git's own id for a file with this content (its blob id): the history file is made from Git's log."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


@lru_cache(maxsize=256)
def _edition_cached(starter_dir: str) -> str:
    h = hashlib.sha256()
    for rel in _starter_files_cached(starter_dir):
        p = Path(starter_dir) / rel
        h.update(f"{rel} {file_id(p.read_bytes()) if p.is_file() and not p.is_symlink() else '-'}\n".encode())
    return h.hexdigest()[:16]


def edition(lab: LabConfig) -> str:
    """One short name for the lab's starter files as they are now (labs load at startup, so this is cached)."""
    return _edition_cached(str(lab.starter_dir))


def with_todays_versions(mine: bytes, earlier: list[str], new: bytes) -> bytes | None:
    """The learner's own build file with the lines a release changed, or None when that is not possible."""
    if not earlier or len(mine) > 200_000:
        return None
    lines = mine.decode("utf-8", "replace").splitlines()
    base = max(earlier, key=lambda t: difflib.SequenceMatcher(None, t.splitlines(), lines, autojunk=False).ratio())
    try:
        with tempfile.TemporaryDirectory(prefix="labbox-merge-") as tmp:
            for name, data in (("mine", mine), ("base", base.encode()), ("new", new)):
                (Path(tmp) / name).write_bytes(data)
            done = subprocess.run(["git", "merge-file", "-p", "-q", "mine", "base", "new"], cwd=tmp, capture_output=True, timeout=10,
                                  env={"PATH": os.environ.get("PATH", ""), "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None  # else: how many places both have changed


@lru_cache(maxsize=4)
def _history_cached(path: str) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}  # development, or a release without it: nothing is replaced


def _mark_edition(folder: Path, name: str) -> None:
    try:
        Path(f"{folder}.edition").write_text(name, encoding="utf-8")
    except OSError:
        pass


def _kept_path(folder: Path) -> Path:
    return Path(f"{folder}.kept.json")


def kept_back(folder: Path) -> dict[str, list[str]]:
    """The chapter folders in which a release left files of before, because the learner's own work is there with them
    (refresh_untouched), and those files. The lab page offers today's ones (fresh_chapter)."""
    try:
        return json.loads(_kept_path(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_TEST_FILE = re.compile(r"/src/test/|/tests?/|/test_[^/]+\.py$|_test\.(go|py)$|\.(test|spec)\.[jt]sx?$")


def refresh_untouched(lab: LabConfig, ws: Workspace) -> list[str]:
    """Bring the starter files this learner never changed to today's version, and the versions in their build files too
    (once per release of the lab's files). Returns the files that changed.

    A chapter with work of the learner in it keeps all its sources: some of today beside theirs of before do not always fit
    together (finished Java projects of MCP in production did not compile any more, with the error in a file that the learner
    had never touched). Only its build file moves on, because the new image has no old versions. Their own tests hold nothing
    back: tests depend on the sources, not the other way round, and a Check may put a faulty source of today beside them."""
    folder, now = Path(ws.volume_path), edition(lab)
    mark = Path(f"{folder}.edition")
    try:
        if mark.read_text(encoding="utf-8") == now:
            return []  # the usual case: one small file read
    except OSError:
        pass
    every = _history_cached(str(Path(lab.starter_dir).parent.parent / HISTORY_FILE))
    history, texts = every.get(lab.id, {}), every.get(HISTORY_TEXTS, {})
    fresh: list[str] = []
    with shared.lock(f"{ws.container_name}:seed"):
        root = folder.resolve()
        behind: list[tuple[str, bool]] = []  # the files that differ from today's, and whether the learner left them alone
        for rel in starter_files(lab) if history else ():
            dst, src = folder / rel, lab.starter_dir / rel
            try:
                if dst.is_symlink() or not dst.is_file() or src.is_symlink() or not dst.parent.resolve().is_relative_to(root):
                    continue  # never through a link the learner made out of their folder
                mine = dst.read_bytes()
                if mine != src.read_bytes():
                    behind.append((rel, file_id(mine) in history.get(rel, ())))  # a file without a history: no release ever changed it, they did
            except OSError as e:  # closed with chmod: theirs. One such file must not keep them out of the lab.
                log.warning("Left %s in %s as it is: %s", rel, folder, e)
                behind.append((rel, False))
        own = {rel.split("/")[0] for rel, untouched in behind if not untouched and "/" in rel and Path(rel).name not in BUILD_FILES and not _TEST_FILE.search(rel)}
        kept: dict[str, list[str]] = {}
        for rel, untouched in behind:
            dst, src, build = folder / rel, lab.starter_dir / rel, Path(rel).name in BUILD_FILES
            if untouched and not build and rel.split("/")[0] in own:
                kept.setdefault(rel.split("/")[0], []).append(rel)
            try:
                if untouched and (build or rel.split("/")[0] not in own):
                    shutil.copy2(src, dst)
                elif build:
                    mine = dst.read_bytes()
                    merged = with_todays_versions(mine, [texts[i] for i in history.get(rel, ()) if i in texts], src.read_bytes())
                    if merged is None or merged == mine:
                        continue
                    dst.write_bytes(merged)
                else:
                    continue
            except OSError as e:
                log.warning("Left %s in %s as it is: %s", rel, folder, e)
                continue
            workspace_files.chown(dst)
            fresh.append(rel)
        if kept or kept_back(folder):
            _kept_path(folder).write_text(json.dumps(kept), encoding="utf-8")
        _mark_edition(folder, now)
    if fresh:
        log.info("Brought %d starter files of %s in %s to today's version: %s", len(fresh), lab.id, folder, ", ".join(fresh))
    return fresh


BEFORE = "before"  # in the learner's folder: chapters they began again, each as it was


def fresh_chapter(lab: LabConfig, ws: Workspace, name: str) -> str | None:
    """Today's starter files for one chapter folder. The learner's own folder moves to before/<name>, with everything in it;
    nothing is deleted. Returns where it is now (None: there was none)."""
    folder = Path(ws.volume_path)
    files = [f for f in starter_files(lab) if Path(f).parts[0] == name and len(Path(f).parts) > 1]
    if not files:
        raise HTTPException(404, "This chapter has no files to start again with.")
    moved: str | None = None
    with shared.lock(f"{ws.container_name}:seed"):
        mine, shelf = folder / name, folder / BEFORE
        try:
            if mine.is_symlink() or mine.exists():
                if shelf.is_symlink() or (shelf.exists() and not shelf.is_dir()):
                    raise HTTPException(409, f"Your lab has a file called {BEFORE}. Give it another name first: your folder should move there.")
                shelf.mkdir(exist_ok=True)
                workspace_files.chown(shelf)
                to = next(p for p in (shelf / (name if n == 1 else f"{name}-{n}") for n in itertools.count(1)) if not (p.exists() or p.is_symlink()))
                mine.rename(to)
                moved = str(to.relative_to(folder))
            for rel in files:
                dst = folder / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(lab.starter_dir / rel, dst, follow_symlinks=False)
        except OSError as e:
            log.warning("Could not start %s again in %s: %s", name, folder, e)
            raise HTTPException(409, "Your folder could not be moved. Is one of its files closed with chmod, or is your disk space used up?") from e
        workspace_files.chown_tree(mine)
        _write_record(folder, (_read_record(folder) or set()) | set(files))
        if name in (kept := kept_back(folder)):
            del kept[name]
            _kept_path(folder).write_text(json.dumps(kept), encoding="utf-8")
    log.info("Chapter folder %s of %s in %s begins again; the old one is %s", name, lab.id, folder, moved)
    return moved


def touch(session: Session, ws: Workspace, force: bool = True) -> None:
    now = utcnow()
    if not force and (now - ws.last_active_at).total_seconds() < TOUCH_MIN_SECONDS:
        return
    ws.last_active_at = now
    session.add(ws)
    give_back(session)


# ---------- containers ----------


def _get(name: str) -> Container | None:
    try:
        return client().containers.get(name)
    except NotFound:
        return None


def container_status(name: str) -> Status:
    c = _get(name)
    if c is None:
        return "missing"
    return "running" if c.status == "running" else "stopped"


def _network_args(lab: LabConfig, ws: Workspace) -> dict:
    """network: lab (or none with services) joins only the private lab network; bridge keeps the
    normal Docker network and gets the lab network added after start (see _create)."""
    if lab.uses_lab_network and lab.workspace.network in ("lab", "none"):
        return dict(network=services.network_name(ws), networking_config=services.networking_config(ws, services.WORKSPACE_ALIAS))
    return dict(network_mode=lab.workspace.network)


def _ide_memory(lab: LabConfig) -> dict:
    """VS Code runs inside the machine, so the machine gets room for it on top of the lab's own limit."""
    if not ide.for_lab(lab):
        return {}
    mb = megabytes(lab.resources.memory) + get_settings().IDE_EXTRA_MEMORY_MB
    return {"mem_limit": f"{mb}m", "memswap_limit": f"{mb}m"}


def llm_env(lab: LabConfig, ws: Workspace) -> dict[str, str]:
    """What an llm.enabled lab gets: the gateway's address and a key that only works there, for this
    user and lab. The real provider keys never enter a container."""
    if not lab.llm.enabled:
        return {}
    from .llm_gateway import create_lab_token

    base = f"http://{services.GATEWAY_ALIAS}:{get_settings().LLM_GATEWAY_PORT}"
    token = create_lab_token(ws.user_id, lab.id)
    return {
        "LABBOX_GATEWAY": base,
        "OPENAI_BASE_URL": f"{base}/llm/v1",
        "OPENAI_API_KEY": token,
        "ANTHROPIC_BASE_URL": f"{base}/llm/anthropic",
        "ANTHROPIC_API_KEY": token,
    }


def machine_env(lab: LabConfig, ws: Workspace | None) -> dict[str, str]:
    """What a lab machine's programs find in their environment. PAGER: psql, git and others send long output to `less`,
    which fills the small terminal panel, waits at ":" and swallows what the learner types next (24 December). A lab that
    teaches the pager sets PAGER: less in its workspace.env."""
    return {"PAGER": "cat", **lab.workspace.env, **(llm_env(lab, ws) if ws else {}), **services.proxy_env(lab),
            "HOME": "/home/learner", "TERM": "xterm-256color"}


def _create(lab: LabConfig, ws: Workspace) -> Container:
    mount = lab.workspace.mount_path
    c = client().containers.run(
        image=lab.image,
        name=ws.container_name,
        detach=True,
        labels=labels("workspace", ws.user_id, lab.id),
        hostname=lab.id,
        working_dir=mount,
        volumes={ws.volume_path: {"bind": mount, "mode": "rw"}, **ide.mounts(lab)},
        pids_limit=lab.resources.pids_limit,  # stops fork bombs
        **_network_args(lab, ws),
        tty=True,
        stdin_open=True,
        command=None if sysbox(lab) else ["sleep", "infinity"],  # a Sysbox image starts its own Docker first
        init=True,  # tini as PID 1: stops in milliseconds (sleep ignores SIGTERM as PID 1) and reaps zombies
        environment=machine_env(lab, ws),
        **{**security_options(lab), **_ide_memory(lab)},
    )
    if lab.uses_lab_network and lab.workspace.network == "bridge":
        services.attach(c, ws, services.WORKSPACE_ALIAS)
    log.info("Created container %s from %s", ws.container_name, lab.image)
    return c


def services_upto(session: Session, user: User, lab: LabConfig, chapter_id: str | None = None) -> int | None:
    """How far the learner got, for labs whose services start at a later chapter (from_chapter); None: start them all."""
    if not lab.gated_services:
        return None
    assert user.id is not None
    return max(reached(session, user.id, lab), lab.chapter_index(chapter_id) if chapter_id else 0)


def ensure_workspace(session: Session, user: User, lab: LabConfig, chapter_id: str | None = None,
                     rebuild: bool = True) -> Workspace:
    """Make sure the user's container for this lab exists and is running. chapter_id: the chapter being set up or
    checked, so a service that starts at that chapter (from_chapter) is up for it. rebuild=False (Check): what runs is
    judged as it is, even if a release has just changed the lab's image; it is rebuilt when the lab is opened next."""
    ws = get_workspace(session, user, lab)
    upto = services_upto(session, user, lab, chapter_id)
    if container_status(ws.container_name) != "running":
        # Safety limits (Phase H5) before anything starts: disk, the lab's databases, running labs.
        from . import limits

        assert user.id is not None
        limits.check_server_memory()  # first: refused here, nothing of theirs is stopped or changed
        limits.check_disk(user.id, fresh=True)
        limits.check_service_data(lab, ws)
        limits.make_room(session, user.id, lab)
    give_back(session)  # from here on it waits: for the learner's other requests, then for Docker
    with shared.lock(ws.container_name):
        # Touch under the lock so the reaper's re-check sees this visit and does not stop us.
        touch(session, ws)
        c = _get(ws.container_name)
        try:
            def forget() -> None:
                _setups_again(session, ws)

            # Services first, so the database already answers when the learner's code starts.
            if lab.uses_lab_network:
                services.ensure_services(lab, ws, upto, rebuild, forget)
            may = c is not None and (rebuild or c.status != "running")  # a machine somebody works on is not rebuilt under them
            if may and _on_old_image(c, lab):
                _recreate(c, lab, ws, f"from {lab.image}", upto, forget)
            elif may and _on_old_network(c, lab):
                # The lab moved to its private network (item 5, 5 December: no open internet; package registries
                # through the proxy): a machine built on Docker's network is rebuilt once on the private one.
                _recreate(c, lab, ws, "on its private network", upto, forget)
            elif may and not ide.for_lab(lab) and _has_ide(c):
                # The lab dropped VS Code (`ide: false`): a machine built with it keeps its mount, its extra memory
                # and (labs without a network) the private network, so it is rebuilt once without them.
                _recreate(c, lab, ws, "without VS Code", upto, forget)
            elif c is None:
                if sysbox(lab):
                    forget()  # an earlier machine, and the Docker or cluster in it, was removed from outside (a prune on the server)
                _create(lab, ws)
            elif c.status != "running":
                _start(c, lab)
                log.info("Started container %s", ws.container_name)
                from . import limits

                limits.clear_reason(ws.container_name)  # running again: the old "why it stopped" is history
            _put_home_back(ws)
        except docker.errors.ImageNotFound:
            raise HTTPException(500, f"Lab image {lab.image} is not built. Run scripts/build_lab_images.sh")
        except APIError as e:
            log.exception("Could not start %s", ws.container_name)
            raise HTTPException(500, f"Could not start your machine: {e.explanation or e}")
    return ws


def _setups_again(session: Session, ws: Workspace) -> None:
    """A service (or a machine with a Docker of its own) is about to be built anew for a new release: what the chapters' setups
    had put there goes, so each runs again when its chapter is opened next. Said before the old one is removed: if anything
    fails after that, the next visit still knows it. Passed tasks and timers stay. Not for a machine that only gets a new
    image: its setups build files in /workspace (a Git repository), which are the learner's now."""
    for cp in session.exec(select(ChapterProgress).where(
            ChapterProgress.user_id == ws.user_id, ChapterProgress.lab_id == ws.lab_id, ChapterProgress.setup_done)).all():
        cp.setup_done = False
        session.add(cp)
    give_back(session)


def chapter_services(session: Session, user: User, lab: LabConfig, chapter_id: str) -> None:
    """The learner opened a chapter while the machine runs: a service that starts at this chapter starts now."""
    if not lab.gated_services:
        return
    ws = get_workspace(session, user, lab)
    upto = services_upto(session, user, lab, chapter_id)
    give_back(session)
    if container_status(ws.container_name) != "running" or services.all_running(lab, ws, upto):
        return  # it starts with the machine, or is already up
    with shared.lock(ws.container_name):
        services.ensure_services(lab, ws, upto, forget=lambda: _setups_again(session, ws))


# What Docker answers when a Sysbox machine takes longer to end than Docker waits: it goes on ending, and a few seconds later
# all is well.
STILL_ENDING = ("did not receive an exit event", "is already in progress")


def _until_ended(name: str, action: Callable[[], None]) -> None:
    """Stop or remove a machine. A busy computer needs more time than Docker allows a machine with a Docker of its own
    (seen in 2 of 30 resets): ask again a little later, instead of showing the learner an error."""
    for wait in (2, 4, 8, 0):
        try:
            return action()
        except NotFound:
            return
        except APIError as e:
            if not wait or not any(s in str(e) for s in STILL_ENDING):
                raise
            log.warning("%s is still ending: %s", name, e)
            time.sleep(wait)


def remove_machine(c: Container) -> None:
    _until_ended(c.name, lambda: services.remove_for_good(c))


def _start(c: Container, lab: LabConfig) -> None:
    """A Sysbox machine that was stopped a moment ago may refuse to start: Sysbox still copies the files of its Docker back
    (seen in 1 of 9 tries). A few seconds later it starts."""
    for wait in (3, 6, 0) if sysbox(lab) else (0,):
        try:
            return c.start()
        except APIError as e:
            if not wait:
                raise
            log.warning("%s does not start yet: %s", c.name, e)
            time.sleep(wait)


def stop_workspace(name: str) -> None:
    c = _get(name)
    if c is not None and c.status == "running":
        _until_ended(name, lambda: c.stop(timeout=5))
        log.info("Stopped container %s", name)


def stop_group(session: Session, user: User, lab: LabConfig) -> str:
    """Stop the workspace and its services together. Returns the workspace container name."""
    from . import limits

    ws = get_workspace(session, user, lab)
    give_back(session)
    with shared.lock(ws.container_name):
        stop_workspace(ws.container_name)
        services.stop_services(lab, ws)
    limits.clear_reason(ws.container_name)  # the learner stopped it: no limit to explain
    return ws.container_name


def _on_old_image(c: Container, lab: LabConfig) -> bool:
    """A release gave the lab a new image tag: the lessons and Check speak of its programs and libraries, so a machine
    from the old image is rebuilt once."""
    return (c.attrs.get("Config") or {}).get("Image") != lab.image


def _on_old_network(c: Container, lab: LabConfig) -> bool:
    """Built on Docker's own network, while the lab now wants only its private network (or the other way round for the
    package proxy's settings)."""
    mode = (c.attrs.get("HostConfig") or {}).get("NetworkMode", "")
    if lab.workspace.network == "lab" and mode in ("bridge", "default"):
        return True
    env = (c.attrs.get("Config") or {}).get("Env") or []
    has_proxy = any(e.startswith("HTTPS_PROXY=") for e in env)
    return bool(lab.workspace.packages) != has_proxy


def _has_ide(c: Container) -> bool:
    return any(m.get("Destination") == ide.MOUNT for m in c.attrs.get("Mounts", []))


def _recreate(c: Container, lab: LabConfig, ws: Workspace, why: str, upto: int | None = None,
              forget: Callable[[], None] | None = None) -> None:
    """Replace a machine built for another setup (called under the machine's lock). /workspace lives on the host
    and what the learner changed in their home folder is copied across, so nothing of theirs is lost. forget: called
    before anything goes that chapter setups had made."""
    home = None
    try:
        if c.status != "running":
            _start(c, lab)
    except APIError as e:
        log.warning("%s does not start any more, its home folder is copied as it lies there: %s", ws.container_name, e)
    try:
        home = _own_home(c)
    except (APIError, docker.errors.NotFound, tarfile.TarError) as e:
        log.warning("Could not copy the home folder of %s; it starts fresh: %s", ws.container_name, e)
    if home:
        try:
            _kept_home(ws).write_bytes(home)  # on the disk until the new machine has it, whatever happens in between
            home = None
        except OSError as e:
            log.warning("No room for the home folder of %s beside its files, it waits in memory: %s", ws.container_name, e)
    if sysbox(lab) and forget:
        forget()  # such a machine holds a Docker or a cluster of its own: gone with it
    remove_machine(c)
    log.info("Recreating %s %s", ws.container_name, why)
    if lab.uses_lab_network:
        services.ensure_services(lab, ws, upto, forget=forget)
    new = _create(lab, ws)
    if home:
        new.put_archive("/home", home)
    _put_home_back(ws)


def _kept_home(ws: Workspace) -> Path:
    """The learner's own files of their home folder, from the removal of their old machine until the new one has them."""
    return Path(f"{ws.volume_path}.home.tar")


def _put_home_back(ws: Workspace) -> None:
    kept = _kept_home(ws)
    if kept.exists() and (c := _get(ws.container_name)) is not None:
        c.put_archive("/home", kept.read_bytes())
        kept.unlink(missing_ok=True)


def _own_home(c: Container) -> bytes | None:
    """The files in /home/learner that the learner added or changed, as a tar. What came with the image stays behind: a
    new image brings its own (a Maven settings file for its own libraries)."""
    changed = {d["Path"] for d in c.diff() or [] if d["Kind"] in (0, 1)}  # 0 changed, 1 added, 2 deleted
    if not any(p.startswith("/home/learner/") for p in changed):
        return None
    stream, _ = c.get_archive("/home/learner")
    out, kept = io.BytesIO(), set()
    with tarfile.open(fileobj=io.BytesIO(b"".join(stream))) as old, tarfile.open(fileobj=out, mode="w") as new:
        for m in old:
            if f"/home/{m.name}".rstrip("/") not in changed:
                continue
            if m.islnk() and m.linkname not in kept:  # a second name for a file that stays behind: carry the content
                data = old.extractfile(m)
                body = data.read() if data else b""
                m = copy.copy(m)
                m.type, m.linkname, m.size = tarfile.REGTYPE, "", len(body)
                new.addfile(m, io.BytesIO(body))
            else:
                new.addfile(m, old.extractfile(m) if m.isreg() else None)
            kept.add(m.name)
    return out.getvalue()


def upgrade_for_ide(session: Session, user: User, lab: LabConfig) -> None:
    """Machines created before VS Code was set up lack its mount (and, for labs without a network, the
    private network VS Code is reached through). Recreate such a machine."""
    if not ide.for_lab(lab):
        return
    ws = get_workspace(session, user, lab)
    give_back(session)
    with shared.lock(ws.container_name):
        c = _get(ws.container_name)
        if c is None:
            return
        nets = c.attrs.get("NetworkSettings", {}).get("Networks", {})
        has_net = not lab.uses_lab_network or services.network_name(ws) in nets
        if _has_ide(c) and has_net:
            return
        _recreate(c, lab, ws, "for VS Code", forget=lambda: _setups_again(session, ws))


def _clear_as_root(lab: LabConfig, ws: Workspace) -> None:
    """In the Docker and Kubernetes courses a container writes into /workspace as root (`docker run -v ./data:/data`), and this
    process may not delete that: every Reset lab failed after it (found on 25 December). So a throwaway container does it,
    which sees only this folder, follows no links and runs nothing of the learner's."""
    client().containers.run(
        lab.image, command=["/w", "-mindepth", "1", "-delete"], entrypoint=["find"], user="0", network_mode="none", remove=True,
        labels=labels("check", ws.user_id, lab.id), volumes={ws.volume_path: {"bind": "/w", "mode": "rw"}},
        cap_drop=["ALL"], cap_add=["DAC_OVERRIDE", "FOWNER"], security_opt=["no-new-privileges:true"], mem_limit="128m", pids_limit=32)
    log.info("Emptied %s as root: a container had written into it", ws.volume_path)


def reset_workspace(session: Session, user: User, lab: LabConfig) -> Workspace:
    """Delete the container and all files, re-seed starter files, start a new container."""
    ws = get_workspace(session, user, lab)
    give_back(session)
    with shared.lock(ws.container_name):
        c = _get(ws.container_name)
        if c is not None:
            remove_machine(c)
            log.info("Removed container %s for reset", ws.container_name)
        services.remove_services(lab, ws, wipe_data=True)
        _kept_home(ws).unlink(missing_ok=True)
        try:
            workspace_files.clear_dir(Path(ws.volume_path))
        except PermissionError:
            _clear_as_root(lab, ws)
        ws.seeded = False
        session.add(ws)
        # Chapter setup (seed data, injected failures) runs again on the fresh machine.
        for cp in session.exec(select(ChapterProgress).where(ChapterProgress.user_id == ws.user_id, ChapterProgress.lab_id == lab.id)).all():
            cp.setup_done, cp.started_at = False, None
            session.add(cp)
        session.commit()
    return ensure_workspace(session, user, lab)


def running_workspace_containers() -> dict[str, Container]:
    found = mine(client().containers.list(ignore_removed=True, filters={"label": label_filter("labbox.kind=workspace")}))
    return {c.name: c for c in found}


def stop_idle(session: Session, older_than: datetime) -> list[str]:
    """Stop running workspace containers whose last activity is before older_than."""
    running = running_workspace_containers()
    if not running:
        return []
    idle = session.exec(
        select(Workspace).where(Workspace.last_active_at < older_than, Workspace.container_name.in_(list(running)))  # type: ignore[attr-defined]
    ).all()
    stopped = []
    for ws in idle:
        with shared.lock(ws.container_name):
            # Re-check under the lock in case the user came back meanwhile.
            session.refresh(ws)
            if ws.last_active_at >= older_than:
                continue
            try:
                running[ws.container_name].stop(timeout=5)
                stopped.append(ws.container_name)
            except NotFound:
                pass
            except APIError as e:  # one machine that does not end must not keep the others running; the next round tries again
                log.warning("Could not stop the idle machine %s: %s", ws.container_name, e)
                continue
            try:
                services.stop_services(get_lab(ws.lab_id), ws)  # the group stops as one unit
            except HTTPException:
                pass  # the lab no longer exists
    return stopped


def remove_old_check_containers(max_age_seconds: float) -> list[str]:
    removed = []
    for c in mine(client().containers.list(ignore_removed=True, all=True, filters={"label": label_filter("labbox.kind=check")})):
        created = datetime.fromisoformat(c.attrs["Created"].split(".")[0].rstrip("Z"))
        if (utcnow() - created).total_seconds() > max_age_seconds:
            try:
                services.remove_for_good(c)
            except NotFound:  # its check ended at this moment and removed it
                continue
            except APIError as e:  # Docker is still ending it: the others must go all the same, and the next round looks again
                log.warning("Could not remove the leftover check machine %s: %s", c.name, e)
                continue
            removed.append(c.name)
    return removed


def wait_machine_ready(container: str, timeout: float = 120) -> bool:
    """A Sysbox machine starts its own Docker (and Kubernetes) first and then writes /run/labbox-ready (labbox-machine).
    Wait for it before anything uses that Docker; False if it never came."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if client().containers.get(container).exec_run(["test", "-e", "/run/labbox-ready"]).exit_code == 0:
                return True
        except (APIError, NotFound):
            pass
        time.sleep(0.5)
    return False


def exec_with_input(container: str, cmd: list[str], data: bytes, user: str = "root") -> tuple[int, str]:
    """Run cmd in the container with `data` on its stdin (for example a tar of check files); returns (exit code,
    output). Used instead of put_archive for Sysbox machines."""
    api = client().api
    exec_id = api.exec_create(container, cmd, stdin=True, stdout=True, stderr=True, user=user)["Id"]
    sock = api.exec_start(exec_id, socket=True)
    raw: socket.socket = sock._sock
    raw.setblocking(True)
    try:
        raw.sendall(data)
        raw.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            b = raw.recv(65536)
            if not b:
                break
            chunks.append(b)
    finally:
        raw.close()
    for _ in range(50):  # the exit code is set a moment after the stream closes
        info = api.exec_inspect(exec_id)
        if not info.get("Running"):
            break
        time.sleep(0.1)
    return int(info.get("ExitCode") or 0), b"".join(chunks).decode("utf-8", errors="replace")


# ---------- interactive shell (used by terminal.py) ----------


# An interactive bash reads "!" inside double quotes as a line of its history: python3 -c "print('Hello!')" ended with
# "event not found". Empty histchars switch that off, in the terminal and in VS Code's (ide.start).
PLAIN_BANG = {"histchars": ""}


def open_shell(lab: LabConfig, ws: Workspace) -> tuple[str, socket.socket, str]:
    """Start a login shell with a TTY in the workspace container.

    Returns (exec_id, raw socket, session_file). The shell is a session leader (docker
    exec with a TTY calls setsid), and the wrapper writes its pid to session_file so
    close_shell() can kill the whole session when the browser goes away.
    """
    api = client().api
    session_file = f"/tmp/.labbox-term-{uuid.uuid4().hex}"
    exec_id = api.exec_create(
        ws.container_name,
        cmd=["/bin/sh", "-c", f"echo $$ > {session_file}; exec {shlex.quote(lab.workspace.shell)} -l"],
        stdin=True,
        stdout=True,
        stderr=True,
        tty=True,
        user=exec_user(lab),
        workdir=lab.workspace.mount_path,
        environment={"TERM": "xterm-256color", "HOME": "/home/learner", **PLAIN_BANG},
    )["Id"]
    sock = api.exec_start(exec_id, tty=True, socket=True)
    raw: socket.socket = sock._sock  # docker-py wraps the real socket
    raw.setblocking(True)
    return exec_id, raw, session_file


def resize_shell(exec_id: str, cols: int, rows: int) -> None:
    client().api.exec_resize(exec_id, height=rows, width=cols)


def close_shell(container: str, raw: socket.socket, session_file: str) -> None:
    """Close the socket (wakes any blocked recv) and end every process in the shell's session.

    Docker does not kill an exec when its client disconnects, so without this every closed
    tab would leave a bash (and whatever it was running) behind.
    """
    try:
        raw.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    raw.close()
    script = (
        f'sid=$(cat {session_file} 2>/dev/null) && rm -f {session_file} && [ -n "$sid" ] '
        '&& pkill -HUP -s "$sid"; sleep 1; [ -n "$sid" ] && pkill -KILL -s "$sid"; true'
    )
    try:
        client().api.exec_start(client().api.exec_create(container, ["/bin/sh", "-c", script], user=LEARNER_USER)["Id"], detach=True)
    except (APIError, NotFound):
        pass  # container already stopped or removed: nothing left to kill

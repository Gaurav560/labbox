"""Load and validate labs/*/lab.yaml into LabConfig objects."""
import logging
import re
from pathlib import Path
from typing import Literal

import yaml
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .lessons import LessonError, Step, parse_steps

log = logging.getLogger(__name__)

ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TASK_ID_RE = re.compile(r"^[a-z0-9_]+$")
MEMORY_RE = re.compile(r"^\d+[kmg]$")


class LabError(Exception):
    pass


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Resources(_Strict):
    cpus: float = Field(gt=0, le=8)
    memory: str
    pids_limit: int = Field(gt=0, le=4096)
    disk_mb: int | None = Field(default=None, gt=0)  # v2, needs disk quotas (Phase H)

    @field_validator("memory")
    @classmethod
    def memory_format(cls, v: str) -> str:
        if not MEMORY_RE.match(v):
            raise ValueError("memory must look like 512m or 1g")
        return v


# Named resource tiers (v2 spec 4.6). A lab may say `resources: s` instead of numbers.
TIERS: dict[str, dict] = {
    "xs": {"cpus": 0.5, "memory": "512m", "pids_limit": 256},
    "s": {"cpus": 1, "memory": "1g", "pids_limit": 512},
    "m": {"cpus": 2, "memory": "2g", "pids_limit": 1024},
    "l": {"cpus": 2, "memory": "4g", "pids_limit": 1024},
}
SERVICE_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
RESERVED_SERVICE_NAMES = {"workspace", "gateway", "checker"}
# Extra capabilities a service may ask for (only when it runs as the image's own user).
SERVICE_CAPS = {"CHOWN", "SETUID", "SETGID", "FOWNER", "DAC_OVERRIDE"}
CHECKER_IMAGE = "labbox/checker:v2"
COVER_TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
COVER_MAX_BYTES = 512 * 1024


class WorkspaceConfig(_Strict):
    mount_path: str = "/workspace"
    shell: str = "/bin/bash"
    # bridge: normal Docker network with internet. lab: only the private per-user network.
    network: Literal["bridge", "none", "lab"] = "bridge"
    network_egress: bool = False  # with network: lab, also allow the internet
    # With network: lab, the package registries this machine may reach (and nothing else), through its own small proxy
    # (item 5, 5 December): pypi (pip), npm, go (go get). Empty: no internet at all.
    packages: list[Literal["pypi", "npm", "go", "docker"]] = []  # docker: Docker Hub, for docker pull (runtime: sysbox)
    env: dict[str, str] = {}  # extra environment for the workspace (e.g. PGHOST=db)
    sudo: bool = False  # v2, Phase F


class CheckConfig(_Strict):
    command: list[str] = Field(min_length=1)
    timeout_seconds: int = Field(default=60, gt=0, le=300)
    network: Literal["none"] = "none"  # never the internet
    # fresh: tests run on a copy of the learner's files. live: a checker container inspects the
    # running system on the lab network, and never runs the learner's code.
    # machine (Docker and Kubernetes labs, runtime: sysbox): the command runs as root inside the learner's own running
    # machine, against its own Docker; the tests are copied to /check/tests for the run and the learner's folder is
    # the working directory.
    mode: Literal["fresh", "live", "machine"] = "fresh"
    image: str | None = None  # live mode: checker image (default labbox/checker:v2)
    mount_workspace: Literal["ro"] | None = None  # live mode: also mount the learner's files read-only


# ---------- v2 lab fields (all optional) ----------

Track = Literal["languages", "frameworks", "databases", "devops", "system-design", "ai", "interview"]


class Character(_Strict):
    name: str
    role: str = ""
    avatar: str | None = None


class Story(_Strict):
    company: str = ""
    character: Character | None = None
    pitch: str = ""


class CoverCredit(_Strict):
    """Who took the cover photo (stock photo licenses do not require it, but we credit anyway)."""

    by: str
    url: str = ""  # link to the original (stock photos); empty for generated art
    source: str = "Pexels"


class ServiceResources(_Strict):
    cpus: float = Field(default=0.5, gt=0, le=8)
    memory: str = "256m"
    pids_limit: int = Field(default=256, gt=0, le=4096)

    @field_validator("memory")
    @classmethod
    def memory_format(cls, v: str) -> str:
        if not MEMORY_RE.match(v):
            raise ValueError("memory must look like 512m or 1g")
        return v


class Service(_Strict):
    """An extra container in the lab (a database, a cache...), reachable from the workspace by name."""

    name: str
    image: str
    env: dict[str, str] = {}
    resources: ServiceResources = ServiceResources()
    # "1000:1000" (default) runs as the learner's uid with no capabilities at all.
    # "default" keeps the image's own user; only then may cap_add list a few capabilities.
    user: str = "1000:1000"
    cap_add: list[str] = []
    command: list[str] | None = None
    data: str | None = None  # path inside the service kept across restarts (e.g. /var/lib/postgresql/data)
    ready: list[str] | None = None  # command that exits 0 once the service accepts connections
    # A chapter id: the service starts only once the learner reaches that chapter (owner, 2 December: "memory saving per
    # lab"; Express's Postgres is first used in chapter 11). None: from the start, as before.
    from_chapter: str | None = None

    @field_validator("name")
    @classmethod
    def name_format(cls, v: str) -> str:
        if not SERVICE_NAME_RE.match(v) or v in RESERVED_SERVICE_NAMES:
            raise ValueError(f"bad service name {v!r}: lowercase, digits and dashes, not {sorted(RESERVED_SERVICE_NAMES)}")
        return v

    @model_validator(mode="after")
    def caps_only_for_image_user(self) -> "Service":
        bad = set(self.cap_add) - SERVICE_CAPS
        if bad:
            raise ValueError(f"cap_add may only use {sorted(SERVICE_CAPS)}, not {sorted(bad)}")
        if self.cap_add and self.user != "default":
            raise ValueError("cap_add is only allowed with user: default")
        return self


class PreviewPort(_Strict):
    name: str
    port: int = Field(gt=0, lt=65536)
    path: str = "/"


class LLMConfig(_Strict):
    enabled: bool = False


class TaskExample(_Strict):
    """One line of a task card: what goes in, what comes out (Content standard: pictures)."""

    call: str = Field(min_length=1, max_length=90)
    gives: str = Field(min_length=1, max_length=90)
    note: str | None = Field(default=None, max_length=60)


class Task(_Strict):
    id: str
    title: str
    xp: int = Field(default=20, ge=0, le=1000)
    # Hint ladder: a nudge, a direction, then almost there (never the full solution).
    hints: list[str] = Field(default=[], max_length=3)
    # The task card: up to three examples drawn as call -> result at the top of the task.
    examples: list[TaskExample] = Field(default=[], max_length=3)

    @field_validator("id")
    @classmethod
    def id_format(cls, v: str) -> str:
        if not TASK_ID_RE.match(v):
            raise ValueError(f"bad task id {v!r}: use a-z, 0-9 and _")
        return v


class Chapter(_Strict):
    id: str
    title: str
    file: str
    tasks: list[Task] = Field(min_length=1)
    minutes: int | None = Field(default=None, gt=0)
    # The course part this chapter starts or belongs to ("Foundations"); later chapters without one stay in it.
    # Skill maps draw each part as its own metro line.
    part: str | None = None
    # The chapter's own project folder in starter/ when it is not named like the chapter id (Python from zero
    # keeps its old ids while chapters moved: id 01-functions lives in 03-functions/). The tutor reads only it.
    folder: str | None = None
    # Names that this folder had in earlier releases. A learner who has it under one of them keeps every file: their folder
    # gets today's name (containers.follow_renames).
    folder_was: list[str] = []
    # Runs once, as root, when a learner first opens the chapter (failure injection, seed data).
    # The script lives in the image under /lab/setup/, never in /workspace.
    setup: list[str] | None = None
    setup_target: str = "workspace"  # or a service name
    # root (default) or learner. Lab containers drop every capability, so root cannot write the
    # learner's files; setups that build files in /workspace (a git repo, say) run as the learner.
    setup_user: Literal["root", "learner"] = "root"
    # The setup starts programs that must keep running (database sessions that hold a lock, say). They end with the
    # machine, which stops a few minutes after the learner leaves: with this, the setup runs again when they come back.
    setup_every_start: bool = False


class Need(_Strict):
    """One thing to know before starting a lab (owner, 24 November: "add prerequisites for every lab, in detail")."""
    know: str = Field(min_length=1)  # what to know, in plain words
    why: str = ""  # why this lab needs it
    lab: str | None = None  # the LabBox lab that teaches it
    where: str = ""  # where in that lab, like "chapters 1 to 9"


class BeforeYouStart(_Strict):
    summary: str = Field(min_length=1)  # who the lab is for and what it assumes, in a sentence or two
    needs: list[Need] = []  # empty: nothing needed


class LabConfig(_Strict):
    id: str
    title: str
    description: str = ""  # v1 required it; v2 labs may use subtitle instead
    language: str = ""
    image: str = Field(min_length=1)
    resources: Resources  # numbers, or a tier name (xs, s, m, l) turned into numbers on load
    workspace: WorkspaceConfig = WorkspaceConfig()
    check: CheckConfig
    chapters: list[Chapter] = Field(min_length=1)

    # v2 fields. Defaults keep v1 files working unchanged.
    version: Literal[1, 2] = 1
    subtitle: str = ""
    track: Track = "languages"
    tags: list[str] = []
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    estimated_minutes: int | None = Field(default=None, gt=0)
    free_chapters: int = Field(default=2, ge=0)
    prerequisites: list[str] = []  # other lab ids, a recommendation only
    before_you_start: BeforeYouStart | None = None  # shown on the course page; the validator wants one in every lab
    story: Story | None = None
    cover: str | None = None  # optional cover image in the lab folder; otherwise the UI draws one
    cover_credit: CoverCredit | None = None
    cover_scene: str | None = None  # what the generated cover shows (labbox cover --generate)
    # sysbox (Phase F, built 9 December): the machine runs its own Docker Engine (and k3s) under Sysbox, root inside
    # being an unprivileged user on the host (deploy/SYSBOX.md). Needs an image whose start command starts dockerd
    # (labbox/docker:v1). gvisor: not built.
    runtime: Literal["default", "gvisor", "sysbox"] = "default"
    services: list[Service] = []
    preview: list[PreviewPort] = []
    llm: LLMConfig = LLMConfig()
    # Plan A (owner, 27 November: all 22 folders on day one "creates a huge mental blockage"): a workspace shows a
    # chapter's starter folder only once the learner reaches that chapter. auto = on when 3 or more chapters have their
    # own top-level folder in starter/; files outside the chapter folders (go.mod, README.md) always come at once.
    reveal: Literal["auto", "all", "chapters"] = "auto"
    # false: the lab is left out of the lab list and the public catalog (owner, 29 November: a short lab folded into a
    # bigger course). Nothing is deleted: its pages still open, and a learner who passed a task in it still sees it.
    listed: bool = True
    # chapter: each chapter's setup runs once, the first time it is opened (most labs). lab: the chapters share one
    # system that each setup rebuilds for its own incident (Postgres on call, 29 November), so opening a chapter whose
    # setup is not the one in place runs it again.
    setup_scope: Literal["chapter", "lab"] = "chapter"
    # false: no VS Code in this lab, only the Lite editor (owner, 2 December: "remove vs code from the programming
    # language labs"). The machine gets no VS Code mount and no extra memory for it (about 140 MB saved per learner).
    ide: bool = True
    # A custom lab (owner, 9 December; app/custom_labs.py) belongs to one learner: others get 404.
    owner_user_id: int | None = None

    # Set by the loader, not read from YAML.
    root: Path = Field(default=Path("."), exclude=True)

    @field_validator("id")
    @classmethod
    def id_format(cls, v: str) -> str:
        if not ID_RE.match(v):
            raise ValueError(f"bad lab id {v!r}: lowercase a-z, 0-9 and dashes only")
        return v

    @field_validator("resources", mode="before")
    @classmethod
    def tier_to_numbers(cls, v):
        if isinstance(v, str):
            if v not in TIERS:
                raise ValueError(f"unknown tier {v!r}: use one of {', '.join(TIERS)}")
            return TIERS[v]
        return v

    @model_validator(mode="after")
    def lab_network_rules(self) -> "LabConfig":
        names = [s.name for s in self.services]
        if len(names) != len(set(names)):
            raise ValueError("duplicate service names")
        if self.check.mode == "live" and not self.uses_lab_network:
            raise ValueError("check.mode: live needs services or workspace.network: lab")
        if self.check.mode == "machine" and self.runtime != "sysbox":
            raise ValueError("check.mode: machine needs runtime: sysbox")
        if self.check.mount_workspace and self.check.mode != "live":
            raise ValueError("check.mount_workspace is only for check.mode: live")
        if self.workspace.network_egress and self.workspace.network != "lab":
            raise ValueError("workspace.network_egress only applies to workspace.network: lab")
        if self.workspace.packages and (self.workspace.network != "lab" or self.workspace.network_egress):
            raise ValueError("workspace.packages needs workspace.network: lab without network_egress (it is the way out)")
        if self.preview and self.workspace.network == "none" and not self.uses_lab_network:
            raise ValueError("preview needs a network (workspace.network: bridge or lab)")
        ids = {c.id for c in self.chapters}
        for svc in self.services:
            if svc.from_chapter and svc.from_chapter not in ids:
                raise ValueError(f"service {svc.name}: from_chapter {svc.from_chapter!r} is not a chapter of this lab")
        for c in self.chapters:
            if c.setup and c.setup_target != "workspace" and c.setup_target not in names:
                raise ValueError(f"chapter {c.id}: setup_target {c.setup_target!r} is not a service")
            if c.setup_every_start and not c.setup:
                raise ValueError(f"chapter {c.id}: setup_every_start needs a setup")
        return self

    def services_upto(self, upto: int | None) -> list["Service"]:
        """The services a learner who reached chapter `upto` (0-based) needs; None: all of them."""
        if upto is None:
            return list(self.services)
        return [s for s in self.services if not s.from_chapter or self.chapter_index(s.from_chapter) <= upto]

    @property
    def gated_services(self) -> bool:
        return any(s.from_chapter for s in self.services)

    @property
    def uses_lab_network(self) -> bool:
        """A private per-user network: for services, network: lab, live checks, the LLM relay, and
        VS Code in labs without a network (the network stays internal: still no internet)."""
        return bool(self.services) or self.workspace.network == "lab" or self.llm.enabled or (self.workspace.network == "none" and self.ide and _ide_wanted())

    @model_validator(mode="after")
    def fill_v1_fields(self) -> "LabConfig":
        if not self.description:
            self.description = self.subtitle
        if not self.language and self.tags:
            self.language = self.tags[0]
        return self

    @model_validator(mode="after")
    def unique_ids(self) -> "LabConfig":
        chapter_ids = [c.id for c in self.chapters]
        if len(chapter_ids) != len(set(chapter_ids)):
            raise ValueError("duplicate chapter ids")
        task_ids = [t.id for c in self.chapters for t in c.tasks]
        dupes = sorted({t for t in task_ids if task_ids.count(t) > 1})
        if dupes:
            raise ValueError(f"duplicate task ids: {', '.join(dupes)}")
        today, before = {c.folder or c.id for c in self.chapters}, [old for c in self.chapters for old in c.folder_was]
        if taken := sorted({old for old in before if old in today or before.count(old) > 1 or "/" in old}):
            raise ValueError(f"folder_was must be old names that no chapter's folder has today: {', '.join(taken)}")
        return self

    @property
    def starter_dir(self) -> Path:
        return self.root / "starter"

    def chapter_folders(self) -> dict[str, int]:
        """Top-level starter folders that belong to one chapter, and that chapter's index (0-based). Empty when the
        lab shows every starter file at once (reveal: all, or fewer than 3 chapter folders on auto)."""
        if self.reveal == "all" or not self.starter_dir.is_dir():
            return {}
        found: dict[str, int] = {}
        for i, c in enumerate(self.chapters):
            name = c.folder or c.id
            if name not in found and (self.starter_dir / name).is_dir():
                found[name] = i
        if self.reveal == "auto" and len(found) < 3:
            return {}
        return found

    def chapter_folder(self, c: "Chapter") -> str | None:
        """The folder that belongs to this chapter: declared with `folder:` (also folders a chapter's setup builds, as
        in Git and Linux), or a starter folder named after the chapter in a lab that reveals its folders."""
        if c.folder:
            return c.folder
        return c.id if c.id in self.chapter_folders() else None

    def folders_after(self, at: int) -> list[str]:
        """Chapter folders whose first chapter comes after chapter `at` (0-based): the editor hides them while the
        learner is in chapter `at` (owner, 27 November: chapter 1 shows chapter 1's folder only)."""
        first: dict[str, int] = {}
        for i, c in enumerate(self.chapters):
            name = self.chapter_folder(c)
            if name and name not in first:
                first[name] = i
        return sorted(n for n, i in first.items() if i > at)

    def chapter_index(self, chapter_id: str) -> int:
        for i, c in enumerate(self.chapters):
            if c.id == chapter_id:
                return i
        return -1

    def chapter_number(self, chapter_id: str) -> int:
        """The number a chapter has everywhere a learner sees or hears one. A course that opens with a chapter 0 (its
        first folder or file begins with "00-": Docker, Kubernetes, Spring Boot) counts from 0, so the menu, the folders
        and "Next, chapter 1" in the lesson agree; the others count from 1. 0 for a chapter the course no longer has."""
        first = self.chapters[0]
        zero = any(name.startswith("00-") for name in (first.folder or first.id, Path(first.file).name))
        return max(0, self.chapter_index(chapter_id) + (0 if zero else 1))

    @property
    def tests_dir(self) -> Path:
        return self.root / "tests"

    @property
    def task_count(self) -> int:
        return sum(len(c.tasks) for c in self.chapters)

    def chapter(self, chapter_id: str) -> Chapter:
        for c in self.chapters:
            if c.id == chapter_id:
                return c
        raise HTTPException(404, f"Chapter {chapter_id!r} not found")

    def chapter_markdown(self, chapter_id: str) -> str:
        return (self.root / self.chapter(chapter_id).file).read_text(encoding="utf-8")

    def chapter_steps(self, chapter_id: str) -> list[Step]:
        return parse_steps(self.chapter_markdown(chapter_id))

    def task(self, chapter_id: str, task_id: str) -> Task:
        for t in self.chapter(chapter_id).tasks:
            if t.id == task_id:
                return t
        raise HTTPException(404, f"Task {task_id!r} not found in chapter {chapter_id!r}")


def _ide_wanted() -> bool:
    from .config import get_settings

    s = get_settings()
    return s.IDE_ENABLED and (s.IDE_DIR / "current" / "bin" / "openvscode-server").exists()


def unsupported_features(lab: LabConfig) -> list[str]:
    """v2 fields whose engine is not built yet. Refusing them beats silently ignoring them."""
    found: list[tuple[str, str]] = []
    if lab.resources.disk_mb is not None:
        found.append(("resources.disk_mb", "H"))
    if lab.workspace.sudo:
        found.append(("workspace.sudo", "F"))
    if lab.runtime == "gvisor":
        found.append((f"runtime: {lab.runtime}", "F"))
    return [f"{name} needs Phase {phase} (not built yet)" for name, phase in found]


def load_lab(folder: Path) -> LabConfig:
    yaml_path = folder / "lab.yaml"
    try:
        raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise LabError(f"{yaml_path}: cannot read: {e}") from e
    if not isinstance(raw, dict):
        raise LabError(f"{yaml_path}: must be a mapping")
    try:
        lab = LabConfig(**raw)
    except ValidationError as e:
        raise LabError(f"{yaml_path}: invalid:\n{e}") from e

    if lab.id != folder.name:
        raise LabError(f"{yaml_path}: id {lab.id!r} must equal folder name {folder.name!r}")
    missing = unsupported_features(lab)
    if missing:
        raise LabError(f"{yaml_path}: uses features this LabBox version does not have yet: {'; '.join(missing)}")
    root = folder.resolve()
    for ch in lab.chapters:
        chapter_file = (root / ch.file).resolve()
        if root not in chapter_file.parents or not chapter_file.is_file():
            raise LabError(f"{yaml_path}: chapter file missing: {ch.file}")
        try:
            steps = parse_steps(chapter_file.read_text(encoding="utf-8"))
        except LessonError as e:
            raise LabError(f"{ch.file}: {e}") from e
        task_ids = {t.id for t in ch.tasks}
        for s in steps:
            if s.task and s.task not in task_ids:
                raise LabError(f"{ch.file}: step refers to task {s.task!r}, which is not a task of chapter {ch.id!r}")
    if lab.cover:
        cover = (root / lab.cover).resolve()
        if root not in cover.parents or not cover.is_file():
            raise LabError(f"{yaml_path}: cover image missing: {lab.cover}")
        if cover.suffix.lower() not in COVER_TYPES:
            raise LabError(f"{yaml_path}: cover must be one of {', '.join(sorted(COVER_TYPES))}")
        if cover.stat().st_size > COVER_MAX_BYTES:
            raise LabError(f"{yaml_path}: cover is larger than {COVER_MAX_BYTES // 1024} KB")
    if not (root / "tests").is_dir():
        raise LabError(f"{yaml_path}: tests/ folder missing")
    lab.root = root
    return lab


def load_labs(labs_dir: Path) -> dict[str, LabConfig]:
    if not labs_dir.is_dir():
        raise LabError(f"LABS_DIR {labs_dir} does not exist")
    labs: dict[str, LabConfig] = {}
    for folder in sorted(p for p in labs_dir.iterdir() if p.is_dir()):
        if not (folder / "lab.yaml").exists():
            continue
        lab = load_lab(folder)
        labs[lab.id] = lab
    if not labs:
        raise LabError(f"No labs found in {labs_dir}")
    log.info("Loaded %d labs: %s", len(labs), ", ".join(labs))
    return labs


_registry: dict[str, LabConfig] = {}


def init_labs(labs_dir: Path) -> None:
    global _registry
    _registry = load_labs(labs_dir)


def all_labs() -> list[LabConfig]:
    return list(_registry.values())


def get_lab(lab_id: str) -> LabConfig:
    lab = _registry.get(lab_id)
    if lab is None and lab_id.startswith("custom-"):
        from . import custom_labs  # a learner's own lab, loaded from CUSTOM_LABS_DIR on demand

        lab = custom_labs.load(lab_id)
    if lab is None:
        raise HTTPException(404, f"Lab {lab_id!r} not found")
    return lab

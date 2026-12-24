"""Where a chapter's code is: the file and line a lab opens when the learner switches chapters.

The learner's own copy is searched first (their edits move lines), then the starter files. In order:
a TODO naming one of the chapter's tasks (`TODO(price_cache)`, `TODO (task total)`), moved up to a
section header just above it (`# ---------- chapter 6 ...`); else a `chapter <n>` marker; else the
README; else the first TODO. Chapters done only in the terminal (Redis 1 to 4, say) land on the README.

A chapter with a folder of its own is searched there before anywhere else, and never opens another chapter's
file by a guess. (Until 24 December the first 400 files of the lab were searched: the later chapters of the three
largest courses opened chapter 1.)
"""

import re
from pathlib import Path

from .labs import Chapter, LabConfig

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "target", "build", "dist", ".mypy_cache"}
MAX_FILES = 400
MAX_BYTES = 300_000


def _files(root: Path, inside: str = "") -> list[Path]:
    out: list[Path] = []
    if not (root / inside).is_dir():
        return out
    for p in sorted((root / inside).rglob("*")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
            continue
        if p.is_file() and p.stat().st_size <= MAX_BYTES:
            out.append(p)
            if len(out) >= MAX_FILES:
                break
    return out


def _lines(p: Path) -> list[str] | None:
    try:
        return p.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return None


TODO = re.compile(r"\bTODO\b")
HEADER = re.compile(r"\bchapter\s+\d+\b", re.IGNORECASE)


def _task_todo(root: Path, task_id: str, inside: str) -> tuple[str, int] | None:
    """The TODO that names this task, moved up to a section header just above it."""
    name = re.escape(task_id)
    todo = re.compile(rf"TODO\s*\(\s*(?:task\s+)?{name}\b|\(\s*task\s+{name}\b")
    for p in _files(root, inside):
        ls = _lines(p) or []
        for i, line in enumerate(ls):
            if todo.search(line):
                top = next((j for j in range(i - 1, max(-1, i - 8), -1) if HEADER.search(ls[j])), i)
                return str(p.relative_to(root)), top + 1
    return None


def _first_line(roots: list[Path], pattern: re.Pattern[str], inside: str) -> tuple[str, int] | None:
    for root in roots:
        for p in _files(root, inside):
            for i, line in enumerate(_lines(p) or []):
                if pattern.search(line):
                    return str(p.relative_to(root)), i + 1
    return None


def _places(lab: LabConfig, chapter: Chapter, folder: Path | None) -> tuple[list[Path], str, re.Pattern[str]]:
    """Where to look: the learner's copy, then the starter; the folder that is this chapter's own ("" when the lab has
    no folder per chapter); and how the chapter is called in a comment."""
    roots = ([folder] if folder else []) + [lab.starter_dir]
    sub = chapter.folder or chapter.id
    number = next(i for i, c in enumerate(lab.chapters, 1) if c.id == chapter.id)
    return roots, sub if any((r / sub).is_dir() for r in roots) else "", re.compile(rf"\bchapter\s+{number}\b", re.IGNORECASE)


def _task_place(roots: list[Path], own: str, task_id: str) -> tuple[str, int] | None:
    for root in roots:
        for inside in dict.fromkeys([own, ""]):  # the chapter's own folder, then the whole lab
            hit = _task_todo(root, task_id, inside)
            if hit:
                return hit
    return None


def chapter_focus(lab: LabConfig, chapter: Chapter, folder: Path | None) -> tuple[str, int] | None:
    roots, own, named = _places(lab, chapter, folder)
    # The first task's TODO first: a chapter opens on its first task, not on whichever file sorts first.
    for task in chapter.tasks:
        hit = _task_place(roots, own, task.id)
        if hit:
            return hit
    hit = _first_line(roots, named, own)
    if hit:
        return hit
    if own:  # stay in the chapter's folder: its first TODO, else its first file with text in it
        return _first_line(roots, TODO, own) or _first_line(roots, re.compile(r"\S"), own)
    if any((r / "README.md").is_file() for r in roots):
        return "README.md", 1
    return _first_line(roots, TODO, "")


def task_focus(lab: LabConfig, chapter: Chapter, task_id: str, folder: Path | None) -> tuple[str, int] | None:
    """The TODO for one task (a task step opens its own file, not the chapter's first one)."""
    roots, own, named = _places(lab, chapter, folder)
    return _task_place(roots, own, task_id) or _first_line(roots, named, own)


def step_file(lab: LabConfig, path: str, folder: Path | None) -> bool:
    """The step's file exists in the learner's workspace or in the starter (and stays inside them)."""
    for root in ([folder] if folder else []) + [lab.starter_dir]:
        p = (root / path).resolve()
        if p.is_relative_to(root.resolve()) and p.is_file():
            return True
    return False

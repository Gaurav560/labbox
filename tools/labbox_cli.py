"""labbox: authoring tools for lab writers.

    scripts/labbox new-lab <id> --track languages --template python
    scripts/labbox validate [lab_id] [--no-docker]
    scripts/labbox test-lab <lab_id> [--no-build]
    scripts/labbox preview <lab_id>
    scripts/labbox cover <lab_id> --logo redis[,python]   (real logos on brand colours)
    scripts/labbox cover <lab_id> --generate              (AI art, then --pick N)
    scripts/labbox cover <lab_id> --query "radio telescope"   (stock photo, then --pick N)

Runs with the backend's virtualenv and reuses the backend's own lab loader and checker,
so a lab that passes here behaves the same in the app.
"""
import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
TEMPLATES = Path(__file__).resolve().parent / "templates"
sys.path.insert(0, str(BACKEND))
if not (BACKEND / ".env").exists():
    # validate and test-lab never sign tokens; a dummy secret lets the settings load in CI.
    os.environ.setdefault("JWT_SECRET", "labbox-cli-without-env-file")

from app.labs import ID_RE, LabConfig, LabError, Track, load_lab  # noqa: E402

EM_DASH = "\u2014"
TRACKS: tuple[str, ...] = Track.__args__  # type: ignore[attr-defined]
# python, java, node, go: code exercises with fresh checks.
# service-incident: a Postgres service, an injected failure and a live check.
# preview-app: a FastAPI app shown in the Preview tab.
# ai: Python with the OpenAI SDK and llm.enabled; checks hand the code a fake client.
# system-design: two app copies behind nginx, Redis, a k6 live check and a graded design review.
TEMPLATES_READY = ["python", "java", "node", "go", "service-incident", "preview-app", "ai", "system-design"]
TEMPLATE_LATER: dict[str, str] = {}
HINTS_PER_TASK = 3


@dataclass
class Report:
    lab: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


AUTHOR_TODO = "TODO(author)"




# Built-in pictures live in the frontend; a chapter may only name ones that exist.
_PICTURE_FILES = {"diagram": "frontend/src/lesson/Diagrams.tsx", "picture": "frontend/src/lesson/Pictures.tsx"}
_PICTURE_USE_RE = re.compile(r'^\s*:::(diagram|picture)\{name="?([a-z0-9-]+)"?[^}\n]*\}', re.M)
_TRACE_RE = re.compile(r"^\s*:::trace\b[^\n]*\n(.*?)^\s*:::\s*$", re.M | re.S)
TRACE_MAX_ROWS = 12


_CODE_IN_STEP_RE = re.compile(r"```.*?```", re.S)
_PICTURE_CODE_RE = re.compile(r"^\s*:::picture\{([^}\n]*)\}", re.M)
_ATTR_CODE_RE = re.compile(r"""\bcode=(?:'([^']*)'|"([^"]*)")""")


def _picture_code_errors(file: str, step_no: int, markdown: str) -> list[str]:
    """Learners never copy from a drawing: code shown in a picture must also be in a code block of its step."""
    blocks = "\n".join(_CODE_IN_STEP_RE.findall(markdown))
    out = []
    for attrs in _PICTURE_CODE_RE.findall(markdown):
        m = _ATTR_CODE_RE.search(attrs)
        snippet = (m.group(1) or m.group(2)) if m else None
        if snippet and snippet not in blocks:
            out.append(f"{file}: step {step_no} shows {snippet!r} in a picture; put it in a code block of that step too")
    return out


# Pictures help where they carry an idea and hurt where they are extra things to look at (the coherence
# principle): everyday pictures belong where an idea is taught, technical diagrams also where a learner
# has just run something, and never more than one per step. Tasks, recaps and quick checks stay clear.
PICTURE_STEPS = {"picture": {"concept", "example", "history"}, "diagram": {"concept", "example", "try", "history"}}  # history: the owner asked for pictures of history


def _picture_place_errors(file: str, step_no: int, step_type: str, markdown: str) -> list[str]:
    found = _PICTURE_USE_RE.findall(markdown)
    out = [f"{file}: step {step_no} ({step_type}) has a {kind}; {kind}s belong on {' or '.join(sorted(PICTURE_STEPS[kind]))} steps"
           for kind, _ in found if step_type not in PICTURE_STEPS[kind]]
    if len(found) > 1:
        out.append(f"{file}: step {step_no} has {len(found)} pictures or diagrams; keep one per step")
    return out


# Real photos and AI handwritten notes (owner, 22 November): a file in frontend/public, a description for screen
# readers, and a credit. A real photo also names its licence and source (freely licensed, Wikimedia Commons);
# ai="true" marks an AI-drawn page of notes. Never on task or quick-check steps; one per step (two on history).
_PHOTO_RE = re.compile(r"^\s*:::photo\{([^}\n]*)\}", re.M)
_PHOTO_ATTR_RE = re.compile(r"""(\w+)=(?:"([^"]*)"|'([^']*)')""")
PHOTO_STEPS = {"story", "history", "concept", "example", "try", "deep-dive", "recap"}


def _photo_errors(file: str, step_no: int, step_type: str, markdown: str) -> list[str]:
    out = []
    found = _PHOTO_RE.findall(markdown)
    if found and step_type not in PHOTO_STEPS:
        out.append(f"{file}: step {step_no} ({step_type}) has a photo; photos belong on {', '.join(sorted(PHOTO_STEPS))} steps")
    if len(found) > (2 if step_type == "history" else 1):
        out.append(f"{file}: step {step_no} has {len(found)} photos; keep one per step (two on a history step)")
    for attrs in found:
        a = {k: v1 or v2 for k, v1, v2 in _PHOTO_ATTR_RE.findall(attrs)}
        src = a.get("src", "")
        if not src.startswith("/lesson-images/"):
            out.append(f"{file}: step {step_no}: a photo's src must start with /lesson-images/ (got {src!r})")
        elif (ROOT / "frontend").is_dir() and not (ROOT / "frontend" / "public" / src.lstrip("/")).is_file():
            out.append(f"{file}: step {step_no}: photo {src} is not in frontend/public")
        if not a.get("alt"):
            out.append(f"{file}: step {step_no}: photo {src} needs alt text (what it shows)")
        if a.get("ai") != "true" and not (a.get("credit") and a.get("license") and a.get("source")):
            out.append(f"{file}: step {step_no}: photo {src} needs credit, license and source (or ai=\"true\")")
    return out


def _picture_names(kind: str) -> set[str] | None:
    f = ROOT / _PICTURE_FILES[kind]
    if not f.is_file():
        return None  # running outside the repo: skip the check
    body = re.split(r"Record<string, \([^)]*\) => JSX\.Element> = \{", f.read_text(encoding="utf-8"), maxsplit=1)[-1].split("};", 1)[0]
    return set(re.findall(r'^\s*"?([a-z0-9-]+)"?\s*:', body, re.M))


def _picture_errors(file: str, markdown: str) -> list[str]:
    out = []
    names = {k: _picture_names(k) for k in _PICTURE_FILES}
    for kind, name in _PICTURE_USE_RE.findall(markdown):
        if names[kind] is not None and name not in names[kind]:
            out.append(f"{file}: unknown {kind} {name!r} (known: {', '.join(sorted(names[kind]))})")
    for body in _TRACE_RE.findall(markdown):
        rows = [ln for ln in body.splitlines() if ln.strip().startswith("|")]
        if len(rows) < 3:
            out.append(f"{file}: a :::trace needs a table (a header, a separator and at least one row)")
        elif len(rows) - 2 > TRACE_MAX_ROWS:
            out.append(f"{file}: a :::trace has {len(rows) - 2} rows, keep it to {TRACE_MAX_ROWS}")
    return out


def _solution_lines(folder: Path) -> set[str]:
    """Meaningful lines of the solution that differ from the starter (what a hint must not give away)."""
    sol, starter = folder / "solution", folder / "starter"
    lines: set[str] = set()
    for f in sol.rglob("*") if sol.is_dir() else []:
        if not f.is_file() or f.suffix in {".xml", ".mod", ".md", ".json"}:
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        old = (starter / f.relative_to(sol))
        before = set(old.read_text(encoding="utf-8").splitlines()) if old.is_file() else set()
        for ln in text.splitlines():
            s = ln.strip()
            if len(s) >= 10 and ln not in before and not s.startswith(("#", "//", "--", "import ", "package ", "from ")):
                lines.add(s)
    return lines


def _given_away(answers: set[str], hint: str) -> list[str]:
    """The solution lines a hint contains, longest first. A line without its last sign gives the answer away as well
    (`for _, p := range prices` for `for _, p := range prices {`), when it is long enough to be more than one word."""
    text = " ".join(hint.split())
    found = []
    for answer in answers:
        line = " ".join(answer.split())
        bare = line.rstrip(";,{(:\\ ")
        if (len(line) >= 10 and line in text) or (len(bare) >= 14 and re.search(r"[ (\[]", bare) and bare in text):
            found.append(answer)
    return sorted(found, key=len, reverse=True)


# "| | |" above "|---|---|"
EMPTY_TABLE_HEAD = re.compile(r"^\|(?: *\|)+ *\n\|(?: *:?-+:? *\|)+ *$", re.M)


def content_lint(lab: LabConfig, folder: Path) -> tuple[list[str], list[str]]:
    """The content standard (v2 spec section 9), as far as a machine can check it. (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    answers = _solution_lines(folder)
    for ch in lab.chapters:
        for t in ch.tasks:
            for h in t.hints:
                leaked = _given_away(answers, h)
                if leaked:
                    errors.append(f"chapter {ch.id}: a hint for {t.id!r} contains a solution line: {leaked[0]!r}")
        steps = lab.chapter_steps(ch.id)
        if len(steps) == 1:
            continue
        types = [s.type for s in steps]
        if types[0] != "story":
            warnings.append(f"{ch.file}: the first step should be a story (it is {types[0]})")
        for needed in ("predict", "recap"):
            if needed not in types:
                warnings.append(f"{ch.file}: no {needed} step")
        errors.extend(_picture_errors(ch.file, "\n".join(s.markdown for s in steps)))
        for i, s in enumerate(steps, 1):
            errors.extend(_picture_code_errors(ch.file, i, s.markdown))
            errors.extend(_picture_place_errors(ch.file, i, s.type, s.markdown))
            errors.extend(_photo_errors(ch.file, i, s.type, s.markdown))
        # Full lessons (owner, 21 November): no word limit on steps, and chapters may take up to an hour.
        if ch.minutes is None or not 8 <= ch.minutes <= 60:
            warnings.append(f"chapter {ch.id}: minutes should be 10 to 60 (is {ch.minutes})")
    for f in [folder / "lab.yaml", *sorted((folder / "chapters").rglob("*.md"))]:
        text = f.read_text(encoding="utf-8") if f.is_file() else ""
        if AUTHOR_TODO in text:
            warnings.append(f"{f.relative_to(folder)}: still has {AUTHOR_TODO} markers")
        for m in EMPTY_TABLE_HEAD.finditer(text):
            warnings.append(f"{f.relative_to(folder)}:{text.count(chr(10), 0, m.start()) + 1}: a table without headings shows an empty grey bar: name its columns")
    if not lab.cover:
        warnings.append("no cover image yet (scripts/labbox cover <lab> --logo <tech>)")
    if (folder / "AUTHORING.md").exists():
        warnings.append("AUTHORING.md is still there (delete it when the lab is finished)")
    return errors, warnings


def _em_dashes(folder: Path) -> list[str]:
    """file:line for every em dash in the lab's text content (not starter, solution or tests code)."""
    found = []
    files = [folder / "lab.yaml", *sorted((folder / "chapters").rglob("*.md"))]
    for f in files:
        if not f.is_file():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if EM_DASH in line:
                found.append(f"{f.relative_to(folder)}:{n}")
    return found


def _image_exists(image: str) -> bool | None:
    """True/False, or None when Docker is not reachable."""
    try:
        r = subprocess.run(["docker", "image", "inspect", image], capture_output=True)
    except FileNotFoundError:
        return None
    if r.returncode != 0 and b"Cannot connect" in r.stderr:
        return None
    return r.returncode == 0


def validate_lab(folder: Path, check_image: bool = True, known_labs: set[str] | None = None, strict: bool = False) -> Report:
    rep = Report(folder.name)
    try:
        lab = load_lab(folder)  # schema, chapter files, step parsing, task references, unbuilt features
    except LabError as e:
        rep.errors.append(str(e))
        return rep

    for ch in lab.chapters:
        steps = lab.chapter_steps(ch.id)
        if len(steps) == 1:
            rep.warnings.append(f"{ch.file}: no :::step markers (v1 chapter, shown as one long step)")
        else:
            in_steps = {s.task for s in steps if s.task}
            for t in ch.tasks:
                if t.id not in in_steps:
                    rep.errors.append(f"{ch.file}: task {t.id!r} has no task step (add :::step{{type=task task={t.id}}})")
            if not any(s.type == "recap" for s in steps):
                rep.warnings.append(f"{ch.file}: no recap step")
        # A step about a file opens it in the editor: the file must be in the starter, the lines inside it.
        for i, s in enumerate(steps, 1):
            if not s.file:
                continue
            f = lab.starter_dir / s.file
            if not f.is_file():
                rep.errors.append(f"{ch.file}: step {i} names file={s.file!r}, which is not in starter/")
                continue
            count = len(f.read_text(encoding="utf-8", errors="replace").splitlines())
            last = s.end_line or s.line or 1
            if last > count:
                rep.errors.append(f"{ch.file}: step {i} points at line {last} of {s.file}, which has {count} lines")
        for t in ch.tasks:
            if len(t.hints) != HINTS_PER_TASK:
                rep.errors.append(f"chapter {ch.id}: task {t.id!r} has {len(t.hints)} hints, needs {HINTS_PER_TASK}")
            if any(not h.strip() for h in t.hints):
                rep.errors.append(f"chapter {ch.id}: task {t.id!r} has an empty hint")

    for where in _em_dashes(folder):
        rep.errors.append(f"{where}: em dash (use a comma, colon or full stop instead)")

    from app import design

    rep.errors.extend(design.check_rubric(lab))  # every design question needs criteria in tests/rubric.yaml

    solution = folder / "solution"
    if not solution.is_dir() or not any(solution.iterdir()):
        rep.errors.append("solution/ is missing or empty (test-lab and CI need it)")
    if not lab.starter_dir.is_dir():
        rep.warnings.append("starter/ is missing (new workspaces start empty)")

    tests_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in lab.tests_dir.rglob("*") if p.is_file())
    for t in (t for c in lab.chapters for t in c.tasks):
        if not re.search(rf"\b{re.escape(t.id)}\b", tests_text):
            rep.warnings.append(f"task {t.id!r} is never mentioned in tests/ (it will always fail)")

    for pre in lab.prerequisites:
        if known_labs is not None and pre not in known_labs:
            rep.warnings.append(f"prerequisite {pre!r} is not a lab in this repo")
    if lab.before_you_start is None:
        rep.warnings.append("before_you_start is missing: say what a learner needs to know first, or that nothing is "
                            "needed (owner, 24 November; see CONTENT_STANDARD.md)")
    else:
        for need in lab.before_you_start.needs:
            if need.lab and known_labs is not None and need.lab not in known_labs:
                rep.errors.append(f"before_you_start names {need.lab!r}, which is not a lab in this repo")
            if need.lab == lab.id:
                rep.errors.append("before_you_start names this lab itself")

    lint_errors, lint_warnings = content_lint(lab, folder)
    rep.errors += lint_errors
    rep.warnings += lint_warnings

    if check_image:
        exists = _image_exists(lab.image)
        if exists is None:
            rep.warnings.append("Docker is not reachable: image not checked")
        elif not exists:
            rep.errors.append(f"image {lab.image} is not built (bash scripts/build_lab_images.sh)")
    if strict:  # the CI quality gate: every warning must be fixed
        rep.errors += rep.warnings
        rep.warnings = []
    return rep


def _lab_folders(labs_dir: Path, lab_id: str | None) -> list[Path]:
    if lab_id:
        folder = labs_dir / lab_id
        if not (folder / "lab.yaml").is_file():
            sys.exit(f"No lab {lab_id!r} in {labs_dir}")
        return [folder]
    return sorted(p for p in labs_dir.iterdir() if (p / "lab.yaml").is_file())


def _print_report(rep: Report) -> None:
    mark = "✗" if rep.errors else "✓"
    print(f"{mark} {rep.lab}")
    for e in rep.errors:
        print(f"    error:   {e}")
    for w in rep.warnings:
        print(f"    warning: {w}")


# ---------- commands ----------


def validate_content(labs_dir: Path) -> Report:
    """Skill maps, drills and onboarding next to the labs folder (they refer to labs and chapters)."""
    from app.content import load_content
    from app.labs import init_labs

    rep = Report("tracks, drills, onboarding")
    try:
        init_labs(labs_dir)
        load_content(labs_dir.parent)
    except LabError as e:
        rep.errors.append(str(e))
    for f in [*sorted((labs_dir.parent / "tracks").glob("*.yaml")), *sorted((labs_dir.parent / "drills").glob("*.yaml")),
              *sorted((labs_dir.parent / "onboarding").glob("*.yaml"))]:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if EM_DASH in line:
                rep.errors.append(f"{f.relative_to(labs_dir.parent)}:{n}: em dash (use a comma, colon or full stop instead)")
    return rep


def cmd_validate(args: argparse.Namespace) -> int:
    folders = _lab_folders(args.labs_dir, args.lab_id)
    known = {p.name for p in _lab_folders(args.labs_dir, None)}
    reports = [validate_lab(f, check_image=not args.no_docker, known_labs=known, strict=args.strict) for f in folders]
    for r in reports:
        _print_report(r)
    bad = sum(bool(r.errors) for r in reports)
    print(f"\n{len(reports) - bad} of {len(reports)} labs valid")
    if args.lab_id is None and not bad:
        content = validate_content(args.labs_dir)
        _print_report(content)
        bad += bool(content.errors)
    return 1 if bad else 0


# ---------- lab specs ----------
# specs/<lab>.yaml is the short form of a lab: story, chapters, tasks, hints, cover scene.
# `labbox new-lab --from-spec specs/<lab>.yaml` turns it into a lab folder from its template.


def _spec_models():
    from pydantic import BaseModel, ConfigDict, Field

    from app.labs import Story, Track

    class _S(BaseModel):
        model_config = ConfigDict(extra="forbid")

    class SpecTask(_S):
        id: str
        title: str
        xp: int = 20
        hints: list[str] = Field(min_length=3, max_length=3)

    class SpecChapter(_S):
        id: str
        title: str
        minutes: int = 15
        goal: str = ""  # one line: what the learner can do after this chapter
        tasks: list[SpecTask] = Field(min_length=1)

    class LabSpec(_S):
        id: str
        template: str
        title: str
        subtitle: str
        track: Track
        tags: list[str] = Field(min_length=1)
        level: str = "beginner"
        estimated_minutes: int | None = None
        story: Story
        cover_scene: str
        chapters: list[SpecChapter] = Field(min_length=1)

    return LabSpec


def _chapter_skeleton(spec, ch) -> str:
    who = spec.story.character
    name, role = (who.name, who.role) if who else ("TODO(author)", "")
    parts = [
        f':::step{{type=story title="{ch.title}"}}',
        f':::character{{name="{name}" role="{role}"}}',
        "TODO(author): two to four lines from the character. A real problem, today.",
        ":::",
        "",
        ":::mission",
        f"{ch.goal or 'TODO(author): one line, what the learner will make work.'}",
        ":::",
        ":::",
        "",
        ':::step{type=concept title="TODO(author)"}',
        "TODO(author): one idea, under 120 words, with a short code example.",
        ":::",
        "",
        ':::step{type=predict title="Guess first"}',
        ":::question",
        "TODO(author): a question whose answer surprises a little.",
        ":::",
        "- [ ] TODO(author)",
        "- [x] TODO(author)",
        "- [ ] TODO(author)",
        ":::explain",
        "TODO(author): why.",
        ":::",
        ":::",
        "",
        ':::step{type=try title="Try it"}',
        "TODO(author): a command to run and what to look for.",
        "",
        "```bash run",
        "echo TODO",
        "```",
        ":::",
        "",
    ]
    for t in ch.tasks:
        parts += [f':::step{{type=task task={t.id} title="{t.title}"}}',
                  "TODO(author): the goal in plain words, with one example input and output.", ":::", ""]
    parts += [":::step{type=recap}", "- TODO(author)", "- TODO(author)", "- TODO(author)", ":::", ""]
    return "\n".join(parts)


def new_lab_from_spec(spec_path: Path, labs_dir: Path) -> Path:
    import yaml

    LabSpec = _spec_models()
    spec = LabSpec.model_validate(yaml.safe_load(spec_path.read_text(encoding="utf-8")))
    if spec.template not in TEMPLATES_READY:
        raise SystemExit(f"Unknown template {spec.template!r}: use one of {', '.join(TEMPLATES_READY)}")
    if not ID_RE.match(spec.id):
        raise SystemExit(f"Bad lab id {spec.id!r}")
    dst = labs_dir / spec.id
    if dst.exists():
        raise SystemExit(f"{dst} already exists")
    shutil.copytree(TEMPLATES / spec.template, dst)
    for p in dst.rglob("*"):
        if p.is_file():
            text = p.read_text(encoding="utf-8")
            p.write_text(text.replace("{{lab_id}}", spec.id).replace("{{title}}", spec.title).replace("{{track}}", spec.track), encoding="utf-8")

    data = yaml.safe_load((dst / "lab.yaml").read_text(encoding="utf-8"))
    template_task_ids = [t["id"] for c in data["chapters"] for t in c["tasks"]]
    for old in (dst / "chapters").glob("*.md"):
        old.unlink()
    data.update(
        version=2, title=spec.title, subtitle=spec.subtitle, description=spec.subtitle, track=spec.track,
        tags=spec.tags, language=spec.tags[0], level=spec.level,
        estimated_minutes=spec.estimated_minutes or sum(c.minutes for c in spec.chapters),
        story=spec.story.model_dump(exclude_none=True), cover_scene=spec.cover_scene,
    )
    data["chapters"] = []
    for ch in spec.chapters:
        chapter = {"id": ch.id, "title": ch.title, "file": f"chapters/{ch.id}.md", "minutes": ch.minutes,
                   "tasks": [t.model_dump() for t in ch.tasks]}
        data["chapters"].append(chapter)
        (dst / "chapters" / f"{ch.id}.md").write_text(_chapter_skeleton(spec, ch), encoding="utf-8")
    (dst / "lab.yaml").write_text(
        "# Generated from " + spec_path.name + ". Edit freely; the spec is only the starting point.\n"
        + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110),
        encoding="utf-8",
    )
    # The template's example task (and setup) belong to the template's own story: say so loudly.
    note = dst / "AUTHORING.md"
    note.write_text(
        f"# {spec.title}: still to write\n\n"
        f"Made from the `{spec.template}` template. Before this lab is done:\n\n"
        "1. Fill every TODO(author) in `chapters/`.\n"
        f"2. Replace the template's example task ({', '.join(template_task_ids)}) in `starter/`, `solution/` and `tests/` "
        "with this lab's tasks: " + ", ".join(t.id for c in spec.chapters for t in c.tasks) + ".\n"
        "3. `scripts/labbox validate " + spec.id + " --strict` and `scripts/labbox test-lab " + spec.id + "`.\n"
        "4. `scripts/labbox cover " + spec.id + " --logo <tech>[,<tech>]` (see tools/logo_cover.py for the list).\n"
        "5. Delete this file.\n",
        encoding="utf-8",
    )
    return dst


def cmd_new_lab(args: argparse.Namespace) -> int:
    if args.from_spec:
        dst = new_lab_from_spec(Path(args.from_spec), args.labs_dir)
        print(f"Created {dst} from {args.from_spec}. Next steps are in {dst / 'AUTHORING.md'}")
        return 0
    if not args.lab_id:
        print("Give a lab id, or --from-spec specs/<lab>.yaml")
        return 2
    if args.template in TEMPLATE_LATER:
        print(f"The {args.template!r} template arrives with {TEMPLATE_LATER[args.template]}. Use one of: {', '.join(TEMPLATES_READY)}.")
        return 2
    if not ID_RE.match(args.lab_id):
        print(f"Bad lab id {args.lab_id!r}: lowercase a-z, 0-9 and dashes only")
        return 2
    dst = args.labs_dir / args.lab_id
    if dst.exists():
        print(f"{dst} already exists")
        return 2
    title = args.title or args.lab_id.replace("-", " ").capitalize()
    shutil.copytree(TEMPLATES / args.template, dst)
    for p in dst.rglob("*"):
        if p.is_file():
            text = p.read_text(encoding="utf-8")
            text = text.replace("{{lab_id}}", args.lab_id).replace("{{title}}", title).replace("{{track}}", args.track)
            p.write_text(text, encoding="utf-8")
    print(f"Created {dst} from the {args.template} template. Next:")
    print(f"  1. Write the story, chapter and tests (see README: How to add a new lab)")
    print(f"  2. scripts/labbox validate {args.lab_id} --no-docker")
    print(f"  3. scripts/labbox test-lab {args.lab_id}")
    return 0


def _build(lab: LabConfig) -> bool:
    print(f"==> Building {lab.image}", flush=True)
    # The fingerprint that scripts/build_lab_images.sh writes too: without it the next build or release takes this image for an old one.
    source = subprocess.run([str(ROOT / "scripts/image_source.sh"), "lab", lab.id], capture_output=True, text=True).stdout.strip()
    label = ["--label", f"labbox.source={source}"] if source else []
    return subprocess.run(["docker", "build", "-q", "-t", lab.image, *label, str(lab.root)]).returncode == 0


TERMINAL = ["bash", "-lc"]  # what a learner runs is run as their terminal would: in a login shell


def terminal_loses(image: str) -> list[str]:
    """Programs that stand on the image's PATH and that the learner's terminal does not find. The terminal is a login
    shell (containers.open_shell), and /etc/profile of a Debian image gives a login shell another PATH: "pgbouncer:
    command not found", while everything that runs through `docker exec` finds it."""
    script = ('a=$PATH; b=$(bash -lc "echo \\$PATH" | tail -1); for d in ${a//:/ }; do [ -d "$d" ] || continue; for f in "$d"/*; do '
              'n=${f##*/}; [ -x "$f" ] && ! PATH=$b command -v "$n" >/dev/null && echo "$n"; done; done; true')
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", "1000", "--entrypoint", "bash", image, "-c", script],
                       capture_output=True, text=True, errors="replace")
    return sorted(set(r.stdout.split())) if r.returncode == 0 else [f"(could not look into {image}: {r.stderr.strip()[-200:]})"]


def _test_user() -> int:
    """A number of its own for each test run. All runs were user 0 before, and shared one network for each lab: two tests of the same
    lab at the same time found each other's database, and a right answer could fail (25 December)."""
    import uuid

    return 1_000_000_000 + uuid.uuid4().int % 1_000_000_000



@contextmanager
def _throwaway(lab: LabConfig):
    """A test user's own folder, network and services for one lab. Everything is removed at the end."""
    import tempfile
    import uuid

    from app import containers, services, workspace_files
    from app.config import get_settings
    from app.models import Workspace

    short = uuid.uuid4().hex[:6]
    # On disk, next to real workspaces: /tmp may be a tmpfs, whose pages count against a service's memory limit (a
    # database service with a few hundred MB of data was killed that way, 29 November).
    get_settings().VOLUMES_DIR.mkdir(parents=True, exist_ok=True)  # the app makes it at start-up; test-lab may run first
    tmp = Path(tempfile.mkdtemp(prefix=f"labbox-test-{lab.id}-", dir=get_settings().VOLUMES_DIR))
    vol = tmp / "workspace"
    vol.mkdir()
    workspace_files.chown(vol)
    ws = Workspace(user_id=_test_user(), lab_id=f"{lab.id}", container_name=f"labtest-{short}-{lab.id}", volume_path=str(vol))
    try:
        yield ws, vol
    finally:
        for c in containers.client().containers.list(ignore_removed=True, all=True, filters={"name": ws.container_name}):
            containers.remove_machine(c)  # patient: a machine with a Docker of its own can take longer to end than Docker waits
        services.remove_services(lab, ws, wipe_data=True)
        try:
            containers.client().networks.get(services.network_name(ws)).remove()
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(f"{vol}.services", ignore_errors=True)


def _services_run_on(lab: LabConfig, ws) -> bool:
    """A service that starts and then ends (a folder it may not write to) leaves an empty Preview tab and no error
    anywhere: the traces of Evals and observability were missing for weeks. So each one must still be there."""
    from app import containers, services

    ok = True
    for svc in lab.services:
        c = containers._get(services.service_container_name(ws, svc))
        if c is None or c.status != "running":
            ok = False
            said = c.logs(tail=8).decode(errors="replace").strip() if c is not None else "it was never started"
            print(f"    ✗ the service {svc.name} ({svc.image}) does not run any more: {said[-600:]}")
    return ok


def _test_services(lab: LabConfig) -> bool:
    """Labs whose checks need no service: start them once, as a learner's machine does, and look again after ten seconds."""
    from app import services

    with _throwaway(lab) as (ws, _):
        services.ensure_services(lab, ws)
        time.sleep(10)
        return _services_run_on(lab, ws)


def _passes_again(check, times: int) -> bool:
    """A right answer must pass every time. A check that depends on luck (two requests in the same microsecond, a value
    that a program may print in another order) refuses a learner now and then, and nobody can repeat what they saw."""
    ok = True
    for n in range(2, times + 1):
        for r in check().results:
            if not r.passed:
                ok = False
                print(f"    ✗ {r.task}: passed before, and refused when Check was pressed again ({n} of {times}): {r.message}")
    return ok


def _test_live(lab: LabConfig, folder: Path, repeat: int = 1) -> bool:
    """live labs: a throwaway group (workspace + services) for a test user, then
    setup -> check must FAIL -> apply the solution -> check must PASS -> remove everything."""
    from app import checker, containers, lab_setup, services, workspace_files

    ok = True
    with _throwaway(lab) as (ws, vol):
        containers.seed(lab, vol)
        services.ensure_services(lab, ws)
        containers._create(lab, ws)
        if containers.sysbox(lab) and not containers.wait_machine_ready(ws.container_name):
            print("    ✗ the machine's Docker did not start")
            return False
        # Chapter by chapter: labs whose setups rebuild one shared system, and labs whose chapters each start their
        # own app (a solution/<folder>/apply.sh per chapter, like the rate limiter's run.sh per chapter).
        if lab.setup_scope == "lab" or any((folder / "solution" / (c.folder or c.id) / "apply.sh").is_file() for c in lab.chapters):
            return _test_live_by_chapter(lab, ws, folder, vol, repeat) and _services_run_on(lab, ws)
        for ch in lab.chapters:
            if ch.setup:
                lab_setup.exec_setup(lab, ws, ch)
        for label in ("starter", "solution"):
            if label == "solution":
                shutil.copytree(folder / "solution", vol, dirs_exist_ok=True)
                workspace_files.chown_tree(vol)
                if (vol / "apply.sh").is_file():
                    r = containers.client().containers.get(ws.container_name).exec_run(
                        [*TERMINAL, f"bash {lab.workspace.mount_path}/apply.sh"], user=containers.exec_user(lab))
                    if r.exit_code != 0:
                        print(f"    ✗ solution/apply.sh failed: {r.output.decode(errors='replace')[-500:]}")
                        return False
            want = label == "solution"
            for ch in lab.chapters:
                res = checker.check_running(lab, ch.id, ws)
                print(f"  {ch.id} {label:8} {res.passed_count}/{res.total_count} passed ({res.duration_ms} ms, {lab.check.mode})")
                for r in res.results:
                    if r.passed != want:
                        ok = False
                        print(f"    ✗ {r.task}: should {'PASS' if want else 'FAIL'} on {label}: {r.message}")
                ok &= _every_task_answers(res.results)
                ok &= not want or _passes_again(lambda: checker.check_running(lab, ch.id, ws), repeat)
        return _services_run_on(lab, ws) and ok


def _every_task_answers(results) -> bool:
    """Even untouched starter code must get an answer from the check, not "Check could not finish this task": that text
    means the check itself stopped, and the learner learns nothing from it."""
    from app import checker

    silent = [r.task for r in results if r.message == checker.NO_RESULT]
    for task in silent:
        print(f"    ✗ {task}: the check sent no result for it (it stopped, or its result line cannot be read)")
    return not silent


def _test_live_by_chapter(lab: LabConfig, ws, folder: Path, vol: Path, repeat: int = 1) -> bool:
    """setup_scope lab: the chapters share one system that each setup rebuilds, so each chapter is tested on its own:
    setup -> check must FAIL -> the chapter's solution files and its apply.sh (solution/<folder>/apply.sh) -> PASS."""
    from app import checker, containers, lab_setup, workspace_files

    ok = True
    box = containers.client().containers.get(ws.container_name)
    for ch in lab.chapters:
        if ch.setup:
            lab_setup.exec_setup(lab, ws, ch)
        sub = ch.folder or ch.id
        if (vol / sub / "run.sh").is_file():  # the chapter's own app: start the starter version, as a learner would
            r = box.exec_run([*TERMINAL, "bash run.sh"], user=containers.exec_user(lab), workdir=f"{lab.workspace.mount_path}/{sub}")
            if r.exit_code != 0:
                print(f"    ✗ starter/{sub}/run.sh failed: {r.output.decode(errors='replace')[-500:]}")
                ok = False
        res = checker.check_running(lab, ch.id, ws)
        print(f"  {ch.id} starter  {res.passed_count}/{res.total_count} passed ({res.duration_ms} ms, {lab.check.mode})")
        for r in res.results:
            if r.passed:
                ok = False
                print(f"    ✗ {r.task}: should FAIL on starter: {r.message}")
        ok &= _every_task_answers(res.results)
        src = folder / "solution" / sub
        if src.is_dir():
            shutil.copytree(src, vol / sub, dirs_exist_ok=True)
            workspace_files.chown_tree(vol)
            if (src / "apply.sh").is_file():
                r = box.exec_run([*TERMINAL, "bash apply.sh"], user=containers.exec_user(lab),
                                 workdir=f"{lab.workspace.mount_path}/{sub}")
                if r.exit_code != 0:
                    print(f"    ✗ solution/{sub}/apply.sh failed: {r.output.decode(errors='replace')[-500:]}")
                    ok = False
                    continue
        res = checker.check_running(lab, ch.id, ws)
        print(f"  {ch.id} solution {res.passed_count}/{res.total_count} passed ({res.duration_ms} ms, {lab.check.mode})")
        for r in res.results:
            if not r.passed:
                ok = False
                print(f"    ✗ {r.task}: should PASS on solution: {r.message}")
        ok &= _passes_again(lambda: checker.check_running(lab, ch.id, ws), repeat)
    return ok


def cmd_test_lab(args: argparse.Namespace) -> int:
    from app import checker
    from app.config import get_settings

    folder = _lab_folders(args.labs_dir, args.lab_id)[0]
    rep = validate_lab(folder, check_image=False)
    if rep.errors:
        _print_report(rep)
        return 1
    lab = load_lab(folder)
    if args.chapters:
        wanted = args.chapters.split(",")
        if unknown := set(wanted) - {c.id for c in lab.chapters}:
            print(f"No such chapter in {lab.id}: {', '.join(sorted(unknown))}")
            return 1
        lab = lab.model_copy(update={"chapters": [c for c in lab.chapters if c.id in wanted]})
    if not args.no_build and not _build(lab):
        print("Image build failed")
        return 1
    get_settings().CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    if lost := terminal_loses(lab.image):
        print(f"    ✗ the learner's terminal does not find {len(lost)} programs of {lab.image}: {' '.join(lost[:12])}. Add their folders to "
              "PATH in a file in /etc/profile.d (see labs/postgres-transactions-and-locks/Dockerfile)")

    if lab.check.mode in ("live", "machine"):  # machine: the same flow, the checks run inside the machine
        ok = _test_live(lab, folder, args.repeat) and not lost
        print(f"✓ {lab.id}: starter fails every task, solution passes every task" if ok else f"✗ {lab.id}")
        return 0 if ok else 1

    ok = not lost and (not lab.services or _test_services(lab))
    for ch in lab.chapters:
        for label, src, want in (("starter", lab.starter_dir, False), ("solution", folder / "solution", True)):
            res = checker.check_folder(lab, ch.id, src, user_id=0)
            print(f"  {ch.id} {label:8} {res.passed_count}/{res.total_count} passed ({res.duration_ms} ms)")
            for r in res.results:
                good = r.passed == want
                ok &= good
                if not good:
                    expect = "PASS" if want else "FAIL"
                    print(f"    ✗ {r.task}: should {expect} on {label}, got {'PASS' if r.passed else 'FAIL'}: {r.message}")
            ok &= _every_task_answers(res.results)
            if res.timed_out:
                ok = False
                print(f"    ✗ timed out on {label}")
            ok &= not want or _passes_again(lambda: checker.check_folder(lab, ch.id, src, user_id=0), args.repeat)
    print(f"{'✓' if ok else '✗'} {lab.id}: starter fails every task, solution passes every task" if ok else f"✗ {lab.id}")
    return 0 if ok else 1


def cmd_preview(args: argparse.Namespace) -> int:
    from sqlmodel import Session, select

    from app.auth import hash_password
    from app.db import engine, init_db
    from app.models import User

    _lab_folders(args.labs_dir, args.lab_id)  # exits if unknown
    init_db()
    password = secrets.token_urlsafe(9)
    with Session(engine) as s:
        user = s.exec(select(User).where(User.username == args.user)).first()
        if user is None:
            user = User(username=args.user, password_hash=hash_password(password))
        else:
            user.password_hash = hash_password(password)  # a fresh password each run: this account is for previews only
        s.add(user)
        s.commit()
    url = f"{args.url.rstrip('/')}/labs/{args.lab_id}"
    print(f"Log in as {args.user} / {password}, then open {url}")
    print("(needs the backend and Vite running, see README)")
    if not args.no_browser:
        webbrowser.open(f"{args.url.rstrip('/')}/login")
    return 0


COVERS_DIR = Path(__file__).resolve().parent / ".covers"  # candidates for review, not committed
PEXELS_SEARCH = "https://api.pexels.com/v1/search"


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_API_REVISION = "2026-05-20"
COVER_WIDTH = 1200

# One house style for every cover, so 100+ labs look like one product.
HOUSE_STYLE = (
    "A tiny isometric 3D diorama on a floating square base, seen from a three-quarter top view, at night. "
    "Lit by glowing neon accents in {palette} and soft screen glow, gentle volumetric haze, tiny detailed "
    "props, miniature tilt-shift look, rich cinematic lighting, high detail 3D render. Deep navy background "
    "with a subtle gradient and a few floating glowing particles. The diorama sits slightly right of centre "
    "with calm empty space on the left. Absolutely no text, letters, numbers, logos or watermarks anywhere. "
    "Scene: {scene}"
)
TRACK_PALETTES = {
    "languages": "electric violet and indigo",
    "frameworks": "teal and cyan",
    "databases": "amber and hot magenta",
    "devops": "electric blue and white",
    "system-design": "indigo and ice blue",
    "ai": "magenta and pink",
    "interview": "emerald and lime",
}


def cover_prompt(lab: LabConfig) -> str:
    scene = lab.cover_scene
    if not scene:
        story = lab.story.pitch if lab.story else ""
        scene = f"{lab.title}. {lab.subtitle or lab.description} {story}".strip()
    return HOUSE_STYLE.format(palette=TRACK_PALETTES.get(lab.track, TRACK_PALETTES["languages"]), scene=scene)


def _find_image(obj) -> tuple[str, str] | None:
    """The first base64 image anywhere in an API response: (base64 data, mime type)."""
    if isinstance(obj, dict):
        data = obj.get("data") or (obj.get("inlineData") or obj.get("inline_data") or {}).get("data")
        mime = obj.get("mime_type") or obj.get("mimeType") or (obj.get("inlineData") or obj.get("inline_data") or {}).get("mimeType", "")
        if isinstance(data, str) and len(data) > 1000 and (obj.get("type") == "image" or str(mime).startswith("image/")):
            return data, str(mime or "image/png")
        for v in obj.values():
            found = _find_image(v)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_image(v)
            if found:
                return found
    return None


OPENAI_URL = "https://api.openai.com/v1/images/generations"


def image_provider(settings) -> tuple[str, str, str] | None:
    """(provider, key, model) for cover art: OpenAI when its key is set, else Gemini, else None."""
    if settings.OPENAI_API_KEY:
        return "openai", settings.OPENAI_API_KEY, settings.OPENAI_IMAGE_MODEL
    if settings.GEMINI_API_KEY:
        return "gemini", settings.GEMINI_API_KEY, settings.GEMINI_IMAGE_MODEL
    return None


def generate_image(prompt: str, provider: str, key: str, model: str, quality: str = "medium", size: str = "1536x1024") -> bytes:
    import base64

    import httpx

    if provider == "openai":
        # gpt-image-2, 1536 x 1024: about $0.041 (medium) or $0.165 (high) per image.
        r = httpx.post(
            OPENAI_URL,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model, "prompt": prompt, "size": size, "quality": quality, "output_format": "webp", "n": 1},
            timeout=240,
        )
        if r.status_code != 200:
            raise RuntimeError(f"OpenAI answered {r.status_code}: {r.text[:400]}")
        data = (r.json().get("data") or [{}])[0].get("b64_json")
        if not data:
            raise RuntimeError(f"No image in the OpenAI response: {r.text[:400]}")
        return base64.b64decode(data)

    r = httpx.post(
        GEMINI_URL,
        headers={"x-goog-api-key": key, "Content-Type": "application/json", "Api-Revision": GEMINI_API_REVISION},
        json={
            "model": model,
            "input": [{"type": "text", "text": prompt}],
            "response_format": {"type": "image", "aspect_ratio": "16:9", "image_size": "1K"},
        },
        timeout=180,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Gemini answered {r.status_code}: {r.text[:400]}")
    found = _find_image(r.json())
    if not found:
        raise RuntimeError(f"No image in the Gemini response: {r.text[:400]}")
    return base64.b64decode(found[0])


def to_cover(raw: bytes) -> bytes:
    """Resize to 1200 px wide and save as WebP, well under the 512 KB cover limit."""
    import io

    from PIL import Image

    img = Image.open(io.BytesIO(raw)).convert("RGB")
    if img.width > COVER_WIDTH:
        img = img.resize((COVER_WIDTH, round(img.height * COVER_WIDTH / img.width)), Image.LANCZOS)
    for quality in (86, 78, 70, 60):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=quality, method=6)
        if buf.tell() <= 480 * 1024:
            return buf.getvalue()
    return buf.getvalue()


def _yaml_set_cover(lab_yaml: Path, credit: dict, filename: str = "cover.jpg") -> None:
    """Set cover and cover_credit in lab.yaml as text, so comments and layout stay as they are."""
    lines = lab_yaml.read_text(encoding="utf-8").splitlines()
    keep = [ln for ln in lines if not re.match(r"^cover(_credit)?:", ln)]
    flow = ", ".join(f"{k}: {json.dumps(v)}" for k, v in credit.items())
    new = [f"cover: {filename}", f"cover_credit: {{ {flow} }}"]
    at = next((i for i, ln in enumerate(keep) if ln.startswith("image:")), len(keep))
    lab_yaml.write_text("\n".join(keep[:at] + new + keep[at:]) + "\n", encoding="utf-8")


def _logo_cover(folder: Path, lab_id: str, logos: str) -> int:
    """The real technology logos on their brand colours (free, no API). Replaces any other cover."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import logo_cover

    try:
        svg = logo_cover.build_cover([n.strip() for n in logos.split(",") if n.strip()], lab_id)
    except ValueError as e:
        print(e)
        return 2
    for old in ("cover.jpg", "cover.webp", "cover.png"):
        (folder / old).unlink(missing_ok=True)
    (folder / "cover.svg").write_text(svg, encoding="utf-8")
    names = [n.strip() for n in logos.split(",")]
    parts = (["devicon (MIT)"] if any(n not in ("sql",) and not n.startswith("duke") for n in names) else [])
    parts += ["Duke (BSD)"] if any(n.startswith("duke") for n in names) else []
    parts += ["LabBox"] if "sql" in names else []  # our own generic SQL mark
    source = ", ".join(parts)
    _yaml_set_cover(folder / "lab.yaml", {"by": f"Logos: {logos}", "source": source}, "cover.svg")
    load_lab(folder)
    print(f"✓ {folder / 'cover.svg'} ({len(svg) // 1024} KB)")
    return 0


def cmd_cover(args: argparse.Namespace) -> int:
    """Stock photo covers from Pexels (free for commercial use). Search, look, then pick."""
    import httpx

    from app.config import get_settings

    folder = _lab_folders(args.labs_dir, args.lab_id)[0]
    if args.logo:
        return _logo_cover(folder, args.lab_id, args.logo)
    out = COVERS_DIR / args.lab_id
    settings = get_settings()
    if args.generate:
        chosen = image_provider(settings)
        if chosen is None:
            print("Set OPENAI_API_KEY (or GEMINI_API_KEY) in backend/.env to generate cover art")
            return 2
        provider, key, model = chosen
        lab = load_lab(folder)
        prompt = cover_prompt(lab)
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        made = []
        for i in range(1, args.count + 1):
            try:
                img = to_cover(generate_image(prompt, provider, key, model, args.quality))
            except Exception as e:
                print(f"  {i}. failed: {e}")
                continue
            (out / f"{i}.webp").write_bytes(img)
            made.append({"file": f"{i}.webp"})
            print(f"  {i}. {out / f'{i}.webp'} ({len(img) // 1024} KB)")
        (out / "generated.json").write_text(
            json.dumps({"provider": provider, "model": model, "quality": args.quality, "prompt": prompt, "images": made}, indent=1)
        )
        if not made:
            return 1
        print(f"Look at them, then: scripts/labbox cover {args.lab_id} --pick N")
        return 0
    if args.pick is not None and (out / "generated.json").is_file():
        info = json.loads((out / "generated.json").read_text())
        names = [m["file"] for m in info["images"]]
        if f"{args.pick}.webp" not in names:
            print(f"Pick one of: {', '.join(n.split('.')[0] for n in names)}")
            return 2
        old = folder / "cover.jpg"
        if old.exists():
            old.unlink()
        shutil.copyfile(out / f"{args.pick}.webp", folder / "cover.webp")
        who = "OpenAI" if info.get("provider") == "openai" else "Gemini"
        _yaml_set_cover(folder / "lab.yaml", {"by": f"Generated with {who}", "source": info["model"]}, "cover.webp")
        load_lab(folder)
        print(f"✓ {folder / 'cover.webp'} ({(folder / 'cover.webp').stat().st_size // 1024} KB)")
        return 0
    if args.pick is None:
        key = settings.PEXELS_API_KEY
        if not key:
            print("Set PEXELS_API_KEY in backend/.env (free key: https://www.pexels.com/api/)")
            return 2
        if not args.query:
            print("Say what the photo should show, for example --query \"radio telescope at night\"")
            return 2
        r = httpx.get(PEXELS_SEARCH, params={"query": args.query, "orientation": "landscape", "per_page": args.count},
                      headers={"Authorization": key}, timeout=20)
        if r.status_code != 200:
            print(f"Pexels answered {r.status_code}: {r.text[:200]}")
            return 1
        photos = r.json().get("photos", [])
        if not photos:
            print("No photos found; try other words.")
            return 1
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        (out / "search.json").write_text(json.dumps({"query": args.query, "photos": photos}, indent=1), encoding="utf-8")
        for i, p in enumerate(photos, 1):
            (out / f"{i}.jpg").write_bytes(httpx.get(p["src"]["medium"], timeout=30, follow_redirects=True).content)
            print(f"  {i}. {out / f'{i}.jpg'}  by {p['photographer']}: {p.get('alt') or ''}")
        print(f"Look at them, then: scripts/labbox cover {args.lab_id} --pick N")
        return 0

    found = out / "search.json"
    if not found.is_file():
        print(f"Search first: scripts/labbox cover {args.lab_id} --query \"...\"")
        return 2
    photos = json.loads(found.read_text(encoding="utf-8"))["photos"]
    if not 1 <= args.pick <= len(photos):
        print(f"Pick a number from 1 to {len(photos)}")
        return 2
    p = photos[args.pick - 1]
    data = httpx.get(p["src"]["landscape"], timeout=30, follow_redirects=True).content  # 1200 x 627 crop
    if len(data) > 512 * 1024:
        data = httpx.get(p["src"]["large"], timeout=30, follow_redirects=True).content
    (folder / "cover.jpg").write_bytes(data)
    _yaml_set_cover(folder / "lab.yaml", {"by": p["photographer"], "url": p["url"], "source": "Pexels"})
    load_lab(folder)  # fails loudly if anything is off
    print(f"✓ {folder / 'cover.jpg'} ({len(data) // 1024} KB), photo by {p['photographer']} on Pexels")
    return 0


def cmd_db_copy(args: argparse.Namespace) -> int:
    """Copy the LabBox database to a new, empty one (SQLite to Postgres). The source is only read."""
    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url

    from app.dbcopy import CopyError, copy_database, open_source

    to = args.to or os.environ.get("LABBOX_COPY_TO", "")
    if not to:
        print("Give the target with --to (or LABBOX_COPY_TO), for example the DATABASE_URL from scripts/devdb.sh url")
        return 2
    shown = lambda url: make_url(url).render_as_string(hide_password=True)  # noqa: E731
    print(f"From {shown(args.source)}\nTo   {shown(to)}")
    try:
        counts = copy_database(open_source(args.source), create_engine(to))
    except CopyError as e:
        print(f"✗ {e}")
        return 1
    width = max(len(c.table) for c in counts)
    for c in counts:
        print(f"  {'✓' if c.ok else '✗'} {c.table:<{width}}  {c.source:>7} -> {c.target}")
    if not all(c.ok for c in counts):
        print("✗ Row counts differ. The source is unchanged; empty the target and try again.")
        return 1
    print(f"✓ Copied {sum(c.source for c in counts)} rows in {len(counts)} tables. The source file is unchanged.")
    return 0


def _renamed_folders(root: Path) -> dict[str, str]:
    """Starter folders that had another name in earlier releases (folder_was), as `labs/<lab>/starter/<folder>/`: old to today's."""
    import yaml

    out: dict[str, str] = {}
    for f in root.glob("labs/*/lab.yaml"):
        base = f"labs/{f.parent.name}/starter/"
        for c in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("chapters") or []:
            out |= {f"{base}{old}/": f"{base}{c.get('folder') or c['id']}/" for old in c.get("folder_was") or []}
    return out


def starter_history(root: Path) -> dict[str, dict]:
    """Per lab and starter file: Git's id of every version an earlier commit had, without today's. Files with a single
    version are left out. The app uses it to tell an untouched old file from one the learner changed. Old build files
    are there with their text as well: today's versions are merged into the learner's own."""
    from app.containers import BUILD_FILES, HISTORY_TEXTS, file_id

    raw = subprocess.run(["git", "-C", str(root), "-c", "core.quotePath=false", "log", "--format=", "--raw", "--no-abbrev",
                          "--no-renames", "--", ":(glob)labs/*/starter/**"], capture_output=True, text=True, check=True).stdout
    seen: dict[str, set[str]] = {}
    was = _renamed_folders(root)
    for line in raw.splitlines():
        if not line.startswith(":"):
            continue
        head, _, path = line.partition("\t")
        new = head.split()[3]
        path = next((today + path[len(old):] for old, today in was.items() if path.startswith(old)), path)
        if set(new) != {"0"}:  # zeros: the commit deleted the file
            seen.setdefault(path, set()).add(new)
    out: dict[str, dict] = {}
    texts: dict[str, str] = {}
    for path, ids in sorted(seen.items()):
        f = root / path
        if not f.is_file() or f.is_symlink():
            continue
        if earlier := ids - {file_id(f.read_bytes())}:
            _, lab, _, rel = path.split("/", 3)
            out.setdefault(lab, {})[rel] = sorted(earlier)
            for i in sorted(earlier) if f.name in BUILD_FILES else ():
                texts[i] = subprocess.run(["git", "-C", str(root), "cat-file", "blob", i], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    return out | ({HISTORY_TEXTS: texts} if texts else {})


def cmd_starter_history(args: argparse.Namespace) -> int:
    from app.containers import HISTORY_FILE, HISTORY_TEXTS

    try:
        found = starter_history(args.labs_dir.resolve().parent)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"Could not read the repository's history: {e}", file=sys.stderr)
        return 1
    (args.labs_dir / HISTORY_FILE).write_text(json.dumps(found, separators=(",", ":")), encoding="utf-8")
    changed = [v for lab, v in found.items() if lab != HISTORY_TEXTS]
    print(f"{args.labs_dir / HISTORY_FILE}: {sum(len(v) for v in changed)} changed starter files in {len(changed)} labs")
    return 0


def cmd_jobs(args: argparse.Namespace) -> int:
    """Background jobs (Phase H3): when each last ran, or run one now."""
    import logging

    from app import jobs
    from app.labs import init_labs

    if args.run:
        logging.basicConfig(level=logging.WARNING)
        init_labs(args.labs_dir)
        r = jobs.run(args.run)
        print(f"{'✓' if r.ok else '✗'} {r.job} ({r.seconds} s): {r.summary}")
        return 0 if r.ok else 1
    runs = jobs.last_runs()
    if not runs:
        print("No runs recorded yet (the worker records them in Redis: is REDIS_URL set and the worker running?)")
    for name in jobs.JOBS:
        r = runs.get(name)
        print(f"  {name:<9} " + (f"{'✓' if r['ok'] else '✗'} {r['at']}  {r['summary']}" if r else "never"))
    return 0


def cmd_admin(args: argparse.Namespace) -> int:
    """Who may open /admin (Phase J): list, grant or revoke."""
    from sqlmodel import Session, select

    from app.db import engine, init_db
    from app.models import User

    init_db()
    with Session(engine) as s:
        if args.action == "list":
            admins = s.exec(select(User).where(User.is_admin == True)).all()  # noqa: E712
            print("\n".join(f"  {u.username} (id {u.id})" for u in admins) or "  No admins yet: scripts/labbox admin grant <username>")
            return 0
        user = s.exec(select(User).where(User.username == args.username)).first() if args.username else None
        if user is None:
            print(f"✗ No account named {args.username!r}")
            return 1
        user.is_admin = args.action == "grant"
        s.add(user)
        s.commit()
        print(f"✓ {user.username} {'may now open /admin' if user.is_admin else 'is no longer an admin'}")
    return 0


def cmd_password(args: argparse.Namespace) -> int:
    """Set a new password for an account (owner, 27 November: there is no reset by email yet). Asks for it twice,
    never shows it; the same rule as sign-up (6 to 72 characters). On the live site: deploy/laptop/prod labbox
    password <username>."""
    import getpass

    from sqlmodel import Session, select

    from app.auth import hash_password
    from app.db import engine, init_db
    from app.models import User

    init_db()
    with Session(engine) as s:
        user = s.exec(select(User).where(User.username == args.username)).first()
        if user is None:
            print(f"✗ No account named {args.username!r}")
            return 1
        new = getpass.getpass(f"New password for {user.username}: ")
        if not 6 <= len(new) <= 72:
            print("✗ A password has 6 to 72 characters; nothing changed")
            return 1
        if getpass.getpass("Again: ") != new:
            print("✗ The two did not match; nothing changed")
            return 1
        user.password_hash = hash_password(new)
        s.add(user)
        s.commit()
        print(f"✓ New password set for {user.username}")
    return 0


def cmd_link_email(args: argparse.Namespace) -> int:
    """Attach an email to an existing account (owner, 27 November: sign-in is Google and GitHub only). The next Google or
    GitHub sign-in with that verified email opens this account, with its progress and rights."""
    from sqlmodel import Session, func, select

    from app.db import engine, init_db
    from app.models import User, utcnow

    init_db()
    email = args.email.strip().lower()
    if "@" not in email or " " in email:
        print(f"✗ {args.email!r} is not an email address")
        return 1
    with Session(engine) as s:
        user = s.exec(select(User).where(User.username == args.username)).first()
        if user is None:
            print(f"✗ No account named {args.username!r}")
            return 1
        other = s.exec(select(User).where(func.lower(User.email) == email, User.id != user.id)).first()
        if other is not None:
            print(f"✗ {email} already belongs to {other.username!r}")
            return 1
        user.email, user.email_verified_at = email, utcnow()
        s.add(user)
        s.commit()
        print(f"✓ {user.username} now signs in with Google or GitHub as {email}")
    return 0


def cmd_invite(args: argparse.Namespace) -> int:
    """Invite someone to an invite-only site: an account made in advance for their email; their first Google or GitHub
    sign-in with that email opens it (owner, 27 November)."""
    import secrets

    from sqlmodel import Session, func, select

    from app import oauth
    from app.auth import hash_password
    from app.db import engine, init_db
    from app.models import User

    init_db()
    email = args.email.strip().lower()
    if "@" not in email or " " in email:
        print(f"✗ {args.email!r} is not an email address")
        return 1
    with Session(engine) as s:
        found = s.exec(select(User).where(func.lower(User.email) == email)).first()
        if found is not None:
            print(f"✓ {email} is already invited (account {found.username!r})")
            return 0
        name = oauth._free_username(s, args.username or email.split("@")[0])
        from app.plans import new_account_plan

        s.add(User(username=name, password_hash=hash_password(secrets.token_urlsafe(32)), email=email,
                   plan=new_account_plan(s)))
        s.commit()
        print(f"✓ Invited {email} (account {name!r}): they sign in with Google or GitHub using that email")
    return 0


def cmd_lab_limit(args: argparse.Namespace) -> int:
    """How many labs a learner may have unlocked at once (owner, 26 November; Admin, Learners, "Lab access"):
    show it, or set a number or "off" (every lab open). --plain prints only the value (browser-test runs save it,
    switch the limit off while they run, and put it back)."""
    from sqlmodel import Session

    from app import slots
    from app.db import engine, init_db

    init_db()
    with Session(engine) as s:
        if args.value is not None:
            if args.value != "off" and not (args.value.isdigit() and 1 <= int(args.value) <= 100):
                print("✗ Give a number from 1 to 100, or off")
                return 1
            slots.set_site_limit(s, None if args.value == "off" else int(args.value), None)
        limit = slots.site_limit(s)
    if args.plain:
        print(limit or "off")
    else:
        print("✓ Every lab is open (no limit)" if limit is None else f"✓ Each learner may have {limit} labs unlocked at a time")
    return 0


def cmd_paywall(args: argparse.Namespace) -> int:
    """The Pro paywall (owner, 9 December; app/billing.py): show it, or switch it on or off for the whole site. --plain
    prints only on or off (browser-test runs save it, switch it off while they run, and put it back)."""
    from sqlmodel import Session

    from app import billing
    from app.db import engine, init_db

    init_db()
    with Session(engine) as s:
        if args.value is not None:
            if args.value not in ("on", "off"):
                print("✗ on or off")
                return 1
            billing.set_paywall(s, args.value == "on")
    on = billing.paywall_on()
    if args.plain:
        print("on" if on else "off")
    else:
        print("✓ Paywall on: without Pro, the first lessons of chapter 1 only" if on else "✓ Paywall off: every lab open to every account")
    return 0


def cmd_hackathon(args: argparse.Namespace) -> int:
    """Hackathons (owner, 9 December; app/hackathons.py): list them, or make one. Times are India time, like
    "2026-12-20 18:00"; problems are chapter ids of the lab (default: the hidden challenges lab)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from sqlmodel import Session, select

    from app import hackathons
    from app.db import engine, init_db
    from app.labs import init_labs
    from app.config import get_settings
    from app.models import Hackathon, User

    init_db()
    init_labs(get_settings().LABS_DIR)
    with Session(engine) as s:
        if args.action == "create":
            admin = s.exec(select(User).where(User.username == args.by)).first()
            if admin is None or not admin.is_admin:
                print(f"✗ {args.by} is not an admin")
                return 1
            ist = ZoneInfo("Asia/Kolkata")
            start = datetime.strptime(args.start, "%Y-%m-%d %H:%M").replace(tzinfo=ist)
            end = datetime.strptime(args.end, "%Y-%m-%d %H:%M").replace(tzinfo=ist)
            h = hackathons.create(s, admin, args.slug, args.title, args.lab, [c.strip() for c in args.problems.split(",") if c.strip()],
                                  start, end, args.description or "", args.team_max)
            print(f"✓ {h.slug}: {h.title}, {args.start} to {args.end} India time, {len(hackathons.chapters(h))} problems")
        for h in s.exec(select(Hackathon).order_by(Hackathon.starts_at.desc())).all():
            print(f"  {h.slug:24} {hackathons.state(h):8} {h.title}  ({h.lab_id}: {', '.join(hackathons.chapters(h))})")
    return 0


def cmd_launch(args: argparse.Namespace) -> int:
    """Launch day (owner, 9 December: paid from 12 December). New accounts start free; the paywall is on; accounts that
    got Pro by hand while testing (plan pro with no end date, not admins) become free, except the names in --keep; Jarvis's
    daily voice minutes go back to the default (20). Paid Pro (with an end date) is never touched. --dry-run only shows."""
    from sqlmodel import Session, select

    from app import billing, plans
    from app.db import engine, init_db
    from app.models import SiteSetting, User

    init_db()
    keep = {n.strip() for n in (args.keep or "").split(",") if n.strip()}
    with Session(engine) as s:
        hand = [u for u in s.exec(select(User).where(User.plan == "pro")).all()
                if u.pro_until is None and not u.is_admin and not u.username.startswith("guest-")]
        moving = [u for u in hand if u.username not in keep]
        voice = s.get(SiteSetting, "jarvis_daily_voice_minutes")
        print(f"new accounts now start: {plans.new_account_plan(s)}; paywall: {'on' if billing.paywall_on() else 'off'}")
        print(f"Pro given by hand: {len(hand)}; to move to free: {len(moving)}; kept: {sorted(keep & {u.username for u in hand})}")
        print(f"Jarvis daily voice minutes setting: {voice.value if voice else 'default (20)'}")
        if args.dry_run:
            print("(dry run: nothing changed)")
            return 0
        plans.set_new_accounts_pro(s, False)
        billing.set_paywall(s, True)
        for u in moving:
            u.plan = "free"
            s.add(u)
        if voice is not None:
            s.delete(voice)
        s.commit()
        print(f"✓ launched: new accounts start free, paywall on, {len(moving)} account(s) moved to free, Jarvis voice at the default")
    return 0


def cmd_plans(args: argparse.Namespace) -> int:
    """Pro for everyone during internal testing (owner, 7 December): show the plans; new-pro on|off makes every new
    account start Pro (or free again); all pro|free sets every existing account (not Jarvis's guest visitors)."""
    from sqlmodel import Session, select

    from app import plans
    from app.db import engine, init_db
    from app.models import User

    init_db()
    with Session(engine) as s:
        if args.what == "new-pro":
            if args.value not in ("on", "off"):
                print("✗ new-pro on or off")
                return 1
            plans.set_new_accounts_pro(s, args.value == "on")
        elif args.what == "all":
            if args.value not in ("pro", "free"):
                print("✗ all pro or free")
                return 1
            changed = 0
            for u in s.exec(select(User)).all():
                if not u.username.startswith("guest-") and u.plan != args.value:
                    u.plan = args.value
                    s.add(u)
                    changed += 1
            s.commit()
            print(f"✓ {changed} account(s) set to {args.value}")
        users = [u for u in s.exec(select(User)).all() if not u.username.startswith("guest-")]
        print(f"✓ new accounts start {plans.new_account_plan(s)}; {sum(u.plan == 'pro' for u in users)} of {len(users)} accounts are pro")
    return 0


# Browser tests sign up throwaway accounts named a short prefix plus a clock number of 6 or more digits.
TEST_ACCOUNT_RE = re.compile(r"^[a-z][a-z0-9]*\d{6,}$")  # e2e607010207, next1764061234567, rd5606545


def test_account_targets(users, since_id: int = 0) -> list[tuple[int, str]]:
    """The accounts whose machines and files cleanup may remove: named like a browser-test account, id above
    since_id, never id 1 (the owner) and never an admin."""
    return [(u.id, u.username) for u in users
            if u.id != 1 and not u.is_admin and u.id > since_id and TEST_ACCOUNT_RE.match(u.username)]


def cmd_test_accounts(args: argparse.Namespace) -> int:
    """max-id: the highest account id now (a browser-test run notes it first). cleanup: remove the lab machines,
    lab networks and workspace folders of test accounts (see test_account_targets), and their own lab limits (so
    the admin's Lab access exceptions list only real learners); account rows stay."""
    from sqlmodel import Session, select

    from app.config import get_settings
    from app.db import engine, init_db
    from app.models import User

    init_db()
    with Session(engine) as s:
        users = s.exec(select(User)).all()
    if args.action == "max-id":
        print(max((u.id for u in users), default=0))
        return 0
    targets = test_account_targets(users, args.since_id)
    ids = {str(i) for i, _ in targets}
    import docker

    client = docker.from_env()
    # Only this instance's (INSTANCE in .env): a dev cleanup never touches the live site's machines, and back.
    from app import containers as lab_containers

    machines = [c for c in lab_containers.mine(client.containers.list(ignore_removed=True, all=True, filters={"label": "labbox.user"}))
                if c.labels.get("labbox.user") in ids]
    networks = [n for n in lab_containers.mine(client.networks.list(filters={"label": "labbox.user"}))
                if (n.attrs.get("Labels") or {}).get("labbox.user") in ids]
    volumes = get_settings().VOLUMES_DIR
    folders = [volumes / f"u{i}" for i, _ in targets if (volumes / f"u{i}").is_dir()]
    print(f"{len(targets)} test accounts: {len(machines)} machines, {len(networks)} networks, {len(folders)} folders")
    if args.dry_run:
        return 0
    with Session(engine) as s:
        limited = [u for u in s.exec(select(User).where(User.id.in_([i for i, _ in targets] or [0]))).all()  # type: ignore[union-attr]
                   if u.lab_limit is not None]
        for u in limited:
            u.lab_limit = None
            s.add(u)
        s.commit()
    if limited:
        print(f"✓ cleared the own lab limit of {len(limited)} test accounts")
    for c in machines:
        try:
            c.remove(force=True, v=True)  # and the nameless volume of a database
        except docker.errors.NotFound:  # gone by itself since the list was made
            pass
    for n in networks:
        try:
            n.remove()
        except docker.errors.APIError as e:  # a network still in use by a machine of another account
            print(f"  kept network {n.name}: {e.explanation}")
    left = 0
    for f in folders:
        shutil.rmtree(f, ignore_errors=True)
        left += f.exists()
    print(f"✓ removed {len(machines)} machines, {len(networks)} networks, {len(folders) - left} folders"
          + (f" ({left} folders had files this user cannot delete)" if left else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="labbox", description="Authoring tools for LabBox (by Telusko) labs")
    p.add_argument("--labs-dir", type=Path, default=ROOT / "labs", help="folder with the labs (default: labs/)")
    sub = p.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("new-lab", help="scaffold a new lab from a template or a spec")
    n.add_argument("lab_id", nargs="?")
    n.add_argument("--from-spec", help="specs/<lab>.yaml: story, chapters, tasks and hints")
    n.add_argument("--track", choices=TRACKS, default="languages")
    n.add_argument("--template", choices=[*TEMPLATES_READY, *TEMPLATE_LATER], default="python")
    n.add_argument("--title")
    n.set_defaults(fn=cmd_new_lab)

    a = sub.add_parser("admin", help="who may open /admin: list, grant <username>, revoke <username>")
    a.add_argument("action", choices=["list", "grant", "revoke"])
    a.add_argument("username", nargs="?")
    a.set_defaults(fn=cmd_admin)

    pw = sub.add_parser("password", help="set a new password for an account (asks for it twice)")
    pw.add_argument("username")
    pw.set_defaults(fn=cmd_password)

    le = sub.add_parser("link-email", help="attach an email to an account: Google or GitHub sign-in with it opens that account")
    le.add_argument("username")
    le.add_argument("email")
    le.set_defaults(fn=cmd_link_email)

    iv = sub.add_parser("invite", help="invite an email to an invite-only site (an account made in advance)")
    iv.add_argument("email")
    iv.add_argument("--username", help="the account's name (default: from the email)")
    iv.set_defaults(fn=cmd_invite)

    ll = sub.add_parser("lab-limit", help="labs a learner may have unlocked at once: show, or set N or off")
    ll.add_argument("value", nargs="?", help="a number from 1 to 100, or off (every lab open)")
    ll.add_argument("--plain", action="store_true", help="print only the value (a number or off)")
    ll.set_defaults(fn=cmd_lab_limit)

    pw = sub.add_parser("paywall", help="the Pro paywall for the whole site: show, on or off")
    pw.add_argument("value", nargs="?", help="on or off")
    pw.add_argument("--plain", action="store_true", help="print only on or off")
    pw.set_defaults(fn=cmd_paywall)

    hk = sub.add_parser("hackathon", help="hackathons: list, or create --slug --title --start --end --problems [--lab] --by")
    hk.add_argument("action", nargs="?", choices=["list", "create"], default="list")
    hk.add_argument("--slug")
    hk.add_argument("--title")
    hk.add_argument("--description")
    hk.add_argument("--lab", default="challenges")
    hk.add_argument("--problems", help="comma-separated chapter ids")
    hk.add_argument("--start", help='India time, "2026-12-20 18:00"')
    hk.add_argument("--end", help='India time, "2026-12-21 18:00"')
    hk.add_argument("--team-max", type=int, default=3)
    hk.add_argument("--by", default="gaurav", help="the admin making it")
    hk.set_defaults(fn=cmd_hackathon)

    la = sub.add_parser("launch", help="launch day: new accounts free, paywall on, hand-given Pro to free (--keep names), Jarvis voice default")
    la.add_argument("--keep", help="comma-separated usernames that keep Pro with no end")
    la.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    la.set_defaults(fn=cmd_launch)

    pl = sub.add_parser("plans", help="Pro for everyone while testing: show, new-pro on|off, all pro|free")
    pl.add_argument("what", nargs="?", choices=["new-pro", "all"])
    pl.add_argument("value", nargs="?")
    pl.set_defaults(fn=cmd_plans)

    ta = sub.add_parser("test-accounts", help="browser-test accounts: max-id, or cleanup [--since-id N] [--dry-run]")
    ta.add_argument("action", choices=["max-id", "cleanup"])
    ta.add_argument("--since-id", type=int, default=0, help="only accounts with a higher id (made during one test run)")
    ta.add_argument("--dry-run", action="store_true", help="count what would be removed, remove nothing")
    ta.set_defaults(fn=cmd_test_accounts)

    sh = sub.add_parser("starter-history", help="write labs/.starter-history.json: which starter files changed since earlier releases")
    sh.set_defaults(fn=cmd_starter_history)

    j = sub.add_parser("jobs", help="background jobs: when each last ran, or --run images|networks|backup|old_data now")
    j.add_argument("--run", choices=["images", "networks", "backup", "old_data"])
    j.set_defaults(fn=cmd_jobs)

    d = sub.add_parser("db-copy", help="copy the database to a new, empty one (SQLite to Postgres); the source is only read")
    d.add_argument("--source", default=f"sqlite:///{BACKEND / 'data' / 'labbox.db'}", help="default: backend/data/labbox.db")
    d.add_argument("--to", help="target DATABASE_URL (or set LABBOX_COPY_TO, to keep the password out of the shell history)")
    d.set_defaults(fn=cmd_db_copy)

    v = sub.add_parser("validate", help="check lab.yaml, chapters, hints, solution and image")
    v.add_argument("lab_id", nargs="?")
    v.add_argument("--no-docker", action="store_true", help="skip the image check")
    v.add_argument("--strict", action="store_true", help="treat every warning as an error (CI)")
    v.set_defaults(fn=cmd_validate)

    t = sub.add_parser("test-lab", help="build the image; starter must fail every task, solution must pass")
    t.add_argument("lab_id")
    t.add_argument("--no-build", action="store_true", help="use the image that is already built")
    t.add_argument("--chapters", help="test only these chapter ids, comma-separated (default: every chapter)")
    t.add_argument("--repeat", type=int, default=1, metavar="N", help="press Check N times on the solution: a right answer must pass every time")
    t.set_defaults(fn=cmd_test_lab)

    pv = sub.add_parser("preview", help="open a lab locally as a dev user")
    pv.add_argument("lab_id")
    pv.add_argument("--user", default="labbox-dev")
    pv.add_argument("--url", default="http://localhost:5173")
    pv.add_argument("--no-browser", action="store_true")
    pv.set_defaults(fn=cmd_preview)

    c = sub.add_parser("cover", help="lab card cover: real logos (--logo), AI art (--generate) or a stock photo")
    c.add_argument("lab_id")
    c.add_argument("--logo", help="real technology logos on brand colours, main first: redis or fastapi,python")
    c.add_argument("--query", help="what the photo should show")
    c.add_argument("--generate", action="store_true", help="AI cover art in the house style (OpenAI or Gemini, paid per image)")
    c.add_argument("--quality", choices=["low", "medium", "high"], default="medium", help="OpenAI image quality (cost goes up)")
    c.add_argument("--pick", type=int, help="save candidate N as the cover")
    c.add_argument("--count", type=int, default=None, help="how many candidates (default: 3 generated, 6 photos)")
    c.set_defaults(fn=cmd_cover)

    args = p.parse_args(argv)
    if getattr(args, "cmd", None) == "cover" and args.count is None:
        args.count = 3 if args.generate else 6
    args.labs_dir = args.labs_dir.resolve()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

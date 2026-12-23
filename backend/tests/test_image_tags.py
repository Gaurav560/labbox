"""Images: one place for the tags of the bases (images/tags), and a fingerprint that follows every source file."""
import re
import shutil
import subprocess
from pathlib import Path

import yaml

from app import custom_labs, labs, services
from tests.image_names import base

ROOT = Path(__file__).resolve().parents[2]


def _tags() -> dict[str, str]:
    lines = (ROOT / "images" / "tags").read_text().splitlines()
    return dict(line.split() for line in lines if line.strip() and not line.startswith("#"))


def test_every_base_image_has_a_tag():
    folders = {p.parent.name for p in (ROOT / "images").glob("*/Dockerfile")}
    assert folders == set(_tags())


def test_the_app_starts_images_that_the_build_script_builds():
    assert labs.CHECKER_IMAGE == base("checker")
    assert services.EGRESS_IMAGE == base("egress")
    for language in custom_labs.LANGS.values():
        name = language["image"].removeprefix("labbox/").split(":")[0]
        assert language["image"] == base(name)


def test_every_image_starts_from_a_tag_that_is_built():
    """A FROM line with an old tag still builds on the laptop that has the old image, and fails on a new server."""
    built = {f"labbox/{name}:{tag}" for name, tag in _tags().items()}
    built |= {yaml.safe_load(p.read_text())["image"] for p in (ROOT / "labs").glob("*/lab.yaml")}
    for dockerfile in [*(ROOT / "images").glob("*/Dockerfile"), *(ROOT / "labs").glob("*/Dockerfile")]:
        for image in re.findall(r"^(?:FROM|COPY --from=)\s*(labbox/\S+)", dockerfile.read_text(), re.M):
            assert image in built, f"{dockerfile.relative_to(ROOT)} starts from {image}, which nothing builds"


def test_the_fingerprint_follows_every_source(tmp_path: Path):
    shutil.copytree(ROOT / "images", tmp_path / "images")
    shutil.copytree(ROOT / "scripts", tmp_path / "scripts")
    for lab in ("sql-from-zero", "redis-in-practice", "rate-limiter"):
        shutil.copytree(ROOT / "labs" / lab, tmp_path / "labs" / lab)

    def source(kind: str, name: str) -> str:
        run = subprocess.run([str(tmp_path / "scripts" / "image_source.sh"), kind, name], capture_output=True, text=True)
        assert run.returncode == 0 and not run.stderr, run.stderr
        return run.stdout.strip()

    def now() -> dict[str, str]:
        return {"python": source("base", "python"), "go": source("base", "go"), "sql": source("lab", "sql-from-zero"),
                "limiter": source("lab", "rate-limiter")}

    def changed(before: dict[str, str]) -> set[str]:
        return {k for k, v in now().items() if v != before[k]}

    first = now()
    assert changed(first) == set()
    # Lessons are read from the release, not from the image: a new sentence builds nothing.
    lesson = next((tmp_path / "labs" / "sql-from-zero" / "chapters").glob("*.md"))
    lesson.write_text(lesson.read_text() + "\nOne more sentence.\n")
    assert changed(first) == set()
    # A single file that the Dockerfile copies counts (sql-from-zero copies starter/restore.sql).
    dump = tmp_path / "labs" / "sql-from-zero" / "starter" / "restore.sql"
    dump.write_text(dump.read_text() + "\n-- changed\n")
    assert changed(first) == {"sql"}
    # A changed base changes every image above it, also through another lab (rate-limiter starts from redis-in-practice).
    dockerfile = tmp_path / "images" / "python" / "Dockerfile"
    dockerfile.write_text(dockerfile.read_text() + "\n# changed\n")
    assert changed(first) == {"python", "sql", "limiter"}

"""The image tags the tests use, read from where they are set (images/tags and each lab.yaml), so a raised tag needs no
change here and no Docker test is skipped because it asks for an image that nobody builds any more."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def base(name: str) -> str:
    for line in (ROOT / "images" / "tags").read_text().splitlines():
        if line.split("#")[0].split() and line.split()[0] == name:
            return f"labbox/{name}:{line.split()[1]}"
    raise KeyError(name)


def of_lab(lab_id: str) -> str:
    return yaml.safe_load((ROOT / "labs" / lab_id / "lab.yaml").read_text())["image"]


def service(lab_id: str, name: str) -> str:
    return next(s["image"] for s in yaml.safe_load((ROOT / "labs" / lab_id / "lab.yaml").read_text())["services"] if s["name"] == name)

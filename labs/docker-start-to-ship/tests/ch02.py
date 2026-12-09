"""Chapter 2: images are layers; tags move, digests do not."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from common import Fail, docker

IMAGE = "python:3.15-slim"
HEX = re.compile(r"sha256:([0-9a-f]{64})")


def _answer(path: Path) -> str:
    lines = [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return lines[0] if lines else ""


def _need_image() -> dict:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"{IMAGE} is not on this machine (a restart or reset removes pulled images). Run "
                   f"`docker pull {IMAGE}` and do the task again with the digest you get now.")
    return json.loads(r.stdout)[0]


def pin_digest(here: str) -> str:
    img = _need_image()
    want = img["RepoDigests"][0].split("@", 1)[1]
    line = _answer(Path(here) / "pins.txt")
    if not line:
        raise Fail("pins.txt has no pin yet. Write python:3.15-slim@ followed by its digest on the empty line.",
                   expected=f"{IMAGE}@{want}", actual="(empty)")
    m = HEX.search(line)
    if not line.split("@")[0].endswith(IMAGE) or "@" not in line or not m:
        raise Fail("The pin must look like name:tag@sha256:64 hex characters.", expected=f"{IMAGE}@{want}", actual=line)
    if f"sha256:{m.group(1)}" != want:
        if m.group(1) == img["Id"].split(":", 1)[1]:
            raise Fail("That is the image's ID (the hash of its config), not its digest (the hash of its manifest in the "
                       "registry). A pin needs the digest: RepoDigests in docker image inspect.", expected=want, actual=line)
        raise Fail("That digest is not the one python:3.15-slim has on this machine. Copy it from "
                   "docker image inspect -f '{{index .RepoDigests 0}}' python:3.15-slim (the tag may have moved since you "
                   "looked: that is the point of pinning).", expected=want, actual=f"sha256:{m.group(1)}")
    return ("python:3.15-slim is pinned. Whatever the tag points to tomorrow, this line means these exact bytes, and "
            "docker pull with it fetches the same image anywhere.")


def find_layer(here: str) -> str:
    img = _need_image()
    line = _answer(Path(here) / "layer.txt")
    m = re.search(r"([0-9a-f]{64})", line)
    if not m:
        raise Fail("layer.txt has no layer yet: write the 64-character sha256 name of the layer file that holds "
                   "usr/local/bin/python3.15.", actual=line or "(empty)")
    layers = [l.split(":", 1)[1] for l in img["RootFS"]["Layers"]]
    if m.group(1) not in layers:
        raise Fail("That is not one of python:3.15-slim's layers on this machine. The layer files are the long names "
                   "under blobs/sha256/ in the docker save output, and also listed by docker image inspect -f "
                   "'{{json .RootFS.Layers}}'.", actual=m.group(1))
    with tempfile.TemporaryDirectory() as tmp:
        tar = os.path.join(tmp, "img.tar")
        docker("save", IMAGE, "-o", tar, timeout=300, check=True)
        found = None
        for diff in layers:
            names = subprocess.run(["tar", "-xOf", tar, f"blobs/sha256/{diff}"], capture_output=True).stdout
            listing = subprocess.run(["tar", "-t"], input=names, capture_output=True).stdout.decode(errors="replace")
            if "usr/local/bin/python3.15\n" in listing:
                found = diff
                break
    if found is None:
        raise Fail("The checks could not find python3.15 in any layer. Please tell us.")
    if m.group(1) != found:
        layer_no = layers.index(m.group(1)) + 1
        raise Fail(f"That is layer {layer_no} of {len(layers)}, which does not contain usr/local/bin/python3.15. List "
                   "each layer with tar -tf and look for that exact path.", expected=found, actual=m.group(1))
    return (f"Right: layer {layers.index(found) + 1} of {len(layers)} adds Python itself, about 57 MB of the image. Every "
            "image is this: a stack of plain tar files, plus a little JSON that says how to run them.")

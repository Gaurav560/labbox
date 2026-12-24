"""Chapter 2: images are layers; tags move, digests do not."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from common import Fail, answer_lines, docker

IMAGE = "python:3.15-slim"
SHAPE = f"{IMAGE}@sha256:<64 characters>"
HEX = re.compile(r"sha256:([0-9a-f]{64})")


def _need_image() -> dict:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"{IMAGE} is not on this machine (a reset removes the images you pulled). Run `docker pull {IMAGE}` and "
                   "do the task again with what you get now: the tag may point to a newer image.")
    return json.loads(r.stdout)[0]


def pin_digest(here: str) -> str:
    img = _need_image()
    digests = [d.split("@", 1)[1] for d in img.get("RepoDigests") or [] if "@" in d]
    if not digests:
        raise Fail(f"{IMAGE} has no digest on this machine: it was built or loaded here, not pulled. Run `docker pull {IMAGE}`.")
    lines = answer_lines(Path(here) / "pins.txt", "your pin")
    if not lines:
        raise Fail("pins.txt has no pin yet. Write python:3.15-slim@ followed by its digest on the empty line.",
                   expected=SHAPE, actual="(empty)")
    # The file has one line per image, so other images' pins may stand here too: one right line for Python is enough. When
    # there is none, judge the line that was meant for it.
    right = [x for x in lines if (m := HEX.search(x)) and x.split("@")[0].endswith(IMAGE) and f"sha256:{m.group(1)}" in digests]
    line = next(iter(right or [x for x in lines if "python" in x.lower()] or lines))
    m = HEX.search(line)
    if not m or "@" not in line:
        raise Fail("The line has no complete digest: after the @ comes sha256: and then 64 characters, 0 to 9 and a to f.",
                   expected=SHAPE, actual=line)
    if not line.split("@")[0].endswith(IMAGE):
        raise Fail(f"The digest is there, but the name before the @ is not {IMAGE}. The tag is for people: they read it to know "
                   "which Python this is.", expected=SHAPE, actual=line)
    if f"sha256:{m.group(1)}" not in digests:
        if m.group(1) == img["Id"].split(":", 1)[1]:
            raise Fail("That is the image's ID (the hash of its config), not its digest (the hash the registry knows it by). "
                       "A pin needs the digest: RepoDigests in docker image inspect.", expected="the hash in RepoDigests",
                       actual=line)
        raise Fail("That digest is not the one python:3.15-slim has on this machine. Copy it from "
                   "docker image inspect -f '{{index .RepoDigests 0}}' python:3.15-slim (the tag may have moved since you "
                   "looked: that is the point of pinning).", expected="the hash in RepoDigests", actual=f"sha256:{m.group(1)}")
    return ("python:3.15-slim is pinned. Whatever the tag points to tomorrow, this line means these exact bytes, and "
            "docker pull with it fetches the same image anywhere.")


def find_layer(here: str) -> str:
    img = _need_image()
    lines = answer_lines(Path(here) / "layer.txt", "the layer's hash")
    line = next((x for x in lines if re.search(r"[0-9a-f]{64}", x)), lines[0] if lines else "")
    m = re.search(r"([0-9a-f]{64})", line)
    if not m:
        raise Fail("layer.txt has no layer yet: write the name of the layer file that holds usr/local/bin/python3.15."
                   if not line else "The line in layer.txt is not a layer's full name: that is all 64 characters of its hash.",
                   expected="the 64-character name of one file in blobs/sha256/", actual=line or "(empty)")
    layers = [l.split(":", 1)[1] for l in img["RootFS"]["Layers"]]
    if m.group(1) not in layers:
        raise Fail("That is not one of the layers python:3.15-slim has on this machine now. blobs/sha256/ also holds a few "
                   "JSON files with long names; the layers are the ones manifest.json lists under Layers. (If you pulled "
                   "the image again since you unpacked it, unpack it again too.)",
                   expected="one of the layer files", actual=m.group(1))
    with tempfile.TemporaryDirectory() as tmp:
        tar = os.path.join(tmp, "img.tar")
        docker("save", IMAGE, "-o", tar, timeout=300, check=True)
        found, size = None, 0
        for diff in layers:
            layer = subprocess.run(["tar", "-xOf", tar, f"blobs/sha256/{diff}"], capture_output=True).stdout
            listing = subprocess.run(["tar", "-t"], input=layer, capture_output=True).stdout.decode(errors="replace")
            if "usr/local/bin/python3.15" in listing.splitlines():
                found, size = diff, len(layer)
                break
    if found is None:
        raise Fail("The checks could not find python3.15 in any layer. Please tell us.")
    if m.group(1) != found:
        layer_no = layers.index(m.group(1)) + 1
        if len(lines) > 1 and found in "\n".join(lines):
            raise Fail(f"layer.txt has {len(lines)} lines, and Check reads the first hash in it: layer {layer_no} of {len(layers)}, which does "
                       "not contain usr/local/bin/python3.15. Keep only the line you are sure of.", expected="one hash", actual=f"{len(lines)} lines")
        raise Fail(f"That is layer {layer_no} of {len(layers)}, which does not contain usr/local/bin/python3.15. List "
                   "each layer with tar -tf and look for that exact path.", expected="the layer whose list has that path",
                   actual=m.group(1))
    return (f"Right: layer {layers.index(found) + 1} of {len(layers)} adds Python itself, {size / 1e6:.0f} MB of files. Every "
            "image is this: a stack of plain tar files, plus a little JSON that says how to run them.")

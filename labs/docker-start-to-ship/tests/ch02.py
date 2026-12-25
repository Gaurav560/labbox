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
HEX = re.compile(r"sha256:([0-9a-f]{64})(?![0-9a-zA-Z])")
PIN = re.compile(r"(?:docker\.io/)?(?:library/)?" + re.escape(IMAGE) + r"@sha256:([0-9a-f]{64})")


def _commented(path: Path, what: str, name: str) -> None:
    """The answer is there, but behind the # of a comment."""
    if re.search(r"^\s*#.*(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", path.read_text(errors="replace"), re.M):
        raise Fail(f"{what} stands behind a #, and such a line is a comment: whoever reads {name} skips it. Write it on a line of its own, "
                   "without the #.", expected="a line without #", actual="a comment")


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
    path = Path(here) / "pins.txt"
    lines = answer_lines(path, "your pin")
    if not lines:
        _commented(path, "Your pin", "pins.txt")
        raise Fail("pins.txt has no pin yet. Write python:3.15-slim@ followed by its digest on the empty line.",
                   expected=SHAPE, actual="(empty)")
    # The file has one line per image, so other images' pins may stand here too. Judge the line that was meant for Python.
    meant = [x for x in lines if "python" in x.lower()] or lines
    if len([x for x in meant if IMAGE in x]) > 1:
        raise Fail(f"pins.txt has {len(meant)} lines for {IMAGE}. One line per image: whoever reads the file cannot know which one counts. Keep the "
                   "one with the digest this machine has.", expected="one line", actual=" and ".join(meant)[:300])
    line = meant[0]
    m = HEX.search(line)
    if not m or "@" not in line:
        digest = re.search(r"sha256:([0-9a-f]*)", line)
        how_long = f" Yours has {len(digest[1])}." if digest and digest[1] and "@" in line else ""
        raise Fail(f"The line has no complete digest: after the @ comes sha256: and then 64 characters, 0 to 9 and a to f.{how_long}",
                   expected=SHAPE, actual=line)
    if IMAGE not in line.split("@")[0]:
        raise Fail(f"The digest is there, but the name before the @ is not {IMAGE}. The tag is for people: they read it to know "
                   "which Python this is.", expected=SHAPE, actual=line)
    if not PIN.fullmatch(line):
        raise Fail(f"The line must be exactly {IMAGE}@sha256:... in one piece, so that docker pull can use it as it stands: no blank, no quote, "
                   "no word before or behind it.", expected=SHAPE, actual=line)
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
    path = Path(here) / "layer.txt"
    lines = answer_lines(path, "the layer's hash")
    named = list(dict.fromkeys(re.findall(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", "\n".join(lines))))
    if not lines:
        _commented(path, "The layer's name", "layer.txt")
        raise Fail("layer.txt has no layer yet: write the name of the layer file that holds usr/local/bin/python3.15.",
                   expected="the 64-character name of one file in blobs/sha256/", actual="(empty)")
    if not named:
        raise Fail("The line in layer.txt is not a layer's full name: that is all 64 characters of its hash, 0 to 9 and a to f.",
                   expected="the 64-character name of one file in blobs/sha256/", actual=lines[0])
    if len(named) > 1:
        raise Fail(f"layer.txt names {len(named)} files, and only one layer brings the program itself. Many files have python3.15 somewhere in "
                   "their path: look for the whole line usr/local/bin/python3.15 (grep -qx), and keep the one name it finds.",
                   expected="one name", actual=f"{len(named)} names")
    layers = [l.split(":", 1)[1] for l in img["RootFS"]["Layers"]]
    if named[0] not in layers:
        raise Fail("That is not one of the layers python:3.15-slim has on this machine now. blobs/sha256/ also holds a few "
                   "JSON files with long names; the layers are the ones manifest.json lists under Layers. (If you pulled "
                   "the image again since you unpacked it, unpack it again too.)",
                   expected="one of the layer files", actual=named[0])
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
    if named[0] != found:
        raise Fail(f"That is layer {layers.index(named[0]) + 1} of {len(layers)}, which does not contain usr/local/bin/python3.15. List "
                   "each layer with tar -tf and look for that exact path.", expected="the layer whose list has that path",
                   actual=named[0])
    return (f"Right: layer {layers.index(found) + 1} of {len(layers)} adds Python itself, {size / 1e6:.0f} MB of files. Every "
            "image is this: a stack of plain tar files, plus a little JSON that says how to run them.")

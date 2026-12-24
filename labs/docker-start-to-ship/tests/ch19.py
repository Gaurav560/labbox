"""Chapter 19: no HIGH or CRITICAL finding that has a fix; a software bill of materials."""
import json
import re
import subprocess
from pathlib import Path

from common import Fail, docker, tail

IMAGE = "busboard-api:1.0"
SYFT = "1.58.0"


def _pips() -> list[str]:
    """Where the image still has a pip: /usr/local, /opt/venv."""
    found = docker("run", "--rm", "--entrypoint", "sh", IMAGE, "-c", "find / -xdev -path '*/site-packages/pip/__init__.py' 2>/dev/null", timeout=60)
    return [x.split("/lib/")[0] for x in found.stdout.split()]


def zero_high_cves(here: str) -> str:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"There is no image {IMAGE} yet: cd {here} && docker compose build api", expected=IMAGE, actual="no such image")
    size = f"{json.loads(r.stdout)[0]['Size'] / 1e6:.0f} MB"
    if docker("run", "--rm", "--entrypoint", "sh", IMAGE, "-c", "command -v gcc", timeout=60).returncode == 0:
        raise Fail(f"{IMAGE} still stands on the full Python image: it ships a compiler (gcc) and hundreds of packages that the running API "
                   "never uses. Put the runtime stage on the slim image, and build again.", expected="no gcc in the image",
                   actual=f"gcc is there ({size})")
    works = docker("run", "--rm", "--entrypoint", "python", IMAGE, "-c", "import fastapi, uvicorn, psycopg, redis", timeout=60)
    if works.returncode != 0:
        raise Fail(f"The API cannot start from {IMAGE} any more: {tail(works.stderr, 200)}", expected="fastapi, uvicorn, psycopg and redis",
                   actual="an import fails")
    try:
        scan = subprocess.run(["trivy", "image", "--scanners", "vuln", "--severity", "CRITICAL,HIGH", "--ignore-unfixed", "--quiet",
                               "--format", "json", IMAGE], capture_output=True, text=True, timeout=200)
    except subprocess.TimeoutExpired:
        raise Fail("trivy did not finish within 200 seconds: the machine is very busy. Press Check once more in a moment.")
    if scan.returncode != 0:
        raise Fail(f"trivy could not scan {IMAGE}: {scan.stderr.strip()[-300:]}")
    found = [v for t in json.loads(scan.stdout).get("Results", []) for v in (t.get("Vulnerabilities") or [])]
    pips = _pips()
    if found:
        lines = [f"{v['PkgName']} {v['InstalledVersion']}" for v in found]
        raise Fail(f"{IMAGE} ({size}) still has {len(found)} HIGH or CRITICAL finding{'s' * (len(found) > 1)} with a fix: "
                   f"{', '.join(lines[:4])}{', ...' if len(lines) > 4 else ''}."
                   + (f" There is still a pip, which carries setuptools, in {pips[0]}." if pips and "setuptools" in lines[0] else ""),
                   expected="0 findings with a fix", actual=str(len(found)))
    if pips:
        raise Fail(f"Trivy has nothing left to report, but the running image still has a pip, in {' and in '.join(pips)}: only the list that Trivy "
                   "reads is gone. Take out the tool itself.", expected="no pip", actual=f"a pip in {pips[0]}")
    return (f"{IMAGE} ({size}) has no HIGH or CRITICAL finding that has a fix: the slim base left hundreds of findings behind, and taking pip "
            "out of the running image removed the last one that had a fix.")


def sbom(here: str) -> str:
    script = Path(here) / "sbom.sh"
    code = "\n".join(x for x in (script.read_text() if script.exists() else "").splitlines() if not x.strip().startswith("#"))
    path = Path(here) / "sbom.cdx.json"
    if "syft" not in code:
        raise Fail("sbom.sh does not run Syft yet." + (" The list is there, but the next release needs the script to make it again."
                                                      if path.exists() else ""), expected="a script that runs Syft", actual=code.strip()[:80] or "only comments")
    if "docker.sock" in code:
        raise Fail("sbom.sh gives Syft Docker's socket, and with it the whole machine. Let it read a saved copy of the image instead.",
                   expected="docker save, then docker-archive:FILE", actual="/var/run/docker.sock")
    if re.search(r"anchore/syft:latest", code) or not re.search(SYFT.replace(".", r"\.") + r"|@sha256:[0-9a-f]{64}", code):
        raise Fail("sbom.sh runs the newest Syft, whatever that is on the day of the release. A tool is a dependency too: name its version in the "
                   "script, or its digest.", expected=f"anchore/syft:v{SYFT}", actual=(re.findall(r"\S*anchore/syft\S*", code) or ["no version"])[0])
    if not path.exists() or path.stat().st_size == 0:
        raise Fail(f"There is no sbom.cdx.json in the chapter's folder yet, or it is empty. Run it: cd {here} && bash sbom.sh",
                   expected="sbom.cdx.json", actual="empty" if path.exists() else "no such file")
    if path.stat().st_uid == 0:
        raise Fail("sbom.cdx.json belongs to root: Syft ran as root and wrote into your folder. Delete it (rm -f sbom.cdx.json "
                   "works, because the folder is yours), and run Syft as yourself with --user.", expected="your file", actual="root's file")
    try:
        doc = json.loads(path.read_text())
    except ValueError as e:
        raise Fail(f"sbom.cdx.json is not JSON ({e}).", expected="CycloneDX JSON", actual=path.read_text()[:80])
    if doc.get("bomFormat") != "CycloneDX":
        raise Fail("sbom.cdx.json is not a CycloneDX document: ask Syft for the output cyclonedx-json.", expected="CycloneDX",
                   actual=doc.get("bomFormat") or "no bomFormat")
    comps = {c.get("name"): c.get("version") for c in doc.get("components", [])}
    pins = dict(re.findall(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==([^\s;]+)", (Path(here) / "api" / "requirements.txt").read_text(), re.M))
    wrong = {k: comps.get(k) or "not in the list" for k, v in pins.items() if comps.get(k) != v}
    if wrong:
        raise Fail(f"The list does not have Busboard's Python packages at their versions: was it made from {IMAGE}?",
                   expected=", ".join(f"{k} {pins[k]}" for k in wrong), actual=", ".join(f"{k} {v}" for k, v in wrong.items()))
    if "libc6" not in comps:
        raise Fail("The list has no Debian packages: was it made from the whole image, and not from a folder?", expected="libc6 and others",
                   actual="no libc6")
    if "pip" in comps:
        raise Fail(f"The list still has pip in it: it was made from an image that still had pip. Make it again from the current {IMAGE}.",
                   expected="no pip", actual=f"pip {comps['pip']}")
    left = [f for f in re.findall(r"(/[\w./-]+\.tar(?:\.gz)?)", code) if Path(f).exists()]
    if left:
        raise Fail(f"The saved copy of the image is still there: {left[0]}. Let sbom.sh delete it at the end.", expected="deleted",
                   actual=f"{Path(left[0]).stat().st_size / 1e6:.0f} MB in {left[0]}")
    return (f"sbom.cdx.json has {len(doc.get('components', []))} entries for {IMAGE}, from libc6 to fastapi {pins.get('fastapi', '')}: when the next "
            "big vulnerability is announced, one search tells you whether Busboard is affected.")

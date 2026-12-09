"""Chapter 19: no fixable HIGH or CRITICAL vulnerabilities; a software bill of materials."""
import json
import subprocess
from pathlib import Path

from common import Fail, docker

IMAGE = "busboard-api:1.0"


def zero_high_cves(here: str) -> str:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"There is no image {IMAGE} yet: docker compose up -d --build --wait")
    size_mb = json.loads(r.stdout)[0]["Size"] / 1e6
    scan = subprocess.run(["trivy", "image", "--severity", "CRITICAL,HIGH", "--ignore-unfixed", "--quiet",
                           "--format", "json", IMAGE], capture_output=True, text=True, timeout=300)
    if scan.returncode != 0:
        raise Fail(f"trivy could not scan {IMAGE}: {scan.stderr.strip()[-300:]}")
    found = [(t.get("Target"), v["PkgName"], v["VulnerabilityID"])
             for t in json.loads(scan.stdout).get("Results", []) for v in (t.get("Vulnerabilities") or [])]
    if found:
        pkgs = sorted({p for _, p, _ in found})
        raise Fail(f"{IMAGE} ({size_mb:.0f} MB) still has {len(found)} HIGH or CRITICAL findings that have a fix, in "
                   f"{', '.join(pkgs[:6])}{'...' if len(pkgs) > 6 else ''}. Run trivy image {IMAGE} and look at each.",
                   expected="0", actual=str(len(found)))
    return (f"{IMAGE} ({size_mb:.0f} MB) has no HIGH or CRITICAL vulnerability with a known fix: the slim base removed "
            "hundreds, and taking pip out of the running image removed the last one.")


def sbom(here: str) -> str:
    path = Path(here) / "sbom.cdx.json"
    if not path.exists() or path.stat().st_size == 0:
        raise Fail("There is no sbom.cdx.json in 19-supply-chain yet (or it is empty). Write sbom.sh and run it.")
    try:
        doc = json.loads(path.read_text())
    except ValueError as e:
        raise Fail(f"sbom.cdx.json is not JSON ({e}).")
    if doc.get("bomFormat") != "CycloneDX":
        raise Fail("sbom.cdx.json is not a CycloneDX document: ask syft for -o cyclonedx-json.", expected="CycloneDX",
                   actual=doc.get("bomFormat") or "no bomFormat")
    comps = {c.get("name"): c.get("version") for c in doc.get("components", [])}
    wanted = {"fastapi": "0.166.0", "uvicorn": "0.56.0", "psycopg-binary": "3.3.10"}
    wrong = {k: comps.get(k) for k, v in wanted.items() if comps.get(k) != v}
    if wrong:
        raise Fail("The SBOM does not list Busboard's Python packages at their versions: was it made from busboard-api:1.0?",
                   expected=wanted, actual=wrong)
    if "libc6" not in comps:
        raise Fail("The SBOM lists no Debian packages: was it made from the whole image (docker-archive), not a folder?")
    if "pip" in comps:
        raise Fail("The SBOM still lists pip: it was made from an image that still has pip. Make it again from the "
                   "current busboard-api:1.0.")
    return (f"sbom.cdx.json lists {len(doc.get('components', []))} components of busboard-api:1.0, from libc6 to fastapi "
            "0.166.0: when the next big vulnerability is announced, one search tells you whether Busboard is affected.")

"""Chapter 22: Busboard as a Helm chart (lint, labels, a schema that refuses bad values) and a release's life
(upgrade, rollback, test)."""
import json
import os
import subprocess

from common import Fail


def helm(*args: str, timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(["helm", *args], capture_output=True, text=True, timeout=timeout)


def chart_quality(here: str) -> str:
    chart = os.path.join(here, "charts", "busboard")
    lint = helm("lint", chart)
    if lint.returncode != 0:
        raise Fail("helm lint finds errors in the chart.", actual=(lint.stdout + lint.stderr).strip()[-300:])
    out = helm("template", "busboard", chart, "-n", "busboard")
    if out.returncode != 0:
        raise Fail("helm template cannot render the chart.", actual=out.stderr.strip()[-300:])
    j = subprocess.run(["kubectl", "create", "--dry-run=client", "-o", "json", "-f", "-"], input=out.stdout,
                       capture_output=True, text=True, timeout=60)
    objs, dec, text, i = [], json.JSONDecoder(), j.stdout, 0
    while i < len(text):
        while i < len(text) and text[i].isspace():
            i += 1
        if i < len(text):
            obj, i = dec.raw_decode(text, i)
            objs.append(obj)
    workloads = [o for o in objs if o["kind"] in ("Deployment", "StatefulSet")]
    if len(workloads) != 5:
        raise Fail("The chart should render Busboard's five workloads.", expected=5, actual=[o["metadata"]["name"] for o in workloads])
    for o in workloads:
        labels = o["metadata"].get("labels", {})
        if labels.get("app.kubernetes.io/managed-by") != "Helm" or not labels.get("helm.sh/chart", "").startswith("busboard-"):
            raise Fail(f"{o['kind']} {o['metadata']['name']} lacks the chart's labels (the busboard.labels helper).",
                       expected="managed-by Helm, helm.sh/chart busboard-<version>", actual=labels)
    bad = helm("template", "busboard", chart, "-n", "busboard", "--set", "api.replicas=two")
    if bad.returncode == 0 or "replicas" not in bad.stderr:
        raise Fail("--set api.replicas=two should be refused by values.schema.json before anything renders.",
                   expected="a schema error about /api/replicas", actual=(bad.stderr or "rendered without complaint").strip()[-200:])
    return "The chart lints clean, labels every object, and its schema refuses replicas=two before anything reaches the cluster."


def release_lifecycle(here: str) -> str:
    rel = helm("list", "-n", "busboard", "-o", "json")
    releases = {r["name"]: r for r in json.loads(rel.stdout or "[]")}
    r = releases.get("busboard")
    if not r or r.get("status") != "deployed":
        raise Fail("There is no deployed Helm release busboard in busboard.", expected="busboard deployed", actual=r or "none")
    if int(r.get("revision", 0)) < 3:
        raise Fail("The release should have been upgraded and rolled back at least once (revision 3 or more).",
                   expected=">= 3", actual=r.get("revision"))
    hist = json.loads(helm("history", "busboard", "-n", "busboard", "-o", "json").stdout or "[]")
    if not any("Rollback" in h.get("description", "") for h in hist):
        raise Fail("The release's history has no rollback yet.", expected="a 'Rollback to N' revision",
                   actual=[h.get("description", "")[:40] for h in hist])
    test = helm("test", "busboard", "-n", "busboard", timeout=240)
    if test.returncode != 0:
        raise Fail("helm test busboard failed: the test pod could not get arrivals through the API.", actual=(test.stdout + test.stderr).strip()[-250:])
    return f"Release busboard, revision {r['revision']}: upgraded, rolled back, and its own test passes."

"""Chapter 22: Busboard as a Helm chart (lint, labels, a schema that refuses bad values) and a release's life
(upgrade, rollback, test)."""
import json
import os
import re
import shutil
import subprocess
import tempfile

from common import Fail


def helm(*args: str, timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(["helm", *args], capture_output=True, text=True, timeout=timeout)


def _objects(rendered: str) -> list[dict]:
    """The rendered manifests as JSON, read by kubectl itself (nothing is sent to the cluster)."""
    j = subprocess.run(["kubectl", "create", "--dry-run=client", "-o", "json", "-f", "-"], input=rendered,
                       capture_output=True, text=True, timeout=60)
    if j.returncode != 0:
        raise Fail("The chart renders, but kubectl cannot read the result.", expected="valid manifests", actual=j.stderr.strip()[-300:])
    objs, dec, text = [], json.JSONDecoder(), j.stdout.strip()
    while text:
        obj, end = dec.raw_decode(text)
        objs.append(obj)
        text = text[end:].strip()
    return objs


def _refuses(chart: str, value: str, how: str, why: str) -> None:
    r = helm("template", "busboard", chart, "-n", "busboard", *how.split(), f"api.replicas={value}")
    if r.returncode == 0:
        raise Fail(f"The schema lets api.replicas={value} pass. {why}", expected="refused by values.schema.json", actual="rendered without a complaint")
    if "/api/replicas" not in r.stderr:
        raise Fail(f"Helm stopped at api.replicas={value}, but not because of the rule for replicas.", expected="an error at '/api/replicas'", actual=r.stderr.strip()[-250:])


def _lint_fault(text: str) -> tuple[str, str]:
    """What `helm lint` found, in one line, and a tip that fits it."""
    if m := re.search(r"_helpers\.tpl:(\d+):\d+\s+executing [^\n]* at <([^<>]+)>:\s+(nil pointer[^\n]*)", text):
        return f"line {m.group(1)}, at <{m.group(2)}>: {m.group(3)}", (
            f"Helm does not know `{m.group(2)}`, in line {m.group(1)} of templates/_helpers.tpl. Look for a slip of the keyboard; big and small letters count.")
    if m := re.search(r"parse error at \(busboard/([^)]*)\): [^\n]*", text):
        return m.group(0), "It cannot read the template itself. A gap has two braces on each side, and the name in it begins with a dot: {{ .Values.board.city }}."
    said = " ".join(next((ln for ln in text.splitlines() if "ERROR" in ln), text.strip()[-300:]).replace("[ERROR]", "").split())[:300]
    if "metaschema" in text:
        rule = re.search(r"- at '[^']*': (?:value must|got)[^\n]*", text)
        return (rule.group(0)[2:] if rule else said), "values.schema.json has a rule that JSON Schema does not know. Whole numbers are of the type integer, and a limit is a number without quotes."
    if "invalid character" in text:
        return said, "values.schema.json is not valid JSON any more. Names and texts stand in double quotes, and there is a comma between two rules, but none after the last."
    if re.search(r"mapping|did not find|tab character", text):
        return said, "The finished text is not valid YAML. In _helpers.tpl every label begins at the left edge (the templates do the indenting), and has a colon and a space before its value."
    return said, ""


def chart_quality(here: str) -> str:
    chart = os.path.join(here, "charts", "busboard")
    lint = helm("lint", chart)
    if lint.returncode != 0:
        said, tip = _lint_fault((lint.stdout + lint.stderr).replace(chart + "/", ""))
        raise Fail(f"`helm lint charts/busboard` finds an error. {tip}".strip(), expected="0 chart(s) failed", actual=said)
    # Another release name and another chart version than the learner's own: fixed texts in the labels show up at once.
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "busboard")
        shutil.copytree(chart, copy)
        meta = open(os.path.join(copy, "Chart.yaml"), encoding="utf-8").read()
        open(os.path.join(copy, "Chart.yaml"), "w", encoding="utf-8").write(re.sub(r"(?m)^version:.*$", "version: 7.7.7", meta))
        out = helm("template", "other-name", copy, "-n", "busboard")
        if out.returncode != 0:
            raise Fail("helm template cannot render the chart.", expected="manifests", actual=out.stderr.strip()[-300:])
        objs = _objects(out.stdout)
    workloads = sorted(o["metadata"]["name"] for o in objs if o["kind"] in ("Deployment", "StatefulSet"))
    if workloads != ["api", "cache", "db", "feed", "web"]:
        raise Fail("The chart should render Busboard's five workloads.", expected=["api", "cache", "db", "feed", "web"], actual=workloads)
    want = {"app.kubernetes.io/part-of": ("busboard", "always the same text"), "app.kubernetes.io/managed-by": ("Helm", "the tool that installs"),
            "app.kubernetes.io/instance": ("other-name", "the name of the release"), "helm.sh/chart": ("busboard-7.7.7", "the chart's name, a dash and its version")}
    for o in objs:
        labels = o["metadata"].get("labels") or {}
        for key, (value, what) in want.items():
            if labels.get(key) == value:
                continue
            if key not in labels:
                raise Fail(f"{o['kind']} {o['metadata']['name']} has no label {key}. The piece busboard.labels in templates/_helpers.tpl should write it for every object.",
                           expected=f"{key}: {what}", actual=sorted(k for k in labels if k != "app.kubernetes.io/component") or "no labels from the helper")
            if not labels[key] or str(labels[key]).strip("-") != str(labels[key]):      # .Release.name: no error, only nothing
                raise Fail(f"The label {key} comes out {'empty' if not labels[key] else 'half empty'}: a name in one of the gaps means nothing to Helm. After the dot, each of Helm's own names "
                           "begins with a big letter: .Release.Name, .Chart.Version.", expected=f"{key}: {what}", actual=f"{key}: {labels[key] or ''}")
            raise Fail(f"Check rendered the chart for a release named other-name, as version 7.7.7, and the label {key} did not follow. It should be {what}, and come from Helm, "
                       "not from the keyboard.", expected=f"{key}: {value}", actual=f"{key}: {labels[key]}")
    _refuses(chart, "two", "--set", "A number of copies is a number.")
    _refuses(chart, "0", "--set-json", "With no copy at all, there is no board.")
    _refuses(chart, "5", "--set-json", "Four is the most that this cluster has room for.")
    _refuses(chart, "2.5", "--set-json", "There are no half copies: which type means whole numbers?")
    for n in (1, 4):
        r = helm("template", "busboard", chart, "-n", "busboard", "--set", f"api.replicas={n}")
        if r.returncode != 0:
            raise Fail(f"The schema refuses api.replicas={n}, which is a good value.", expected="1, 2, 3 and 4 are allowed", actual=r.stderr.strip()[-250:])
    return "The chart lints clean, every object gets its labels from the release and the chart, and the schema takes whole numbers from 1 to 4 and nothing else."


def _values(revision: int) -> dict | None:
    r = helm("get", "values", "busboard", "-n", "busboard", "--all", "--revision", str(revision), "-o", "json")
    return json.loads(r.stdout or "{}") if r.returncode == 0 else None


def release_lifecycle(here: str) -> str:
    asked = helm("list", "-n", "busboard", "-o", "json")       # Helm 4 lists the failed ones by itself
    if asked.returncode != 0:
        raise Fail("Check could not ask Helm for the releases in busboard.", expected="a list", actual=asked.stderr.strip()[-200:])
    releases = {r["name"]: r for r in json.loads(asked.stdout or "[]")}
    r = releases.get("busboard")
    if not r:
        raise Fail("There is no Helm release named busboard in the namespace busboard yet.", expected="busboard, deployed", actual=sorted(releases) or "no release")
    if str(r.get("status")).startswith("pending"):
        cut = f"An earlier Helm command was cut off in the middle: the release busboard is {r['status']}, and Helm refuses every further upgrade. "
        good = [h for h in json.loads(helm("history", "busboard", "-n", "busboard", "-o", "json").stdout or "[]") if h.get("status") in ("deployed", "superseded")]
        if good:
            raise Fail(cut + "Roll back to the last revision that was deployed; `helm history busboard -n busboard` shows its number.", expected="deployed", actual=r["status"])
        raise Fail(cut + "No revision was ever deployed, so there is nothing to roll back to. Remove Helm's note of the unfinished revision, a Secret: `kubectl delete secret -n busboard "
                   f"-l owner=helm,name=busboard,status={r['status']}`. Then run the install command of this task again.", expected="deployed", actual=r["status"])
    if r.get("status") != "deployed":
        raise Fail(f"The release busboard exists, and its last change did not work: its status is {r.get('status')}. `helm history busboard -n busboard` says why. The install command "
                   "of this task, with both flags, goes on from there.", expected="deployed", actual=r.get("status"))
    hist = json.loads(helm("history", "busboard", "-n", "busboard", "-o", "json").stdout or "[]")
    back = [(int(h["revision"]), int(m.group(1))) for h in hist if (m := re.search(r"Rollback to (\d+)", h.get("description", "")))]
    if not back:
        raise Fail("The history of the release has no rollback yet." + (" There is no upgrade to take back either." if len(hist) < 2 else ""), expected="a revision 'Rollback to ...'",
                   actual=[f"{h['revision']} {h.get('description', '')[:40]}" for h in hist])
    restored = None
    for at, to in back:   # what ran just before the rollback, and what it went back to
        before, after = _values(at - 1), _values(at)
        if before is None or after is None:
            continue
        restored = restored or before != after
    if restored is False:
        at, to = back[-1]
        raise Fail(f"Your rollback went to revision {to}, and brought nothing back: the settings before it and after it are the same. Upgrade with another refresh time, then go back to "
                   "the revision that ran before that upgrade. `helm history busboard -n busboard` shows both.", expected="other settings after the rollback than before it",
                   actual=f"revision {at} has the same settings as revision {at - 1}")
    if restored is None:
        raise Fail("Helm no longer has the revisions around your rollback (it keeps the last ten). Upgrade once more, and roll that back.", expected="an upgrade and its rollback", actual=f"{len(hist)} revisions, none of them")
    refresh = (_values(int(r["revision"])) or {}).get("board", {}).get("refreshSeconds")
    if refresh == 10:
        raise Fail("The board still asks every 10 seconds: the revision that runs now is the upgraded one. Roll back to the one before it.", expected="refreshSeconds: 3", actual="refreshSeconds: 10")
    test = helm("test", "busboard", "-n", "busboard", timeout=240)
    if test.returncode != 0:
        raise Fail("`helm test busboard -n busboard` fails: its pod got no arrivals from the API. Read its log: kubectl logs busboard-test-board -n busboard.", expected="Phase: Succeeded",
                   actual=(test.stdout + test.stderr).strip()[-250:])
    return f"Release busboard, revision {r['revision']}: upgraded, really rolled back, and its own test passes."

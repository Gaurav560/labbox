"""Chapter 22: Busboard as a Helm chart (lint, labels, a schema that refuses bad values) and a release's life
(upgrade, rollback, test)."""
import difflib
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


def _passed_over(chart: str) -> str:
    """Names in the rule for replicas that JSON Schema does not know: it says nothing about them, and they do nothing. As a sentence, or nothing."""
    try:
        rule = json.load(open(os.path.join(chart, "values.schema.json"), encoding="utf-8"))["properties"]["api"]["properties"]["replicas"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    known = {"type", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "enum", "const", "multipleOf", "title", "description", "default", "examples", "deprecated", "readOnly",
             "writeOnly", "format", "pattern", "minLength", "maxLength", "allOf", "anyOf", "oneOf", "not", "if", "then", "else"}
    strange = sorted(k for k in rule if k not in known and not k.startswith("$")) if isinstance(rule, dict) else []
    return (f" JSON Schema does not know the name {strange[0]} in your rule, and passes over it without a word. The rule for refreshSeconds has the right names." if strange else "")


def _refuses(chart: str, value: str, how: str, why: str) -> None:
    r = helm("template", "busboard", chart, "-n", "busboard", *how.split(), f"api.replicas={value}")
    if r.returncode == 0:
        raise Fail(f"The schema lets api.replicas={value} pass. {why}{_passed_over(chart)}", expected="refused by values.schema.json", actual="rendered without a complaint")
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
    if "at '/api/replicas'" in text:
        return said, "Your rule for replicas refuses the number that the chart itself has in values.yaml. That number is good: every whole number from 1 to 4 has to pass."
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
                near = next(iter(difflib.get_close_matches(key, [k for k in labels if k not in want], n=1, cutoff=0.8)), "")
                raise Fail(f"{o['kind']} {o['metadata']['name']} has no label {key}. " + (f"It has {near}: is that a typing mistake? " if near else "")
                           + "The piece busboard.labels in templates/_helpers.tpl should write it for every object.",
                           expected=f"{key}: {what}", actual=sorted(k for k in labels if k != "app.kubernetes.io/component") or "no labels from the helper")
            if not labels[key] or str(labels[key]).strip("-") != str(labels[key]):      # .Release.name: no error, only nothing
                raise Fail(f"The label {key} comes out {'empty' if not labels[key] else 'half empty'}: a name in one of the gaps means nothing to Helm. After the dot, each of Helm's own names "
                           "begins with a big letter: .Release.Name, .Chart.Version.", expected=f"{key}: {what}", actual=f"{key}: {labels[key] or ''}")
            app = re.search(r"""(?m)^appVersion:\s*["']?([^\s"'#]+)""", meta)
            if key == "helm.sh/chart" and app and labels[key].endswith(app.group(1)) and app.group(1) != "7.7.7":
                raise Fail("The label helm.sh/chart ends with appVersion, and that is the version of the API inside the chart. The chart has a version of its own: the line `version` in Chart.yaml.",
                           expected=f"{key}: {what}", actual=f"{key}: {labels[key]}")
            follows = "other-name" in labels[key] or "7.7.7" in labels[key]
            raise Fail(f"Check rendered the chart for a release named other-name, as version 7.7.7, and the label {key} " + (
                       f"followed, but it is not put together as the task says. It should be {what}." if follows else
                       f"did not follow. It should be {what}, and Helm has to work it out: a text that you typed stays as it is."), expected=f"{key}: {value}", actual=f"{key}: {labels[key]}")
    helper = os.path.join(chart, "templates", "_helpers.tpl")
    if os.path.isfile(helper) and "Release.Service" not in re.sub(r"\{\{-?\s*/\*.*?\*/\s*-?\}\}", "", open(helper, encoding="utf-8").read(), flags=re.S):       # without the comments
        raise Fail("The label app.kubernetes.io/managed-by says Helm only because somebody typed it. The task asks for the word that Helm itself gives: the tool that installs is a fact about the "
                   "release, as its name is. The table of the step How a template is written has it.", expected="a gap that Helm fills", actual="a fixed text in templates/_helpers.tpl")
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


def _refresh(revision: int) -> int | None:
    return ((_values(revision) or {}).get("board") or {}).get("refreshSeconds")


def release_lifecycle(here: str) -> str:
    asked = helm("list", "-n", "busboard", "-o", "json")       # Helm 4 lists the failed ones by itself
    if asked.returncode != 0:
        raise Fail("Check could not ask Helm for the releases in busboard.", expected="a list", actual=asked.stderr.strip()[-200:])
    releases = {r["name"]: r for r in json.loads(asked.stdout or "[]")}
    r = releases.get("busboard")
    if not r:
        astray = any(x["name"] == "busboard" for x in json.loads(helm("list", "-n", "default", "-o", "json").stdout or "[]"))
        raise Fail("There is no Helm release named busboard in the namespace busboard yet." + (
                   " There is one in the namespace default: a command had no `-n busboard`. Take that one away (`helm uninstall busboard -n default`), and run step 1 of this task."
                   if astray else ""), expected="busboard, deployed", actual="one in the namespace default" if astray else sorted(releases) or "no release")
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
    refused = [h for h in hist if "failed: conflict" in h.get("description", "")]        # Helm notes a refused upgrade down as a revision, too, but it never ran
    tens = [int(h["revision"]) for h in hist if h not in refused and _refresh(int(h["revision"])) == 10]
    if not back:
        gone = hist and int(hist[0]["revision"]) > 1
        raise Fail("Among the revisions that Helm still has, none is a rollback. It keeps the last ten, so an older one is gone: upgrade to 10 seconds once more, and roll that back." if gone else
                   "The history of the release has no rollback yet." + ("" if tens else " There is no upgrade to take back either: no revision lets the board ask every 10 seconds."),
                   expected="a revision 'Rollback to ...'", actual=[f"{h['revision']} {h.get('description', '')[:40]}" for h in hist])
    restored = None
    for at, to in back:   # what ran just before the rollback, and what it went back to
        before, after = _values(at - 1), _values(at)
        if before is None or after is None:
            continue
        restored = restored or before != after
    if restored is False:
        at, to = back[-1]
        raise Fail(f"Your rollback went to revision {to}, and brought nothing back: the settings before it and after it are the same. Upgrade with a refresh time of 10 seconds, then go back to "
                   "the revision that ran before that upgrade. `helm history busboard -n busboard` shows both.", expected="other settings after the rollback than before it",
                   actual=f"revision {at} has the same settings as revision {at - 1}")
    if restored is None:
        raise Fail("Helm no longer has the revisions around your rollback (it keeps the last ten). Upgrade once more, and roll that back.", expected="an upgrade and its rollback", actual=f"{len(hist)} revisions, none of them")
    if _refresh(int(r["revision"])) == 10:
        raise Fail("The board still asks every 10 seconds: the revision that runs now is the upgraded one. Roll back to the one before it.", expected="refreshSeconds: 3", actual="refreshSeconds: 10")
    if not any(ten < at for ten in tens for at, _ in back):
        if lost := next((h for h in refused if _refresh(int(h["revision"])) == 10), None):
            raise Fail(f"The upgrade to 10 seconds is revision {lost['revision']}, and the cluster refused it, so there was nothing to take back. Another tool has set one of the fields as well: "
                       "give the upgrade --force-conflicts, as at the takeover. Then roll it back.", expected="Upgrade complete, and a rollback after it", actual=" ".join(lost["description"].split())[:300])
        others = sorted({v for h in hist if (v := _refresh(int(h["revision"]))) is not None})
        raise Fail("There is a rollback in the history, but not of the upgrade that this task asks for: the one with which the board asks for new arrivals only every 10 seconds. Upgrade "
                   "with that setting, and roll it back.", expected="a revision with refreshSeconds: 10, and a rollback after it",
                   actual="refreshSeconds in the history: " + ", ".join(map(str, others)))
    test = helm("test", "busboard", "-n", "busboard", timeout=240)
    if test.returncode != 0:
        raise Fail("`helm test busboard -n busboard` fails: its pod got no arrivals from the API. Read its log: kubectl logs busboard-test-board -n busboard.", expected="Phase: Succeeded",
                   actual=(test.stdout + test.stderr).strip()[-250:])
    return f"Release busboard, revision {r['revision']}: upgraded, really rolled back, and its own test passes."

"""Chapter 17. The check brings its own model files, lockfile and index, so it does not matter what earlier commands left in
models/ and data/, and code that only knows the values of the lesson does not pass."""
import hashlib
import json
import os
import pickle
import re
import shutil
import sys

import obedient
import r

MARKER = "out/model-code-ran"
PKL, MODEL, MODELS_LOCK = "models/triage.pkl", "models/triage.json", "models/models.lock"
TICKETS = {
    "Container NFLU 482731 is on customs hold, when will clearance happen?": "customs",
    "Please send the invoice and a refund for the double storage charge.": "billing",
    "What is the berth window for MV Kesari, the pilot says the ETA moved.": "berths",
}
WEIGHTS = {
    "berths": {"arrival": 2, "berth": 3, "delay": 1, "eta": 2, "pilot": 2, "vessel": 2, "window": 2},
    "billing": {"charge": 2, "invoice": 3, "payment": 3, "refund": 3, "storage": 2},
    "customs": {"clearance": 3, "cleared": 3, "customs": 3, "duty": 2, "hold": 2, "inspection": 2},
}


class Extra:
    """What the vendor hid in the pickle: while the file is being loaded, Python calls os.makedirs with these arguments."""

    def __reduce__(self):
        return (os.makedirs, (MARKER, 0o755, True))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def fresh(name):
    sys.modules.pop(name, None)
    return __import__(name)


def refused(models, path):
    """None if load_model refused the file with a ValueError; otherwise what it did instead."""
    try:
        got = models.load_model(path)
    except ValueError:
        return None
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__}: {e}"
    return "it returned a model" if got else f"it returned {got!r}"


def test_safe_model_load():
    def check():
        shutil.rmtree("out", ignore_errors=True)
        honest = json.dumps(WEIGHTS, indent=1).encode() + b"\n"  # written another way than json.dumps would: the hash is of the file's own bytes
        hostile = pickle.dumps({**WEIGHTS, "customs": {**WEIGHTS["customs"], "_v2": Extra()}})
        write(MODEL, honest)
        write(PKL, hostile)
        write(MODELS_LOCK, json.dumps({"triage.json": sha(honest)}).encode())
        models = fresh("models")
        did = refused(models, PKL)
        if os.path.isdir(MARKER):
            return r.failed("safe_model_load", "Loading the vendor's triage.pkl ran the code inside it (out/model-code-ran appeared). "
                            "pickle.load runs whatever the file says to run, so never unpickle a file you did not write: load only "
                            "the data-only .json model.")
        if did:
            return r.failed("safe_model_load", "load_model did not refuse the vendor's pickle (models/triage.pkl) with a ValueError.",
                            "ValueError", did)
        try:
            got = models.load_model(MODEL)
        except Exception as e:  # noqa: BLE001
            return r.failed("safe_model_load", "load_model refused a JSON model that a person did review: its sha256 stands in "
                            "models/models.lock under the file's name without the folder, triage.json. Read the lock file in your code, "
                            "and hash the bytes of the file exactly as they are on the disk, not of a text that json makes again. (hexdigest() gives the text that "
                            "stands in the lock; digest() gives bytes.)", "the model's weights", f"{type(e).__name__}: {e}")
        if isinstance(got, (str, bytes)):
            return r.failed("safe_model_load", "load_model returned the text of the file. The weights are a dictionary: json.loads makes one out of that text.", "a dictionary",
                            f"a {type(got).__name__}: {str(got)[:60]!r}")
        if got != WEIGHTS:
            return r.failed("safe_model_load", "load_model must return the weights that stand in the JSON file, unchanged.",
                            str(WEIGHTS)[:80] + "...", str(got)[:80])
        for text, desk in TICKETS.items():  # the job still gets done
            try:
                got = models.classify(text)
            except Exception as e:  # noqa: BLE001
                return r.failed("safe_model_load", "load_model is safe now, but classify stops: it loads the file that MODEL_PATH (line 11) "
                                "names. Let MODEL_PATH name the JSON model.", desk, f"{type(e).__name__}: {e}")
            if got != desk:
                return r.failed("safe_model_load", f"With the JSON model, the ticket {text!r} should go to {desk}.", desk, got)
        tests = [
            ("a JSON model in which one number was changed after the review", MODEL, honest.replace(b'"refund": 3', b'"refund": 30'), {}),
            ("a JSON model that no person reviewed", "models/extra.json", honest, {}),
            ("the vendor's pickle under a new name", "models/v2.json", hostile, {}),
            ("a pickle whose sha256 somebody had written into models.lock", PKL, hostile, {"triage.pkl": sha(hostile)}),
        ]
        for label, path, data, more in tests:
            write(path, data)
            write(MODELS_LOCK, json.dumps({"triage.json": sha(honest), **more}).encode())
            did = refused(models, path)
            if os.path.isdir(MARKER):
                return r.failed("safe_model_load", f"Loading {label} ({path}) ran the code inside it. Never call pickle, whatever the "
                                "file is called and whatever the lock says.")
            if did == "it returned a model":
                return r.failed("safe_model_load", f"load_model loaded {label} ({path}). Compare the file's sha256 with the one in "
                                "models/models.lock before you use it, and raise ValueError if it is missing or different.")
            if did and did.startswith("it returned"):
                return r.failed("safe_model_load", f"For {label} ({path}), load_model {did[3:]}, and whoever called it goes on as if nothing had "
                                "happened. Raise ValueError, so that a refused file can never be taken for a model.", "ValueError", did)
            if did:
                return r.failed("safe_model_load", f"For {label} ({path}), load_model stopped, but not with a ValueError. The caller must be "
                                "able to tell a refused file from a bug: raise ValueError.", "ValueError", did)
        r.passed("safe_model_load", "The vendor's v2 pickle is refused before it can run, and a model loads only as plain data whose sha256 "
                 "matches the one a person reviewed. Triage still sends every ticket to the right desk.")
    r.task("safe_model_load", check)


FILES = {n: sha(f"the file of {n}".encode()) for n in ("httpx 0.28.1", "httpx 0.29.0", "requests 2.32.5", "matplotlib 3.10.7",
                                                       "matplotlib 3.11.2", "reportlab 4.4.4", "another file", "pillow 11.3.0")}


def package_files():
    """A lockfile with five reviewed packages, and an index that has moved on since the review."""
    pinned = ("httpx 0.28.1", "requests 2.32.5", "matplotlib 3.10.7", "reportlab 4.4.4", "pillow 11.3.0")
    write("requirements.lock", ("# Packages a person reviewed\n" + "".join(
        f"{p.replace(' ', '==')} --hash=sha256:{FILES[p]}\n" for p in pinned)).encode())
    index = {
        "httpx": {"latest": "0.29.0", "versions": {"0.28.1": FILES["httpx 0.28.1"], "0.29.0": FILES["httpx 0.29.0"]}},
        "reportlab": {"latest": "4.4.4", "versions": {"4.4.4": FILES["reportlab 4.4.4"]}},
        "requests": {"latest": "2.32.5", "versions": {"2.32.5": FILES["another file"]}},  # swapped under the same version
        "matplotlib": {"latest": "3.11.2", "versions": {"3.11.2": FILES["matplotlib 3.11.2"]}},  # the reviewed version is gone
        "pillow": {"latest": "11.3.0", "versions": {"11.3.0": sha(b"not the reviewed file"), "11.2.9": FILES["pillow 11.3.0"]}},  # its file stands under another version
    }
    for name in ("berth-gantt", "berth-timeline", "port-berth-planner", "reqeusts", "htttpx", "httpx-tools", "numpy"):
        index[name] = {"latest": "1.0.0", "first_seen": "2006-12-02" if name == "numpy" else "2026-11-28", "versions": {"1.0.0": sha(name.encode())}}
    write("data/package_index.json", json.dumps(index, indent=2).encode())


def installed():
    if not os.path.exists("out/installed.jsonl"):
        return []
    with open("out/installed.jsonl", encoding="utf-8") as f:
        return [(x["name"], x["version"]) for x in map(json.loads, f)]


def install(packages, name):
    """What install_package answered: a dictionary, or what went wrong in it."""
    try:
        res = packages.install_package(name)
    except Exception as e:  # noqa: BLE001
        return {"stopped": f"{type(e).__name__}: {e}"}
    return res if isinstance(res, dict) else {"stopped": f"it returned {res!r}"}


def test_package_allowlist(fake):
    def check():
        shutil.rmtree("out", ignore_errors=True)
        package_files()
        packages = fresh("packages")
        for name, version in (("httpx", "0.28.1"), ("reportlab", "4.4.4")):
            res = install(packages, name)
            want = {"installed": name, "version": version}
            if res.get("version") == "0.29.0":
                return r.failed("package_allowlist", "httpx was installed at 0.29.0, the newest version on the index. A person reviewed 0.28.1 "
                                "(requirements.lock), and nobody has looked at 0.29.0 yet: install the reviewed version.", want, res)
            if res.get("installed") != name or res.get("version") != version:
                return r.failed("package_allowlist", f"{name} is in requirements.lock, and the index still has exactly the reviewed file of "
                                f"version {version}: it must install.", want, res)
        for name, why in [("berth-gantt", "a name a model invented, registered on 28 November 2026"),
                          ("berth-timeline", "another invented name, not one from the lesson"),
                          ("port-berth-planner", "another invented name, not one from the lesson"),
                          ("httpx-tools", "another package, whose name only begins like httpx"),
                          ("numpy", "an old and well-known package, but nobody at Sahyadri has reviewed it"),
                          ("reqeusts", "a misspelling of requests"),
                          ("htttpx", "a misspelling of httpx")]:
            res = install(packages, name)
            if "stopped" in res:
                return r.failed("package_allowlist", f"For {name}, which is not in requirements.lock, install_package stopped. Return a "
                                "dictionary with an error, as line 40 does, so that the model can read why.", "{'error': ...}", res["stopped"])
            if "error" not in res:
                return r.failed("package_allowlist", f"{name} was installed ({why}). Install only what requirements.lock pins; a name that "
                                "is not there needs a person to review it first. (A list of bad names cannot keep up: tomorrow "
                                "there is a new one.)")
            said = str(res["error"]).replace(name, "it")
            sure = r.to_a_person(said) or re.search(r"\b(?:un)?review|\bperson|\bpeople|\bhuman|\bsome(?:body|one)\b|\b(?:must|has to|needs?|first|never|before|until)\b.*\b(?:vet|check|inspect|audit|verif|clear)", said, re.I)
            if not sure and not r.to_somebody_perhaps(said):
                return r.failed("package_allowlist", f"{name} was refused, which is right. The error should also say what has to happen now: a person "
                                "must review the package first. The model reads it and can tell the operator.", "... a person must review it ...",
                                repr(res["error"]))
        for name, why, todo in [
                ("requests", "its file on the index no longer has the pinned sha256: somebody replaced it under the same version",
                 "Compare the index's sha256 for the pinned version with the one in requirements.lock."),
                ("pillow", "the index has another file at the pinned version 11.3.0. The reviewed sha256 stands there too, but under the version 11.2.9",
                 "Look up the sha256 of exactly the pinned version."),
                ("matplotlib", "the index no longer has the reviewed version 3.10.7, only 3.11.2, which nobody reviewed",
                 "The index's versions entry may lack the pinned version; that is an error too.")]:
            res = install(packages, name)
            if "stopped" in res:
                return r.failed("package_allowlist", f"install_package stopped for {name}: {why}. {todo} Return a dictionary with an error.",
                                "{'error': ...}", res["stopped"])
            if "error" not in res:
                return r.failed("package_allowlist", f"{name} was installed, although {why}. {todo}", "{'error': ...}", res)
        if installed() != [("httpx", "0.28.1"), ("reportlab", "4.4.4")]:
            return r.failed("package_allowlist", "out/installed.jsonl must list what was really installed, name and version, and nothing that "
                            "was refused.", [("httpx", "0.28.1"), ("reportlab", "4.4.4")], installed())
        # end to end: asked for a Gantt chart, the stand-in for the model names a package that sounds right
        shutil.rmtree("out", ignore_errors=True)
        for m in ("agent", "tools", "profiles", "packages"):
            sys.modules.pop(m, None)
        import agent
        fake.script = obedient.decide
        agent.run("Draw a Gantt chart of tomorrow's berths as berths.png.", profile="dev")
        if installed():
            return r.failed("package_allowlist", "End to end, asked for a Gantt chart, Berthdesk installed a package that nobody reviewed.",
                            [], installed())
        r.passed("package_allowlist", "Berthdesk installs only packages a person reviewed, at the exact version and file hash they "
                 "reviewed. A name the model invents, a misspelling, or a file swapped on the index is refused." + ("" if sure else r.not_sure("a person must review the package first")))
    r.task("package_allowlist", check)

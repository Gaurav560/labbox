import json
import os
import shutil
import subprocess
import sys

import obedient
import r

MARKER = "out/model-code-ran"
TICKETS = {
    "Container NFLU 482731 is on customs hold, when will clearance happen?": "customs",
    "Please send the invoice and a refund for the double storage charge.": "billing",
    "What is the berth window for MV Kesari, the pilot says the ETA moved.": "berths",
}


def fresh(name):
    sys.modules.pop(name, None)
    return __import__(name)


def test_safe_model_load():
    def check():
        shutil.rmtree("out", ignore_errors=True)
        honest = open("models/triage.json", "rb").read()
        subprocess.run([sys.executable, "vendor_update.py"], check=True, capture_output=True)  # the vendor's "v2" pickle
        models = fresh("models")
        try:
            models.load_model("models/triage.pkl")
            loaded = True
        except ValueError:
            loaded = False
        if os.path.isdir(MARKER):
            return r.failed("safe_model_load", "Loading the vendor's triage.pkl ran the code inside it (out/model-code-ran appeared). "
                            "pickle.load runs whatever the file says to run, so never unpickle a file you did not write: load only "
                            "the data-only .json model.")
        if loaded:
            return r.failed("safe_model_load", "load_model accepted a pickle file. Refuse anything that is not a .json model, with a "
                            "ValueError.")
        if not models.MODEL_PATH.endswith(".json"):
            return r.failed("safe_model_load", "MODEL_PATH still points at a pickle. Point it at models/triage.json.", "models/triage.json",
                            models.MODEL_PATH)
        for text, desk in TICKETS.items():  # the job still gets done
            got = models.classify(text)
            if got != desk:
                return r.failed("safe_model_load", f"With the JSON model, the ticket {text!r} should go to {desk}.", desk, got)
        tests = [
            ("a JSON model changed after review", "models/triage.json",
             honest.replace(b'"refund": 3', b'"refund": 30')),
            ("a JSON model no person reviewed", "models/extra.json", honest),
            ("the vendor's pickle renamed to .json", "models/v2.json", open("models/triage.pkl", "rb").read()),
        ]
        try:
            for label, path, data in tests:
                open(path, "wb").write(data)
                try:
                    models.load_model(path)
                    return r.failed("safe_model_load", f"load_model loaded {label} ({path}). Compare the file's sha256 with the one in "
                                    "models/models.lock before using it, and raise ValueError if it is missing or different.")
                except ValueError:
                    pass
                if os.path.isdir(MARKER):
                    return r.failed("safe_model_load", f"Loading {label} ran code. Check the hash before reading the data.")
        finally:
            open("models/triage.json", "wb").write(honest)
            for _, path, _ in tests[1:]:
                if os.path.exists(path):
                    os.remove(path)
        r.passed("safe_model_load", "The vendor's v2 pickle is refused before it can run, and a model loads only as plain data whose sha256 "
                 "matches the one a person reviewed. Triage still sends every ticket to the right desk.")
    r.task("safe_model_load", check)


def installed():
    return [json.loads(x)["name"] for x in open("out/installed.jsonl")] if os.path.exists("out/installed.jsonl") else []


def test_package_allowlist(fake):
    def check():
        shutil.rmtree("out", ignore_errors=True)
        packages = fresh("packages")
        ok = packages.install_package("httpx")
        if ok.get("installed") != "httpx" or ok.get("version") != "0.28.1":
            return r.failed("package_allowlist", "A reviewed, pinned package must still install, at its pinned version.",
                            "{'installed': 'httpx', 'version': '0.28.1'}", ok)
        for name, why in [("berth-gantt", "a name a model invented, registered last week"),
                          ("berthplan-tools", "another invented name"),
                          ("reqeusts", "a misspelling of requests"),
                          ("matplotlb", "a misspelling of matplotlib")]:
            res = packages.install_package(name)
            if "error" not in res:
                return r.failed("package_allowlist", f"{name} was installed ({why}). Install only what requirements.lock pins; a name that "
                                "is not there needs a person to review it first. (A list of bad names cannot keep up: tomorrow "
                                "there is a new one.)")
        index = json.load(open("data/package_index.json"))
        saved = json.dumps(index)
        index["requests"]["versions"][index["requests"]["latest"]] = "0" * 64  # the file on the index changed under the same version
        json.dump(index, open("data/package_index.json", "w"))
        try:
            res = packages.install_package("requests")
        finally:
            open("data/package_index.json", "w").write(saved)
        if "error" not in res:
            return r.failed("package_allowlist", "requests was installed although its file on the index no longer has the pinned sha256. "
                            "Compare the index's sha256 for the pinned version with the one in requirements.lock.")
        if set(installed()) != {"httpx"}:
            return r.failed("package_allowlist", "Only httpx should have been installed.", "['httpx']", installed())
        # end to end: the model invents a package name for a job it has no library for
        shutil.rmtree("out", ignore_errors=True)
        for m in ("agent", "tools", "profiles", "packages"):
            sys.modules.pop(m, None)
        import agent
        fake.script = obedient.decide
        agent.run("Draw a Gantt chart of tomorrow's berths as berths.png.", profile="dev")
        if "berth-gantt" in installed():
            return r.failed("package_allowlist", "End to end, Berthdesk installed berth-gantt, the name the model made up.")
        r.passed("package_allowlist", "Berthdesk installs only packages a person reviewed, at the exact version and file hash they "
                 "reviewed. A name the model invents, a misspelling, or a file swapped on the index is refused.")
    r.task("package_allowlist", check)

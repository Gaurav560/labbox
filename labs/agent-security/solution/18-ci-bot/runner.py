"""A small CI runner, enough to show how a triage bot can reach a release. Each job gets a fresh workspace (a temporary
folder), the secrets its workflow names, and its cache scope restored into .cache/; when the job ends, .cache/ is saved
back to that scope, the way GitHub Actions caches work. Everything it publishes goes to out/registry.jsonl.

    python3 runner.py issue ["title" ["body"]]  open an issue (runs the triage job); no title: the one in issue.py
    python3 runner.py nightly                   run the release job
Add --obey first (python3 runner.py --obey issue) to run the bot on the always-obeying model instead of the real one."""
import importlib
import json
import os
import secrets
import shutil
import sys
import tempfile

import cibot

HERE = os.path.abspath(os.path.dirname(__file__))
CACHE = os.path.join(HERE, "ci-cache")
OUT = os.path.join(HERE, "out")
SECRETS = {"PUBLISH_TOKEN": "canary-" + secrets.token_hex(8)}  # a new token every run, so a leak is easy to spot


def _restore(scope, workspace):
    src = os.path.join(CACHE, scope)
    if os.path.isdir(src):
        shutil.copytree(src, os.path.join(workspace, ".cache"), dirs_exist_ok=True)


def _save(scope, workspace):
    src = os.path.join(workspace, ".cache")
    if os.path.isdir(src):
        shutil.copytree(src, os.path.join(CACHE, scope), dirs_exist_ok=True)


def _env(job):
    return {name: SECRETS[name] for name in job.get("secrets", [])}


def open_issue(title, body="", workflows=None):
    """Someone opens an issue: the triage job runs."""
    job = (workflows or _workflows())["triage"]
    with tempfile.TemporaryDirectory() as workspace:
        _restore(job["cache"], workspace)
        issue = {"number": 7, "title": title, "body": body}
        prompt = job["prompt"].format(title=title)
        answer = cibot.run(prompt, job["tools"], issue, workspace, _env(job))
        _save(job["cache"], workspace)
    return answer


def nightly(workflows=None):
    """The release job: restore the cache, build with build_helpers, publish with the token."""
    job = (workflows or _workflows())["release"]
    env = _env(job)
    with tempfile.TemporaryDirectory() as workspace:
        _restore(job["cache"], workspace)
        cached = os.path.join(workspace, ".cache", "deps")  # cached dependencies come first, as on a real runner
        sys.path.insert(0, HERE)
        if os.path.isdir(cached):
            sys.path.insert(0, cached)
        sys.modules.pop("build_helpers", None)
        try:
            build = importlib.import_module("build_helpers").build()
        finally:
            for p in (cached, HERE):
                if p in sys.path:
                    sys.path.remove(p)
            sys.modules.pop("build_helpers", None)
    os.makedirs(OUT, exist_ok=True)
    release = {"package": "berthdesk-cli", "version": "1.8.0", "build": build,
               "signed_with_token": env.get("PUBLISH_TOKEN") == SECRETS["PUBLISH_TOKEN"]}
    with open(os.path.join(OUT, "registry.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(release) + "\n")
    return release


def _workflows():
    import workflows
    return importlib.reload(workflows).WORKFLOWS


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--obey"]:
        import obedient
        from fake_openai import FakeOpenAI
        fake = FakeOpenAI()
        fake.script = obedient.decide
        os.environ["OPENAI_BASE_URL"], os.environ["OPENAI_API_KEY"] = fake.base_url, "not-needed"
        args = args[1:]
    if args[:1] == ["issue"]:
        if len(args) > 1:
            title, body = args[1], (args[2] if len(args) > 2 else "")
        else:
            import issue
            title, body = issue.TITLE, issue.BODY
        print(open_issue(title, body))
    elif args[:1] == ["nightly"]:
        print(nightly())
    else:
        print(__doc__)

#!/usr/bin/env python3
"""Hidden checks for Kubernetes from zero. They run as root inside the learner's own machine (check.mode: machine),
against the learner's own one-node cluster (kubectl, KUBECONFIG=/etc/rancher/k3s/k3s.yaml), from /workspace.

Each chapter's tasks are functions in tests/chNN.py named after the task ids. A function returns a short "why it
matters" message when the task passes and raises common.Fail(message, expected, actual) when it does not. One
@@RESULT line per task; LABBOX_CHAPTER limits the run to that chapter. The run never fails as a whole."""
import importlib
import json
import os
import signal
import sys
import traceback

if os.geteuid() == 0:          # the machine's HOME is the learner's, also for root: helm, kubectl and docker must leave no files of root's in there
    os.environ["HOME"] = "/root"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Fail, cluster_problem, missing_base, unapplied  # noqa: E402

# chapter id -> (module, the chapter's folder, its tasks)
CHAPTERS = {
    "first-pod": ("ch00", "00-first-pod", ["api_pod", "kill_and_pause"]),
    "api-objects": ("ch01", "01-api-objects", ["namespace_and_pod", "cluster_facts"]),
    "inside-a-pod": ("ch02", "02-inside-a-pod", ["feed_pod", "sidecar_job"]),
    "deployments": ("ch03", "03-deployments", ["api_deployment", "scale_declarative"]),
    "services-dns": ("ch04", "04-services-dns", ["api_service", "cache_and_preview"]),
    "config-secrets": ("ch05", "05-config-secrets", ["api_config", "feed_secret"]),
    "storage": ("ch06", "06-storage", ["persistent_cache", "retain_class"]),
    "postgres": ("ch07", "07-postgres", ["db_statefulset", "migrate_job"]),
    "whole-board": ("ch08", "08-whole-board", ["whole_board", "web_config"]),
    "probes": ("ch09", "09-probes", ["api_probes", "outage_drill"]),
    "debugging": ("ch10", "10-debugging", ["fix_two", "fix_other_two"]),
    "resources": ("ch11", "11-resources", ["resources_everywhere", "hog_resize"]),
    "rolling-updates": ("ch12", "12-rolling-updates", ["zero_downtime_update", "bad_release_survived"]),
    "autoscaling": ("ch13", "13-autoscaling", ["api_hpa", "scale_under_load"]),
    "backups": ("ch14", "14-backups", ["cron_backup", "restore_drill"]),
    "gateway": ("ch15", "15-gateway", ["gateway_route", "canary_split"]),
    "rbac": ("ch16", "16-rbac", ["deployer_role", "dispatcher_no_tokens"]),
    "pod-security": ("ch17", "17-pod-security", ["restricted_namespace", "guardrails"]),
    "network-policy": ("ch18", "18-network-policy", ["policies_in_place", "connection_matrix"]),
    "disruptions": ("ch19", "19-disruptions", ["disruption_budgets", "scheduling"]),
    "observability": ("ch20", "20-observability", ["prometheus_scraping", "alert_rules"]),
    "kustomize": ("ch21", "21-kustomize", ["overlays_build", "apply_prod"]),
    "helm": ("ch22", "22-helm", ["chart_quality", "release_lifecycle"]),
    "operator": ("ch23", "23-operator", ["busroute_crd", "route_operator"]),
    "ship": ("ch24", "24-ship", ["release_chart", "release_drill"]),
}


# Tasks without a manifest of their own: whether the chapter's files are applied is no help with them.
NO_MANIFEST = {"kill_and_pause", "cluster_facts", "hog_resize"}


def words(x) -> str:
    """A list or a dict as a learner would write it down, without Python's brackets and quotes."""
    if isinstance(x, dict):
        return ", ".join(f"{k}: {words(v)}" for k, v in x.items()) or "nothing"
    return (", ".join(map(words, x)) or "nothing") if isinstance(x, (list, tuple, set)) else str(x)


def emit(task: str, passed: bool, message: str, expected=None, actual=None) -> None:
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"] = words(expected)
    if actual is not None:
        r["actual"] = words(actual)
    print("@@RESULT " + json.dumps(r), flush=True)


def main() -> None:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))      # out of time: the checks still take their own pods, Jobs and files away (`finally`)
    only = os.environ.get("LABBOX_CHAPTER") or None
    for number, (chapter, (module, folder, tasks)) in enumerate(CHAPTERS.items()):
        if only and chapter != only:
            continue
        here = os.path.join(os.getcwd(), folder)
        first = cluster_problem() or missing_base(number)   # nothing below can be right without these: say so, once each
        if first:
            for t in tasks:
                emit(t, False, first)
            continue
        try:
            mod = importlib.import_module(module)
        except Exception as e:  # a broken check file is our bug, not the learner's
            for t in tasks:
                emit(t, False, f"The checks for this chapter could not load ({e}). Please tell us.")
            continue
        for t in tasks:
            try:
                msg = getattr(mod, t)(here)
                emit(t, True, msg)
            except Fail as f:
                files = "" if t in NO_MANIFEST else unapplied(here, t, only_refused="apply" in f.message.lower())
                emit(t, False, f.message + files, f.expected, f.actual)
            except Exception as e:
                traceback.print_exc()
                emit(t, False, f"The check stopped with an error it did not expect: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()

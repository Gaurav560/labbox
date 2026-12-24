#!/usr/bin/env python3
"""Hidden checks for Docker from zero to ship. They run as root inside the learner's own machine (check.mode: machine),
against the containers and images the learner made with their own Docker, from the learner's folder (/workspace).

Each chapter's tasks are functions in tests/chNN.py named after the task ids. A function returns a short "why it
matters" message when the task passes and raises common.Fail(message, expected, actual) when it does not. One
@@RESULT line per task; LABBOX_CHAPTER limits the run to that chapter. The run never fails as a whole."""
import importlib
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from common import Fail  # noqa: E402

# chapter id -> (module, the chapter's folder, its tasks)
CHAPTERS = {
    "why-containers": ("ch00", "00-why-containers", ["run_board_proto", "restart_and_edit"]),
    "namespaces-cgroups": ("ch01", "01-namespaces-cgroups", ["boxed_limits", "oom_answer"]),
    "images-are-layers": ("ch02", "02-images-are-layers", ["pin_digest", "find_layer"]),
    "debugging": ("ch03", "03-debugging", ["fix_entrypoint", "fix_bind_address"]),
    "volumes": ("ch04", "04-volumes", ["postgres_volume", "read_only_proto"]),
    "first-dockerfile": ("ch05", "05-first-dockerfile", ["build_api", "dockerignore"]),
    "layer-cache": ("ch06", "06-layer-cache", ["cache_order", "cache_mount"]),
    "pid1-signals": ("ch07", "07-pid1-signals", ["clean_stop", "no_zombies"]),
    "configuration": ("ch08", "08-configuration", ["env_config", "version_label"]),
    "multi-stage": ("ch09", "09-multi-stage", ["small_image", "test_stage"]),
    "networking": ("ch10", "10-networking", ["wire_by_name", "publish_only_api"]),
    "compose": ("ch11", "11-compose", ["compose_up", "compose_tidy"]),
    "healthchecks": ("ch12", "12-healthchecks", ["healthchecks", "startup_order"]),
    "postgres-redis": ("ch13", "13-postgres-redis", ["migrate_route", "redis_persist"]),
    "dev-loop": ("ch14", "14-dev-loop", ["watch_rules", "profiles_include"]),
    "restarts-limits": ("ch15", "15-restarts-limits", ["limits_everywhere", "feed_restarts"]),
    "logs": ("ch16", "16-logs", ["json_logs", "log_rotation"]),
    "lock-down": ("ch17", "17-lock-down", ["hardened_stack", "docker_group_root"]),
    "secrets": ("ch18", "18-secrets", ["recover_token", "no_leak"]),
    "supply-chain": ("ch19", "19-supply-chain", ["zero_high_cves", "sbom"]),
    "registries": ("ch20", "20-registries", ["push_tags", "prod_digests"]),
    "bake": ("ch21", "21-bake", ["bake_targets", "two_platforms"]),
    "prod-compose": ("ch22", "22-prod-compose", ["two_replicas", "backup_restore"]),
    "ship": ("ch23", "23-ship", ["release_image", "release_stack"]),
}


def fit(text: str, most: int = 500) -> str:
    """The page shows at most 500 characters. Of a longer text keep the beginning and the end, where the reason stands."""
    return text if len(text) <= most else text[:200].rstrip() + " [...] " + text[-(most - 210):].lstrip()


def emit(task: str, passed: bool, message: str, expected=None, actual=None) -> None:
    message = fit(message)
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"] = str(expected)
    if actual is not None:
        r["actual"] = str(actual)
    print("@@RESULT " + json.dumps(r), flush=True)


def main() -> None:
    only = os.environ.get("LABBOX_CHAPTER") or None
    for chapter, (module, folder, tasks) in CHAPTERS.items():
        if only and chapter != only:
            continue
        here = common.HERE = os.path.join(os.getcwd(), folder)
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
                emit(t, False, f.message, f.expected, f.actual)
            except Exception as e:
                traceback.print_exc()
                emit(t, False, f"The check stopped with an error it did not expect: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()

"""Chapter 14: the nightly backup CronJob (run once by the check), and a restore drill whose row counts match."""
import re
import time
import uuid

from common import Fail, get, kubectl, need


def _psql(sql: str, db: str = "postgres") -> str:
    r = kubectl("exec", "db-0", "-n", "busboard", "-c", "postgres", "--", "psql", "-U", "postgres", "-d", db, "-tAc", sql)
    return (r.stdout or r.stderr).strip()


def cron_backup(here: str) -> str:
    cj = need("cronjob", "db-backup", how="Apply k8s/db-backup.yaml (and k8s/backups-pvc.yaml).")
    spec = cj["spec"]
    jt = spec.get("jobTemplate", {}).get("spec", {})
    got = {"schedule": spec.get("schedule"), "timeZone": spec.get("timeZone"), "concurrencyPolicy": spec.get("concurrencyPolicy"),
           "successfulJobsHistoryLimit": spec.get("successfulJobsHistoryLimit"), "failedJobsHistoryLimit": spec.get("failedJobsHistoryLimit"),
           "backoffLimit": jt.get("backoffLimit"), "activeDeadlineSeconds": jt.get("activeDeadlineSeconds")}
    want = {"schedule": "0 2 * * *", "timeZone": "Asia/Kolkata", "concurrencyPolicy": "Forbid", "successfulJobsHistoryLimit": 3,
            "failedJobsHistoryLimit": 1, "backoffLimit": 2, "activeDeadlineSeconds": 300}
    diff = {k: got[k] for k in want if got[k] != want[k]}
    if diff:
        raise Fail("db-backup's settings are not the ones asked for.", expected={k: want[k] for k in diff}, actual=diff)
    need("pvc", "backups", how="Apply k8s/backups-pvc.yaml.")
    name = f"labbox-check-backup-{uuid.uuid4().hex[:5]}"
    kubectl("create", "job", name, "-n", "busboard", "--from=cronjob/db-backup", check=True)
    try:
        for _ in range(90):
            job = get("job", name) or {}
            st = job.get("status", {})
            if st.get("succeeded"):
                break
            if st.get("failed", 0) > jt.get("backoffLimit", 2):
                break
            time.sleep(2)
        logs = kubectl("logs", f"job/{name}", "-n", "busboard").stdout
    finally:
        kubectl("delete", "job", name, "-n", "busboard", "--ignore-not-found", "--wait=false")
    m = re.search(r"\s(\d+)\s+\w{3}\s+\d+\s+[\d:]+\s+(/backups/\S+\.dump)", logs)
    if not m or int(m.group(1)) == 0:
        raise Fail("Check ran a backup from db-backup, and it did not leave a non-empty .dump file. Its log ends:",
                   actual=logs.strip()[-200:] or "(no log)")
    return f"Check ran the CronJob once: it wrote {m.group(2)} ({m.group(1)} bytes)."


def restore_drill(here: str) -> str:
    job = need("job", "restore", how="Fill k8s/restore.yaml, apply it, and wait for it to complete.")
    if not job.get("status", {}).get("succeeded"):
        raise Fail("The restore job has not completed. `kubectl logs job/restore -n busboard` shows how far it got. (A "
                   "job's command cannot be changed: delete it, then apply again.)", expected="Complete", actual=job.get("status"))
    live, restored = _psql("select count(*) from stops"), _psql("select count(*) from stops", db="busboard_restore")
    if not restored.isdigit():
        raise Fail("There is no readable stops table in busboard_restore.", actual=restored[-150:])
    if live != restored:
        raise Fail("The restored database has a different number of stops than the live one. (If stops were added after "
                   "the backup, take a new backup and restore again.)", expected=live, actual=restored)
    return f"The backup is real: restored into busboard_restore, {restored} stops, the same as the live database."

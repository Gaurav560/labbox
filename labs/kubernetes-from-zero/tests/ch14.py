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
    fields = (spec.get("schedule") or "").split()
    if len(fields) != 5 or not all(f.isdigit() for f in fields[:2]) or [int(f) for f in fields[:2]] != [0, 2] or any(f != "*" for f in fields[2:]):
        raise Fail("The schedule of db-backup does not mean \"every night at 02:00\". The five fields are minute, hour, day of the month, month and "
                   "day of the week.", expected="02:00, every day", actual=spec.get("schedule"))
    if spec.get("timeZone") not in ("Asia/Kolkata", "Asia/Calcutta"):
        raise Fail("db-backup should read its schedule in India's time zone. The time zone database calls it by the name of a continent and a city.",
                   expected="India's time zone", actual=spec.get("timeZone") or "none, so the controller's own clock counts")
    if spec.get("concurrencyPolicy", "Allow") != "Forbid":
        raise Fail("When last night's backup still runs, tonight's should be skipped. The concurrencyPolicy of db-backup does something else.",
                   expected="skip the new one", actual=spec.get("concurrencyPolicy", "Allow"))
    for key, want, words in (("successfulJobsHistoryLimit", 3, "good Jobs"), ("failedJobsHistoryLimit", 1, "failed Jobs")):
        if spec.get(key) != want:
            raise Fail(f"db-backup keeps {spec.get(key)} {words}, and the task asks for {want}.", expected=want, actual=spec.get(key))
    if jt.get("backoffLimit") != 2:
        raise Fail("A failing dump should be tried again two times at most. That limit belongs to the Job: under jobTemplate.spec.",
                   expected=2, actual=jt.get("backoffLimit", "none, so it tries again 6 times"))
    if jt.get("activeDeadlineSeconds") != 300:
        raise Fail("A backup that still runs after five minutes should be stopped. That deadline belongs to the Job: under jobTemplate.spec.",
                   expected="300 seconds", actual=jt.get("activeDeadlineSeconds", "none, so it may run for ever"))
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
        raise Fail("There is no readable stops table in the scratch database busboard_restore. Which database did the drill restore into?",
                   expected="a table stops in busboard_restore", actual=(re.search(r"(?:FATAL|ERROR): .*", restored) or [restored[-150:]])[0])
    if live != restored:
        raise Fail("The restored database has a different number of stops than the live one. (If stops were added after "
                   "the backup, take a new backup and restore again.)", expected=live, actual=restored)
    log = kubectl("logs", "job/restore", "-n", "busboard").stdout
    if log and ".dump" not in log:
        raise Fail("The log of the drill does not say which dump it restored. A drill's log is its evidence: print the name of the file, too.",
                   expected="restoring /backups/...dump", actual=log.strip()[-200:])
    return f"The backup is real: restored into busboard_restore, {restored} stops, the same as the live database."

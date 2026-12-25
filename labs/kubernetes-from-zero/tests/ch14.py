"""Chapter 14: the nightly backup CronJob (run once by the check), and a restore drill (run once more, with a newer dump and over an old scratch database)."""
import contextlib
import glob
import json
import os
import re
import subprocess
import time
import uuid

from common import NS, Fail, get, items, kubectl, need, needs_a_person, pod_problem

SCRATCH = "busboard_restore"
OLD = "labbox_check_old"      # a table that no dump has: it must be gone after a drill that starts from an empty database
SOURCE = "labbox_check_source"      # Check's copy of the live database, with one stop more: the newest dump is made from it
EXTRA = "Labbox Check"


def _psql(sql: str, db: str = "postgres") -> str:
    r = kubectl("exec", "db-0", "-n", NS, "-c", "postgres", "--", "psql", "-U", "postgres", "-d", db, "-tAc", sql)
    return (r.stdout or r.stderr).strip()


def _log(job: str) -> str:
    """What the pods of a Job printed. By label: a Job that tried twice has two pods, and `kubectl logs job/...` reads only one of them."""
    return kubectl("logs", "-l", f"batch.kubernetes.io/job-name={job}", "-n", NS, "--tail=-1").stdout.strip()


def _state(job: dict) -> str:
    """How far a Job is, in a word or two."""
    st = job.get("status", {})
    bad = next((c for c in st.get("conditions", []) if c["type"] == "Failed" and c["status"] == "True"), None)
    return f"Failed ({bad.get('reason')})" if bad else "Complete" if st.get("succeeded") else "not finished yet"


def _last(name: str, most: int = 200) -> str:
    """The end of what a Job printed, or why its pod never came so far."""
    pods = items("pods", NS, f"batch.kubernetes.io/job-name={name}")
    return _log(name)[-most:] or (f"(nothing. Its pod: {pod_problem(pods[-1])})" if pods else "(nothing)")


def _wait(name: str, seconds: int) -> str:
    """Wait until a Job has ended, one way or the other: how it ended."""
    state, start = "not finished yet", time.time()
    while time.time() - start < seconds:
        state = _state(get("job", name) or {})
        if state != "not finished yet":
            break
        pods = items("pods", NS, f"batch.kubernetes.io/job-name={name}") if time.time() - start > 8 else []
        if pods and (needs_a_person(pods[-1]) or re.search(r'persistentvolumeclaim "[^"]+" not found', pod_problem(pods[-1]))):      # no waiting helps here
            break
        time.sleep(1)
    return state


def _finish(name: str, seconds: int) -> tuple[str, str]:
    """Wait for a Job of Check's own, and take it away again: how it ended, and what it printed (or why its pod did not start)."""
    try:
        state = _wait(name, seconds)
        return state, _log(name) if state == "Complete" else _last(name, 2000)
    finally:
        kubectl("delete", "job", name, "-n", NS, "--ignore-not-found", "--wait=false")


def _folder() -> str:
    """Where the files of the claim backups are on this machine."""
    pvc = get("pvc", "backups") or {}
    spec = (get("pv", pvc.get("spec", {}).get("volumeName", ""), None) or {}).get("spec", {})
    return (spec.get("hostPath") or spec.get("local") or {}).get("path", "")


@contextlib.contextmanager
def _newer_dump():
    """A dump of Check's own in the claim backups, the newest one: the live database and one stop more. So a drill shows which dump it took, and that its number of
    stops is counted. Gives the file's name; takes it away again."""
    db = ["kubectl", "exec", "db-0", "-n", NS, "-c", "postgres", "--", "sh", "-c"]
    script = (f"set -e; export PGUSER=postgres; dropdb --if-exists --force {SOURCE} 2>/dev/null; createdb {SOURCE}; pg_dump postgres | psql -q -d {SOURCE} >/dev/null; "
              f"psql -d {SOURCE} -qc \"insert into stops (route, name) values ('9', '{EXTRA}')\"; pg_dump -Fc {SOURCE}; dropdb --force {SOURCE}")
    folder, r = _folder(), subprocess.run([*db, script], capture_output=True, timeout=60)
    if not os.path.isdir(folder) or r.returncode != 0 or not r.stdout:
        raise Fail("Check could not put a dump of its own into the claim backups. Is the claim there (`kubectl get pvc backups -n busboard`), and does Postgres run?",
                   expected="a dump in /backups", actual=r.stderr.decode(errors="replace").strip()[-200:] or "no folder")
    path = os.path.join(folder, time.strftime("busboard-%Y%m%d-%H%M%S.dump", time.gmtime()))
    try:
        with open(path, "wb") as f:
            f.write(r.stdout)
        os.chmod(path, 0o644)
        yield os.path.basename(path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(path)


MONTHS, DAYS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), "SUN MON TUE WED THU FRI SAT".split()


def _means(field: str, low: int, high: int, names: list[str] = ()) -> set[int]:
    """The numbers that a field of a schedule stands for: `*`, `?`, `*/1`, `1-31`, `SUN-SAT` and `0,1,2` are other ways to write them."""
    def number(x: str) -> int:
        return low + names.index(x.upper()) if x.upper() in names else int(x)
    out = set()
    try:
        for part in field.split(","):
            span, _, step = part.partition("/")
            first, _, last = ("*" if span == "?" else span).partition("-")
            a, b = (low, high) if first == "*" else (number(first), number(last) if last else high if step else number(first))
            out |= set(range(a, b + 1, int(step or 1)))
    except ValueError:
        return set()
    return out


def cron_backup(here: str) -> str:
    cj = need("cronjob", "db-backup", how="Apply k8s/db-backup.yaml (and k8s/backups-pvc.yaml).")
    spec = cj["spec"]
    jt = spec.get("jobTemplate", {}).get("spec", {})
    fields = (spec.get("schedule") or "").split()
    limits = [(0, 59, ()), (0, 23, ()), (1, 31, ()), (1, 12, MONTHS), (0, 6, DAYS)]
    minute, hour, *days = [_means(f, *of) for f, of in zip(fields, limits)] if len(fields) == 5 else [set()] * 5
    if minute != {0} or hour != {2} or days != [set(range(a, b + 1)) for a, b, _ in limits[2:]]:
        why = ("It is the same moment in UTC. Write the hour as India reads it, and let another field name the time zone." if (minute, hour) == ({30}, {20}) else
               f"In the hour from 2 to 3 it starts {len(minute)} times. The first field is the minute, and a single one is wanted." if hour == {2} and len(minute) > 1 else
               f"It starts {len(hour)} times a day. The second field is the hour, and a single one is wanted." if len(hour) > 1 and minute == {0} else
               "The hour is right, but not every day counts: the last three fields name the day of the month, the month and the day of the week." if (minute, hour) == ({0}, {2}) else
               "The five fields are minute, hour, day of the month, month and day of the week.")
        raise Fail(f"The schedule of db-backup does not mean \"every night at 02:00\". {why}", expected="02:00, every day", actual=spec.get("schedule"))
    if spec.get("timeZone") not in ("Asia/Kolkata", "Asia/Calcutta"):
        raise Fail("db-backup should read its schedule in India's time zone. The time zone database calls it by the name of a continent and a city.",
                   expected="India's time zone", actual=spec.get("timeZone") or "none, so the controller's own clock counts")
    if spec.get("concurrencyPolicy", "Allow") != "Forbid":
        raise Fail("When last night's backup still runs, tonight's should be skipped. The concurrencyPolicy of db-backup does something else.",
                   expected="skip the new one", actual=spec.get("concurrencyPolicy", "Allow"))
    for key, want, words in (("successfulJobsHistoryLimit", 3, "good"), ("failedJobsHistoryLimit", 1, "failed")):
        if spec.get(key) != want:
            raise Fail(f"How many {words} Jobs does db-backup keep? The task asks for {want}, and {key} says {spec.get(key)}.", expected=want, actual=spec.get(key))
    if jt.get("backoffLimit") != 2:
        raise Fail("A failing dump should be tried again two times at most. That limit belongs to the Job: under jobTemplate.spec.",
                   expected=2, actual=jt.get("backoffLimit", "none, so it tries again 6 times"))
    if jt.get("activeDeadlineSeconds") != 300:
        raise Fail("A backup that still runs after five minutes should be stopped. That deadline belongs to the Job: under jobTemplate.spec.",
                   expected="300 seconds", actual=jt.get("activeDeadlineSeconds", "none, so it may run for ever"))
    if spec.get("suspend"):
        raise Fail("The CronJob db-backup is paused: with suspend: true it never starts by itself, so no night has a backup.", expected="a schedule that runs", actual="suspend: true")
    if (ttl := jt.get("ttlSecondsAfterFinished")) is not None and ttl < 3 * 86400:
        raise Fail(f"The task asks for the last 3 good Jobs, and each Job of db-backup is deleted {ttl} seconds after its end: ttlSecondsAfterFinished says so. Take that line away; the "
                   "history limits tidy up.", expected="the last 3 good Jobs stay", actual=f"ttlSecondsAfterFinished: {ttl}")
    need("pvc", "backups", how="Apply k8s/backups-pvc.yaml.")
    name = f"labbox-check-backup-{uuid.uuid4().hex[:5]}"
    kubectl("create", "job", name, "-n", NS, "--from=cronjob/db-backup", check=True)
    state, logs = _finish(name, 180)
    m = re.search(r"\s(\d+)\s+\w{3}\s+\d+\s+[\d:]+\s+(/backups/\S+\.dump)", logs)
    if not m or int(m.group(1)) == 0:
        raise Fail("Check ran a backup from db-backup, and it did not leave a non-empty .dump file.", expected="a new file in /backups",
                   actual=f"the Job is {state}. Its log ends: {logs[-300:] or '(nothing)'}")
    return f"Check ran the CronJob once: it wrote {m.group(2)} ({m.group(1)} bytes)."


def _drill_again(job: dict) -> tuple[str, str, bool, str]:
    """The learner's drill once more, as a Job of Check's own, with a table in the scratch database that no dump has:
    how it ended, its log, whether that table is gone, and how many stops there are afterwards."""
    _psql(f"create table if not exists {OLD} (x int)", db=SCRATCH)
    template = job["spec"]["template"]
    meta = template.setdefault("metadata", {})
    meta["labels"] = {k: v for k, v in (meta.get("labels") or {}).items() if not k.endswith(("controller-uid", "job-name"))}
    if items("networkpolicies"):      # chapter 18 is done: a new pod is let in at the database only after a second or so, so this one waits first
        template["spec"].setdefault("initContainers", []).insert(0, {
            "name": "labbox-wait", "image": "busybox:1.37", "command": ["sleep", "4"],
            "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
            "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, "limits": {"memory": "32Mi"}}})
    name = f"labbox-check-restore-{uuid.uuid4().hex[:5]}"
    kubectl("create", "-f", "-", check=True, stdin=json.dumps({
        "apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": NS},
        "spec": {"backoffLimit": 0, "activeDeadlineSeconds": 90, "template": template}}))
    state, log = _finish(name, 100)
    gone, back = _psql(f"select to_regclass('public.{OLD}') is null", db=SCRATCH) == "t", _psql("select count(*) from stops", db=SCRATCH)
    _psql(f"drop table if exists {OLD}", db=SCRATCH)
    _psql(f"delete from stops where name = '{EXTRA}'", db=SCRATCH)      # as the learner's own drill left it
    return state, log, gone, back


def restore_drill(here: str) -> str:
    need("job", "restore", how="Fill k8s/restore.yaml, apply it, and wait for it to complete.")
    _wait("restore", 60)                                                 # pressed directly after apply: it still runs
    job = need("job", "restore")
    if not job.get("status", {}).get("succeeded") and re.search(r"\*\.dump'?: No such file", _log("restore")):
        raise Fail("When your drill ran, there was no dump in /backups yet. Run the backup once, as the task before does (`kubectl create job backup-now -n busboard --from=cronjob/db-backup`), then delete the Job "
                   "restore and apply it again.", expected="a dump in /backups", actual="none at that time")
    if not job.get("status", {}).get("succeeded"):
        raise Fail("The restore job has not completed. `kubectl logs job/restore -n busboard` shows how far it got. (A "
                   "job's command cannot be changed: delete it, then apply again.)", expected="Complete",
                   actual=f"{_state(job)}. Its log ends: {_last('restore')}")
    count = "select count(*) from stops"
    live, restored = _psql(count), _psql(count, db=SCRATCH)
    if not restored.isdigit():
        raise Fail("There is no readable stops table in the scratch database busboard_restore. Which database did the drill restore into?",
                   expected="a table stops in busboard_restore", actual=(re.search(r"(?:FATAL|ERROR): .*", restored) or [restored[-150:]])[0])
    if live != restored:
        raise Fail("The restored database has a different number of stops than the live one. (If stops were added after "
                   "the backup, take a new backup and restore again.)", expected=live, actual=restored)
    with _newer_dump() as newest:
        state, log, empty, back = _drill_again(job)
    more = str(int(live) + 1)
    if not empty:
        said = re.search(r".*(?:already exists|error).*", log)
        raise Fail("Check ran your drill a second time, with one more table in busboard_restore, a table that is in no dump. After the drill it is still "
                   "there, so the drill did not start from an empty database. "
                   + ("The table of tools has a command that removes a database: it comes first." if said else "Does it work in busboard_restore at all, and remove the old one first?"),
                   expected="an empty busboard_restore at the start of every drill", actual=(said[0] if said else log)[-200:])
    if state != "Complete" or back not in (live, more):
        raise Fail("Your drill worked once. Check ran it a second time, and it did not bring the stops back.",
                   expected=f"Complete, with {more} stops", actual=f"{state}. Its log ends: {log[-200:]}")
    said = re.search(r"(?is)restoring.*?([\w.-]+\.dump)", log)
    if not said:
        raise Fail("The log of the drill does not say which dump it restored. A drill's log is its evidence: print the word restoring and the name of the file.",
                   expected="restoring /backups/...dump", actual=log[-200:])
    if said.group(1) != newest:
        raise Fail("The drill restored an older dump. The newest one is wanted, and `ls` sorts by time only with one of its letters.",
                   expected=newest, actual=said.group(1))
    if back != more:
        raise Fail(f"Check put a new dump with one stop more into /backups, and ran your drill. Its log names that dump, but the {more} stops of it did not come back: {back} did. Does pg_restore "
                   "get the file whose name you print, and do the rows come from the dump, not from the live database?", expected=f"{more} stops from {newest}", actual=f"{back} stops")
    if not re.search(rf"(?<!\d){more}(?!\d)", re.sub(r"[\w./-]+\.dump", " ", log)):
        raise Fail(f"Check put a new dump with one stop more into /backups, and ran your drill. busboard_restore has {more} stops now, and the log does not say so. Let the script count the rows "
                   "there, after the restore, and print the number.", expected=f"the number of rows ({more})", actual=log[-200:])
    return f"The backup is real: Check put a newer dump with {more} stops into /backups and ran your drill once more, and all {more} came back."

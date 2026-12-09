:::step{type=story title="The backup nobody had restored"}
Busboard's database now sits on a disk that survives its pod (chapter 6) and its claim (chapter 7, Retain). None of
that helps on the day someone runs a `DELETE` without a `WHERE`, a migration goes wrong, or the disk itself fails. For
those days there is only one answer: a **backup**, taken regularly, kept somewhere else, and **proven by a restore**.

The last part is the one teams skip. A backup that has never been restored is a hope, not a backup: the dump may be
empty, the format unreadable, the password wrong, the job silently failing every night for months. This chapter makes
Busboard's backup a nightly Kubernetes job, then proves it the only way that counts.

:::mission
Schedule a nightly `pg_dump` as a CronJob, run it now instead of waiting for 2 am, and restore the dump into a scratch
database whose row counts must match the live one.
:::
:::

:::step{type=concept title="CronJobs make Jobs"}
A **CronJob** is a Job on a timetable: at each scheduled time it creates a Job from its `jobTemplate`, and the Job runs
its pod to completion (chapter 7). The fields that matter:

| Field | Busboard's value | Means |
|---|---|---|
| `schedule` | `"0 2 * * *"` | cron's five fields: minute, hour, day of month, month, day of week. Here: 02:00 every day |
| `timeZone` | `Asia/Kolkata` | read the schedule in this time zone (without it, the controller's clock, usually UTC: 02:00 UTC is 07:30 in India) |
| `concurrencyPolicy` | `Forbid` | if last night's backup is still running, skip tonight's (`Allow` would run both, `Replace` would kill the old) |
| `successfulJobsHistoryLimit`, `failedJobsHistoryLimit` | 3, 1 | how many finished Jobs (and their logs) to keep |
| `jobTemplate.spec.backoffLimit` | 2 | retries of a failing backup |
| `jobTemplate.spec.activeDeadlineSeconds` | 300 | a backup still running after five minutes is stuck: stop it, mark it failed |

The backup itself, in `14-backups/k8s/db-backup.yaml`, is the Postgres image's own tools: `pg_dump -Fc` writes a
compressed "custom format" dump (the one `pg_restore` reads), to a claim of its own named `backups`, on the Retain
class, separate from the database's disk. It prints the file it wrote, and keeps only the newest seven dumps.

A dump on the same machine as the database is still not "somewhere else". A real setup copies each dump off the
cluster, to object storage in another region (S3, Google Cloud Storage), often with a second job. The restore drill
that follows works the same either way.
:::

:::step{type=task task=cron_backup title="Your turn: a nightly backup" file="14-backups/k8s/db-backup.yaml" line="10-15"}
1. In `14-backups/k8s/db-backup.yaml`, fill the two TODOs with the values from the table: the schedule (in quotes, a good
   habit: a schedule that starts with `*`, such as `*/5 * * * *`, is a YAML error without them), the time zone, the concurrency policy and
   the two history limits under `spec`; `backoffLimit` and `activeDeadlineSeconds` under `jobTemplate.spec`.
2. Apply it with its claim:

```bash run
cd /workspace/14-backups && kubectl apply -f k8s/backups-pvc.yaml -f k8s/db-backup.yaml && kubectl get cronjob db-backup -n busboard
```

```text
persistentvolumeclaim/backups created
cronjob.batch/db-backup created
NAME        SCHEDULE    TIMEZONE       SUSPEND   ACTIVE   LAST SCHEDULE   AGE
db-backup   0 2 * * *   Asia/Kolkata   False     0        <none>          0s
```

3. Do not wait for 2 am. `kubectl create job --from=cronjob/...` makes a Job from the CronJob's template right now:

```bash run
kubectl create job backup-now -n busboard --from=cronjob/db-backup && kubectl wait --for=condition=Complete job/backup-now -n busboard --timeout=180s && kubectl logs job/backup-now -n busboard
```

```text
job.batch/backup-now created
job.batch/backup-now condition met
-rw-r--r--    1 root     root          3271 Dec  9 18:12 /backups/busboard-20261209-181200.dump
```

A 3,271-byte dump: Busboard's database is small, six stops and a table. The Job remembers where it came from:

```bash run
kubectl get job backup-now -n busboard -o jsonpath="{.metadata.ownerReferences[0].kind}/{.metadata.ownerReferences[0].name} {.metadata.annotations}{'\n'}"
```

```text
CronJob/db-backup {"cronjob.kubernetes.io/instantiate":"manual"}
```

Owned by the CronJob (so the history limits clean it up), and marked as started by hand. Running a CronJob now is
also how you **test** one: a schedule you have never seen fire is as untrustworthy as a backup you have never
restored.

The usual slips:

- **`unknown time zone`**: a typo in the zone's name. It must be a name from the time zone database, such as
  `Asia/Kolkata`.
- **The backup fails with `password authentication failed`** or `could not translate host name "db"`: the Secret
  `db-credentials` (chapter 7) or the database's Service is missing.
- **`persistentvolumeclaim "backups" not found`**: apply `backups-pvc.yaml` too.

Check runs your CronJob once more, by itself, and looks for a new non-empty dump.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
The backup Job completed and wrote a 3,271-byte file. What does that prove?
:::
- [ ] That the database can be restored from it
- [x] Only that a file was written: whether it can be restored, and holds the data, is unknown until you restore it
- [ ] Nothing at all
:::explain
A completed job proves the job ran. Whether the dump is complete, readable and usable is proved only by restoring it
and comparing what comes back.
:::
:::

:::step{type=concept title="A restore drill"}
The drill restores the newest dump into a **scratch database** next to the live one, `busboard_restore`, and compares
them. Never into the live database: a drill must not be able to break what it protects. The steps, all from the
Postgres image:

| Step | Command |
|---|---|
| find the newest dump | `ls -1t /backups/*.dump \| head -1` (newest first, take one) |
| start from empty | `dropdb --if-exists busboard_restore`, then `createdb busboard_restore` |
| restore | `pg_restore --no-owner -d busboard_restore "$f"` (`--no-owner`: do not try to recreate the original owners) |
| prove it | `psql -d busboard_restore -tAc 'select count(*) from stops'`, compared with the live count |

A multi-line script in a manifest is easiest with YAML's literal block (`|`), which keeps every line as written:

```yaml
          command:
            - sh
            - -c
            - |
              f=$(ls -1t /backups/*.dump | head -1)
              echo "restoring $f"
              ...
```

Real drills compare more than one count (every table, the newest row's time, a checksum of key data) and are
themselves scheduled: a monthly restore job that pages someone when the counts differ.
:::

:::step{type=task task=restore_drill title="Your turn: the restore drill" file="14-backups/k8s/restore.yaml" line="21-24"}
1. In `14-backups/k8s/restore.yaml`, replace the TODO and its placeholder `command` with a `sh -c` script that does
   the four steps of the table, printing `restoring <file>` and then the number of stops in `busboard_restore`.
2. Apply it, wait, and read it:

```bash run
cd /workspace/14-backups && kubectl apply -f k8s/restore.yaml && kubectl wait --for=condition=Complete job/restore -n busboard --timeout=120s && kubectl logs job/restore -n busboard
```

```text
job.batch/restore created
job.batch/restore condition met
restoring /backups/busboard-20261209-181200.dump
NOTICE:  database "busboard_restore" does not exist, skipping
stops in busboard_restore: 6
```

(The NOTICE is `dropdb --if-exists` on the first run: nothing to drop.)

3. Compare with the live database:

```bash run
echo "stops: live $(kubectl exec db-0 -n busboard -- psql -U postgres -tAc 'select count(*) from stops'), restored $(kubectl exec db-0 -n busboard -- psql -U postgres -d busboard_restore -tAc 'select count(*) from stops')"
```

```text
stops: live 6, restored 6
```

The backup is real. You could now rebuild Busboard's database from it on a new cluster, and you know how long it takes
(three seconds, at this size).

The usual slips:

- **`field is immutable`**: a Job's template cannot change. `kubectl delete job restore -n busboard`, then apply.
- **`pg_restore: error: input file appears to be a text format dump`**: the dump was written without `-Fc`; restore
  a plain SQL dump with `psql -f` instead.
- **The starter's placeholder ran**: it prints `TODO` and fails on purpose. Delete the job and apply your version.

Press **Check**.
:::

:::step{type=history title="Five backups, none working"}
On 31 January 2017, an engineer at GitLab, working late on a replication problem, ran a delete on the wrong database
server and removed about 300 GB of production data. The team then discovered that of the five backup and replication
methods they had set up, **none were working reliably**: regular dumps had been failing silently for a version
mismatch, and the failure emails were being rejected. They recovered from a staging copy that happened to be six
hours old, live-streamed the recovery, and published a frank account. "Test your restores" became an industry
reflex largely because of that write-up.

Schools run fire drills for the reason teams run restore drills: to find out that the exits work, and how long it takes, on a day when nothing is burning.

:::photo{src="/lesson-images/kubernetes/fire-drill.webp" alt="Children walking back in a long line to a red brick school building after a fire drill" credit="John H. White" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AYOUNGSTERS_RETURNING_TO_CLASS_FOLLOWING_A_FIRE_DRILL_IN_A_CHICAGO_ELEMENTARY_SCHOOL._FIRE_DRILLS_ASSUME_A_GREATER..._-_NARA_-_556265.jpg"}
Returning to class after a fire drill at a Chicago elementary school, 1973.
:::

CronJobs reached Kubernetes as alpha **ScheduledJobs** in 1.4 (2016), were renamed CronJob in 1.5, and became stable
in **1.21** (2021). The `timeZone` field, stable in **1.27** (2023), ended years of teams converting every schedule
to UTC by hand.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A CronJob with `schedule: "0 2 * * *"` and no `timeZone` runs on a cluster whose clock is in UTC. When does it run, in
Indian time?
:::
- [ ] 02:00
- [x] 07:30: 02:00 UTC is 07:30 India time (UTC+5:30)
- [ ] It never runs without a time zone
:::explain
Without timeZone the schedule is read in the controller's time zone, usually UTC. `timeZone: Asia/Kolkata` makes it
02:00 local.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Last night's backup is still running at 2 am tonight. With `concurrencyPolicy: Forbid`, what happens?
:::
- [ ] Two backups run at once
- [x] Tonight's run is skipped, and the running one continues (its activeDeadlineSeconds will stop it if it is stuck)
- [ ] The old one is killed and a new one starts
:::explain
Forbid skips; Replace would kill the old one; Allow would run both. For a database dump, two at once only add load and
risk.
:::
:::

:::step{type=recap}
You can now:

- write a CronJob with a schedule, a time zone, a concurrency policy and history limits, and a Job template with
  retries and a deadline;
- run a CronJob now with `kubectl create job --from=cronjob/...`, to test it;
- back up Postgres with `pg_dump -Fc` to a claim of its own, and keep only the newest dumps;
- restore a dump into a scratch database with `pg_restore`, and compare it with the live one;
- explain why a backup counts only once it has been restored (GitLab, 2017).

That completes Part 3, day-2 operations. Next, chapter 15 opens Part 4: traffic from outside, through the Gateway API,
and why the most famous ingress controller is not used.
:::

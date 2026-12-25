:::step{type=story title="The backup nobody had restored"}
Busboard's database now sits on a disk that survives its pod (chapter 6) and its claim (chapter 7, Retain). None of
that helps on the day someone runs a `DELETE` without a `WHERE`, a migration goes wrong, or the disk itself fails. For
those days there is only one answer: a **backup**, taken regularly, kept somewhere else, and **proven by a restore**.

The last part is the one teams skip. A backup that has never been restored is a hope, not a backup: the dump may be
empty, the format unreadable, the password wrong, the job silently failing every night for months. This chapter makes
Busboard's backup a nightly Kubernetes job, then proves it the only way that counts.

:::tip
**This chapter starts** with the whole board, the database with its six stops, and the autoscaler of chapter 13. Did you skip
chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of chapter 13 still open? Then
put the cluster to this start yourself: `bash /lab/setup/busboard.sh 14`. Your files in `/workspace` stay.
:::

:::mission
Correct an old CronJob file that this cluster refuses, schedule a nightly `pg_dump`, run it now instead of waiting for 2 am, and
restore the dump into a scratch database whose row counts must match the live one.
:::
:::

:::step{type=concept title="CronJobs make Jobs"}
A **CronJob** is a Job on a timetable: at each scheduled time it makes a Job from its `jobTemplate`, and the Job runs its pod
to completion (chapter 7). The public library sends its reminders for overdue books this way, every Monday at half past six:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: overdue-letters
  namespace: library
spec:
  schedule: "30 6 * * 1"
  timeZone: Europe/Lisbon
  concurrencyPolicy: Replace
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:                          # from here on, a Job's own spec, as in chapter 7
      backoffLimit: 4
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: letters
              image: library-letters:2.0
```

| Field | Means |
|---|---|
| `schedule` | cron's five fields: minute, hour, day of the month, month, day of the week (0 is Sunday, 6 is Saturday). A `*` means "every" |
| `timeZone` | read the schedule in this time zone. Without it, the controller's own clock counts, usually UTC, and 02:00 UTC is 07:30 in India |
| `concurrencyPolicy` | what happens when the last run is not done yet: `Allow` runs both (the default), `Forbid` skips the new one, `Replace` stops the old one |
| `successfulJobsHistoryLimit`, `failedJobsHistoryLimit` | how many finished Jobs, with their logs, to keep (3 and 1 when you say nothing) |
| `backoffLimit` | how often a failing Job tries again |
| `activeDeadlineSeconds` | a Job that still runs after this many seconds is stuck: stop it, and mark it failed |

The last two belong to the Job, so they stand under `jobTemplate.spec`; the others stand under the CronJob's own `spec`.
:::

:::step{type=try title="See one fire"}
A schedule of five stars means "every minute". Make a CronJob that only prints the date, and wait for it:

```bash run
kubectl create cronjob tick -n busboard --image=busybox:1.37 --schedule="* * * * *" -- date
for i in $(seq 9); do sleep 10; echo "$((i * 10)) s: $(kubectl get cronjob tick -n busboard --no-headers)"; [ -z "$(kubectl get cronjob tick -n busboard -o jsonpath='{.status.lastSuccessfulTime}')" ] || break; done
kubectl get jobs,pods -n busboard | grep -e NAME -e tick; kubectl logs -n busboard $(kubectl get jobs -n busboard -o name | grep tick | head -1)
```

```text
cronjob.batch/tick created
10 s: tick   * * * * *   <none>   False   1     1s    10s
20 s: tick   * * * * *   <none>   False   0     12s   21s
NAME                      STATUS     COMPLETIONS   DURATION   AGE
job.batch/tick-29967798   Complete   1/1           7s         12s
NAME                         READY   STATUS      RESTARTS      AGE
pod/tick-29967798-2qmmv      0/1     Completed   0             12s
Wed Dec 23 23:18:04 UTC 2026
```

Read the first lines from left to right: the schedule, no time zone, not suspended. After ten seconds one Job was at work; at the
next look it had finished. The CronJob made a Job, the Job made a pod, and the pod printed the date, in UTC. (The number in the
Job's name is the planned minute, counted from the start of 1970.)

Take it away again, before it fills the namespace with Jobs:

```bash run
kubectl delete cronjob tick -n busboard
```

```text
cronjob.batch "tick" deleted from busboard namespace
```
:::

:::step{type=try title="A file that is too old for this cluster" file="14-backups/practice/old-cronjob.yaml" line="2"}
Often you will not write such a file from nothing. You will find one: in a blog, in an old repository, in the answer of an AI
assistant that has read both. Some of them are too old for today's cluster. `14-backups/practice/old-cronjob.yaml` begins the way every
CronJob did until 2021. Try it:

```bash run
kubectl apply -f /workspace/14-backups/practice/old-cronjob.yaml
```

```text
error: resource mapping not found for name: "night-check" namespace: "default" from "/workspace/14-backups/practice/old-cronjob.yaml": no matches for kind "CronJob" in version "batch/v1beta1"
ensure CRDs are installed first
```

The server knows the kind `CronJob`, but not in the version `batch/v1beta1`. (The second line of the message is only a guess, and here
it leads nowhere. Chapter 23 shows when it is right.) A beta version of the API is a trial, as chapter 1 said. When the final version is
there, the beta is served for another nine months or three minor releases, whichever is longer, and then it goes. This one went with
Kubernetes 1.25, in 2022.

What to write instead, your own cluster can tell you. The first command lists all kinds of a group with their version. The second
explains one kind, and begins with its version, too:

```bash run
kubectl api-resources --api-group=batch; kubectl explain cronjob | head -3
```

```text
NAME       SHORTNAMES   APIVERSION   NAMESPACED   KIND
cronjobs   cj           batch/v1     true         CronJob
jobs                    batch/v1     true         Job
GROUP:      batch
KIND:       CronJob
VERSION:    v1
```

**Now you.** Correct the version in the file. Then apply it again, and take the CronJob away at once:

```bash run
kubectl apply -f /workspace/14-backups/practice/old-cronjob.yaml; kubectl delete cronjob night-check -n default --ignore-not-found
```

```text
cronjob.batch/night-check created
cronjob.batch "night-check" deleted from default namespace
```

One word was enough, because no field has changed between these two versions. With other kinds, fields got new names or places, too.
`kubectl explain cronjob.spec` lists today's fields, and the page *Deprecated API Migration Guide* in the Kubernetes documentation
names every version that is gone, with what changed.

A cluster warns for a long time before it takes something away. One old kind is in that phase right now:

```bash run
kubectl get endpoints web -n busboard
```

```text
Warning: v1 Endpoints is deprecated in v1.33+; use discovery.k8s.io/v1 EndpointSlice
NAME   ENDPOINTS          AGE
web    10.252.0.53:8080   2m2s
```

It still answers, and it says what to use instead (chapter 4 did). So read the warnings of kubectl, and correct your files **before** the
cluster gets a new version: afterwards they are refused. What is already in the cluster stays: the server keeps old objects, and hands
them out in the new version.
:::

:::step{type=concept title="What the backup does"}
The backup itself is ready in `14-backups/k8s/db-backup.yaml`. It uses the Postgres image's own tools: `pg_dump -Fc` writes
a compressed dump in Postgres' "custom format" (the one that `pg_restore` reads). The file goes to a claim of its own, named
`backups`, on the Retain class, apart from the database's disk. The script prints the file it wrote, and keeps only the
newest seven dumps.

Four things in the file are there for the bad nights:

| In the file | Why |
|---|---|
| `set -e` | The shell stops at the first error. Without it, the shell goes on after a failed `pg_dump`, the last command ends well, and the Job counts as `Complete`. It would leave an empty file every night, and after seven such nights the script would have deleted every good dump. |
| `until pg_isready ...`, 30 seconds at most | A database that starts again at 2 am is no reason to lose a night: the script waits until it answers. If it stays silent, `pg_dump` tries in any case, and says what is wrong. |
| `pg_dump ... -f "$f.part"`, then `mv` | Only a finished dump gets a name that ends in `.dump`. Nobody can take a half-written file for a backup. |
| `restartPolicy: Never` | Each try gets a pod of its own, and the pod of a failed try stays, with its log. With `OnFailure` the container starts again in the same pod, and after the last failed try Kubernetes deletes this pod, and the log with it. |

A dump on the same machine as the database is still not "somewhere else". A real setup copies each dump off the
cluster, to object storage in another region (S3, Google Cloud Storage), often with a second job. The restore drill
that follows works the same either way.
:::

:::step{type=task task=cron_backup title="Your turn: a nightly backup" file="14-backups/k8s/db-backup.yaml" line="10-15"}
1. `14-backups/k8s/db-backup.yaml` has its script, and two TODOs where the timetable and the limits belong. Fill them so that
   the backup
   - runs every night at 02:00, read in India's time zone;
   - is skipped when the one before still runs: two dumps at once only add load;
   - keeps its last 3 good Jobs and its last failed one;
   - tries a failing dump again, two times at most;
   - is stopped, and called failed, when it still runs after five minutes.

   Put the schedule in quotes, as the library does. It is a good habit: a schedule that starts with a star, such as
   `*/5 * * * *`, is a YAML error without them.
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
kubectl delete job backup-now -n busboard --ignore-not-found; kubectl create job backup-now -n busboard --from=cronjob/db-backup && kubectl wait --for=condition=Complete job/backup-now -n busboard --timeout=180s && kubectl logs job/backup-now -n busboard
```

```text
job.batch/backup-now created
job.batch/backup-now condition met
-rw-r--r--    1 root     root          3269 Dec 23 23:18 /backups/busboard-20261223-231834.dump
```

A dump of about 3 KB: Busboard's database is small, one table with six stops. (The first command only makes room when you run
this a second time: a Job's name can be used once.) The Job remembers where it came from:

```bash run
kubectl get job backup-now -n busboard -o jsonpath="{.metadata.ownerReferences[0].kind}/{.metadata.ownerReferences[0].name} {.metadata.annotations}{'\n'}"
```

```text
CronJob/db-backup {"cronjob.kubernetes.io/instantiate":"manual"}
```

Owned by the CronJob (so the history limits clean it up), and marked as started by hand. Running a CronJob now is also how
you **test** one: its first run should not be the one at 2 am.

What does a bad night look like? For this lesson, the backup once got a wrong host name, `dbx`. Three minutes later, this stood in
the cluster:

```text
NAME                   STATUS     COMPLETIONS   DURATION   AGE
job.batch/bad-night    Failed     0/1           2m43s      2m43s
NAME                         READY   STATUS      RESTARTS   AGE
pod/bad-night-7hlgd          0/1     Error       0          2m43s
pod/bad-night-jfgfs          0/1     Error       0          50s
pod/bad-night-qq5hg          0/1     Error       0          111s
```

One try, two more, each in a pod of its own, and then the Job gave up. Its log says why:
`pg_dump: error: could not translate host name "dbx" to address: Try again`. No dump came in that night, and no older one was deleted.

The usual slips:

- **`unknown time zone`**: a typo in the zone's name, or an old name. Many computers still say `Asia/Calcutta`; this cluster
  knows only today's name, `Asia/Kolkata`.
- **The Job is `Failed`, and its log says `password authentication failed`** or `could not translate host name "db"`: the Secret
  `db-credentials` (chapter 7) or the database's Service is missing.
- **`persistentvolumeclaim "backups" not found`**: apply `backups-pvc.yaml` too.
- **`unknown field "spec.backoffLimit"`**: a CronJob has no such field. It belongs to the Job, under `jobTemplate.spec`.

Check runs your CronJob once more, by itself, and looks for a new non-empty dump.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
The backup Job completed and wrote a file of 3 KB. What does that prove?
:::
- [ ] That the database can be restored from this file
- [ ] That the file holds all six stops, as the Job succeeded
- [x] That a file was written, and nothing about its contents
:::explain
A completed Job proves that its program ended without an error. Whether the dump is complete, readable and usable is proved
only by restoring it, and by comparing what comes back.
:::
:::

:::step{type=concept title="A restore drill"}
The drill restores the newest dump into a **scratch database** next to the live one, `busboard_restore`, and compares the
two. Never into the live database: a drill must not be able to break what it protects.

All the tools are in the Postgres image:

| Tool | What it does |
|---|---|
| `ls -1t FOLDER/*.dump` | lists the dumps, one on a line, the newest first; `\| head -1` keeps the first line |
| `dropdb --if-exists NAME` | removes a database, and does not complain when there is none |
| `createdb NAME` | makes an empty one |
| `pg_restore --no-owner -d NAME FILE` | loads a custom-format dump into the database NAME; `--no-owner` leaves out the owners of the old server |
| `psql -d NAME -tAc 'SQL'` | runs one statement and prints only the values |

All of them connect to `db` as `postgres`, because the pod has the variables `PGHOST`, `PGUSER` and `PGPASSFILE`.

You can look into a dump without restoring it. This throwaway pod lists what is in the newest one:

```bash run
kubectl run peek -n busboard --image=postgres:19-alpine --restart=Never --rm -i --quiet --overrides='{"spec":{"containers":[{"name":"peek","image":"postgres:19-alpine","command":["sh","-c","sleep 1; pg_restore --list $(ls -1t /backups/*.dump | head -1)"],"volumeMounts":[{"name":"b","mountPath":"/backups"}]}],"volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"backups"}}]}}' | grep -v "^;"
```

```text
226; 1259 16385 TABLE public stops postgres
225; 1259 16384 SEQUENCE public stops_id_seq postgres
3510; 0 0 SEQUENCE OWNED BY public stops_id_seq postgres
3343; 2604 16388 DEFAULT public stops id postgres
3502; 0 16385 TABLE DATA public stops postgres
3511; 0 0 SEQUENCE SET public stops_id_seq postgres
3345; 2606 16397 CONSTRAINT public stops stops_name_key postgres
3347; 2606 16395 CONSTRAINT public stops stops_pkey postgres
```

The table `stops`, its data (`TABLE DATA`), its counter for new numbers and its two constraints: the dump is no empty shell.
Whether everything comes back is another question, and only a restore answers it.

A script of several lines is easiest to write with YAML's literal block, the sign `|`: every line below it stays as you wrote
it. The library's import Job of chapter 7 could look like this:

```yaml
          command:
            - sh
            - -c
            - |
              file=/import/books.csv
              echo "importing $file"
              wc -l < "$file"
```

Real drills compare more than one count (every table, the newest row's time, a checksum of the important data), and they are
on a timetable themselves: a restore every month, which calls someone when the counts differ.
:::

:::step{type=task task=restore_drill title="Your turn: the restore drill" file="14-backups/k8s/restore.yaml" line="21-24"}
1. `14-backups/k8s/restore.yaml` is a Job with everything it needs, except the work: its command only prints `TODO` and fails.
   Give it a script that
   - finds the newest dump in `/backups` and prints `restoring`, followed by its name;
   - starts from an empty database `busboard_restore`, also when an earlier drill left one behind;
   - restores the dump into it;
   - prints how many rows the table `stops` has there.
2. Apply it, wait, and read its log:

```bash run
cd /workspace/14-backups && kubectl apply -f k8s/restore.yaml && kubectl wait --for=condition=Complete job/restore -n busboard --timeout=60s; kubectl logs job/restore -n busboard
```

```text
job.batch/restore created
job.batch/restore condition met
restoring /backups/busboard-20261223-231843.dump
NOTICE:  database "busboard_restore" does not exist, skipping
stops in busboard_restore: 6
```

(The NOTICE comes from `dropdb --if-exists` on the first run: there was nothing to remove.)

3. Compare with the live database:

```bash run
echo "stops: live $(kubectl exec db-0 -n busboard -- psql -U postgres -tAc 'select count(*) from stops'), restored $(kubectl exec db-0 -n busboard -- psql -U postgres -d busboard_restore -tAc 'select count(*) from stops')"
```

```text
stops: live 6, restored 6
```

The backup is real. You could now rebuild Busboard's database from it on a new cluster, and you know that it takes a few
seconds at this size.

The usual slips:

- **`field is immutable`**: the template of a Job cannot change. `kubectl delete job restore -n busboard`, then apply again.
- **The log says `TODO`**: that was the starter's placeholder. Delete the Job in the same way, and apply your version.
- **The Job is `Complete`, but a line of the log says `ERROR`**: a shell script goes on after a failed command, and its last
  one decides. Put `set -e` on its first line, as in the backup: then it stops at the first error, and the Job fails.
- **`database "busboard_restore" already exists`**: an earlier drill left it behind. One of the tools removes it, and comes first.
- **`pg_restore: error: input file appears to be a text format dump`**: the dump was written without `-Fc`. A plain SQL dump
  is restored with `psql -f`.

Press **Check**. It puts a newer dump, with one stop more, into `/backups`, and runs your drill once more, over a scratch database that
already has something in it. Then it reads the new log, and takes its dump and its stop away again.
:::

:::step{type=history title="Five backups, none working"}
On 31 January 2017, an engineer at GitLab, working late on a replication problem, ran a delete on the wrong database
server and removed about 300 GB of production data. The team then discovered that of the five backup and replication
methods they had set up, **none were working reliably**: regular dumps had been failing silently for a version
mismatch, and the failure emails were being rejected. They recovered from a staging copy that happened to be six
hours old, live-streamed the recovery, and published a frank account. "Test your restores" became an industry
reflex largely because of that write-up.

Schools run fire drills for the reason teams run restore drills: to find out that the exits work, and how long it takes, on
a day when nothing is burning.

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
- [x] At 07:30, because the schedule is read in UTC
- [ ] At 02:00, because the schedule is read where you are
- [ ] Never, because a schedule needs a time zone
:::explain
Without `timeZone` the schedule is read in the controller's time zone, usually UTC, and India is five and a half hours
ahead. `timeZone: Asia/Kolkata` makes it 02:00 local time.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Last night's backup is still running at 2 am tonight. With `concurrencyPolicy: Forbid`, what happens?
:::
- [ ] Both backups run at once, and share the disk
- [x] Tonight's run is skipped, and the old one goes on
- [ ] The old one is stopped, and tonight's one starts
:::explain
`Forbid` skips, `Replace` stops the old one, `Allow` runs both. If the old one is stuck, its `activeDeadlineSeconds` ends
it.
:::
:::

:::step{type=recap}
You can now:

- write a CronJob with a schedule, a time zone, a concurrency policy and history limits, and a Job template with
  retries and a deadline;
- run a CronJob now with `kubectl create job --from=cronjob/...`, to test it;
- write a script so that a failed backup is a failed Job (`set -e`), and keep the log of every try (`restartPolicy: Never`);
- move a file with an API version that is gone (`no matches for kind`) to the one that your cluster serves;
- back up Postgres with `pg_dump -Fc` to a claim of its own, and keep only the newest dumps;
- restore a dump into a scratch database with `pg_restore`, and compare it with the live one;
- explain why a backup counts only once it has been restored (GitLab, 2017).

That completes Part 3, day-2 operations. Next, chapter 15 opens Part 4: traffic from outside, through the Gateway API,
and why the most famous ingress controller is not used.
:::

:::step{type=story title="Twelve seconds is a long time"}
Kaveri Cloud moved logs older than a day into an **archive**. It is cheap, and slow: reading one hour of logs back takes
half a second, so exporting a whole day takes about 12 seconds. Exports for postmortems need the archive.

Twelve seconds inside one tool call is a bad idea. The client's connection stays open the whole time; a proxy or the
client itself may give up; the engineer cannot do anything else in the meantime; and if they change their mind, there is
no way to say "stop". `export_logs`'s progress notifications help only while the connection lives.

The usual answer, older than MCP, is a **job**: the request starts the work and returns at once with a job id; the work
runs in the background; the client asks how it is going, and can cancel it. Chapter 2's handles gave you the idea; this
chapter applies it to work that takes time.

:::mission
Make `start_log_export` answer at once with a job id while the export runs in the background, and `job_status` report
it; then let `cancel_job` stop a job between hours, and let finished jobs expire.
:::
:::

:::step{type=history title="Send it away, get the result later"}
In 1888 George Eastman sold the first Kodak camera, loaded with film for 100 pictures. When it was full, its owner did
not develop anything: they posted the whole camera back to the factory in Rochester, New York, and some time later
received their prints, with the camera loaded again.

:::photo{src="/lesson-images/mcp-servers/kodak-1889.webp" alt="A printed advertisement reading The Kodak Camera, You press the button, we do the rest, with a drawing of hands holding a box camera, and the price $25.00, loaded for 100 pictures" credit="Unknown artist, Eastman Dry Plate and Film Co." license="Public domain" source="https://commons.wikimedia.org/wiki/File:You_press_the_button,_we_do_the_rest_(Kodak).jpg"}
A Kodak advertisement of November 1889: "You press the button, we do the rest." The slow part of photography became a job done elsewhere, with the result delivered later.
:::

A job in software works the same way: you hand the work over, keep a reference, and the result is ready when it is ready.
:::

:::step{type=concept title="Jobs: start, poll, cancel" file="05-long-jobs/src/main/java/com/opsdesk/JobStore.java" line="1-50"}
The pattern has three operations:

| Tool | Does | Answers |
|---|---|---|
| `start_log_export(service, hours)` | saves a job, hands the work to a background thread | **at once**: the job id and how to follow it |
| `job_status(id)` | reads the job | `working` (hour N of M), `completed` (the result), `failed`, or `cancelled` |
| `cancel_job(id)` | marks the job to stop | at once; the work stops at its next check |

These status names are not invented here. MCP's **Tasks extension** (`io.modelcontextprotocol/tasks`, from the ext-tasks
repository) standardises exactly this: a request may return a task id instead of a result, and clients call `tasks/get`
and `tasks/cancel`, with the statuses `working`, `input_required`, `completed`, `failed` and `cancelled`. We searched the
lab's libraries: neither the MCP Java SDK 2.2.1 nor Spring AI 2.1.1 implements it yet. So Opsdesk offers the same shape as
ordinary tools, which every client can already call; moving to the extension later changes the wire, not the design.

Four rules make jobs safe:

1. **Answer at once.** The start call does no slow work itself.
2. **Bound the workers.** `ExportJobs` has a pool of two threads (`Executors.newFixedThreadPool(2)`): a burst of
   requests queues up instead of taking every thread in the server.
3. **Every path ends the job.** Completed, cancelled or failed (catch the exception): a job that stays `working`
   for ever is the worst result.
4. **Results expire.** A finished job's result can be read for `opsdesk.job-ttl` (10 minutes). After that its id is refused.

`JobStore.java` keeps the jobs. A `Job` is a record, so it never changes: each of the store's methods puts a new version of
the job in place of the old one.

| Method | What it does |
|---|---|
| `save(job)`, `find(id)` | keep a job, look one up |
| `progress(id, done)` | note how many hours are done |
| `requestCancel(id)`, `cancelRequested(id)` | ask a job to stop, and see whether somebody asked |
| `finish(id, status, result, expiresAt)` | end the job, with its result, kept until a time |

`LogArchive.java` has the slow work: `export(service, hours, afterHour, stop)`. Its last two arguments are functions that
you give it. It calls `afterHour` with a number each time an hour is done, and it asks `stop` before each hour. This call would
print `hour 1 is done`, `hour 2 is done`, `hour 3 is done`, and never stop early:

```java
archive.export("search", 3, n -> System.out.println("hour " + n + " is done"), () -> false);
```

`export` returns its result as text, or `null` when it was told to stop.

Check yourself: why does cancelling not stop the thread at once? (Stopping a thread in the middle of its work can leave
things half done. Cancellation is a request that the work honours at a safe point: here, between hours.)
:::

:::step{type=example title="Worked example: a mail to four thousand shops"}
Only to read; it is not in your project. Kaveri Cloud writes to its shops when checkout is slow. The mail server takes a
thousand addresses in half a second, so one mailing takes two seconds:

```java
record Mailing(int sent, String state) {}

class ShopMails {
    private final Map<String, Mailing> mailings = new ConcurrentHashMap<>();
    private final ExecutorService worker = Executors.newFixedThreadPool(1);

    String start(String subject) {
        String id = "mail-" + (mailings.size() + 1);
        mailings.put(id, new Mailing(0, "sending"));
        worker.submit(() -> send(id, subject));
        return id;
    }

    private void send(String id, String subject) {
        try {
            for (int batch = 1; batch <= 4; batch++) {
                MailServer.send(subject, batch);
                mailings.put(id, new Mailing(batch * 1000, "sending"));
            }
            mailings.put(id, new Mailing(4000, "sent"));
        } catch (RuntimeException e) {
            mailings.put(id, new Mailing(mailings.get(id).sent(), "failed: " + e.getMessage()));
        }
    }
}
```

We started one mailing, and looked at it right away, after 1.2 seconds, and after 2.4 seconds. Then we started another one and
let the mail server break in the third batch:

```text
mail-1 after 1 ms
Mailing[sent=0, state=sending]
Mailing[sent=2000, state=sending]
Mailing[sent=4000, state=sent]
mail-2 Mailing[sent=2000, state=failed: the mail server hung up]
```

1. `start` saves the mailing **first**. If it came after `submit`, a quick reader could ask about a mailing that is not there yet.
2. `worker.submit(() -> send(id, subject))` puts the work in the worker's queue and returns immediately. `send` runs on the
   worker's thread, while `start` has long answered.
3. `send` writes down each batch, so a reader sees how far it is.
4. The `catch` is the important part. Nobody waits for `send`, so nobody would see its exception. Without the `catch`, `mail-2`
   would say `sending` for ever.
:::

:::step{type=task task=job_handle title="Your turn: start and follow" file="05-long-jobs/src/main/java/com/opsdesk/ExportJobs.java" line="44-50"}
Write two tools in `ExportJobs`. The fields are there: `jobs`, `archive`, `workers`, `ttl`, and `newId()` for the id.

**`start_log_export(service, hours)`** (a `Service` and an `int`) starts an export and answers at once:

| Call | Answer |
|---|---|
| `hours` is not 1 to 24 | `Results.error` that says which hours are possible |
| otherwise | the job's id, about how long it will take (half a second for each hour), and that `job_status` follows it |

**`job_status(id)`** says how a job is. Its answer begins with the job's status, because that is the word a model looks for:

| The job | Answer |
|---|---|
| is still running | `working:`, the service, and how many hours of how many are done |
| is done | `completed:` and the export's result |
| was told to stop | `cancelled:` and after which hour it stopped |
| broke | `Results.error` with `failed:` and the reason |

Between the two is the work itself, in a method of its own that runs on one of the `workers`. It calls `archive.export`, passes
the progress on to `jobs`, asks `jobs` whether to stop, and **always** ends the job, with the right status, for `ttl`.

Press **Check**. It measures how long the start takes, follows a 4-hour export hour by hour until it completes, and breaks the
archive once to see what your job says then.
:::

:::step{type=try title="Try it: a day of logs in the background"}
Stop the Opsdesk of the chapter before (**Ctrl+C** in its terminal), and start this one. The first part of the line clears
the folder that chapter 3 introduced, so the services run their first versions again:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/05-long-jobs && mvn -q -o spring-boot:run
```

In a second terminal, start a day's export, then ask after 3, 8 and 13 seconds:

```bash run
cd /workspace/05-long-jobs
ask() { bash modern.sh tools/call "{\"name\":\"$1\",\"arguments\":$2}" "$1" | jq -r '.result.content[0].text'; }
STARTED=$(ask start_log_export '{"service":"CHECKOUT","hours":24}'); echo "$STARTED"
JOB=$(grep -o 'job_[A-Za-z0-9_-]\{22\}' <<< "$STARTED")
for pause in 3 5 5; do sleep $pause; ask job_status "{\"id\":\"$JOB\"}"; done
```

```text
Started job job_nHBO5s1YJADrGIDSW1wtmQ: exporting the last 24 hours of checkout logs, about 12 seconds. Ask job_status with this id every few seconds; cancel_job stops it.
working: checkout, hour 5 of 24. Ask again in a few seconds.
working: checkout, hour 14 of 24. Ask again in a few seconds.
completed: Exported 1719 lines of checkout logs (the last 24 hours of 3 December); 279 card numbers masked.
```

The first line came at once. In the thirteen seconds after it, this terminal could have done something else.
:::

:::step{type=task task=job_cancel title="Your turn: cancel, and forget" file="05-long-jobs/src/main/java/com/opsdesk/ExportJobs.java" line="51-54"}
Add the third tool, **`cancel_job(id)`**, and make `job_status` strict about ids:

| Tool | The id | Answer |
|---|---|---|
| `cancel_job` | nobody knows it | `Results.error` that points to `start_log_export` |
| `cancel_job` | the job is over | nothing changes; say that it is **already** completed, cancelled or failed |
| `cancel_job` | the job is running | ask `jobs` to stop it, and say that it stops before its next hour |
| `job_status` | nobody knows it | `Results.error` that points to `start_log_export` |
| `job_status` | the job ended, and its `expiresAt` is over | the same answer as for an id that nobody knows |

A running job has no `expiresAt` yet: it is `null` until `finish` sets it. `finished()` on a job tells you which kind you have.

Press **Check**. It asks about an unknown job, cancels a 24-hour export while it works, cancels it again, and waits for
it to expire (3 seconds in the check).
:::

:::step{type=try title="Try it: stop"}
Restart Opsdesk in the first terminal (**Ctrl+C**, then the same command):

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/05-long-jobs && mvn -q -o spring-boot:run
```

In the second terminal, start a day's export of payments-api, change your mind after two seconds, and ask a second later:

```bash run
cd /workspace/05-long-jobs
ask() { bash modern.sh tools/call "{\"name\":\"$1\",\"arguments\":$2}" "$1" | jq -r '.result.content[0].text'; }
JOB=$(ask start_log_export '{"service":"PAYMENTS_API","hours":24}' | grep -o 'job_[A-Za-z0-9_-]\{22\}')
sleep 2
ask cancel_job "{\"id\":\"$JOB\"}"
sleep 1
ask job_status "{\"id\":\"$JOB\"}"
ask cancel_job "{\"id\":\"$JOB\"}"
```

```text
Cancelling job job_qbztCVT3ToFlw8poqPs7dQ: it stops before its next hour. job_status will say cancelled.
cancelled: stopped after hour 4 of 24.
Job job_qbztCVT3ToFlw8poqPs7dQ already cancelled; nothing to cancel.
```

The last line is a second cancel. It changes nothing, and says so.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The export throws an exception halfway through, and nobody catches it. What does `job_status` say from then on?
:::
- [x] `working`, at the hour that the job had reached, however long you wait
- [ ] `failed`, with the words of the exception as the reason
- [ ] It refuses the id, because the job ended together with its thread
:::explain
The job's status changes only when your code changes it. An exception that escapes ends the work, not the job. Catch it and
finish the job as `failed`, with a reason.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Fifty engineers start a day's export in the same minute. With a pool of two workers, what happens?
:::
- [ ] Fifty threads read the archive at once, and every one of them is slow
- [x] Two exports run, and the others wait at hour 0
- [ ] Two exports run, and the other engineers get an error
:::explain
A bounded pool protects the archive and the server. The waiting jobs say `working`, hour 0. A real system would also have a
status of its own for them ("queued"), and refuse new jobs when the queue is long.
:::
:::

:::step{type=deep-dive title="Go deeper: jobs in practice"}
- **Jobs and copies.** `JobStore` and the worker threads live in one process. With three copies of Opsdesk, put jobs in
  a shared store and their work on a queue that any copy's workers take from; a job must survive the copy that started
  it restarting.
- **Who may see a job.** Today any caller with the id can read and cancel it. Opsdesk does not know who is calling: everybody
  has the same key. That changes in the next chapters, and from chapter 7 on a job belongs to the engineer who started it.
- **Polling politely.** Tell clients how often to ask (the Tasks extension has a suggested interval). Or let them listen:
  a job could have a status resource with `resources/updated` (chapter 4).
- **The Tasks extension** also covers `input_required` during a task (a confirmation half way) via `tasks/update`, and
  durable task ids across client restarts.
- **Spec and docs:** MCP Tasks extension (ext-tasks, `io.modelcontextprotocol/tasks`); MCP specification 2026-07-28,
  "Cancellation"; Java, `java.util.concurrent.ExecutorService`.
:::

:::step{type=recap}
You can now:

- turn slow work into a job: start at once, run in the background, follow by id;
- report `working`, `completed`, `failed` and `cancelled`, the statuses of MCP's Tasks extension;
- cancel cooperatively, at a safe point;
- bound background work with a fixed pool, end every job, and expire old results.

That ends Part 1. Next, Part 2, chapter 6: signing in with OAuth, so Opsdesk knows **who** is calling.
:::

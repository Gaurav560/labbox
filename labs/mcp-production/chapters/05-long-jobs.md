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
and `tasks/cancel`, with the statuses `working`, `input_required`, `completed`, `failed` and `cancelled`. We looked in
the lab's jars: neither the MCP Java SDK 2.2.0 nor Spring AI 2.1 implements it yet. So Opsdesk offers the same shape as
ordinary tools, which every client can already call; moving to the extension later changes the wire, not the design.

Four rules make jobs safe:

1. **Answer at once.** The start call does no slow work itself.
2. **Bound the workers.** `ExportJobs` has a pool of two threads (`Executors.newFixedThreadPool(2)`): a burst of
   requests queues up instead of taking every thread in the server.
3. **Every path ends the job.** Completed, cancelled or failed (catch the exception): a job that stays `working`
   for ever is the worst result.
4. **Results expire.** A finished job is kept for `opsdesk.job-ttl` (10 minutes), then forgotten.

Open `JobStore.java` (the jobs, with `progress`, `requestCancel`, `cancelRequested` and `finish`) and `LogArchive.java`
(`export(service, hours, afterHour, stop)`: calls `afterHour` after each hour, checks `stop` before each, and returns
`null` when stopped).

Check yourself: why does cancelling not stop the thread at once? (Stopping a thread in the middle of its work can leave
things half done. Cancellation is a request that the work honours at a safe point: here, between hours.)
:::

:::step{type=task task=job_handle title="Your turn: start and follow" file="05-long-jobs/src/main/java/com/opsdesk/ExportJobs.java" line="44-50"}
In `ExportJobs`:

1. `start_log_export(Service service, int hours)`: check `hours` (1 to 24); `jobs.save(new JobStore.Job(newId(), ...,
   "working", 0, null, false, null))`; `workers.submit(() -> run(id, service.id(), hours))`; answer with the job id, a
   rough duration (half a second per hour), and that `job_status` follows it.
2. `run(...)`: `archive.export(service, hours, done -> jobs.progress(id, done), () -> jobs.cancelRequested(id))`; then
   `jobs.finish(id, result == null ? "cancelled" : "completed", result, expiry)`. Catch `RuntimeException`, log it, and
   finish as `failed`.
3. `job_status(String id)`: `working: checkout, hour 5 of 24. Ask again in a few seconds.`, or `completed: ` and the
   result, or `cancelled: stopped after hour N of M.`, or `failed: ` (as an error).

Restart Opsdesk and start a day's export, then ask a few times. Captured in this lab with the finished code (polls after
3, 8 and 13 seconds):

```text
Started job job_9tFlwEWFDiQTw5RKqrArUA: exporting the last 24 hours of checkout logs, about 12 seconds. Ask job_status with this id every few seconds; cancel_job stops it.
working: checkout, hour 5 of 24. Ask again in a few seconds.
working: checkout, hour 14 of 24. Ask again in a few seconds.
completed: Exported 1719 lines of checkout logs (the last 24 hours of 3 December); 279 card numbers masked.
```

In the check's run, `start_log_export` answered in 3 milliseconds. Press **Check**. It times the start, then polls a
4-hour export until it completes.
:::

:::step{type=task task=job_cancel title="Your turn: cancel, and forget" file="05-long-jobs/src/main/java/com/opsdesk/ExportJobs.java" line="51-54"}
1. `cancel_job(String id)`: unknown id, `Results.error` pointing to `start_log_export`; a finished job, leave it and say
   it is already completed, cancelled or failed; a working job, `jobs.requestCancel(id)` and say it stops before its
   next hour.
2. In `job_status`, refuse an unknown id, and a finished job past its `expiresAt`, the same way.

Captured in this lab with the finished code, a day's export of payments-api cancelled after 2 seconds, then asked about
a second later:

```text
Cancelling job job_l9RFZ95_BShjg768lXB_Zg: it stops before its next hour. job_status will say cancelled.
cancelled: stopped after hour 4 of 24.
```

Press **Check**. It asks about an unknown job, cancels a 24-hour export while it works, cancels it again, and waits for
it to expire (3 seconds in the check).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`run(...)` throws an exception halfway through, and nobody catches it. What does `job_status` say, for ever?
:::
- [ ] `failed`
- [x] `working`, stuck at the hour it reached
- [ ] Nothing: the job disappears
:::explain
The job's status changes only when your code changes it. An exception that escapes the worker ends the thread, not the
job. Catch it and finish the job as `failed`, with a reason.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Fifty engineers start a day's export in the same minute. With a pool of two workers, what happens?
:::
- [ ] Fifty threads read the archive at once
- [x] Two exports run; the others wait in the queue, reported as working at hour 0
- [ ] The extra requests are refused
:::explain
A bounded pool protects the archive and the server. A real system would also say "queued" as its own status, and might
refuse new jobs when the queue is long (chapter 7 adds limits per caller).
:::
:::

:::step{type=deep-dive title="Go deeper: jobs in practice"}
- **Jobs and copies.** `JobStore` and the worker threads live in one process. With three copies of Opsdesk, put jobs in
  a shared store and their work on a queue that any copy's workers take from; a job must survive the copy that started
  it restarting.
- **Who may see a job.** Today any caller with the id can read and cancel it. Bind jobs to the engineer who started them
  (chapter 7).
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

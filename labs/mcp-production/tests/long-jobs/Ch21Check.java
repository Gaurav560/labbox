package com.opsdesk.check;

import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;
import java.util.function.IntConsumer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

import com.opsdesk.JobStore;
import com.opsdesk.LogArchive;
import com.opsdesk.LogStore;

/** Chapter 5: a job that outlives the request. Finished jobs are kept 3 seconds here. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT, properties = "opsdesk.job-ttl=3s")
class Ch21Check {

    static final int PORT = Ports.free();

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @org.springframework.test.context.DynamicPropertySource
    static void door(org.springframework.test.context.DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    static final Pattern JOB = Pattern.compile("\\b(job_(?!status\\b)[A-Za-z0-9_-]+)");

    /** The hours that the archive has read for the 24-hour export, whatever the job says about itself. */
    static final AtomicInteger READ = new AtomicInteger();
    /** How many exports of 2 hours are in the archive now, and the most at one time. */
    static final AtomicInteger INSIDE = new AtomicInteger(), MOST = new AtomicInteger();

    /** The real archive, except that it breaks in the second hour when it is asked for exactly 7 hours, and counts when it is asked for 2 or 24. */
    @TestConfiguration
    static class ArchiveThatBreaks {
        @Bean
        @Primary
        LogArchive archiveThatBreaks(LogStore logs) {
            return new LogArchive(logs) {
                @Override
                public String export(String service, int hours, IntConsumer afterHour, BooleanSupplier stop) {
                    if (hours == 7) {
                        afterHour.accept(1);
                        throw new IllegalStateException("the archive does not answer");
                    }
                    if (hours == 2) {
                        MOST.accumulateAndGet(INSIDE.incrementAndGet(), Math::max);
                        try {
                            return super.export(service, hours, afterHour, stop);
                        } finally {
                            INSIDE.decrementAndGet();
                        }
                    }
                    if (hours == 24) {
                        return super.export(service, hours, done -> {
                            READ.incrementAndGet();
                            afterHour.accept(done);
                        }, stop);
                    }
                    return super.export(service, hours, afterHour, stop);
                }
            };
        }
    }

    @LocalServerPort
    int port;

    @Autowired
    JobStore jobs;

    /** Does this answer say how long an export of 4 hours takes, about? 2 seconds, 2000 ms, PT2S, half a second for each hour. */
    static boolean twoSeconds(String text) {
        if (Pattern.compile("(?i)half a second|\\b0[.,]5|\\btwo\\b|\\bthree seconds").matcher(text).find()) return true;
        Matcher m = Pattern.compile("(?i)(\\d+(?:[.,]\\d+)?)\\s*(ms|milli\\w*|s|sec\\w*)\\b").matcher(text);
        while (m.find()) {
            double seconds = Double.parseDouble(m.group(1).replace(',', '.')) / (m.group(2).toLowerCase().startsWith("m") ? 1000 : 1);
            if (seconds >= 1.5 && seconds <= 3.5) return true;
        }
        return false;
    }

    static String id(String text) {
        Matcher m = JOB.matcher(text);
        return m.find() ? m.group(1) : null;
    }

    static final Pattern STATUS = Pattern.compile("(?i)^(working|completed|cancell?ed|failed)\\b");

    /** An answer of job_status. The status at its beginning may have capitals, and canceled is a spelling, too: "Working: ..." says the same as "working: ...". */
    static String said(tools.jackson.databind.JsonNode answer) {
        return STATUS.matcher(Modern.text(answer)).replaceFirst(word -> word.group().toLowerCase().replace("canceled", "cancelled"));
    }

    static String status(Modern m, String id) throws Exception {
        return said(m.tool("job_status", Map.of("id", id)).result());
    }

    @Test
    void jobHandle() {
        R.task("job_handle", () -> {
            var m = new Modern(port);
            long t0 = System.currentTimeMillis();
            var r = m.tool("start_log_export", Map.of("service", "CHECKOUT", "hours", 4));
            long took = System.currentTimeMillis() - t0;
            for (int again = 0; took > 1500 && again < 2; again++) {
                // The export takes 2 seconds. A tool that waits for it is slow every time; a busy computer only now and then.
                t0 = System.currentTimeMillis();
                r = m.tool("start_log_export", Map.of("service", "CHECKOUT", "hours", 4));
                took = System.currentTimeMillis() - t0;
            }
            String text = Modern.text(r.result());
            String id = id(text);
            if (r.error().has("code") || id == null) {
                boolean none = r.last().toString().contains("Unknown tool");
                R.fail("job_handle", none ? "there is no tool start_log_export yet. It is a method in ExportJobs with @McpTool, and the TODO there marks the place."
                        : "start_log_export should answer with a job id, like job_...", "Started job job_...", none ? "Unknown tool: start_log_export" : r.last().toString());
                return;
            }
            if (took > 1500) {
                R.fail("job_handle", "start_log_export took " + took + " ms: it waited for the export. Hand the work to workers.submit(...) and answer at once.",
                        "an answer in well under a second", took + " ms");
                return;
            }
            if (!id.matches("job_[A-Za-z0-9_-]{22,}")) {
                R.fail("job_handle", "job ids must be unguessable: use newId().", "job_ and 22 random characters", id);
                return;
            }
            String told = text.replace(id, "").replaceAll("(?i)\\b(4|24)[ -]hours?\\b", "");
            if (!told.contains("job_status") || !twoSeconds(told)) {
                R.fail("job_handle", !told.contains("job_status") ? "the answer gives the id, and not what to do with it. Say that job_status tells how the job is going."
                        : "the answer should also say about how long the export will take, so that the model does not ask every second: half a second for each hour, here 2 seconds.",
                        "... about 2 seconds. Ask job_status with this id ...", text);
                return;
            }
            String first = status(m, id);
            if (!first.startsWith("working")) {
                R.fail("job_handle", jobs.find(id).isEmpty() ? "start_log_export answered with an id, and there is no job with that id. Save the job before the work begins: jobs.save(new JobStore.Job(...))."
                        : first.toLowerCase().contains("working") ? "job_status says working, but not as its first word. The answer begins with the status, because that is the word a model looks for."
                        : "right after starting, job_status should say working, with the hour reached.", "working: checkout, hour 0 of 4 ...", first);
                return;
            }
            String progress = first.toLowerCase();
            if (!progress.contains("checkout") || !Pattern.compile("\\b4\\b").matcher(progress).find() || !Pattern.compile("\\b[0-3]\\b").matcher(progress).find()) {
                R.fail("job_handle", "while a job is running, job_status should name the service, and how many hours of how many are done. A model tells its user what it reads there.",
                        "working: checkout, hour 0 of 4 ...", first);
                return;
            }
            String last = first;
            int working = 1;
            boolean moved = false;
            for (int i = 0; i < 40 && !last.startsWith("completed"); i++) {
                Thread.sleep(250);
                last = status(m, id);
                if (last.startsWith("working")) {
                    working++;
                    moved |= !last.equals(first);
                }
            }
            var end4 = jobs.find(id).map(JobStore.Job::expiresAt).orElse(null);
            boolean over = jobs.find(id).map(JobStore.Job::finished).orElse(false);
            if (over && end4 == null) {
                R.fail("job_handle", "the export is over, and the job has no expiresAt. jobs.finish wants the time until which it is kept, counted from now: Instant.now().plus(ttl).",
                        "expiresAt, 3 seconds after the end in this check", "expiresAt null; job_status said: " + last);
                return;
            }
            if (!last.startsWith("completed") || !last.contains("Exported")) {
                R.fail("job_handle", last.startsWith("completed") ? "job_status says completed, and not what came out. archive.export returns the result: give it to jobs.finish, and show it after completed."
                        : !over ? "the export of 4 hours takes about 2 seconds, and after 10 the job still says working. Whatever happens, the work ends with jobs.finish and the right status."
                        : "the job should finish (about 2 seconds for 4 hours), and job_status then gives the export's result.",
                        "completed: Exported ...", last);
                return;
            }
            if (working >= 5 && !moved) {
                R.fail("job_handle", "the job ran for two seconds, and job_status said the same thing all the time. Pass the progress on: archive.export calls "
                        + "your function afterHour each time an hour is done, and jobs.progress notes it.", "working: ... hour 1 of 4, then hour 2 of 4 ...", first);
                return;
            }
            var now = java.time.Instant.now();
            if (end4.isBefore(now.minusSeconds(1)) || end4.isAfter(now.plusSeconds(4))) {
                R.fail("job_handle", "a finished job is kept for ttl, counted from its end: that is 3 seconds in this check. jobs.finish wants the time when it is over, Instant.now().plus(ttl).",
                        "expiresAt about " + now.plusSeconds(3), "expiresAt " + end4);
                return;
            }
            for (int hours : new int[] {30, 25, 0, -1}) {
                var refused = m.tool("start_log_export", Map.of("service", "CHECKOUT", "hours", hours)).result();
                if (!refused.path("isError").asBoolean(false)) {
                    R.fail("job_handle", "start_log_export accepted " + hours + " hours. " + (hours > 24 ? "One day has 24" : "There is nothing to export then")
                            + ": refuse hours outside 1 to 24 with Results.error.", "isError, hours must be between 1 and 24", Modern.text(refused));
                    return;
                }
            }
            var day = m.tool("start_log_export", Map.of("service", "CHECKOUT", "hours", 24)).result();
            String whole = id(Modern.text(day));
            if (day.path("isError").asBoolean(false) || whole == null) {
                R.fail("job_handle", "start_log_export refused 24 hours. 1 and 24 are both possible: a whole day is what people need for a postmortem.", "Started job job_...", Modern.text(day));
                return;
            }
            jobs.requestCancel(whole);
            for (int i = 0; i < 12 && status(m, whole).startsWith("working"); i++) Thread.sleep(150);
            if (status(m, whole).startsWith("working")) {
                R.fail("job_handle", "somebody asked for the end of a running export (jobs.requestCancel), and the export read on. The last argument of archive.export is a question that it "
                        + "asks before each hour: () -> jobs.cancelRequested(id).", "cancelled: stopped after hour 1 of 24.", status(m, whole));
                return;
            }
            for (int i = 0; i < 4; i++) m.tool("start_log_export", Map.of("service", "SEARCH", "hours", 2));
            Thread.sleep(700);
            if (MOST.get() > 2) {
                R.fail("job_handle", "four exports were started one after the other, and " + MOST.get() + " of them read the archive at the same time. The archive is shared: hand the work to "
                        + "workers, the pool with two threads. The others then wait for their turn.", "2 at a time", MOST.get() + " at a time");
                return;
            }
            String broken = id(Modern.text(m.tool("start_log_export", Map.of("service", "CHECKOUT", "hours", 7)).result()));
            var end = m.tool("job_status", Map.of("id", String.valueOf(broken))).result();
            for (int i = 0; i < 24 && said(end).startsWith("working"); i++) {
                Thread.sleep(250);
                end = m.tool("job_status", Map.of("id", String.valueOf(broken))).result();
            }
            if (said(end).startsWith("failed") && !end.path("isError").asBoolean(false)) {
                R.fail("job_handle", "the archive broke in the middle of an export, and job_status says failed. But isError is false, so a client takes it for a success: this one is a Results.error.",
                        "isError true", Modern.text(end));
                return;
            }
            if (!said(end).startsWith("failed") || !end.path("isError").asBoolean(false)) {
                R.fail("job_handle", "in this check the archive broke in the middle of an export (it threw an exception), and job_status did not "
                        + "say so. Catch the exception where the work runs, and finish the job as failed.", "isError, failed: the archive does not answer", Modern.text(end));
                return;
            }
            if (!Modern.text(end).contains("does not answer")) {
                R.fail("job_handle", "job_status says failed, and not why. The exception's message is the reason: give it to jobs.finish as the result, and show it.",
                        "failed: the archive does not answer", Modern.text(end));
                return;
            }
            R.pass("job_handle", "start_log_export answered in " + took + " ms with " + id.substring(0, 8) + "...; job_status said \"" + first
                    + "\" and then \"" + last.substring(0, Math.min(60, last.length())) + "...\"; when the archive broke, it said failed.");
        });
    }

    @Test
    void jobCancel() {
        R.task("job_cancel", () -> {
            var m = new Modern(port);
            var first = m.tool("job_status", Map.of("id", "job_doesnotexist"));
            if (first.last().toString().contains("Unknown tool")) {
                R.fail("job_cancel", "finish job_handle first: there is no tool job_status yet, so nobody could see how a cancelled job ends.", "a tool job_status(id)", "Unknown tool: job_status");
                return;
            }
            var unknown = first.result();
            if (!unknown.path("isError").asBoolean(false) || !Modern.text(unknown).contains("start_log_export")) {
                R.fail("job_cancel", "an unknown job id should get Results.error pointing to start_log_export.", "isError ... start_log_export", Modern.text(unknown));
                return;
            }
            var nothing = m.tool("cancel_job", Map.of("id", "job_doesnotexist"));
            if (nothing.error().has("code")) {
                R.fail("job_cancel", "there is no tool cancel_job yet.", "a tool cancel_job(id)", nothing.error().toString());
                return;
            }
            if (!nothing.result().path("isError").asBoolean(false) || !Modern.text(nothing.result()).contains("start_log_export")) {
                R.fail("job_cancel", "cancel_job should answer an unknown id with Results.error pointing to start_log_export.", "isError ... start_log_export",
                        Modern.text(nothing.result()));
                return;
            }
            long asked = System.nanoTime();
            String id = id(Modern.text(m.tool("start_log_export", Map.of("service", "SEARCH", "hours", 24)).result()));
            long took = (System.nanoTime() - asked) / 1_000_000;
            if (id == null) {
                R.fail("job_cancel", "finish job_handle first: start_log_export must answer with a job id.");
                return;
            }
            if (took > 6000) {
                R.fail("job_cancel", "finish job_handle first: start_log_export waited for the whole export, so there was nothing left to cancel.",
                        "an answer at once", took + " ms");
                return;
            }
            Thread.sleep(1200);
            var running = m.tool("job_status", Map.of("id", id)).result();
            if (running.path("isError").asBoolean(false) || !said(running).startsWith("working")) {
                R.fail("job_cancel", "a job that is still running got this answer from job_status. Its expiresAt is null until finish sets it, so ask finished() before you compare the time.",
                        "working: search, hour 2 of 24 ...", Modern.text(running));
                return;
            }
            var c = m.tool("cancel_job", Map.of("id", id));
            String last = "";
            for (int i = 0; i < 20 && !last.matches("(?s)(cancelled|completed|failed).*"); i++) {
                Thread.sleep(200);
                last = status(m, id);
            }
            if (last.startsWith("completed") && !last.contains("24 hours")) {
                R.fail("job_cancel", "the export stopped, and the job says completed. When archive.export was told to stop, it returns null: finish the job as "
                        + "cancelled then.", "cancelled: stopped after hour 3 of 24.", last);
                return;
            }
            if (c.error().has("code") || !last.startsWith("cancelled") || last.contains("24 of 24")) {
                R.fail("job_cancel", "the job went on after cancel_job. Two things belong together: cancel_job notes the wish (jobs.requestCancel), and the "
                        + "export asks for it before each hour (the last argument of archive.export, with jobs.cancelRequested).",
                        "cancelled: stopped after hour 3 of 24.", last + " / " + c.last());
                return;
            }
            if (!Pattern.compile("\\d").matcher(last).find()) {
                R.fail("job_cancel", "the job was stopped, and job_status does not say how far it got: after which hour of how many.", "cancelled: stopped after hour 3 of 24.", last);
                return;
            }
            String promise = Modern.text(c.result());
            if (!Pattern.compile("(?i)hour|job_status|next|soon|shortly|moment|current|before").matcher(promise).find()) {
                R.fail("job_cancel", "cancel_job sounds as if the job were over, and at that moment it is still reading an hour of logs. In its last hour it does not stop at all. Say that it stops before "
                        + "its next hour, and that job_status tells how it ended.", "it stops before its next hour", promise);
                return;
            }
            int then = READ.get();
            var again = m.tool("cancel_job", Map.of("id", id)).result();
            if (!Modern.text(again).toLowerCase().contains("already")) {
                R.fail("job_cancel", "cancelling a finished job should change nothing and say it already finished.", "already cancelled ...", Modern.text(again));
                return;
            }
            // Time for three more hours of logs: the word "cancelled" alone stops nothing. (One hour may still have been on its way.)
            Thread.sleep(1700);
            int more = READ.get() - then;
            String now = status(m, id);
            if (more > 1 || now.startsWith("completed") || now.startsWith("working")) {
                R.fail("job_cancel", "the job says cancelled, but its export goes on: the archive read " + more + " more hours after that, and at the end the job "
                        + "will say completed. Do not write the status in cancel_job. Note the wish there (jobs.requestCancel), let the export ask for it "
                        + "before each hour (the last argument of archive.export, with jobs.cancelRequested), and end the job where the export ends.",
                        "no more hours after the cancel", now);
                return;
            }
            // The workers are still there for the next export.
            var next = m.tool("start_log_export", Map.of("service", "SEARCH", "hours", 1));
            String other = id(Modern.text(next.result()));
            Thread.sleep(1800);
            if (other == null || !status(m, other).startsWith("completed")) {
                R.fail("job_cancel", "after the cancel, the next export does not work any more. cancel_job may stop only this one job. Leave the pool of workers alone: the job looks for the wish by "
                        + "itself, before each hour.", "completed: Exported ...", other == null ? next.last().toString() : status(m, other));
                return;
            }
            var gone = m.tool("job_status", Map.of("id", id)).result();
            if (!gone.path("isError").asBoolean(false)) {
                R.fail("job_cancel", "finished jobs are kept for opsdesk.job-ttl (3 seconds in this check), then job_status refuses them.",
                        "isError: No job ...", Modern.text(gone));
                return;
            }
            String forgotten = Modern.text(gone).replace(id, "..."), never = Modern.text(unknown).replace("job_doesnotexist", "...");
            if (!forgotten.equals(never)) {
                R.fail("job_cancel", "the time of this job is over, and job_status still knows it: the answer is another one than for an id that nobody made. Give the same answer for both.", never, forgotten);
                return;
            }
            R.pass("job_cancel", "A 24-hour export was cancelled while working (\"" + last + "\"), a second cancel changed nothing, and the "
                    + "finished job expired after its time.");
        });
    }
}

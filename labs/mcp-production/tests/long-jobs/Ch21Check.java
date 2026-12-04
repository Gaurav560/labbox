package com.opsdesk.check;

import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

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

    static final Pattern JOB = Pattern.compile("\\b(job_[A-Za-z0-9_-]+)");

    @LocalServerPort
    int port;

    static String id(String text) {
        Matcher m = JOB.matcher(text);
        return m.find() ? m.group(1) : null;
    }

    static String status(Modern m, String id) throws Exception {
        return Modern.text(m.tool("job_status", Map.of("id", id)).result());
    }

    @Test
    void jobHandle() {
        R.task("job_handle", () -> {
            var m = new Modern(port);
            long t0 = System.currentTimeMillis();
            var r = m.tool("start_log_export", Map.of("service", "CHECKOUT", "hours", 4));
            long took = System.currentTimeMillis() - t0;
            String text = Modern.text(r.result());
            String id = id(text);
            if (r.error().has("code") || id == null) {
                R.fail("job_handle", "start_log_export should answer with a job id, like job_...", "Started job job_...", r.last().toString());
                return;
            }
            if (took > 1000) {
                R.fail("job_handle", "start_log_export took " + took + " ms: it waited for the export. Hand the work to workers.submit(...) and answer at once.",
                        "an answer in well under a second", took + " ms");
                return;
            }
            if (!id.matches("job_[A-Za-z0-9_-]{22,}")) {
                R.fail("job_handle", "job ids must be unguessable: use newId().", "job_ and 22 random characters", id);
                return;
            }
            String first = status(m, id);
            if (!first.startsWith("working")) {
                R.fail("job_handle", "right after starting, job_status should say working, with the hour reached.", "working: checkout, hour 0 of 4 ...", first);
                return;
            }
            String last = first;
            for (int i = 0; i < 40 && !last.startsWith("completed"); i++) {
                Thread.sleep(250);
                last = status(m, id);
            }
            if (!last.startsWith("completed") || !last.contains("Exported")) {
                R.fail("job_handle", "the job should finish (about 2 seconds for 4 hours), and job_status then gives the export's result.",
                        "completed: Exported ...", last);
                return;
            }
            R.pass("job_handle", "start_log_export answered in " + took + " ms with " + id.substring(0, 8) + "...; job_status said \"" + first
                    + "\" and then \"" + last.substring(0, Math.min(60, last.length())) + "...\"");
        });
    }

    @Test
    void jobCancel() {
        R.task("job_cancel", () -> {
            var m = new Modern(port);
            var unknown = m.tool("job_status", Map.of("id", "job_doesnotexist")).result();
            if (!unknown.path("isError").asBoolean(false) || !Modern.text(unknown).contains("start_log_export")) {
                R.fail("job_cancel", "an unknown job id should get Results.error pointing to start_log_export.", "isError ... start_log_export", Modern.text(unknown));
                return;
            }
            String id = id(Modern.text(m.tool("start_log_export", Map.of("service", "SEARCH", "hours", 24)).result()));
            if (id == null) {
                R.fail("job_cancel", "finish job_handle first: start_log_export must answer with a job id.");
                return;
            }
            Thread.sleep(1200);
            var c = m.tool("cancel_job", Map.of("id", id));
            String last = "";
            for (int i = 0; i < 20 && !last.startsWith("cancelled"); i++) {
                Thread.sleep(200);
                last = status(m, id);
            }
            if (c.error().has("code") || !last.startsWith("cancelled") || last.contains("24 of 24")) {
                R.fail("job_cancel", "cancel_job should ask the job to stop (jobs.requestCancel); the export checks before each hour, so it ends "
                        + "cancelled well before hour 24.", "cancelled: stopped after hour 3 of 24.", last + " / " + c.last());
                return;
            }
            var again = m.tool("cancel_job", Map.of("id", id)).result();
            if (!Modern.text(again).contains("already")) {
                R.fail("job_cancel", "cancelling a finished job should change nothing and say it already finished.", "already cancelled ...", Modern.text(again));
                return;
            }
            Thread.sleep(3500);
            var gone = m.tool("job_status", Map.of("id", id)).result();
            if (!gone.path("isError").asBoolean(false)) {
                R.fail("job_cancel", "finished jobs are kept for opsdesk.job-ttl (3 seconds in this check), then job_status refuses them.",
                        "isError: No job ...", Modern.text(gone));
                return;
            }
            R.pass("job_cancel", "A 24-hour export was cancelled while working (\"" + last + "\"), a second cancel changed nothing, and the "
                    + "finished job expired after its time.");
        });
    }
}

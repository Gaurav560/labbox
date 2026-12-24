package com.opsdesk;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.Optional;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Log exports from the archive, as jobs: started now, finished later, checked and cancelled by id. */
@Component
public class ExportJobs {

    private static final Logger log = LoggerFactory.getLogger(ExportJobs.class);

    private final JobStore jobs;
    private final LogArchive archive;
    private final Duration ttl;
    private final Caller caller;
    /** At most two exports at a time: the archive is shared, and a burst of jobs must not take every thread. */
    private final ExecutorService workers = Executors.newFixedThreadPool(2);
    private final SecureRandom random = new SecureRandom();

    public ExportJobs(JobStore jobs, LogArchive archive, @Value("${opsdesk.job-ttl}") Duration ttl, Caller caller) {
        this.jobs = jobs;
        this.archive = archive;
        this.ttl = ttl;
        this.caller = caller;
    }

    private String newId() {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return "job_" + Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    /** The caller's own job. Someone else's id looks exactly like one that never existed. */
    private Optional<JobStore.Job> mine(String id) {
        return jobs.find(id).filter(j -> j.owner().equals(caller.subject()));
    }

    @McpTool(name = "start_log_export", title = "Start a log export",
            annotations = @McpTool.McpAnnotations(readOnlyHint = false, destructiveHint = false, idempotentHint = false, openWorldHint = false),
            description = "Starts exporting one service's archived logs for the last hours of 3 December (1 to 24), about half "
                    + "a second per hour. Answers at once with a job id: follow it with job_status, stop it with cancel_job.")
    public CallToolResult startLogExport(@McpToolParam(description = "The service") Service service,
                                         @McpToolParam(description = "How many hours back, 1 to 24") int hours) {
        if (hours < 1 || hours > 24) {
            return Results.error("hours must be between 1 and 24; you sent " + hours + ".");
        }
        String id = newId();
        jobs.save(new JobStore.Job(id, service.id(), hours, "working", 0, null, false, null, caller.subject()));
        workers.submit(() -> run(id, service.id(), hours));
        return Results.ok("Started job " + id + ": exporting the last " + hours + " hours of " + service.id()
                + " logs, about " + Math.max(1, hours / 2) + " seconds. Ask job_status with this id every few seconds; "
                + "cancel_job stops it.");
    }

    /** The work itself, on a worker thread. Every way out finishes the job, so no job stays "working" for ever. */
    private void run(String id, String service, int hours) {
        try {
            String result = archive.export(service, hours, done -> jobs.progress(id, done), () -> jobs.cancelRequested(id));
            jobs.finish(id, result == null ? "cancelled" : "completed", result, expiry());
        } catch (RuntimeException e) {
            log.warn("export job id={} failed: {}", id, e.getMessage());
            jobs.finish(id, "failed", "The export failed: " + e.getMessage(), expiry());
        }
    }

    private Instant expiry() {
        return Instant.now().plus(ttl).truncatedTo(ChronoUnit.SECONDS);
    }

    @McpTool(name = "job_status", title = "Job status",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Where a job started by start_log_export is: working (with progress), completed (with the result), "
                    + "failed or cancelled.")
    public CallToolResult jobStatus(@McpToolParam(description = "The job id, from start_log_export") String id) {
        var found = mine(id);
        if (found.isEmpty() || (found.get().finished() && Instant.now().isAfter(found.get().expiresAt()))) {
            return Results.error("No job " + id + ". Finished jobs are kept for " + (ttl.toMinutes() > 0 ? ttl.toMinutes()
                    + " minutes" : ttl.toSeconds() + " seconds") + "; start a new one with start_log_export.");
        }
        var j = found.get();
        return switch (j.status()) {
            case "working" -> Results.ok("working: " + j.service() + ", hour " + j.done() + " of " + j.hours()
                    + (j.cancelRequested() ? " (stopping)" : "") + ". Ask again in a few seconds.");
            case "completed" -> Results.ok("completed: " + j.result());
            case "cancelled" -> Results.ok("cancelled: stopped after hour " + j.done() + " of " + j.hours() + ".");
            default -> Results.error("failed: " + j.result());
        };
    }

    @McpTool(name = "cancel_job", title = "Cancel a job",
            annotations = @McpTool.McpAnnotations(readOnlyHint = false, destructiveHint = false, idempotentHint = true, openWorldHint = false),
            description = "Asks a working job to stop. It stops before its next hour; job_status then says cancelled.")
    public CallToolResult cancelJob(@McpToolParam(description = "The job id, from start_log_export") String id) {
        var found = mine(id);
        if (found.isEmpty()) {
            return Results.error("No job " + id + ". Start one with start_log_export.");
        }
        if (found.get().finished()) {
            return Results.ok("Job " + id + " already " + found.get().status() + "; nothing to cancel.");
        }
        jobs.requestCancel(id);
        return Results.ok("Cancelling job " + id + ": it stops before its next hour. job_status will say cancelled.");
    }
}

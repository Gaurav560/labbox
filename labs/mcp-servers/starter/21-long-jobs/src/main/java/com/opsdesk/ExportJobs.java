package com.opsdesk;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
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
    /** At most two exports at a time: the archive is shared, and a burst of jobs must not take every thread. */
    private final ExecutorService workers = Executors.newFixedThreadPool(2);
    private final SecureRandom random = new SecureRandom();

    public ExportJobs(JobStore jobs, LogArchive archive, @Value("${opsdesk.job-ttl}") Duration ttl) {
        this.jobs = jobs;
        this.archive = archive;
        this.ttl = ttl;
    }

    private String newId() {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return "job_" + Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    // TODO (task job_handle): a tool start_log_export(Service service, int hours) that saves a new working job (newId()),
    // TODO (task job_handle): hands run(...) to workers, and answers at once with the job id and how to follow it.
    // TODO (task job_handle): run(...) calls archive.export with progress (jobs.progress) and a stop check
    // TODO (task job_handle): (jobs.cancelRequested), then jobs.finish(...) with completed, cancelled or failed, kept for ttl.
    // TODO (task job_handle): A tool job_status(String id) says working (hour N of M), or the result once finished.

    // TODO (task job_cancel): a tool cancel_job(String id): jobs.requestCancel for a working job (the export stops before
    // TODO (task job_cancel): its next hour); a finished one is left alone and says so. job_status refuses unknown ids and
    // TODO (task job_cancel): jobs past their expiresAt, pointing to start_log_export.
}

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

    // TODO (task job_handle): exporting a day of logs takes 12 seconds, too long for one tool call. Write the tool
    // TODO (task job_handle): start_log_export(service, hours), which starts the export in the background and answers at once
    // TODO (task job_handle): with a job id, and the tool job_status(id), which says how the job is: working and how far,
    // TODO (task job_handle): or completed with the result, cancelled, or failed. Whatever happens in the background, the job
    // TODO (task job_handle): must end.

    // TODO (task job_cancel): write the tool cancel_job(id). A running job stops before its next hour, a job that is over stays
    // TODO (task job_cancel): as it is. And job_status must refuse ids that nobody knows, and jobs whose time is over, with an
    // TODO (task job_cancel): answer that says how to start a new one.
}

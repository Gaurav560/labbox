package com.opsdesk;

import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;

import com.fasterxml.jackson.annotation.JsonInclude;
import io.modelcontextprotocol.modern.McpException;
import io.modelcontextprotocol.modern.McpSchema.CallToolOutcome;
import io.modelcontextprotocol.modern.McpSchema.CallToolResult;
import io.modelcontextprotocol.modern.McpSchema.ClientCapabilities;
import io.modelcontextprotocol.modern.McpSchema.ErrorCodes;
import io.modelcontextprotocol.modern.McpSchema.Result;
import io.modelcontextprotocol.modern.McpSchema.ServerCapabilities;
import io.modelcontextprotocol.modern.McpSchema.TextContent;
import io.modelcontextprotocol.modern.server.McpAsyncResponse;
import io.modelcontextprotocol.modern.server.McpFeature;
import io.modelcontextprotocol.modern.server.McpHeaders;
import io.modelcontextprotocol.modern.server.McpRequestContext;
import io.modelcontextprotocol.modern.server.McpServer;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;
import reactor.core.publisher.Mono;

import org.springframework.ai.mcp.customizer.McpServerCustomizer;
import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * MCP's Tasks extension on top of Opsdesk's jobs. The Java SDK 2.2.1 does not bring the extension, but it has a place for one:
 * an McpFeature adds methods to the server. start_log_export answers with a task when the client says that it knows tasks.
 * tasks/get and tasks/cancel then read and stop the same job as job_status and cancel_job do.
 */
@Component
public class JobTasks implements McpFeature, McpServerCustomizer<McpServer.Builder> {

    static final String TASKS = "io.modelcontextprotocol/tasks";
    private static final Pattern JOB_ID = Pattern.compile("job_[A-Za-z0-9_-]{22}");

    /** A task as the extension writes it. The resultType is "task" in the answer to tools/call, and "complete" in later ones. */
    record Task(String resultType, String taskId, String status, String statusMessage, String createdAt, String lastUpdatedAt,
                @JsonInclude Long ttlMs, int pollIntervalMs, CallToolResult result) implements CallToolOutcome {
        @Override
        public Map<String, Object> meta() {
            return null;
        }
    }

    /** "I have understood", and nothing else: the answer to tasks/cancel and tasks/update. */
    record Understood(String resultType, Map<String, Object> meta) implements Result {
    }

    /** JobStore does not note when a job began and changed, so this class notes when it saw that. */
    private record Seen(Instant first, Instant last, JobStore.Job job) {
    }

    private final JobStore jobs;
    private final InMemorySyncToolRepository tools;
    private final Map<String, Seen> seen = new ConcurrentHashMap<>();

    public JobTasks(JobStore jobs, InMemorySyncToolRepository tools) {
        this.jobs = jobs;
        this.tools = tools;
    }

    @Override
    public void customize(McpServer.Builder server) {
        server.feature(this);
    }

    /** server/discover tells every client that this server knows the extension. */
    @Override
    public void capabilities(ServerCapabilities.Builder server) {
        server.extension(TASKS, Map.of());
    }

    @Override
    public Set<String> methods() {
        return Set.of("tasks/get", "tasks/cancel", "tasks/update");
    }

    /** Puts a layer around start_log_export: the same work, and an answer that fits the client. */
    @EventListener(ApplicationReadyEvent.class)
    public void wrapStart() {
        McpSyncTool start = tools.find(null, "start_log_export");
        if (start != null) {
            tools.remove("start_log_export");
            tools.add(McpSyncTool.of(start.definition(), start.requiredCapabilities(), (ctx, request) -> {
                var answer = start.handler().call(ctx, request);
                return knowsTasks(ctx) && answer instanceof McpSyncResponse.Result<CallToolOutcome> r ? McpSyncResponse.result(asTask(r.result())) : answer;
            }));
        }
    }

    /** The job that has just started, as a task. An answer without a job in it, such as an error, stays as it is. */
    private CallToolOutcome asTask(CallToolOutcome answer) {
        if (answer instanceof CallToolResult r && !r.content().isEmpty() && r.content().getFirst() instanceof TextContent t) {
            var id = JOB_ID.matcher(t.text());
            if (id.find() && jobs.find(id.group()).isPresent()) {
                return task("task", jobs.find(id.group()).get());
            }
        }
        return answer;
    }

    private static boolean knowsTasks(McpRequestContext ctx) {
        var extensions = ctx.clientCapabilities().extensions();
        return extensions != null && extensions.containsKey(TASKS);
    }

    /** tasks/get, tasks/cancel and tasks/update. */
    @Override
    public Mono<McpAsyncResponse<Result>> handle(McpRequestContext ctx, Object params) {
        if (!knowsTasks(ctx)) {
            throw McpException.missingClientCapability(ClientCapabilities.builder().extensions(Map.of(TASKS, Map.of())).build());
        }
        String id = String.valueOf(((Map<?, ?>) params).get("taskId"));
        // The id also stands in the header Mcp-Name, where a load balancer can read it. Both must say the same.
        if (ctx.transportContext().get(McpHeaders.TRANSPORT_CONTEXT_KEY) instanceof McpHeaders headers && headers != McpHeaders.NOT_MIRRORED
                && (headers.get("Mcp-Name") == null || !id.equals(headers.get("Mcp-Name").value()))) {
            throw new McpException(ErrorCodes.HEADER_MISMATCH, "The header Mcp-Name must be the taskId");
        }
        JobStore.Job job = jobs.find(id).filter(j -> !j.finished() || Instant.now().isBefore(j.expiresAt()))
                .orElseThrow(() -> McpException.invalidParams("Task not found: " + id));
        if (ctx.method().equals("tasks/cancel") && !job.finished()) {
            jobs.requestCancel(id);
        }
        return Mono.just(McpAsyncResponse.result(ctx.method().equals("tasks/get") ? task("complete", job) : new Understood("complete", null)));
    }

    /** What went wrong inside a tool is a result with isError, so such a task is "completed". "failed" is only for errors of the protocol. */
    private Task task(String resultType, JobStore.Job job) {
        Instant now = Instant.now().truncatedTo(ChronoUnit.SECONDS);
        Seen times = seen.compute(job.id(), (id, s) -> s == null ? new Seen(now, now, job) : s.job().equals(job) ? s : new Seen(s.first(), now, job));
        boolean over = job.finished() && !job.status().equals("cancelled");
        CallToolResult result = !over ? null : job.status().equals("completed") ? ModernResults.ok(job.result()) : ModernResults.error(job.result());
        return new Task(resultType, job.id(), over ? "completed" : job.status(), "hour " + job.done() + " of " + job.hours(),
                times.first().toString(), times.last().toString(),
                job.finished() ? Duration.between(times.first(), job.expiresAt()).toMillis() : null, 2000, result);
    }
}

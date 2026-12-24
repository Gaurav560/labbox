package com.opsdesk;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.LinkedHashMap;

import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import tools.jackson.databind.json.JsonMapper;

import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * Who did what (chapter 7): one JSON line for every call of a tool that changes something. When Opsdesk is ready, each tool
 * that does not call itself read-only gets a layer around it, so a new tool cannot be forgotten.
 */
@Component
public class AuditLog {

    private static final Logger log = LoggerFactory.getLogger(AuditLog.class);

    private final InMemorySyncToolRepository tools;
    private final Caller caller;
    private final Path file;
    private final JsonMapper json = JsonMapper.builder().build();

    /** Opsdesk does not start when it cannot write here: no change without a record. */
    public AuditLog(InMemorySyncToolRepository tools, Caller caller, @Value("${opsdesk.audit-file:/tmp/opsdesk-audit.jsonl}") Path file) throws IOException {
        this.tools = tools;
        this.caller = caller;
        this.file = file;
        append("");
    }

    @EventListener(ApplicationReadyEvent.class)
    public void wrapChangingTools() {
        for (var t : tools.list(null, null).tools()) {
            if (t.annotations() == null || !Boolean.TRUE.equals(t.annotations().readOnlyHint())) {
                McpSyncTool original = tools.find(null, t.name());
                tools.remove(t.name());
                tools.add(McpSyncTool.of(original.definition(), original.requiredCapabilities(), recorded(original)));
            }
        }
    }

    McpSyncTool.Handler recorded(McpSyncTool original) {
        String tool = original.definition().name();
        return (ctx, request) -> {
            try {
                var response = original.handler().call(ctx, request);
                if (response instanceof McpSyncResponse.Result<McpSchema.CallToolOutcome> r) {
                    write(tool, request, resultOf(r.result()), textOf(r.result()));
                } else {
                    write(tool, request, "started", null);  // the tool works on and sends its answer later, as a stream
                }
                return response;
            } catch (RuntimeException e) {
                write(tool, request, "failed", e.toString());
                throw e;
            }
        };
    }

    /** The caller comes from the token, and the token itself never stands in the record. */
    private void write(String tool, McpSchema.CallToolRequest request, String result, String answer) {
        var line = new LinkedHashMap<String, Object>();
        line.put("time", Instant.now().truncatedTo(ChronoUnit.SECONDS).toString());
        line.put("who", caller.subject());
        line.put("team", caller.team().orElse(null));
        line.put("tool", tool);
        line.put("arguments", request.arguments());
        line.put("result", result);
        line.put("answer", answer);
        try {
            append(json.writeValueAsString(line) + "\n");
        } catch (IOException e) {
            log.error("Not in the audit file: {}", line, e);  // the change has happened, so at least the server's log knows it
        }
    }

    private void append(String text) throws IOException {
        Files.writeString(file, text, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    }

    /** ok, or refused (the tool answered with an error), or asked (the tool needs an answer from the engineer first). */
    private static String resultOf(McpSchema.CallToolOutcome outcome) {
        if (outcome instanceof McpSchema.InputRequiredResult) {
            return "asked";
        }
        return outcome instanceof McpSchema.CallToolResult r && Boolean.TRUE.equals(r.isError()) ? "refused" : "ok";
    }

    private static String textOf(McpSchema.CallToolOutcome outcome) {
        return outcome instanceof McpSchema.CallToolResult r && !r.content().isEmpty() && r.content().getFirst() instanceof McpSchema.TextContent t
                ? t.text() : null;
    }
}

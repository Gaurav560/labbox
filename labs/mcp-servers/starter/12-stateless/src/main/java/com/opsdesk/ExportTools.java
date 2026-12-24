package com.opsdesk;

import java.util.ArrayList;
import java.util.List;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.ai.mcp.annotation.context.McpSyncRequestContext;
import org.springframework.stereotype.Component;

/** Opsdesk's export tool: progress for the person waiting, one safe log line for the people running Opsdesk. */
@Component
public class ExportTools {

    private static final Logger log = LoggerFactory.getLogger(ExportTools.class);

    private final LogStore logs;

    public ExportTools(LogStore logs) {
        this.logs = logs;
    }

    @McpTool(name = "export_logs", title = "Export logs",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Collects one service's logs for the last few hours of 3 December (1 to 24) and returns how "
                    + "many lines there were and the last five. Slow: about a second for 24 hours.")
    public CallToolResult exportLogs(
            // TODO (task modern_on): this type stands for a session, and the 2026 protocol has none, so a modern server skips
            // TODO (task modern_on): this tool. Bring it back with the two modern types, and keep what it does: progress after
            // TODO (task modern_on): every hour for a client that sent a progress token, and none for a client that did not.
            McpSyncRequestContext ctx,
            @McpToolParam(description = "The service") Service service,
            @McpToolParam(description = "How many hours back, 1 to 24") int hours) {
        if (hours < 1 || hours > 24) {
            return Results.error("hours must be between 1 and 24; you sent " + hours + ".");
        }
        // Only clients that sent a progress token want progress (Spring AI logs a warning for every report otherwise).
        boolean wantsProgress = ctx.requestMeta() != null && ctx.requestMeta().get("progressToken") != null;
        var lines = new ArrayList<String>();
        int masked = 0;
        int warnings = 0;
        for (int h = 24 - hours; h < 24; h++) {
            for (String line : logs.hour(service.id(), h)) {
                String safe = Redact.cards(line);
                if (!safe.equals(line)) {
                    masked++;
                }
                if (line.contains(" WARN ")) {
                    warnings++;
                }
                lines.add(safe);
            }
            int done = h - (24 - hours) + 1;
            if (wantsProgress) {
                ctx.progress(p -> p.progress(done).total(hours).message("Read hour " + done + " of " + hours));
            }
        }
        log.info("export_logs service={} hours={} lines={} warnings={} cardNumbersMasked={}",
                service.id(), hours, lines.size(), warnings, masked);
        return Results.ok("Exported " + lines.size() + " lines of " + service.id() + " logs (the last " + hours
                + " hours of 3 December); " + masked + " card numbers masked. The last five:\n"
                + String.join("\n", lines.subList(lines.size() - 5, lines.size())));
    }
}

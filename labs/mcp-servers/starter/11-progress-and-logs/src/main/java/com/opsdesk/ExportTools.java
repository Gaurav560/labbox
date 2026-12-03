package com.opsdesk;

import java.util.ArrayList;
import java.util.List;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

/** Opsdesk's export tool, written by a colleague in a hurry. It works, but see the TODOs. */
@Component
public class ExportTools {

    private final LogStore logs;

    public ExportTools(LogStore logs) {
        this.logs = logs;
    }

    @McpTool(name = "export_logs", title = "Export logs",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Collects one service's logs for the last few hours of 3 December (1 to 24) and returns how "
                    + "many lines there were and the last five. Slow: about a second for 24 hours.")
    public CallToolResult exportLogs(
            // TODO (task export_progress): add an McpSyncRequestContext parameter, and report progress after each hour
            @McpToolParam(description = "The service") Service service,
            @McpToolParam(description = "How many hours back, 1 to 24") int hours) {
        if (hours < 1 || hours > 24) {
            return Results.error("hours must be between 1 and 24; you sent " + hours + ".");
        }
        // TODO (task safe_logging): no println: one SLF4J log line per export, at INFO, with card numbers masked
        System.out.println("export_logs " + service.id() + " " + hours + "h");
        var lines = new ArrayList<String>();
        for (int h = 24 - hours; h < 24; h++) {
            for (String line : logs.hour(service.id(), h)) {
                if (line.contains(" WARN ")) {
                    System.out.println("warning in export: " + line);
                }
                // TODO (task safe_logging): mask card numbers with Redact.cards before a line leaves this method
                lines.add(line);
            }
        }
        return Results.ok("Exported " + lines.size() + " lines of " + service.id() + " logs (the last " + hours
                + " hours of 3 December). The last five:\n" + String.join("\n", lines.subList(lines.size() - 5, lines.size())));
    }
}

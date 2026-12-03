package com.opsdesk;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.ai.mcp.annotation.context.McpSyncRequestContext;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Team runbooks kept as Markdown files on the Opsdesk server, next to the built-in ones (chapter 7). */
@Component
public class RunbookFiles {

    @McpTool(name = "runbook_file", title = "Team runbook file",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Reads one of the teams' runbook files, like payments-api-settlement.md.")
    public CallToolResult runbookFile(McpSyncRequestContext ctx,
                                      @McpToolParam(description = "The file name, like payments-api-settlement.md") String name) {
        // TODO (task no_roots): roots (the client's folders) are deprecated in the 2026-07-28 specification, and they
        // TODO (task no_roots): describe the client's disk, not this server's. Read the folder from a setting instead
        // TODO (task no_roots): (@Value("${opsdesk.runbook-dir}")), and refuse any name that leads outside it: "..",
        // TODO (task no_roots): absolute paths, symbolic links. On a miss, list the files that exist.
        if (!ctx.rootsEnabled()) {
            return Results.error("This client shares no roots, so Opsdesk does not know where the runbooks are.");
        }
        var roots = ctx.roots().roots(); // a round trip: Opsdesk asks the client, and waits for its answer
        if (roots.isEmpty()) {
            return Results.error("This client shares no roots, so Opsdesk does not know where the runbooks are.");
        }
        Path folder = Path.of(URI.create(roots.get(0).uri()));
        try {
            return Results.ok(Files.readString(folder.resolve(name)));
        } catch (IOException e) {
            return Results.error("Cannot read " + name + ".");
        }
    }
}

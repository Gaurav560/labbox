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

/** Team runbooks kept as Markdown files on the Opsdesk server, next to the built-in ones. */
@Component
public class RunbookFiles {

    private final Path folder;

    public RunbookFiles(@Value("${opsdesk.runbook-dir}") String folder) {
        this.folder = Path.of(folder).toAbsolutePath().normalize();
    }

    // TODO (task better_tools): asked about card gateway timeouts, the model opened the settlement runbook, the only file
    // TODO (task better_tools): name it had seen. Say which files there are, and what each one is about.
    @McpTool(name = "runbook_file", title = "Team runbook file",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Reads one of the teams' runbook files, like payments-api-settlement.md. Give the file name only.")
    public CallToolResult runbookFile(@McpToolParam(description = "The file name, like payments-api-settlement.md") String name) {
        try {
            Path base = folder.toRealPath();
            Path wanted = base.resolve(name).normalize();
            if (!wanted.startsWith(base) || !Files.isRegularFile(wanted) || !wanted.toRealPath().startsWith(base)) {
                return Results.error("No runbook file " + name + ". Give a file name from this list: " + available(base) + ".");
            }
            return Results.ok(Files.readString(wanted));
        } catch (IOException e) {
            return Results.error("The runbook folder cannot be read. Tell the Opsdesk team; the built-in runbooks still work.");
        }
    }

    private static String available(Path base) throws IOException {
        try (Stream<Path> files = Files.list(base)) {
            return files.filter(Files::isRegularFile).filter(p -> {
                try {
                    return p.toRealPath().startsWith(base);
                } catch (IOException e) {
                    return false;
                }
            }).map(p -> p.getFileName().toString()).sorted().collect(Collectors.joining(", "));
        }
    }
}

package com.opsdesk;

import java.util.List;

import io.modelcontextprotocol.modern.McpSchema;

/** Results.ok and Results.error once more, in the types of the 2026 protocol: for a tool that may also answer with a question. */
final class ModernResults {

    private ModernResults() {
    }

    static McpSchema.CallToolResult ok(String text) {
        return McpSchema.CallToolResult.builder().content(List.of(McpSchema.TextContent.builder(text).build())).isError(false).build();
    }

    static McpSchema.CallToolResult error(String text) {
        return McpSchema.CallToolResult.builder().content(List.of(McpSchema.TextContent.builder(text).build())).isError(true).build();
    }
}

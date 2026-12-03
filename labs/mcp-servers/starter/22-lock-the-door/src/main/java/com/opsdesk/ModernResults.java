package com.opsdesk;

import java.util.List;

import io.modelcontextprotocol.modern.McpSchema;

/** Results for tools that use the 2026 protocol's own types (they can also answer with an InputRequiredResult). */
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

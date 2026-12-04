package com.opsdesk;

import java.util.List;

import io.modelcontextprotocol.spec.McpSchema;
import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

/**
 * Two ways to finish a tool call, written once. A method that returns CallToolResult decides for itself whether
 * the call succeeded: isError true means "the tool ran and this is what went wrong", in words the model can act on.
 */
final class Results {

    private Results() {
    }

    static CallToolResult ok(String text) {
        return CallToolResult.builder().content(List.of(new McpSchema.TextContent(text))).isError(false).build();
    }

    static CallToolResult error(String text) {
        return CallToolResult.builder().content(List.of(new McpSchema.TextContent(text))).isError(true).build();
    }
}

package com.kaveri.assistant;

import org.springframework.ai.mcp.McpToolFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Which of Opsdesk's tools the assistant may use. */
@Configuration
public class ReadOnlyTools {

    // TODO (task secure_client): this filter is for stdio and session connections; Spring AI refuses to start with it on
    // TODO (task secure_client): a 2026 (MODERN) connection. Make it an org.springframework.ai.mcp.modern.client.McpModernToolFilter
    // TODO (task secure_client): with the same rule. Its tool is io.modelcontextprotocol.modern.McpSchema.Tool, with the same
    // TODO (task secure_client): annotations().readOnlyHint().
    @Bean
    McpToolFilter readOnlyOnly() {
        return (connection, tool) -> tool.annotations() != null && Boolean.TRUE.equals(tool.annotations().readOnlyHint());
    }
}

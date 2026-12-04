package com.kaveri.assistant;

import org.springframework.ai.mcp.modern.client.McpModernToolFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Which of Opsdesk's tools the assistant may use. */
@Configuration
public class ReadOnlyTools {

    /** Only tools the server labels read-only. The others are never offered to the model, so it cannot call them. */
    @Bean
    McpModernToolFilter readOnlyOnly() {
        return (connection, tool) -> tool.annotations() != null && Boolean.TRUE.equals(tool.annotations().readOnlyHint());
    }
}

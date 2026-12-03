package com.kaveri.assistant;

import org.springframework.context.annotation.Configuration;

/** Which of Opsdesk's tools the assistant may use. */
@Configuration
public class ReadOnlyTools {

    // TODO (task client_filter): the assistant must only read. Add a @Bean of type org.springframework.ai.mcp.McpToolFilter
    // TODO (task client_filter): that keeps a tool only when its annotations say readOnlyHint is true. Every other tool
    // TODO (task client_filter): (rollback_deploy, acknowledge_incident) then never reaches the model.
}

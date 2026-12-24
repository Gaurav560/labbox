package com.kaveri.assistant;

import org.springframework.ai.mcp.McpToolFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Which of Opsdesk's tools the assistant may use. */
@Configuration
public class ReadOnlyTools {

    // TODO (task secure_client): the rule is right, but this type of filter is made for the older protocol: it does not see
    // TODO (task secure_client): the tools of a MODERN connection, and Spring AI refuses to start with it there. Keep the rule
    // TODO (task secure_client): and give it to the filter type that is made for the new connection (it is in the package
    // TODO (task secure_client): org.springframework.ai.mcp.modern.client).
    @Bean
    McpToolFilter readOnlyOnly() {
        return (connection, tool) -> tool.annotations() != null && Boolean.TRUE.equals(tool.annotations().readOnlyHint());
    }
}

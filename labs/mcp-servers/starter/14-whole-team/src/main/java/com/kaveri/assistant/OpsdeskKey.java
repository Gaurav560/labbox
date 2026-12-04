package com.kaveri.assistant;

import org.springframework.context.annotation.Configuration;

/** How the assistant proves to Opsdesk that it may come in. */
@Configuration
public class OpsdeskKey {

    // TODO (task secure_client): Opsdesk answers 401 without its API key. Add a @Bean named apiKeyHeader, of type
    // TODO (task secure_client): io.modelcontextprotocol.modern.client.transport.McpHttpRequestCustomizer, made with
    // TODO (task secure_client): McpHttpRequestCustomizer.fromSync((request, headers, ctx) -> ...), that sets the header
    // TODO (task secure_client): Authorization: Bearer <key>. Take the key from the environment: @Value("${OPSDESK_API_KEY}").
}

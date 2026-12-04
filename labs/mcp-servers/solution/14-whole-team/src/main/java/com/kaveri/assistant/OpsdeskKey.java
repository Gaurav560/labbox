package com.kaveri.assistant;

import io.modelcontextprotocol.modern.client.transport.McpHttpRequestCustomizer;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** How the assistant proves to Opsdesk that it may come in. */
@Configuration
public class OpsdeskKey {

    /** Every request to Opsdesk carries the key, from the environment: never in a file that goes into Git. */
    @Bean
    McpHttpRequestCustomizer apiKeyHeader(@Value("${OPSDESK_API_KEY}") String key) {
        return McpHttpRequestCustomizer.fromSync((request, headers, ctx) -> headers.set("Authorization", "Bearer " + key));
    }
}

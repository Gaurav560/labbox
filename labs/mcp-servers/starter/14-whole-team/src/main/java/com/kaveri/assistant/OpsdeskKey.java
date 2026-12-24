package com.kaveri.assistant;

import org.springframework.context.annotation.Configuration;

/** How the assistant proves to Opsdesk that it may come in. */
@Configuration
public class OpsdeskKey {

    // TODO (task secure_client): the door of chapter 13 opens only for a request that carries Opsdesk's API key. Make every
    // TODO (task secure_client): request that the assistant sends to Opsdesk carry it, with a bean named apiKeyHeader of the
    // TODO (task secure_client): type McpHttpRequestCustomizer. The key stands in the environment variable OPSDESK_API_KEY, and
    // TODO (task secure_client): in no file.
}

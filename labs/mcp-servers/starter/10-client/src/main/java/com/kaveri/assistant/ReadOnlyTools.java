package com.kaveri.assistant;

import org.springframework.context.annotation.Configuration;

/** Which of Opsdesk's tools the assistant may use. */
@Configuration
public class ReadOnlyTools {

    // TODO (task client_filter): the assistant must only read. Decide here which of Opsdesk's tools the model may be
    // TODO (task client_filter): offered: those whose annotations say that they only read, and no other. A tool that
    // TODO (task client_filter): says nothing about itself stays out too. The bean's type is McpToolFilter.
}

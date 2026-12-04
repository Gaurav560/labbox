package com.opsdesk;

import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;

/** Who may reach Opsdesk's MCP endpoint at all: which web pages (Origin) and which host names (Host). */
@Configuration
public class DoorConfig {

    private final List<String> allowedOrigins;
    private final List<String> allowedHosts;

    public DoorConfig(@Value("${opsdesk.allowed-origins}") List<String> allowedOrigins,
                      @Value("${opsdesk.allowed-hosts}") List<String> allowedHosts) {
        this.allowedOrigins = allowedOrigins;
        this.allowedHosts = allowedHosts;
    }

    // TODO (task origin_check): Spring AI refuses every request with an Origin header, so the operations dashboard
    // TODO (task origin_check): (https://ops.kaveri.cloud) cannot use Opsdesk, and it accepts any Host. Add a @Bean of type
    // TODO (task origin_check): io.modelcontextprotocol.server.transport.ServerHttpHeaderValidator built with
    // TODO (task origin_check): DefaultServerTransportSecurityValidator.builder(), allowing allowedOrigins and allowedHosts.
}

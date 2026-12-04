package com.opsdesk;

import java.util.List;

import io.modelcontextprotocol.server.transport.DefaultServerTransportSecurityValidator;
import io.modelcontextprotocol.server.transport.ServerHttpHeaderValidator;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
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

    /** Requests from other web pages get 403; requests addressed to another host name (DNS rebinding) get 421. */
    @Bean
    ServerHttpHeaderValidator headerValidator() {
        return DefaultServerTransportSecurityValidator.builder()
                .allowedOrigins(allowedOrigins)
                .allowedHosts(allowedHosts)
                .build();
    }
}

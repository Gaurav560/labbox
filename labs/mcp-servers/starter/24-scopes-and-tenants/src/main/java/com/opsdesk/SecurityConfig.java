package com.opsdesk;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

/**
 * Who may call Opsdesk: callers with an access token from Kaveri Cloud's sign-in service, made for Opsdesk. The token
 * checks (signature, issuer, expiry, audience) come from the spring.security.oauth2.resourceserver.jwt settings.
 */
@Configuration
public class SecurityConfig {

    private final String issuer;

    public SecurityConfig(@Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuer) {
        this.issuer = issuer;
    }

    // TODO (task tool_scopes): any valid token may do anything. Require SCOPE_incidents:read for MCP, SCOPE_incidents:write
    // TODO (task tool_scopes): for the write tools (match the Mcp-Name header against a set: acknowledge_incident,
    // TODO (task tool_scopes): draft_rollback, rollback_deploy, cancel_job) and SCOPE_opsdesk:admin for /admin/**. Answer a
    // TODO (task tool_scopes): missing scope with 403 and WWW-Authenticate: Bearer error="insufficient_scope", scope="...".
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
                .csrf(c -> c.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a.requestMatchers("/approvals/**").permitAll().anyRequest().authenticated())
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults())
                        .protectedResourceMetadata(m -> m.protectedResourceMetadataCustomizer(b -> b
                                .authorizationServer(issuer)
                                .scope("incidents:read").scope("incidents:write")
                                .resourceName("Opsdesk, Kaveri Cloud's incident desk")
                                .tlsClientCertificateBoundAccessTokens(false))))
                .build();
    }
}

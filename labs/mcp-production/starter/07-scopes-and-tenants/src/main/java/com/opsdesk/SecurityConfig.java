package com.opsdesk;

import java.util.Set;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnWebApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

/**
 * Who may call Opsdesk: callers with an access token from Kaveri Cloud's sign-in service, made for Opsdesk. The token
 * checks (signature, issuer, expiry, audience) come from the spring.security.oauth2.resourceserver.jwt settings.
 * Only where Opsdesk serves HTTP: with the profile stdio there is no web server, and nothing to guard here.
 */
@Configuration
@ConditionalOnWebApplication
public class SecurityConfig {

    /** The address clients call, and the resource a token must be made for. */
    static final String RESOURCE = "http://localhost:8080/mcp";

    // TODO (task tool_scopes): any valid token may do anything here. Reading should need incidents:read, a tool that changes
    // TODO (task tool_scopes): something incidents:write, and the change stop under /admin opsdesk:admin. A token without the
    // TODO (task tool_scopes): scope gets 403, and an answer that names the scope it needs.
    private final String issuer;

    public SecurityConfig(@Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuer) {
        this.issuer = issuer;
    }

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
                .csrf(c -> c.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a.requestMatchers("/approvals/**").permitAll().anyRequest().authenticated())
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults())
                        .protectedResourceMetadata(m -> m.protectedResourceMetadataCustomizer(b -> b
                                .resource(RESOURCE)
                                .authorizationServer(issuer)
                                .scope("incidents:read")
                                .resourceName("Opsdesk, Kaveri Cloud's incident desk")
                                .tlsClientCertificateBoundAccessTokens(false))))
                .build();
    }
}

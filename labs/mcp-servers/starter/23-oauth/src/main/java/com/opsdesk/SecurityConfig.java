package com.opsdesk;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

/** Who may call Opsdesk. For now Spring Security lets everything through, and ApiKeyFilter checks the shared key. */
@Configuration
public class SecurityConfig {

    // TODO (task resource_metadata): replace the shared key with OAuth: delete ApiKeyFilter.java, and build a chain that
    // TODO (task resource_metadata): permits /approvals/** and requires a JWT for everything else
    // TODO (task resource_metadata): (oauth2ResourceServer(o -> o.jwt(...))), with protectedResourceMetadata naming the
    // TODO (task resource_metadata): authorization server (the issuer-uri setting), the scopes, the resource name, and
    // TODO (task resource_metadata): tlsClientCertificateBoundAccessTokens(false). No CSRF, no sessions: tokens come each time.
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http.csrf(c -> c.disable()).authorizeHttpRequests(a -> a.anyRequest().permitAll()).build();
    }
}

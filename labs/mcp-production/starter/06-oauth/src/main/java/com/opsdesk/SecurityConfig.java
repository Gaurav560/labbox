package com.opsdesk;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnWebApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

/**
 * Who may call Opsdesk. For now Spring Security lets everything through, and ApiKeyFilter checks the shared key.
 * Only where Opsdesk serves HTTP: with the profile stdio there is no web server, and nothing to guard here.
 */
@Configuration
@ConditionalOnWebApplication
public class SecurityConfig {

    // TODO (task resource_metadata): replace the shared key with tokens from the sign-in service. The approval pages stay open,
    // TODO (task resource_metadata): everything else needs a valid token. Opsdesk's metadata names the resource (Opsdesk's MCP
    // TODO (task resource_metadata): address), the sign-in service, the scope to begin with and a readable name, and claims nothing that is
    // TODO (task resource_metadata): not true. No CSRF protection and no sessions: a token comes with every request.
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http.csrf(c -> c.disable()).authorizeHttpRequests(a -> a.anyRequest().permitAll()).build();
    }
}

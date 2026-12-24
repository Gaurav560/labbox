package com.kaveri.signin;

import java.util.List;
import java.util.Set;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.authorization.authentication.OAuth2AuthorizationGrantAuthenticationToken;
import org.springframework.security.oauth2.server.authorization.token.JwtEncodingContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

/**
 * Kaveri Cloud's sign-in service for the lab: a Spring Authorization Server that gives clients signed access tokens.
 * Start it with: cd signin && mvn -q -o spring-boot:run (port 9090).
 */
@SpringBootApplication
public class SigninApplication {

    /** The services a token can be issued for (RFC 8707 resource indicators): Opsdesk, and the metrics dashboard. */
    static final Set<String> RESOURCES = Set.of("http://localhost:8080/mcp", "http://localhost:3000");

    public static void main(String[] args) {
        SpringApplication.run(SigninApplication.class, args);
    }

    /** The token's audience (aud) is the resource the client asked for, so it is valid at that service only. */
    @Bean
    OAuth2TokenCustomizer<JwtEncodingContext> audienceFromResource() {
        return ctx -> {
            if (ctx.getAuthorizationGrant() instanceof OAuth2AuthorizationGrantAuthenticationToken grant
                    && grant.getAdditionalParameters().get("resource") instanceof String r && RESOURCES.contains(r)) {
                ctx.getClaims().audience(List.of(r));
            }
        };
    }
}

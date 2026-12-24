package com.opsdesk;

import java.io.IOException;
import java.net.URI;
import java.util.Set;

import io.modelcontextprotocol.modern.server.transport.McpHeaderDecoder;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnWebApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

/**
 * Who may call Opsdesk, and what each caller may do. Reading needs incidents:read; the tools that change incidents or
 * production need incidents:write; the change-stop switch needs opsdesk:admin. On the 2026 protocol every tools/call
 * names its tool in the Mcp-Name header, and Opsdesk refuses a header that disagrees with the body. So the rule can be
 * checked here, before MCP runs, as long as we read the header exactly as MCP does.
 * Only where Opsdesk serves HTTP: with the profile stdio there is no web server, and nothing to guard here.
 */
@Configuration
@ConditionalOnWebApplication
public class SecurityConfig {

    static final Set<String> WRITE_TOOLS = Set.of("acknowledge_incident", "draft_rollback", "rollback_deploy", "cancel_job");

    private final String issuer;
    /** The address that clients call, and that a token must be made for. On a platform it is another one: application-platform.properties. */
    private final String resource;

    public SecurityConfig(@Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuer,
                          @Value("${spring.security.oauth2.resourceserver.jwt.audiences}") String resource) {
        this.issuer = issuer;
        this.resource = resource;
    }

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
                .csrf(c -> c.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a
                        .requestMatchers("/approvals/**", "/actuator/health/**").permitAll() // the platform asks for the health, and has no token
                        .requestMatchers("/admin/**").hasAuthority("SCOPE_opsdesk:admin")
                        .requestMatchers(r -> isWriteTool(r)).hasAuthority("SCOPE_incidents:write")
                        .anyRequest().hasAuthority("SCOPE_incidents:read"))
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults())
                        .accessDeniedHandler(this::insufficientScope)
                        .protectedResourceMetadata(m -> m.protectedResourceMetadataCustomizer(b -> b
                                .resource(resource)
                                .authorizationServer(issuer)
                                .scope("incidents:read")
                                .resourceName("Opsdesk, Kaveri Cloud's incident desk")
                                .tlsClientCertificateBoundAccessTokens(false))))
                .build();
    }

    /**
     * A tools/call for a write tool. Most requests (tools/list, server/discover) carry no Mcp-Name at all. The name may come
     * encoded (=?base64?...?=), and MCP decodes it, so this decodes it too: the rule must see the name that MCP will run.
     */
    static boolean isWriteTool(HttpServletRequest r) {
        String header = r.getHeader("Mcp-Name");
        String name = header == null ? null : McpHeaderDecoder.decodeValue(header);
        return name != null && WRITE_TOOLS.contains(name);
    }

    /** The scope a request needs. */
    static String needed(HttpServletRequest r) {
        if (r.getRequestURI().startsWith("/admin")) {
            return "opsdesk:admin";
        }
        return isWriteTool(r) ? "incidents:write" : "incidents:read";
    }

    /** 403 that says which scope is missing, so the client can ask the sign-in service for it (step-up). */
    void insufficientScope(HttpServletRequest request, HttpServletResponse response, AccessDeniedException e) throws IOException {
        String scope = needed(request);
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setHeader("WWW-Authenticate", "Bearer error=\"insufficient_scope\", scope=\"" + scope + "\", resource_metadata=\""
                + URI.create(resource).resolve("/.well-known/oauth-protected-resource") + "\"");
        response.setContentType("application/json");
        response.getWriter().write("{\"error\":\"This needs the scope " + scope + ". Ask the sign-in service for a token with it.\"}");
    }
}

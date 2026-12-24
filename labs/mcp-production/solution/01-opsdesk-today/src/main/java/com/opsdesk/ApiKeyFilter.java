package com.opsdesk;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Only callers with Opsdesk's API key get in. The key arrives as "Authorization: Bearer <key>". Deny by default: every
 * path needs it, except the change manager's approval pages, which are for people.
 */
@Component
public class ApiKeyFilter extends OncePerRequestFilter {

    private final byte[] key;

    public ApiKeyFilter(@Value("${opsdesk.api-key}") String key) {
        if (key.isBlank()) { // a request without a key would then have the right one
            throw new IllegalStateException("opsdesk.api-key is empty. Set OPSDESK_API_KEY: without a key, everybody would get in.");
        }
        this.key = key.getBytes(StandardCharsets.UTF_8);
    }

    /** The one exception: the change manager's approval pages, opened by a person in a browser. */
    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return request.getRequestURI().startsWith("/approvals/");
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String header = request.getHeader("Authorization");
        byte[] given = header != null && header.startsWith("Bearer ")
                ? header.substring(7).getBytes(StandardCharsets.UTF_8) : new byte[0];
        if (!MessageDigest.isEqual(given, key)) {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.setHeader("WWW-Authenticate", "Bearer realm=\"opsdesk\"");
            response.setContentType("application/json");
            response.getWriter().write("{\"error\":\"Opsdesk needs an API key: send Authorization: Bearer <key>.\"}");
            return;
        }
        chain.doFilter(request, response);
    }
}

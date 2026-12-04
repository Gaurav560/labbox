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
        // TODO (task api_key): read the Authorization header; unless it is "Bearer " + the key, answer 401 with the header
        // TODO (task api_key): WWW-Authenticate: Bearer realm="opsdesk" and a short JSON body, and stop. Compare with
        // TODO (task api_key): MessageDigest.isEqual (constant time), never with equals. Also put the key in the environment:
        // TODO (task api_key): opsdesk.api-key=${OPSDESK_API_KEY} in application.properties.
        chain.doFilter(request, response);
    }
}

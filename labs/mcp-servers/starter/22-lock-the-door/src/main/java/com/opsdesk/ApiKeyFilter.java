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

/** Only callers with Opsdesk's API key may use /mcp and /admin. The key arrives as "Authorization: Bearer <key>". */
@Component
public class ApiKeyFilter extends OncePerRequestFilter {

    private final byte[] key;

    public ApiKeyFilter(@Value("${opsdesk.api-key}") String key) {
        this.key = key.getBytes(StandardCharsets.UTF_8);
    }

    /** The paths that need the key; the change manager's approval pages are for people (chapter 24 signs them in). */
    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI();
        return !(path.startsWith("/mcp") || path.startsWith("/admin"));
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

package com.opsdesk;

import java.io.IOException;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnWebApplication;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * How many requests one caller may send in a minute (chapter 7). This filter runs after Spring Security, so it knows who is
 * calling. The counts are in the memory of this copy of Opsdesk: one count for several copies needs a store that they share.
 */
@Component
@ConditionalOnWebApplication
public class CallerLimit extends OncePerRequestFilter {

    private static final Duration MINUTE = Duration.ofMinutes(1);

    private final int limit;
    private final Map<String, Deque<Instant>> lastMinute = new ConcurrentHashMap<>();

    public CallerLimit(@Value("${opsdesk.requests-per-minute:120}") int limit) {
        this.limit = limit;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        var caller = request.getUserPrincipal();  // null on the pages that need no token
        long wait = caller == null ? 0 : secondsToWait(caller.getName(), Instant.now());
        if (wait == 0) {
            chain.doFilter(request, response);
            return;
        }
        response.setStatus(429);
        response.setHeader("Retry-After", String.valueOf(wait));
        response.setContentType("application/json");
        response.getWriter().write("{\"error\":\"Too many requests. Opsdesk takes " + limit + " a minute from each caller.\"}");
    }

    /** 0, and the request is counted. Or the seconds until the oldest of this caller's requests is a minute old. */
    long secondsToWait(String caller, Instant now) {
        var requests = lastMinute.computeIfAbsent(caller, c -> new ArrayDeque<>());
        synchronized (requests) {
            while (!requests.isEmpty() && !requests.peekFirst().plus(MINUTE).isAfter(now)) {
                requests.removeFirst();
            }
            if (requests.size() >= limit) {
                return Duration.between(now, requests.peekFirst().plus(MINUTE)).toSeconds() + 1;
            }
            requests.addLast(now);
            return 0;
        }
    }
}

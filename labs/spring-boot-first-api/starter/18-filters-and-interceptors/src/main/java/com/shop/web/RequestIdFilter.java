package com.shop.web;

import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/** Gives every request an id, so one request can be followed through the logs of every service. */
@Component
public class RequestIdFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        // TODO (task request_id_filter): every response carries an X-Request-Id header: the client's own id, if
        // it sent one that is not blank, otherwise a new random UUID. The header must be on the response
        // before the request is passed on.
        chain.doFilter(request, response);
    }
}

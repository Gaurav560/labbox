package com.opsdesk;

import java.util.Optional;

import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

/**
 * Who is calling, from the access token of the current request. Tools run on the request's thread, so Spring
 * Security's context holds the caller (we checked this in the lab).
 */
@Component
public class Caller {

    /** The token's subject: the client or person it was issued to. */
    public String subject() {
        var a = SecurityContextHolder.getContext().getAuthentication();
        return a == null ? "anonymous" : a.getName();
    }

    /** The caller's team, from the token's "team" claim, if it has one. */
    public Optional<String> team() {
        var a = SecurityContextHolder.getContext().getAuthentication();
        return a instanceof JwtAuthenticationToken j ? Optional.ofNullable(j.getToken().getClaimAsString("team")) : Optional.empty();
    }
}
